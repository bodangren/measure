"""The lane of a card: light, standard, or full, and the gates that the lane requires.

This module is the only copy of the lane rules. The `lane` command, the prerequisite
check, the closeout gate, and the exclusion script use it.

The lane comes from the files that the card changes: the paths that advantage-pr
`track-scope` gives from the track base to HEAD, plus the uncommitted ones. A person
can only raise it. When the script does not know, the lane is standard.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also with `python3 -I`
import measure_interphase_checks as mic  # noqa: E402 - the gate code and the asset rules

LANES = ("light", "standard", "full")
REVIEWS = ("review-a", "review-b", "review-c", "ux-browser-review")

# Words of a path that names sign-in, access rights, payments, or a database change. They give lane full.
FULL_RE = re.compile(
    r"\b(auth|authn|authz|authentication|authorization|authorize|oauth|sso|signin|signup|sign (in|up|out)|log ?(in|out)"
    r"|passwords?|credentials?|sessions?|permissions?|access|acl|rbac|rls|polic(y|ies)|roles?"
    r"|payments?|billing|invoices?|checkout|subscriptions?|stripe"
    r"|migrations?|migrate|schemas?|prisma|drizzle|sql)\b"
)
# Words of a path that asks for Review B in lane standard.
STUDENT_RE = re.compile(r"\b(students?|enrollments?|rosters?|security)\b")
DATABASE_RE = re.compile(r"\b(migrations?|migrate|schemas?|prisma|drizzle|sql)\b")
# Destructive SQL and bulk deletion in an added line.
DESTRUCTIVE_RE = re.compile(
    r"\bdrop\s+(table|database|schema|column)\b"
    r"|\btruncate\s+table\b"
    r"|\bdelete\s+from\s+[\"`\w.]+\s*(where\b|;|[\"'`)]|$)"
    r"|\.(deletemany|delete_many|bulkdelete|bulk_delete|removemany|deleteall|delete_all|destroyall|destroy_all)\s*\("
    r"|\.delete\(\)\s*\.(eq|neq|in|lt|lte|gt|gte|match|filter|not)\("
    r"|\bdb\.delete\(",
    re.IGNORECASE | re.MULTILINE,
)
DOCUMENT_SUFFIXES = (".md", ".mdx", ".txt", ".rst", ".adoc")
# A test file for the lane. It is stricter than the binding rule: a product folder
# named `tests` below the top of the repository is product code.
TEST_RE = re.compile(
    r"(\.(test|spec)\.[cm]?[jt]sx?|_test\.(go|py|dart)|\.bats)$"
    r"|(^|/)test[_-][^/]*\.(py|sh)$"
    r"|^tests?/|(^|/)__tests__/"
)
LINT_RE = re.compile(
    r"(^|/)(\.editorconfig|\.flake8|\.shellcheckrc|\.?ruff\.toml|biome\.jsonc?"
    r"|\.(prettier|eslint|stylelint)(rc|ignore)[^/]*|\.markdownlint[^/]*"
    r"|(prettier|eslint|stylelint)\.config\.[cm]?[jt]s)$"
)
SCREEN_SUFFIXES = (".tsx", ".jsx", ".vue", ".svelte", ".astro", ".css", ".scss", ".sass", ".less", ".html", ".dart", ".erb", ".ejs", ".hbs")
ROUTE_RE = re.compile(r"(^|/)(api|routes?)/|(^|/)(route|\+server)\.[cm]?[jt]sx?$")
CONTRACT_RE = re.compile(r"(^|/)contracts?/|openapi|swagger|\.(graphql|gql|proto)$")

# A phase heading with this marker goes live by itself.
GOES_LIVE = "[goes_live]"
# The one scope rule of a track (MEASURE_TRACK_SCOPE names another path).
TRACK_SCOPE = "Desktop/advantage-pr/scripts/jobs/track-scope"

# The tenth-card full check is a measurement. It ends after this count or this date.
SAMPLE_EVERY = 10
SAMPLE_LIMIT = 20
SAMPLE_LAST_DAY = "2027-01-31"


def words(path: str) -> str:
    return " ".join(word.lower() for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+", path))


def sensitive_path(path: str) -> bool:
    """A path that names sign-in, access rights, student data, payments, or a database change."""
    text = words(path)
    return bool(FULL_RE.search(text) or STUDENT_RE.search(text))


def phase_token(text: str) -> str | None:
    match = re.search(r"phase\s+([A-Za-z0-9.]+)", text, re.IGNORECASE)
    return match.group(1).rstrip(".").lower() if match else None


def plan_phases(plan_text: str) -> list[tuple[str, str | None]]:
    phases = []
    for line in plan_text.splitlines():
        if line.startswith("## ") and phase_token(line):
            base = re.search(r"\[phase_base_sha:\s*([0-9a-fA-F]{7,40})\]", line)
            phases.append((line[3:].strip(), base.group(1) if base else None))
    return phases


def is_code(path: str, special: set[str] | frozenset[str] = frozenset()) -> bool:
    """Not a document, an asset, or a record. A skill or agent instruction file is code."""
    return path in special or not mic.is_asset_path(path)


def light_code(path: str) -> bool:
    """A test file, or lint, format, or editor settings: no user, data, or sign-in effect."""
    return bool(TEST_RE.search(path) or LINT_RE.search(path))


def destructive(path: str, added: dict[str, str]) -> bool:
    return not path.lower().endswith(DOCUMENT_SUFFIXES) and bool(DESTRUCTIVE_RE.search(added.get(path, "")))


def classify(files, *, special=frozenset(), added=None, plan_paths=(), open_tasks=False, known=True) -> dict:
    """The lane of a set of changed files. It reads no repository."""
    added = added or {}
    files = sorted(set(files))
    code = [path for path in files if is_code(path, special)]
    unknown = None if known else "git gave no answer for the files of the card"
    if not code:
        # Before any code exists, the Paths line of the plan says what the card will change.
        delivered = [path for path in files if not path.startswith("measure/")]
        code = [entry for entry in plan_paths
                if not mic.is_asset_path(entry) and not any(p == entry or p.startswith(entry + "/") for p in delivered)]
        if not code and not delivered and not plan_paths and (open_tasks or not files):
            unknown = unknown or "no changed file and no Paths line in the plan"
    product = [path for path in code if not light_code(path)]
    full = [f"{path}: sign-in, access, payment, or migration path" for path in product if FULL_RE.search(words(path))]
    full += [f"{path}: an added line deletes data" for path in product if destructive(path, added)]
    if full:
        lane, reasons = "full", full
    elif unknown:
        lane, reasons = "standard", [unknown]
    elif not code:
        lane, reasons = "light", ["no code: documents, assets, or records only"]
    elif not product:
        lane, reasons = "light", [f"{path}: test or lint settings" for path in code]
    else:
        lane, reasons = "standard", [f"{path}: code" for path in product]
    return {"lane": lane, "code": bool(code), "reasons": reasons}


def requirements(lane: str, files, *, special=frozenset(), added=None, dev_url=False, goes_live=False, known=True) -> dict:
    """The reviews and acceptances that a lane requires for a set of changed files.

    `fixed` holds the reviews that a test strategy cannot remove.
    """
    added = added or {}
    code = [path for path in files if is_code(path, special)]
    product = [path for path in code if not light_code(path)]
    screen = any(path.lower().endswith(SCREEN_SUFFIXES) for path in product)
    route = any(ROUTE_RE.search(path) for path in product)
    contract = any(CONTRACT_RE.search(path) for path in product)
    sensitive = any(sensitive_path(path) or destructive(path, added) for path in product)
    database = any(DATABASE_RE.search(words(path)) or destructive(path, added) for path in product)
    wanted: set[str] = set()
    fixed: set[str] = set()
    if lane == "light":
        wanted = {"review-a"} if code else set()
    elif not known:
        wanted = {"review-a", "review-b", "review-c"}
    elif code and lane == "full":
        wanted = {"review-a", "review-b", "review-c"} | ({"ux-browser-review"} if screen and dev_url else set())
        fixed = {"review-a"} | ({"review-b"} if sensitive or route else set())
    elif not code and not any(not path.startswith("measure/") for path in files):
        wanted = {"review-a"}  # no delivered file in scope: what was done is not known
    elif code:
        wanted = {"review-a"}
        if sensitive or route:
            wanted.add("review-b")
        # A screen gets one of the two, never both.
        if screen:
            wanted.add("ux-browser-review" if dev_url else "review-c")
        elif route or contract:
            wanted.add("review-c")
    return {
        "reviews": [role for role in REVIEWS if role in wanted],
        "fixed": [role for role in REVIEWS if role in fixed],
        "phase_acceptance": lane == "full" or (lane == "standard" and (goes_live or database)),
        "final_acceptance": lane != "light",
    }


# ---------------------------------------------------------------------------
# The repository


def git(repo: Path, *args: str) -> str | None:
    done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], capture_output=True)
    return done.stdout.decode("utf-8", "surrogateescape") if done.returncode == 0 else None


def commit_of(repo: Path, ref: str | None) -> str | None:
    if not ref:
        return None
    out = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return out.strip() if out else None


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", older, newer) is not None


def scope_paths(repo: Path, track: str, base: str, head: str) -> set[str] | None:
    """The paths of the track in base..head, as advantage-pr `track-scope` gives them; None with no answer."""
    tool = os.environ.get("MEASURE_TRACK_SCOPE") or str(Path.home() / TRACK_SCOPE)
    try:
        proc = subprocess.run([tool, track, f"{base}..{head}"], cwd=str(repo), capture_output=True, timeout=600)
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    lines = proc.stdout.decode("utf-8", "surrogateescape").split("\n")
    return {line[len("PATH "):] for line in lines if line.startswith("PATH ")}


def track_file(repo: Path, track: str, name: str) -> str:
    """A file of the track, also after the track moved to the archive."""
    for folder in ("tracks", "archive"):
        path = repo / "measure" / folder / track / name
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="ignore")
    return ""


def plan_path_entries(plan_text: str) -> list[str]:
    """The paths that the `- Paths:` line of a plan names, as `track-scope` reads it."""
    out = []
    for line in plan_text.splitlines():
        match = re.match(r"(- )?Paths:(.*)", line.strip())
        if match:
            out.extend(part for part in (p.strip().strip("`").rstrip("/") for p in match.group(2).split(",")) if part)
    return out


def has_open_task(plan_text: str) -> bool:
    return any(status != "x" and "deferred" not in task.lower() for status, task in mic.TASK_LINE_RE.findall(plan_text))


def card_base(repo: Path, track: str) -> str | None:
    base = mic.card_base(repo, track)
    if base:
        return base
    for _heading, named in plan_phases(track_file(repo, track, "plan.md")):
        return commit_of(repo, named)
    return None


def uncommitted(repo: Path) -> list[str]:
    changed = git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD") or ""
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", "-z") or ""
    return [path for path in (changed + untracked).split("\0") if path]


def range_files(repo: Path, track: str, base: str | None, head: str) -> tuple[set[str], bool]:
    """The files of the card from base to head (and the working tree at HEAD), and whether git answered."""
    if base is None:
        return set(), False
    files = scope_paths(repo, track, base, head)
    known = files is not None
    if files is None:
        # Each path of the range: it can only raise the lane.
        files = set(filter(None, (git(repo, "diff", "--name-only", "--no-renames", "-z", base, head) or "").split("\0")))
    if head == commit_of(repo, "HEAD"):
        files = files | set(uncommitted(repo))
    return files, known


def added_lines(repo: Path, base: str | None, head: str, files) -> dict[str, str]:
    """The added lines of each code file that can delete data."""
    if base is None:
        return {}
    worktree = head == commit_of(repo, "HEAD")
    out: dict[str, str] = {}
    for path in files:
        if light_code(path) or path.lower().endswith(DOCUMENT_SUFFIXES) or not is_code(path):
            continue
        diff = git(repo, "diff", "-U0", "--no-renames", "--no-ext-diff", base, *([] if worktree else [head]), "--", path) or ""
        lines = [line[1:] for line in diff.splitlines() if line.startswith("+") and not line.startswith("+++ ")]
        if not diff and worktree and (repo / path).is_file() and git(repo, "ls-files", "--", path) == "":
            lines = (repo / path).read_text(encoding="utf-8", errors="ignore").splitlines()
        out[path] = "\n".join(lines)
    return out


def special_paths(repo: Path, base: str | None, head: str) -> set[str]:
    """The paths with an executable or link mode at any commit of the range."""
    if base is None:
        return set()
    history = mic.raw_changes(repo, "log", "--diff-merges=separate", "--no-show-signature", "--format=", f"{base}..{head}")
    return {path for odd, path in history or () if odd}


def phase_range(repo: Path, plan_text: str, token: str | None, head: str, override: str | None = None) -> tuple[str | None, str, str]:
    """(base, end, heading) of one phase. It ends where the next phase with a base starts, else at head."""
    phases = plan_phases(plan_text)
    for index, (heading, named) in enumerate(phases):
        if phase_token(heading) != token:
            continue
        base = override or commit_of(repo, named)
        for _later, start in phases[index + 1:]:
            end = commit_of(repo, start)
            if base and end and end != base and is_ancestor(repo, base, end) and is_ancestor(repo, end, head):
                return base, end, heading
        return base, head, heading
    return override, head, ""


# ---------------------------------------------------------------------------
# The sample counter: one state file for all repositories


def state_path() -> Path:
    return Path(os.environ.get("MEASURE_LANE_STATE") or Path.home() / ".local/state/measure/lanes.json")


def today() -> str:
    return os.environ.get("MEASURE_LANE_TODAY") or datetime.date.today().isoformat()


@contextlib.contextmanager
def state_file():
    """The state under a lock; a change is written back. None when the file is broken."""
    path = state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(f"{path}.lock", "w", encoding="utf-8") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"version": 1, "cards": {}}
            if not isinstance(data.get("cards"), dict):
                data = None
        except (ValueError, AttributeError):
            data = None
        before = json.dumps(data, sort_keys=True)
        yield data
        if data is not None and json.dumps(data, sort_keys=True) != before:
            part = Path(f"{path}.{os.getpid()}.part")
            part.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n", encoding="utf-8")
            os.replace(part, path)


def register(key: str, lane: str, code: bool) -> dict:
    """Record the lane of a card. A standard or light code card counts once, when its code first appears."""
    try:
        with state_file() as data:
            if data is None:
                print(f"INFO: the lane state file is broken: {state_path()}", file=sys.stderr)
                return {"sample": False}
            cards = data["cards"]
            card = cards.setdefault(key, {"first_seen": today(), "ordinal": None, "sample": False})
            card["lane"] = lane
            if card["ordinal"] is None and code and lane != "full":
                flagged = sum(1 for other in cards.values() if other.get("sample"))
                card["ordinal"] = 1 + max((other.get("ordinal") or 0 for other in cards.values()), default=0)
                card["sample"] = card["ordinal"] % SAMPLE_EVERY == 0 and flagged < SAMPLE_LIMIT and today() <= SAMPLE_LAST_DAY
            return dict(card)
    except OSError as exc:
        print(f"INFO: the lane state file is not writable: {exc}", file=sys.stderr)
        return {"sample": False}


def record_finding(key: str, found: str, serious: bool) -> bool:
    """Keep what the full set found that the lane missed. False when the card is not in the state file."""
    with state_file() as data:
        card = (data or {}).get("cards", {}).get(key)
        if card is None:
            return False
        card.setdefault("findings", []).append({"date": today(), "found": found, "serious": serious})
        return True


def card_key(repo: Path, track: str) -> str:
    """One key for each card; all worktrees of a repository share it."""
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return f"{Path(common.strip()).parent if common else repo}::{track}"


# ---------------------------------------------------------------------------
# The one answer


def phase_needs(repo: Path, track: str, lane: str, card: dict, start: str | None, end: str | None, live: bool) -> dict:
    """The requirements of the files from start to end; with no start, the files of the whole card."""
    files, known, added = card["files"], card["known"], card["added"]
    if start and end:
        files, known = range_files(repo, track, start, end)
        added = added_lines(repo, start, end, files)
    dev_url = bool(mic.gate_value(repo, "PROJECT_DEV_URL"))
    return requirements(lane, sorted(files), special=card["special"], added=added, dev_url=dev_url, goes_live=live, known=known)


def assess(repo: Path, track: str, *, phase: str = "", phase_base: str | None = None, requested: str | None = None, head: str | None = None) -> dict:
    """The lane of a card and what it requires, for one phase or for the whole card."""
    repo = Path(repo).resolve()
    head = commit_of(repo, head or "HEAD")
    plan_text = track_file(repo, track, "plan.md")
    base = card_base(repo, track) if head else None
    files, known = range_files(repo, track, base, head) if head else (set(), False)
    special = special_paths(repo, base, head) if head else set()
    added = added_lines(repo, base, head, files) if head else {}
    found = classify(files, special=special, added=added, plan_paths=plan_path_entries(plan_text), open_tasks=has_open_task(plan_text), known=known)

    lane, notes = found["lane"], []
    try:
        meta = json.loads(track_file(repo, track, "metadata.json") or "{}").get("lane")
    except (ValueError, AttributeError):
        meta = None
    for source, value in (("metadata.json", meta), ("--lane", requested)):
        if value is None:
            continue
        if value not in LANES:
            notes.append(f"{source} lane {value!r} is unknown and ignored")
        elif LANES.index(value) > LANES.index(lane):
            lane = value
            notes.append(f"{source} raises the lane to {value}")
        elif LANES.index(value) < LANES.index(found["lane"]):
            notes.append(f"{source} lane {value} is ignored: a person can only raise the lane")

    code = any(is_code(path, special) for path in files)
    # A folder with no commit holds no card to count.
    sample = bool(head and register(card_key(repo, track), lane, code).get("sample"))
    effective = "full" if sample else lane

    card = {"files": files, "known": known, "added": added, "special": special}
    if phase:
        # The gate of a phase audits HEAD. Phases can run at the same time, so the range ends there.
        start, _end, heading = phase_range(repo, plan_text, phase_token(phase), head or "", phase_base)
        end = head
        live = GOES_LIVE in heading
    else:
        start, end = None, head
        live = any(GOES_LIVE in heading for heading, _ in plan_phases(plan_text))
    want = phase_needs(repo, track, effective, card, start, end, live)
    return {
        "track": track,
        "phase": phase or None,
        "lane": lane,
        "sample": sample,
        "code": found["code"],
        "reasons": found["reasons"],
        "notes": notes,
        "lane_reviews": phase_needs(repo, track, lane, card, start, end, live)["reviews"],
        "card": card,
        **want,
    }


def report_lines(answer: dict) -> list[str]:
    accept = [name for name, on in (("phase", answer["phase_acceptance"]), ("final", answer["final_acceptance"])) if on]
    reasons = answer["reasons"]
    lines = [f"LANE: {answer['lane']}"]
    if answer["sample"]:
        lines.append(f"SAMPLE: yes, run the full set; the lane alone asks: {', '.join(answer['lane_reviews']) or 'none'}")
    else:
        lines.append("SAMPLE: no")
    lines += [f"REASON: {reason}" for reason in reasons[:10]]
    if len(reasons) > 10:
        lines.append(f"REASON: and {len(reasons) - 10} more")
    lines += [f"NOTE: {note}" for note in answer["notes"]]
    lines.append(f"REVIEWS: {', '.join(answer['reviews']) or 'none'}")
    lines.append(f"ACCEPTANCE: {', '.join(accept) or 'none'}")
    return [line.replace("\r", "\\r").replace("\n", "\\n") for line in lines]
