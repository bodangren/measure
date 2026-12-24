"""The lane of a card: light, standard, or full, and the gates that the lane requires.

This module is the only copy of the lane rules. The `lane` command, the prerequisite
check, the closeout gate, and the exclusion script use it.

The lane comes from the files that a phase or a card changes and what those files
hold at the base and at the end of the range. The files are the committed paths of
the track by the advantage-pr `track-scope` rule, without the commits tagged for
another card, plus the uncommitted files that the `- Paths:` line of the plan
names. A commit that the plan records also counts, and so does a commit on the
line from the code of the card to a later commit of the card or of its record:
a plan cannot name each file before the work. So does each commit on the side
line of the branch of the card, after a merge. `track-scope` has none of these
rules, and reads no `{a,b}` list, lead-in words, or pattern on a `- Paths:`
line. A side line never lowers a lane. A person can only raise the lane. When
the script does not know, the lane is standard; in doubt between two lanes it
takes the higher one.
"""

from __future__ import annotations

import contextlib
import datetime
import fcntl
import fnmatch
import functools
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
COOKIE_SET = r"(\bcookies(\s*\(\s*\)(\s*\))?)?|\bcookieStore)\s*\.\s*set\s*\(\s*"
SESSION_NAME = r"""(["'`][^"'`\n]*|[\w$.]*)(?i:session|token|auth)"""
COOKIE_OBJECT_RE = re.compile(COOKIE_SET + r"\{")
COOKIE_PROPERTY_RE = re.compile(r"""\s*(?:name|["'`]name["'`]|\[\s*["'`]name["'`]\s*\])\s*:\s*""" + SESSION_NAME)
OBJECT_TOKEN_RE = re.compile(r"""//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)|(["'`])(?:\\.|(?!\1)[^\\])*(?:\1|\Z)|[{},]""")
SIGNIN_RE = re.compile(
    r"""['"](@auth/|@clerk/|@supabase/auth-|(next-auth|better-auth|lucia|passport(-[\w-]+)?|bcrypt(js)?|argon2"""
    r"""|jsonwebtoken|jose|iron-session|firebase/auth|@convex-dev/auth|@supabase/ssr)['"/])"""
    r"|\b(NextAuth|clerkMiddleware|authMiddleware|createUserWithEmailAndPassword|signIn\w*|signUp\w*|signOut"
    r"|verifyIdToken|createSessionCookie|setCustomUserClaims)\s*\("
    r"|\.auth\.(signIn|signUp|signOut|resetPassword|admin)\w*"
    r"|\bjwt\.(sign|verify|encode|decode)\s*\("
    r"|(?<![.\w$])log[iI]n\("  # a bare call, not a method
    r"|" + COOKIE_SET + r"""(\{[^{}]*?\bname["'`]?\s*\]?\s*:\s*)?""" + SESSION_NAME +
    r"|^\s*(from|import)\s+(django\.contrib\.auth|flask_login|passlib)\b",
    re.MULTILINE,
)
# The names of the Stripe API. A drawn stripe (`stripe.union(`) is no payment.
STRIPE_NAMES = (
    "accountLinks|accountSessions|accounts|applicationFees|balance|balanceTransactions|billing|billingPortal|charges|checkout"
    "|confirmationTokens|coupons|creditNotes|customerSessions|customers|disputes|entitlements|ephemeralKeys|events"
    "|financialConnections|identity|invoiceItems|invoices|issuing|mandates|paymentIntents|paymentLinks|paymentMethods"
    "|payouts|plans|prices|products|promotionCodes|quotes|radar|refunds|reviews|setupAttempts|setupIntents|shippingRates"
    "|sources|subscriptionItems|subscriptionSchedules|subscriptions|tax|taxRates|terminal|tokens|topups|transfers|treasury"
    "|webhookEndpoints|webhooks|oauth|rawRequest|elements|paymentRequest|redirectToCheckout|initEmbeddedCheckout|initCheckout"
    "|confirmPayment|confirmSetup|confirmCardPayment|confirmCardSetup|createPaymentMethod|createToken|createSource"
    "|createConfirmationToken|handleNextAction|handleCardAction|retrievePaymentIntent|retrieveSetupIntent|verifyIdentity"
    "|apps|applePayDomains|climate|countrySpecs|exchangeRates|fileLinks|files|forwarding|paymentMethodConfigurations"
    "|paymentMethodDomains|reporting|sigma|testHelpers"
)
PAYMENT_RE = re.compile(
    r"""['"](@(stripe|paypal|paddle|lemonsqueezy)/|(stripe|razorpay|braintree|omise|omise-node|xendit-node)['"/])"""
    rf"|\bnew Stripe\s*\(|\bstripe\.([A-Z]\w*|({STRIPE_NAMES})\w*)(\.\w+)*\s*\(|^\s*import stripe\b"  # a name is a prefix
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
    r"|\b(router|app|server|fastify)\s*\.\s*delete\s*\(\s*[\"'`]/"
    # Sign-out: the session or its cookie goes.
    r"|\bsession\s*\.\s*destroy\s*\("
    r"|(\bcookies(\s*\(\s*\))?|\(\s*await\s+cookies\s*\(\s*\)\s*\))\s*\.\s*delete\s*\(\s*[\"'`][\w.-]*(session|token|auth)",
    re.IGNORECASE | re.MULTILINE,
)
# A word of each shape of DELETE_RE.
DELETE_WORDS = ("del", "drop", "truncate", "destroy", "remove", "flush")
# A name that the file declares as a Map or a Set: a delete on it drops one entry in memory.
MAP_SET_RE = re.compile(r"\b(\w+)\s*\??\s*(?::\s*(?:Readonly)?(?:Weak)?(?:Map|Set)\s*<|(?::[^=\n]*)?=\s*new\s+(?:Weak)?(?:Map|Set)\b)")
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
# An index statement changes a database, so a standard phase with one gets a phase acceptance. A
# table statement is data model code (MODEL_RE). The statement counts where SQL stands: at the
# start of a line, in a database call or an sql tag, or in upper case after a quote.
# A part of a name is bare, or quoted as SQL quotes it: a quoted part can hold a space. A quote
# can carry the backslash of the program string around it. Dots join a schema and a name.
SQL_PART = r"""(?:\\?"(?:[^"\n]|"")+?\\?"|\\?`(?:[^`\n]|``)+?\\?`|\[(?:[^\]\n]|\]\])+\]|[\w${}%]+)"""
SQL_NAME = rf"{SQL_PART}(?:\.\.?{SQL_PART})*"
INDEX_RE = re.compile(
    r"""(?:^[ \t]*|(?:\b(?:exec\w*|query\w*|raw\w*|run|prepare|unsafe|sql)\s*(?:\(\s*(?:text\s*\(\s*)?)?[rbfu]{0,2}["'`]+"""
    r"""|["'`](?=\s*(?-i:CREATE)\s))\s*)create\s+(?:unique\s+)?index\s+(?:concurrently\s+)?(?:if\s+not\s+exists\s+)?"""
    rf"(?:(?!on\s){SQL_NAME}\s+)?on\s+(?:only\s+)?{SQL_NAME}\s*(?:\(|using\s+\w+)",
    re.IGNORECASE | re.MULTILINE,
)
# An access check. A changed line with one is full; an unchanged one asks for Review B.
ACCESS_RE = re.compile(
    r"\bauth\.(getUser|getSession|getClaims)\b|\b(get_current_user|current_user)\b|"
    r"\b(getServerSession|getSession|getUserIdentity|getAuth|currentUser|requireAuth\w*|requireUser|requireRole"
    r"|requireAdmin|checkPermission|hasPermission|hasRole|isAdmin|isAuthenticated|withAuth|useSession|useAuth)\b"
    r"|\bauth\s*\(\s*\)|\bauth\.protect\b|\b(user|session|me|profile|member|account)\??\.role\s*(===?|!==?)"
    r"|\brole\s*(===?|!==?)\s*['\"](admin|superadmin|owner|staff|manager|teacher|student|parent)['\"]"
    r"|\bstatus\s*[(:]\s*(401|403)\b|@login_required|\bpermission_classes\b|\b(unauthorized|forbidden)\s*\("
    r"|\brestrictTo(Roles?)?\s*\("
)
# The files whose content the rules read; a file with no suffix is a script.
PROGRAM_SUFFIXES = frozenset(
    ("", ".ts", ".tsx", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts", ".py", ".rb", ".go", ".rs", ".php",
     ".java", ".kt", ".swift", ".dart", ".sql", ".vue", ".svelte", ".astro", ".sh", ".prisma")
)
TEXT_LIMIT = 1_000_000
# A longer line belongs to a built or minified file: the content rules do not read it.
LONG_LINE = 5000
# This file: its patterns name what they look for. Only the path rule reads it.
RULES_FILE = "measure-orchestrator/scripts/measure_lanes.py"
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
# The tool whose rule `scope_paths` follows; a test compares the two where the tool exists.
TRACK_SCOPE = "Desktop/advantage-pr/scripts/jobs/track-scope"
DATE_SUFFIX_RE = re.compile(r"_\d{8}$")
LEADING_TAG_RE = re.compile(r"^([A-Za-z0-9_.-]+):(\s|$)")
ID_TAG_RE = re.compile(r"\(track_id:\s*([^)]+)\)")
# Words that lead in to a path on a `Paths` line, as `only under rule 3: src/a.py`.
LEAD_IN_RE = re.compile(r"^[^/:{}]*\s[^/:{}]*:\s+")
# A plan records a commit as `Commits <sha>, <sha>` or as the sha that ends a done task. Two
# patterns: one line can hold both forms.
RECORDED_RES = (
    re.compile(r"\bcommits?\s+((?:`?\b[0-9a-f]{7,40}\b`?[\s,]*(?:and\s+)?)+)", re.IGNORECASE),
    re.compile(r"^[ \t]*- \[x\] .*\b([0-9a-f]{7,40})\b`?\)?\.?$", re.IGNORECASE | re.MULTILINE),
)

# The first-parent line of these holds the history of the main branch.
MAINLINE_REFS = ("refs/heads/main", "refs/heads/master", "refs/remotes/origin/main", "refs/remotes/origin/master", "refs/remotes/origin/HEAD")
# A merge of the main branch into another line, also after the main branch moved to that line.
FROM_MAINLINE_RE = re.compile(r"^merge:? +(remote-tracking )?(branch )?'?(origin/)?(main|master)\b", re.IGNORECASE)

# The tenth-card full check is a measurement. It ends after this count or this date.
SAMPLE_EVERY = 10
SAMPLE_LIMIT = 20
SAMPLE_LAST_DAY = "2027-01-31"


# A data table, a job unit, a log, a placeholder, or a backup runs no code: its words do not count.
RECORD_FILE_RE = re.compile(r"(\.(csv|tsv|jsonl|log|service|timer|gitkeep)|\.bak([-._~0-9][^/]*)?)$", re.IGNORECASE)
# Under measure/ the words count only for a script that names sign-in or a migration.
RECORD_WORD_RE = re.compile(
    r"\b(auth|authn|authz|authentication|authorization|authorize|oauth|sso|jwt|signin|signup|sign (in|up|out)|log ?(in|out)"
    r"|passwords?|credentials?|migrations?|migrate)\b"
)


def words(path: str) -> str:
    return " ".join(word.lower() for word in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|[0-9]+", path))


def full_path(path: str) -> bool:
    if GATEWAY_RE.search(path):
        return True
    # A unit can start a sign-in program: its name counts for sign-in and migration words.
    if path.endswith(".service"):
        return bool(RECORD_WORD_RE.search(words(path)))
    if RECORD_FILE_RE.search(path):
        return False
    if path.startswith("measure/"):
        return program(path) and bool(RECORD_WORD_RE.search(words(path)))
    return bool(FULL_RE.search(words(path)))


def sensitive_path(path: str) -> bool:
    """A path that names sign-in, access rights, student data, payments, deletion, or a database change."""
    return full_path(path) or bool(STUDENT_RE.search(words(path)))


def program(path: str) -> bool:
    return PurePosixPath(path).suffix.lower() in PROGRAM_SUFFIXES


@functools.lru_cache(maxsize=None)
def short_lines(text: str) -> str:
    """The text without the lines of built or minified code."""
    return text if len(text) <= LONG_LINE else "\n".join(line for line in text.split("\n") if len(line) <= LONG_LINE)


def content(path: str, held: dict[str, str]) -> str:
    """What the content rules read of one file."""
    if not program(path) or path == RULES_FILE or path.endswith("/" + RULES_FILE):
        return ""
    return short_lines(held.get(path, ""))


def deletes_data(text: str) -> bool:
    """A deletion shape, other than a delete on a Map or a Set of the file."""
    lowered = text.lower()
    if not any(word in lowered for word in DELETE_WORDS):
        return False  # each shape holds one of these words: most files need no pattern
    memory: set[str] | None = None
    for match in DELETE_RE.finditer(text):
        receiver = re.match(r"(\w+)\s*\.\s*delete\s*\($", match.group(0))
        if receiver:
            memory = set(MAP_SET_RE.findall(text)) if memory is None else memory
            if receiver.group(1) in memory:
                continue
        return True
    return False


def session_cookie(text: str) -> bool:
    """Scan the braces once, even when the file ends inside many cookie objects."""
    starts = {obj.end() - 1 for obj in COOKIE_OBJECT_RE.finditer(text)}
    if not starts:
        return False
    cookies = []
    for token in OBJECT_TOKEN_RE.finditer(text, min(starts)):
        if token[0] == "{":
            cookies.append(token.start() in starts)
        elif token[0] == "}":
            if cookies:
                cookies.pop()
            continue
        elif not token[0].startswith((",", "/")):
            continue
        if cookies and cookies[-1] and COOKIE_PROPERTY_RE.match(text, token.end()):
            return True
    return False


@functools.lru_cache(maxsize=None)
def content_reason(text: str) -> str | None:
    """What a text holds that makes its file full. A card asks for one file many times."""
    for found, reason in ((SIGNIN_RE.search, "sign-in code"), (session_cookie, "sign-in code"), (PAYMENT_RE.search, "payment code"),
                          (deletes_data, "code that deletes data"), (MODEL_RE.search, "code that changes the data model"),
                          (GRANT_RE.search, "database permissions")):
        if found(text):
            return reason
    return None


@functools.lru_cache(maxsize=None)
def checks_access(text: str) -> bool:
    return bool(ACCESS_RE.search(text))


@functools.lru_cache(maxsize=None)
def asks_review_b(text: str) -> bool:
    return bool(checks_access(text) or STUDENT_CODE_RE.search(text))


def full_reason(path: str, body: dict[str, str], changed: dict[str, str]) -> str | None:
    """Why one product file makes lane full, or None."""
    if full_path(path):
        return "sign-in, access, payment, deletion, or migration path"
    reason = content_reason(content(path, body))
    if reason:
        return reason
    return "a changed line checks access" if checks_access(content(path, changed)) else None


def sensitive_file(path: str, body: dict[str, str], changed: dict[str, str]) -> bool:
    """A file that asks for Review B: a full file, student data, or an access check."""
    return bool(sensitive_path(path) or full_reason(path, body, changed) or asks_review_b(content(path, body)))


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
    database = any(INDEX_RE.search(content(path, body)) for path in product)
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
        "phase_acceptance": lane == "full" or (lane == "standard" and (goes_live or database)),
        "final_acceptance": lane != "light",
    }


# ---------------------------------------------------------------------------
# The repository


def git(repo: Path, *args: str, stdin: str | None = None) -> str | None:
    done = subprocess.run(["git", "-C", str(repo), "-c", "core.quotepath=off", *args], capture_output=True,
                          input=None if stdin is None else stdin.encode("utf-8", "surrogateescape"))
    return done.stdout.decode("utf-8", "surrogateescape") if done.returncode == 0 else None


def commit_of(repo: Path, ref: str | None) -> str | None:
    if not ref:
        return None
    out = git(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}")
    return out.strip() if out else None


def is_ancestor(repo: Path, older: str, newer: str) -> bool:
    return git(repo, "merge-base", "--is-ancestor", older, newer) is not None


def cards_of_any_ref(repo: Path) -> set[str]:
    """The card folders that any branch ever added: a worktree can lack the record of another card."""
    out = git(repo, "log", "--all", "--diff-filter=A", "--no-renames", "--name-only", "-z", "--format=", "--",
              "measure/tracks", "measure/archive") or ""
    return {parts[2] for path in out.split("\0") if len(parts := path.strip("\n").split("/")) > 3}


def subject_names_card(subject: str, track: str) -> bool:
    """The subject tags the card: `<id without date>: ...`, or `(track_id: <id>)` with or without the date."""
    prefix = DATE_SUFFIX_RE.sub("", track)
    tag = LEADING_TAG_RE.match(subject)
    return bool(tag and tag.group(1) == prefix) or any(item.strip() in (track, prefix) for item in ID_TAG_RE.findall(subject))


def older_name_window(repo: Path, track: str, head: str, added: str) -> set[str]:
    """The commits before the folder of the card at which an older card of the same short name existed.

    A tag without the date on one of them names that card. `added` holds the commits
    that add to the folder of this card, the newest first.
    """
    prefix = DATE_SUFFIX_RE.sub("", track)
    shared = {entry.name for folder in ("tracks", "archive") for entry in (Path(repo) / "measure" / folder).glob(f"{prefix}*")
              if entry.is_dir() and entry.name != track and DATE_SUFFIX_RE.sub("", entry.name) == prefix}
    mine = added.strip().splitlines()
    found: set[str] = set()
    for name in shared if mine else ():
        theirs = (git(repo, "log", "--no-show-signature", "--format=%H %P", "--diff-filter=A", "--no-renames", head,
                      "--", f"measure/tracks/{name}/") or "").strip().splitlines()
        before = mine[-1].split()[1:]
        if before and theirs:
            found.update((git(repo, "rev-list", *before, "--not", *theirs[-1].split()[1:], "--") or "").split())
    return found


def history_base(repo: Path, track: str, head: str = "HEAD") -> tuple[bool, str | None, bool]:
    """(exact, base, holds) of a card from its history: the one rule of `card_base` and of the track base.

    `exact`: a commit tags the card, or a phase acceptance names a baseline. A tag is one of the subject
    forms, or a body line whose whole text is `track_id: <id>`. A form without the date does not tag
    the card on a commit of `older_name_window`. With `exact`, the base is the oldest of
    the baselines, the parents of each commit that tags the card, holds its id, or adds to its folder,
    and the phase_base_sha values of the plan. Without it, the base reads folder adds, `track_id: <id>`
    text, and the plan, as before: a mention moves an exact base back and never makes one.
    `holds`: each commit has a parent, so the range holds its changes. An exact base takes a commit with
    no parent itself, the oldest there is; without `exact` it gives no base. None: git gave no answer.
    """
    import measure_prereq  # it imports this module, so the import is late

    # The text filter only narrows the log: a tag or a mention of the card holds the id without its date.
    log = git(repo, "log", "--no-show-signature", "--no-color", "--fixed-strings", f"--grep={DATE_SUFFIX_RE.sub('', track)}",
              "--format=%H%x00%P%x00%s%x00%B%x00", head)
    added = git(repo, "log", "--no-show-signature", "--format=%H %P", "--diff-filter=A", "--no-renames", head,
                "--", f"measure/tracks/{track}/")
    if log is None or added is None:
        return False, None, False
    fields = log.split("\0")
    tagged, mentions, written = [], [], []
    older = older_name_window(repo, track, head, added)
    for index in range(0, len(fields) - 3, 4):
        sha, parents, subject, message = fields[index].strip(), fields[index + 1].split(), fields[index + 2], fields[index + 3]
        entry = (sha, parents)
        if track in mic.commit_track_ids(message) or (subject_names_card(subject, track) and (track in message or sha not in older)):
            tagged.append(entry)
        if track in message:
            mentions.append(entry)
        if f"track_id: {track}" in message:
            written.append(entry)
    # A baseline that shares no history with HEAD is no baseline: it would leave the card with no base.
    baselines = [sha for sha in measure_prereq.acceptance_baselines(repo, track) if git(repo, "merge-base", head, sha)]
    exact = bool(tagged or baselines)
    folder = [(words[0], words[1:]) for words in (line.split() for line in added.splitlines()) if words]
    commits = folder + (tagged + mentions if exact else written)
    holds = all(parents for _sha, parents in commits)
    if not (commits or baselines) or not (exact or holds):
        return exact, None, holds
    named = re.findall(r"\[phase_base_sha:\s*([0-9a-fA-F]{7,40})\]", track_file(repo, track, "plan.md"))
    points = [point for sha, parents in commits for point in (parents or [sha])] + baselines
    points += [sha for sha in (commit_of(repo, name) for name in named) if sha and git(repo, "merge-base", head, sha)]
    base = git(repo, "merge-base", "--octopus", head, *dict.fromkeys(points))
    return exact, base.strip() if base else None, holds


def scope_paths(repo: Path, track: str, base: str, head: str, own_only: bool = False, sides: bool = True) -> set[str] | None:
    """The paths of the track in base..head by the `track-scope` rule; None with no answer.

    With `own_only`, a commit tagged for another card does not count, also when it
    touches a path of the track. MEASURE_TRACK_SCOPE names a tool that answers
    instead. Else git is read here, in two processes, not two for each commit.
    """
    tool = os.environ.get("MEASURE_TRACK_SCOPE")
    if tool:
        try:
            proc = subprocess.run([tool, track, f"{base}..{head}"], cwd=str(repo), capture_output=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if proc.returncode != 0:
            return None
        lines = proc.stdout.decode("utf-8", "surrogateescape").split("\n")
        return {line[len("PATH "):] for line in lines if line.startswith("PATH ")}

    tracks = {entry.name for folder in ("tracks", "archive") for entry in (Path(repo) / "measure" / folder).glob("*") if entry.is_dir()}
    if track not in tracks:
        return None
    log = git(repo, "log", "--no-show-signature", "--no-color", "--topo-order",
              "--format=%H%x00%P%x00%s%x00%B%x00", f"{base}..{head}")
    if log is None:
        return None
    fields = log.split("\0")
    commits = [(fields[i].strip(), fields[i + 2].strip(), fields[i + 3]) for i in range(0, len(fields) - 3, 4)]
    parents = [(fields[i].strip(), fields[i + 1].split()) for i in range(0, len(fields) - 3, 4)]
    listed = git(repo, "diff-tree", "--stdin", "-r", "--root", "--cc", "--no-renames", "--name-only", "-z",
                 stdin="".join(f"{sha}\n" for sha, _, _ in commits)) if commits else ""
    if listed is None:
        return None
    changed: dict[str, list[str]] = {sha: [] for sha, _, _ in commits}
    current: list[str] = []
    for token in listed.split("\0"):
        if token in changed:
            current = changed[token]
        elif token:
            current.append(token)

    prefix = DATE_SUFFIX_RE.sub("", track)
    others = {name for other in tracks if other != track for name in (other, DATE_SUFFIX_RE.sub("", other))}
    plan = ""
    for folder in ("tracks", "archive"):
        found = git(repo, "show", f"{head}:measure/{folder}/{track}/plan.md")
        if found is not None:
            plan = found
            break
    entries, recorded = plan_path_entries(plan), recorded_shas(plan)
    folders = tuple(f"measure/{folder}/{track}/" for folder in ("tracks", "archive", "runs"))

    cards, searched = tracks, False
    paths: set[str] = set()
    kept: list[tuple[str, bool, bool]] = []  # (sha, a commit of the card by name or record, of another card)
    ends: set[str] = set()
    anchors: set[str] = set()
    for sha, subject, message in commits:
        tag = LEADING_TAG_RE.match(subject)
        tag = tag.group(1) if tag else None
        ids = [found.strip() for found in ID_TAG_RE.findall(subject)]
        named = subject_names_card(subject, track)
        elsewhere = not named and (tag in others or any(item in others for item in ids))
        if own_only and not named:
            marked = mic.commit_track_ids(message)  # also a `track_id:` line of the message body
            if track in marked:
                marked = []
            if marked and not searched and not cards.issuperset(marked):
                cards, searched = cards | cards_of_any_ref(repo), True
            if elsewhere or (marked and cards.issuperset(marked)):
                continue
        own = named or (not elsewhere and sha.startswith(recorded))
        # A commit that writes the record of this card, and of no other, can end a line of its work.
        if own or (not elsewhere and any(path.startswith(folders) for path in changed[sha])
                   and not any(of_another_card(path, track) for path in changed[sha])):
            ends.add(sha)
        if own:
            # A record alone is no work: a planning commit must not open a span over the work of other cards.
            if any(not path.startswith("measure/") for path in changed[sha]):
                anchors.add(sha)
        kept.append((sha, own, elsewhere))

    spanned = between([(sha, older[:1]) for sha, older in parents], anchors, ends) if entries else set()
    tagged: set[str] = set()  # commits tagged for another card
    cardmerges = {sha for sha, own, _ in kept if own}  # merges that name this card are among these
    for sha, subject, message in commits:
        marked = mic.commit_track_ids(message)  # also a `track_id:` line of the message body
        if track not in marked and any(item in others for item in marked):
            tagged.add(sha)
        if track in marked:
            cardmerges.add(sha)
    tagged |= {sha for sha, _own, elsewhere in kept if elsewhere}
    theirs = tagged | {sha for sha, _, _ in commits if any(of_another_card(path, track) for path in changed[sha])}
    held = {sha for sha, own, _ in kept if own and sha not in theirs}  # a side line that holds one belongs to the card
    subjects = {sha: subject for sha, subject, _ in commits}
    aside = side_lines(repo, dict(parents), subjects, held, cardmerges, tagged) if entries and sides else set()
    for sha, own, elsewhere in kept:
        touches = any(path.startswith(folders) or any(names_path(e, path) for e in entries) for path in changed[sha])
        # With no Paths line, an untagged commit cannot be told from the work of the track.
        if touches or own or (sha not in theirs and (sha in spanned or sha in aside)) or not (elsewhere or entries):
            paths.update(changed[sha])
    return paths


def side_lines(repo: Path, parents: dict[str, list[str]], subjects: dict[str, str], held: set[str], cardmerges: set[str],
               tagged: set[str]) -> set[str]:
    """The commits on the side lines that belong to a card. `parents` holds the commits of the range.

    A side line is the first-parent line of a merged parent, down to the history of
    the first parent. It belongs to the card when its merge names the card or it
    holds a commit of the card, and so does each line merged into it. The history of
    the main branch never comes in; with no main branch found, no line does.
    """
    merges = {sha for sha, older in parents.items()
              if len(older) > 1 and sha not in tagged and not FROM_MAINLINE_RE.match(subjects[sha])}
    main = set((git(repo, "rev-list", "--first-parent", "--ignore-missing", *MAINLINE_REFS, "--") or "").split()) if merges else set()
    if not main:
        return set()

    def line(tip: str, first: str) -> list[str]:
        below, stack = set(), [first]
        while stack:
            sha = stack.pop()
            if sha in parents and sha not in below:
                below.add(sha)
                stack.extend(parents[sha])
        found = []
        while tip in parents and tip not in below and tip not in main:
            found.append(tip)
            tip = (parents[tip] or [""])[0]
        return found

    lines = {sha: [line(tip, parents[sha][0]) for tip in parents[sha][1:]] for sha in merges}
    waiting = [found for sha in merges for found in lines[sha] if sha in cardmerges or held.intersection(found)]
    side: set[str] = set()
    while waiting:
        for sha in waiting.pop():
            if sha not in side:
                side.add(sha)
                waiting.extend(lines.get(sha, []))
    return side


def of_another_card(path: str, track: str) -> bool:
    """A record file in the folder of another card."""
    parts = path.split("/")
    return len(parts) > 3 and parts[0] == "measure" and parts[1] in ("tracks", "archive", "runs") and parts[2] != track


def between(parents: list[tuple[str, list[str]]], starts: set[str], ends: set[str]) -> set[str]:
    """The commits on a line from a start to a later end. `parents` lists each child before its parents.

    The caller gives the first parent only: a line then stays on one branch, so a later
    record on the main branch does not reach the work of others after a merge.
    """
    after: set[str] = set()
    for sha, older in reversed(parents):
        if sha in starts or after.intersection(older):
            after.add(sha)
    before = set(ends)
    for sha, older in parents:
        if sha in before:
            before.update(older)
    return after & before


def track_file(repo: Path, track: str, name: str) -> str:
    """A file of the track, also after the track moved to the archive."""
    for folder in ("tracks", "archive"):
        path = repo / "measure" / folder / track / name
        if path.is_file():
            return path.read_text(encoding="utf-8", errors="ignore")
    return ""


def names_path(entry: str, path: str) -> bool:
    """True when a `Paths` entry names a path: the file, its folder, or a pattern."""
    return path == entry or path.startswith(entry + "/") or (any(mark in entry for mark in "*?[") and fnmatch.fnmatch(path, entry))


def braces(text: str) -> list[str]:
    """Each name of a `dir/{a,b}` list."""
    found = re.search(r"\{([^{}]*,[^{}]*)\}", text)
    if not found:
        return [text]
    return [name for choice in found.group(1).split(",")
            for name in braces(text[:found.start()] + choice.strip() + text[found.end():])]


def plan_path_entries(plan_text: str) -> list[str]:
    """The paths that the `- Paths:` line of a plan names."""
    out = []
    for line in plan_text.splitlines():
        match = re.match(r"(- )?Paths:(.*)", line.strip())
        if match:
            # A comma inside braces separates the names of one list, not two entries.
            for part in re.split(r"[,;](?![^{}]*\})", match.group(2)):
                part = LEAD_IN_RE.sub("", part.strip())
                out.extend(filter(None, (name.strip().strip("`").rstrip("/") for name in braces(part))))
    return out


def recorded_shas(plan_text: str) -> tuple[str, ...]:
    """The commit shas that a plan records as work of its card."""
    return tuple(sha.lower() for pattern in RECORDED_RES for found in pattern.finditer(plan_text)
                 for sha in re.findall(r"\b[0-9a-f]{7,40}\b", found.group(1), re.IGNORECASE))


def has_open_task(plan_text: str) -> bool:
    return any(status != "x" and "deferred" not in task.lower() for status, task in mic.TASK_LINE_RE.findall(plan_text))


def card_base(repo: Path, track: str, fallback: bool = True) -> str | None:
    """The commit before the first work of the track, or None.

    It comes from git, not from the caller: a later base would hide code commits. With `fallback`,
    a card with no exact commit and no baseline takes its first phase_base_sha when history gives none.
    """
    exact, base, holds = history_base(repo, track)
    if not fallback:
        return base if holds else None
    if base or exact:
        return base
    for _heading, named in plan_phases(track_file(repo, track, "plan.md")):
        return commit_of(repo, named)
    return None


def uncommitted(repo: Path) -> list[str]:
    changed = git(repo, "diff", "--name-only", "--no-renames", "-z", "HEAD") or ""
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", "-z") or ""
    return [path for path in (changed + untracked).split("\0") if path]


def range_files(repo: Path, track: str, base: str | None, head: str, sides: bool = True) -> tuple[set[str], bool, set[str]]:
    """The files of the card from base to head, whether git answered, and the uncommitted ones among them.

    A gate judges a committed HEAD. An uncommitted or untracked file counts only
    at HEAD, and only when the Paths line of the card names it.
    """
    if base is None:
        return set(), False, set()
    files = scope_paths(repo, track, base, head, own_only=True, sides=sides)
    known = files is not None
    if files is None:
        # Each path of the range: it can only raise the lane.
        files = set(filter(None, (git(repo, "diff", "--name-only", "--no-renames", "-z", base, head) or "").split("\0")))
    dirty: set[str] = set()
    entries = plan_path_entries(track_file(repo, track, "plan.md"))
    if entries and head == commit_of(repo, "HEAD"):
        dirty = {path for path in uncommitted(repo) if any(names_path(entry, path) for entry in entries)}
    return files | dirty, known, dirty


def blobs(repo: Path, names: list[str]) -> dict[str, str]:
    """The text of each `<rev>:<path>` that is a file, through one `cat-file` process."""
    found = {name: git(repo, "show", name) or "" for name in names if "\n" in name}
    asked = [name for name in names if "\n" not in name]
    if not asked:
        return found
    out = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch"], capture_output=True,
                         input="".join(f"{name}\n" for name in asked).encode("utf-8", "surrogateescape")).stdout
    at = 0
    for name in asked:
        end = out.find(b"\n", at)
        if end < 0:
            break
        header, at = out[at:end], end + 1
        parts = header.rsplit(b" ", 2)
        if header.endswith((b" missing", b" ambiguous")) or len(parts) != 3 or not parts[2].isdigit():
            continue
        size = int(parts[2])
        if parts[1] == b"blob":
            found[name] = out[at:at + size].decode("utf-8", "surrogateescape")
        at += size + 1
    return found


def diff_lines(repo: Path, base: str, end: str | None, paths: list[str]) -> dict[str, list[str]]:
    """The added and removed lines of each path from base to `end`, or to the working tree."""
    found: dict[str, list[str]] = {}
    # git quotes such a name in a patch header: that file is read alone.
    plain = [p for p in paths if not any(c in '"\\' or c < " " for c in p)]
    odd = sorted(set(paths) - set(plain))
    for chunk in [plain[i:i + 200] for i in range(0, len(plain), 200)] + [[path] for path in odd]:
        out = git(repo, "--literal-pathspecs", "diff", "-U0", "--no-renames", "--no-ext-diff", "--no-color",
                  "--src-prefix=a/", "--dst-prefix=b/", base, *([end] if end else []), "--", *chunk) or ""
        name, hunk = "", False
        for line in out.split("\n"):
            if line.startswith("diff --git "):
                rest = line[len("diff --git "):]
                name = chunk[0] if chunk[0] in odd else rest[2:(len(rest) - 1) // 2]
                found.setdefault(name, [])
                hunk = False
            elif line.startswith("@@"):
                hunk = True
            elif hunk and line.startswith(("+", "-")):
                found[name].append(line[1:].rstrip("\r"))
    return found


def texts(repo: Path, base: str | None, end: str, files, dirty=frozenset()) -> tuple[dict[str, str], dict[str, str]]:
    """(what each product file holds at both ends of the range, its added and removed lines).

    A path of `dirty` is read from the working tree; every other one from `end`.
    """
    body: dict[str, str] = {}
    changed: dict[str, str] = {}
    if base is None:
        return body, changed
    wanted = sorted(p for p in files if not light_code(p) and program(p) and is_code(p))
    local = [p for p in wanted if p in dirty]
    committed = [p for p in wanted if p not in dirty]
    held = blobs(repo, [f"{base}:{p}" for p in wanted] + [f"{end}:{p}" for p in committed])
    lines = diff_lines(repo, base, end, committed) | diff_lines(repo, base, None, local)
    tracked = set((git(repo, "--literal-pathspecs", "ls-files", "-z", "--", *local) or "").split("\0")) if local else set()
    for path in wanted:
        target = repo / path
        if path in local and target.is_file() and not target.is_symlink():
            after = target.read_text(encoding="utf-8", errors="ignore")[:TEXT_LIMIT]
        else:
            after = held.get(f"{end}:{path}", "")[:TEXT_LIMIT]
        body[path] = held.get(f"{base}:{path}", "")[:TEXT_LIMIT] + "\n" + after
        added = lines.get(path, [])
        if path in local and path not in tracked and not added:
            added = after.split("\n")  # a new file that git does not track yet
        changed[path] = "\n".join(added).rstrip("\n")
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


def facts(repo: Path, track: str, sides: bool, base: str | None, end: str) -> dict:
    """The files of a range, what they hold, and whether git answered."""
    files, known, dirty = range_files(repo, track, base, end, sides)
    body, changed = texts(repo, base, end, files, dirty)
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


def assess(repo: Path, track: str, **asked) -> dict:
    """The answer of `judge`, never lower than the answer without the side lines.

    A file of a side line can end the forecast of the `- Paths:` line, or turn a range
    of records into a range with no code. So both answers are taken, and the higher one.
    """
    plain = judge(repo, track, sides=False, **asked)
    answer = judge(repo, track, sides=True, **asked)
    for item, other in [(answer, plain), *zip(answer["phases"], plain["phases"])]:
        if LANES.index(other["lane"]) > LANES.index(item["lane"]):
            item.update(lane=other["lane"], reasons=other["reasons"])
        for key in ("reviews", "fixed"):
            if key in item:
                item[key] = [role for role in REVIEWS if role in item[key] or role in other[key]]
        for key in ("code", "phase_acceptance", "final_acceptance"):
            if key in item:
                item[key] = item[key] or other.get(key, False)
    answer["card_lane"] = higher(answer["card_lane"], plain["card_lane"])
    return answer


def judge(repo: Path, track: str, *, sides: bool, phase: str = "", phase_base: str | None = None, requested: str | None = None,
          head: str | None = None) -> dict:
    """The lane of a card and of its phases, and what the files of each phase require.

    With `phase`, the answer is for the gate of that phase, which audits HEAD. With no
    phase, each phase has its own range: it ends where the next phase starts, so a
    later promotion does not reach back.
    """
    repo = Path(repo).resolve()
    head = commit_of(repo, head or "HEAD") or ""
    plan_text = track_file(repo, track, "plan.md")
    base = card_base(repo, track) if head else None
    # A card commit with no parent is outside each range: a range from the card base is then not known.
    holds = history_base(repo, track)[2] if head else True

    @functools.cache  # phases often share a range
    def read(start: str | None, end: str) -> dict:
        part = facts(repo, track, sides, start, end)
        return part if holds or start != base else {**part, "known": False}

    whole = read(base, head) if head else {"files": set(), "known": False, "body": {}, "changed": {}}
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
        part = read(start, end) if head else whole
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
        lane = higher(card["lane"], phases[-1]["lane"])  # the phase lane holds the raise of a person
        need = requirements(lane, sorted(whole["files"]), special=special, body=whole["body"], changed=whole["changed"],
                            dev_url=dev_url, goes_live=GOES_LIVE in phases[-1]["heading"], known=whole["known"])
        phases[-1].update(lane=lane, code=True, files=sorted(whole["files"]), reviews=need["reviews"],
                          fixed=need["fixed"], phase_acceptance=need["phase_acceptance"])

    card_lane, said = raised(repo, track, card["lane"], head, requested) if head else (card["lane"], [])
    card_lane = higher(card_lane, *[item["lane"] for item in phases if item["code"]])
    notes = list(dict.fromkeys(notes + said))

    # A folder with no commit holds no card to count. The sample never changes what is required.
    sample = bool(head and register(card_key(repo, track), card_lane, has_code).get("sample"))
    lane = phases[0]["lane"] if phase else card_lane
    also: list[str] = []
    if sample:
        part = read(phases[0]["base"], head) if phase else whole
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
        touched = any(names_path(entry, path) for path in files)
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
