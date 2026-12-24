"""Tests for measure_lanes.py: the lane of a card, its reviews, and the sample counter."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "skills" / "measure-orchestrator" / "scripts"
CHECKER = SCRIPTS / "measure_interphase_checks.py"
sys.path.insert(0, str(SCRIPTS))

import measure_exclusions as exclusions  # noqa: E402
import measure_lanes as lanes  # noqa: E402
import measure_prereq as prereq  # noqa: E402

TRACK = "demo_card_20261223"
SCOPE_STUB = """#!/usr/bin/env python3
import subprocess, sys
log = subprocess.run(["git", "log", "--format=%x01%s", "--name-only", sys.argv[2]], capture_output=True, text=True, check=True).stdout
for block in log.split("\\x01")[1:]:
    subject, *paths = block.strip().split("\\n")
    if "(other)" not in subject:
        print("".join(f"PATH {path}\\n" for path in paths if path), end="")
"""

# Follow-ups of the lanes: (case, path, content, expected lane)
PAGE_CACHE = "const cache = new PageCache()\n"
# A name does not show what an object holds, so no delete with no argument is left out.
# A variable that holds a signed-in person can have any name, so no role compare is left out.
STILL_FULL_CASES = (
    ("a cache object", "src/lib/words.ts", PAGE_CACHE + "cache.delete()"),
    ("a cache from a factory", "src/lib/words.ts", "const userCache = createCache()\nuserCache?.delete()"),
    ("a cache field", "src/lib/words.ts", "private readonly pageCache = new LRUCache()\nthis.pageCache.delete()"),
    ("a cache import", "src/lib/words.ts", "import { cache } from './cache'\nawait cache.delete()"),
    ("a model in a cache file", "src/lib/words.ts", "import { cache } from '../models/cache'\nawait cache.delete()"),
    ("the Django cache", "shop/words.py", "from django.core.cache import cache\ncache.delete()"),
    ("a stored row in a parameter named cache", "shop/preview.py",
     "from django.core.cache import cache\n\ndef discard(cache: Snapshot) -> None:\n    cache.delete()"),
    ("a stored document in a field named cache", "src/lib/preview.ts",
     "const cache = new PageCache()\nclass Saved {\n  constructor(private readonly cache: DocumentReference) {}\n"
     "  async discard() { await this.cache.delete() }\n}"),
    ("the role of a dialogue line", "src/lib/story.ts", "const n = lines.length\nif (line.role === 'student') play(line)"),
    ("the role of a turn", "src/lib/story.ts", "turns.filter((turn) => turn.role !== 'teacher')"),
    ("the role of a script line", "src/lib/story.ts", "for (const scriptLine of scriptLines) if (scriptLine?.role === 'student') say()"),
    ("the role of an utterance", "shop/story.py", "for utterance in utterances:\n    if utterance.role == \"student\": say()"),
    ("a membership record in a line", "src/lib/notes.ts",
     "const lines = await memberships(id)\nconst line = lines.find((entry) => entry.personId === viewer)\n"
     "if (!line || line.role !== 'teacher') return null"),
    ("a viewer in a turn beside a transcript", "src/lib/seen.ts",
     "const turns = await transcript(id)\nconst turn = await parties(id, viewer)\nif (!turn || turn.role !== 'parent') return null"),
    ("a view filter on a line role", "src/lib/story.ts", "lines.filter((line) => !(isStudent && line.role === 'teacher'))"),
)
FOLLOWUP_CASES = (
    # Stripe services by prefix
    ("Stripe tax ids", "src/lib/money.ts", "await stripe.taxIds.create(input)", "full"),
    ("Stripe tax ids in Python", "shop/money.py", "stripe.tax_ids.create(value)", "full"),
    ("Stripe app secrets", "src/lib/money.ts", "await stripe.apps.secrets.create(input)", "full"),
    ("Stripe method domains", "src/lib/money.ts", "await stripe.paymentMethodDomains.create(input)", "full"),
    ("a drawn stripe union", "assets/banner.ts", ".paint(stripe.union(band), gold)", "standard"),
    # open: a text match cannot tell a call from a comment or a string, so no rmtree shape is read
    ("a delete script under measure", "measure/scripts/delete_rows.py", "shutil.rmtree(folder)", "standard"),
    ("a purge script with an aliased import", "measure/scripts/purge_rows.py",
     "from shutil import rmtree as remove_tree\nremove_tree(folder)", "standard"),
    ("a read-only purge preview with such a variable", "measure/scripts/purge_preview.py",
     "rmtree_candidates = expired_paths()\nprint(rmtree_candidates)", "standard"),
    ("a read-only purge preview with such a comment", "measure/scripts/purge_preview.py",
     "# Read only. Do not use shutil.rmtree here.\nprint(expired_paths())", "standard"),
    ("a read-only purge preview with a call in a comment", "measure/scripts/purge_preview.py",
     "# Read only. Do not call shutil.rmtree(root) here.\nprint(expired_paths())", "standard"),
    ("a read-only purge preview that prints the command", "measure/scripts/purge_preview.py",
     "print('to apply: shutil.rmtree(root)')", "standard"),
    ("temporary files of a probe under measure", "measure/runs/x/probe.py", "shutil.rmtree(tmp)", "light"),
    ("temporary files of a helper under measure", "measure/scripts/probe.py", "shutil.rmtree(tmp)", "standard"),
    ("temporary files of a build script", "scripts/build.py", "shutil.rmtree(tmp)", "standard"),
)

# (case, changed files, expected lane)
FILE_CASES = (
    ("sign-in folder", ["src/auth/token.ts"], "full"),
    ("sign-in screen", ["app/signIn.tsx"], "full"),
    ("session", ["src/lib/session.ts"], "full"),
    ("permissions", ["src/lib/permissions.ts"], "full"),
    ("row level security", ["supabase/rls/words.sql"], "full"),
    ("payments", ["api/billing/charge.ts"], "full"),
    ("migration", ["db/migrations/0002_add.ts"], "full"),
    ("schema", ["prisma/schema.prisma"], "full"),
    ("full wins over tests and docs", ["README.md", "tests/test_a.py", "src/auth/a.py"], "full"),
    ("product code", ["src/app.py"], "standard"),
    ("screen", ["src/components/Card.tsx"], "standard"),
    ("public route", ["app/api/words/route.ts"], "standard"),
    ("student data", ["src/lib/studentList.ts"], "standard"),
    ("unrecognised file", ["data/unknown.xyz"], "standard"),
    ("gate settings", ["measure/gates.json"], "standard"),
    ("skill instruction", ["skills/x/SKILL.md"], "standard"),
    ("agent instruction", ["agents/measure-review-a-correctness.md"], "standard"),
    ("build config", ["vite.config.ts"], "standard"),
    ("nested folder named tests", ["app/words/tests/page.tsx"], "standard"),
    ("test and code", ["tests/test_a.py", "src/app.py"], "standard"),
    ("document", ["README.md"], "light"),
    ("document about sign-in", ["docs/auth.md"], "light"),
    ("assets", ["public/hero.png", "docs/plan.pdf", f"measure/tracks/{TRACK}/plan.md"], "light"),
    ("test files only", ["tests/dsh/test-x.sh", "src/a.test.ts", "src/__tests__/b.ts", "test_c.py"], "light"),
    ("sign-in test only", ["tests/auth/test_login.py"], "light"),
    ("lint and editor config", [".prettierrc", "eslint.config.mjs", ".editorconfig", "ruff.toml"], "light"),
)

# (case, path, added lines, expected lane)
CONTENT_CASES = (
    ("bulk delete", "src/users.ts", "await db.user.deleteMany()", "full"),
    ("delete statement", "scripts/tidy.py", "cur.execute('DELETE FROM users')", "full"),
    ("drop table", "scripts/tidy.py", "run('drop table words')", "full"),
    ("filtered delete", "src/words.ts", "await supabase.from('w').delete().eq('id', id)", "full"),
    ("ordinary code", "src/words.ts", "const total = words.length", "standard"),
    ("prose in an instruction file", "skills/x/SKILL.md", "Never run DROP TABLE.", "standard"),
    ("delete in a test", "tests/test_db.py", "cur.execute('DELETE FROM users')", "light"),
    ("delete statement in a script under measure", "measure/scripts/tidy.py", "cur.execute('DELETE FROM users')", "full"),
)

# Trial cases: (case, path, content, expected lane)
TRIAL_CASES = (
    ("Express role guard", "app/api/words/route.ts", "router.get(restrictTo(Role.OWNER), listWords)", "full"),
    ("a drag limit, not a role guard", "src/lib/drag.ts", "const modifiers = [restrictToVerticalAxis]", "standard"),
    ("a drawn stripe shape", "assets/banner.ts", ".paint(stripe.intersect(band), gold)", "standard"),
    ("Stripe coupons", "src/lib/money.ts", "await stripe.coupons.create(input)", "full"),
    ("Stripe promotion codes", "src/lib/money.ts", "await stripe.promotionCodes.create(input)", "full"),
    ("Stripe payment links", "src/lib/money.ts", "await stripe.paymentLinks.create(input)", "full"),
    ("Stripe tokens", "src/lib/money.ts", "await stripe.tokens.create(card)", "full"),
    ("Stripe disputes", "src/lib/money.ts", "await stripe.disputes.close(id)", "full"),
    ("Stripe.js confirm", "src/lib/pay.ts", "await stripe.confirmPayment({ elements })", "full"),
    ("Python Stripe class", "shop/money.py", "stripe.Customer.create(email=email)", "full"),
    ("a Map named session", "src/state.ts", "private session = new Map<string, State>()\nthis.session.delete(key)", "standard"),
    ("a Set named session", "src/state.ts", "private readonly session = new Set<string>()\nthis.session.delete(key)", "standard"),
    ("a typed Map named session", "src/state.ts", "constructor(private readonly session: Map<string, S>) {}\nthis.session.delete(k)", "standard"),
    ("a session delete signs out", "server/out.js", "await session.delete(sessionId)", "full"),
    ("a session destroy signs out", "server/out.js", "req.session.destroy(() => res.end())", "full"),
    ("a session cookie delete signs out", "app/api/exit/route.ts", "cookies().delete('session')", "full"),
    ("a built bundle", "public/build/app.js", "x=getSession();" + "a" * 6000, "standard"),
    ("a short line beside a long one", "public/build/app.js", "a" * 6000 + "\nawait supabase.auth.signOut()", "full"),
)

# Trial cases: (case, path, the path words make it full)
TRIAL_PATHS = (
    ("a role report table", "measure/reports/totals_per_role.csv", False),
    ("a session table outside records", "data/sessions.jsonl", False),
    ("a session job unit", "ops/units/prune-sessions.service", False),
    ("a login timer", "ops/units/login-check.timer", False),
    ("a session log", "logs/session.log", False),
    ("a policy backup", "backups/access-policy.md.bak-20260101-0900", False),
    ("a script backup", "scripts/session-monitor.bak-2", False),
    ("a folder placeholder", "screens/admin/.gitkeep", False),
    ("a bakery is no backup", "src/admin/app.bakery.ts", True),
    ("session code", "src/lib/session.ts", True),
    ("role accounting in the records", "measure/evidence/count_by_role.py", False),
    ("an agent session probe in the records", "measure/qa/session_probe.py", False),
    ("a migration script in the records", "measure/tracks/x/migrate_users.py", True),
    ("a sign-in script in the records", "measure/qa/login-check/run.mjs", True),
    ("a migration SQL file in the records", "measure/qa/migrations/0001_add.sql", True),
    ("a JSON record", "measure/owner-deletion-note.json", False),
    ("a sign-in unit", "ops/units/auth.service", True),
    ("a login daemon unit", "deploy/login-server.service", True),
    ("a sign-in unit in the records", "measure/qa/auth.service", True),
    ("a migration unit under measure", "measure/systemd/classroom-migration.service", True),
    ("a job unit under measure", "measure/systemd/prune-sessions.service", False),
)

# (case, path, content, expected lane): layouts and code of real web apps
WEB_CASES = (
    # sign-in that no path word names
    ("Next.js middleware", "src/middleware.ts", "export function middleware(req) { return NextResponse.next() }", "full"),
    ("Next.js proxy", "src/proxy.ts", "export function proxy(req) { return NextResponse.next() }", "full"),
    ("root middleware", "middleware.ts", "export default clerkMiddleware()", "full"),
    ("Express middleware folder", "server/middlewares/check.js", "module.exports = (req, res, next) => next()", "full"),
    ("Django middleware", "shop/middleware.py", "class Check: pass", "full"),
    ("Auth.js set-up", "src/lib/next.ts", "import NextAuth from 'next-auth'\nexport const h = NextAuth(config)", "full"),
    ("Supabase sign-in", "src/lib/api.ts", "await supabase.auth.signInWithPassword({ email, password })", "full"),
    ("Firebase sign-in", "src/lib/api.ts", "import { getAuth } from 'firebase/auth'", "full"),
    ("password hashing", "server/users.js", "const bcrypt = require('bcrypt')", "full"),
    ("changed server session check", "app/dashboard/page.tsx", "const s = await getServerSession(options)", "full"),
    ("changed Convex identity check", "convex/words.ts", "const me = await ctx.auth.getUserIdentity()", "full"),
    ("changed role check", "src/lib/menu.ts", "if (user.role === 'teacher') show()", "full"),
    ("changed bare role check", "src/lib/menu.ts", "if (role !== 'admin') return", "full"),
    ("Django sign-in import", "shop/views.py", "from django.contrib.auth import login", "full"),
    ("chat message role", "src/lib/chat.ts", "if (message.role === 'assistant') show()", "standard"),
    ("a library name in a list", "scripts/names.py", "NAMES = ('flask_login', 'passlib')", "standard"),
    ("changed 403 answer", "src/server/words.ts", "return res.status(403).end()", "full"),
    ("admin page", "app/admin/page.tsx", "export default function Page() { return <main/> }", "full"),
    # payments
    ("Stripe webhook, app router", "app/api/webhooks/route.ts", "const event = stripe.webhooks.constructEvent(body, sig, key)", "full"),
    ("payment webhook, pages router", "pages/api/webhook.ts", "export default function handler(req, res) {}", "full"),
    ("Stripe client under another name", "src/lib/money.ts", "import Stripe from 'stripe'\nconst s = new Stripe(key)", "full"),
    ("PayPal SDK", "src/lib/buy.ts", "import { PayPalButtons } from '@paypal/react-paypal-js'", "full"),
    # data deletion
    ("Prisma delete", "src/db/customer.ts", "await prisma.customer.delete({ where: { id } })", "full"),
    ("Prisma delete under db", "src/db/customer.ts", "await db.customer.delete({\n  where: { id },\n})", "full"),
    ("Prisma deleteMany", "src/db/customer.ts", "await this.prisma.order.deleteMany()", "full"),
    ("Drizzle delete", "src/db/words.ts", "await db.delete(words).where(eq(words.id, id))", "full"),
    ("Drizzle delete in a transaction", "src/db/words.ts", "await tx.delete(words)", "full"),
    ("Convex delete", "convex/words.ts", "await ctx.db.delete(args.id)", "full"),
    ("Convex file delete", "convex/files.ts", "await ctx.storage.delete(args.fileId)", "full"),
    ("Supabase delete", "src/lib/words.ts", "await supabase.from('words').delete().eq('id', id)", "full"),
    ("Firestore delete", "src/lib/words.ts", "await deleteDoc(doc(store, 'words', id))", "full"),
    ("Mongoose delete", "server/words.js", "await Word.findByIdAndDelete(id)", "full"),
    ("repository delete", "src/words.service.ts", "await this.wordRepository.delete(id)", "full"),
    ("Sequelize delete", "server/words.js", "await Word.destroy({ where: { id } })", "full"),
    ("Django delete", "shop/words.py", "Word.objects.filter(pk=pk).delete()", "full"),
    ("SQLAlchemy delete", "shop/words.py", "session.delete(word)", "full"),
    ("SQL in a string", "scripts/tidy.ts", "await sql`DELETE FROM words WHERE id = ${id}`", "full"),
    ("SQL file", "db/tidy.sql", "DELETE FROM words;", "full"),
    ("delete handler by name", "app/api/words/delete/route.ts", "export async function POST() {}", "full"),
    # more shapes of deletion
    ("Firestore admin delete", "src/lib/words.ts", "await db.collection('words').doc(id).delete()", "full"),
    ("document reference delete", "src/lib/words.ts", "await snapshot.ref.delete()", "full"),
    ("chained delete over lines", "src/db/words.ts", "await db\n  .delete(words)\n  .where(eq(words.id, id))", "full"),
    ("database from a helper", "src/db/words.ts", "await getDb().delete(words)", "full"),
    ("TypeORM manager", "src/words.service.ts", "await this.entityManager.delete(Word, id)", "full"),
    ("Knex delete", "server/words.js", "await knex('words').where({ id }).delete()", "full"),
    ("SQLAlchemy filtered delete", "shop/words.py", "Word.query.filter_by(id=pk).delete()", "full"),
    ("Django instance delete", "shop/views.py", "word.delete()", "full"),
    ("delete route handler", "app/api/words/[id]/route.ts", "export async function DELETE() {}", "full"),
    ("Express delete route", "server/words.js", "router.delete('/words/:id', remove)", "full"),
    ("stored object delete", "src/lib/files.ts", "await s3.send(new DeleteObjectCommand(input))", "full"),
    ("SQL delete with using", "scripts/tidy.py", "cur.execute('DELETE FROM public.words USING lists')", "full"),
    ("SQL delete of a template table", "scripts/tidy.ts", "await query(`DELETE FROM ${table} WHERE id = $1`)", "full"),
    # permissions and sessions
    ("Firebase rules", "firestore.rules", "allow read, write: if request.auth != null;", "full"),
    ("Firebase database rules", "database.rules.json", "{}", "full"),
    ("SQL policy", "scripts/setup.ts", "await sql`CREATE POLICY own ON words USING (true)`", "full"),
    ("SQL grant", "scripts/setup.py", "cur.execute('GRANT SELECT ON words TO reader')", "full"),
    ("changed Supabase user check", "src/lib/words.ts", "const { data } = await supabase.auth.getUser()", "full"),
    ("Supabase server client", "src/lib/server.ts", "import { createServerClient } from '@supabase/ssr'", "full"),
    ("Firebase token check", "server/check.ts", "await admin.auth().verifyIdToken(token)", "full"),
    ("FastAPI user", "api/words.py", "def words(user=Depends(get_current_user)):", "full"),
    ("refund code path", "src/lib/refunds.ts", "export const x = 1", "full"),
    # data model
    ("Drizzle table", "src/db/tables.ts", "export const words = pgTable('words', {})", "full"),
    ("Convex tables", "convex/model.ts", "export default defineSchema({ words: defineTable({}) })", "full"),
    ("SQL table change in a script", "scripts/tidy.py", "cur.execute('ALTER TABLE words ADD kind text')", "full"),
    # not Full: look-alikes and ordinary code
    ("Map delete", "src/lib/cache.ts", "const seen = new Map()\nseen.delete(key)", "standard"),
    ("Set delete on this", "src/game/Board.ts", "this.selected.delete(tile.id)", "standard"),
    ("URL parameter delete", "src/lib/url.ts", "params.delete('page')", "standard"),
    ("Phaser destroy", "src/game/scene.ts", "this.sprite.destroy()", "standard"),
    ("plain game logic", "src/game/score.ts", "export const score = (n: number) => n * 10", "standard"),
    ("plain component", "src/components/Card.tsx", "export const Card = () => <div>Sign here</div>", "standard"),
    ("plain page", "app/(public)/catalog/page.tsx", "export default function Page() { return <ul/> }", "standard"),
    ("plain API route", "app/api/words/route.ts", "export async function GET() { return Response.json([]) }", "standard"),
    ("Set delete over lines", "src/lib/cache.ts", "selected\n  .delete(id)", "standard"),
    ("WeakMap delete", "src/lib/cache.ts", "this.cache.delete(element)", "standard"),
    ("headers delete", "src/lib/http.ts", "headers.delete('x-id')", "standard"),
    ("form delete button", "src/components/Row.tsx", "<button onClick={onRemove}>Delete</button>", "standard"),
    ("grant in prose", "src/lib/copy.ts", "export const t = 'We grant access on request'", "standard"),
    ("accessibility helper", "src/lib/accessibility.ts", "export const label = 'x'", "standard"),
)

# (case, changed, plan paths, open tasks, files known, expected lane)
STATE_CASES = (
    ("no files and no paths", [], [], True, True, "standard"),
    ("new card with records only", [f"measure/tracks/{TRACK}/plan.md"], [], True, True, "standard"),
    ("finished card with records only", [f"measure/tracks/{TRACK}/plan.md"], [], False, True, "light"),
    ("paths name sign-in code", [], ["src/auth"], True, True, "full"),
    ("paths name code", [f"measure/tracks/{TRACK}/plan.md"], ["src/words"], True, True, "standard"),
    ("paths name documents", [], ["docs/guide.md"], True, True, "light"),
    ("documents under a paths folder", ["docs/guide/a.md"], ["docs/guide"], True, True, "light"),
    ("documents first, code still planned", ["docs/a.md"], ["src/words.py"], True, True, "standard"),
    ("git gave no answer", ["README.md"], [], False, False, "standard"),
    ("git gave no answer on sign-in", ["src/auth/a.py"], [], False, False, "full"),
)

# (case, lane, changed, dev URL, expected reviews)
FULL = ["review-a", "review-b", "review-c", "adversarial-testing"]
REVIEW_CASES = (
    ("light tests", "light", ["tests/test_a.py"], True, ["review-a"]),
    ("light document", "light", ["README.md"], True, []),
    ("standard code", "standard", ["src/app.py"], True, ["review-a"]),
    ("standard student data", "standard", ["src/lib/studentList.ts"], True, ["review-a", "review-b"]),
    ("standard API route", "standard", ["app/api/words/route.ts"], True, ["review-a", "review-b", "review-c"]),
    ("standard pages API route", "standard", ["pages/api/words.ts"], True, ["review-a", "review-b", "review-c"]),
    ("standard contract file", "standard", ["api-spec/openapi.yaml"], True, ["review-a", "review-c"]),
    ("standard screen with a dev URL", "standard", ["src/Card.tsx"], True, ["review-a", "ux-browser-review"]),
    ("standard screen with no dev URL", "standard", ["src/Card.tsx"], False, ["review-a", "review-c"]),
    ("app router page", "standard", ["app/(public)/catalog/page.tsx"], True, ["review-a", "review-b", "ux-browser-review"]),
    ("app router page under src", "standard", ["src/app/page.jsx"], False, ["review-a", "review-b", "review-c"]),
    ("app router markdown page", "standard", ["app/about/page.mdx"], True, ["review-a", "review-b", "ux-browser-review"]),
    ("pages router page", "standard", ["pages/catalog/index.tsx"], True, ["review-a", "review-b", "ux-browser-review"]),
    ("pages router script page", "standard", ["src/pages/catalog.js"], True, ["review-a", "review-b", "ux-browser-review"]),
    ("a screen and a separate contract", "standard", ["src/Card.tsx", "contracts/openapi.yaml"], True,
     ["review-a", "review-c", "ux-browser-review"]),
    ("a screen and a separate route", "standard", ["src/Card.tsx", "app/api/w/route.ts"], True,
     ["review-a", "review-b", "review-c", "ux-browser-review"]),
    ("standard document phase", "standard", ["README.md"], True, []),
    ("full code", "full", ["src/auth/a.py"], True, FULL),
    ("full screen", "full", ["src/Card.tsx"], True, [*FULL, "ux-browser-review"]),
    ("full document phase", "full", ["README.md"], True, []),
    ("standard with no file in scope", "standard", [], True, ["review-a"]),
    ("full with records only in scope", "full", [f"measure/tracks/{TRACK}/plan.md"], True, ["review-a"]),
)


class LaneTableTest(unittest.TestCase):
    def test_bare_login_and_cookie_writes(self) -> None:
        path = "src/lib/plain.ts"
        signin = (
            "login()", "logIn()", 'cookies().set("session", token)',
            "(await cookies()).set(SESSION_COOKIE, token)", 'cookies.set("access_token", value)',
            'cookieStore.set({name: "session_id", value})', 'cookieStore.set({name: "token", value})',
            'cookieStore.set({name: "auth", value})',
        )
        ordinary = (
            "client.login()", "onLogin()", "handleLogin()", "const login = 1", "_login()", "$login()", "v2login()",
            'cookies().set("theme", "dark")', 'params.set("session", id)', 'cookieStore.set({name: "theme", value: token})',
        )
        for text in signin + ordinary:
            with self.subTest(text=text):
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual((got["lane"], lanes.content_reason(text) == "sign-in code"),
                                 ("full", True) if text in signin else ("standard", False))

    def test_a_cookie_name_with_a_quoted_property(self) -> None:
        session = (
            'cookieStore.set({"name": "session", "value": token})', "cookieStore.set({'name': 'auth_token', value})",
            'cookies().set({["name"]: "session", value})', 'cookies.set({\n  "value": v,\n  "name" : SESSION_COOKIE,\n})',
        )
        for text in session:
            with self.subTest(text=text):
                self.assertEqual(lanes.content_reason(text), "sign-in code")
        for text in ('cookieStore.set({"name": "theme", "value": token})', 'cookieStore.set({"surname": "x"})'):
            with self.subTest(text=text):
                self.assertIsNone(lanes.content_reason(text))

    def test_incomplete_cookie_objects_finish_within_the_time_limit(self) -> None:
        probe = """
import measure_lanes as lanes
text = 'cookieStore.set({ value: 1, ' * 30000
print(lanes.content_reason(text))
print(lanes.content_reason(text + 'opts: {}, name: "session" })'))
"""
        result = subprocess.run([sys.executable, "-B", "-c", probe], cwd=SCRIPTS,
                                capture_output=True, text=True, timeout=10, check=True)
        self.assertEqual(result.stdout.splitlines(), ["None", "sign-in code"])

    def test_session_cookie_top_level_name_after_nested_object(self) -> None:
        """S1.1 / Review A F5 and Review F7: top-level session name after nested object or spread."""
        path = "src/lib/plain.ts"
        full = (
            'cookies().set({ value: token, options: { httpOnly: true }, name: "session" })',
            'cookieStore.set({ value: token, opts: { secure: true, nested: { a: 1 } }, name: "session_id" })',
            'cookieStore.set({ ...defaults, name: "session", value: token })',
        )
        for text in full:
            with self.subTest(text=text[:60]):
                self.assertEqual(lanes.content_reason(text), "sign-in code")
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], "full")
        standard = (
            'cookieStore.set({ opts: { name: "session" }, name: "theme", value: token })',
            'cookieStore.set({ opts: { name: "session" }, value: token })',
            'cookieStore.set({ opts: { secure: true }, name: "theme", value: token })',
        )
        for text in standard:
            with self.subTest(text=text[:60]):
                self.assertIsNone(lanes.content_reason(text))
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], "standard")

    def test_await_cookies_delete_session_is_full(self) -> None:
        """S1.2: awaited cookie delete of a session name is data deletion."""
        path = "src/lib/plain.ts"
        # keep passing: non-session name
        self.assertIsNone(lanes.content_reason('(await cookies()).delete("theme")'))
        got = lanes.classify([path], body={path: '(await cookies()).delete("theme")'}, changed={path: '(await cookies()).delete("theme")'})
        self.assertEqual(got["lane"], "standard")
        # red: session name
        self.assertEqual(lanes.content_reason('(await cookies()).delete("session")'), "code that deletes data")
        got = lanes.classify([path], body={path: '(await cookies()).delete("session")'}, changed={path: '(await cookies()).delete("session")'})
        self.assertEqual(got["lane"], "full")

    def test_lane_of_changed_files(self) -> None:
        for case, files, expected in FILE_CASES:
            with self.subTest(case):
                self.assertEqual(lanes.classify(files)["lane"], expected)

    def test_lane_of_added_lines(self) -> None:
        for case, path, text, expected in CONTENT_CASES:
            with self.subTest(case):
                self.assertEqual(lanes.classify([path], body={path: text}, changed={path: text})["lane"], expected)

    def test_lane_of_real_web_layouts(self) -> None:
        for case, path, text, expected in WEB_CASES:
            with self.subTest(case=case, path=path):
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], expected, got["reasons"])

    def test_lane_of_the_trial_cases(self) -> None:
        for case, path, text, expected in TRIAL_CASES:
            with self.subTest(case):
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], expected, got["reasons"])

    def test_lane_of_the_follow_up_cases(self) -> None:
        for case, path, text, expected in FOLLOWUP_CASES:
            with self.subTest(case):
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], expected, got["reasons"])

    def test_a_name_narrows_no_delete_and_no_role_compare(self) -> None:
        for case, path, text in STILL_FULL_CASES:
            with self.subTest(case):
                got = lanes.classify([path], body={path: text}, changed={path: text})
                self.assertEqual(got["lane"], "full", got["reasons"])

    def test_path_words_of_the_trial_cases(self) -> None:
        for case, path, expected in TRIAL_PATHS:
            with self.subTest(case):
                self.assertEqual(lanes.full_path(path), expected)

    def test_the_rules_file_does_not_read_its_own_patterns(self) -> None:
        path = "skills/measure-orchestrator/scripts/measure_lanes.py"
        text = (ROOT / path).read_text(encoding="utf-8")
        got = lanes.classify([path], body={path: text}, changed={path: text})
        self.assertEqual(got["lane"], "standard", got["reasons"])
        self.assertNotIn("review-b", lanes.requirements("standard", [path], body={path: text})["reviews"])

    def test_an_unchanged_permission_check_asks_review_b_and_a_changed_one_is_full(self) -> None:
        path, body = "src/lib/words.ts", "const session = await auth()\nreturn words\n"
        self.assertEqual(lanes.classify([path], body={path: body}, changed={path: "return words"})["lane"], "standard")
        self.assertEqual(lanes.requirements("standard", [path], body={path: body})["reviews"], ["review-a", "review-b"])
        self.assertEqual(lanes.classify([path], body={path: body}, changed={path: "const session = await auth()"})["lane"], "full")

    def test_lane_of_card_state(self) -> None:
        for case, files, paths, open_tasks, known, expected in STATE_CASES:
            with self.subTest(case):
                got = lanes.classify(files, plan_paths=paths, open_tasks=open_tasks, known=known)
                self.assertEqual(got["lane"], expected, got)

    def test_executable_document_is_code(self) -> None:
        self.assertEqual(lanes.classify(["docs/run.md"], special={"docs/run.md"})["lane"], "standard")

    def test_the_answer_names_the_reason_file(self) -> None:
        got = lanes.classify(["src/app.py", "src/auth/a.py"])
        self.assertTrue(any("src/auth/a.py" in reason for reason in got["reasons"]), got["reasons"])

    def test_reviews_of_a_lane(self) -> None:
        for case, lane, files, dev_url, expected in REVIEW_CASES:
            with self.subTest(case):
                self.assertEqual(lanes.requirements(lane, files, dev_url=dev_url)["reviews"], expected)

    def test_acceptances_of_a_lane(self) -> None:
        cases = (
            ("light", ["tests/test_a.py"], False, (False, False)),
            ("light", ["README.md"], True, (False, False)),
            ("standard", ["src/app.py"], False, (False, True)),
            ("standard", ["src/app.py"], True, (True, True)),
            ("full", ["src/auth/a.py"], False, (True, True)),
            ("full", ["README.md"], False, (True, True)),
        )
        for lane, files, live, expected in cases:
            with self.subTest(lane=lane, files=files, live=live):
                got = lanes.requirements(lane, files, goes_live=live)
                self.assertEqual((got["phase_acceptance"], got["final_acceptance"]), expected)

    def test_strategy_cannot_remove_review_a_or_a_sensitive_review_b(self) -> None:
        self.assertEqual(lanes.requirements("full", ["src/app.py"])["fixed"], ["review-a"])
        self.assertEqual(lanes.requirements("full", ["src/auth/a.py"])["fixed"], ["review-a", "review-b"])


# An index statement in application code changes a database: (case, path, content)
INDEX_CASES = (
    ("a database call", "src/catalog.ts", 'await db.execute("CREATE INDEX idx ON words (lemma)")'),
    ("an sql tag", "src/catalog.ts", "await sql`create unique index concurrently if not exists i on public.words (lemma)`"),
    ("a Prisma raw call", "src/catalog.ts", 'await prisma.$executeRawUnsafe(`CREATE INDEX "i" ON "Word" ("lemma")`)'),
    ("a multi-line statement", "shop/catalog.py",
     'cursor.execute("""\n    CREATE UNIQUE INDEX i\n    ON words (lemma)\n""")'),
    ("a wrapped SQL text", "shop/catalog.py", 'conn.execute(text("create index on words using gin (tags)"))'),
    ("a statement held in a constant", "src/catalog.ts", 'const ADD = "CREATE INDEX i ON words (lemma)"'),
    ("an SQL line of a script", "scripts/index.sh", "psql <<SQL\n  create index i on words (lemma);\nSQL"),
    # A quoted name can hold a space, in each quote style, also after a schema
    ("a quoted index name", "src/catalog.ts", """db.exec('CREATE INDEX "by lemma" ON words (lemma)')"""),
    ("a quoted table name", "src/catalog.ts", """db.exec('CREATE INDEX i ON "user words" (lemma)')"""),
    ("a doubled quote in a name", "src/catalog.ts", """db.exec('CREATE INDEX "by ""the"" lemma" ON words (lemma)')"""),
    ("escaped quotes", "src/catalog.ts", r'await db.execute("CREATE INDEX \"by lemma\" ON \"user words\" (lemma)")'),
    ("backtick names", "shop/catalog.py", 'cursor.execute("CREATE INDEX `by lemma` ON `user words` (lemma)")'),
    ("escaped backtick names", "src/catalog.ts", r"db.query(`CREATE INDEX \`by lemma\` ON \`user words\` (lemma)`)"),
    ("bracket names", "src/catalog.ts", 'const ADD = "CREATE UNIQUE INDEX [by lemma] ON [user words] (lemma)"'),
    ("quoted schema names", "src/catalog.ts",
     """db.exec('CREATE INDEX "my schema"."by lemma" ON "my schema"."user words" (lemma)')"""),
    ("bracket schema names", "src/catalog.ts", "db.query('create index [by lemma] on [dbo].[user words] (lemma)')"),
    ("a bare schema and a quoted table", "src/catalog.ts", """db.exec('CREATE INDEX i ON public."user words" (lemma)')"""),
)
# Prose and UI text that names an index: no statement
INDEX_TEXT_CASES = (
    ("a button", "src/ui/Menu.tsx", "return <button>Create index</button>"),
    ("a label", "src/lib/labels.ts", 'const label = "Create index on the next page"'),
    ("a label with a hint", "src/lib/labels.ts", 'const label = "Create index on title (optional)"'),
    ("a message", "src/lib/labels.ts", 'toast("Could not create index on your words (try again)")'),
    ("a comment", "src/lib/labels.ts", "// create index on words (lemma) later"),
    ("a sentence", "src/lib/story.ts", 'const line = "We create an index of words (one for each book)."'),
    ("a function name", "src/lib/search.ts", "const index = createIndex(words)\nrun(index)"),
    ("a label with a quoted name", "src/lib/labels.ts", """const label = 'Create index "my words" on the next page'"""),
    ("a label with brackets", "src/lib/labels.ts", 'const label = "Create index on [your list] (optional)"'),
)


class DatabaseChangeTest(unittest.TestCase):
    """A standard phase that changes a database gets a phase acceptance (spec: lanes)."""

    def answer(self, path: str, text: str) -> tuple[str, bool]:
        lane = lanes.classify([path], body={path: text}, changed={path: text})["lane"]
        return lane, lanes.requirements(lane, [path], body={path: text}, changed={path: text})["phase_acceptance"]

    def test_an_index_statement_asks_the_phase_acceptance(self) -> None:
        for case, path, text in INDEX_CASES:
            with self.subTest(case):
                self.assertEqual(self.answer(path, text), ("standard", True))

    def test_prose_and_ui_text_ask_no_phase_acceptance(self) -> None:
        for case, path, text in INDEX_TEXT_CASES:
            with self.subTest(case):
                self.assertEqual(self.answer(path, text), ("standard", False))

    def test_a_table_statement_in_a_database_call_is_full_with_a_phase_acceptance(self) -> None:
        for text in ('db.exec("CREATE TABLE words (id int)")', 'await db.execute("ALTER TABLE words ADD lemma text")'):
            with self.subTest(text):
                self.assertEqual(self.answer("src/catalog.ts", text), ("full", True))


class SampleCounterTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="lane_state_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.state = self.tmp / "lanes.json"
        patch = mock.patch.dict(os.environ, {"MEASURE_LANE_STATE": str(self.state), "MEASURE_LANE_TODAY": "2026-12-24"})
        patch.start()
        self.addCleanup(patch.stop)

    def register(self, number: int, lane: str = "standard", code: bool = True) -> bool:
        return lanes.register(f"repo::card{number}", lane, code)["sample"]

    def test_each_tenth_standard_or_light_code_card_is_flagged(self) -> None:
        flags = [self.register(n, "light" if n % 2 else "standard") for n in range(1, 21)]
        self.assertEqual([n for n, flag in enumerate(flags, 1) if flag], [10, 20])

    def test_a_card_counts_once_and_full_and_no_code_cards_do_not_count(self) -> None:
        for n in range(1, 10):
            self.register(n)
            self.register(n)
        self.assertFalse(self.register(100, "full"))
        self.assertFalse(self.register(101, "light", code=False))
        self.assertTrue(self.register(10))
        self.assertTrue(self.register(10), "a flagged card stays flagged")

    def test_a_card_counts_when_its_code_first_appears(self) -> None:
        for n in range(1, 10):
            self.register(n)
        self.assertFalse(self.register(50, "standard", code=False))
        self.assertTrue(self.register(50))

    def test_the_rule_stops_after_twenty_recorded_checks(self) -> None:
        unrecorded = sum(self.register(n) for n in range(1, 251))
        self.assertEqual(unrecorded, 25, "a flag that nobody records does not count")
        recorded = 0
        for n in range(251, 600):
            if self.register(n):
                lanes.record_finding(f"repo::card{n}", "nothing", False)
                recorded += 1
        self.assertEqual(recorded, 20)

    def test_the_rule_stops_after_january_2027(self) -> None:
        for n in range(1, 10):
            self.register(n)
        os.environ["MEASURE_LANE_TODAY"] = "2027-02-01"
        self.assertFalse(self.register(10))

    def test_the_state_file_keeps_each_card_lane(self) -> None:
        self.register(1, "full")
        card = json.loads(self.state.read_text())["cards"]["repo::card1"]
        self.assertEqual((card["lane"], card["first_seen"]), ("full", "2026-12-24"))

    def test_a_finding_is_recorded(self) -> None:
        self.register(1)
        self.assertFalse(lanes.record_finding("repo::card1", "not a sampled card", False))
        for n in range(2, 11):
            self.register(n)
        self.assertTrue(lanes.record_finding("repo::card10", "Review B found nothing", False))
        card = json.loads(self.state.read_text())["cards"]["repo::card10"]
        self.assertEqual(card["findings"], [{"date": "2026-12-24", "found": "Review B found nothing", "serious": False}])
        self.assertFalse(lanes.record_finding("repo::unknown", "x", True))

    def test_a_broken_state_file_is_left_as_it_is(self) -> None:
        self.state.write_text("not json", encoding="utf-8")
        self.assertFalse(self.register(1))
        self.assertEqual(self.state.read_text(encoding="utf-8"), "not json")


class LaneCommandTest(unittest.TestCase):
    """The `lane` command on a real repository."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="lane_cmd_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.scope = self.tmp / "track-scope"
        self.scope.write_text(SCOPE_STUB, encoding="utf-8")
        self.scope.chmod(0o755)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("README.md", "root\n")
        self.base = self.commit("root")
        self.plan()
        self.commit("plan")

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def plan(self, extra: str = "", heading: str = "") -> None:
        self.write(f"measure/tracks/{TRACK}/plan.md",
                   f"# plan\n\n{extra}## Phase 1: Work {heading}[phase_base_sha: {self.base}]\n- [ ] Task 1.1: x\n")

    def lane(self, *extra: str, env: dict | None = None) -> dict:
        run_env = {key: value for key, value in os.environ.items() if not key.startswith(("PROJECT_", "MEASURE_"))}
        run_env.update(MEASURE_TRACK_SCOPE=str(self.scope), MEASURE_LANE_STATE=str(self.tmp / "lanes.json"), **(env or {}))
        done = subprocess.run([sys.executable, str(CHECKER), "lane", "--repo", str(self.repo), "--track", TRACK, "--json", *extra],
                              capture_output=True, text=True, env=run_env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return json.loads(done.stdout)

    def test_committed_files_count_and_uncommitted_ones_only_under_the_paths_line(self) -> None:
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        self.write("src/auth/token.py", "x = 1\n")
        self.write("src/app.py", "db.words.delete_many({})\n")
        self.assertEqual(self.lane()["lane"], "standard", "neither change is committed")
        self.plan(extra="- Paths: src/auth\n\n")
        got = self.lane()
        self.assertEqual(got["lane"], "full", "the Paths line names the new file")
        self.assertIn("src/auth/token.py", got["files"])
        self.plan(extra="- Paths: src/app.py\n\n")
        got = self.lane()
        self.assertEqual((got["lane"], got["reasons"]), ("full", ["src/app.py: code that deletes data"]))

    def test_an_uncommitted_new_file_under_the_paths_line_is_read(self) -> None:
        self.plan(extra="- Paths: src\n\n")
        self.commit("paths")
        self.write("src/words.py", "db.words.delete_many({})\n")
        self.assertEqual(self.lane()["lane"], "full")

    def test_added_lines_of_the_range_count(self) -> None:
        self.write("src/words.py", "db.words.delete_many({})\n")
        self.commit("work")
        self.assertEqual(self.lane()["lane"], "full")

    def test_the_files_of_another_card_do_not_count(self) -> None:
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        self.write("src/auth/token.py", "x = 1\n")
        self.commit("their work (other)")
        self.assertEqual(self.lane()["lane"], "standard")

    def test_no_scope_answer_is_never_light(self) -> None:
        self.write("docs/a.md", "a\n")
        self.commit("work")
        self.assertEqual(self.lane()["lane"], "light")
        self.scope.unlink()
        self.assertEqual(self.lane()["lane"], "standard")

    def test_a_person_can_only_raise(self) -> None:
        self.write("src/auth/token.py", "x = 1\n")
        self.commit("work")
        got = self.lane("--lane", "light")
        self.assertEqual(got["lane"], "full")
        self.assertTrue(any("raise" in note for note in got["notes"]), got["notes"])
        self.git("rm", "-rq", "src/auth")
        self.write("src/app.py", "print(1)\n")
        self.commit("replace")
        self.write(f"measure/tracks/{TRACK}/metadata.json", json.dumps({"lane": "full"}))
        self.assertEqual(self.lane()["lane"], "full")

    def test_phase_requirements_and_the_goes_live_marker(self) -> None:
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        got = self.lane("--phase", "Phase 1")
        self.assertEqual((got["reviews"], got["phase_acceptance"], got["final_acceptance"]), (["review-a"], False, True))
        self.plan(heading="[goes_live] ")
        self.commit("marker")
        self.assertTrue(self.lane("--phase", "Phase 1")["phase_acceptance"])

    def test_a_phase_that_creates_an_index_asks_the_phase_acceptance(self) -> None:
        self.write("src/catalog.ts", 'await db.execute("CREATE INDEX idx ON words (lemma)")\n')
        self.commit("work")
        got = self.lane("--phase", "Phase 1")
        self.assertEqual((got["lane"], got["reviews"], got["phase_acceptance"]), ("standard", ["review-a"], True))

    def test_a_phase_that_creates_a_quoted_index_asks_the_phase_acceptance(self) -> None:
        self.write("src/catalog.ts", """await db.execute('CREATE INDEX "by lemma" ON words (lemma)')\n""")
        self.commit("work")
        got = self.lane("--phase", "Phase 1")
        self.assertEqual((got["lane"], got["reviews"], got["phase_acceptance"]), ("standard", ["review-a"], True))

    def test_the_strategy_and_a_failed_result_change_the_printed_list(self) -> None:
        self.write("src/auth/token.py", "x = 1\n")
        self.write(f"measure/tracks/{TRACK}/test-strategy.md",
                   "| Phase | Review A | Review C | Adversarial |\n|---|---|---|---|\n| Phase 1 | yes | n/a | n/a |\n")
        head = self.commit("work")
        self.assertEqual(self.lane("--phase", "Phase 1")["reviews"], ["review-a", "review-b"])
        self.write(f"measure/runs/{TRACK}/ux.json", json.dumps(
            {"role": "ux-browser-review", "track": TRACK, "phase": "P1", "audited_head_sha": head, "status": "fail"}))
        self.assertEqual(self.lane("--phase", "Phase 1")["reviews"], ["review-a", "review-b", "ux-browser-review"])

    def test_content_of_the_base_and_the_head_counts(self) -> None:
        self.write("src/words.ts", "await ctx.db.delete(id)\n")
        self.commit("old code")
        self.base = self.git("rev-parse", "HEAD")
        self.plan()
        self.write("src/words.ts", "export const words = []\n")
        self.commit("remove the deletion (track_id: demo_card_20261223)")
        self.assertEqual(self.lane("--phase", "Phase 1")["lane"], "full")

    def test_paths_of_the_plan_stand_before_any_code(self) -> None:
        self.plan(extra="- Paths: src/payments\n\n")
        self.commit("paths")
        self.assertEqual(self.lane()["lane"], "full")

    def test_the_sample_is_listed_and_requires_nothing(self) -> None:
        state = self.tmp / "lanes.json"
        state.write_text(json.dumps({"version": 1, "cards": {
            f"x::{n}": {"lane": "standard", "ordinal": n, "sample": False, "first_seen": "2026-12-23"} for n in range(1, 10)}}))
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        got = self.lane("--phase", "Phase 1", env={"MEASURE_LANE_TODAY": "2026-12-24"})
        self.assertEqual((got["lane"], got["sample"]), ("standard", True))
        self.assertEqual((got["reviews"], got["phase_acceptance"]), (["review-a"], False))
        self.assertEqual(got["sample_also"], ["review-b", "review-c", "adversarial-testing", "phase acceptance"])

    def test_the_text_form_prints_lane_reason_and_reviews(self) -> None:
        self.write("src/auth/token.py", "x = 1\n")
        self.commit("work")
        env = {**os.environ, "MEASURE_TRACK_SCOPE": str(self.scope), "MEASURE_LANE_STATE": str(self.tmp / "lanes.json")}
        done = subprocess.run([sys.executable, str(CHECKER), "lane", "--repo", str(self.repo), "--track", TRACK],
                              capture_output=True, text=True, env=env)
        self.assertEqual(done.returncode, 0, done.stderr)
        lines = done.stdout.splitlines()
        self.assertEqual(lines[0], "LANE: full")
        self.assertIn("SAMPLE: no", lines)
        self.assertTrue(any(line.startswith("REASON: src/auth/token.py") for line in lines), lines)
        self.assertIn("REVIEWS: review-a, review-b, review-c, adversarial-testing", lines)
        self.assertIn("ACCEPTANCE: phase, final", lines)


OTHER = "other_card_20261223"


class CardBaseTest(unittest.TestCase):
    """The card base reads the one card-commit rule: a base that is too new sets a lane too low."""

    setUp = LaneCommandTest.setUp
    git = LaneCommandTest.git
    write = LaneCommandTest.write
    commit = LaneCommandTest.commit
    plan = LaneCommandTest.plan
    lane = LaneCommandTest.lane

    def before_the_folder(self, message: str, path: str = "src/auth/token.py") -> str:
        """A new history: a code commit (sign-in by default), then the card folder. Returns the commit between them."""
        self.git("checkout", "-q", "--orphan", f"base-{len(self.git('for-each-ref').splitlines())}")
        self.git("rm", "-rqf", "--ignore-unmatch", ".")
        shutil.rmtree(self.repo / "measure", ignore_errors=True)
        self.write("README.md", "root\n")
        self.commit("root")
        self.write(path, "x = 1\n")
        self.base = self.commit(message)  # the phase base: newer than the code
        self.plan()
        self.commit("plan")
        return self.base

    def test_a_short_tag_commit_before_the_folder_counts_for_the_lane(self) -> None:
        self.before_the_folder("demo_card: add sign-in")
        got = self.lane()
        self.assertIn("src/auth/token.py", got["files"])
        self.assertEqual(got["card_lane"], "full")

    def test_the_raise_of_a_person_stays_when_the_code_is_before_the_phase_base(self) -> None:
        self.before_the_folder("demo_card: add the app", "src/app.py")
        self.write(f"measure/tracks/{TRACK}/metadata.json", '{"lane": "full"}')
        self.commit("raise")
        phase = self.lane()["phases"][-1]
        self.assertIn("src/app.py", phase["files"])
        self.assertEqual((phase["lane"], phase["phase_acceptance"]), ("full", True))

    # Review B (run 15590): a root commit, a sign-in commit, plan.md, then a tagged commit.
    MESSAGES = {
        "body prose": f"add sign-in\n\nsee track_id: {TRACK} for the details",
        "longer id": f"add sign-in (track_id: {TRACK}_more)",
        "body line": f"add sign-in\n\ntrack_id: {TRACK}",
        "no tag": "add sign-in",
        "short tag": "demo_card: add sign-in",
    }

    def history(self, message: str, root: str = "root", tagged: bool = True, heading: bool = False,
                path: str = "src/auth/token.py") -> tuple[str, str]:
        """(root, sign-in commit) of a new history: root, sign-in, plan.md, and a tagged commit."""
        self.git("checkout", "-q", "--orphan", f"review-{len(self.git('for-each-ref').splitlines())}")
        self.git("rm", "-rqf", "--ignore-unmatch", ".")
        shutil.rmtree(self.repo / "measure", ignore_errors=True)
        self.write("README.md", "root\n")
        first = self.commit(root)
        self.write(path, "x = 1\n")
        sign_in = self.commit(message)
        named = f"[phase_base_sha: {sign_in}]" if heading else ""
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work {named}\n- [ ] Task 1.1: x\n")
        self.commit("plan")
        if tagged:
            self.write("docs/note.md", "note\n")
            self.commit(f"note (track_id: {TRACK})")
        return first, sign_in

    def bases_of_7bf6277(self) -> list[str]:
        """The card base and the exclusions base that the code at 7bf6277 computed for this history."""
        def parents(*query: str) -> list[str]:
            return self.git("log", "--format=%P", *query).split()
        tag = ("--fixed-strings", f"--grep=track_id: {TRACK}")
        card = self.git("merge-base", "--octopus", *parents("--diff-filter=A", "--", f"measure/tracks/{TRACK}/"), *parents(*tag))
        oldest = self.git("log", "--format=%H", *tag).split()[-1:]
        return [card, *(self.git("rev-parse", f"{sha}^") for sha in oldest)]

    def test_no_base_is_newer_than_before_over_the_five_histories_of_review_b(self) -> None:
        for heading in (False, True):
            for name, message in self.MESSAGES.items():
                with self.subTest(name=name, heading=heading):
                    root, sign_in = self.history(message, heading=heading)
                    older = sign_in if name == "no tag" else root
                    got = [lanes.card_base(self.repo, TRACK), prereq.track_base(self.repo, TRACK, "HEAD"),
                           exclusions.script_base(self.repo, TRACK, "HEAD", None)]
                    # The heading is a named base. The exclusions script also read each `track_id:` mention before.
                    script = root if name in ("body prose", "longer id", "body line") else sign_in
                    self.assertEqual(got, [older, sign_in, script] if heading else [older] * 3)
                    card, script_before = self.bases_of_7bf6277()
                    before = [card, sign_in if heading else script_before, script_before]
                    for new, old in zip(got, before):
                        self.assertTrue(lanes.is_ancestor(self.repo, new, old), f"{new} is newer than {old}")

    def test_sign_in_code_behind_a_mention_keeps_review_b(self) -> None:
        for name in ("body prose", "longer id"):
            with self.subTest(name):
                self.history(self.MESSAGES[name])
                got = self.lane()
                self.assertIn("src/auth/token.py", got["files"])
                self.assertEqual(got["card_lane"], "full")
                self.assertIn("review-b", got["phases"][-1]["reviews"])

    def test_an_acceptance_baseline_moves_the_card_base_back(self) -> None:
        root, _sign_in = self.history("add sign-in")
        self.write(f"measure/runs/{TRACK}/phase-acceptance.json",
                   json.dumps({"role": "phase-acceptance", "track": TRACK, "baseline_sha": root}))
        self.assertEqual(lanes.card_base(self.repo, TRACK), root)

    def test_with_no_card_commit_and_no_baseline_a_mention_makes_no_new_base(self) -> None:
        for name, message in (("track_id mention", self.MESSAGES["body prose"]), ("bare mention", f"see {TRACK}")):
            with self.subTest(name):
                root, sign_in = self.history(message, tagged=False)
                self.assertEqual(lanes.card_base(self.repo, TRACK), root if name == "track_id mention" else sign_in)
                self.assertIsNone(prereq.track_base(self.repo, TRACK, "HEAD"))

    def test_a_card_commit_with_no_parent_starts_the_lane_range_and_fails_the_track_base(self) -> None:
        root, _sign_in = self.history("add sign-in", root="demo_card: start")
        self.assertEqual(lanes.card_base(self.repo, TRACK), root)
        self.assertEqual(self.lane()["card_lane"], "full")
        self.assertIsNone(prereq.track_base(self.repo, TRACK, "HEAD"))

    def test_a_range_that_lacks_a_card_commit_is_never_light_and_is_no_asset_card_base(self) -> None:
        self.history("add a note", root="demo_card: start", path="docs/a.md")
        got = self.lane()
        self.assertEqual((got["card_lane"], got["phases"][-1]["lane"]), ("standard", "standard"))
        self.assertIsNone(lanes.mic.card_base(self.repo, TRACK))

    def test_a_baseline_from_an_unrelated_history_is_no_baseline(self) -> None:
        unrelated, _ = self.history("x", tagged=False)
        root, sign_in = self.history("add sign-in", root="other root", tagged=False)
        self.write(f"measure/runs/{TRACK}/phase-acceptance.json",
                   json.dumps({"role": "phase-acceptance", "track": TRACK, "baseline_sha": unrelated}))
        self.assertEqual(lanes.card_base(self.repo, TRACK), sign_in)
        self.assertIsNone(prereq.track_base(self.repo, TRACK, "HEAD"))


class BuiltInScopeTest(LaneCommandTest):
    """The same command with the built-in reading of the track: no MEASURE_TRACK_SCOPE."""

    def lane(self, *extra: str, env: dict | None = None) -> dict:
        run_env = {key: value for key, value in os.environ.items() if not key.startswith(("PROJECT_", "MEASURE_"))}
        run_env.update(MEASURE_LANE_STATE=str(self.tmp / "lanes.json"), **(env or {}))
        done = subprocess.run([sys.executable, str(CHECKER), "lane", "--repo", str(self.repo), "--track", TRACK, "--json", *extra],
                              capture_output=True, text=True, env=run_env)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        return json.loads(done.stdout)

    # The stub of the parent class stands in for a tool; these two read it.
    test_the_files_of_another_card_do_not_count = None
    test_no_scope_answer_is_never_light = None

    def other_card(self) -> None:
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n")
        self.commit("their plan")
        self.write("src/app.py", "print(1)\n")
        self.commit("work")

    def sign_in_commit(self, message: str, name: str = "token") -> None:
        self.write(f"src/auth/{name}.py", "x = 1\n")
        self.write(f"measure/tracks/{TRACK}/plan.md",
                   f"# plan\n\nnote {name}\n## Phase 1: Work [phase_base_sha: {self.base}]\n- [ ] Task 1.1: x\n")
        self.commit(message)

    def test_a_commit_tagged_for_another_card_does_not_count(self) -> None:
        for number, message in enumerate((
            f"their fix (track_id: {OTHER})",
            "other_card: their fix",
            f"their fix\n\ntrack_id: {OTHER}",
        )):
            with self.subTest(message):
                if not number:
                    self.other_card()
                self.sign_in_commit(message, f"t{number}")
                got = self.lane()
                self.assertEqual(got["lane"], "standard", got["reasons"])
                self.assertEqual(self.lane("--phase", "Phase 1")["lane"], "standard")

    def test_a_commit_that_also_names_this_card_counts(self) -> None:
        self.other_card()
        self.sign_in_commit(f"shared fix (track_id: {OTHER}) (track_id: {TRACK})")
        self.assertEqual(self.lane()["lane"], "full")

    def test_a_commit_tagged_for_an_unknown_card_counts(self) -> None:
        self.other_card()
        self.sign_in_commit("their fix (track_id: nobody_knows_20261223)")
        self.assertEqual(self.lane()["lane"], "full")

    def test_another_card_whose_record_is_only_on_another_branch_does_not_count(self) -> None:
        self.git("checkout", "-q", "-b", "records")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n")
        self.commit("their plan")
        self.git("checkout", "-q", "-")
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        self.sign_in_commit(f"their fix (track_id: {OTHER})")
        self.assertEqual(self.lane()["lane"], "standard")

    def test_untagged_commits_count_until_a_paths_line_keeps_them_out(self) -> None:
        self.write("src/app.py", "print(1)\n")
        self.commit(f"work (track_id: {TRACK})")
        self.sign_in_commit("untagged")
        self.assertEqual(self.lane()["lane"], "full")
        self.plan(extra="- Paths: src/app.py\n\n")
        self.commit("paths")
        self.write("src/billing/x.py", "x = 1\n")
        self.git("add", "src/billing")
        self.git("commit", "-q", "-m", "untagged and outside the paths")
        self.assertNotIn("src/billing/x.py", self.lane()["files"])

    def work(self, rel: str, message: str = "untagged work") -> str:
        """One commit of one file, untagged unless the message holds a tag."""
        self.write(rel, f"x = {rel!r}\n")
        self.git("add", rel)
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "--short", "HEAD")

    def record(self, *lines: str, paths: str = "src/app.py", message: str = "records") -> None:
        """Commit the plan with a Paths line and task lines."""
        self.plan(extra="".join([f"- Paths: {paths}\n", *(f"{line}\n" for line in lines), "\n"]))
        self.git("add", "measure")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def test_a_paths_line_with_braces_lead_ins_and_patterns_names_its_files(self) -> None:
        self.record(paths="`src/{a.py,b.py}`; only under rule 3: lib/{c.py,d.py}, tools/**, web/*/view.py, pkg/e.py (one part only)")
        named = ["src/a.py", "src/b.py", "lib/c.py", "lib/d.py", "tools/deep/f.py", "web/one/view.py"]
        for rel in [*named, "other/g.py", "pkg/e.py"]:
            self.work(rel)
        files = self.lane()["files"]
        self.assertEqual([rel for rel in named if rel not in files], [])
        self.assertNotIn("other/g.py", files)
        self.assertNotIn("pkg/e.py", files, "a note limits a shared file: the line alone claims no commit of it")

    def test_a_commit_that_the_plan_records_counts(self) -> None:
        first = self.work("src/new_one.py")
        second = self.work("src/new_two.py")
        third = self.work("src/auth/token.py")
        self.record(f"- [x] Task 1.1: x. Commits {first}, `{second}`", f"- [x] Task 1.2: y {third}")
        self.work("src/later.py")
        got = self.lane()
        for rel in ("src/new_one.py", "src/new_two.py", "src/auth/token.py"):
            self.assertIn(rel, got["files"])
        self.assertNotIn("src/later.py", got["files"])
        self.assertEqual(got["lane"], "full", got["reasons"])
        self.assertIn("review-b", got["reviews"])
        self.assertEqual(self.lane("--phase", "Phase 1")["lane"], "full")

    def test_a_commit_between_two_commits_of_the_card_counts(self) -> None:
        self.record(message=f"plan (track_id: {TRACK})")  # a record alone opens no span
        self.work("src/before.py")
        first = self.work("src/app.py")
        self.work("src/auth/token.py")
        last = self.work("src/fix.py")
        self.record(f"- [x] Task 1.1: x. Commits {first}, {last}")
        self.work("src/after.py")
        files = self.lane()["files"]
        self.assertIn("src/auth/token.py", files)
        self.assertNotIn("src/before.py", files)
        self.assertNotIn("src/after.py", files)

    def test_another_card_between_two_commits_of_the_card_does_not_count(self) -> None:
        self.other_card()
        self.record()
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.work("src/tagged.py", f"their fix (track_id: {OTHER})")
        self.write("src/recorded.py", "x = 1\n")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n\n- [x] done\n")
        self.git("add", "src/recorded.py", "measure")
        self.git("commit", "-q", "-m", "their work and their record")
        self.work("src/app2.py", f"last (track_id: {TRACK})")
        files = self.lane()["files"]
        self.assertNotIn("src/tagged.py", files)
        self.assertNotIn("src/recorded.py", files)

    def test_a_commit_of_a_merged_side_line_is_not_between(self) -> None:
        self.record()
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "card")
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.git("checkout", "-q", "main")
        self.work("src/theirs.py")
        self.git("checkout", "-q", "card")
        self.git("merge", "-q", "--no-ff", "main", "-m", "merge main")
        self.work("src/mine.py")
        self.work("src/app2.py", f"last (track_id: {TRACK})")
        files = self.lane()["files"]
        self.assertIn("src/mine.py", files)
        self.assertNotIn("src/theirs.py", files)

    def test_a_record_of_the_card_ends_the_span_of_its_work(self) -> None:
        first = self.work("src/app.py")
        self.work("src/last_fix.py")
        self.record(f"- [x] Task 1.1: x {first}")
        self.assertIn("src/last_fix.py", self.lane()["files"], "an untagged commit of the record of the card")

    def test_a_late_record_does_not_reach_work_after_the_merge_of_the_card(self) -> None:
        self.record()
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "card")
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.git("checkout", "-q", "main")
        self.work("src/before.py")
        self.git("merge", "-q", "--no-ff", "card", "-m", f"merge card (track_id: {TRACK})")
        self.work("src/theirs.py")
        self.git("commit", "-q", "--allow-empty", "-m", f"archive (track_id: {TRACK})")
        files = self.lane()["files"]
        self.assertNotIn("src/before.py", files)
        self.assertNotIn("src/theirs.py", files)

    def card_line(self, extra: str = "") -> None:
        """The plan on main with a Paths line, and a card branch that is checked out."""
        self.record()
        if extra:
            self.plan(extra=extra)
            self.commit("paths")
        self.git("branch", "-M", "main")
        self.git("checkout", "-q", "-b", "card")

    def merge(self, branch: str, message: str, into: str = "main") -> None:
        self.git("checkout", "-q", into)
        self.git("merge", "-q", "--no-ff", branch, "-m", message)

    def test_the_side_line_of_the_merge_of_the_card_counts(self) -> None:
        self.card_line()
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.work("src/auth/token.py")
        self.merge("card", f"merge card (track_id: {TRACK})")
        self.record()
        for args in ((), ("--phase", "Phase 1")):
            got = self.lane(*args)
            self.assertIn("src/auth/token.py", got["files"])
            self.assertEqual(got["lane"], "full", got["reasons"])
            self.assertIn("review-b", got["reviews"])

    def test_a_side_line_that_holds_a_card_commit_counts(self) -> None:
        self.card_line()
        self.work("src/auth/token.py")
        self.work("src/app.py", f"then (track_id: {TRACK})")
        self.merge("card", "merge the branch")
        self.assertIn("src/auth/token.py", self.lane()["files"])

    def test_a_side_line_of_the_card_branch_counts(self) -> None:
        self.card_line()
        self.git("checkout", "-q", "-b", "part")
        self.work("src/auth/token.py")
        self.git("checkout", "-q", "card")
        self.work("src/app.py")
        self.merge("part", "merge a part", into="card")
        self.merge("card", f"merge card (track_id: {TRACK})")
        files = self.lane()["files"]
        self.assertIn("src/auth/token.py", files)
        self.assertIn("src/app.py", files)

    def test_the_history_of_main_does_not_come_in_through_the_card_branch(self) -> None:
        for number, message in enumerate(("Merge branch 'main' into card", f"sync (track_id: {TRACK})")):
            with self.subTest(message):
                if number:
                    self.git("checkout", "-q", "main")
                    self.git("branch", "-q", "-D", "card", "theirs")
                    self.git("reset", "-q", "--hard", start)
                    self.git("checkout", "-q", "-b", "card")
                else:
                    self.card_line()
                    start = self.git("rev-parse", "HEAD")
                self.git("checkout", "-q", "-b", "theirs", "main")
                self.work(f"src/their_side{number}.py")
                self.merge("theirs", "their merge")
                self.work(f"src/their_main{number}.py")
                self.work(f"src/planned{number}.py", f"a card fix on main (track_id: {TRACK})")
                self.git("checkout", "-q", "card")
                self.work("src/app.py", f"first (track_id: {TRACK})")
                self.merge("main", message, into="card")
                self.merge("card", f"merge card (track_id: {TRACK})")
                files = self.lane()["files"]
                self.assertNotIn(f"src/their_side{number}.py", files)
                self.assertNotIn(f"src/their_main{number}.py", files)

    def test_main_history_stays_out_after_main_moves_to_the_card_branch(self) -> None:
        self.card_line()
        self.git("checkout", "-q", "main")
        self.work("src/theirs.py")
        self.work("src/planned.py", f"a card fix on main (track_id: {TRACK})")
        self.git("checkout", "-q", "card")
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.merge("main", "Merge branch 'main' into card", into="card")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--ff-only", "card")
        self.assertNotIn("src/theirs.py", self.lane()["files"])

    def test_another_card_on_the_side_line_of_the_card_stays_out(self) -> None:
        self.other_card()
        self.card_line()
        self.work("src/app.py", f"first (track_id: {TRACK})")
        self.work("src/tagged.py", f"their fix (track_id: {OTHER})")
        self.work("src/marked.py", f"their fix\n\ntrack_id: {OTHER}")
        self.write("src/recorded.py", "x = 1\n")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n\n- [x] done\n")
        self.git("add", "src/recorded.py", "measure")
        self.git("commit", "-q", "-m", "their work and their record")
        self.merge("card", f"merge card (track_id: {TRACK})")
        files = self.lane()["files"]
        for rel in ("src/tagged.py", "src/marked.py", "src/recorded.py"):
            self.assertNotIn(rel, files)

    def test_a_merge_of_the_card_that_resolves_another_record_keeps_its_side_line(self) -> None:
        self.other_card()
        self.card_line()
        self.work("src/auth/token.py")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n\ntheirs on the branch\n")
        self.git("commit", "-q", "-am", "note")
        self.git("checkout", "-q", "main")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n\ntheirs on main\n")
        self.git("commit", "-q", "-am", "their note")
        subprocess.run(["git", "-C", str(self.repo), "merge", "-q", "--no-ff", "card"], capture_output=True)
        self.write(f"measure/tracks/{OTHER}/plan.md", "# plan\n\nboth\n")
        self.git("add", "measure")
        self.git("commit", "-q", "-m", f"card: merge (track_id: {TRACK})")
        files = self.lane()["files"]
        self.assertIn("src/auth/token.py", files)

    def test_a_side_line_never_lowers_the_lane_of_the_plan(self) -> None:
        self.card_line(extra="- Paths: src/auth\n\n")
        self.work("tests/test_app.py")
        self.merge("card", f"merge card (track_id: {TRACK})")
        got = self.lane()
        self.assertIn("tests/test_app.py", got["files"])
        self.assertEqual(got["lane"], "full", got["reasons"])
        self.assertTrue(got["final_acceptance"])

    def test_another_card_that_quotes_a_commit_of_this_card_removes_nothing(self) -> None:
        self.other_card()
        self.record()
        self.work("src/app.py", f"first (track_id: {TRACK})")
        mine = self.work("src/auth/token.py")
        self.work("src/app2.py", f"last (track_id: {TRACK})")
        self.write(f"measure/tracks/{OTHER}/plan.md", f"# plan\n\n- [x] Task 9: closed after the merge of {mine}.\n")
        self.git("add", "measure")
        self.git("commit", "-q", "-m", "their closeout")
        got = self.lane()
        self.assertIn("src/auth/token.py", got["files"])
        self.assertEqual((got["lane"], got["card_lane"]), ("full", "full"), got["reasons"])

    def shared_name(self) -> str:
        """An older card of the same short name and its sign-in work, then this card. Returns the commit before its folder."""
        self.git("checkout", "-q", "--orphan", "shared")
        self.git("rm", "-rqf", "--ignore-unmatch", ".")
        shutil.rmtree(self.repo / "measure", ignore_errors=True)
        self.write("README.md", "root\n")
        self.commit("root")
        self.write("measure/tracks/demo_card_20261001/plan.md", "# plan\n")
        self.commit("their plan")
        self.write("src/auth/old.py", "x = 1\n")
        self.commit("demo_card: their sign-in")
        self.base = self.work("docs/note.md")
        self.base = self.git("rev-parse", "HEAD")
        self.plan()
        self.commit("plan")
        return self.base

    def test_a_short_tag_of_an_older_card_of_the_same_name_does_not_move_the_base(self) -> None:
        before = self.shared_name()
        self.work("src/app.py", "demo_card: our work")
        self.assertEqual(lanes.card_base(self.repo, TRACK), before)
        got = self.lane()
        self.assertNotIn("src/auth/old.py", got["files"])
        self.assertIn("src/app.py", got["files"])
        self.assertEqual(got["card_lane"], "standard", got["reasons"])

    def test_a_short_tag_on_a_branch_from_before_the_folder_counts_with_a_shared_name(self) -> None:
        before = self.shared_name()
        self.git("checkout", "-q", "-b", "early", before)
        self.work("src/auth/token.py", "demo_card: our early sign-in")
        self.git("checkout", "-q", "shared")
        self.git("merge", "-q", "--no-ff", "early", "-m", f"merge (track_id: {TRACK})")
        got = self.lane()
        self.assertIn("src/auth/token.py", got["files"])
        self.assertEqual(got["card_lane"], "full", got["reasons"])

    def test_an_unknown_track_gives_no_answer(self) -> None:
        self.assertIsNone(lanes.scope_paths(self.repo, "nobody_knows_20261223", self.base, "HEAD"))


class GitReadTest(LaneCommandTest):
    """The number of git processes does not grow with the commits or the files."""

    def setUp(self) -> None:
        super().setUp()
        self.git("branch", "-M", "main")
        for number in range(8):
            self.write(f"src/f{number}.py", f"print({number})\n")
            self.commit(f"work {number}")
        self.git("checkout", "-q", "-b", "side", "HEAD~2")
        self.write("src/side é.py", "print('side')\n")
        self.commit("side work")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "side", "-m", "merge side")
        self.head = self.git("rev-parse", "HEAD")

    def counted(self, call) -> tuple[object, int]:
        real, seen = subprocess.run, []
        with mock.patch.object(lanes.subprocess, "run", side_effect=lambda *a, **k: seen.append(a[0]) or real(*a, **k)):
            with mock.patch.dict(os.environ, {"MEASURE_TRACK_SCOPE": ""}):
                got = call()
        return got, len(seen)

    def test_the_paths_of_the_track(self) -> None:
        expected = {f"src/f{number}.py" for number in range(8)} | {"src/side é.py", f"measure/tracks/{TRACK}/plan.md"}
        got, count = self.counted(lambda: lanes.scope_paths(self.repo, TRACK, self.base, self.head))
        self.assertEqual(got, expected)
        self.assertLessEqual(count, 6)

    def test_the_same_paths_as_track_scope(self) -> None:
        tool = Path.home() / lanes.TRACK_SCOPE
        if not tool.is_file():
            self.skipTest("track-scope is not on this machine")
        for extra in ("", "- Paths: src/f1.py, src/side é.py\n\n"):
            with self.subTest(extra):
                self.plan(extra=extra or "note\n\n")
                self.commit(f"plan (track_id: {TRACK})")
                head = self.git("rev-parse", "HEAD")
                done = subprocess.run([str(tool), TRACK, f"{self.base}..{head}"], cwd=self.repo, capture_output=True, text=True, check=True)
                named = {line[5:] for line in done.stdout.split("\n") if line.startswith("PATH ")}
                self.assertEqual(self.counted(lambda: lanes.scope_paths(self.repo, TRACK, self.base, head))[0], named)

    def test_what_the_files_hold(self) -> None:
        self.write("src/f0.py", "print(0)\ndb.words.delete_many({})\n")
        self.commit("more")
        head = self.git("rev-parse", "HEAD")
        files = [f"src/f{number}.py" for number in range(8)] + ["src/side é.py", "src/gone.py"]
        (body, changed), count = self.counted(lambda: lanes.texts(self.repo, self.base, head, files))
        self.assertEqual(changed["src/f0.py"], "print(0)\ndb.words.delete_many({})")
        self.assertEqual(changed["src/side é.py"], "print('side')")
        self.assertIn("print(3)", body["src/f3.py"])
        self.assertEqual(body["src/gone.py"].strip(), "")
        self.assertLessEqual(count, 6)


# The parent tests run once, in the parent class.
for name in [name for name in dir(LaneCommandTest) if name.startswith("test_")]:
    if name not in GitReadTest.__dict__:
        setattr(GitReadTest, name, None)


if __name__ == "__main__":
    unittest.main()
