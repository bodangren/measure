#!/usr/bin/env python3
"""Mechanical checks for Measure orchestrator handoffs."""

from __future__ import annotations

import argparse
import contextlib
import fnmatch
import glob
import hashlib
import itertools
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path, PurePosixPath


AUDIT_SCHEMA_VERSION = 1
AUDIT_STATUSES = {"pass", "fail", "inconclusive"}
RETRY_RECOMMENDATIONS = {
    "none",
    "retry_tests",
    "retry_implementation",
    "retry_audit",
    "escalate_human",
    "create_remediation_track",
    "infrastructure_retry",
}
CONFIDENCE_LEVELS = {"low", "medium", "high"}
AUDIT_LIST_FIELDS = (
    "blocking_findings",
    "nonblocking_findings",
    "evidence",
    "commands",
    "changed_files",
)
HARD_BLOCKING_FIELDS = (
    "test_strategy_violations",
    "live_contract_violations",
    "prod_wiring_violations",
    "route_parity_violations",
)
CLOSEOUT_MANIFEST = "automation-supervisor-closeout-manifest.json"

ROLE_ALIASES = {
    "strategy": "strategy",
    "measure-strategy": "strategy",
    "mid": "mid-red",
    "mid-red": "mid-red",
    "measure-mid-red": "mid-red",
    "jr": "jr-green",
    "jr-green": "jr-green",
    "measure-jr-green": "jr-green",
    "review-a": "review-a",
    "review_a": "review-a",
    "review-a-correctness": "review-a",
    "measure-review-a-correctness": "review-a",
    "review-b": "review-b",
    "review_b": "review-b",
    "review-b-security": "review-b",
    "measure-review-b-security": "review-b",
    "review-c": "review-c",
    "review_c": "review-c",
    "review-c-ux-api": "review-c",
    "measure-review-c-ux-api": "review-c",
    "phase-acceptance": "phase-acceptance",
    "phase_acceptance": "phase-acceptance",
    "measure-phase-acceptance": "phase-acceptance",
    "adversarial": "adversarial-testing",
    "adversarial-testing": "adversarial-testing",
    "measure-adversarial-testing": "adversarial-testing",
    "ux": "ux-browser-review",
    "ux-browser-review": "ux-browser-review",
    "measure-ux-browser-review": "ux-browser-review",
    "acceptance": "final-acceptance",
    "final-acceptance": "final-acceptance",
    "measure-final-acceptance": "final-acceptance",
    "closeout": "closeout",
    "measure-closeout": "closeout",
    "spec-review": "spec-review",
    "spec_review": "spec-review",
    "measure-spec-review": "spec-review",
    "orchestrator-audit": "orchestrator-audit",
    "measure-orchestrator-audit": "orchestrator-audit",
}

SPEC_REVIEW_FINDING_RE = re.compile(r"^F[1-9][0-9]* \[(Blocker|Major|Nit)\] .+?: .+")
DISPOSITIONS_ITEM_RE = re.compile(r"(?:[A-Z][1-9][0-9]*|[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+)=(FIX|DECLINE|(CONTEST|ESCALATE)\((.+)\))")
DISPOSITIONS_PREFIX = "dispositions:"
# A control character (C0 except tab, and DEL) or a zero-width character inside
# a dispositions value is invisible or misleading in the rendered finding text.
CONTROL_OR_ZERO_WIDTH_RE = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u061c\u200b\u200c\u200d\u200e\u200f\u2028\u2029\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
AGENT_RESULT_START = "MEASURE_AGENT_RESULT"
AGENT_RESULT_END = "END_MEASURE_AGENT_RESULT"
# The two forms of a commit's track id: the subject tag `(track_id: <id>)` and a
# whole body line `track_id: <id>`. git parses no trailer key with `_`, so the
# checker reads the lines itself.
TRACK_ID_PATTERN = r"[A-Za-z0-9][A-Za-z0-9_.-]*"
TRACK_TAG_RE = re.compile(rf"\(track_id: ({TRACK_ID_PATTERN})\)")
TRACK_LINE_RE = re.compile(rf"track_id: ({TRACK_ID_PATTERN})")
# One task line: a status marker, then the task text. Shared by phase_counts,
# track_incomplete, discover_phases, and the jr-green count helper.
TASK_LINE_RE = re.compile(r"^- \[([ ~x])\] (.+)", re.MULTILINE)
# FR-1: a later-role label at the start of the task text, after the optional
# `Task N.M` prefix. The word boundary keeps a body word from matching.
LATER_ROLE_TASK_RE = re.compile(
    r"^(?:task\s+)?\d+(?:\.\d+)*\s*:?\s*"
    r"(review a|review b|review c|adversarial(?:\s+testing)?|phase acceptance|final acceptance|acceptance)\b",
    re.IGNORECASE,
)
# The `.test.` and `.spec.` names of each JavaScript and TypeScript extension.
JS_TEST_SUFFIXES = tuple(
    f".{kind}.{ext}" for kind in ("test", "spec") for ext in ("ts", "tsx", "js", "jsx", "mjs", "cjs", "mts", "cts")
)
TEST_SUFFIXES = (*JS_TEST_SUFFIXES, "_test.go", ".bats")


@dataclass(frozen=True)
class Phase:
    number: int
    track: str
    heading: str
    incomplete: int
    total: int


def repo_root(raw: str) -> Path:
    if raw:
        return Path(raw).expanduser().resolve()
    current = Path.cwd().resolve()
    for candidate in (current, *current.parents):
        if is_measure_repo(candidate):
            return candidate
    raise SystemExit("ERROR: could not locate a Measure repo root; pass --repo")


def is_measure_repo(path: Path) -> bool:
    measure = path / "measure"
    return (
        (measure / "index.md").is_file()
        and (measure / "tracks.md").is_file()
        and (measure / "tracks").is_dir()
    )


def measure_dir(repo: Path) -> Path:
    return repo / "measure"


def git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run git. A `-z` listing keeps each name as git has it; a warning is never part of one."""
    done = subprocess.run(["git", *args], cwd=str(repo), capture_output=True, check=False)
    try:
        text = done.stdout.decode("utf-8")  # strict: a name that is not UTF-8 stops the gate
    except UnicodeDecodeError as exc:
        exc.listed_names = args[0] == "status" or "-z" in args and not any("%B" in arg for arg in args)  # no message text
        raise
    if done.returncode != 0:
        text += done.stderr.decode("utf-8", "replace")
    if "-z" not in args:
        text = text.replace("\r\n", "\n").replace("\r", "\n")
    return subprocess.CompletedProcess(done.args, done.returncode, text)


def git_head(repo: Path) -> str:
    result = git(repo, "rev-parse", "HEAD")
    return result.stdout.strip() if result.returncode == 0 else ""


def resolved_baseline(repo: Path, baseline: str | None) -> str | None:
    """The full SHA of a baseline argument, or None when it does not resolve."""
    if not baseline:
        return None
    result = git(repo, "rev-parse", "--verify", "--quiet", f"{baseline}^{{commit}}")
    return result.stdout.strip() if result.returncode == 0 else None


def git_status(repo: Path) -> str:
    result = git(repo, "status", "--porcelain")
    return result.stdout if result.returncode == 0 else ""


def history_files(repo: Path, baseline: str) -> set[str]:
    """Every path a commit in `baseline..HEAD` touched, including intermediate ones.

    A tree diff (`git diff baseline..HEAD`) hides a path that one commit added and
    a later commit removed, or changed and reverted. The mid-red, audit-scope, and
    spec-review scope rules must see that work, so the per-commit file list is
    unioned in.
    """
    if not baseline:
        return set()
    revisions = git(repo, "rev-list", f"{baseline}..HEAD")
    if revisions.returncode != 0:
        return set()
    files: set[str] = set()
    for revision in revisions.stdout.split():
        result = git(repo, "diff-tree", "--no-commit-id", "--name-only", "-r", "-z", "--no-renames", revision)
        if result.returncode == 0:
            files.update(path for path in result.stdout.split("\0") if path)
    return files


def diff_names(repo: Path, *args: str) -> set[str]:
    result = git(repo, "diff", "--name-only", "-z", *args)
    if result.returncode != 0:
        return set()
    return {path for path in result.stdout.split("\0") if path}


def worktree_files(repo: Path) -> set[str]:
    """The unstaged and the staged changes. They have no track id."""
    return diff_names(repo) | diff_names(repo, "--cached")


def changed_files(repo: Path, baseline: str) -> list[str]:
    files = worktree_files(repo)
    if baseline:
        files.update(diff_names(repo, f"{baseline}..HEAD"))
    files.update(history_files(repo, baseline))
    return sorted(files)


def committed_files(repo: Path, baseline: str) -> list[str]:
    """Files changed between `baseline` and HEAD, with both sides of a rename.

    Rename detection is forced off, so a rename is reported as a deletion of the
    old path plus an addition of the new one — the same rule the spec-review
    scope listing uses. Without it a rename prints only the new path and the
    mid-red check can miss a production file moved into `tests/`. `-z` keeps
    paths with spaces intact.
    """
    if not baseline:
        return []
    result = git(repo, "diff", "--name-only", "--no-renames", "-z", f"{baseline}..HEAD")
    files = {path for path in result.stdout.split("\0") if path} if result.returncode == 0 else set()
    files.update(history_files(repo, baseline))
    return sorted(files)


def is_tests_fixture(path: str) -> bool:
    """True when a `fixtures` folder sits at any depth under a folder whose name ends in `-tests`."""
    folders = path.split("/")[:-1]
    return any(name.endswith("-tests") and "fixtures" in folders[index + 1 :] for index, name in enumerate(folders))


def non_test_paths(paths: list[str] | set[str]) -> list[str]:
    result: list[str] = []
    for path in sorted(paths):
        if path.startswith("measure/"):
            continue
        if path.endswith(TEST_SUFFIXES):
            continue
        if "/__tests__/" in path or "/tests/" in path or path.startswith("tests/"):
            continue
        if is_tests_fixture(path):
            continue
        result.append(path)
    return result


def non_test_committed_files(repo: Path, baseline: str) -> list[str]:
    return non_test_paths(committed_files(repo, baseline))


def commit_track_ids(message: str) -> list[str]:
    """The track ids of one commit message, in first-seen order, each one time.

    The subject line gives each `(track_id: <id>)` tag. A later line gives an id
    when its whole text, after the strip of spaces, is `track_id: <id>`.
    """
    lines = message.split("\n")
    ids = TRACK_TAG_RE.findall(lines[0])
    for line in lines[1:]:
        match = TRACK_LINE_RE.fullmatch(line.strip())
        if match:
            ids.append(match.group(1))
    return list(dict.fromkeys(ids))


def is_track_folder(repo: Path, track_id: str) -> bool:
    return any((measure_dir(repo) / folder / track_id).is_dir() for folder in ("tracks", "archive"))


@dataclass(frozen=True)
class TrackScope:
    own: list[str]
    skipped: list[tuple[str, list[str]]]


def track_scope(repo: Path, baseline: str, track: str) -> TrackScope | None:
    """Sort each commit of `baseline..HEAD` as a commit of `track` or of another track.

    A commit belongs to another track when it has one or more track ids, no id is
    `track`, and each id names a folder in `measure/tracks/` or `measure/archive/`.
    Every other commit belongs to `track` (fail closed). The result is None when the
    range has no commit of another track or git cannot list the range: the check
    then reads the full range, as before.
    """
    if not baseline:
        return None
    log = git(repo, "log", "-z", "--no-show-signature", "--format=%H%n%B", f"{baseline}..HEAD")
    if log.returncode != 0:
        return None
    own: list[str] = []
    skipped: list[tuple[str, list[str]]] = []
    for record in log.stdout.split("\0"):
        sha, _, message = record.strip("\n").partition("\n")
        if not sha:
            continue
        ids = commit_track_ids(message)
        if ids and track not in ids and all(is_track_folder(repo, track_id) for track_id in ids):
            skipped.append((sha, ids))
        else:
            own.append(sha)
    return TrackScope(own, skipped) if skipped else None


def print_skipped(name: str, scope: TrackScope, stream=None) -> None:
    """Name each skipped commit, the newest first, so a reader can check its tag."""
    print(f"INFO: {name} skipped {len(scope.skipped)} commits of other tracks", file=stream)
    for sha, ids in scope.skipped:
        print(f"INFO: - {sha[:12]} {','.join(ids)}", file=stream)


def scoped_files(repo: Path, scope: TrackScope, name: str) -> tuple[set[str], list[str]]:
    """The paths of the commits of the track, and one failure for each commit git cannot list."""
    paths: set[str] = set()
    errors: list[str] = []
    for sha in scope.own:
        files = commit_paths(repo, sha)
        if files is None:
            errors.append(f"{name} could not list the files of commit {sha[:12]}")
        else:
            paths.update(files)
    return paths, errors


def scoped_changed_files(repo: Path, baseline: str, track: str) -> list[str] | None:
    """Every path the track's own commits of `baseline..HEAD` changed, or None.

    None means "no usable track scope" — no track, no commit of another track in
    the range, or a commit whose paths cannot be read — and the caller keeps the
    full-range behavior. A commit of another track is proven by `track_scope`
    (its ids name track folders and none is this track), so narrowing is fail closed.
    """
    scope = track_scope(repo, baseline, track) if track else None
    if scope is None:
        return None
    paths: set[str] = set()
    for sha in scope.own:
        commit = commit_paths(repo, sha)
        if commit is None:
            return None
        paths.update(commit)
    return sorted(paths)


def own_commits_after(repo: Path, baseline: str, track: str) -> list[str] | None:
    """The track's own commits in `baseline..HEAD`, or None when the track scope does not apply."""
    scope = track_scope(repo, baseline, track) if track else None
    return None if scope is None else scope.own


def commit_paths(repo: Path, revision: str) -> set[str] | None:
    """Every path one commit changed; for a merge, only the paths the merge changed itself."""
    result = git(repo, "diff-tree", "-r", "--root", "--cc", "--no-renames", "-z", "--name-only", "--no-commit-id", revision)
    if result.returncode != 0:
        return None
    return {path for path in result.stdout.split("\0") if path}


def strip_checkpoint(heading: str) -> str:
    return re.sub(r" *\[(checkpoint|final-verification):[^\]]*\]", "", heading)


def phase_blocks(plan_text: str) -> list[tuple[str, str]]:
    blocks: list[tuple[str, str]] = []
    for block in re.split(r"(?=^## Phase )", plan_text, flags=re.MULTILINE):
        match = re.match(r"^## (Phase .+)", block, re.MULTILINE)
        if match:
            blocks.append((strip_checkpoint(match.group(1)), block))
    return blocks


def phase_counts(plan_path: Path, phase_heading: str) -> tuple[int, int, int, int, int]:
    if not plan_path.exists():
        return 0, 0, 0, 0, 0
    for heading, block in phase_blocks(plan_path.read_text(encoding="utf-8", errors="ignore")):
        if heading != phase_heading:
            continue
        tasks = TASK_LINE_RE.findall(block)
        total = len(tasks)
        complete = sum(1 for status, _ in tasks if status == "x")
        in_progress = sum(1 for status, _ in tasks if status == "~")
        incomplete = sum(1 for status, task in tasks if status != "x" and "deferred" not in task.lower())
        with_sha = sum(1 for status, task in tasks if status == "x" and re.search(r"\b[0-9a-f]{7,40}\b", task))
        return total, complete, in_progress, incomplete, with_sha
    return 0, 0, 0, 0, 0


def jr_green_phase_counts(plan_path: Path, phase_heading: str) -> tuple[int, int, int, int, int]:
    """Phase counts for jr-green: ignore one open later-role task when a completed task exists."""
    if not plan_path.exists():
        return 0, 0, 0, 0, 0
    for heading, block in phase_blocks(plan_path.read_text(encoding="utf-8", errors="ignore")):
        if heading != phase_heading:
            continue
        tasks = TASK_LINE_RE.findall(block)
        total = len(tasks)
        complete = sum(1 for status, _ in tasks if status == "x")
        in_progress = sum(1 for status, _ in tasks if status == "~")
        incomplete = 0
        ignored = 0
        for status, task in tasks:
            if status == "x" or "deferred" in task.lower():
                continue
            if complete > 0 and status == "~" and ignored == 0 and LATER_ROLE_TASK_RE.match(task):
                ignored += 1
                continue
            incomplete += 1
        with_sha = sum(1 for status, task in tasks if status == "x" and re.search(r"\b[0-9a-f]{7,40}\b", task))
        return total, complete, in_progress, incomplete, with_sha
    return 0, 0, 0, 0, 0


def track_incomplete(plan_path: Path) -> int:
    if not plan_path.exists():
        return 0
    text = plan_path.read_text(encoding="utf-8", errors="ignore")
    tasks = TASK_LINE_RE.findall(text)
    return sum(1 for status, task in tasks if status != "x" and "deferred" not in task.lower())


def discover_phases(repo: Path, track_regex: str) -> list[Phase]:
    tracks_dir = measure_dir(repo) / "tracks"
    pattern = re.compile(track_regex) if track_regex else None
    phases: list[Phase] = []
    for track_dir in sorted(path for path in tracks_dir.iterdir() if path.is_dir()):
        if pattern and not pattern.search(track_dir.name):
            continue
        plan = track_dir / "plan.md"
        if not plan.exists():
            continue
        for heading, block in phase_blocks(plan.read_text(encoding="utf-8", errors="ignore")):
            tasks = TASK_LINE_RE.findall(block)
            incomplete = sum(1 for status, task in tasks if status != "x" and "deferred" not in task.lower())
            if incomplete:
                phases.append(Phase(len(phases) + 1, track_dir.name, heading, incomplete, len(tasks)))
    return phases


def closeout_candidates(repo: Path, track_regex: str) -> list[str]:
    pattern = re.compile(track_regex) if track_regex else None
    result: list[str] = []
    for track_dir in sorted(path for path in (measure_dir(repo) / "tracks").iterdir() if path.is_dir()):
        if pattern and not pattern.search(track_dir.name):
            continue
        plan = track_dir / "plan.md"
        if plan.exists() and not plan_closeout_feedback(plan):
            result.append(track_dir.name)
    return result


def split_env_list(name: str, default: str) -> tuple[str, ...]:
    raw = os.environ.get(name, default)
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def ux_paths(repo: Path, baseline: str, track: str = "") -> list[str]:
    """The user-facing changed paths; with a track, only the track's own commits are read.

    A working-tree change has no track id, so it counts in each mode. The failures of
    `track_ux_paths` are not reported here; the command prints them.
    """
    paths, _scope, _errors = track_ux_paths(repo, baseline, track, "ux-paths")
    return paths


def track_ux_paths(repo: Path, baseline: str, track: str, name: str) -> tuple[list[str], TrackScope | None, list[str]]:
    """`ux_paths` in the track scope: the paths, the scope (None in the old mode), and the failures.

    A working-tree change has no track id, so it counts in each mode.
    """
    scope = track_scope(repo, baseline, track) if track else None
    if scope is None:
        return ux_relevant(changed_files(repo, baseline)), None, []
    own, errors = scoped_files(repo, scope, name)
    return ux_relevant(sorted(own | worktree_files(repo))), scope, errors


def ux_relevant(paths: list[str]) -> list[str]:
    include_prefixes = split_env_list("UX_INCLUDE_PREFIXES", "app/src/,app/public/,src/,frontend/,web/,client/")
    include_suffixes = split_env_list("UX_INCLUDE_SUFFIXES", ".tsx,.jsx,.ts,.js,.css,.scss,.html,.dart")
    exclude_prefixes = split_env_list("UX_EXCLUDE_PREFIXES", "measure/,docs/,server/,scripts/,tests/,.github/")
    exclude_parts = split_env_list("UX_EXCLUDE_PARTS", "/__tests__/,/tests/,/test/,/__mocks__/")
    exclude_suffixes = split_env_list(
        "UX_EXCLUDE_SUFFIXES",
        ",".join((*JS_TEST_SUFFIXES, "_test.dart", ".stories.tsx", ".stories.jsx", ".md", ".mdx")),
    )
    relevant: list[str] = []
    for path in paths:
        normalized = path.replace("\\", "/").lstrip("./")
        if normalized.startswith(exclude_prefixes):
            continue
        if any(part in f"/{normalized}" for part in exclude_parts):
            continue
        if normalized.endswith(exclude_suffixes):
            continue
        if normalized.endswith(include_suffixes) and normalized.startswith(include_prefixes):
            relevant.append(path)
    return relevant


def validate_string_list(payload: dict[str, object], field: str) -> list[str]:
    value = payload.get(field)
    if not isinstance(value, list):
        return [f"{field} must be a list of strings"]
    if not all(isinstance(item, str) and item.strip() for item in value):
        return [f"{field} must contain only non-empty strings"]
    return []


def validate_audit_payload(payload: object, role: str) -> list[str]:
    if not isinstance(payload, dict):
        return ["audit result must be a JSON object"]
    feedback: list[str] = []
    if payload.get("schema_version") != AUDIT_SCHEMA_VERSION:
        feedback.append(f"schema_version must be {AUDIT_SCHEMA_VERSION}")
    if payload.get("status") not in AUDIT_STATUSES:
        feedback.append("status must be pass, fail, or inconclusive")
    if not isinstance(payload.get("summary"), str) or not payload["summary"].strip():
        feedback.append("summary must be a non-empty string")
    for field in AUDIT_LIST_FIELDS:
        feedback.extend(validate_string_list(payload, field))
    for field in HARD_BLOCKING_FIELDS:
        if field in payload:
            feedback.extend(validate_string_list(payload, field))
    if payload.get("retry_recommendation") not in RETRY_RECOMMENDATIONS:
        feedback.append("retry_recommendation has an invalid value")
    if payload.get("confidence") not in CONFIDENCE_LEVELS:
        feedback.append("confidence must be low, medium, or high")
    if role == "ux-browser-review":
        feedback.extend(validate_ux_payload(payload))
    if role == "spec-review":
        feedback.extend(validate_spec_review_payload(payload))
    return feedback


def validate_ux_payload(payload: dict[str, object]) -> list[str]:
    feedback: list[str] = []
    applicability = payload.get("ux_applicability")
    if applicability not in {"applicable", "not_applicable"}:
        feedback.append("ux_applicability must be applicable or not_applicable")
    if payload.get("webbridge_status") not in {"healthy", "unhealthy", "not_run"}:
        feedback.append("webbridge_status must be healthy, unhealthy, or not_run")
    evidence = payload.get("webbridge_evidence")
    if not isinstance(evidence, dict):
        return [*feedback, "webbridge_evidence must be an object"]
    for field in ("screenshots", "accessibility_snapshots", "interactions"):
        value = evidence.get(field)
        if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
            feedback.append(f"webbridge_evidence.{field} must be a list of non-empty strings")
    if applicability == "applicable" and all(not evidence.get(field) for field in ("screenshots", "accessibility_snapshots", "interactions")):
        feedback.append("applicable UX audit must include screenshot, accessibility, or interaction evidence")
    if applicability == "not_applicable" and payload.get("webbridge_status") != "not_run":
        feedback.append("not_applicable UX audit must record webbridge_status=not_run")
    return feedback


def validate_spec_review_payload(payload: dict[str, object]) -> list[str]:
    feedback: list[str] = []
    paraphrase = payload.get("paraphrase")
    if not isinstance(paraphrase, dict):
        feedback.append("paraphrase must be an object with proposes and current_system")
    else:
        for field in ("proposes", "current_system"):
            value = paraphrase.get(field)
            if not isinstance(value, str) or not value.strip():
                feedback.append(f"paraphrase.{field} must be a non-empty string")
    findings: dict[str, list[tuple[str, str]]] = {}
    for field in ("blocking_findings", "nonblocking_findings"):
        values = payload.get(field)
        valid: list[tuple[str, str]] = []
        if isinstance(values, list):
            for finding in values:
                if not isinstance(finding, str):
                    continue
                match = SPEC_REVIEW_FINDING_RE.fullmatch(finding)
                if not match or len(finding.splitlines()) != 1:
                    feedback.append(f"spec-review finding has an invalid format: {finding}")
                else:
                    valid.append((match.group(1), finding))
        findings[field] = valid
    for severity, finding in findings["blocking_findings"]:
        if severity != "Blocker":
            feedback.append(f"blocking_findings may contain only [Blocker] findings: {finding}")
    for severity, finding in findings["nonblocking_findings"]:
        if severity == "Blocker":
            feedback.append(f"nonblocking_findings may contain only [Major] or [Nit] findings: {finding}")
    status = payload.get("status")
    blocking = payload.get("blocking_findings")
    if status == "pass" and isinstance(blocking, list) and blocking:
        feedback.append("spec-review status pass requires empty blocking_findings")
    if status == "fail" and payload.get("retry_recommendation") != "escalate_human":
        feedback.append("spec-review status fail requires retry_recommendation escalate_human")
    return feedback


def map_legacy_findings(payload: dict[str, object]) -> list[str]:
    """Map a legacy `findings` list onto the new finding keys, or report why not.

    Each entry maps by its severity tag: an entry with `[Blocker]` goes to
    `blocking_findings`, an entry with `[Major]` or `[Nit]` goes to
    `nonblocking_findings`. The mapped entries extend the lists that are
    already present. The function prints one WARNING that names the new keys
    and returns no feedback when every entry maps. Otherwise it changes nothing
    and returns the rejection.
    """
    findings = payload.get("findings")
    blocking = payload.get("blocking_findings", [])
    nonblocking = payload.get("nonblocking_findings", [])
    if (
        not isinstance(findings, list)
        or not all(isinstance(item, str) and item.strip() for item in findings)
        or not isinstance(blocking, list)
        or not isinstance(nonblocking, list)
    ):
        return ["legacy findings must be a list of non-empty strings to map to blocking_findings/nonblocking_findings"]
    for entry in findings:
        if "[Blocker]" in entry:
            blocking.append(entry)
        elif "[Major]" in entry or "[Nit]" in entry:
            nonblocking.append(entry)
        else:
            return [f"legacy findings entry cannot map to blocking_findings/nonblocking_findings: {entry}"]
    payload["blocking_findings"] = blocking
    payload["nonblocking_findings"] = nonblocking
    del payload["findings"]
    print("WARNING: legacy findings mapped to blocking_findings/nonblocking_findings; write the new keys in new results")
    return []


def read_audit(path: Path, role: str) -> tuple[dict[str, object] | None, list[str]]:
    if not path.exists():
        return None, [f"missing audit result: {path}"]
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, [f"invalid audit JSON: {exc}"]
    if isinstance(payload, dict) and "findings" in payload:
        mapping_feedback = map_legacy_findings(payload)
        if mapping_feedback:
            return None, mapping_feedback
    feedback = validate_audit_payload(payload, role)
    return (payload if not feedback else None), feedback


def passing_audit_feedback(path: Path, role: str) -> list[str]:
    payload, feedback = read_audit(path, role)
    if feedback:
        return feedback
    assert payload is not None
    if payload.get("status") != "pass":
        blockers = payload.get("blocking_findings") or []
        detail = "; ".join(blockers) if isinstance(blockers, list) and blockers else "no blocking_findings provided"
        return [f"audit status must be pass, got {payload.get('status')!r}; {detail}"]
    hard_blockers: list[str] = []
    for field in HARD_BLOCKING_FIELDS:
        values = payload.get(field)
        if isinstance(values, list) and values:
            hard_blockers.append(f"{field} must be empty for a passing audit")
            hard_blockers.extend(f"- {value}" for value in values if isinstance(value, str))
    return hard_blockers


def agent_result_feedback(log_path: str) -> list[str]:
    """The result-block presence feedback for a role log.

    A missing --log-file value skips the check. A missing path, a folder, or
    another non-file path counts as no log and keeps the missing-block message,
    as does a file with no start line — even when a marker word hides inside
    another word. A file with a start line but no end line names the exact
    missing end line and shows the block form.
    """
    if not log_path:
        return []
    if not Path(log_path).is_file():
        return ["missing MEASURE_AGENT_RESULT block"]
    markers = {line.strip() for line in Path(log_path).read_text(encoding="utf-8", errors="ignore").split("\n")}
    if AGENT_RESULT_START in markers and AGENT_RESULT_END in markers:
        return []
    if AGENT_RESULT_START in markers:
        return [
            "missing END_MEASURE_AGENT_RESULT line: the result block must open with the whole line MEASURE_AGENT_RESULT and close with the whole line END_MEASURE_AGENT_RESULT",
            "expected block form: MEASURE_AGENT_RESULT, role: <role>, status: <status>, track: <track>, phase: <phase>, commits: <commits>, tests_run: <tests>, files_changed: <files>, plan_updates: <updates>, known_failures: <failures>, handoff: <handoff>, END_MEASURE_AGENT_RESULT",
        ]
    return ["missing MEASURE_AGENT_RESULT block"]


def has_agent_result(log_path: str) -> bool:
    """A missing path, a folder, or another non-file path counts as no log."""
    if not log_path:
        return True
    path = Path(log_path)
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8", errors="ignore")
    markers = {line.strip() for line in text.split("\n")}
    return AGENT_RESULT_START in markers and AGENT_RESULT_END in markers


def last_result_block(log_path: str) -> list[str] | None:
    """The lines between the start and the end of the last result block, or None.

    The range rule matches `dispositions_feedback`: the block ends at the last
    `END_MEASURE_AGENT_RESULT` line that has a `MEASURE_AGENT_RESULT` line above
    it, and starts at the first `MEASURE_AGENT_RESULT` line after the last end
    line before that start. A log without an end line, a path that is not a
    file, or an empty path gives None.
    """
    if not log_path:
        return None
    path = Path(log_path)
    if not path.is_file():
        return None
    with path.open(encoding="utf-8", errors="ignore", newline="") as handle:
        text = handle.read()
    lines = text.split("\n")
    starts = [index for index, line in enumerate(lines) if line.strip() == AGENT_RESULT_START]
    ends = [index for index, line in enumerate(lines) if line.strip() == AGENT_RESULT_END]
    last_end = -1
    if starts:
        first_start = starts[0]
        for index in ends:
            if first_start < index:
                last_end = index
    if last_end < 0:
        return None
    starts_before_end = [start for start in starts if start < last_end]
    if not starts_before_end:
        return None
    earlier_ends = [index for index in ends if index < starts_before_end[-1]]
    floor = earlier_ends[-1] if earlier_ends else -1
    block_starts = [start for start in starts if floor < start < last_end]
    if not block_starts:
        return None
    start = block_starts[0]
    return lines[start + 1 : last_end]


def block_field(block: list[str], name: str) -> str | None:
    """The stripped value of the first `name:` line of a result block, or None."""
    prefix = f"{name}:"
    for line in block:
        value = line.strip()
        if value.startswith(prefix):
            return value[len(prefix):].strip()
    return None


def dispositions_feedback(log_path: str) -> list[str]:
    """Validate the optional `dispositions:` line of the last result block (S3).

    The line is optional. Without the line, this returns no feedback. The value `none` is
    valid. Any other value is a `;`-separated list of items. Each item must match the whole
    item pattern after `strip()`, and the text of CONTEST and ESCALATE needs a non-space
    character. The log splits on LF only, so a CR or another separator cannot hide an
    invalid item inside the line.

    The block ends at the last `END_MEASURE_AGENT_RESULT` line that has a
    `MEASURE_AGENT_RESULT` line above it. It starts at the first
    `MEASURE_AGENT_RESULT` line after the last `END_MEASURE_AGENT_RESULT` line that comes
    before the last start line of the block, or at the first start line of the log when no
    such end line exists. Every `dispositions:` line in that range is read, so a second
    start line inside the block cannot hide an invalid line above it. A log without an end
    line gives no feedback. A path that is not a file, such as a folder, gives no feedback.
    Each line list is scanned a fixed number of times, so the cost
    grows linearly with the number of log lines.
    """
    if not log_path:
        return []
    path = Path(log_path)
    if not path.is_file():
        return []
    block = last_result_block(log_path)
    if block is None:
        return []
    values: list[str] = []
    for line in block:
        stripped = line.strip()
        if stripped.startswith(DISPOSITIONS_PREFIX):
            # Keep the raw value too: line.strip() would remove a separator or a
            # C1 control at its start or end before the class search sees it.
            raw = line[line.find(DISPOSITIONS_PREFIX) + len(DISPOSITIONS_PREFIX) :]
            if raw.endswith("\r"):
                raw = raw[:-1]
            values.append(raw)
    if len(values) > 1:
        return ["invalid dispositions line: more than one dispositions line"]
    if not values:
        return []
    raw_value = values[0]
    value = raw_value.strip()
    if value == "none":
        # `none` is valid only as the plain value: a separator or another hidden
        # character around it is still a control character.
        if CONTROL_OR_ZERO_WIDTH_RE.search(raw_value):
            return ["invalid dispositions line: control or zero-width character"]
        return []
    feedback: list[str] = []
    seen: set[str] = set()
    for raw in value.split(";"):
        item = raw.strip()
        if not item:
            feedback.append("invalid dispositions line: empty item")
            continue
        match = DISPOSITIONS_ITEM_RE.fullmatch(item)
        if not match:
            feedback.append(f"invalid dispositions line: {item}")
            continue
        text_value = match.group(3)
        if text_value is not None and not text_value.strip():
            feedback.append(f"invalid dispositions line: {item}")
            continue
        finding_id = item.split("=", 1)[0]
        if finding_id in seen:
            feedback.append(f"invalid dispositions line: duplicate finding id {finding_id}")
            continue
        seen.add(finding_id)
    if not feedback and CONTROL_OR_ZERO_WIDTH_RE.search(raw_value):
        feedback.append("invalid dispositions line: control or zero-width character")
    return feedback


GATE_KEYS = (
    "RED_TEST_COMMAND",
    "GREEN_TEST_COMMAND",
    "PROJECT_LINT",
    "PROJECT_CHECKS",
    "PROJECT_TESTS",
    "PROJECT_DEV_URL",
    "GENERATED_CHECK_COMMAND",
)


def load_gates(repo: Path) -> dict[str, str]:
    """Read the committed gate commands from measure/gates.json.

    A missing file is not an error; the environment may supply the values. A
    malformed file prints one INFO line and reads as empty, so a bad edit cannot
    crash the checker; the caller then reports the missing command normally.
    """
    path = measure_dir(repo) / "gates.json"
    if not path.exists():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"INFO: measure/gates.json is unreadable: {exc}", file=sys.stderr)
        return {}
    if not isinstance(payload, dict):
        print("INFO: measure/gates.json is not a JSON object", file=sys.stderr)
        return {}
    gates: dict[str, str] = {}
    for key in GATE_KEYS:
        value = payload.get(key)
        if isinstance(value, str):
            gates[key] = value
        elif value is not None:
            print(f"INFO: measure/gates.json {key} is not a string", file=sys.stderr)
    return gates


def gate_value(repo: Path, key: str) -> str:
    """The gate command: an environment variable wins over measure/gates.json."""
    value = os.environ.get(key, "")
    if value:
        return value
    return load_gates(repo).get(key, "")


def gates_json_state(repo: Path) -> str:
    """The state of measure/gates.json for the missing-command error."""
    path = measure_dir(repo) / "gates.json"
    if not path.exists():
        return "file missing"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "file unreadable or not a JSON object"
    if not isinstance(payload, dict):
        return "file unreadable or not a JSON object"
    return "key absent"


def resolve_runner(explicit: str = "") -> str:
    """The heavy-run wrapper path: --runner wins over MEASURE_HEAVY_RUN wins over PATH."""
    if explicit:
        return explicit
    env = os.environ.get("MEASURE_HEAVY_RUN", "")
    if env:
        return env
    return shutil.which("heavy-run.sh") or ""


# An operator, a redirection, a substitution, a variable, a comment, a backslash, or a second line.
# An exclusion cuts words out of the command, so it must not touch such a command, also inside quotes.
SHELL_SYNTAX_RE = re.compile(r"[;&|<>()$`#\\\n\r]|(^|\s)!(\s|$)")
# One word of a command without that syntax, with its quotes as written.
WORD_RE = re.compile(r"""(?:[^ \t'"]|'[^']*'|"[^"]*")+""")
# A test id or a line number after a file name.
TEST_ID_RE = re.compile(r"(::.*|(:\d+)+)$")
# The same after one item of a list.
ITEM_ID_RE = re.compile(r"(?<=[^:,=])(::[^:,]*|(:\d+)+(?=[:,]|$))")
# The options whose value holds test names, not files.
NAME_OPTIONS = frozenset("--test-name-pattern --test-skip-pattern --testNamePattern --grep --grep-invert --fgrep".split())
# A word that names a test file, or a path under a test folder.
TEST_WORD_RE = re.compile(r"(^|/)(tests?|__tests__|spec)/|(^|/)test[_-][^/]*\.\w+$|([._-](test|spec)|Tests?)\.\w+$|\.bats$")


def normalize_exclude(repo: Path, raw: str) -> str | None:
    """An --exclude value as a repo-relative path, or None when it cannot match."""
    text = raw.strip()
    if not text:
        return None
    candidate = Path(text)
    if candidate.is_absolute():
        try:
            return candidate.resolve().relative_to(repo.resolve()).as_posix()
        except ValueError:
            return None
    cleaned = os.path.normpath(text)
    return None if cleaned == "." else cleaned


def names_file(repo: Path, word: str, exclude: str) -> bool:
    """True when a word is the excluded file, in any spelling of its path."""
    return (repo / os.path.expanduser(TEST_ID_RE.sub("", word))).resolve() == (repo / exclude).resolve()


def selected_values(word: str, before: str = "") -> list[tuple[str, bool]]:
    """(value, it can name a folder) for each value that a word can select by.

    `word` is one argument of the command that runs, and `before` is the argument in front of it.
    A quoted word can hold a command or a folder name with a space, and `--name=value` selects by
    its value. Each item of a `:` or `,` list selects a file or a folder. The items of a name
    option value or of a script name such as `test:unit` name no folder. Only the whole argument
    says which of these it is: the gate reads no text inside it as a command.
    """
    name_value = ("=" in word and word.partition("=")[0] in NAME_OPTIONS
                  or before in NAME_OPTIONS and not word.startswith("-"))
    script = (":" in word and "," not in word and not word.startswith("-")
              and not (before.startswith("-") and "=" not in before))
    values = []
    for part in (word, *word.split()):
        for value in (part, part.partition("=")[2]):
            values.append((value, True))
            values += [(item, False) for item in re.split("[:,]", value) if item != value]
            if not (name_value or script):
                values += [(item, True) for item in re.split("[:,]", ITEM_ID_RE.sub("", value)) if item != value]
    return values


# Maximum readings for a folder list or a word through a link.
BRACE_LIMIT = 256
QUOTED_RE = re.compile(r"""'([^']*)'|"([^"]*)\"""")
# The characters that the shell reads as themselves in quotes, but the matcher reads as a pattern.
QUOTABLE = "*?[{},~"
HIDDEN = {ord(char): 0xE000 + index for index, char in enumerate(QUOTABLE)}
# A hidden character as `fnmatch` and `glob` read it literally.
SHOWN = {0xE000 + index: f"[{char}]" if char in "*?[" else char for index, char in enumerate(QUOTABLE)}


def hide_quoted(word: str) -> str:
    """A word of the command as the shell reads it, with each quoted pattern character hidden."""
    return QUOTED_RE.sub(lambda match: match[match.lastindex].translate(HIDDEN), word)


def collapse_single_braces(text: str) -> str:
    """Replace braces without a comma inside them in one pass, including nested pairs."""
    out = []
    starts = []
    for char in text:
        if char == "{":
            starts.append(len(out))
        elif char == ",":
            starts.clear()  # Each open brace contains this comma.
        elif char == "}" and starts:
            del out[starts.pop():]
            char = "*"
        out.append(char)
    return "".join(out)


def brace_readings(value: str) -> list[str] | None:
    """Each value that the brace lists of a value stand for, or None above BRACE_LIMIT.

    A brace with no `,` reads as `*`. An inner brace opens first, so a nested list opens too.
    """
    readings, todo = [], [value]
    while todo:
        text = collapse_single_braces(todo.pop())
        brace = re.search(r"\{([^{}]*)\}", text)
        if not brace:
            readings.append(text)
            continue
        items = brace[1].split(",")
        if len(readings) + len(todo) + len(items) > BRACE_LIMIT:
            return None
        todo += [text[:brace.start()] + item + text[brace.end():] for item in items]
    return readings


def braces_reach_link(repo: Path, value: str) -> bool | None:
    """True when a reading of a brace value has first folders that go through a symbolic link.

    It opens a brace list only while folders can still follow it, before the first wildcard.
    None when that takes more than BRACE_LIMIT readings.
    """
    todo, count = [value], 0
    while todo:
        text = collapse_single_braces(todo.pop())
        first = re.search(r"[*?\[{]", text)
        fixed = text[:first.start()] if first else text
        if linked_folder(repo, shell_pattern(fixed + "*")):
            return True
        brace = re.search(r"\{([^{}]*)\}", text)
        if not brace or first[0] != "{" or "/" not in text[first.start():]:
            continue
        items = brace[1].split(",")
        count += len(items)
        if count > BRACE_LIMIT:
            return None
        todo += [text[:brace.start()] + item + text[brace.end():] for item in items]
    return False


def brace_stars(value: str) -> str:
    """Replace brace lists with a wildcard. Keep `**` when a nested list contains it.

    Without a comma, only the inner pair changes: `{{.Name}}` becomes `{*}`.
    """
    out: list[str] = []
    opened: list[list] = []  # [output start, nested, listed, input start]
    last_recursive = -1
    for index, char in enumerate(value):
        if char == "{":
            opened.append([len(out), False, False, index])
        elif char == "*" and value.startswith("**", index):
            last_recursive = index
        elif char == "," and opened:
            opened[-1][2] = True
        out.append(char)
        if char != "}" or not opened:
            continue
        start, nested, listed, first = opened.pop()
        if listed or not nested:
            out[start:] = "**" if nested and last_recursive > first else "*"
        if opened:
            opened[-1][1] = True
            opened[-1][2] |= listed
    return "".join(out)


def brace_values(repo: Path, value: str) -> list[str] | None:
    """What the gate matches for a value with a brace: each reading when one goes through a link.

    With no link, check both nested lists and the original inner-only reading.
    Return None when there are too many readings to check.
    """
    linked = braces_reach_link(repo, value)
    if linked is False:
        inner = re.sub(r"\{[^{}]*\}", "*", value)
        if "{" not in inner:
            return [inner]
        # A nested list of literal file names need not stand for every file.
        # Keep the original reading too, and use the broad mask above the bound.
        if re.fullmatch(r"[\w./-]*\{[\w.,{}-]+\}[\w.-]*", value):
            names = brace_readings(value)
            if names and all(re.fullmatch(r"[\w./-]+", name) for name in names):
                return [inner, *names]
        # Adjacent inner wildcards can form `**` before the outer list collapses.
        nested = brace_stars(value)
        return [nested, inner] if nested != inner else [inner]
    return brace_readings(value) if linked else None


def shell_pattern(value: str) -> str:
    """A glob for `fnmatch` and `glob`. The shell reads a leading "~" as the home folder, so a link below it counts."""
    return os.path.expanduser(value.replace("[^", "[!")).translate(SHOWN)


def relative_pattern(repo: Path, written: str) -> str:
    pattern = os.path.normpath(written)
    return os.path.relpath(pattern, repo) if os.path.isabs(pattern) else pattern


def linked_folder(repo: Path, pattern: str) -> tuple[PurePosixPath, Path] | None:
    """(literal first folders, their real folder) of a pattern, when they go through a symbolic link."""
    parts = PurePosixPath(pattern).parts[:-1]
    head = PurePosixPath(*itertools.takewhile(lambda part: not set(part) & set("*?["), parts))
    linked = Path(os.path.realpath(repo / head))  # no error on a loop of links
    return None if linked == Path(os.path.normpath(repo.resolve() / head)) else (head, linked)


def parts_match(names: tuple[str, ...], masks: tuple[str, ...]) -> bool:
    """True when the parts of a glob select the names, or the first folders of them.

    `**` is zero or more folders, and each other part is one name. It keeps each mask position
    that the names so far can reach, so many `**` parts do not multiply the work.
    """
    def skipped(positions: set[int]) -> set[int]:
        for index in range(len(masks) - 1):  # the last `**` takes a name: nothing is below a file
            if index in positions and masks[index] == "**":
                positions.add(index + 1)
        return positions

    positions = skipped({0})
    for name in names:
        reached = set()
        for index in positions:
            if index == len(masks):
                continue
            if masks[index] == "**":
                reached.add(index)
                if index == len(masks) - 1:
                    reached.add(index + 1)
            elif fnmatch.fnmatch(name, masks[index]):
                reached.add(index + 1)
        positions = skipped(reached)
        if len(masks) in positions:
            return True
    return False


def linked_match(repo: Path, pattern: str, file: Path) -> bool:
    """True when the first folders of a glob go through a symbolic link and its rest selects the file.

    `pattern` keeps each `..`, because the shell follows a link before it. A match of a folder
    that holds the file counts too.
    """
    link = linked_folder(repo, pattern)
    if not link or not file.is_relative_to(link[1]):
        return False
    return parts_match(file.relative_to(link[1]).parts, PurePosixPath(pattern).relative_to(link[0]).parts)


def disk_matches(repo: Path, pattern: str) -> set[str]:
    """The real paths that a pattern selects on disk. `**` stands for one folder at most here.

    It reads one part at a time and keeps each real path once, so a loop of links cannot multiply the work.
    """
    found = {str(repo)}
    for part in PurePosixPath(pattern).parts:
        found = {os.path.realpath(os.path.join(folder, name)) for folder in found for name in glob.glob(part, root_dir=folder)}
    return found


def unproven_recursive(repo: Path, pattern: str, file: Path) -> bool:
    """True when the gate cannot prove that a `**` glob leaves the file out.

    It reads each folder under the literal head of the glob, and it follows no link in that read.
    It reads the target of each link once, to find a second link. A head above the repository
    takes the name rule of a link, with no read.
    """
    parts = PurePosixPath(pattern).parts
    head = list(itertools.takewhile(lambda part: not set(part) & set("*?["), parts))
    if ".." in parts[len(head):]:
        return True
    top, root = Path(os.path.realpath(os.path.join(repo, *head))), repo.resolve()
    if top != root and root.is_relative_to(top) and file.is_relative_to(top):
        if any(fnmatch.fnmatch(name, parts[-1]) for name in file.relative_to(top).parts):
            return True
    folders = [(os.path.join(repo, *head), False)]  # (folder, it is behind a link)
    while folders:
        folder, behind = folders.pop()
        try:
            with os.scandir(folder) as entries:
                for entry in entries:
                    if not entry.is_symlink():
                        if entry.is_dir(follow_symlinks=False):
                            folders.append((entry.path, behind))
                        continue
                    if behind:
                        return True
                    target = Path(os.path.realpath(entry.path))
                    if file.is_relative_to(target):
                        names = (entry.name, *file.relative_to(target).parts, file.name)
                        if any(fnmatch.fnmatch(name, parts[-1]) for name in names):
                            return True
                    if entry.is_dir():
                        folders.append((entry.path, True))
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError:
            return True
    return False


def picks_up(repo: Path, word: str, exclude: str, before: str = "", quoted: str = "") -> bool:
    """True when a word would select the excluded file: the file, a folder that holds it, or a glob.

    A quoted word can hold a command, and `--name=value` selects by its value, so each part counts.
    `quoted` is the word as `hide_quoted` gives it. Both readings count: the shell keeps a quoted
    character as itself, and a runner can read the same argument as a pattern.
    """
    file = (repo / exclude).resolve()
    folders = [exclude, *(str(parent) for parent in PurePosixPath(exclude).parents if str(parent) != ".")]
    for value, folder in dict.fromkeys([*selected_values(word, before), *selected_values(quoted or word, before)]):
        value = re.sub(r"(^|/)\.\.\.$", r"\1.", TEST_ID_RE.sub("", value))  # "./..." of Go is a folder
        if not value:
            continue
        readings = brace_values(repo, value) if "{" in value else [value]
        if readings is None:
            return True  # not proven; `apply_exclusions` says why before it comes here
        for reading in [TEST_ID_RE.sub("", item) for item in readings if item]:
            if any(char in reading.translate(SHOWN) for char in "*?[{"):
                written = shell_pattern(reading)
                pattern = relative_pattern(repo, written)
                masks = (pattern, re.sub(r"(^|(?<=/))\*\*/", "", pattern))
                # fnmatch lets "*" cross "/", so it selects no less than the shell or the runner.
                # Through a link, `linked_match` reads the glob one folder at a time instead.
                if linked_match(repo, written, file):
                    return True
                if not linked_folder(repo, written):
                    if any(fnmatch.fnmatch(name, mask) for name in folders for mask in masks):
                        return True
                    # Each recursive component can skip a different number of folders.
                    parts = PurePosixPath(pattern).parts
                    names = PurePosixPath(exclude).parts
                    if "**" in parts and parts_match(names, parts):
                        # A broad brace mask alone does not prove a new recursive match.
                        exact = brace_readings(value) if "{" in value else None
                        if not exact or any(parts_match(names, PurePosixPath(relative_pattern(repo, shell_pattern(item))).parts)
                                            for item in exact):
                            return True
                # A match through a symbolic link has another name, so the files on disk count too.
                # "**" stands for one folder at most here: a full walk follows links through large trees.
                # The pattern as written keeps each "..", which the disk reads after a link.
                if any(file.is_relative_to(found) for mask in (*masks, written) for found in disk_matches(repo, mask)):
                    return True
                if "**" in reading and unproven_recursive(repo, written, file):
                    return True
            elif reading:
                named = (repo / os.path.expanduser(reading).translate(SHOWN)).resolve()
                if file == named or (folder and file.is_relative_to(named)):
                    return True
    return False


def apply_exclusions(command: str, excludes: list[str], repo: Path) -> tuple[str, list[str], str]:
    """Cut each excluded file out of a gate shell command; every other word stays as written.

    The gate never expands or rewrites a word. It refuses when a word that stays would still pick up
    an excluded file. The result is the new command, the excludes that cannot apply, and the reason.
    """
    pending = [raw for raw in excludes if raw.strip()]
    if not pending:
        return command, [], ""
    if SHELL_SYNTAX_RE.search(command):
        return command, pending, "the command has shell syntax, so the gate cannot change it"
    no_file = "command names no matching test file"
    normalized = [(raw, normalize_exclude(repo, raw)) for raw in pending]
    invalid = sorted({raw for raw, cleaned in normalized if cleaned is None})
    if invalid:
        return command, invalid, no_file
    wanted = sorted({cleaned for _, cleaned in normalized if cleaned is not None})
    if any((repo / item).is_dir() for item in wanted):
        return command, wanted, "an exclusion names a folder; name each test file"
    try:
        values = shlex.split(command, posix=True)
    except ValueError:
        return command, wanted, "the command has an open quote"
    valued = sorted({item for before, value in zip(values, values[1:]) if before in NAME_OPTIONS
                     for item in wanted if names_file(repo, value, item)})
    if valued:
        return command, valued, "the file is the value of a name option, so the gate cannot remove it"
    kept = [(word, value) for word, value in zip(WORD_RE.findall(command), values, strict=True)
            if not any(names_file(repo, value, item) for item in wanted)]
    left = [value for _, value in kept]  # an option means what it means in the command that runs
    if any("{" in part and brace_values(repo, part) is None
           for before, value in zip(["", *left], left) for part, _ in selected_values(value, before)):
        return command, wanted, (f"a word takes more than {BRACE_LIMIT} brace readings to check; "
                                 "name each test file, or write fewer brace lists")
    picked = [item for item in wanted
              if any(picks_up(repo, value, item, before, hide_quoted(word)) for before, (word, value) in zip(["", *left], kept))]
    if picked:
        return command, picked, "a word of the command would still pick up the file; name each test file instead"
    missing = [item for item in wanted if not any(names_file(repo, value, item) for value in values)]
    if missing:
        return command, missing, no_file
    if not any(TEST_WORD_RE.search(value) for _, value in kept[1:] if not value.startswith("-")):
        # A runner with no test file left runs everything.
        return command, wanted, "no test file is left, so the runner would run everything"
    return " ".join(word for word, _ in kept), [], ""


def gate_env() -> dict[str, str]:
    """The environment of a gate command: with no TMPDIR from the caller, temp files go under /var/tmp.

    /tmp is a small tmpfs on the host. The rule is the one of heavy-run.sh; the folder is never removed.
    A relative RA_TMP_FALLBACK is under the folder of the caller, and the command runs in --repo.
    A ".." after a link goes to the parent of the link target, as the shell reads it.
    """
    env = dict(os.environ)
    if not env.get("TMPDIR"):
        env["TMPDIR"] = os.path.realpath(env.get("RA_TMP_FALLBACK") or f"/var/tmp/ra-tmp-{os.getuid()}")
        try:
            os.makedirs(env["TMPDIR"], mode=0o700, exist_ok=True)
        except OSError:
            pass
    return env


TAIL_LINES = 30
TAIL_WIDTH = 4000


def gate_command(repo: Path, label: str, command: str, *, expect_failure: bool = False, required: bool = True, runner: str = "", excludes: tuple[str, ...] = (), seen: list[str] | None = None) -> list[str]:
    """Run one gate command. `seen` receives its whole output."""
    if not command:
        return [f"{label} is required but unset"] if required else []
    if excludes:
        changed, unappliable, why = apply_exclusions(command, list(excludes), repo)
        if unappliable:
            return [
                f"--exclude {item} cannot be applied to {label}: {why}"
                for item in unappliable
            ]
        command = changed
    timeout = int(os.environ.get("PROJECT_GATE_TIMEOUT_SECONDS", os.environ.get("ROLE_TIMEOUT_SECONDS", "3600")))
    if runner:
        # The wrapper takes the gate shell string with -c and returns the command exit code.
        result = subprocess.run(
            [runner, "-c", command],
            cwd=str(repo),
            env=gate_env(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
    else:
        result = subprocess.run(
            command,
            cwd=str(repo),
            env=gate_env(),
            shell=True,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            timeout=timeout,
            check=False,
        )
    if seen is not None:
        seen.append(result.stdout)
    passed = result.returncode != 0 if expect_failure else result.returncode == 0
    if passed:
        return []
    expectation = "expected failure" if expect_failure else "expected success"
    return [f"{label} failed ({expectation}, exit {result.returncode}): {command}", output_tail(result.stdout)]


def output_tail(output: str) -> str:
    """The last lines of a failing check; a very long line keeps its beginning."""
    return "\n".join(line if len(line) <= TAIL_WIDTH else f"{line[:TAIL_WIDTH]} [cut]" for line in output.splitlines()[-TAIL_LINES:])


def active_registry_contains(repo: Path, track: str) -> bool:
    registry = measure_dir(repo) / "tracks.md"
    if not registry.exists():
        return False
    active = registry.read_text(encoding="utf-8", errors="ignore").split("## Archived Tracks", 1)[0]
    return re.search(rf"(?<![A-Za-z0-9_.-]){re.escape(track)}(?![A-Za-z0-9_.-])", active) is not None


def registry_description_feedback(repo: Path, track: str) -> list[str]:
    """The archived track's registry entry must carry the metadata description.

    The registry check (`tests/dsh/test-registry.sh`) compares each entry's
    description with the archive metadata, but it only runs when someone runs the
    CLI suite. Closeout runs per finished track, so it is the natural place to
    catch a post-archive metadata edit that left the registry entry behind.
    """
    registry = measure_dir(repo) / "tracks.md"
    if not registry.exists():
        return []
    lines = registry.read_text(encoding="utf-8", errors="ignore").split("\n")
    link = re.compile(rf"\./archive/{re.escape(track)}/")
    index = next((i for i, line in enumerate(lines) if link.search(line)), None)
    if index is None:
        return [f"missing registry entry for {track}"]
    description = ""
    candidate = lines[index + 1] if index + 1 < len(lines) else ""
    if candidate.startswith("  *") and candidate.endswith("*") and "*Link:" not in candidate:
        description = candidate[3:-1]
    if not description:
        return [f"registry entry has no description for {track}"]
    expected = ""
    metadata = measure_dir(repo) / "archive" / track / "metadata.json"
    if metadata.exists():
        try:
            expected = " ".join(str(json.loads(metadata.read_text(encoding="utf-8")).get("description", "")).split())
        except Exception:
            expected = ""
    if not expected and index > 0:
        title_line = lines[index - 1]
        match = re.match(r"- \[x\] \*\*Track: (.+)\*\*$", title_line)
        if match:
            expected = match.group(1)
    if expected and description != expected:
        return [f"registry description differs from metadata for {track}"]
    return []


def plan_closeout_feedback(plan_path: Path) -> list[str]:
    if not plan_path.exists():
        return [f"missing closeout plan: {plan_path}"]
    text = plan_path.read_text(encoding="utf-8", errors="ignore")
    feedback: list[str] = []
    sha_pattern = re.compile(r"\b[0-9a-f]{7,40}\b")
    # The closeout phase is the last phase block of the plan. A deferred task
    # of that phase, or a task whose text names records, closeout, or
    # regenerate, cites its done SHA on the line. Deferred tasks in earlier
    # phases keep the old rule and give no feedback.
    last_heading = max(
        (match.start() for match in re.finditer(r"^## Phase ", text, re.MULTILINE)),
        default=None,
    )
    # Each processed line is (indent, status, covered). A parent covers a
    # sub-box when it is an [x] line that is itself covered.
    processed: list[tuple[int, str, bool]] = []
    for match in re.finditer(r"^(\s*- \[([ ~x])\] (.+))$", text, re.MULTILINE):
        full_line, status, task = match.groups()
        # The regex may capture a newline before a top-level checkbox. Measure
        # only the horizontal white space before the checkbox on its own line.
        prefix = full_line[: full_line.index("- [")]
        indent = len(prefix[prefix.rfind("\n") + 1 :].expandtabs(4))
        has_sha = sha_pattern.search(task) is not None
        lowered = task.lower()
        if "deferred" in lowered:
            is_closeout = (last_heading is not None and match.start() >= last_heading) or any(
                word in lowered for word in ("records", "closeout", "regenerate")
            )
            if not is_closeout:
                # A deferred line gives no feedback. It stays a parent and is covered.
                processed.append((indent, status, True))
                continue
            if not has_sha:
                feedback.append(f"deferred closeout task lacks done SHA: {full_line.strip()}")
                processed.append((indent, status, False))
                continue
            processed.append((indent, status, True))
            continue
        if status != "x":
            feedback.append(f"plan task is not complete: {full_line.strip()}")
            processed.append((indent, status, False))
            continue
        if indent == 0:
            covered = has_sha
        else:
            parent = next((item for item in reversed(processed) if item[0] < indent), None)
            covered = has_sha or (parent is not None and parent[1] == "x" and parent[2])
        if not covered:
            feedback.append(f"completed plan task lacks commit SHA: {full_line.strip()}")
        processed.append((indent, status, covered))
    return feedback


def metadata_closeout_feedback(metadata_path: Path) -> list[str]:
    if not metadata_path.exists():
        return [f"missing metadata: {metadata_path}"]
    try:
        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return [f"metadata is invalid JSON: {exc}"]
    feedback: list[str] = []
    if payload.get("status") != "done":
        feedback.append("metadata status must be done")
    if not isinstance(payload.get("completed"), str) or not payload["completed"].strip():
        feedback.append("metadata must include a completed date")
    return feedback


def final_acceptance_feedback(repo: Path, track: str) -> list[str]:
    """Closeout needs a passing recorded final acceptance."""
    run_dir = measure_dir(repo) / "runs" / track
    candidates = sorted(run_dir.glob("final-acceptance-*.json")) if run_dir.exists() else []
    if not candidates:
        return [f"missing final acceptance: {run_dir / 'final-acceptance-*.json'}"]
    last_feedback: list[str] = []
    for path in reversed(candidates):
        feedback = passing_audit_feedback(path, "final-acceptance")
        if not feedback:
            return []
        last_feedback = [f"final acceptance does not pass: {path}", *feedback]
    return last_feedback


def export_gates_line(keys=("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS")) -> str:
    """What a light code card exports when no project check is set."""
    return f"export {' '.join(f'{key}=\"<command>\"' for key in keys)} in the same shell call, or set them in measure/gates.json"


def light_closeout_feedback(repo: Path, track: str, runner: str = "") -> list[str]:
    """A light code card closes on green project checks and a passing Review A."""
    import measure_prereq as prereq  # lanes_module() has set the path

    feedback: list[str] = []
    keys = ("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS")
    commands = {key: gate_value(repo, key) for key in keys}
    if not any(commands.values()):
        feedback.append(f"light code card needs a project check: {export_gates_line(keys)}")
    for key in keys[:2]:
        feedback.extend(gate_command(repo, key, commands[key], required=False, runner=runner))
    if commands["PROJECT_TESTS"]:
        feedback.extend(project_tests_feedback(repo, runner=runner))
    lanes = prereq.lanes
    head = git_head(repo)
    plan_text = lanes.track_file(repo, track, "plan.md")
    results = prereq.load_results(repo, track)
    phases = lanes.plan_phases(plan_text)
    tokens = [lanes.phase_token(heading) for heading, _ in phases] or [None]
    for token in filter(None, tokens):
        prereq.apply_carried(repo, track, token, head, plan_text, results)
    base = lanes.card_base(repo, track)
    for index, token in enumerate(tokens):
        # Each phase has its own range and its own Review A.
        start, end = base, head
        if token:
            start, end, _heading = lanes.phase_range(repo, plan_text, token, head)
            for entry in prereq.phase_results(results, track, token):
                sha = prereq.audited_head(repo, entry) if entry["role"] == "review-a" else None
                if sha and prereq.is_ancestor(repo, end, sha) and prereq.is_ancestor(repo, sha, head):
                    end = sha
        check = prereq.check_role(repo, track, "review-a", token, end, results, False, phase_base=start or base,
                                  only_phase=len(phases) > 1)
        if not check["ok"]:
            feedback.append(f"{check['problem']}. Fix: {check['fix']}")
    return feedback


def closeout_feedback(repo: Path, track: str, runner: str = "") -> list[str]:
    archive = measure_dir(repo) / "archive" / track
    active = measure_dir(repo) / "tracks" / track
    feedback: list[str] = []
    if active.exists():
        feedback.append(f"track still exists in active tracks: {active}")
    if not archive.exists():
        feedback.append(f"track is missing from archive: {archive}")
    if active_registry_contains(repo, track):
        feedback.append("track is still listed in the active section of measure/tracks.md")
    feedback.extend(plan_closeout_feedback(archive / "plan.md"))
    feedback.extend(metadata_closeout_feedback(archive / "metadata.json"))
    feedback.extend(registry_description_feedback(repo, track))
    lanes = lanes_module()
    answer = lanes.assess(repo, track)
    if answer["sample"]:
        # The sample is a measurement: it is named here and it blocks nothing.
        print(f"INFO: lane sample, run also and record with lane-sample: {', '.join(answer['sample_also']) or 'nothing more'}")
    if not answer["code"]:
        missing = lanes.missing_deliverables(repo, track, answer["files"], lanes.card_base(repo, track))
        feedback.extend(f"not delivered: {path} (named on a `- Paths:` line of the plan)" for path in missing)
    if answer["card_lane"] != "light":
        feedback.extend(final_acceptance_feedback(repo, track))
    else:
        print("INFO: light lane, no final acceptance")
        if answer["code"]:
            feedback.extend(light_closeout_feedback(repo, track, runner))
    if not (measure_dir(repo) / "generated").is_dir():
        print("INFO: no measure/generated folder, skipping the generated freshness check")
    else:
        command = gate_value(repo, "GENERATED_CHECK_COMMAND")
        if not command:
            gates_path = measure_dir(repo) / "gates.json"
            feedback.append(
                f"GENERATED_CHECK_COMMAND is not in the environment and not in {gates_path} ({gates_json_state(repo)})"
            )
        else:
            feedback.extend(gate_command(repo, "GENERATED_CHECK_COMMAND", command, runner=runner))
    if not (archive / CLOSEOUT_MANIFEST).exists():
        feedback.append(f"missing closeout manifest: {archive / CLOSEOUT_MANIFEST}")
    return feedback


# Suffixes of art, text, and document files. A card that changes only these (and
# the records under measure/) runs no code suite at final acceptance.
RECORD_FOLDERS = ("measure/runs/", "measure/tracks/", "measure/archive/")
ASSET_SUFFIXES = frozenset(
    ".png .jpg .jpeg .gif .webp .avif .bmp .tif .tiff .ico .svg"
    " .mp3 .wav .ogg .flac .m4a .aac .opus .mp4 .webm .mov .mkv .avi .m4v .ttf .otf .woff .woff2"
    " .md .rst .adoc .txt .pdf .doc .docx .ppt .pptx .xls .xlsx .odt .ods .odp .rtf .epub".split()
)
# A file in these folders, or with these names, steers an agent, a test, or a build, whatever its suffix.
CODE_FOLDERS = frozenset("agents skills commands prompts tests test __tests__ __snapshots__ fixtures testdata requirements".split())
CODE_NAMES = re.compile(r"(agents|claude|gemini)\.md|cmakelists\.txt|(requirements|constraints).*\.txt")


def is_asset_path(path: str) -> bool:
    if path.startswith(RECORD_FOLDERS):
        return True
    *folders, name = path.lower().split("/")
    if any(folder in CODE_FOLDERS or folder.startswith(".") for folder in folders):
        return False
    return PurePosixPath(name).suffix in ASSET_SUFFIXES and not CODE_NAMES.fullmatch(name)


def is_measure_record(path: str) -> bool:
    """A path under measure/ that is not code: a record folder, or a document."""
    return path.startswith("measure/") and is_asset_path(path)


# A mode that is not a plain file: executable, or a symbolic link.
SPECIAL_MODES = {"100755", "120000"}


def raw_changes(repo: Path, command: str, *args: str) -> list[tuple[bool, str]] | None:
    """(a side has a special mode, path) for each entry of `git diff|log --raw`; None when git fails."""
    raw = git(repo, command, "--raw", "-z", "--no-renames", "--no-abbrev", *args)
    if raw.returncode != 0:
        return None
    fields = raw.stdout.split("\0")
    return [(bool(SPECIAL_MODES & set(meta.strip("\n:").split()[:2])), path) for meta, path in zip(fields[::2], fields[1::2])]


def card_base(repo: Path, track: str) -> str | None:
    """`measure_lanes.card_base` with no phase heading fallback: the base of the asset card check."""
    return lanes_module().card_base(repo, track, fallback=False)


def asset_card(repo: Path, track: str) -> tuple[int, str]:
    """(file count, "") for an art, text, or document card, else (0, why the code suite runs)."""
    if not clean_outside_measure(repo):
        return 0, dirty_tree(repo)[0] if untracked_blockers(repo) else "uncommitted change outside the measure/ records"
    base = card_base(repo, track)
    if base is None:
        return 0, "no track base"
    commits = git(repo, "rev-list", f"{base}..HEAD")
    if commits.returncode != 0:
        return 0, "git cannot list the commits"
    scope = track_scope(repo, base, track)
    others = {sha for sha, _ids in scope.skipped} if scope else set()
    files: set[str] = set()
    for sha in commits.stdout.split():
        if sha in others:
            continue
        paths = commit_paths(repo, sha)
        if paths is None:
            return 0, f"git cannot list commit {sha[:12]}"
        files.update(paths)
    # A mode at any commit of the range counts, also one that a later commit removes.
    history = raw_changes(repo, "log", "--diff-merges=separate", "--no-show-signature", "--format=", f"{base}..HEAD")
    if history is None:
        return 0, "git cannot list the file modes"
    special = {path for odd, path in history if odd}
    code = sorted(path for path in files if path in special or not is_asset_path(path))
    if code:
        first = code[0].replace("\r", "\\r").replace("\n", "\\n")  # the CARD answer is one line
        return 0, f"not an asset or document: {first}" + (f" and {len(code) - 1} more" if len(code) > 1 else "")
    return (len(files), "") if files else (0, "no changed file")


def card_line(count: int, reason: str) -> str:
    if count:
        return f"CARD: asset or document card (files: {count}). No code suite: check the assets and the evidence."
    return f"CARD: code card ({reason}). Run the code suite."


def cmd_card_type(args: argparse.Namespace) -> int:
    print(card_line(*asset_card(repo_root(args.repo), args.track)))
    return 0


PROJECT_TESTS_RECORD = "measure-project-tests.json"
PROJECT_TESTS_RECORD_LIMIT = 20


def common_record_path(repo: Path, name: str) -> Path | None:
    """The gate records sit in the git common folder, which all worktrees share."""
    result = git(repo, "rev-parse", "--git-common-dir")
    return repo / result.stdout.strip() / name if result.returncode == 0 else None


def project_tests_record_path(repo: Path) -> Path | None:
    return common_record_path(repo, PROJECT_TESTS_RECORD)


def project_tests_records(path: Path | None) -> list[dict[str, str]]:
    if path is None:
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(payload, list):
        return []
    return [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("command"), str)
        and isinstance(item.get("runner"), str)
        and re.fullmatch(r"[0-9a-f]{40,64}", str(item.get("commit")))
    ]


CLOSE_RESULT_RECORD = "measure-close-results.json"
CLOSE_RESULT_RECORD_LIMIT = 200
CLOSE_RESULT_SIZE_LIMIT = 1_048_576


def worktree_id(repo: Path) -> str:
    """The git folder of this worktree, seen from the common folder. `git worktree move` keeps it."""
    own, common = (git(repo, "rev-parse", flag).stdout.strip() for flag in ("--git-dir", "--git-common-dir"))
    return os.path.relpath(os.path.realpath(repo / own), os.path.realpath(repo / common))


def close_result_record(repo: Path, rel: str, data: bytes) -> dict[str, str]:
    return {"worktree": worktree_id(repo), "path": rel, "sha256": hashlib.sha256(data).hexdigest()}


def close_result_records(path: Path | None) -> list:
    if path is None:
        return []
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return payload if isinstance(payload, list) else []


def record_close_result(repo: Path, rel: str, data: bytes) -> str | None:
    """Record a close result that the gate wrote. With no record, an executable one reads as a dirty tree.

    None, or "<record path>: <failure>".
    """
    if len(data) > CLOSE_RESULT_SIZE_LIMIT:
        return f"{CLOSE_RESULT_RECORD}: close result exceeds {CLOSE_RESULT_SIZE_LIMIT} bytes"
    path = common_record_path(repo, CLOSE_RESULT_RECORD)
    if path is None:
        return f"{CLOSE_RESULT_RECORD}: git gave no common folder"
    records = [close_result_record(repo, rel, data), *close_result_records(path)][:CLOSE_RESULT_RECORD_LIMIT]
    temporary = path.with_name(f"{path.name}.{os.getpid()}")
    try:
        temporary.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    except OSError as exc:
        with contextlib.suppress(OSError):
            temporary.unlink()
        print(f"INFO: close result not recorded: {path}: {exc.strerror}", file=sys.stderr)
        return f"{path}: {exc.strerror}"
    return None


def untracked_record(repo: Path, rel: str) -> bool:
    """True when an untracked entry is a plain record: no link, no folder, and no executable.

    The bit on disk counts, also with core.fileMode false: a gate command selects a file by it.
    A close result that the gate wrote in this worktree, with its recorded bytes, is the one
    executable that is a record.
    """
    path = repo / rel
    try:
        info = os.lstat(path)
        mode = info.st_mode
        if not stat.S_ISREG(mode):
            return False
        if not mode & 0o111:
            return True
        if info.st_size > CLOSE_RESULT_SIZE_LIMIT:
            return False
        with path.open("rb") as stream:
            data = stream.read(CLOSE_RESULT_SIZE_LIMIT + 1)
        if len(data) > CLOSE_RESULT_SIZE_LIMIT:
            return False
        return close_result_record(repo, rel, data) in close_result_records(common_record_path(repo, CLOSE_RESULT_RECORD))
    except OSError:
        return False


def status_entries(repo: Path) -> list[str] | None:
    """The `git status --porcelain` entries, one for each untracked file; None when git fails."""
    result = git(repo, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--ignore-submodules=none")
    return [entry for entry in result.stdout.split("\0") if entry] if result.returncode == 0 else None


def untracked_blockers(repo: Path, entries: list[str] | None = None) -> list[str]:
    """The untracked entries under measure/ that are no record, so they make the tree dirty."""
    entries = status_entries(repo) or [] if entries is None else entries
    return [entry[3:] for entry in entries
            if entry.startswith("?? measure/") and not (is_measure_record(entry[3:]) and untracked_record(repo, entry[3:]))]


def clean_outside_measure(repo: Path) -> bool:
    """True when no tracked or untracked change sits outside the measure/ records, and git hides no file there.

    A tracked executable or linked file is code, as for `card-type`, so it is no record.
    An untracked executable, link, or folder is none either, apart from the close result of the gate.
    """
    index = git(repo, "ls-files", "-v", "-s", "-z", "--full-name", ":/")
    if index.returncode != 0:
        return False
    for entry in index.stdout.split("\0"):
        # "tag mode object stage<TAB>path". A lower-case tag is assume-unchanged, S is skip-worktree:
        # git status shows no change of such a file.
        meta, _, path = entry.partition("\t")
        if entry and (entry[0].islower() or entry[0] == "S") and (meta.split()[1] in SPECIAL_MODES or not is_measure_record(path)):
            return False
    entries = status_entries(repo)
    if entries is None or untracked_blockers(repo, entries) or not all(is_measure_record(entry[3:]) for entry in entries):
        return False
    if not entries:
        return True
    changes = raw_changes(repo, "diff", "--ignore-submodules=none", "HEAD", "--")
    return changes is not None and not any(special for special, _path in changes)


def dirty_tree(repo: Path, action: str = "") -> tuple[str, str]:
    """(what is wrong, the step that clears it) for a tree that `clean_outside_measure` refuses."""
    names = untracked_blockers(repo)
    if not names:
        return (f"tree is dirty outside the measure/ records{action and ' ' + action}",
                "commit or stash changes outside the measure/ records")
    shown = ", ".join(name.replace("\r", "\\r").replace("\n", "\\n") for name in names[:5])
    more = f" and {len(names) - 5} more" if len(names) > 5 else ""
    return (f"tree is dirty{action and ' ' + action}: untracked under measure/ and no record: {shown}{more}",
            "move each named entry out of the worktree")


def only_measure_changed(repo: Path, older: str, newer: str) -> bool:
    """Compare the two trees. `git log` hides an edit made in a merge resolution."""
    changes = raw_changes(repo, "diff", "--ignore-submodules=none", older, newer, "--")
    return changes is not None and all(is_measure_record(path) and not special for special, path in changes)


def project_tests_feedback(repo: Path, *, runner: str = "", excludes: tuple[str, ...] = (), seen: list[str] | None = None,
                           reuse: bool = True, flake_row: str = "") -> list[str]:
    """Run PROJECT_TESTS, or reuse a pass of the same command through the same runner on the same code.

    `flake_row` marks the pass record of a second run after a flake. A reuse of that record says when the registry lacks the row.
    """
    command = gate_value(repo, "PROJECT_TESTS")
    final, unappliable, _why = apply_exclusions(command, list(excludes), repo) if command and excludes else (command, [], "")
    path = project_tests_record_path(repo)
    head = git_head(repo)
    clean = clean_outside_measure(repo)
    records = project_tests_records(path)
    if reuse and final and not unappliable and head and clean:
        for item in records:
            if item["command"] == final and item["runner"] == runner and only_measure_changed(repo, item["commit"], head):
                print(f"PROJECT_TESTS: PASS reused from {item['commit']}")
                row = item.get("flake_row")
                registry = measure_dir(repo) / "tech-debt.md"
                if row:
                    try:
                        lacks = not registry.is_file() or row not in registry.read_text(encoding="utf-8", errors="ignore").splitlines()
                    except OSError as exc:
                        print(f"PROJECT_TESTS: cannot read measure/tech-debt.md ({exc.strerror}); add this row by hand:")
                        print(f"  {row}")
                        return []
                    if lacks:
                        print("PROJECT_TESTS: the reused pass counted a flake, and measure/tech-debt.md lacks its row; add this row by hand:")
                        print(f"  {row}")
                return []
    feedback = gate_command(repo, "PROJECT_TESTS", command, runner=runner, excludes=excludes, seen=seen)
    if feedback:
        return feedback
    if not head or git_head(repo) != head:
        print("INFO: PROJECT_TESTS pass not recorded: HEAD moved or is unavailable")
        return []
    if not clean or not clean_outside_measure(repo):
        print(f"INFO: PROJECT_TESTS pass not recorded: {dirty_tree(repo)[0]}")
        return []
    if not path:
        print("INFO: PROJECT_TESTS pass not recorded: git gave no common folder")
        return []
    record = {"commit": head, "command": final, "runner": runner, **({"flake_row": flake_row} if flake_row else {})}
    records = [record, *records][:PROJECT_TESTS_RECORD_LIMIT]
    temporary = path.with_name(f"{path.name}.{os.getpid()}")
    try:
        temporary.write_text(json.dumps(records, indent=2) + "\n", encoding="utf-8")
        os.replace(temporary, path)
    except OSError as exc:
        print(f"INFO: PROJECT_TESTS pass not recorded: {exc}")
    return []


def normalize_role(role: str) -> str:
    normalized = ROLE_ALIASES.get(role)
    if not normalized:
        valid = ", ".join(sorted(set(ROLE_ALIASES.values())))
        raise SystemExit(f"ERROR: unknown role {role!r}. Valid roles: {valid}")
    return normalized


def cmd_status(args: argparse.Namespace) -> int:
    repo = repo_root(args.repo)
    phases = discover_phases(repo, args.track)
    candidates = closeout_candidates(repo, args.track)
    print(f"repo: {repo}")
    print(f"head: {git_head(repo)}")
    dirty = git_status(repo).strip()
    print("worktree: dirty" if dirty else "worktree: clean")
    if dirty:
        print(dirty)
    print(f"incomplete_phases: {len(phases)}")
    for phase in phases:
        print(f"[{phase.number}] {phase.track} -- {phase.heading} ({phase.incomplete}/{phase.total} remaining)")
    if phases:
        first = phases[0]
        print(f"next_phase: {first.track} -- {first.heading}")
    print(f"closeout_candidates: {len(candidates)}")
    for idx, track in enumerate(candidates, 1):
        print(f"[C{idx}] {track}")
    return 0


def cmd_audit_result(args: argparse.Namespace) -> int:
    role = normalize_role(args.role)
    _payload, feedback = read_audit(Path(args.file), role)
    if feedback:
        for item in feedback:
            print(f"FAIL: {item}")
        return 1
    print("PASS: audit result is valid")
    return 0


def cmd_ux_paths(args: argparse.Namespace) -> int:
    repo = repo_root(args.repo)
    if args.track:
        paths, scope, errors = track_ux_paths(repo, args.baseline, args.track, "ux-paths")
        if scope is not None:
            # stderr keeps stdout one path on each line.
            print_skipped("ux-paths", scope, stream=sys.stderr)
        if errors:
            for item in errors:
                print(f"FAIL: {item}")
            return 1
    else:
        paths = ux_paths(repo, args.baseline)
    for path in paths:
        print(path)
    if args.require and not paths:
        print("FAIL: no UX-relevant paths found")
        return 1
    return 0


def cmd_closeout(args: argparse.Namespace) -> int:
    repo = repo_root(args.repo)
    runner = resolve_runner(getattr(args, "runner", "") or "")
    feedback = closeout_feedback(repo, args.track, runner)
    if feedback:
        for item in feedback:
            print(f"FAIL: {item}")
        return 1
    print("PASS: closeout checks passed")
    return 0


def lanes_module():
    """measure_lanes, the one copy of the lane rules. It imports this module, so the import is late."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import measure_lanes

    return measure_lanes


def cmd_lane(args: argparse.Namespace) -> int:
    lanes = lanes_module()
    import measure_prereq as prereq  # lanes_module() has set the path

    answer = prereq.lane_answer(repo_root(args.repo), args.track, phase=args.phase, requested=args.lane or None)
    if args.json:
        print(json.dumps(answer, indent=2, sort_keys=True))
    else:
        print("\n".join(lanes.report_lines(answer)))
    return 0


def cmd_lane_sample(args: argparse.Namespace) -> int:
    lanes = lanes_module()
    key = lanes.card_key(repo_root(args.repo), args.track)
    if not lanes.record_finding(key, args.found, args.serious == "yes"):
        print(f"FAIL: the lane state file holds no card {key}; run `lane` for the track first")
        return 1
    print("PASS: finding recorded")
    return 0


def cmd_project_tests(args: argparse.Namespace) -> int:
    repo = repo_root(args.repo)
    runner = resolve_runner(args.runner)
    for item in args.exclude:
        print(f"INFO: excluded {item}")
    if not runner:
        print("INFO: no heavy-run wrapper found; running gate commands directly")
    feedback = project_tests_feedback(repo, runner=runner, excludes=tuple(args.exclude))
    if feedback:
        for item in feedback:
            print(f"FAIL: {item}")
        return 1
    print("PASS: project tests gate passed")
    return 0


def cmd_role_gate(args: argparse.Namespace) -> int:
    repo = repo_root(args.repo)
    role = normalize_role(args.role)
    plan = measure_dir(repo) / "tracks" / args.track / "plan.md"
    feedback: list[str] = []
    runner = resolve_runner(getattr(args, "runner", "") or "")
    excludes = tuple(getattr(args, "exclude", None) or ())
    for item in excludes:
        print(f"INFO: excluded {item}")
    if not runner and role in {"mid-red", "jr-green", "adversarial-testing", "final-acceptance"}:
        print("INFO: no heavy-run wrapper found; running gate commands directly")

    if args.log_file and Path(args.log_file).exists():
        feedback.extend(dispositions_feedback(args.log_file))

    feedback.extend(agent_result_feedback(args.log_file))

    if role == "strategy":
        strategy = measure_dir(repo) / "tracks" / args.track / "test-strategy.md"
        if not strategy.exists():
            feedback.append(f"missing test strategy: {strategy}")
    elif role == "mid-red":
        scope = track_scope(repo, args.baseline, args.track)
        if scope is None:
            if args.baseline and git_head(repo) == (resolved_baseline(repo, args.baseline) or args.baseline):
                feedback.append("expected committed Red-phase test change, but HEAD did not advance")
        else:
            print_skipped(role, scope)
            if not scope.own:
                feedback.append(
                    f"expected committed Red-phase test change, but baseline..HEAD has no commit of track {args.track}"
                )
        total, _complete, in_progress, incomplete, _with_sha = phase_counts(plan, args.phase)
        if total == 0:
            feedback.append(f"could not find phase {args.phase!r} in {plan}")
        elif in_progress == 0 and incomplete > 0:
            feedback.append("expected at least one current phase task marked [~]")
        if scope is None:
            non_test = non_test_committed_files(repo, args.baseline)
        else:
            own_paths, errors = scoped_files(repo, scope, role)
            feedback.extend(errors)
            non_test = non_test_paths(own_paths)
        if non_test:
            feedback.append("Mid Red changed non-test/non-Measure files")
            feedback.extend(f"- {path}" for path in non_test)
        block = last_result_block(args.log_file) if args.log_file and Path(args.log_file).is_file() else None
        red_kind = block_field(block, "red_kind") if block is not None else None
        if red_kind is None:
            feedback.extend(gate_command(repo, "RED_TEST_COMMAND", gate_value(repo, "RED_TEST_COMMAND"), expect_failure=True, runner=runner, excludes=excludes))
        elif red_kind != "gap_closing":
            feedback.append(f"unknown red_kind: {red_kind}; expected red_kind: gap_closing or no red_kind line")
            feedback.extend(gate_command(repo, "RED_TEST_COMMAND", gate_value(repo, "RED_TEST_COMMAND"), expect_failure=True, runner=runner, excludes=excludes))
        else:
            gaps = block_field(block, "gaps")
            proof = block_field(block, "breakage_proof")
            if not gaps:
                feedback.append("gap-closing Red round needs a non-empty gaps: line with the covered gaps")
            if not proof:
                feedback.append("gap-closing Red round needs a non-empty breakage_proof: line with the mutation or neutralized-code run")
            if gaps and proof:
                feedback.extend(gate_command(repo, "RED_TEST_COMMAND", gate_value(repo, "RED_TEST_COMMAND"), runner=runner, excludes=excludes))
    elif role == "jr-green":
        scope = track_scope(repo, args.baseline, args.track)
        if scope is None:
            if args.baseline and git_head(repo) == (resolved_baseline(repo, args.baseline) or args.baseline):
                feedback.append("expected committed Green-phase implementation change, but HEAD did not advance")
        else:
            print_skipped(role, scope)
            if not scope.own:
                feedback.append(
                    f"expected committed Green-phase implementation change, but baseline..HEAD has no commit of track {args.track}"
                )
        total, complete, _in_progress, incomplete, with_sha = jr_green_phase_counts(plan, args.phase)
        if total == 0:
            feedback.append(f"could not find phase {args.phase!r} in {plan}")
        elif incomplete:
            feedback.append(f"current phase still has {incomplete} non-deferred incomplete tasks")
        if complete > with_sha:
            feedback.append("some completed [x] tasks lack commit SHA evidence")
        feedback.extend(gate_command(repo, "GREEN_TEST_COMMAND", gate_value(repo, "GREEN_TEST_COMMAND"), runner=runner, excludes=excludes))
    elif role in {
        "review-a",
        "review-b",
        "review-c",
        "phase-acceptance",
        "adversarial-testing",
        "ux-browser-review",
        "final-acceptance",
        "closeout",
        "spec-review",
        "orchestrator-audit",
    }:
        if not args.result_file:
            feedback.append("--result-file is required for audit roles")
        else:
            feedback.extend(passing_audit_feedback(Path(args.result_file), role))
        if role in {"review-a", "review-b", "review-c", "phase-acceptance"}:
            total, _complete, _in_progress, incomplete, _with_sha = phase_counts(plan, args.phase)
            if total == 0:
                feedback.append(f"could not find phase {args.phase!r} in {plan}")
            elif incomplete:
                feedback.append(f"current phase still has {incomplete} non-deferred incomplete tasks")
        if role == "adversarial-testing":
            feedback.extend(project_tests_feedback(repo, runner=runner, excludes=excludes))
        if role == "ux-browser-review":
            paths, scope, errors = track_ux_paths(repo, args.baseline, args.track, role)
            if scope is not None:
                print_skipped(role, scope)
            feedback.extend(errors)
            if paths and not gate_value(repo, "PROJECT_DEV_URL"):
                feedback.append("UX-relevant files changed but PROJECT_DEV_URL is unset")
        if role == "final-acceptance":
            remaining = track_incomplete(plan)
            if remaining:
                feedback.append(f"track still has {remaining} non-deferred incomplete tasks")
            count, reason = asset_card(repo, args.track)
            print(card_line(count, reason))
            if not count:
                feedback.extend(gate_command(repo, "PROJECT_LINT", gate_value(repo, "PROJECT_LINT"), runner=runner, excludes=excludes))
                feedback.extend(gate_command(repo, "PROJECT_CHECKS", gate_value(repo, "PROJECT_CHECKS"), runner=runner, excludes=excludes))
                feedback.extend(project_tests_feedback(repo, runner=runner, excludes=excludes))
        if role == "closeout":
            feedback.extend(closeout_feedback(repo, args.track, runner))
        if role == "spec-review":
            if not args.baseline:
                feedback.append("--baseline is required for spec-review")
            else:
                resolved = git(repo, "rev-parse", "--verify", "--quiet", f"{args.baseline}^{{commit}}")
                if resolved.returncode != 0:
                    feedback.append(f"--baseline does not resolve to a commit: {args.baseline}")
                else:
                    # The tree diff runs in each mode, so a failure of git fails the gate first.
                    listed = git(repo, "diff", "--name-only", "--no-renames", "-z", f"{args.baseline}..HEAD")
                    if listed.returncode != 0:
                        lines = listed.stdout.splitlines()
                        line = lines[0] if lines else ""
                        feedback.append(f"spec-review could not list committed files: {line}")
                    else:
                        scope = track_scope(repo, args.baseline, args.track)
                        if scope is None:
                            paths = listed.stdout.split("\0")
                            if paths and paths[-1] == "":
                                paths.pop()
                            paths.extend(sorted(history_files(repo, args.baseline) - set(paths)))
                        else:
                            print_skipped(role, scope)
                            own_paths, errors = scoped_files(repo, scope, role)
                            feedback.extend(errors)
                            paths = list(own_paths)
                        paths.sort()
                        outside = [path for path in paths if not path.startswith("measure/runs/")]
                        if outside:
                            feedback.append("spec-review committed files outside measure/runs/")
                            feedback.extend(f"- {path}" for path in outside)

    if feedback:
        for item in feedback:
            print(f"FAIL: {item}")
        return 1
    print(f"PASS: {role} gate passed")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    status = sub.add_parser("status", help="show incomplete phases and closeout candidates")
    status.add_argument("--repo", default="")
    status.add_argument("--track", default="", help="optional track regex")
    status.set_defaults(func=cmd_status)

    audit = sub.add_parser("audit-result", help="validate an audit result JSON file")
    audit.add_argument("--role", required=True)
    audit.add_argument("--file", required=True)
    audit.set_defaults(func=cmd_audit_result)

    ux = sub.add_parser("ux-paths", help="print user-facing changed files since baseline")
    ux.add_argument("--repo", default="")
    ux.add_argument("--baseline", default="")
    ux.add_argument("--track", default="", help="optional track id: skip the commits of other tracks")
    ux.add_argument("--require", action="store_true")
    ux.set_defaults(func=cmd_ux_paths)

    closeout = sub.add_parser("closeout", help="validate archived Measure closeout state")
    closeout.add_argument("--repo", default="")
    closeout.add_argument("--track", required=True)
    closeout.add_argument("--runner", default="", help="heavy-run wrapper path; wins over MEASURE_HEAVY_RUN and PATH")
    closeout.set_defaults(func=cmd_closeout)

    card = sub.add_parser("card-type", help="say whether final acceptance of a track runs the code suite")
    card.add_argument("--repo", default="")
    card.add_argument("--track", required=True)
    card.set_defaults(func=cmd_card_type)

    lane = sub.add_parser("lane", help="say the lane of a card, its reviews, and its acceptances")
    lane.add_argument("--repo", default="")
    lane.add_argument("--track", required=True)
    lane.add_argument("--phase", default="")
    lane.add_argument("--lane", default="", help="raise the lane; a lower value is ignored")
    lane.add_argument("--json", action="store_true")
    lane.set_defaults(func=cmd_lane)

    sample = sub.add_parser("lane-sample", help="record what the full set of a sampled card found that its lane missed")
    sample.add_argument("--repo", default="")
    sample.add_argument("--track", required=True)
    sample.add_argument("--found", required=True)
    sample.add_argument("--serious", required=True, choices=("yes", "no"))
    sample.set_defaults(func=cmd_lane_sample)

    tests = sub.add_parser("project-tests", help="run PROJECT_TESTS or reuse a pass on the same code")
    tests.add_argument("--repo", default="")
    tests.add_argument("--runner", default="", help="heavy-run wrapper path; wins over MEASURE_HEAVY_RUN and PATH")
    tests.add_argument("--exclude", action="append", default=[], help="repo-relative test file to leave out; repeatable")
    tests.set_defaults(func=cmd_project_tests)

    role = sub.add_parser("role-gate", help="run the gate for one role handoff")
    role.add_argument("--repo", default="")
    role.add_argument("--role", required=True, help="opencode subagent_type (e.g. measure-jr-green)")
    role.add_argument("--track", required=True)
    role.add_argument("--phase", default="")
    role.add_argument("--baseline", default="")
    role.add_argument("--result-file", default="")
    role.add_argument("--log-file", default="")
    role.add_argument("--runner", default="", help="heavy-run wrapper path; wins over MEASURE_HEAVY_RUN and PATH")
    role.add_argument("--exclude", action="append", default=[], help="repo-relative test file to leave out; repeatable")
    role.set_defaults(func=cmd_role_gate)

    return parser


def main() -> int:
    args = build_parser().parse_args()
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
