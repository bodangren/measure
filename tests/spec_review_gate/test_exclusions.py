"""Tests for measure_exclusions.py: exclusions computed by the rule only."""

from __future__ import annotations

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_exclusions.py"
TRACK = "demo_track_20261220"


class ExclusionsTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="excl_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("src/app.py", "print(1)\n")
        self.base = self.commit("base")
        self.write(f"measure/tracks/{TRACK}/plan.md",
                   f"# plan\n\n## Phase 1: Work [phase_base_sha: {self.base}]\n")
        self.commit(f"plan (track_id: {TRACK})")
        self.ledger = self.tmp / "outcomes.sqlite"
        db = sqlite3.connect(self.ledger)
        db.execute("create table runs (id integer primary key, started_at text, role text,"
                   " route text, plan text, directory text, session_id text, task_tag text,"
                   " result text, ended_at text, notes text)")
        for rid, role, route in ((100, "red", "deepseek/deepseek-flash#high"),
                                 (101, "green", "minimax-cn-coding-plan/MiniMax-M3.1-Flash"),
                                 (102, "green", "opencode-go/hy4-flash#high"),
                                 (103, "review-a", "kimi-code-plan-cn/k3.1-pro#high"),
                                 (104, "phase-acceptance", "openai/gpt-6.3-astra#low")):
            db.execute("insert into runs (id, started_at, role, route) values (?,?,?,?)",
                       (rid, "2026-12-20", role, route))
        db.commit()
        db.close()
        self.config = self.tmp / "routes.json"
        self.config.write_text(json.dumps({"familyAliases": {"hy": ["hy4-flash"]}, "roles": {"green": [{"route": "opencode-go/hy4-flash#high", "family": "hy"}]}}))
        self.duels = self.tmp / "none.sqlite"

    def git(self, *args: str) -> str:
        return subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True,
                              text=True, check=True).stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    def write_bytes(self, rel: str, data: bytes) -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

    def small_share(self) -> None:
        """Green holds 1 of 11 product lines: 9.1 %."""
        self.write("src/app.py", "print(1)\ngreen line\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py",
                   "print(1)\ngreen line\n" + "".join(f"hy line {i}\n" for i in range(10)))
        self.commit(f"green run 102 (track_id: {TRACK})")

    def commit(self, msg: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", msg)
        return self.git("rev-parse", "HEAD")

    def plan_line(self, text: str) -> None:
        plan = self.repo / f"measure/tracks/{TRACK}/plan.md"
        plan.write_text(plan.read_text() + text + "\n")

    def run_script(self, role: str, *extra: str):
        return subprocess.run(
            [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--track", TRACK,
             "--phase", "Phase 1", "--for", role, "--routes-config", str(self.config),
             "--ledger", str(self.ledger), "--duels", str(self.duels), *extra],
            capture_output=True, text=True,
            env={**os.environ, "MEASURE_LANE_STATE": str(self.tmp / "lanes.json"), "MEASURE_TRACK_SCOPE": "/nonexistent"})

    def test_a_track_that_is_not_an_id_is_a_usage_error(self) -> None:
        for track in ("../etc", "a b", "a/b", ".", ".."):
            with self.subTest(track=track):
                proc = subprocess.run(
                    [sys.executable, str(SCRIPT), "--repo", str(self.repo), "--track", track,
                     "--for", "review-a", "--routes-config", str(self.config)],
                    capture_output=True, text=True,
                    env={**os.environ, "MEASURE_LANE_STATE": str(self.tmp / "lanes.json")})
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("is not a track id", proc.stderr)

    def test_red_is_not_excluded_green_is(self) -> None:
        self.write("tests/a.test.py", "x\n")
        red = self.commit(f"red (track_id: {TRACK})")
        self.write("src/app.py", "print(2)\n")
        green = self.commit(f"green (track_id: {TRACK})")
        self.plan_line(f"- [x] Red commit {red[:8]} run 100. Green commit {green[:8]} run 101.")
        self.commit(f"plan (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertEqual(out.stdout.splitlines()[0], "EXCLUDE: --not-family minimax")
        self.assertNotIn("deepseek", out.stdout)
        self.assertNotIn("UNKNOWN", out.stdout)

    def test_unknown_author_is_named_not_guessed(self) -> None:
        self.write("src/app.py", "print(3)\n")
        green = self.commit(f"green (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertEqual(out.stdout.splitlines()[0], "EXCLUDE: ")
        self.assertIn(f"UNKNOWN: author of product commit {green[:8]}", out.stdout)
        self.assertEqual(self.run_script("phase-acceptance", "--strict").returncode, 1)

    def test_review_b_adds_review_a_and_final_adds_both(self) -> None:
        self.write("src/app.py", "print(4)\n")
        green = self.commit(f"green run 102 (track_id: {TRACK})")
        runs = f"measure/runs/{TRACK}"
        self.write(f"{runs}/review-a-p1.json", json.dumps(
            {"role": "review-a", "run_id": 103, "phase": "Phase 1", "route": "kimi-code-plan-cn/k3.1-pro#high"}))
        self.write(f"{runs}/phase-acceptance-1.json", json.dumps(
            {"role": "phase-acceptance", "run_id": 104, "phase": "Phase 1", "route": "openai/gpt-6.3-astra#low"}))
        self.commit(f"results (track_id: {TRACK})")
        accept = self.run_script("phase-acceptance")
        self.assertEqual(accept.stdout.splitlines()[0], "EXCLUDE: --not-family hy")
        review_b = self.run_script("review-b")
        self.assertEqual(review_b.stdout.splitlines()[0], "EXCLUDE: --not-family hy --not-family kimi")
        final = self.run_script("final-acceptance")
        self.assertEqual(final.stdout.splitlines()[0],
                         "EXCLUDE: --not-family hy --not-family kimi --not-family openai")
        self.assertIn(green[:8], final.stdout)

    def test_replaced_line_removes_the_family(self) -> None:
        self.write("src/app.py", "print(1)\ngreen one\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\nlater one\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertNotIn("--not-family minimax", out.stdout)
        self.assertIn("--not-family hy", out.stdout)
        self.assertIn("minimax: 0 of 1 lines (0.0%), 0 added surviving, "
                      "0 removed still gone: allowed", out.stdout)

    def test_partly_replaced_commit_keeps_the_family(self) -> None:
        self.write("src/app.py", "print(1)\ngreen keep\ngreen drop\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\ngreen keep\nlater one\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertIn("--not-family minimax", out.stdout)
        self.assertIn("minimax: 1 of 2 lines (50.0%), 1 added surviving, "
                      "0 removed still gone: EXCLUDED", out.stdout)

    def test_deleted_file_counts_its_base_lines(self) -> None:
        self.write("src/app.py", "print(1)\ngreen extra\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        (self.repo / "src/app.py").unlink()
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertNotIn("--not-family minimax", out.stdout)
        self.assertIn("--not-family hy", out.stdout)
        self.assertIn("hy: 1 of 1 lines (100.0%), 0 added surviving, "
                      "1 removed still gone: EXCLUDED", out.stdout)

    def test_reformatted_line_keeps_its_author(self) -> None:
        self.write("src/app.py", "print(1)\nvalue = 1\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\nvalue  =  1\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertIn("--not-family minimax", out.stdout)
        self.assertNotIn("--not-family hy", out.stdout)
        self.assertNotIn("UNKNOWN", out.stdout)
        self.assertIn("minimax: 1 of 1 lines (100.0%)", out.stdout)

    def test_moved_line_keeps_its_author(self) -> None:
        self.write("src/app.py", "print(1)\n"
                   "alpha line that is long enough to be moved by blame\n"
                   "omega line that is also long enough for the score\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\n"
                   "omega line that is also long enough for the score\n"
                   "alpha line that is long enough to be moved by blame\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertIn("--not-family minimax", out.stdout)
        self.assertNotIn("--not-family hy", out.stdout)
        self.assertNotIn("UNKNOWN", out.stdout)
        self.assertIn("minimax: 2 of 2 lines (100.0%)", out.stdout)

    def test_unknown_commit_without_a_line_prints_nothing(self) -> None:
        self.write("src/app.py", "print(1)\nunknown extra\n")
        first = self.commit(f"product (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\ngreen line\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertNotIn("UNKNOWN", out.stdout)
        self.assertNotIn(first[:8], out.stdout)

    def test_unknown_lines_count_in_the_total(self) -> None:
        self.write("src/app.py", "print(1)\ngreen line\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", "print(1)\ngreen line\nunknown line\n")
        self.commit(f"product (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertIn("minimax: 1 of 2 lines (50.0%)", out.stdout)
        self.assertIn("UNKNOWN: author of product commit", out.stdout)

    def test_code_under_measure_has_an_author(self) -> None:
        for rel, mode in (("measure/tools/publish.py", 0o644), ("measure/tools/verify.md", 0o755),
                          ("measure/tracks/x/run.sh", 0o755)):
            with self.subTest(rel=rel):
                self.setUp()
                self.write(rel, "one\n")
                (self.repo / rel).chmod(mode)
                self.commit(f"green run 101 (track_id: {TRACK})")
                out = self.run_script("phase-acceptance", "--lane", "full", "--strict")
                self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                self.assertEqual(out.stdout.splitlines()[0], "EXCLUDE: --not-family minimax")
                self.assertIn("1 of 1 lines", out.stdout)

    def test_a_record_under_measure_has_no_author(self) -> None:
        for rel in ("measure/workflow.md", "measure/tools/notes.txt", "measure/runs/x/out.json",
                    f"measure/tracks/{TRACK}/metadata.json"):
            with self.subTest(rel=rel):
                self.setUp()
                self.write(rel, "{}\n")
                self.commit(f"green run 101 (track_id: {TRACK})")
                out = self.run_script("phase-acceptance", "--lane", "full", "--strict")
                self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
                self.assertEqual(out.stdout.splitlines()[0], "EXCLUDE: ")

    def test_lane_limit_allows_a_small_share(self) -> None:
        self.write(f"measure/tracks/{TRACK}/metadata.json", json.dumps({"lane": "standard"}))
        self.commit(f"lane standard (track_id: {TRACK})")
        self.small_share()
        out = self.run_script("phase-acceptance")
        self.assertNotIn("--not-family minimax", out.stdout)
        self.assertIn("LANE: standard (metadata.json)", out.stdout)
        self.assertIn("minimax: 1 of 11 lines (9.1%), 1 added surviving, "
                      "0 removed still gone: allowed", out.stdout)
        full = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("--not-family minimax", full.stdout)
        self.assertIn("LANE: full (--lane)", full.stdout)
        review = self.run_script("review-a")
        self.assertIn("--not-family minimax", review.stdout)

    def test_the_lane_comes_from_the_files(self) -> None:
        self.small_share()
        out = self.run_script("phase-acceptance")
        self.assertIn("LANE: standard (files)", out.stdout)
        self.assertNotIn("--not-family minimax", out.stdout)
        self.write("src/auth/token.py", "x = 1\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        full = self.run_script("phase-acceptance", "--lane", "light")
        self.assertIn("LANE: full (files)", full.stdout)
        self.assertIn("--not-family minimax", full.stdout)

    def test_final_acceptance_base_is_the_track_base_of_the_prerequisite_check(self) -> None:
        self.git("checkout", "-q", "--orphan", "short-tag")
        shutil.rmtree(self.repo / "measure")
        root = self.commit("root")
        self.write("src/app.py", "print(1)\ngreen line\n")
        self.commit("demo_track: green run 101")
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan\n\n## Phase 1: Work\n")
        head = self.commit(f"plan (track_id: {TRACK})")
        self.assertIn("--not-family minimax", self.run_script("final-acceptance", "--lane", "full").stdout)
        self.assertIn("--not-family minimax", self.run_script("final-acceptance", "--lane", "full", "--track-base", root).stdout)
        self.assertNotIn("--not-family minimax", self.run_script("final-acceptance", "--lane", "full", "--track-base", head).stdout)

    def test_a_later_phase_base_hides_no_work_that_the_older_rule_counted(self) -> None:
        self.write("src/app.py", "print(1)\ngreen line\n")
        self.commit("green run 101")
        self.phase_base_at_head()
        self.assertIn("--not-family minimax", self.run_script("final-acceptance", "--lane", "full").stdout)

    def test_binary_product_file_counts_one_line(self) -> None:
        self.write_bytes("bin/data.bin", b"\x00\x01binary\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance")
        self.assertIn("--not-family minimax", out.stdout)
        self.assertIn("minimax: 1 of 1 lines (100.0%), 1 added surviving, "
                      "0 removed still gone: EXCLUDED", out.stdout)

    def phase_base_at_head(self) -> None:
        """Point the plan's phase base at HEAD, so a test can add its own base files."""
        head = self.git("rev-parse", "HEAD")
        (self.repo / f"measure/tracks/{TRACK}/plan.md").write_text(
            f"# plan\n\n## Phase 1: Work [phase_base_sha: {head}]\n")
        self.commit(f"plan update (track_id: {TRACK})")

    def test_sql_comment_removed_line_is_not_a_file_header(self) -> None:
        self.write("db/query.sql", "-- header comment\nSELECT 1;\nSELECT 2;\n")
        self.commit("base with sql")
        self.phase_base_at_head()
        (self.repo / "db/query.sql").unlink()
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertEqual(out.stdout.splitlines()[0], "EXCLUDE: --not-family minimax")
        self.assertIn("minimax: 3 of 3 lines (100.0%), 0 added surviving, "
                      "3 removed still gone: EXCLUDED", out.stdout)

    def test_path_with_a_trailing_space_is_read_exactly(self) -> None:
        self.write("src/weird ", "print(1)\nweird line\n")
        self.commit("base with a trailing space")
        self.phase_base_at_head()
        self.write("src/weird ", "print(1)\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 1 of 1 lines (100.0%), 0 added surviving, "
                      "1 removed still gone: EXCLUDED", out.stdout)

    def test_added_line_that_starts_with_two_plus_signs(self) -> None:
        self.write("db/query.sql", "-- header comment\nSELECT 1;\nSELECT 2;\n")
        self.commit("base with sql")
        self.phase_base_at_head()
        self.write("db/query.sql", "++ new marker\nSELECT 1;\nSELECT 2;\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 2 of 2 lines (100.0%), 1 added surviving, "
                      "1 removed still gone: EXCLUDED", out.stdout)

    def test_a_line_added_back_is_not_removed(self) -> None:
        self.write("src/app.py",
                   "print(1)\nshared line long enough to be tracked by blame here\n")
        self.commit("base with the shared line")
        self.phase_base_at_head()
        self.write("src/app.py", "print(1)\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py",
                   "print(1)\nshared line long enough to be tracked by blame here\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 0 of 1 lines (0.0%), 0 added surviving, "
                      "0 removed still gone: allowed", out.stdout)
        self.assertIn("hy: 1 of 1 lines (100.0%), 1 added surviving, "
                      "0 removed still gone: EXCLUDED", out.stdout)

    def test_a_restored_line_does_not_inflate_the_total(self) -> None:
        nine = "".join(f"base line {i} that is here\n" for i in range(1, 10))
        self.write("src/app.py", nine)
        self.commit("base with nine lines")
        self.phase_base_at_head()
        self.write("src/app.py", "")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", nine)
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "standard")
        self.assertIn("minimax: 0 of 9 lines (0.0%)", out.stdout)
        self.assertIn("hy: 9 of 9 lines (100.0%)", out.stdout)

    def test_a_rename_then_delete_counts_the_base_line_once(self) -> None:
        self.write("src/app.py", "print(1)\nminimax line\n")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.git("mv", "src/app.py", "src/renamed.py")
        self.commit(f"green run 102 (track_id: {TRACK})")
        (self.repo / "src/renamed.py").unlink()
        self.commit(f"green run 101 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 1 of 1 lines (100.0%)", out.stdout)
        self.assertIn("hy: 0 of 1 lines (0.0%)", out.stdout)

    def test_untagged_commit_belongs_to_the_track(self) -> None:
        lines = "".join(f"minimax line {i}\n" for i in range(10))
        self.write("src/app.py", f"print(1)\n{lines}")
        self.commit(f"green run 101 (track_id: {TRACK})")
        self.write("src/app.py", f"print(1)\n{lines}hy tagged line\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        self.write("src/app.py",
                   f"print(1)\n{lines}hy tagged line\n"
                   + "".join(f"hy untagged line {i}\n" for i in range(9)))
        self.commit("green run 102 second commit (track_id: no_such_track)")
        out = self.run_script("phase-acceptance", "--lane", "standard")
        self.assertIn("--not-family hy", out.stdout)
        self.assertIn("hy: 10 of 20 lines (50.0%)", out.stdout)

    def test_another_track_commit_stays_out(self) -> None:
        self.write("measure/tracks/other_track_20261220/plan.md", "# other\n")
        self.commit("other plan")
        self.write("src/app.py",
                   "print(1)\n" + "".join(f"other line {i}\n" for i in range(9)))
        self.commit("green run 101 (track_id: other_track_20261220)")
        self.write("src/app.py",
                   "print(1)\n" + "".join(f"other line {i}\n" for i in range(9))
                   + "hy line\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "standard")
        self.assertIn("hy: 1 of 1 lines (100.0%)", out.stdout)
        self.assertNotIn("minimax", out.stdout)

    def test_a_bad_head_exits_two(self) -> None:
        out = self.run_script("phase-acceptance", "--head", "deadbeef")
        self.assertEqual(out.returncode, 2)
        self.assertIn("ERROR", out.stderr)

    def test_a_malformed_diff_is_an_error(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("measure_exclusions_under_test", SCRIPT)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with self.assertRaises(module.DiffError):
            module.parse_diff("diff --git a/x b/x\n--- a/x\n+++ b/x\n"
                              "@@ -1,3 +1,1 @@\n-old\n+new\n")

    def test_two_plan_line_claims_give_both_families_the_lines(self) -> None:
        self.write("src/app.py", "print(1)\nline one\nline two\n")
        sha = self.commit(f"product (track_id: {TRACK})")
        self.plan_line(f"- [x] run 101 and run 102 wrote commit {sha[:8]}.")
        self.commit(f"plan (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 2 of 2 lines (100.0%)", out.stdout)
        self.assertIn("hy: 2 of 2 lines (100.0%)", out.stdout)

    def test_a_plan_line_claim_beats_a_log_mention(self) -> None:
        self.write("src/app.py", "print(1)\nline one\nline two\n")
        sha = self.commit(f"product (track_id: {TRACK})")
        self.plan_line(f"- [x] run 101 wrote commit {sha[:8]}.")
        self.write(f"measure/runs/{TRACK}/jr-green-{sha[:8]}.log",
                   f"run_id: 102\ncommit {sha[:8]}\n")
        self.commit(f"plan and log (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 2 of 2 lines (100.0%)", out.stdout)
        self.assertIn("hy: 0 of 2 lines (0.0%)", out.stdout)

    def test_a_log_only_tie_counts_both_families(self) -> None:
        self.write("src/app.py", "print(1)\nline one\nline two\n")
        sha = self.commit(f"product (track_id: {TRACK})")
        self.write(f"measure/runs/{TRACK}/jr-green-a-{sha[:8]}.log",
                   f"run_id: 101\ncommit {sha[:8]}\n")
        self.write(f"measure/runs/{TRACK}/jr-green-b-{sha[:8]}.log",
                   f"run_id: 102\ncommit {sha[:8]}\n")
        self.commit(f"logs (track_id: {TRACK})")
        out = self.run_script("phase-acceptance", "--lane", "full")
        self.assertIn("minimax: 2 of 2 lines (100.0%)", out.stdout)
        self.assertIn("hy: 2 of 2 lines (100.0%)", out.stdout)

    def test_unshipped_duel_side_does_not_count(self) -> None:
        self.write("src/app.py", "print(5)\n")
        self.commit(f"green run 102 (track_id: {TRACK})")
        db = sqlite3.connect(self.duels)
        db.execute("create table duel (id text, a_run integer, b_run integer, shipped text)")
        db.execute("create table side (duel_id text, side text, run_id integer)")
        db.execute("insert into duel values ('d-1', 101, 102, 'a')")
        db.execute("insert into side values ('d-1','a',101)")
        db.execute("insert into side values ('d-1','b',102)")
        db.commit()
        db.close()
        out = self.run_script("phase-acceptance")
        self.assertNotIn("--not-family hy", out.stdout)


if __name__ == "__main__":
    unittest.main()
