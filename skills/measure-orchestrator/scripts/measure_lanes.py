"""The lane of a card: light, standard, or full, and the gates that the lane requires.

This module is the only copy of the lane rules. The `lane` command, the prerequisite
check, the closeout gate, and the exclusion script use it.

The lane comes from the files that a phase or a card changes: the paths that
advantage-pr `track-scope` gives, plus the uncommitted ones, and what those files
hold at the base and at the end of the range. A person can only raise it. When the
script does not know, the lane is standard; in doubt between two lanes it takes
the higher one.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath

sys.path.insert(0, str(Path(__file__).resolve().parent))  # also with `python3 -I`
import measure_interphase_checks as mic  # noqa: E402 - the gate code and the asset rules

LANES = ("light", "standard", "full")
REVIEWS = ("review-a", "review-b", "review-c", "adversarial-testing", "ux-browser-review")

# Words of a path that names sign-in, access rights, payments, a database change, or
# data deletion. They give lane full.
FULL_RE = re.compile(
    r"\b(auth|authn|authz|authentication|authorization|authorize|oauth|sso|jwt|signin|signup|sign (in|up|out)|log ?(in|out)"
    r"|passwords?|credentials?|sessions?|permissions?|access|acl|rbac|rls|polic(y|ies)|roles?|admins?"
    r"|payments?|billing|invoices?|checkout|subscriptions?|stripe|paypal|paddle|webhooks?"
    r"|migrations?|migrate|schemas?|prisma|drizzle|sql"
    r"|refunds?|promptpay|omise|xendit|razorpay|braintree|lemonsqueezy|delete|deletes|deletion|purge|wipe|erase)\b"
)
# Request middleware and the Next.js proxy decide who is signed in; rules files decide who may read.
GATEWAY_RE = re.compile(r"(^|/)(middleware|proxy)\.([cm]?[jt]sx?|py)$|(^|/)middlewares?/|\.rules$|(^|/)database\.rules\.json$")
# Words of a path that asks for Review B in lane standard.
STUDENT_RE = re.compile(r"\b(students?|enrollments?|rosters?|security)\b")
STUDENT_CODE_RE = re.compile(r"student|enrol?lment|roster", re.IGNORECASE)

# What a file holds. Sign-in, payment, deletion, and data model code make the file full.
SIGNIN_RE = re.compile(
    r"""['"](@auth/|@clerk/|@supabase/auth-|(next-auth|better-auth|lucia|passport(-[\w-]+)?|bcrypt(js)?|argon2"""
    r"""|jsonwebtoken|jose|iron-session|firebase/auth|@convex-dev/auth|@supabase/ssr)['"/])"""
    r"|\b(NextAuth|clerkMiddleware|authMiddleware|createUserWithEmailAndPassword|signIn\w*|signUp\w*|signOut"
    r"|verifyIdToken|createSessionCookie|setCustomUserClaims)\s*\("
    r"|\.auth\.(signIn|signUp|signOut|resetPassword|admin)\w*"
    r"|\bjwt\.(sign|verify|encode|decode)\s*\("
    r"|^\s*(from|import)\s+(django\.contrib\.auth|flask_login|passlib)\b",
    re.MULTILINE,
)
PAYMENT_RE = re.compile(
    r"""['"](@(stripe|paypal|paddle|lemonsqueezy)/|(stripe|razorpay|braintree|omise|omise-node|xendit-node)['"/])"""
    r"|\bnew Stripe\s*\(|\bstripe\.\w+(\.\w+)*\s*\(|^\s*import stripe\b"
    r"|\b(checkout\.session|payment_intent|customer\.subscription)\b",
    re.MULTILINE,
)
# Destructive SQL and ORM-shaped deletion. A plain Map or Set delete has none of these
# shapes: it takes a value and no database receiver stands before it.
DELETE_RE = re.compile(
    r"\b(drop\s+(table|database|schema|column)|truncate\s+table)\b"
    r"|\bdelete\s+from\s+[\"'`]?[\w.${}]+[\"'`]?\s*(where\b|using\b|returning\b|;|[\"'`)]|$)"
    r"|\.\s*(deletemany|delete_many|deleteone|delete_one|bulkdelete|bulk_delete|removemany|deleteall|delete_all"
    r"|destroyall|destroy_all|findbyidanddelete|findoneanddelete|findbyidandremove|softdelete|harddelete)\s*\("
    r"|\b(prisma|db|tx|trx|database)\s*\.\s*\w+\s*\.\s*delete\s*\("
    r"|\b(db|tx|trx|session|storage|database|manager|entitymanager)\s*\.\s*delete\s*\("
    r"|\b\w*db\w*\(\s*\)\s*\.\s*delete\s*\("
    r"|\.\s*delete\s*\(\s*\)"  # ORM, query builder, and document deletes take no value
    r"|\.\s*delete\s*\(\s*\{\s*where\b"
    r"|\.\s*(from|doc|collection|ref)\s*\([^()]*\)\s*\.\s*delete\s*\("
    r"|\bknex\b[^;]*\.\s*(del|delete)\s*\("
    r"|\b(delete(doc|from)|deleteobjects?command)\s*\("
    r"|\.\s*destroy\s*\(\s*\{\s*where\b"
    r"|\b\w*(repo|repository)\s*\.\s*(delete|remove)\s*\("
    r"|\)\s*\.\s*del\s*\(\s*\)|\bredis\s*\.\s*(del|flushall|flushdb)\s*\("
    # A route that answers DELETE requests.
    r"|\bfunction\s+delete\s*\(|\bexport\s+const\s+delete\s*="
    r"|\b(router|app|server|fastify)\s*\.\s*delete\s*\(\s*[\"'`]/",
    re.IGNORECASE | re.MULTILINE,
)
# Database permissions in SQL.
GRANT_RE = re.compile(
    r"\b(create|alter|drop)\s+policy\b|\benable\s+row\s+level\s+security\b"
    r"|\b(grant|revoke)\s+(select|insert|update|delete|all|usage|execute)\b[^\n]*\b(on|to|from)\b",
    re.IGNORECASE,
)
MODEL_RE = re.compile(
    r"\b(create|alter)\s+table\b|\b(defineSchema|defineTable|pgTable|mysqlTable|sqliteTable)\s*\("
    r"|\bmongoose\.Schema\b|\bnew\s+Schema\s*\(|\bmodels\.Model\b|\bop\.(add_column|create_table|alter_column|drop_column)\b",
    re.IGNORECASE,
)
# An access check. A changed line with one is full; an unchanged one asks for Review B.
ACCESS_RE = re.compile(
    r"\bauth\.(getUser|getSession|getClaims)\b|\b(get_current_user|current_user)\b|"
    r"\b(getServerSession|getSession|getUserIdentity|getAuth|currentUser|requireAuth\w*|requireUser|requireRole"
    r"|requireAdmin|checkPermission|hasPermission|hasRole|isAdmin|isAuthenticated|withAuth|useSession|useAuth)\b"
    r"|\bauth\s*\(\s*\)|\bauth\.protect\b|\b(user|session|me|profile|member|account)\??\.role\s*(===?|!==?)"
    r"|\brole\s*(===?|!==?)\s*['\"](admin|superadmin|owner|staff|manager|teacher|student|parent)['\"]"
    r"|\bstatus\s*[(:]\s*(401|403)\b|@login_required|\bpermission_classes\b|\b(unauthorized|forbidden)\s*\("
)
# The files whose content the rules read; a file with no suffix is a script.
PROGRAM_SUFFIXES = frozenset(
    ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".py", ".rb", ".go", ".rs", ".php",
     ".java", ".kt", ".swift", ".dart", ".sql", ".vue", ".svelte", ".astro", ".sh", ".prisma")
)
TEXT_LIMIT = 1_000_000
DOCUMENT_SUFFIXES = (".md", ".mdx", ".txt", ".rst", ".adoc")
# A test file: a test name, or a file in the top test folder or a __tests__ folder.
# A folder named `tests` below a source folder is product code.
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
# A page file of a Next.js router. A route-handler file matches ROUTE_RE.
PAGE_RE = re.compile(r"(^|/)app/(.*/)?page\.([cm]?[jt]sx?|mdx?)$|(^|/)pages/.*\.([cm]?[jt]sx?|mdx?)$")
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


def full_path(path: str) -> bool:
    return bool(FULL_RE.search(words(path)) or GATEWAY_RE.search(path))


def sensitive_path(path: str) -> bool:
    """A path that names sign-in, access rights, student data, payments, deletion, or a database change."""
    return full_path(path) or bool(STUDENT_RE.search(words(path)))


def program(path: str) -> bool:
    return PurePosixPath(path).suffix.lower() in PROGRAM_SUFFIXES


def full_reason(path: str, body: dict[str, str], changed: dict[str, str]) -> str | None:
    """Why one product file makes lane full, or None."""
    if full_path(path):
        return "sign-in, access, payment, deletion, or migration path"
    if not program(path):
        return None
    text = body.get(path, "")
    for pattern, reason in ((SIGNIN_RE, "sign-in code"), (PAYMENT_RE, "payment code"),
                            (DELETE_RE, "code that deletes data"), (MODEL_RE, "code that changes the data model"),
                            (GRANT_RE, "database permissions")):
        if pattern.search(text):
            return reason
    return "a changed line checks access" if ACCESS_RE.search(changed.get(path, "")) else None


def sensitive_file(path: str, body: dict[str, str], changed: dict[str, str]) -> bool:
    """A file that asks for Review B: a full file, student data, or an access check."""
    text = body.get(path, "") if program(path) else ""
    return bool(sensitive_path(path) or full_reason(path, body, changed) or ACCESS_RE.search(text) or STUDENT_CODE_RE.search(text))


def phase_token(text: str) -> str | None:
    """The number of a phase in "Phase 2", a full heading, "P2", "phase-2", or "2"."""
    text = text.strip()
    match = (re.search(r"\bphase[\s_#-]*(\d[A-Za-z0-9.]*|[A-Z]\b)", text, re.IGNORECASE)
             or re.fullmatch(r"(?:p\s*)?(\d+(?:\.\d+)*[a-z]?)", text, re.IGNORECASE)
             or re.match(r"p(\d+)(?![A-Za-z0-9])", text, re.IGNORECASE)
             or re.search(r"\bphase\s+([A-Za-z0-9.]+)", text, re.IGNORECASE))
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


def classify(files, *, special=frozenset(), body=None, changed=None, plan_paths=(), open_tasks=False, known=True) -> dict:
    """The lane of a set of changed files. It reads no repository."""
    body, changed = body or {}, changed or {}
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
    full = [f"{path}: {reason}" for path in product if (reason := full_reason(path, body, changed))]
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


def requirements(lane: str, files, *, special=frozenset(), body=None, changed=None, dev_url=False, goes_live=False, known=True) -> dict:
    """The reviews and acceptances that a lane requires for a set of changed files.

    `fixed` holds the reviews that a test strategy cannot remove.
    """
    body, changed = body or {}, changed or {}
    code = [path for path in files if is_code(path, special)]
    product = [path for path in code if not light_code(path)]
    handlers = {path for path in product if ROUTE_RE.search(path)}
    pages = {path for path in product if PAGE_RE.search(path)} - handlers
    screens = pages | {path for path in product if path.lower().endswith(SCREEN_SUFFIXES) and path not in handlers}
    # A contract other than a screen. "Never both" is only for one and the same screen.
    contracts = {path for path in product if path in handlers or CONTRACT_RE.search(path)} - screens
    sensitive = any(sensitive_file(path, body, changed) for path in product)
    public = bool(pages or handlers)
    wanted: set[str] = set()
    fixed: set[str] = set()
    if lane == "light":
        wanted = {"review-a"} if code else set()
    elif not known:
        wanted = {"review-a", "review-b", "review-c"}
    elif code and lane == "full":
        wanted = {"review-a", "review-b", "review-c", "adversarial-testing"} | ({"ux-browser-review"} if screens and dev_url else set())
        fixed = {"review-a"} | ({"review-b"} if sensitive or public else set())
    elif not code and not any(not path.startswith("measure/") for path in files):
        wanted = {"review-a"}  # no delivered file in scope: what was done is not known
    elif code:
        wanted = {"review-a"}
        if sensitive or public:
            wanted.add("review-b")
        if screens:
            wanted.add("ux-browser-review" if dev_url else "review-c")
        if contracts:
            wanted.add("review-c")
    return {
        "reviews": [role for role in REVIEWS if role in wanted],
        "fixed": [role for role in REVIEWS if role in fixed],
        "phase_acceptance": lane == "full" or (lane == "standard" and goes_live),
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


def texts(repo: Path, base: str | None, end: str, files) -> tuple[dict[str, str], dict[str, str]]:
    """(what each product file holds at both ends of the range, its added and removed lines)."""
    body: dict[str, str] = {}
    changed: dict[str, str] = {}
    if base is None:
        return body, changed
    worktree = end == commit_of(repo, "HEAD")
    for path in files:
        if light_code(path) or not program(path) or not is_code(path):
            continue
        target = repo / path
        if worktree and target.is_file() and not target.is_symlink():
            after = target.read_text(encoding="utf-8", errors="ignore")[:TEXT_LIMIT]
        else:
            after = (git(repo, "show", f"{end}:{path}") or "")[:TEXT_LIMIT]
        body[path] = (git(repo, "show", f"{base}:{path}") or "")[:TEXT_LIMIT] + "\n" + after
        diff = git(repo, "diff", "-U0", "--no-renames", "--no-ext-diff", base, *([] if worktree else [end]), "--", path) or ""
        lines: list[str] = []
        hunk = False
        for line in diff.splitlines():
            if line.startswith(("@@", "diff --git")):
                hunk = line.startswith("@@")
            elif hunk and line.startswith(("+", "-")):
                lines.append(line[1:])
        if not diff and worktree and git(repo, "ls-files", "--", path) == "":
            lines = after.splitlines()  # a new file that git does not track yet
        changed[path] = "\n".join(lines)
    return body, changed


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
                recorded = sum(1 for other in cards.values() if other.get("sample") and other.get("findings"))
                card["ordinal"] = 1 + max((other.get("ordinal") or 0 for other in cards.values()), default=0)
                card["sample"] = card["ordinal"] % SAMPLE_EVERY == 0 and recorded < SAMPLE_LIMIT and today() <= SAMPLE_LAST_DAY
            return dict(card)
    except OSError as exc:
        print(f"INFO: the lane state file is not writable: {exc}", file=sys.stderr)
        return {"sample": False}


def record_finding(key: str, found: str, serious: bool) -> bool:
    """Keep what the full set found that the lane missed. False when the card is not a sampled card."""
    with state_file() as data:
        card = (data or {}).get("cards", {}).get(key)
        if card is None or not card.get("sample"):
            return False
        card.setdefault("findings", []).append({"date": today(), "found": found, "serious": serious})
        return True


def card_key(repo: Path, track: str) -> str:
    """One key for each card; all worktrees of a repository share it."""
    common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
    return f"{Path(common.strip()).parent if common else repo}::{track}"


# ---------------------------------------------------------------------------
# The one answer


def facts(repo: Path, track: str, base: str | None, end: str) -> dict:
    """The files of a range, what they hold, and whether git answered."""
    files, known = range_files(repo, track, base, end)
    body, changed = texts(repo, base, end, files)
    return {"files": files, "known": known, "body": body, "changed": changed}


def raised(repo: Path, track: str, lane: str, end: str, requested: str | None) -> tuple[str, list[str]]:
    """The lane after the raises of a person: metadata.json at the end of the range, then --lane."""
    if end == commit_of(repo, "HEAD"):
        source = track_file(repo, track, "metadata.json")
    else:
        source = git(repo, "show", f"{end}:measure/tracks/{track}/metadata.json") or ""
    try:
        meta = json.loads(source or "{}").get("lane")
    except (ValueError, AttributeError):
        meta = None
    result, notes = lane, []
    for name, value in (("metadata.json", meta), ("--lane", requested)):
        if value is None:
            continue
        if value not in LANES:
            notes.append(f"{name} lane {value!r} is unknown and ignored")
        elif LANES.index(value) > LANES.index(result):
            result = value
            notes.append(f"{name} raises the lane to {value}")
        elif LANES.index(value) < LANES.index(lane):
            notes.append(f"{name} lane {value} is ignored: a person can only raise the lane")
    return result, notes


def higher(*values: str) -> str:
    return max(values, key=LANES.index)


def assess(repo: Path, track: str, *, phase: str = "", phase_base: str | None = None, requested: str | None = None, head: str | None = None) -> dict:
    """The lane of a card and of its phases, and what the files of each phase require.

    With `phase`, the answer is for the gate of that phase, which audits HEAD. With no
    phase, each phase has its own range: it ends where the next phase starts, so a
    later promotion does not reach back.
    """
    repo = Path(repo).resolve()
    head = commit_of(repo, head or "HEAD") or ""
    plan_text = track_file(repo, track, "plan.md")
    base = card_base(repo, track) if head else None
    whole = facts(repo, track, base, head) if head else {"files": set(), "known": False, "body": {}, "changed": {}}
    special = special_paths(repo, base, head) if head else set()
    paths = plan_path_entries(plan_text)
    open_tasks = has_open_task(plan_text)
    card = classify(whole["files"], special=special, body=whole["body"], changed=whole["changed"],
                    plan_paths=paths, open_tasks=open_tasks, known=whole["known"])
    has_code = any(is_code(path, special) for path in whole["files"])
    dev_url = bool(mic.gate_value(repo, "PROJECT_DEV_URL"))

    ranges: list[tuple[str | None, str, str]] = []
    if phase:
        # The gate of a phase audits HEAD. Phases can run at the same time, so the range ends there.
        start, _end, heading = phase_range(repo, plan_text, phase_token(phase), head, phase_base)
        ranges.append((start or base, head, heading or phase))
    else:
        for heading, _ in plan_phases(plan_text):
            start, end, _heading = phase_range(repo, plan_text, phase_token(heading), head)
            ranges.append((start or base, end, heading))

    phases, notes = [], []
    for index, (start, end, heading) in enumerate(ranges):
        part = facts(repo, track, start, end) if head else whole
        found = classify(part["files"], special=special, body=part["body"], changed=part["changed"],
                         plan_paths=() if has_code else paths, open_tasks=open_tasks, known=part["known"])
        if not found["code"] and not card["code"] and card["lane"] == "light":
            found["lane"] = "light"
        lane, said = raised(repo, track, found["lane"], end, requested if index == len(ranges) - 1 else None) if head else (found["lane"], [])
        notes += said
        need = requirements(lane, sorted(part["files"]), special=special, body=part["body"], changed=part["changed"],
                            dev_url=dev_url, goes_live=GOES_LIVE in heading, known=part["known"])
        phases.append({"heading": heading, "token": phase_token(heading), "base": start, "end": end, "lane": lane,
                       "code": found["code"], "reasons": found["reasons"], "files": sorted(part["files"]),
                       "reviews": need["reviews"], "fixed": need["fixed"], "phase_acceptance": need["phase_acceptance"]})

    if not phase and phases and card["code"] and not any(item["code"] for item in phases):
        # No phase range holds the code of the card: the last phase takes the whole card.
        need = requirements(card["lane"], sorted(whole["files"]), special=special, body=whole["body"], changed=whole["changed"],
                            dev_url=dev_url, goes_live=GOES_LIVE in phases[-1]["heading"], known=whole["known"])
        phases[-1].update(lane=card["lane"], code=True, files=sorted(whole["files"]), reviews=need["reviews"],
                          fixed=need["fixed"], phase_acceptance=need["phase_acceptance"])

    card_lane, said = raised(repo, track, card["lane"], head, requested) if head else (card["lane"], [])
    card_lane = higher(card_lane, *[item["lane"] for item in phases if item["code"]])
    notes = list(dict.fromkeys(notes + said))

    # A folder with no commit holds no card to count. The sample never changes what is required.
    sample = bool(head and register(card_key(repo, track), card_lane, has_code).get("sample"))
    lane = phases[0]["lane"] if phase else card_lane
    also: list[str] = []
    if sample:
        part = facts(repo, track, phases[0]["base"], head) if phase else whole
        full = requirements("full", sorted(part["files"]), special=special, body=part["body"], changed=part["changed"], dev_url=dev_url)
        have = {role for item in phases for role in item["reviews"]}
        also = [role for role in full["reviews"] if role not in have]
        also += ["phase acceptance"] * (not any(item["phase_acceptance"] for item in phases))
        also += ["final acceptance"] * (card_lane == "light")
    return {
        "track": track,
        "phase": phase or None,
        "lane": lane,
        "card_lane": card_lane,
        "sample": sample,
        "sample_also": also,
        "code": phases[0]["code"] if phase else card["code"],
        "files": sorted(whole["files"]),
        "reasons": phases[0]["reasons"] if phase else card["reasons"],
        "notes": notes,
        "phases": phases,
        "final_acceptance": card_lane != "light",
    }


def missing_deliverables(repo: Path, track: str, files, base: str | None) -> list[str]:
    """The `- Paths:` entries of the plan that the card did not deliver. Records need no delivery."""
    missing = []
    for entry in plan_path_entries(track_file(repo, track, "plan.md")):
        if entry.startswith("measure/"):
            continue
        pattern = any(mark in entry for mark in "*?[")
        touched = any(path == entry or path.startswith(entry + "/") or (pattern and fnmatch.fnmatch(path, entry)) for path in files)
        present = pattern or (repo / entry).exists() or bool(base and git(repo, "cat-file", "-t", f"{base}:{entry}"))
        if not (touched and present):
            missing.append(entry)
    return missing


def report_lines(answer: dict) -> list[str]:
    reasons = answer["reasons"]
    lines = [f"LANE: {answer['lane']}"]
    if answer["sample"]:
        also = ", ".join(answer["sample_also"]) or "nothing more"
        lines.append(f"SAMPLE: yes, a measurement that blocks nothing: also run {also}; then record with lane-sample")
    else:
        lines.append("SAMPLE: no")
    lines += [f"REASON: {reason}" for reason in reasons[:10]]
    if len(reasons) > 10:
        lines.append(f"REASON: and {len(reasons) - 10} more")
    lines += [f"NOTE: {note}" for note in answer["notes"]]
    if not answer["phase"] and len(answer["phases"]) > 1:
        lines += [f"PHASE {item['token']}: {item['lane']}: {', '.join(item['reviews']) or 'no review'}"
                  f"{', phase acceptance' if item['phase_acceptance'] else ''}" for item in answer["phases"]]
    lines.append(f"REVIEWS: {', '.join(answer['reviews']) or 'none'}")
    accept = [name for name, on in (("phase", answer["phase_acceptance"]), ("final", answer["final_acceptance"])) if on]
    lines.append(f"ACCEPTANCE: {', '.join(accept) or 'none'}")
    return [line.replace("\r", "\\r").replace("\n", "\\n") for line in lines]
