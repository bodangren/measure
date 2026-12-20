#!/usr/bin/env python3
"""Compute the model families that a Measure role must not use, by the rule only.

Usage:
  measure_exclusions.py --repo . --track TRACK [--phase "Phase 2"] [--head SHA]
                        --for phase-acceptance|final-acceptance|review-a|review-b|review-c|adversarial
                        [--routes-config PATH] [--ledger PATH] [--duels PATH] [--strict]

The rule (SKILL.md, Model Selection):
  - Acceptance, review, and adversarial roles never use a family that wrote product code
    in the reviewed diff (Green, Green-owned coder). Red wrote only tests and may accept.
  - Review B differs from Review A.
  - Final acceptance differs from Review A and from phase acceptance.

Output: one line `EXCLUDE: --not-family a --not-family b`, then one reason line for each
family. An author whose family is unknown prints as UNKNOWN with its commit. The script
never guesses. A route without a known family goes into the line as `--exclude-route R`.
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


def git(repo, *args, check=True):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                          text=True)
    if check and done.returncode != 0:
        raise SystemExit(f"git {' '.join(args)}: {done.stderr.strip()}")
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
        files = git(repo, "show", "--no-renames", "--name-only", "--format=", sha).split()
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


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=".")
    ap.add_argument("--track", required=True)
    ap.add_argument("--phase")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--for", dest="role", required=True, choices=FOR_ROLES)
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

    if args.role == "final-acceptance":
        base = track_base(repo, args.track, head)
    else:
        base = (phase_base(repo, args.track, args.phase) if args.phase else None) \
            or track_base(repo, args.track, head)
    if not base:
        print(f"no base commit for track {args.track}", file=sys.stderr)
        return 2

    reasons = {}
    extra_routes = []
    unknown = []

    def add_family(route, why):
        fam = families.of(route)
        if fam is None:
            if route not in extra_routes:
                extra_routes.append(route)
            unknown.append(f"UNKNOWN: family of {route} ({why})")
            return
        reasons.setdefault(fam, []).append(why)

    records = run_evidence(repo, args.track)
    for sha, body, _files in product_commits(repo, base, head, args.track):
        short = sha[:8]
        counted = False
        for run_id, source in runs_of_commit(sha, body, records, ledger):
            run = ledger.run(run_id)
            if run is None or run["role"] not in AUTHOR_ROLES:
                continue
            if duels.not_shipped(run_id):
                continue
            counted = True
            add_family(run["route"], f"{run['role']} run {run_id} wrote commit {short} ({source})")
        if not counted:
            unknown.append(f"UNKNOWN: author of product commit {short} (no Green run found)")

    if args.role == "review-b":
        a = latest_route(repo, args.track, "review-a", number, ledger)
        if a and a["route"]:
            add_family(a["route"], f"Review A run {a['run']}")
        else:
            unknown.append("UNKNOWN: Review A family (no review-a result file)")
    if args.role == "final-acceptance":
        for role in ("review-a", "phase-acceptance"):
            found = latest_route(repo, args.track, role, None, ledger)
            if found and found["route"]:
                add_family(found["route"], f"{role} run {found['run']}")
            else:
                unknown.append(f"UNKNOWN: {role} family (no result file)")

    parts = [f"--not-family {fam}" for fam in sorted(reasons)]
    parts += [f"--exclude-route {route}" for route in extra_routes]
    print("EXCLUDE: " + " ".join(parts))
    for fam in sorted(reasons):
        print(f"  {fam}: " + "; ".join(reasons[fam]))
    for line in unknown:
        print(line)
    return 1 if (args.strict and unknown) else 0


if __name__ == "__main__":
    sys.exit(main())
