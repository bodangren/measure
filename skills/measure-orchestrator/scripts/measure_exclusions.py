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
  - A family's share is the product lines it added that survive at HEAD plus the base
    product lines it removed that are still gone, over all such lines. A moved or
    reformatted line is neither added nor removed.
  - Lane light and lane standard allow a share under 10 % for phase and final acceptance.
    Lane full excludes any share above 0. A missing lane counts as full.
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

FOR_ROLES = ("phase-acceptance", "final-acceptance", "review-a", "review-b",
             "review-c", "adversarial")
AUTHOR_ROLES = {"green", "coder", "jr-green", "mid-green", "fix"}
CANONICAL = ("deepseek", "glm", "kimi", "grok", "minimax", "doubao", "openai",
             "claude", "nvidia", "stepfun", "qwen")
FAMILY_TOKENS = ("deepseek", "minimax", "glm", "kimi", "grok", "qwen",
                 "stepfun", "doubao", "claude", "mimo", "muse")
TESTISH = re.compile(
    r"(^|/)(tests?|__tests__|fixtures?|spec|e2e)(/|$)|\.(test|spec)\.|_test\.|test_[^/]*$")
NONPRODUCT = re.compile(r"^(measure/|docs?/|\.github/)|\.(md|txt|log)$")
SHA = re.compile(r"\b[0-9a-f]{7,40}\b")
RUN = re.compile(r"\b(?:run(?:_id)?[ :=#]+)(\d{3,})\b", re.I)
HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
LINE = re.compile(r"^([0-9a-f]{40,64}) (\d+) (\d+)(?: (\d+))?$")


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          text=True)
    if check and done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {done.stderr.strip()}")
    return done.stdout


def git_bytes(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    return done.stdout if done.returncode == 0 else None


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


def track_base(repo, track, head):
    out = git(repo, "log", "--format=%H", f"--grep=track_id: {track}", head,
              check=False).split()
    if not out:
        return None
    oldest = out[-1]
    parent = git(repo, "rev-parse", f"{oldest}^", check=False).strip()
    return parent or oldest


def product_commits(repo, base, head, track):
    log = git(repo, "log", "--reverse", "--format=%H%x1f%B%x1e", f"{base}..{head}")
    rows = []
    for chunk in log.split("\x1e"):
        chunk = chunk.strip("\n")
        if not chunk:
            continue
        sha, _, body = chunk.partition("\x1f")
        rows.append((sha.strip(), body))
    rows = [r for r in rows if f"track_id: {track}" in r[1]]
    out = []
    for sha, body in rows:
        names = git(repo, "show", "--no-renames", "--name-only", "-z",
                    "--format=", sha).split("\0")
        files = [name for name in names if name]
        product = [f for f in files if not TESTISH.search(f) and not NONPRODUCT.search(f)]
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


def parse_blame(text):
    """(origin commit, origin path, origin line) of each blamed line, in file order."""
    keys = []
    pending = []
    path = None
    for line in text.splitlines():
        if line.startswith("\t"):
            if pending:
                sha, origin = pending.pop(0)
                keys.append((sha, path, origin))
            continue
        head = LINE.match(line)
        if head:
            pending.append((head.group(1), int(head.group(2))))
            continue
        if line.startswith("filename "):
            path = unquote_path(line[len("filename "):])
    return keys


class Blamer:
    def __init__(self, repo):
        self.repo = repo
        self.cache = {}

    def keys(self, rev, path):
        key = (rev, path)
        if key not in self.cache:
            text = git(self.repo, "blame", "-w", "-M", "-C", "--porcelain", rev,
                       "--", path, check=False)
            self.cache[key] = parse_blame(text)
        return self.cache[key]


def removed_lines(text):
    """(path, old line number) of each removed line of a --no-renames -U0 diff."""
    out = []
    path = None
    old = 0
    in_hunk = False
    for line in text.splitlines():
        if line.startswith("diff --git "):
            in_hunk = False
            continue
        if line.startswith("--- "):
            name = line[4:].strip()
            path = None if name == "/dev/null" else unquote_path(name)
            if path and path.startswith("a/"):
                path = path[2:]
            continue
        found = HUNK.match(line)
        if found:
            old = int(found.group(1))
            in_hunk = True
            continue
        if not in_hunk:
            continue
        if line.startswith("-"):
            if path is not None:
                out.append((path, old))
            old += 1
        elif line.startswith(" "):
            old += 1
    return out


def is_binary(data):
    return data is not None and b"\0" in data[:8000]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--track", required=True)
    ap.add_argument("--phase")
    ap.add_argument("--head", default="HEAD")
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

    repo = Path(args.repo).resolve()
    if not (repo / ".git").exists() and git(repo, "rev-parse", "--git-dir", check=False) == "":
        print(f"not a git repository: {repo}", file=sys.stderr)
        return 2
    head = git(repo, "rev-parse", args.head).strip()
    config = load_json(args.routes_config) or {}
    families = Families(config)
    ledger = Ledger(args.ledger)
    duels = Duels(args.duels)
    number = phase_number(args.phase)

    lane = args.lane
    lane_source = "--lane"
    if lane is None:
        meta = load_json(Path(repo, "measure", "tracks", args.track, "metadata.json"))
        value = meta.get("lane") if isinstance(meta, dict) else None
        if value in ("light", "standard", "full"):
            lane = value
            lane_source = "metadata.json"
        else:
            lane = "full"
            lane_source = "default"

    if args.role == "final-acceptance":
        base = track_base(repo, args.track, head)
    else:
        base = (phase_base(repo, args.track, args.phase) if args.phase else None) \
            or track_base(repo, args.track, head)
    if not base:
        print(f"no base commit for track {args.track}", file=sys.stderr)
        return 2

    commits = product_commits(repo, base, head, args.track)
    product_order = [sha for sha, _body, _files in commits]
    product_set = set(product_order)
    files = sorted({name for _sha, _body, names in commits for name in names})
    base_files = set(git(repo, "ls-tree", "-r", "--name-only", "-z", base).split("\0"))
    head_files = set(git(repo, "ls-tree", "-r", "--name-only", "-z", head).split("\0"))

    binary = set()
    for path in files:
        if path in head_files and is_binary(git_bytes(repo, "cat-file", "blob", f"{head}:{path}")):
            binary.add(path)
        elif path in base_files and is_binary(git_bytes(repo, "cat-file", "blob", f"{base}:{path}")):
            binary.add(path)

    blamer = Blamer(repo)
    base_keys = set()
    for path in files:
        if path in base_files and path not in binary:
            base_keys.update(blamer.keys(base, path))
    head_keys = set()
    head_order = []
    for path in files:
        if path in head_files and path not in binary:
            for key in blamer.keys(head, path):
                head_keys.add(key)
                head_order.append(key)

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

    for sha in product_order:
        parent = git(repo, "rev-parse", f"{sha}^", check=False).strip()
        if not parent:
            continue
        for path, old in removed_lines(git(repo, "diff", "--no-renames", "-U0",
                                           parent, sha)):
            if TESTISH.search(path) or NONPRODUCT.search(path) or path in binary:
                continue
            keys = blamer.keys(parent, path)
            if not 0 < old <= len(keys):
                continue
            if keys[old - 1] in base_keys and keys[old - 1] not in head_keys:
                removed[sha] = removed.get(sha, 0) + 1

    for key in head_order:
        if key[0] in product_set:
            added[key[0]] = added.get(key[0], 0) + 1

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
        claimed = []
        for run_id, source in runs_of_commit(sha, body, records, ledger):
            run = ledger.run(run_id)
            if run is None or run["role"] not in AUTHOR_ROLES:
                continue
            if duels.not_shipped(run_id):
                continue
            counted = True
            why = f"{run['role']} run {run_id} wrote commit {short} ({source})"
            fam = families.of(run["route"])
            if fam is None:
                if run["route"] not in extra_routes:
                    extra_routes.append(run["route"])
                unknown.append(f"UNKNOWN: family of {run['route']} ({why})")
                continue
            reasons.setdefault(fam, []).append(why)
            claimed.append(fam)
        if not counted and (added.get(sha, 0) or removed.get(sha, 0)):
            unknown.append(f"UNKNOWN: author of product commit {short} (no Green run found)")
        for fam in sorted(set(claimed)):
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
