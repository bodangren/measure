"""Tests for measure_exclusions.py: exclusions computed by the rule only."""

from __future__ import annotations

import json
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
            capture_output=True, text=True)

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
