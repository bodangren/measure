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

import measure_lanes as lanes  # noqa: E402

TRACK = "demo_card_20261223"
SCOPE_STUB = """#!/usr/bin/env python3
import subprocess, sys
log = subprocess.run(["git", "log", "--format=%x01%s", "--name-only", sys.argv[2]], capture_output=True, text=True, check=True).stdout
for block in log.split("\\x01")[1:]:
    subject, *paths = block.strip().split("\\n")
    if "(other)" not in subject:
        print("".join(f"PATH {path}\\n" for path in paths if path), end="")
"""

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
REVIEW_CASES = (
    ("light tests", "light", ["tests/test_a.py"], True, ["review-a"]),
    ("light document", "light", ["README.md"], True, []),
    ("standard code", "standard", ["src/app.py"], True, ["review-a"]),
    ("standard student data", "standard", ["src/lib/studentList.ts"], True, ["review-a", "review-b"]),
    ("standard route", "standard", ["app/api/words/route.ts"], True, ["review-a", "review-b", "review-c"]),
    ("standard contract file", "standard", ["api-spec/openapi.yaml"], True, ["review-a", "review-c"]),
    ("standard screen with a dev URL", "standard", ["src/Card.tsx"], True, ["review-a", "ux-browser-review"]),
    ("standard screen with no dev URL", "standard", ["src/Card.tsx"], False, ["review-a", "review-c"]),
    ("standard screen and route", "standard", ["src/Card.tsx", "app/api/w/route.ts"], True, ["review-a", "review-b", "ux-browser-review"]),
    ("standard document phase", "standard", ["README.md"], True, []),
    ("full code", "full", ["src/auth/a.py"], True, ["review-a", "review-b", "review-c"]),
    ("full screen", "full", ["src/Card.tsx"], True, ["review-a", "review-b", "review-c", "ux-browser-review"]),
    ("full document phase", "full", ["README.md"], True, []),
    ("standard with no file in scope", "standard", [], True, ["review-a"]),
    ("full with records only in scope", "full", [f"measure/tracks/{TRACK}/plan.md"], True, ["review-a"]),
)


class LaneTableTest(unittest.TestCase):
    def test_lane_of_changed_files(self) -> None:
        for case, files, expected in FILE_CASES:
            with self.subTest(case):
                self.assertEqual(lanes.classify(files)["lane"], expected)

    def test_lane_of_added_lines(self) -> None:
        for case, path, text, expected in CONTENT_CASES:
            with self.subTest(case):
                self.assertEqual(lanes.classify([path], added={path: text})["lane"], expected)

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

    def test_the_rule_stops_after_twenty_flagged_cards(self) -> None:
        flagged = sum(self.register(n) for n in range(1, 251))
        self.assertEqual(flagged, 20)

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
        self.assertTrue(lanes.record_finding("repo::card1", "Review B found nothing", False))
        card = json.loads(self.state.read_text())["cards"]["repo::card1"]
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

    def test_committed_and_uncommitted_files_count(self) -> None:
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        self.assertEqual(self.lane()["lane"], "standard")
        self.write("src/auth/token.py", "x = 1\n")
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

    def test_paths_of_the_plan_stand_before_any_code(self) -> None:
        self.plan(extra="- Paths: src/payments\n\n")
        self.commit("paths")
        self.assertEqual(self.lane()["lane"], "full")

    def test_the_sample_flag_asks_for_the_full_set(self) -> None:
        state = self.tmp / "lanes.json"
        state.write_text(json.dumps({"version": 1, "cards": {
            f"x::{n}": {"lane": "standard", "ordinal": n, "sample": False, "first_seen": "2026-12-23"} for n in range(1, 10)}}))
        self.write("src/app.py", "print(1)\n")
        self.commit("work")
        got = self.lane("--phase", "Phase 1", env={"MEASURE_LANE_TODAY": "2026-12-24"})
        self.assertEqual((got["lane"], got["sample"]), ("standard", True))
        self.assertEqual(got["reviews"], ["review-a", "review-b", "review-c"])
        self.assertTrue(got["phase_acceptance"])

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
        self.assertIn("REVIEWS: review-a, review-b, review-c", lines)
        self.assertIn("ACCEPTANCE: phase, final", lines)


if __name__ == "__main__":
    unittest.main()
