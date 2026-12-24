#!/usr/bin/env python3
"""Deterministic prerequisite check for Measure gates.

The orchestrator runs this check before it dispatches a gate. The check reads
the gate result files of one track and phase, and decides if each prerequisite
result exists, passes, and is bound to the head that the gate will audit.

Usage:
  measure_prereq.py --repo . --track TRACK --phase "Phase 6" [--head SHA]
                    [--for phase-acceptance|review-a|review-b|review-c|adversarial|final-acceptance]
                    [--strict-binding] [--sensitive-fix] [--json-out PATH]
                    [--flake-test NAME --flake-command CMD] [--close-on-green]

The lane of the card (measure_lanes.py) sets the required reviews and acceptances.

A pass stays valid while later commits change no file that it read and add no other
change of the card, except a fix of a failed result (binding `standing`). Review B
does not stand when the fix changes a sensitive path.

A failed project gate passes only under the flake rule: `--flake-test` and `--flake-command`.

`--close-on-green` closes a phase or final acceptance that passed every criterion and failed
only a project gate. Its result holds `status: fail`, `criteria_all_pass: true`, and
`machine_check_only: {"checks": [gate keys], "files": [paths]}`; each blocking finding names
a listed gate. After the repair and green gates, the script writes the passing result.
The results at the nearest audited head must agree; file time chooses nothing. A repair that
changes a test, a gate setting, or the spec takes a normal acceptance. So does a close run
that leaves a test file out: `--exclude`, or a gate command that drops one.

After round 2, a line under the phase heading in plan.md moves a failed result to a
card: `- Carried <role> at <head>: <card> (no access, data, or user-step fault)`.
The last line then reads `PREREQ PASS carried: <role> to <card>`.

Output: one JSON object, then one last line: `PREREQ PASS` or `PREREQ FAIL: <item and fix>`.
Exit codes: 0 pass, 1 fail, 2 usage or repository error.
"""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import io
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also with `python3 -I`
import measure_flake as flake  # noqa: E402 - the text rules of the flake rule
import measure_interphase_checks as mic  # noqa: E402 - the gate code and the record paths
import measure_lanes as lanes  # noqa: E402 - the one copy of the lane rules
from measure_interphase_checks import is_measure_record  # noqa: E402 - the one definition of a record path
from measure_lanes import phase_token, plan_phases, scope_paths, sensitive_path  # noqa: E402

# A duel side b result file (the path of agents/measure-orchestrator.md, ROLE-duel-SHORTHEAD.json) is ignored.
DUEL_SIDE_B_GLOB = "*-duel-*.json"

ROLES = ("review-a", "review-b", "review-c", "adversarial-testing", "ux-browser-review")
ROLE_LABEL = {
    "review-a": "Review A",
    "review-b": "Review B",
    "review-c": "Review C",
    "adversarial-testing": "Adversarial testing",
    "ux-browser-review": "UX browser review",
    "phase-acceptance": "Phase acceptance",
}
STRATEGY_COLUMN = {
    "review-a": "review a",
    "review-b": "review b",
    "review-c": "review c",
    "adversarial-testing": "adversarial",
    "ux-browser-review": "ux",
}
DEFAULT_REQUIRED = {"review-a": True, "review-b": True, "review-c": True, "adversarial-testing": False, "ux-browser-review": False}
FOR_ROLES = {
    "review-a": (),
    "review-b": (),
    "review-c": (),
    # The adversarial pass starts with the reviews on the Green HEAD, so it
    # needs no prerequisite result of its own.
    "adversarial": (),
    "phase-acceptance": ROLES,
    "final-acceptance": (),
}
GATE_KEYS = ("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS")
TRACK_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
TEST_FOLDERS = frozenset(("tests", "test", "__tests__", "__snapshots__", "fixtures", "testdata"))
# An option of a runner that leaves files out, with its value.
LEFT_OUT_RE = re.compile(r"(?<![\w-])--(?:exclude|ignore|ignore-glob|deselect|testPathIgnorePatterns|test-skip-pattern)(?![\w-])[= ]?[^\s;&|\"']*")
RUNNER_OPTION_VARS = ("PYTEST_ADDOPTS", "NODE_OPTIONS")
# The package, build, test, and lint settings that lanes.LINT_RE does not name.
GATE_SETTING_RE = re.compile(
    r"(^|/)(package\.json|(gnu)?makefile|justfile|taskfile\.ya?ml|pyproject\.toml|setup\.cfg|tox\.ini|noxfile\.py"
    r"|pytest\.ini|conftest\.py|cargo\.toml|deno\.jsonc?|turbo\.json|nx\.json|composer\.json|[jt]sconfig[^/]*\.json"
    r"|(jest|vitest|vite|playwright|cypress|karma|babel|webpack)\.(config|workspace)[^/]*"
    r"|\.(mocharc|babelrc|coveragerc|pylintrc|rspec)[^/]*|pylintrc|\.?mypy\.ini|clippy\.toml|\.golangci\.ya?ml"
    r"|phpunit\.xml(\.dist)?)$", re.IGNORECASE)
HARD_FIELDS = ("test_strategy_violations", "live_contract_violations", "prod_wiring_violations", "route_parity_violations")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
CARRIED_RE = re.compile(rf"- Carried ({'|'.join((*ROLES, 'phase-acceptance'))}) at ([0-9a-f]{{7,40}}): `?([A-Za-z0-9_.-]+)`? \((no access, data, or user-step fault|no access or data fault)\)")
# The statement before lanes (2026-12-23). A card that was in work then keeps its lines.
OLD_FAULT_LINE = "no access or data fault"
LANE_RULES_DATE = "2026-12-25"  # the day after lanes go live
# Failed product states before findings move to a card: the first review and the second round.
ROUND_LIMIT_STATES = 2


class RepoError(Exception):
    pass


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run git. A `-z` listing keeps each name as git has it."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    try:
        text = done.stdout.decode("utf-8")  # strict: a name that is not UTF-8 stops the check
    except UnicodeDecodeError as exc:
        exc.listed_names = args[0] == "status" or "-z" in args and not any("%B" in arg for arg in args)  # no message text
        raise
    if "-z" not in args:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return subprocess.CompletedProcess(done.args, done.returncode, text, done.stderr.decode("utf-8", "replace"))


def resolve(repo: Path, ref: str) -> str | None:
    if not isinstance(ref, str) or not (SHA_RE.match(ref.strip().lower()) or ref.strip() == "HEAD"):
        return None
    proc = git(repo, "rev-parse", "--verify", "--quiet", f"{ref.strip()}^{{commit}}")
    return proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", older, newer).returncode == 0


def tree_changes(repo: Path, older: str, newer: str) -> list[tuple[bool, str]] | None:
    """(a side has an executable or link mode, path) for each path that differs between two trees; None when git fails.

    A tree diff sees an edit made inside a merge, which `git log --name-only` hides.
    """
    return mic.raw_changes(repo, "diff", "--ignore-submodules=none", older, newer, "--")


def tree_paths(repo: Path, older: str, newer: str) -> list[str] | None:
    """The paths that differ between two trees; None when git fails."""
    changed = tree_changes(repo, older, newer)
    return None if changed is None else [path for _special, path in changed]


def product_paths(repo: Path, track: str, older: str, newer: str, strict: bool = False) -> list[str] | None:
    """The paths beyond measure/ records that differ between two trees; None when git fails."""
    changed = tree_changes(repo, older, newer)
    return None if changed is None else sorted(path for special, path in changed if not allowed_path(path, strict, special))


def allowed_path(path: str, strict: bool, special: bool) -> bool:
    """A record that never breaks a binding: a run artifact, or (not strict) a measure/ record.

    A file with an executable or link mode is code, as for `card-type`: it is no record.
    """
    return path.startswith("measure/runs/") or (not strict and not special and is_measure_record(path))


def short(sha: str | None) -> str:
    return sha[:8] if sha else "none"


def canon_role(raw: object, filename: str) -> str | None:
    for text in (raw, filename):
        if not isinstance(text, str):
            continue
        low = text.lower().replace("_", "-").replace(" ", "-")
        low = low.removeprefix("measure-")
        if low.startswith("phase-acceptance"):
            return "phase-acceptance"
        if low.startswith("final-acceptance"):
            return "final-acceptance"
        for key, role in (("review-a", "review-a"), ("review-b", "review-b"), ("review-c", "review-c"), ("adversarial", "adversarial-testing"), ("ux", "ux-browser-review")):
            if low.startswith(key):
                return role
    return None


def strategy_applicability(strategy: Path, token: str | None) -> dict[str, bool]:
    result: dict[str, bool] = {}
    if token is None or not strategy.exists():
        return result
    header: list[str] | None = None
    for line in strategy.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not line.lstrip().startswith("|"):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        lowered = [cell.lower() for cell in cells]
        if "review a" in lowered:
            header = lowered
            continue
        if header is None or len(cells) != len(header):
            continue
        if phase_token(cells[0]) != token:
            continue
        for role, column in STRATEGY_COLUMN.items():
            if column in header:
                cell = lowered[header.index(column)]
                result[role] = not (cell.startswith("not applicable") or cell in {"n/a", "none", "-"})
        break
    return result


def audit_pass(payload: dict) -> tuple[bool, str]:
    if payload.get("status") != "pass":
        return False, f"verdict is {payload.get('status')!r}"
    if payload.get("blocking_findings"):
        return False, "blocking_findings is not empty"
    for field in HARD_FIELDS:
        if payload.get(field):
            return False, f"{field} is not empty"
    return True, "pass"


def load_results(repo: Path, track: str) -> list[dict]:
    folder = repo / "measure" / "runs" / track
    results: list[dict] = []
    if not folder.is_dir():
        return results
    for path in sorted(folder.glob("*.json")):
        try:
            path.name.encode("utf-8")
        except UnicodeEncodeError:
            raw = os.fsencode(path.name)
            raise RepoError(f"not UTF-8: {raw[-80:]!r}. Fix: use a UTF-8 name and UTF-8 file content; a name that an earlier commit holds needs a person")
        if fnmatch.fnmatchcase(path.name, DUEL_SIDE_B_GLOB):
            continue  # a duel side b result ranks a route and never decides (ROLE-duel-SHORTHEAD.json)
        entry: dict = {"file": str(path.relative_to(repo)), "mtime": path.stat().st_mtime, "payload": None, "error": None}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:  # ValueError also covers content that is not UTF-8
            entry["error"] = f"invalid JSON: {exc}"
            payload = None
        if isinstance(payload, dict):
            entry["payload"] = payload
        elif entry["error"] is None:
            entry["error"] = "not a JSON object"
        entry["role"] = canon_role(payload.get("role") if isinstance(payload, dict) else None, path.name)
        results.append(entry)
    return results


def card_changes(repo: Path, track: str, older: str, newer: str, phase_base: str | None, strict: bool = False,
                 new_tests: bool = True) -> list[str] | None:
    """The product paths between two heads that change what a result at `older` read, or add to the card.

    A test file counts like other files. With `new_tests` False, a test file that did not
    exist at `older` does not count: the adversarial pass of lane full adds it, and phase
    acceptance reads it. Another card's commit on another file does not count. With no
    scope answer, each path counts.
    """
    changed = product_paths(repo, track, older, newer, strict)
    if changed and not new_tests:
        changed = [path for path in changed
                   if not (lanes.TEST_RE.search(path) and git(repo, "cat-file", "-e", f"{older}:{path}").returncode != 0)]
    if not changed or strict or phase_base is None or not is_ancestor(repo, phase_base, older):
        return changed
    read = scope_paths(repo, track, phase_base, older)
    since = scope_paths(repo, track, older, newer)
    if read is None or since is None:
        return changed
    # `track-scope` gives lines, so it cannot carry a name with a line break: such a name always counts.
    return [path for path in changed if path in read or path in since or "\n" in path or "\r" in path]


def bind(repo: Path, track: str, audited: object, head: str, strict: bool, phase_base: str | None = None, new_tests: bool = True) -> dict:
    """How a result's audited head relates to the head under check."""
    sha = resolve(repo, audited) if isinstance(audited, str) else None
    if sha is None:
        return {"kind": "unbound", "audited": audited, "detail": "audited_head_sha is missing or does not resolve to a commit"}
    if sha == head:
        return {"kind": "exact", "audited": sha}
    if not is_ancestor(repo, sha, head):
        return {"kind": "not-ancestor", "audited": sha, "detail": f"{short(sha)} is not an ancestor of {short(head)}"}
    bad = card_changes(repo, track, sha, head, phase_base, strict, new_tests)
    if bad is None:
        return {"kind": "diff", "audited": sha, "paths": [], "detail": f"git cannot compare {short(sha)} and {short(head)}"}
    if bad:
        return {"kind": "diff", "audited": sha, "paths": bad, "detail": f"{short(sha)} to {short(head)} changes {len(bad)} path(s) beyond measure/ records: {', '.join(bad[:5])}"}
    return {"kind": "ancestor-ok", "audited": sha, "detail": f"{short(sha)} to {short(head)} changes no file that the result read and adds no other change of the card"}


def distance(repo: Path, audited: object, head: str) -> int:
    if not isinstance(audited, str):
        return 10**9
    proc = git(repo, "rev-list", "--count", f"{audited}..{head}")
    return int(proc.stdout.strip()) if proc.returncode == 0 and proc.stdout.strip().isdigit() else 10**9


def phase_results(results: list[dict], track: str, token: str | None, only: bool = False) -> list[dict]:
    """The results of a phase. With `only` False, a result that names no phase also counts."""
    mine = []
    for entry in results:
        payload = entry["payload"]
        if payload is None:
            continue
        if isinstance(payload.get("track"), str) and payload["track"] != track:
            continue
        if token is not None:
            named = phase_token(str(payload.get("phase") or ""))
            if named != token and (only or named is not None):
                continue
        mine.append(entry)
    return mine


def failed_result(entry: dict) -> bool:
    """A review or acceptance result that sends work back to Green."""
    payload = entry["payload"]
    if entry["role"] not in (*ROLES, "phase-acceptance") or entry.get("carried"):
        return False
    return payload.get("status") == "fail" or any(payload.get(field) for field in ("blocking_findings", *HARD_FIELDS))


def audited_head(repo: Path, entry: dict) -> str | None:
    return resolve(repo, entry["payload"].get("audited_head_sha") or entry["payload"].get("audited_head"))


def paths_outside_records(repo: Path, older: str, newer: str) -> list[str] | None:
    """The paths that differ between two trees and are no measure/ record, also tests; None when git fails."""
    changed = tree_changes(repo, older, newer)
    return None if changed is None else [path for special, path in changed if special or not is_measure_record(path)]


def failed_states(repo: Path, track: str, upto: str, phase: list[dict]) -> int:
    """The code states up to a head that have a failed result: the first review and each failed fix round."""
    heads = {audited_head(repo, e) for e in phase if failed_result(e)}
    ordered = sorted((sha for sha in heads if sha and is_ancestor(repo, sha, upto)), key=lambda sha: -distance(repo, sha, upto))
    states: list[str] = []
    for sha in ordered:
        if states:
            changed = paths_outside_records(repo, states[-1], sha)
            own = scope_paths(repo, track, states[-1], sha) if changed else None
            if not (changed if own is None else own.intersection(changed)):
                continue
        states.append(sha)
    return len(states)


def changed_since_fork(repo: Path, other: str, head: str, paths: list[str]) -> list[str]:
    """The paths that HEAD changed since it forked from the head of a result on another branch.

    A change that only the other branch holds is no work of HEAD. A rewritten commit stays
    visible: HEAD holds its change since the fork. With no fork point, each path counts.
    """
    forks = git(repo, "merge-base", "--all", other, head)
    own = [tree_paths(repo, fork, head) for fork in forks.stdout.split()] if forks.returncode == 0 else []
    if not own or None in own:
        return paths
    held = {path for changed in own for path in changed}
    return [path for path in paths if path in held]


def sensitive_after_result(repo: Path, track: str, head: str, phase: list[dict], phase_base: str | None = None) -> bool:
    """True when a sensitive path changed after a head that a result of the phase audited.

    A failed result with no audited head counts as such a change: nothing shows what its fix changed.
    """
    for entry in phase:
        if entry["role"] not in (*ROLES, "phase-acceptance"):
            continue
        sha = audited_head(repo, entry)
        if sha is None:
            if failed_result(entry):
                return True
            continue
        changed = card_changes(repo, track, sha, head, phase_base)
        if changed and not is_ancestor(repo, sha, head):
            changed = changed_since_fork(repo, sha, head, changed)
        if changed is None or any(sensitive_path(path) for path in changed):
            return True
    return False


def committed_day(repo: Path, plan_text: str, track: str, line: str) -> str:
    """The day of the commit that wrote a plan line; an uncommitted line is new."""
    for folder in ("tracks", "archive"):
        rel = f"measure/{folder}/{track}/plan.md"
        blame = git(repo, "blame", "--line-porcelain", "--", rel)
        if blame.returncode != 0:
            continue
        stamp, sha = 0, ""
        for text in blame.stdout.splitlines():
            if re.match(r"^[0-9a-f]{40} ", text):
                sha = text.split()[0]
            elif text.startswith("committer-time "):
                stamp = int(text.split()[1])
            elif text.startswith("\t") and text.strip() == line:
                return "9999-99-99" if not sha.strip("0") else time.strftime("%Y-%m-%d", time.gmtime(stamp))
    return "9999-99-99"


def apply_carried(repo: Path, track: str, token: str, head: str, plan_text: str, results: list[dict]) -> tuple[list[dict], list[tuple[str, str]]]:
    """Accept the carried lines of one phase and mark the failed results that they cover."""
    lines: list[str] = []
    inside = False
    for line in plan_text.splitlines():
        if line.startswith("## "):
            inside = phase_token(line) == token
        elif inside and line.strip().startswith("- Carried"):
            lines.append(line.strip())
    phase = phase_results(results, track, token)
    registry = repo / "measure" / "tracks.md"
    listed = registry.read_text(encoding="utf-8", errors="ignore") if registry.exists() else ""
    carried: list[dict] = []
    refused: list[tuple[str, str]] = []
    covered: list[dict] = []
    for line in lines:
        match = CARRIED_RE.fullmatch(line)
        if not match:
            refused.append((f"carried line refused: {line}", "write `- Carried <role> at <head>: <card> (no access, data, or user-step fault)`"))
            continue
        role, named, card, statement = match.groups()
        named = resolve(repo, named)
        if statement == OLD_FAULT_LINE and named and committed_day(repo, plan_text, track, line) >= LANE_RULES_DATE:
            refused.append((f"carried line refused: {line}: a new line needs the user-step statement",
                            "write `(no access, data, or user-step fault)`"))
            continue
        failed = [] if named is None or not is_ancestor(repo, named, head) else [
            e for e in phase
            if e["role"] == role and failed_result(e) and audited_head(repo, e) and paths_outside_records(repo, audited_head(repo, e), named) == []
        ]
        why = fix = None
        if card == track or not re.search(rf"(tracks|archive)/{re.escape(card)}/", listed):
            why, fix = f"card {card} is not another card in measure/tracks.md", "add the follow-up card to measure/tracks.md"
        elif not failed:
            why, fix = f"{role} has no failed result at that head in this phase", "name the head of the failed result"
        elif failed_states(repo, track, named, phase) < ROUND_LIMIT_STATES:
            why, fix = f"the second round of {role} has not failed (the round limit is not reached)", "fix the findings"
        if why:
            refused.append((f"carried line refused: {line}: {why}", fix))
            continue
        carried.append({"phase": token, "role": role, "card": card})
        covered.extend(failed)
    for entry in covered:
        entry["carried"] = True
    return carried, refused


def fixes_only(repo: Path, track: str, passed: str, head: str, phase: list[dict], phase_base: str | None = None, new_tests: bool = True) -> bool:
    """True when each product change from a passed head to HEAD follows a failed result."""
    audited = [(audited_head(repo, e), failed_result(e)) for e in phase]
    points = {sha for sha, _ in audited if sha and is_ancestor(repo, passed, sha) and is_ancestor(repo, sha, head)} | {passed}
    chain = [*sorted(points - {head}, key=lambda sha: distance(repo, passed, sha)), head]
    failures = [sha for sha, failed in audited if sha and failed]
    return all(
        card_changes(repo, track, older, newer, phase_base, new_tests=new_tests) == []
        or any(card_changes(repo, track, failure, older, phase_base) == [] for failure in failures)
        for older, newer in zip(chain, chain[1:])
    )


def check_role(repo: Path, track: str, role: str, token: str | None, head: str, results: list[dict], strict: bool, sensitive_fix: bool = False,
               phase_base: str | None = None, new_tests: bool = True, only_phase: bool = False) -> dict:
    """One required result. `only_phase` refuses a result that does not name the phase."""
    phase = phase_results(results, track, token)
    mine = [entry for entry in phase_results(results, track, token, only_phase) if entry["role"] == role]
    mine.sort(key=lambda item: item["mtime"], reverse=True)
    info: dict = {"role": role, "ok": False, "file": None, "bound": None, "problem": None, "fix": None}
    label = ROLE_LABEL[role]
    unread = unread_results(results, role)
    if not mine:
        info["problem"] = f"{role}: no result file in measure/runs/{track}/ for {'phase ' + token if token else 'this card'}"
        if unread:
            info["problem"] += f"; cannot read {', '.join(unread)}"
        info["fix"] = f"run {label} on HEAD {short(head)}"
        return info
    bound = []
    for entry in mine:
        entry["bind"] = bind(repo, track, entry["payload"].get("audited_head_sha") or entry["payload"].get("audited_head"), head, strict, phase_base, new_tests)
        if entry["bind"]["kind"] in ("exact", "ancestor-ok"):
            bound.append(entry)
    if not bound:
        newest = min(mine, key=lambda item: distance(repo, item["bind"].get("audited"), head))
        older = [item for item in mine if item["bind"]["kind"] == "diff"]
        sensitive: list[str] = []
        if older and not strict:
            last = min(older, key=lambda item: distance(repo, item["bind"]["audited"], head))
            passed, fix = last["bind"]["audited"], last["bind"]["paths"]
            if (last.get("carried") or audit_pass(last["payload"])[0]) and fixes_only(repo, track, passed, head, phase, phase_base, new_tests):
                if role == "review-b":
                    sensitive = [path for path in fix if sensitive_path(path)] or (fix if sensitive_fix else [])
                if not sensitive:
                    detail = f"passed at {short(passed)}; each later product change fixes a failed result"
                    info.update(ok=True, file=last["file"], bound={"kind": "standing", "audited": passed, "detail": detail})
                    return info
        info.update(file=newest["file"], bound=newest["bind"])
        kind = newest["bind"]["kind"]
        info["problem"] = f"{role}: {newest['file']} {newest['bind'].get('detail', kind)}"
        if kind == "diff":
            info["fix"] = f"run {label} again on HEAD {short(head)}, same route, on the fix only (fix_base_sha {newest['bind']['audited']})"
            if sensitive:
                info["problem"] += f"; the fix changes sign-in, access, student data, payment, or database paths: {', '.join(sensitive[:5])}"
        elif kind == "unbound":
            info["fix"] = f"write audited_head_sha (full SHA) into {newest['file']}, or run {label} again on HEAD {short(head)}"
        else:
            info["fix"] = f"run {label} on HEAD {short(head)}"
        return info
    chosen = bound[0]
    ok, why = audit_pass(chosen["payload"])
    info.update(file=chosen["file"], bound=chosen["bind"])
    if unread:
        # A readable pass earns the role. This warning names each unreadable file of the role. run()
        # refuses a file that is not valid JSON and names a counted head. No line names another unreadable file
        # when the role passes as `standing` or is not required.
        info["warning"] = f"{role}: this run cannot read {', '.join(unread)}; the readable result at HEAD decides"
    if ok or chosen.get("carried"):
        info["ok"] = True
    else:
        info["problem"] = f"{role}: {chosen['file']} is bound to HEAD but {why}"
        info["fix"] = f"route the findings to Green, then run {label} on the new HEAD with the same route, on the fix only"
        if failed_states(repo, track, chosen["bind"]["audited"], phase) >= ROUND_LIMIT_STATES:
            info["fix"] = f"round 2 failed: fix an access, data, or user-step fault; else put `- Carried {role} at {short(chosen['bind']['audited'])}: <card> (no access, data, or user-step fault)` under the phase heading"
    return info


def check_acceptance(repo: Path, track: str, heading: str, head: str, base: str, results: list[dict], until: str,
                     chosen: dict | None = None) -> dict:
    """A phase acceptance at final acceptance: it covers each later change of its files up to HEAD.

    `until` is the start of the next phase (else HEAD): a new file of the card before it
    belongs to this phase, so the accepted revision must hold it. `chosen` asks about one result.
    """
    info = {"role": "phase-acceptance", "phase": heading, "ok": False, "file": None, "bound": None, "problem": None, "fix": None}

    def fail(problem: str, fix: str) -> dict:
        info.update(problem=problem, fix=fix)
        return info

    if chosen is None:
        many = len(plan_phases(lanes.track_file(repo, track, "plan.md"))) > 1  # then a result names its phase
        mine = [
            e for e in phase_results(results, track, phase_token(heading), many)
            if e["role"] == "phase-acceptance" and audit_pass(e["payload"])[0]
        ]
        if not mine:
            return fail(f"phase-acceptance: no passing result for {heading}", f"run Phase acceptance for {heading}")
        chosen = max(mine, key=lambda item: item["mtime"])
    info["file"] = chosen["file"]
    audited = resolve(repo, str(chosen["payload"].get("audited_head_sha") or ""))
    if audited is None or not is_ancestor(repo, audited, head):
        return fail(f"phase-acceptance: {chosen['file']} audited head is missing or not an ancestor of HEAD {short(head)}",
                    f"run Phase acceptance for {heading} on HEAD")
    later = tree_paths(repo, audited, head)
    code = paths_outside_records(repo, audited, head)
    broken = [p for p in later or () if "\n" in p or "\r" in p]
    if broken:
        # `track-scope` gives the track paths as lines, so such a name cannot be compared.
        return fail(f"phase-acceptance: {chosen['file']}: a later path name holds a line break: {broken[0]!r}",
                    f"rename the file, then run Phase acceptance for {heading} on HEAD")
    track_paths = scope_paths(repo, track, base, audited) if is_ancestor(repo, base, audited) else None
    added = set() if audited == until or not is_ancestor(repo, audited, until) else scope_paths(repo, track, audited, until)
    if later is None or code is None or track_paths is None or added is None:
        why = f"no track base: {short(base)} is not an ancestor of {short(audited)}" if not is_ancestor(repo, base, audited) else "track-scope gave no answer" if track_paths is None or added is None else "git cannot list the later changes"
        return fail(f"phase-acceptance: {chosen['file']}: {why}",
                    "set MEASURE_TRACK_SCOPE to the track-scope tool, or correct the track base")
    evidence = lambda p: p == f"measure/tracks/{track}/plan.md" or p.startswith(f"measure/runs/{track}/") or ("evidence" in p.rsplit("/", 1)[-1] and p.startswith(f"measure/tracks/{track}/"))
    uncovered = sorted(p for p in later if not evidence(p) and (
        p in track_paths or p.startswith(f"measure/tracks/{track}/") or (p in added and p in code)))
    info["bound"] = {"kind": "covered" if not uncovered else "diff", "audited": audited, "paths": uncovered}
    if uncovered:
        return fail(f"phase-acceptance: {chosen['file']} audited {short(audited)}; later commits change track paths: {', '.join(uncovered[:5])}",
                    f"run Phase acceptance for {heading} on HEAD {short(head)}")
    info["ok"] = True
    return info


def required_roles(repo: Path, track: str, want: dict, head: str, results: list[dict], require=(), sensitive_fix: bool = False) -> list[str]:
    """The reviews of one phase: the lane set, the strategy in lane full, and each failed role."""
    token = want["token"]
    wanted = set(want["reviews"])
    if want["lane"] == "full" and wanted:
        applic = strategy_applicability(repo / "measure" / "tracks" / track / "test-strategy.md", token)
        for role, applies in applic.items():
            if applies:
                wanted.add(role)
            elif role not in want["fixed"]:
                wanted.discard(role)
    mine = phase_results(results, track, token)
    wanted |= set(require) | {entry["role"] for entry in mine if failed_result(entry)}
    if "review-b" not in wanted and (sensitive_fix or sensitive_after_result(repo, track, head, mine, want["base"])):
        wanted.add("review-b")
    return [role for role in ROLES if role in wanted]


def lane_answer(repo: Path, track: str, *, phase: str = "", phase_base: str | None = None, requested: str | None = None,
                head: str | None = None, results: list[dict] | None = None, require=(), sensitive_fix: bool = False) -> dict:
    """The lane answer with the exact review list of each phase: `lane` prints what prereq requires."""
    repo = Path(repo).resolve()
    answer = lanes.assess(repo, track, phase=phase, phase_base=phase_base, requested=requested, head=head)
    head = resolve(repo, head or "HEAD")
    results = load_results(repo, track) if results is None else results
    for item in answer["phases"]:
        if head:
            item["reviews"] = required_roles(repo, track, item, head if phase else item["end"], results, require, sensitive_fix)
    answer["reviews"] = [role for role in ROLES if any(role in item["reviews"] for item in answer["phases"])]
    answer["phase_acceptance"] = any(item["phase_acceptance"] for item in answer["phases"])
    return answer


def acceptance_baselines(repo: Path, track: str) -> list[str]:
    """The base commits that the phase-acceptance results of the track name."""
    baselines: list[str] = []
    for entry in load_results(repo, track):
        if entry["role"] == "phase-acceptance" and entry["payload"] is not None:
            # A close record names the head before the repair as its baseline, not the base of a phase.
            keys = ("phase_base_sha",) if entry["payload"].get("closed_on_green") else ("baseline_sha", "phase_base_sha")
            baselines += filter(None, (resolve(repo, entry["payload"].get(key)) for key in keys))
    return baselines


def track_base(repo: Path, track: str, head: str, named: str | None = None) -> str | None:
    """`named` (--track-base), else the phase_base_sha of the first phase heading, else the history base.

    The history base counts only with an exact card commit or a baseline (`history_base`), and only
    when it holds the changes of each commit: else None.
    """
    phases = plan_phases(lanes.track_file(repo, track, "plan.md"))
    named = named or (phases[0][1] if phases else None)
    if named:
        return resolve(repo, named)
    exact, base, holds = lanes.history_base(repo, track, head)
    return base if exact and holds else None


def check_final(repo: Path, args: argparse.Namespace, head: str, plan_text: str, results: list[dict], answer: dict) -> list[dict]:
    """Final acceptance: each phase in the lane of its own files. Zero checks never pass."""
    fault = lambda problem, fix: [{"role": "final-acceptance", "ok": False, "problem": problem, "fix": fix}]
    phases = plan_phases(plan_text)
    if not phases:
        return fault("plan.md lists no phase heading", "fix the plan")
    checks: list[dict] = []
    if not answer["code"]:
        # No code, no review: the files that the plan names and the result on the card are the proof.
        missing = lanes.missing_deliverables(repo, args.track, answer["files"], lanes.card_base(repo, args.track))
        done = re.search(r"(?m)^\s*- \[x\] ", plan_text)
        problem = f"deliverable: not delivered: {', '.join(missing)}" if missing else None if done else "deliverable: plan.md has no done task with a result"
        checks.append({"role": "deliverable", "ok": problem is None, "problem": problem,
                       "fix": "deliver each file of the `- Paths:` line and record the result on the task"})
        if answer["card_lane"] == "light":
            return checks
    base = track_base(repo, args.track, head, args.track_base)
    if base is None:
        return checks + fault("no track base", "put [phase_base_sha: <sha>] on the first phase heading, or pass --track-base")
    for index, item in enumerate(answer["phases"]):
        heading, token = item["heading"], item["token"]
        start, until = item["base"] or base, item["end"]
        # A result after the start of the next phase still belongs to this phase.
        end = until
        only = len(phases) > 1
        for entry in phase_results(results, args.track, token):
            # With more phases, a pass that names none is no acceptance: it moves no end.
            if only and entry["role"] == "phase-acceptance" and audit_pass(entry["payload"])[0] \
                    and not phase_token(str(entry["payload"].get("phase") or "")):
                continue
            sha = audited_head(repo, entry) if entry["role"] in (*ROLES, "phase-acceptance") else None
            if sha and is_ancestor(repo, end, sha) and is_ancestor(repo, sha, head):
                end = sha
        if item["phase_acceptance"]:
            checks.append(check_acceptance(repo, args.track, heading, head, base, results, until))
            continue
        roles = item["reviews"]
        mine = [check_role(repo, args.track, role, token, end, results, args.strict_binding, args.sensitive_fix, start,
                           item["lane"] != "full", only) for role in roles]
        if roles and not all(check["ok"] for check in mine):
            # A card already in work holds a phase acceptance.
            accepted = check_acceptance(repo, args.track, heading, head, base, results, until)
            if accepted["ok"]:
                mine = [accepted]
        checks.extend({**check, "phase": heading} for check in mine)
    return checks or fault("final acceptance has no check: no phase of the card needs one", "record the result of the card in plan.md, or correct the track base")


def acceptances(repo: Path, track: str, role: str, token: str | None, results: list[dict]) -> list[dict]:
    """The results of one acceptance at its nearest audited heads, in name order.

    A head is nearest when no head of another result follows it. File time chooses
    nothing. A result with no audited head is always among them.
    """
    mine = sorted((e for e in phase_results(results, track, token, token is not None) if e["role"] == role), key=lambda e: e["file"])
    heads = {audited_head(repo, e) for e in mine} - {None}
    older = {one for one in heads if any(one != other and is_ancestor(repo, one, other) for other in heads)}
    return [e for e in mine if audited_head(repo, e) not in older]


def unread_results(results: list[dict], role: str) -> list[str]:
    """Each result file of one role that holds no JSON object, in name order.

    A file is of a role when its name starts with that role, as the result names do.
    A list or a truncated file of another phase is a side file of the folder, not a result.
    """
    return sorted(e["file"] for e in results if e["role"] == role and e["payload"] is None)


def broken_head_results(repo: Path, track: str, results: list[dict], roles: tuple[str, ...], head: str, strict: bool,
                        ranges: list[tuple[list[dict], str | None, bool]]) -> list[tuple[dict, str]]:
    """Each broken JSON result file of these roles whose name holds a counted head, with that head.

    A counted head is HEAD, or a head that a result audited and that still binds to HEAD.
    Each range holds the results, the phase base, and `new_tests` as check_role gets them.
    """
    broken = [
        entry for entry in results
        if entry["role"] in roles and entry["payload"] is None
        and str(entry.get("error") or "").startswith("invalid JSON")
    ]
    if not broken:
        return []
    names = [os.path.basename(entry["file"]) for entry in broken]
    counted = [head]
    for mine, phase_base, new_tests in ranges:
        for sha in dict.fromkeys(audited_head(repo, entry) for entry in mine):
            if sha and sha not in counted and any(sha[:7] in name for name in names) \
                    and bind(repo, track, sha, head, strict, phase_base, new_tests)["kind"] == "ancestor-ok":
                counted.append(sha)
    found = [(entry, next((sha for sha in counted if sha[:7] in name), None)) for entry, name in zip(broken, names)]
    return [(entry, sha) for entry, sha in found if sha]


def closed_result(repo: Path, track: str, role: str, token: str | None, heading: str, head: str, base: str | None,
                  results: list[dict]) -> str | None:
    """The file of a close-on-green result that covers HEAD as a phase acceptance does, or None."""
    mine = acceptances(repo, track, role, token, results)
    closed = [e for e in mine if e["payload"].get("closed_on_green")]
    if not closed or base is None or unread_results(results, role) or not all(audit_pass(e["payload"])[0] for e in mine):
        return None
    covered = all(check_acceptance(repo, track, heading, head, base, results, head, e)["ok"] for e in closed)
    return closed[0]["file"] if covered else None


def is_test_file(path: str) -> bool:
    folders = set(path.split("/")[:-1])
    return bool(lanes.TEST_RE.search(path) or path.endswith(mic.TEST_SUFFIXES) or mic.is_tests_fixture(path) or folders & TEST_FOLDERS)


def gate_run_paths(repo: Path, commands: list[str], paths: list[str], errors: list[str] | None = None) -> set[str]:
    """The paths that a gate runs: named by a gate command, a package script, or a shell script that these name.

    A name that only a variable or a glob builds is not seen. An unreadable script
    names nothing, so it adds its path to `errors` when that list is given.
    """
    texts = [("", command) for command in commands]
    for package in git(repo, "ls-files", "-z", "--", "package.json", "*/package.json").stdout.split("\0"):
        try:
            scripts = json.loads((repo / package).read_text(encoding="utf-8"))["scripts"] if package else {}
            texts += [(os.path.dirname(package), str(script)) for script in scripts.values()]
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            continue  # no scripts to follow; a changed package.json is a gate setting by its name
    wanted, found, read = set(paths), set(), set()
    while texts:
        folder, text = texts.pop()
        text = re.sub(r"\$\{?\w+\}?/", "", text)  # "$ROOT/x.sh" names x.sh
        words = set(re.findall(r"[\w./-]+", text))
        words |= {module.replace(".", "/") + ".py" for module in re.findall(r"-m\s+([\w.]+)", text)}
        for base in {"", folder, *re.findall(r"\bcd\s+([\w./-]+)", text)}:
            for word in words:
                path = os.path.normpath(os.path.join(base, word))
                if path in wanted:
                    found.add(path)
                if path.endswith((".sh", ".bash")) and path not in read and not path.startswith(("..", "/")) and (repo / path).is_file():
                    read.add(path)
                    try:
                        texts.append((os.path.dirname(path), (repo / path).read_text(encoding="utf-8", errors="ignore")))
                    except OSError:
                        # It cannot be read, so the run cannot tell what it reaches. This fails closed.
                        if errors is not None:
                            errors.append(f"close-on-green: cannot read the gate script {path}")
                        continue
    return found


def left_out(repo: Path, excludes: list[str], commands: dict) -> list[str]:
    """Each way the script sees that this run leaves a test file out of a gate.

    The committed command of measure/gates.json is the standing gate. A command that only the
    environment gives has no standing form, so each such option in it counts.
    """
    found = [f"--exclude {item}" for item in excludes]
    committed = mic.load_gates(repo)
    for key, command in commands.items():
        standing = committed.get(key, "")
        kept = set(command.split())
        for word in standing.split():
            name = word.strip("\"'")
            if word not in kept and (name.rstrip("/") in TEST_FOLDERS or is_test_file(name)):
                found.append(f"{key} leaves out {name}")
        allowed = LEFT_OUT_RE.findall(standing)
        found += [f"{key} holds {option}" for option in LEFT_OUT_RE.findall(command) if option not in allowed]
    return found + [f"{key} holds {option}" for key in RUNNER_OPTION_VARS for option in LEFT_OUT_RE.findall(os.environ.get(key, ""))]


def close_refusals(repo: Path, track: str, entry: dict, head: str, base: str | None, commands: list[str]) -> tuple[list[tuple[str, str]], tuple, list[str]]:
    """Why one failed result cannot close, its gates and named files, and the repaired files."""
    payload, where = entry["payload"], f"close-on-green: {entry['file']}"
    again = "repair the finding, then run the acceptance again"
    field = payload.get("machine_check_only")
    field = field if isinstance(field, dict) else {}
    named = [field.get(key) for key in ("checks", "files")]
    valid = all(isinstance(value, list) and value and all(isinstance(item, str) for item in value) for value in named)
    checks, files = named if valid and set(named[0]) <= set(GATE_KEYS) else ([], [])
    data = (tuple(sorted(checks)), tuple(sorted(files)))
    problems: list[tuple[str, str]] = []
    if payload.get("status") != "fail":
        problems.append((f"{where} has status {payload.get('status')!r}, not 'fail'", again))
    if payload.get("criteria_all_pass") is not True:
        problems.append((f"{where} does not state criteria_all_pass: true", again))
    if not checks:
        problems.append((f"{where} has no machine_check_only with checks ({', '.join(GATE_KEYS)}) and files", again))
        return problems, data, []
    findings = payload.get("blocking_findings") or []
    other = [str(item) for item in findings if not any(re.search(rf"\b{key}\b", str(item)) for key in checks)]
    other += [f"{key} is not empty" for key in HARD_FIELDS if payload.get(key)]
    if other or not findings:
        problems.append((f"{where} holds a failure that is no machine check: {'; '.join(other) or 'no blocking finding names the check'}", again))
    audited = audited_head(repo, entry)
    changed = tree_paths(repo, audited, head) if audited and is_ancestor(repo, audited, head) else None
    code = None if changed is None else paths_outside_records(repo, audited, head)
    if changed is None or code is None:
        problems.append((f"{where}: its audited head is missing or not an ancestor of HEAD {short(head)}", again))
        return problems, data, []
    # The card rule: a commit that only another card's tag names counts only on a file that this card read.
    own, scope = set(changed), mic.track_scope(repo, audited, track)
    if scope:
        own, errors = mic.scoped_files(repo, scope, "close-on-green")
        problems.extend((error, again) for error in errors)
    read = scope_paths(repo, track, base, audited) if base and is_ancestor(repo, base, audited) else None
    card = changed if read is None else [path for path in changed if path in own or path in read]
    spec = f"measure/tracks/{track}/spec.md"  # it holds the criteria that passed
    outside = [path for path in card if path not in files and path in code]
    proof = {path for path in card if not is_measure_record(path) and is_test_file(path)}
    proof |= {path for path in changed if path == spec or path == "measure/gates.json"
              or not is_measure_record(path) and (lanes.LINT_RE.search(path) or GATE_SETTING_RE.search(path))}
    named_paths: list[str] = []
    proof |= gate_run_paths(repo, commands, changed, named_paths).intersection(code)  # an executable or link record is code
    problems.extend((item, again) for item in named_paths)
    repaired = [path for path in changed if path in files and path in own]
    if proof:
        problems.append((f"{where}: the repair changes a test or a gate setting, or the spec: {', '.join(sorted(proof)[:8])}", "run the acceptance again"))
    if outside:
        problems.append((f"{where} does not name changed files: {', '.join(outside[:8])}", "repair only the named files"))
    if not repaired:
        problems.append((f"{where}: no named file changed since {short(audited)}", "commit the repair"))
    return problems, data, repaired


def write_closed(repo: Path, track: str, role: str, head: str, failed: list[dict], repaired: list[str],
                 commands: list[str]) -> tuple[str | None, tuple[str, str] | None]:
    """Create the passing result of a closed acceptance. It replaces no file and follows no link.

    (its path, None), or (None, (what is wrong, the step that clears it)).
    """
    first, audited = failed[0]["payload"], audited_head(repo, failed[0])
    notes = [item for e in failed for item in e["payload"].get("nonblocking_findings") or [] if isinstance(item, str) and item.strip()]
    payload = {
        **{key: first[key] for key in ("phase", "phase_base_sha") if key in first},
        "schema_version": 1,
        "role": role,
        "track": track,
        "status": "pass",
        "summary": f"Closed on green at {short(head)}: the repair passes the gates.",
        "baseline_sha": audited,
        "audited_head_sha": head,
        "criteria_all_pass": True,
        "closed_on_green": ", ".join(e["file"] for e in failed),
        "blocking_findings": [],
        "nonblocking_findings": list(dict.fromkeys(notes)),
        "evidence": [f"criteria passed at {audited}", f"gates green at {head}"],
        "commands": commands,
        "changed_files": repaired,
        **{key: [] for key in HARD_FIELDS},
        "retry_recommendation": "none",
        "confidence": "high",
    }
    path = repo / "measure" / "runs" / track / f"{role}-close-{head[:8]}.json"
    name = str(path.relative_to(repo))
    if path.parent.resolve() != path.parent:
        return None, (f"the folder of {name} is a link", "remove what stands there")
    try:
        handle = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except OSError as exc:
        return None, (f"cannot create {name}: {exc.strerror}", "remove what stands there")
    data = (json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8")
    with os.fdopen(handle, "wb") as out:
        out.write(data)
    unrecorded = mic.record_close_result(repo, name, data)
    moved = mic.git_head(repo) != head
    if not moved and mic.clean_outside_measure(repo):
        return name, None
    blockers = mic.untracked_blockers(repo)
    path.unlink()
    if unrecorded and not moved and blockers == [name]:
        # The result is executable here and only its record makes it clean.
        return None, (f"cannot record {name} in {unrecorded}", "let the gate write that record file")
    if moved or mic.clean_outside_measure(repo):
        return None, (f"the tree changed while {name} was written", f"restore a clean tree at HEAD {short(head)}")
    detail, fix = mic.dirty_tree(repo)
    return None, (f"the tree changed while {name} was written: {detail}", fix)


def machine_checks(repo: Path, args: argparse.Namespace, head: str, machine: dict, problems: list[tuple[str, str]], light: bool = False) -> None:
    """Run the set project gates at the checked-out HEAD, after the record checks pass."""
    keys = GATE_KEYS
    commands = {key: mic.gate_value(repo, key) for key in keys}
    if not any(commands.values()):
        machine["notes"].append("machine checks not run: no gates set")
        if light and not mic.asset_card(repo, args.track)[0]:
            machine["status"] = "fail"
            problems.append((f"machine-check: light code needs a project check and none is set", mic.export_gates_line(keys)))
        return
    chosen = mic.git_head(repo)
    if head != chosen:
        machine["status"] = "refused"
        problems.append((f"machine-check: --head {short(head)} is not the checked-out HEAD {short(chosen)}", "check out the audited HEAD, then rerun prereq"))
        return
    if not mic.clean_outside_measure(repo):
        machine["status"] = "refused"
        detail, fix = mic.dirty_tree(repo)
        problems.append((f"machine-check: {detail}", f"{fix}, then rerun prereq"))
        return
    count, _reason = mic.asset_card(repo, args.track)
    if count:
        machine["notes"].append("machine checks not run: asset or document card")
        return
    runner = mic.resolve_runner(getattr(args, "runner", "") or "")
    if not runner:
        machine["notes"].append("INFO: no heavy-run wrapper found; running gate commands directly")
    excludes = tuple(getattr(args, "exclude", None) or ())
    for item in excludes:
        machine["notes"].append(f"INFO: excluded {item}")
    machine["gates"] = {key: "not run" for key in keys}
    for key in keys:
        if not commands[key]:
            machine["notes"].append(f"{key}: not run (gate unset)")

    def state_change(action: str) -> tuple[str, str] | None:
        current = mic.git_head(repo)
        if current != head:
            return (
                f"machine-check: HEAD changed {action} ({short(head)} to {short(current)})",
                f"restore HEAD {short(head)}, then rerun prereq",
            )
        if not mic.clean_outside_measure(repo):
            detail, fix = mic.dirty_tree(repo, action)
            if not mic.untracked_blockers(repo):
                fix = f"restore a clean tree at HEAD {short(head)}"
            return f"machine-check: {detail}", f"{fix}, then rerun prereq"
        return None

    def stop_changed(key: str, problem: tuple[str, str]) -> None:
        machine["status"] = "fail"
        problems.append(problem)
        for other in keys:
            if commands[other] and machine["gates"].get(other) == "not run" and other != key:
                machine["notes"].append(f"{other}: not run (stopped after {key})")

    def show(feedback: list[str]) -> None:
        # The mark keeps an output line from reading as the report or the verdict.
        machine["notes"].append(feedback[0])
        machine["notes"].extend(f"  | {line}" for item in feedback[1:] for line in item.splitlines())

    def full_run(key: str, reuse: bool = True, row: str = "") -> tuple[list[str], str, str | None]:
        """One run of a project gate: its feedback, its whole output, and the commit of a reused pass."""
        seen: list[str] = []
        if key != "PROJECT_TESTS":
            feedback = mic.gate_command(repo, key, commands[key], runner=runner, excludes=excludes, seen=seen)
            return feedback, "".join(seen), None
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            feedback = mic.project_tests_feedback(repo, runner=runner, excludes=excludes, seen=seen, reuse=reuse, flake_row=row)
        reused = None
        for line in captured.getvalue().splitlines():
            match = re.fullmatch(r"PROJECT_TESTS: PASS reused from ([0-9a-f]{40,64})", line.strip())
            if match:
                reused = match.group(1)
            elif line.strip():
                machine["notes"].append(line.rstrip())
        return feedback, "".join(seen), reused

    def alone_twice(key: str) -> tuple[bool, tuple[str, str] | None]:
        """Two runs of the single-test command. The repository state is checked after each one."""
        for _attempt in range(2):
            feedback = mic.gate_command(repo, "FLAKE_TEST", args.flake_command, runner=runner)
            if feedback:
                show(feedback)
                machine["notes"].append(f"{key}: the single-test command did not exit 0 two times; the gate stays red")
            problem = state_change("during a single-test run")
            if feedback or problem:
                return False, problem
        return True, None

    failed: list[str] = []
    for key in keys:
        if not commands[key]:
            continue
        feedback, output, reused = full_run(key)
        counted = False
        if feedback:
            machine["gates"][key] = "fail"
            show(feedback)
        problem = state_change(f"during {key}")
        if not problem and feedback and args.flake_test:
            if not flake.names_test(output, args.flake_test):
                machine["notes"].append(f"{key}: the failed output does not name {args.flake_test} as a whole name; the gate stays red")
            else:
                passed_alone, problem = alone_twice(key)
                if passed_alone:
                    row = flake.flake_row(repo, args.track, head, key, args.flake_test, args.flake_command)
                    feedback = full_run(key, reuse=False, row=row)[0]
                    problem = state_change(f"during the second run of {key}")
                    if feedback:
                        show(feedback)
                        machine["notes"].append(f"{key}: the second full run failed; the gate stays red")
                    counted = not feedback and not problem
        if feedback:
            machine["notes"].append(f"{key}: fail at HEAD {short(head)}")
            failed.append(key)
        elif reused:
            state = f"pass, reused from {reused}; only measure/ changed since"
            machine["gates"][key] = state
            machine["notes"].append(f"{key}: {state}")
        else:
            machine["gates"][key] = "pass"
            machine["notes"].append(f"{key}: pass at HEAD {short(head)}")
        if counted:
            machine["notes"].append(f"{key}: {args.flake_test} counted as a flake: it was named in the failed run, its command exited 0 two times, and the second full run exited 0")
            machine["notes"].extend(flake.record_flake(repo, key, args.flake_test, row))
        if problem:
            # The state check failed, so the gate has no verdict at all: it must not read as a pass.
            machine["gates"][key] = "invalid"
            machine["notes"][:] = [note for note in machine["notes"] if not note.startswith(f"{key}: pass")]
            machine["notes"].append(f"{key}: invalid, because the repository state changed during its run")
            stop_changed(key, problem)
            return
    problem = state_change("before the pass")
    if problem:
        stop_changed("the pass", problem)
        return
    if failed:
        machine["status"] = "fail"
        names = ", ".join(failed)
        problems.append((f"machine-check: {names} failed at HEAD {short(head)}", f"repair {names}, then rerun prereq (no acceptor spawn)"))
        return
    passed = [key for key in keys if machine["gates"].get(key) == "pass"]
    reused = [key for key in keys if str(machine["gates"].get(key, "")).startswith("pass, reused from ")]
    if len(passed) + len(reused) == len(keys):
        machine["status"] = "pass"
        if reused:
            parts = []
            if passed:
                parts.append(f"{', '.join(passed)} at HEAD {short(head)}")
            parts.extend(f"{key} {machine['gates'][key]}" for key in keys if key not in passed)
            machine["notes"].append("machine checks passed: " + "; ".join(parts))
        else:
            machine["notes"].append(f"machine checks passed at HEAD {short(head)}: {', '.join(passed)}")
    else:
        machine["status"] = "partial"


def run(args: argparse.Namespace) -> tuple[dict, bool]:
    repo = Path(args.repo).resolve()
    if git(repo, "rev-parse", "--git-dir").returncode != 0:
        raise RepoError(f"{repo} is not a git repository")
    if not TRACK_ID_RE.fullmatch(args.track):
        raise RepoError(f"--track {args.track!r} is not a track id")
    track_dir = repo / "measure" / "tracks" / args.track
    plan_path = track_dir / "plan.md"
    if not plan_path.exists():
        raise RepoError(f"missing plan: {plan_path}")
    head = resolve(repo, args.head or "HEAD")
    if head is None:
        raise RepoError(f"cannot resolve head {args.head!r}")
    if bool(args.flake_test.strip()) != bool(args.flake_command.strip()):
        raise RepoError("--flake-test and --flake-command go together")
    plan_text = plan_path.read_text(encoding="utf-8", errors="ignore")
    token = phase_token(args.phase) if args.phase else None
    heading_base = None
    for heading, base in plan_phases(plan_text):
        if token and phase_token(heading) == token:
            heading_base = base
    phase_base = resolve(repo, args.phase_base) if args.phase_base else (resolve(repo, heading_base) if heading_base else None)
    results = load_results(repo, args.track)
    checks: list[dict] = []
    problems: list[tuple[str, str]] = []
    warnings: list[str] = []
    carried: list[dict] = []
    tokens = [token] if args.target != "final-acceptance" else [phase_token(heading) for heading, _ in plan_phases(plan_text)]
    for item in filter(None, tokens):
        accepted, refused = apply_carried(repo, args.track, item, head, plan_text, results)
        carried.extend(accepted)
        problems.extend(refused)

    final = args.target == "final-acceptance"
    if not final and token is not None and phase_base is None:
        for entry in results:
            payload = entry["payload"] or {}
            if phase_token(str(payload.get("phase") or "")) == token and resolve(repo, str(payload.get("phase_base_sha") or "")):
                phase_base = resolve(repo, str(payload["phase_base_sha"]))
                break
        warnings.append("phase_base_sha is not on the plan.md phase heading" + (" (taken from a result file)" if phase_base else "; pass --phase-base"))
    answer = lane_answer(repo, args.track, phase="" if final else args.phase, phase_base=None if final else phase_base,
                         requested=args.lane or None, head=head, results=results, require=args.require, sensitive_fix=args.sensitive_fix)
    lane = answer["lane"]
    gate = {"phase-acceptance": "phase", "final-acceptance": "final"}.get(args.target)
    if args.close_on_green and gate is None:
        raise RepoError("--close-on-green goes with --for phase-acceptance or final-acceptance")
    scope = None if final else token
    base = track_base(repo, args.track, head, args.track_base)
    closed = closed_result(repo, args.track, args.target, scope, args.phase, head, base, results) if gate else None
    failed: list[dict] = []
    repaired: list[str] = []
    named_gates: tuple = ()
    commands = {key: mic.gate_value(repo, key) for key in GATE_KEYS} if args.close_on_green else {}

    if not final:
        if token is None:
            raise RepoError("--phase must name a phase, for example 'Phase 6'")
        if phase_base is not None and not is_ancestor(repo, phase_base, head):
            problems.append((f"phase_base_sha {short(phase_base)} is not an ancestor of HEAD {short(head)}", "correct the phase_base_sha on the phase heading"))
        for role in answer["reviews"] if FOR_ROLES[args.target] and not args.close_on_green else ():
            checks.append(check_role(repo, args.track, role, token, head, results, args.strict_binding, args.sensitive_fix, phase_base,
                                     lane != "full", len(plan_phases(plan_text)) > 1))
    elif not (args.close_on_green or closed):
        checks.extend(check_final(repo, args, head, plan_text, results, answer))

    if args.target in ("phase-acceptance", "final-acceptance"):
        roles = (*ROLES, "phase-acceptance") if final else ROLES
        # The values that check_role gets: at final acceptance, each phase has its own.
        if final:
            ranges = [(phase_results(results, args.track, item["token"]), item["base"] or base, item["lane"] != "full")
                      for item in answer["phases"]]
        else:
            ranges = [(phase_results(results, args.track, None), phase_base, lane != "full")]
        for entry, sha in broken_head_results(repo, args.track, results, roles, head, args.strict_binding, ranges):
            name = os.path.basename(entry["file"])
            named = "HEAD" if sha == head else "the counted head"
            problems.append((f"{entry['role']}: {name} is not valid JSON and names {named} {short(sha)}",
                             "ask the role that wrote it to correct it"))

    if args.close_on_green:
        mine, unread = acceptances(repo, args.track, args.target, scope, results), unread_results(results, args.target)
        # A close record is a passing acceptance, so it is no failed run to close. It counts as closed
        # only when closed_result proved it covers HEAD; any other marked result stays in the check.
        mine = [entry for entry in mine if entry["file"] != closed]
        dropped = left_out(repo, args.exclude, commands)
        if base is None:
            problems.append(("close-on-green: no track base", "put [phase_base_sha: <sha>] on the first phase heading, or pass --track-base"))
        if dropped:
            problems.append((f"close-on-green: this run leaves a test file out: {'; '.join(dropped[:8])}", "run the gates whole, or run the acceptance again"))
        if not answer[f"{gate}_acceptance"]:
            problems.append((f"close-on-green: lane {lane} needs no {gate} acceptance: nothing to close", "run the check without --close-on-green"))
        elif unread:
            problems.append((f"close-on-green: cannot read {', '.join(unread)}", "ask the role that wrote it to correct it"))
        elif not mine and closed is None:
            problems.append((f"close-on-green: no {args.target} result to close", "run the acceptance"))
        elif mine:
            runner = mic.resolve_runner(args.runner)
            ran = [command for command in commands.values() if command]
            if runner and Path(runner).resolve().is_relative_to(repo):
                ran.append(str(Path(runner).resolve().relative_to(repo)))
            data = set()
            for entry in mine:
                refused, names, files = close_refusals(repo, args.track, entry, head, base, ran)
                problems.extend(refused)
                data.add(names)
                repaired = sorted({*repaired, *files})
            if len(data) > 1:
                problems.append((f"close-on-green: the results at the nearest head disagree: {', '.join(e['file'] for e in mine)}", "run the acceptance again"))
            failed, named_gates = mine, min(data)[0]
            if any(sensitive_path(path) for path in repaired):
                checks.append(check_role(repo, args.track, "review-b", scope, head, results, False, True, phase_base))

    for check in checks:
        if not check["ok"]:
            problems.append((check["problem"], check["fix"]))
        elif check.get("warning"):
            warnings.append(check["warning"])
    machine: dict = {"status": "not run", "gates": {}, "notes": []}
    if args.target in ("phase-acceptance", "final-acceptance") and not problems:
        light = answer["lane"] == "light" and answer["code"]
        machine_checks(repo, args, head, machine, problems, light)
    if args.close_on_green and failed and not problems:
        unproved = [key for key in named_gates if not machine["gates"].get(key, "").startswith("pass")]
        if unproved:
            problems.append((f"close-on-green: {', '.join(unproved)} did not run green at HEAD {short(head)}", "set the gate, then rerun prereq"))
        else:
            ran = [f"{key}: {command}" for key, command in commands.items() if command]
            closed, why = write_closed(repo, args.track, args.target, head, failed, repaired, ran)
            if why:
                problems.append((f"close-on-green: {why[0]}", f"{why[1]}, then rerun prereq"))
    dirty = git(repo, "status", "--porcelain", "--untracked-files=no").stdout.strip()
    report = {
        "schema_version": 1,
        "track": args.track,
        "phase": args.phase,
        "for": args.target,
        "head": head,
        "phase_base_sha": phase_base,
        "role_base_sha": head,
        "strict_binding": bool(args.strict_binding),
        "tracked_tree_dirty": bool(dirty),
        "checks": checks,
        "carried": carried,
        "lane": answer,
        "warnings": warnings,
        "machine_checks": machine,
        "closed_on_green": closed,
        "problems": [{"item": item, "fix": fix} for item, fix in problems],
        "verdict": "PASS" if not problems else "FAIL",
    }
    return report, not problems


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Check the prerequisites of a Measure gate.")
    parser.add_argument("--repo", default=".")
    parser.add_argument("--track", required=True)
    parser.add_argument("--phase", default="")
    parser.add_argument("--head", default="")
    parser.add_argument("--phase-base", default="")
    parser.add_argument("--track-base", default="")
    parser.add_argument("--for", dest="target", default="phase-acceptance", choices=sorted(FOR_ROLES))
    parser.add_argument("--lane", default="", choices=("", *lanes.LANES), help="raise the lane of the card; a lower value is ignored")
    parser.add_argument("--require", action="append", default=[], choices=ROLES, help="require a role that the test strategy does not list")
    parser.add_argument("--strict-binding", action="store_true", help="only test files and measure/runs/ may sit between a result head and HEAD (the old rule)")
    parser.add_argument("--sensitive-fix", action="store_true", help="the fix changes sign-in, access rights, student data, payments, or the database; Review B runs again")
    parser.add_argument("--json-out", default="")
    parser.add_argument("--runner", default="", help="heavy-run wrapper path; wins over MEASURE_HEAVY_RUN and PATH")
    parser.add_argument("--exclude", action="append", default=[], help="repo-relative test file to leave out; repeatable")
    parser.add_argument("--close-on-green", action="store_true", help="close an acceptance that failed only a project gate, after its repair")
    parser.add_argument("--flake-test", default="", help="a failed test that may be a flake, as the failed output prints it")
    parser.add_argument("--flake-command", default="", help="the command that runs that test alone")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        report, ok = run(args)
    except RepoError as exc:
        print(f"PREREQ FAIL: {exc}")
        return 2
    except UnicodeDecodeError as exc:
        # git() and the file readers are strict. Show the bytes of a listed name, never of a file,
        # so a person can find the name.
        shown = ""
        if getattr(exc, "listed_names", False):
            name = exc.object[exc.object.rfind(b"\0", 0, exc.start) + 1 : exc.end + 40].split(b"\0")[0]
            shown = f": {name[-80:]!r}"
        print(f"PREREQ FAIL: not UTF-8{shown}. Fix: use a UTF-8 name and UTF-8 file content; a name that an earlier commit holds needs a person")
        return 2
    text = json.dumps(report, indent=2, sort_keys=True)
    if args.json_out:
        Path(args.json_out).write_text(text + "\n", encoding="utf-8")
    for note in [*lanes.report_lines(report["lane"]), *report.get("machine_checks", {}).get("notes", [])]:
        print(note)
    print(text)
    if ok:
        moved = "; ".join(f"{item['role']} to {item['card']}" for item in report["carried"])
        line = f"PREREQ PASS carried: {moved}" if moved else "PREREQ PASS"
        gate = {"phase-acceptance": "phase", "final-acceptance": "final"}.get(args.target)
        if gate and not report["lane"][f"{gate}_acceptance"]:
            line += f" (no {gate} acceptance: lane {report['lane']['lane']})"
        elif gate and report["closed_on_green"]:
            line += f" (no {gate} acceptance: closed on green, {report['closed_on_green']})"
        print(line)
        return 0
    detail = " | ".join(f"{p['item']}. Fix: {p['fix']}" for p in report["problems"])
    # A path name can hold a line break; the reader takes the verdict from the last line.
    print("PREREQ FAIL: " + detail.replace("\r", "\\r").replace("\n", "\\n"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
