#!/usr/bin/env python3
"""Compute the model families that a Measure role must not use, by the rule only.

Usage:
  measure_exclusions.py --repo . --track TRACK [--phase "Phase 2"] [--head SHA]
                        --for phase-acceptance|final-acceptance|review-a|review-b|review-c|adversarial
                        [--lane light|standard|full]
                        [--routes-config PATH] [--ledger PATH] [--duels PATH] [--strict]

The rule (SKILL.md, Model Selection):
  - Acceptance, review, and adversarial roles never use a family that wrote product code
    in the reviewed diff (Green, Green-owned coder). Red wrote only tests and may accept.
  - Under measure/, a file is product code when `card-type` calls it code.
  - A family's share is the product lines it added that survive at HEAD plus the base
    product lines it removed that are still gone, over all such lines. A moved or
    reformatted line is neither added nor removed.
  - Lane light and lane standard allow a share under 10 % for phase and final acceptance.
    Lane full excludes any share above 0. measure_lanes.py gives the lane.
  - Review B differs from Review A.
  - Final acceptance differs from Review A and from phase acceptance.

Output: one line `EXCLUDE: --not-family a --not-family b`, the lane used, one line for
each family with its lines, total, percent and verdict, then the UNKNOWN lines. An
author whose family is unknown prints as UNKNOWN with its commit. The script never
guesses. A route without a known family goes into the line as `--exclude-route R`.
Exit codes: 0 done, 1 with --strict and an UNKNOWN, 2 usage or repository error.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also with `python3 -I`
import measure_lanes  # noqa: E402 - the one copy of the lane rules
from measure_interphase_checks import is_measure_record, raw_changes  # noqa: E402 - the one record rule
from measure_prereq import track_base  # noqa: E402 - the one track base order

FOR_ROLES = ("phase-acceptance", "final-acceptance", "review-a", "review-b",
             "review-c", "adversarial")
AUTHOR_ROLES = {"green", "coder", "jr-green", "mid-green", "fix"}
CANONICAL = ("deepseek", "glm", "kimi", "grok", "minimax", "doubao", "openai",
             "claude", "nvidia", "stepfun", "qwen")
FAMILY_TOKENS = ("deepseek", "minimax", "glm", "kimi", "grok", "qwen",
                 "stepfun", "doubao", "claude", "mimo", "muse")
TESTISH = re.compile(
    r"(^|/)(tests?|__tests__|fixtures?|spec|e2e)(/|$)|\.(test|spec)\.|_test\.|test_[^/]*$")
NONPRODUCT = re.compile(r"^(docs?/|\.github/)|\.(md|txt|log)$")
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
RUN = re.compile(r"\b(?:run(?:_id)?[ :=#]+)(\d{3,})\b", re.I)
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
LINE = re.compile(r"^([0-9a-f]{40,64}) (\d+) (\d+)(?: (\d+))?$")
TRACK_ID = r"[A-Za-z0-9][A-Za-z0-9_.-]*"
SUBJECT_TAG = re.compile(rf"\(track_id: ({TRACK_ID})\)")
BODY_TAG = re.compile(rf"^track_id: ({TRACK_ID})$")


class ScriptError(Exception):
    """An input or repository error: the script prints it and exits 2."""


class DiffError(ScriptError):
    """The patch text does not parse."""


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if check and done.returncode != 0:
        raise ScriptError(f"git {' '.join(args)}: {done.stderr.decode('utf-8', 'replace').strip()}")
    text = done.stdout.decode("utf-8")
    if "-z" not in args:  # a -z listing keeps each name as git has it
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text


def git_bytes(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    if done.returncode != 0:
        raise ScriptError(f"git {' '.join(args)}: "
                          f"{done.stderr.decode('utf-8', 'replace').strip()}")
    return done.stdout


def model_family(route):
    model = route.split("#", 1)[0].split("/", 1)[-1].lower()
    if model in ("opus", "sonnet", "haiku") or model.startswith("fable"):
        return "claude"
    for token in FAMILY_TOKENS:
        if token in model:
            return token
    if re.match(r"(?:.*/)?k\d", model):
        return "kimi"
    if re.match(r"(?:.*/)?(?:gpt|o\d)", model):
        return "openai"
    return None


class Families:
    def __init__(self, config):
        self.config = config or {}
        self.lookup = {n: n for n in CANONICAL}
        for canon, aliases in self.config.get("familyAliases", {}).items():
            self.lookup[canon.lower()] = canon.lower()
            for alias in aliases:
                self.lookup[alias.lower()] = canon.lower()

    def of(self, route):
        base = route.split("#", 1)[0]
        items = []
        roles = self.config.get("roles")
        if isinstance(roles, dict):
            for held in roles.values():
                if isinstance(held, list):
                    items.extend(i for i in held if isinstance(i, dict))
        for exact in (True, False):
            for item in items:
                held = item.get("route")
                if not isinstance(held, str):
                    continue
                if (held != route) if exact else (held.split("#", 1)[0] != base):
                    continue
                name = model_family(held) or str(item.get("family") or "").lower()
                if name:
                    return self.lookup.get(name, name)
        named = model_family(route)
        return self.lookup.get(named, named) if named else None


class Ledger:
    def __init__(self, path):
        self.db = None
        if path and os.path.exists(path):
            self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def run(self, run_id):
        if self.db is None:
            return None
        row = self.db.execute(
            "select id, role, route, task_tag from runs where id=?",
            (run_id,)).fetchone()
        if row is None:
            return None
        return {"id": row[0], "role": row[1], "route": row[2], "tag": row[3]}


class Duels:
    def __init__(self, path):
        self.db = None
        if path and os.path.exists(path):
            self.db = sqlite3.connect(f"file:{path}?mode=ro", uri=True)

    def not_shipped(self, run_id):
        """True when the run is a duel side whose code did not ship."""
        if self.db is None:
            return False
        row = self.db.execute(
            "select d.shipped, s.side from side s join duel d on d.id=s.duel_id "
            "where s.run_id=?", (run_id,)).fetchone()
        if row is None:
            row = self.db.execute(
                "select shipped, case when a_run=? then 'a' else 'b' end "
                "from duel where a_run=? or b_run=?",
                (run_id, run_id, run_id)).fetchone()
        if row is None:
            return False
        shipped, side = row
        return shipped in ("a", "b", "none") and shipped != side


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def phase_number(text):
    found = re.search(r"(\d+)", text or "")
    return found.group(1) if found else None


def phase_base(repo, track, phase):
    """The base sha of the phase: the phase_base_sha of its plan heading or result file."""
    number = phase_number(phase)
    plan = Path(repo, "measure", "tracks", track, "plan.md")
    if plan.exists() and number:
        for line in plan.read_text(encoding="utf-8").splitlines():
            if re.match(rf"#+\s*Phase\s+{number}\b", line):
                found = re.search(r"phase_base_sha:\s*([0-9a-f]{7,40})", line)
                if found:
                    return found.group(1)
    runs = Path(repo, "measure", "runs", track)
    if runs.is_dir() and number:
        for path in sorted(runs.glob("*.json")):
            data = load_json(path)
            if not isinstance(data, dict):
                continue
            if phase_number(str(data.get("phase", ""))) == number and data.get("phase_base_sha"):
                return data["phase_base_sha"]
    return None


def script_base(repo, track, head, named):
    """The track base of this script, never newer than its older rule, which read each mention of the card."""
    base = track_base(repo, track, head, named)
    if base and not named:
        rows = git(repo, "log", "--format=%H %P", "--fixed-strings", f"--grep=track_id: {track}", head).splitlines()
        if rows:
            points = [sha for row in rows for sha in (row.split()[1:] or row.split())]
            base = git(repo, "merge-base", "--octopus", base, *points).strip()
    return base


def track_ids(body):
    """The track ids a commit names: the subject tag and whole body lines."""
    lines = body.split("\n")
    ids = SUBJECT_TAG.findall(lines[0]) if lines else []
    for line in lines[1:]:
        found = BODY_TAG.match(line)
        if found:
            ids.append(found.group(1))
    return ids


def in_track(repo, ids, track):
    """Track scope of contracts.md: no id, or an id without a track folder, is ours."""
    if not ids or track in ids:
        return True
    for tid in ids:
        if not (Path(repo, "measure", "tracks", tid).is_dir()
                or Path(repo, "measure", "archive", tid).is_dir()):
            return True
    return False


def is_product(path, special):
    """True when the lines of a file count for their author. `special`: executable or linked paths."""
    if TESTISH.search(path):
        return False
    if path.startswith("measure/"):
        return path in special or not is_measure_record(path)
    return not NONPRODUCT.search(path)


def product_commits(repo, base, head, track, special):
    log = git(repo, "log", "--reverse", "--format=%H%x1f%B%x1e", f"{base}..{head}")
    rows = []
    for chunk in log.split("\x1e"):
        chunk = chunk.strip("\n")
        if not chunk:
            continue
        sha, _, body = chunk.partition("\x1f")
        rows.append((sha.strip(), body))
    out = []
    for sha, body in rows:
        if not in_track(repo, track_ids(body), track):
            continue
        names = git(repo, "show", "--no-renames", "--name-only", "-z",
                    "--format=", sha).split("\0")
        files = [name for name in names if name]
        product = [f for f in files if is_product(f, special)]
        if product:
            out.append((sha, body, product))
    return out


def run_evidence(repo, track):
    """(text, run id, role) records that name a sha: plan lines, run logs, result files."""
    records = []
    plan = Path(repo, "measure", "tracks", track, "plan.md")
    if plan.exists():
        for line in plan.read_text(encoding="utf-8").splitlines():
            if SHA.search(line) and RUN.search(line):
                records.append(("plan", line, None))
    runs = Path(repo, "measure", "runs", track)
    if runs.is_dir():
        for path in sorted(runs.iterdir()):
            if path.suffix not in (".log", ".json"):
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
            records.append((path.name, text, path))
    return records


def runs_of_commit(sha, body, records, ledger):
    """Run ids that tie to one commit. Return a list of (run id, source)."""
    found = []
    seen = set()

    def add(run_id, source):
        if run_id not in seen:
            seen.add(run_id)
            found.append((run_id, source))

    for match in RUN.finditer(body):
        add(int(match.group(1)), "commit message")
    for line in re.findall(r"^Run-Id:\s*(\d+)", body, re.M | re.I):
        add(int(line), "commit trailer")
    for source, text, _path in records:
        if not any(sha.startswith(tok) for tok in SHA.findall(text)):
            continue
        if source == "plan":
            for match in RUN.finditer(text):
                add(int(match.group(1)), "plan line")
        else:
            head = re.search(r"run_id[\":\s]+(\d+)", text)
            if head:
                add(int(head.group(1)), source)
    return found


def source_level(source):
    """Claim strength: the commit's own words, then the plan, then a run log."""
    if source in ("commit message", "commit trailer"):
        return 0
    if source == "plan line":
        return 1
    return 2


def result_files(repo, track, role_prefix, number):
    runs = Path(repo, "measure", "runs", track)
    out = []
    if not runs.is_dir():
        return out
    for path in sorted(runs.glob("*.json")):
        data = load_json(path)
        if not isinstance(data, dict) or data.get("role") != role_prefix:
            continue
        if number and phase_number(str(data.get("phase", ""))) not in (number, None):
            continue
        out.append(data)
    return out


def latest_route(repo, track, role, number, ledger):
    data = result_files(repo, track, role, number)
    data = [d for d in data if d.get("run_id")]
    if not data:
        return None
    best = max(data, key=lambda d: int(d["run_id"]))
    route = best.get("route")
    if not route:
        found = ledger.run(int(best["run_id"]))
        route = found["route"] if found else None
    return {"run": int(best["run_id"]), "route": route}


def unquote_path(text):
    """Undo git's C-style quoting of a path."""
    if len(text) < 2 or not (text.startswith('"') and text.endswith('"')):
        return text
    raw = text[1:-1]
    out = bytearray()
    simple = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13,
              '"': 34, "\\": 92}
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch != "\\":
            out.extend(ch.encode("utf-8"))
            i += 1
            continue
        i += 1
        if i >= len(raw):
            break
        esc = raw[i]
        if esc in simple:
            out.append(simple[esc])
            i += 1
        elif esc in "01234567":
            out.append(int(raw[i:i + 3], 8))
            i += 3
        else:
            out.extend(esc.encode("utf-8"))
            i += 1
    return out.decode("utf-8", "replace")


def parse_blame(text, path):
    """(origin commit, origin path, origin line) of each blamed line, in file order."""
    keys = []
    pending = []
    origin = None
    for line in text.split("\n"):
        if line.startswith("\t"):
            if not pending:
                raise ScriptError(f"blame of {path}: a content line without a header")
            sha, origin_line = pending.pop(0)
            if origin is None:
                raise ScriptError(f"blame of {path}: a line without an origin file")
            keys.append((sha, origin, origin_line))
            continue
        head = LINE.match(line)
        if head:
            pending.append((head.group(1), int(head.group(2))))
            continue
        if line.startswith("filename "):
            origin = unquote_path(line[len("filename "):])
    if pending:
        raise ScriptError(f"blame of {path}: {len(pending)} lines without content")
    return keys


class Blamer:
    def __init__(self, repo):
        self.repo = repo
        self.cache = {}
        self.blobs = {}

    def blob(self, rev, path):
        key = (rev, path)
        if key not in self.blobs:
            self.blobs[key] = git_bytes(self.repo, "cat-file", "blob", f"{rev}:{path}")
        return self.blobs[key]

    def keys(self, rev, path):
        key = (rev, path)
        if key not in self.cache:
            text = git(self.repo, "blame", "-w", "-M", "-C", "--porcelain", rev,
                       "--", path)
            keys = parse_blame(text, f"{rev}:{path}")
            blob = self.blob(rev, path)
            want = blob.count(b"\n") + (1 if blob and not blob.endswith(b"\n") else 0)
            if len(keys) != want:
                raise ScriptError(f"blame of {rev}:{path} gave {len(keys)} lines,"
                                  f" expected {want}")
            self.cache[key] = keys
        return self.cache[key]

    def lines(self, rev, path):
        """(key, text) of each line of one file, in file order."""
        keys = self.keys(rev, path)
        text = self.blob(rev, path).decode("utf-8", "replace")
        lines = text.split("\n")
        if lines and lines[-1] == "":
            lines.pop()
        if len(lines) != len(keys):
            raise ScriptError(f"{rev}:{path} has {len(lines)} lines,"
                              f" expected {len(keys)}")
        return list(zip(keys, lines))


def parse_diff(text):
    """[(path, [(old line, text)], [(new line, text)])] of a --no-renames -U0 diff."""
    files = []
    current = None
    path = None
    in_hunk = False
    old = new = old_left = new_left = 0

    def start_hunk(found):
        nonlocal old, new, old_left, new_left, in_hunk
        if current is None:
            raise DiffError("a hunk without a file header")
        old = int(found.group(1))
        old_left = int(found.group(2)) if found.group(2) is not None else 1
        new = int(found.group(3))
        new_left = int(found.group(4)) if found.group(4) is not None else 1
        in_hunk = True

    def finish_hunk():
        nonlocal in_hunk
        if in_hunk and (old_left or new_left):
            raise DiffError(f"hunk of {path!r}: {old_left} old and {new_left} new"
                            " lines do not match its header")
        in_hunk = False

    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for line in lines:
        if line.startswith("diff --git "):
            finish_hunk()
            current = None
            path = None
            continue
        if in_hunk:
            found = HUNK.match(line)
            if found:
                finish_hunk()
                start_hunk(found)
                continue
            if line.startswith("-"):
                current[1].append((old, line[1:]))
                old += 1
                old_left -= 1
            elif line.startswith("+"):
                current[2].append((new, line[1:]))
                new += 1
                new_left -= 1
            elif line.startswith(" "):
                old += 1
                new += 1
                old_left -= 1
                new_left -= 1
            elif line.startswith("\\"):
                continue
            else:
                raise DiffError(f"unexpected line in a hunk of {path!r}: {line[:60]!r}")
            if old_left < 0 or new_left < 0:
                raise DiffError(f"hunk of {path!r} has more lines than its header")
            continue
        if line.startswith("--- "):
            name = line[4:]
            if name.endswith("\t"):
                name = name[:-1]
            current = None
            if name == "/dev/null":
                path = None
            else:
                path = unquote_path(name)
                if path.startswith("a/"):
                    path = path[2:]
                current = [path, [], []]
                files.append(current)
            continue
        if line.startswith("+++ "):
            name = line[4:]
            if name.endswith("\t"):
                name = name[:-1]
            if current is None and name != "/dev/null":
                path = unquote_path(name)
                if path.startswith("b/"):
                    path = path[2:]
                current = [path, [], []]
                files.append(current)
            continue
        found = HUNK.match(line)
        if found:
            if current is None:
                raise DiffError(f"a hunk without a file header: {line[:60]!r}")
            start_hunk(found)
    finish_hunk()
    return [(p, r, a) for p, r, a in files if r or a]


def is_binary(data):
    return data is not None and b"\0" in data[:8000]


def count_lines(repo, base, head, product_order, files, base_files, head_files, binary, special):
    """(added, removed): product lines per commit. A physical line counts at most once."""
    product_set = set(product_order)
    blamer = Blamer(repo)
    base_lines = []
    for path in files:
        if path in base_files and path not in binary:
            base_lines.extend(blamer.lines(base, path))
    head_lines = []
    for path in files:
        if path in head_files and path not in binary:
            head_lines.extend(blamer.lines(head, path))
    base_keys = {key for key, _text in base_lines}
    head_keys = {key for key, _text in head_lines}

    added = {}
    removed = {}
    for path in files:
        if path not in binary:
            continue
        if path in head_files:
            last = git(repo, "log", "-1", "--format=%H", head, "--", path).strip()
            if last in product_set:
                added[last] = added.get(last, 0) + 1
        elif path in base_files:
            gone = git(repo, "log", "-1", "--diff-filter=D", "--format=%H", head,
                       "--", path).strip()
            if gone in product_set:
                removed[gone] = removed.get(gone, 0) + 1

    last_remover = {}
    restored = set()
    by_commit = {}
    by_path = {}
    for sha in product_order:
        parent = git(repo, "rev-parse", f"{sha}^", check=False).strip()
        if not parent:
            continue
        text = git(repo, "diff", "--no-renames", "-U0", "--no-color", parent, sha)
        for path, old_lines, new_lines in parse_diff(text):
            if not is_product(path, special) or path in binary:
                continue
            keys = blamer.keys(parent, path) if old_lines else []
            for old, content in old_lines:
                if not 0 < old <= len(keys):
                    raise ScriptError(f"removed line {old} is outside {parent}:{path}")
                key = keys[old - 1]
                if key not in base_keys:
                    continue
                last_remover[key] = sha
                by_commit.setdefault((sha, content), []).append(key)
                by_path.setdefault((path, content), []).append(key)
            for _new, content in new_lines:
                for index, label in ((by_commit, (sha, content)),
                                     (by_path, (path, content))):
                    bucket = index.get(label) or []
                    while bucket:
                        key = bucket.pop()
                        if key in last_remover and key not in restored:
                            restored.add(key)
                            break

    for key, _text in head_lines:
        if key[0] in product_set:
            added[key[0]] = added.get(key[0], 0) + 1

    head_total = {}
    head_from_base = {}
    for key, content in head_lines:
        head_total[content] = head_total.get(content, 0) + 1
        if key in base_keys:
            head_from_base[content] = head_from_base.get(content, 0) + 1
    need = {}
    for key, content in base_lines:
        if key not in head_keys:
            need.setdefault(content, []).append(key)
    for content, keys in need.items():
        available = max(0, head_total.get(content, 0) - head_from_base.get(content, 0))
        keys.sort(key=lambda k: (k not in restored, k not in last_remover))
        for key in keys:
            if available:
                available -= 1
                continue
            sha = last_remover.get(key)
            if sha:
                removed[sha] = removed.get(sha, 0) + 1
    return added, removed


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--track", required=True)
    ap.add_argument("--phase")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--track-base")
    ap.add_argument("--for", dest="role", required=True, choices=FOR_ROLES)
    ap.add_argument("--lane", choices=("light", "standard", "full"))
    ap.add_argument("--routes-config",
                    default=os.environ.get("RA_QUOTA_ROUTES",
                                           os.path.expanduser("~/.config/ra-quota/routes.json")))
    ap.add_argument("--ledger",
                    default=os.environ.get("RA_QUOTA_OUTCOMES",
                                           os.path.expanduser("~/.local/state/ra-quota/outcomes.sqlite")))
    ap.add_argument("--duels",
                    default=os.path.expanduser("~/.local/state/ra-quota/duels/duels.sqlite"))
    ap.add_argument("--strict", action="store_true")
    args = ap.parse_args(argv)
    try:
        return share(args)
    except ScriptError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2


def share(args):
    repo = Path(args.repo).resolve()
    if not re.fullmatch(TRACK_ID, args.track):
        print(f"--track {args.track!r} is not a track id", file=sys.stderr)
        return 2
    if not (repo / ".git").exists() and git(repo, "rev-parse", "--git-dir", check=False) == "":
        print(f"not a git repository: {repo}", file=sys.stderr)
        return 2
    head = git(repo, "rev-parse", args.head).strip()
    config = load_json(args.routes_config) or {}
    families = Families(config)
    ledger = Ledger(args.ledger)
    duels = Duels(args.duels)
    number = phase_number(args.phase)

    # measure_lanes is the one copy of the lane rules: metadata and --lane can only raise.
    answer = measure_lanes.assess(repo, args.track, requested=args.lane, head=head)
    lane = "full" if answer["sample"] else answer["lane"]
    meta = load_json(Path(repo, "measure", "tracks", args.track, "metadata.json"))
    if args.lane == lane:
        lane_source = "--lane"
    elif isinstance(meta, dict) and meta.get("lane") == lane:
        lane_source = "metadata.json"
    else:
        lane_source = "sample" if answer["sample"] else "files"

    if args.role == "final-acceptance":
        base = script_base(repo, args.track, head, args.track_base)
    else:
        base = (phase_base(repo, args.track, args.phase) if args.phase else None) \
            or script_base(repo, args.track, head, args.track_base)
    if not base:
        print(f"no base commit for track {args.track}", file=sys.stderr)
        return 2

    # A mode at any commit of the range counts, as for `card-type`.
    history = raw_changes(repo, "log", "--diff-merges=separate", "--no-show-signature", "--format=", f"{base}..{head}")
    if history is None:
        raise ScriptError(f"git cannot list the file modes of {base}..{head}")
    special = {path for odd, path in history if odd}
    commits = product_commits(repo, base, head, args.track, special)
    product_order = [sha for sha, _body, _files in commits]
    files = sorted({name for _sha, _body, names in commits for name in names})
    base_files = set(git(repo, "ls-tree", "-r", "--name-only", "-z", base).split("\0"))
    head_files = set(git(repo, "ls-tree", "-r", "--name-only", "-z", head).split("\0"))

    binary = set()
    for path in files:
        if path in head_files and is_binary(git_bytes(repo, "cat-file", "blob", f"{head}:{path}")):
            binary.add(path)
        elif path in base_files and is_binary(git_bytes(repo, "cat-file", "blob", f"{base}:{path}")):
            binary.add(path)

    added, removed = count_lines(repo, base, head, product_order, files,
                                 base_files, head_files, binary, special)
    total = sum(added.values()) + sum(removed.values())
    reasons = {}
    forced = set()
    family_added = {}
    family_removed = {}
    extra_routes = []
    unknown = []

    records = run_evidence(repo, args.track)
    for sha, body, _files in commits:
        short = sha[:8]
        counted = False
        claims = []
        for run_id, source in runs_of_commit(sha, body, records, ledger):
            run = ledger.run(run_id)
            if run is None or run["role"] not in AUTHOR_ROLES:
                continue
            if duels.not_shipped(run_id):
                continue
            counted = True
            why = f"{run['role']} run {run_id} wrote commit {short} ({source})"
            fam = families.of(run["route"])
            claims.append((source_level(source), fam))
            if fam is None:
                if run["route"] not in extra_routes:
                    extra_routes.append(run["route"])
                unknown.append(f"UNKNOWN: family of {run['route']} ({why})")
                continue
            reasons.setdefault(fam, []).append(why)
        if not counted and (added.get(sha, 0) or removed.get(sha, 0)):
            unknown.append(f"UNKNOWN: author of product commit {short} (no Green run found)")
        if claims:
            best = min(level for level, _fam in claims)
            winners = []
            for level, fam in claims:
                if level == best and fam is not None and fam not in winners:
                    winners.append(fam)
            for fam in winners:
                family_added[fam] = family_added.get(fam, 0) + added.get(sha, 0)
                family_removed[fam] = family_removed.get(fam, 0) + removed.get(sha, 0)

    def identity(route, why):
        fam = families.of(route)
        if fam is None:
            unknown.append(f"UNKNOWN: family of {route} ({why})")
            return
        reasons.setdefault(fam, []).append(why)
        forced.add(fam)

    if args.role == "review-b":
        a = latest_route(repo, args.track, "review-a", number, ledger)
        if a and a["route"]:
            identity(a["route"], f"Review A run {a['run']}")
        else:
            unknown.append("UNKNOWN: Review A family (no review-a result file)")
    if args.role == "final-acceptance":
        for role in ("review-a", "phase-acceptance"):
            found = latest_route(repo, args.track, role, None, ledger)
            if found and found["route"]:
                identity(found["route"], f"{role} run {found['run']}")
            else:
                unknown.append(f"UNKNOWN: {role} family (no result file)")

    family_lines = {fam: family_added.get(fam, 0) + family_removed.get(fam, 0)
                    for fam in reasons}

    def excluded(fam):
        if fam in forced:
            return True
        n = family_lines.get(fam, 0)
        if args.role in ("phase-acceptance", "final-acceptance") and lane != "full":
            return total > 0 and n * 10 >= total
        return n > 0

    names = sorted(reasons)
    parts = [f"--not-family {fam}" for fam in names if excluded(fam)]
    parts += [f"--exclude-route {route}" for route in extra_routes]
    print("EXCLUDE: " + " ".join(parts))
    print(f"LANE: {lane} ({lane_source})")
    for fam in names:
        n = family_lines.get(fam, 0)
        percent = f"{100.0 * n / total:.1f}" if total else "0.0"
        verdict = "EXCLUDED" if excluded(fam) else "allowed"
        print(f"  {fam}: {n} of {total} lines ({percent}%), "
              f"{family_added.get(fam, 0)} added surviving, "
              f"{family_removed.get(fam, 0)} removed still gone: {verdict}; "
              + "; ".join(reasons[fam]))
    for line in unknown:
        print(line)
    return 1 if (args.strict and unknown) else 0


if __name__ == "__main__":
    sys.exit(main())
