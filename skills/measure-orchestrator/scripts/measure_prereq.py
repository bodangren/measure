#!/usr/bin/env python3
"""Deterministic prerequisite check for Measure gates.

The orchestrator runs this check before it dispatches a gate. The check reads
the gate result files of one track and phase, and decides if each prerequisite
result exists, passes, and is bound to the head that the gate will audit.

Usage:
  measure_prereq.py --repo . --track TRACK --phase "Phase 6" [--head SHA]
                    [--for phase-acceptance|review-a|review-b|review-c|adversarial|final-acceptance]
                    [--strict-binding] [--sensitive-fix] [--json-out PATH]

The lane of the card (measure_lanes.py) sets the required reviews and acceptances.

A pass stays valid while later commits change no file that it read and add no other
change of the card, except a fix of a failed result (binding `standing`). Review B
does not stand when the fix changes a sensitive path.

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
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also with `python3 -I`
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
HARD_FIELDS = ("test_strategy_violations", "live_contract_violations", "prod_wiring_violations", "route_parity_violations")
TEST_SUFFIXES = (".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx", ".test.js", ".test.jsx", ".spec.js", ".spec.jsx", "_test.go", ".bats")
SHA_RE = re.compile(r"^[0-9a-f]{7,40}$")
CARRIED_RE = re.compile(rf"- Carried ({'|'.join((*ROLES, 'phase-acceptance'))}) at ([0-9a-f]{{7,40}}): `?([A-Za-z0-9_.-]+)`? \(no access, data, or user-step fault\)")
# Failed product states before findings move to a card: the first review and the second round.
ROUND_LIMIT_STATES = 2


class RepoError(Exception):
    pass


def git(repo: Path, *args: str) -> subprocess.CompletedProcess:
    """Run git. A `-z` listing keeps each name as git has it."""
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True)
    text = done.stdout.decode("utf-8")  # strict: a name that is not UTF-8 stops the check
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


def tree_paths(repo: Path, older: str, newer: str) -> list[str] | None:
    """The paths that differ between two trees; None when git fails.

    A tree diff sees an edit made inside a merge, which `git log --name-only` hides.
    """
    proc = git(repo, "diff", "--name-only", "--no-renames", "--ignore-submodules=none", "-z", older, newer, "--")
    if proc.returncode != 0:
        return None
    return [path for path in proc.stdout.split("\0") if path]


def product_paths(repo: Path, track: str, older: str, newer: str, strict: bool = False) -> list[str] | None:
    """The paths beyond tests and measure/ that differ between two trees; None when git fails."""
    changed = tree_paths(repo, older, newer)
    return None if changed is None else sorted(path for path in changed if not allowed_path(path, track, strict))


def is_test_path(path: str) -> bool:
    if path.endswith(TEST_SUFFIXES):
        return True
    name = path.rsplit("/", 1)[-1]
    if name.startswith("test_") and name.endswith(".py") or name.endswith("_test.py"):
        return True
    return "/__tests__/" in path or "/tests/" in path or path.startswith("tests/")


def allowed_path(path: str, track: str, strict: bool) -> bool:
    if is_test_path(path) or path.startswith("measure/runs/"):
        return True
    return not strict and path.startswith("measure/")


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
        if fnmatch.fnmatchcase(path.name, DUEL_SIDE_B_GLOB):
            continue  # a duel side b result ranks a route and never decides (ROLE-duel-SHORTHEAD.json)
        entry: dict = {"file": str(path.relative_to(repo)), "mtime": path.stat().st_mtime, "payload": None, "error": None}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            entry["error"] = f"invalid JSON: {exc}"
            payload = None
        if isinstance(payload, dict):
            entry["payload"] = payload
        elif entry["error"] is None:
            entry["error"] = "not a JSON object"
        entry["role"] = canon_role(payload.get("role") if isinstance(payload, dict) else None, path.name)
        results.append(entry)
    return results


def card_changes(repo: Path, track: str, older: str, newer: str, phase_base: str | None, strict: bool = False) -> list[str] | None:
    """The product paths between two heads that change what a result at `older` read, or add to the card.

    Another card's commit on another file does not count. With no scope answer, each path counts.
    """
    changed = product_paths(repo, track, older, newer, strict)
    if not changed or strict or phase_base is None or not is_ancestor(repo, phase_base, older):
        return changed
    read = scope_paths(repo, track, phase_base, older)
    since = scope_paths(repo, track, older, newer)
    if read is None or since is None:
        return changed
    # `track-scope` gives lines, so it cannot carry a name with a line break: such a name always counts.
    return [path for path in changed if path in read or path in since or "\n" in path or "\r" in path]


def bind(repo: Path, track: str, audited: object, head: str, strict: bool, phase_base: str | None = None) -> dict:
    """How a result's audited head relates to the head under check."""
    sha = resolve(repo, audited) if isinstance(audited, str) else None
    if sha is None:
        return {"kind": "unbound", "audited": audited, "detail": "audited_head_sha is missing or does not resolve to a commit"}
    if sha == head:
        return {"kind": "exact", "audited": sha}
    if not is_ancestor(repo, sha, head):
        return {"kind": "not-ancestor", "audited": sha, "detail": f"{short(sha)} is not an ancestor of {short(head)}"}
    bad = card_changes(repo, track, sha, head, phase_base, strict)
    if bad is None:
        return {"kind": "diff", "audited": sha, "paths": [], "detail": f"git cannot compare {short(sha)} and {short(head)}"}
    if bad:
        return {"kind": "diff", "audited": sha, "paths": bad, "detail": f"{short(sha)} to {short(head)} changes {len(bad)} path(s) beyond tests and measure/ records: {', '.join(bad[:5])}"}
    return {"kind": "ancestor-ok", "audited": sha, "detail": f"{short(sha)} to {short(head)} changes no file that the result read and adds no other change of the card"}


def distance(repo: Path, audited: object, head: str) -> int:
    if not isinstance(audited, str):
        return 10**9
    proc = git(repo, "rev-list", "--count", f"{audited}..{head}")
    return int(proc.stdout.strip()) if proc.returncode == 0 and proc.stdout.strip().isdigit() else 10**9


def phase_results(results: list[dict], track: str, token: str | None) -> list[dict]:
    mine = []
    for entry in results:
        payload = entry["payload"]
        if payload is None:
            continue
        if isinstance(payload.get("track"), str) and payload["track"] != track:
            continue
        if isinstance(payload.get("phase"), str) and token is not None and phase_token(payload["phase"]) not in (None, token):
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
    changed = tree_paths(repo, older, newer)
    return None if changed is None else [path for path in changed if not is_measure_record(path)]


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
        if changed is None or any(sensitive_path(path) for path in changed):
            return True
    return False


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
        role, named, card = match.groups()
        named = resolve(repo, named)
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


def fixes_only(repo: Path, track: str, passed: str, head: str, phase: list[dict], phase_base: str | None = None) -> bool:
    """True when each product change from a passed head to HEAD follows a failed result."""
    audited = [(audited_head(repo, e), failed_result(e)) for e in phase]
    points = {sha for sha, _ in audited if sha and is_ancestor(repo, passed, sha) and is_ancestor(repo, sha, head)} | {passed}
    chain = [*sorted(points - {head}, key=lambda sha: distance(repo, passed, sha)), head]
    failures = [sha for sha, failed in audited if sha and failed]
    return all(
        card_changes(repo, track, older, newer, phase_base) == []
        or any(card_changes(repo, track, failure, older, phase_base) == [] for failure in failures)
        for older, newer in zip(chain, chain[1:])
    )


def check_role(repo: Path, track: str, role: str, token: str | None, head: str, results: list[dict], strict: bool, sensitive_fix: bool = False, phase_base: str | None = None) -> dict:
    phase = phase_results(results, track, token)
    mine = [entry for entry in phase if entry["role"] == role]
    mine.sort(key=lambda item: item["mtime"], reverse=True)
    info: dict = {"role": role, "ok": False, "file": None, "bound": None, "problem": None, "fix": None}
    label = ROLE_LABEL[role]
    if not mine:
        info["problem"] = f"{role}: no result file in measure/runs/{track}/ for this phase"
        info["fix"] = f"run {label} on HEAD {short(head)}"
        return info
    bound = []
    for entry in mine:
        entry["bind"] = bind(repo, track, entry["payload"].get("audited_head_sha") or entry["payload"].get("audited_head"), head, strict, phase_base)
        if entry["bind"]["kind"] in ("exact", "ancestor-ok"):
            bound.append(entry)
    if not bound:
        newest = min(mine, key=lambda item: distance(repo, item["bind"].get("audited"), head))
        older = [item for item in mine if item["bind"]["kind"] == "diff"]
        sensitive: list[str] = []
        if older and not strict:
            last = min(older, key=lambda item: distance(repo, item["bind"]["audited"], head))
            passed, fix = last["bind"]["audited"], last["bind"]["paths"]
            if (last.get("carried") or audit_pass(last["payload"])[0]) and fixes_only(repo, track, passed, head, phase, phase_base):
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
    if ok or chosen.get("carried"):
        info["ok"] = True
    else:
        info["problem"] = f"{role}: {chosen['file']} is bound to HEAD but {why}"
        info["fix"] = f"route the findings to Green, then run {label} on the new HEAD with the same route, on the fix only"
        if failed_states(repo, track, chosen["bind"]["audited"], phase) >= ROUND_LIMIT_STATES:
            info["fix"] = f"round 2 failed: fix an access, data, or user-step fault; else put `- Carried {role} at {short(chosen['bind']['audited'])}: <card> (no access, data, or user-step fault)` under the phase heading"
    return info


def check_final(repo: Path, track: str, head: str, plan_text: str, results: list[dict], track_base: str | None) -> list[dict]:
    checks: list[dict] = []
    phases = plan_phases(plan_text)
    if not phases:
        return [{"role": "phase-acceptance", "ok": False, "problem": "plan.md lists no phase heading", "fix": "fix the plan"}]
    named = track_base or phases[0][1]
    base = resolve(repo, named) if named else None
    if base is None:
        return [{"role": "phase-acceptance", "ok": False, "problem": "no track base",
                 "fix": "put [phase_base_sha: <sha>] on the first phase heading, or pass --track-base"}]
    for heading, _ in phases:
        token = phase_token(heading)
        mine = [
            e for e in results
            if e["role"] == "phase-acceptance" and e["payload"] is not None and audit_pass(e["payload"])[0]
            and phase_token(str(e["payload"].get("phase") or heading)) == token
            and e["payload"].get("track", track) == track
        ]
        mine.sort(key=lambda item: item["mtime"], reverse=True)
        info = {"role": "phase-acceptance", "phase": heading, "ok": False, "file": None, "bound": None, "problem": None, "fix": None}
        if not mine:
            info["problem"] = f"phase-acceptance: no passing result for {heading}"
            info["fix"] = f"run Phase acceptance for {heading}"
            checks.append(info)
            continue
        chosen = mine[0]
        info["file"] = chosen["file"]
        audited = resolve(repo, str(chosen["payload"].get("audited_head_sha") or ""))
        if audited is None or not is_ancestor(repo, audited, head):
            info["problem"] = f"phase-acceptance: {chosen['file']} audited head is missing or not an ancestor of HEAD {short(head)}"
            info["fix"] = f"run Phase acceptance for {heading} on HEAD"
            checks.append(info)
            continue
        later = tree_paths(repo, audited, head)
        broken = [p for p in later or () if "\n" in p or "\r" in p]
        if broken:
            # `track-scope` gives the track paths as lines, so such a name cannot be compared.
            info["problem"] = f"phase-acceptance: {chosen['file']}: a later path name holds a line break: {broken[0]!r}"
            info["fix"] = f"rename the file, then run Phase acceptance for {heading} on HEAD"
            checks.append(info)
            continue
        track_paths = scope_paths(repo, track, base, audited) if is_ancestor(repo, base, audited) else None
        if later is None or track_paths is None:
            why = f"no track base: {short(base)} is not an ancestor of {short(audited)}" if not is_ancestor(repo, base, audited) else "track-scope gave no answer" if track_paths is None else "git cannot list the later changes"
            info["problem"] = f"phase-acceptance: {chosen['file']}: {why}"
            info["fix"] = "set MEASURE_TRACK_SCOPE to the track-scope tool, or correct the track base"
            checks.append(info)
            continue
        evidence = lambda p: p == f"measure/tracks/{track}/plan.md" or p.startswith(f"measure/runs/{track}/") or ("evidence" in p.rsplit("/", 1)[-1] and p.startswith(f"measure/tracks/{track}/"))
        uncovered = sorted(p for p in later if not evidence(p) and (p in track_paths or p.startswith(f"measure/tracks/{track}/")))
        info["bound"] = {"kind": "covered" if not uncovered else "diff", "audited": audited, "paths": uncovered}
        if uncovered:
            info["problem"] = f"phase-acceptance: {chosen['file']} audited {short(audited)}; later commits change track paths: {', '.join(uncovered[:5])}"
            info["fix"] = f"run Phase acceptance for {heading} on HEAD {short(head)}"
        else:
            info["ok"] = True
        checks.append(info)
    return checks


def required_roles(repo: Path, args: argparse.Namespace, token: str, head: str, phase_base: str | None, want: dict, lane: str, results: list[dict]) -> list[str]:
    """The reviews that a phase needs: the lane set, the strategy in lane full, and each failed role."""
    wanted = set(want["reviews"])
    if lane == "full" and wanted:
        applic = strategy_applicability(repo / "measure" / "tracks" / args.track / "test-strategy.md", token)
        for role, applies in applic.items():
            if applies:
                wanted.add(role)
            elif role not in want["fixed"]:
                wanted.discard(role)
    mine = phase_results(results, args.track, token)
    wanted |= set(args.require) | {entry["role"] for entry in mine if failed_result(entry)}
    if "review-b" not in wanted and (args.sensitive_fix or sensitive_after_result(repo, args.track, head, mine, phase_base)):
        wanted.add("review-b")
    return [role for role in ROLES if role in wanted]


def check_lane_final(repo: Path, args: argparse.Namespace, head: str, plan_text: str, results: list[dict], answer: dict) -> list[dict]:
    """Final acceptance in lane light and standard: the lane reviews of each phase."""
    phases = plan_phases(plan_text)
    named = args.track_base or (phases[0][1] if phases else None)
    base = resolve(repo, named) if named else None
    if base is None:
        return [{"role": "review-a", "ok": False, "problem": "no track base",
                 "fix": "put [phase_base_sha: <sha>] on the first phase heading, or pass --track-base"}]
    checks: list[dict] = []
    for heading, _ in phases:
        token = phase_token(heading)
        start, end, _heading = lanes.phase_range(repo, plan_text, token, head)
        start = start or base
        # A result after the start of the next phase still belongs to this phase.
        for entry in phase_results(results, args.track, token):
            sha = audited_head(repo, entry) if entry["role"] in (*ROLES, "phase-acceptance") else None
            if sha and is_ancestor(repo, end, sha) and is_ancestor(repo, sha, head):
                end = sha
        want = lanes.phase_needs(repo, args.track, answer["lane"], answer["card"], start, end, lanes.GOES_LIVE in heading)
        roles = required_roles(repo, args, token, end, start, want, answer["lane"], results)
        mine = [check_role(repo, args.track, role, token, end, results, args.strict_binding, args.sensitive_fix, start) for role in roles]
        accepted = check_role(repo, args.track, "phase-acceptance", token, end, results, args.strict_binding, phase_base=start)
        if want["phase_acceptance"]:
            mine.append(accepted)
        elif accepted["ok"] and not all(check["ok"] for check in mine):
            mine = [accepted]  # a card already in work holds a phase acceptance
        checks.extend({**check, "phase": heading} for check in mine)
    return checks


def machine_checks(repo: Path, args: argparse.Namespace, head: str, machine: dict, problems: list[tuple[str, str]]) -> None:
    """Run the set project gates at the checked-out HEAD, after the record checks pass."""
    keys = ("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS")
    commands = {key: mic.gate_value(repo, key) for key in keys}
    if not any(commands.values()):
        machine["notes"].append("machine checks not run: no gates set")
        return
    chosen = mic.git_head(repo)
    if head != chosen:
        machine["status"] = "refused"
        problems.append((f"machine-check: --head {short(head)} is not the checked-out HEAD {short(chosen)}", "check out the audited HEAD, then rerun prereq"))
        return
    if not mic.clean_outside_measure(repo):
        machine["status"] = "refused"
        problems.append(("machine-check: tree is dirty outside the measure/ records", "commit or stash changes outside the measure/ records, then rerun prereq"))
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
            return (
                f"machine-check: tree is dirty outside the measure/ records {action}",
                f"restore a clean tree at HEAD {short(head)}, then rerun prereq",
            )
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

    failed: list[str] = []
    for key in ("PROJECT_LINT", "PROJECT_CHECKS"):
        if not commands[key]:
            continue
        feedback = mic.gate_command(repo, key, commands[key], runner=runner, excludes=excludes)
        if feedback:
            machine["gates"][key] = "fail"
            show(feedback)
            machine["notes"].append(f"{key}: fail at HEAD {short(head)}")
            failed.append(key)
        else:
            machine["gates"][key] = "pass"
            machine["notes"].append(f"{key}: pass at HEAD {short(head)}")
        problem = state_change(f"during {key}")
        if problem:
            stop_changed(key, problem)
            return
    if commands["PROJECT_TESTS"]:
        captured = io.StringIO()
        with contextlib.redirect_stdout(captured):
            feedback = mic.project_tests_feedback(repo, runner=runner, excludes=excludes)
        reused = None
        for line in captured.getvalue().splitlines():
            match = re.fullmatch(r"PROJECT_TESTS: PASS reused from ([0-9a-f]{40,64})", line.strip())
            if match:
                reused = match.group(1)
            elif line.strip():
                machine["notes"].append(line.strip())
        if feedback:
            machine["gates"]["PROJECT_TESTS"] = "fail"
            show(feedback)
            machine["notes"].append(f"PROJECT_TESTS: fail at HEAD {short(head)}")
            failed.append("PROJECT_TESTS")
        elif reused:
            state = f"pass, reused from {reused}; only measure/ changed since"
            machine["gates"]["PROJECT_TESTS"] = state
            machine["notes"].append(f"PROJECT_TESTS: {state}")
        else:
            machine["gates"]["PROJECT_TESTS"] = "pass"
            machine["notes"].append(f"PROJECT_TESTS: pass at HEAD {short(head)}")
        problem = state_change("during PROJECT_TESTS")
        if problem:
            stop_changed("PROJECT_TESTS", problem)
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
    track_dir = repo / "measure" / "tracks" / args.track
    plan_path = track_dir / "plan.md"
    if not plan_path.exists():
        raise RepoError(f"missing plan: {plan_path}")
    head = resolve(repo, args.head or "HEAD")
    if head is None:
        raise RepoError(f"cannot resolve head {args.head!r}")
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
    answer = lanes.assess(repo, args.track, phase="" if final else args.phase, phase_base=None if final else phase_base,
                          requested=args.lane or None, head=head)
    lane = "full" if answer["sample"] else answer["lane"]

    if not final:
        if token is None:
            raise RepoError("--phase must name a phase, for example 'Phase 6'")
        if phase_base is not None and not is_ancestor(repo, phase_base, head):
            problems.append((f"phase_base_sha {short(phase_base)} is not an ancestor of HEAD {short(head)}", "correct the phase_base_sha on the phase heading"))
        for role in required_roles(repo, args, token, head, phase_base, answer, lane, results) if FOR_ROLES[args.target] else ():
            checks.append(check_role(repo, args.track, role, token, head, results, args.strict_binding, args.sensitive_fix, phase_base))
    elif lane == "full":
        checks.extend(check_final(repo, args.track, head, plan_text, results, args.track_base or None))
    else:
        checks.extend(check_lane_final(repo, args, head, plan_text, results, {**answer, "lane": lane}))

    for check in checks:
        if not check["ok"]:
            problems.append((check["problem"], check["fix"]))
    machine: dict = {"status": "not run", "gates": {}, "notes": []}
    if args.target in ("phase-acceptance", "final-acceptance") and not problems:
        machine_checks(repo, args, head, machine, problems)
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
        "lane": {key: value for key, value in answer.items() if key != "card"},
        "warnings": warnings,
        "machine_checks": machine,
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
    return parser


def main() -> int:
    args = build_parser().parse_args()
    try:
        report, ok = run(args)
    except RepoError as exc:
        print(f"PREREQ FAIL: {exc}")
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
        print(line)
        return 0
    detail = " | ".join(f"{p['item']}. Fix: {p['fix']}" for p in report["problems"])
    # A path name can hold a line break; the reader takes the verdict from the last line.
    print("PREREQ FAIL: " + detail.replace("\r", "\\r").replace("\n", "\\n"))
    return 1


if __name__ == "__main__":
    sys.exit(main())
