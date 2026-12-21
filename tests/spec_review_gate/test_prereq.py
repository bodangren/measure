"""Tests for measure_prereq.py, the deterministic gate prerequisite check.

Each case builds a temporary git repository with one track, writes gate result
files bound to chosen heads, and runs the script as a process. The script must
print `PREREQ PASS` and exit 0, or print `PREREQ FAIL: ...` and exit 1.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_prereq.py"
TRACK = "demo_track_20261220"


class PrereqTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="prereq_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.git("init", "-q")
        self.git("config", "user.email", "t@example.com")
        self.git("config", "user.name", "t")
        self.write("src/app.py", "print(1)\n")
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan\n")
        self.base = self.commit("base")
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work [phase_base_sha: {self.base}]\n- [x] Task 1.1: x\n")
        self.head1 = self.commit("plan")

    def git(self, *args: str) -> str:
        proc = subprocess.run(["git", "-C", str(self.tmp), *args], capture_output=True, text=True, check=True)
        return proc.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def result(self, role: str, head: str, status: str = "pass", name: str | None = None, phase: str = "Phase 1: Work", **extra: object) -> None:
        payload = {"schema_version": 1, "role": role, "track": TRACK, "phase": phase, "audited_head_sha": head, "status": status,
                   "blocking_findings": [] if status == "pass" else ["F1 [Blocker] x: y"], "nonblocking_findings": []}
        payload.update(extra)
        self.write(f"measure/runs/{TRACK}/{name or role}-{head[:8]}.json", json.dumps(payload))

    def all_reviews(self, head: str) -> None:
        for role in ("review-a", "review-b", "review-c"):
            self.result(role, head)

    def run_prereq(self, *extra: str, target: str = "phase-acceptance", phase: str = "Phase 1") -> tuple[int, str, dict]:
        proc = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(self.tmp), "--track", TRACK, "--phase", phase, "--for", target, *extra],
                              capture_output=True, text=True)
        lines = proc.stdout.strip().splitlines()
        report = json.loads("\n".join(lines[:-1])) if len(lines) > 1 else {}
        return proc.returncode, lines[-1] if lines else "", report

    def test_pass_all_bound_to_head(self) -> None:
        self.all_reviews(self.head1)
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["head"], self.head1)
        self.assertEqual(report["phase_base_sha"], self.base)

    def test_missing_result_file(self) -> None:
        self.result("review-a", self.head1)
        self.result("review-b", self.head1)
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL: review-c: no result file"))
        self.assertIn("Fix: run Review C on HEAD", line)

    def test_sha_mismatch_with_product_diff(self) -> None:
        self.all_reviews(self.head1)
        self.write("src/app.py", "print(2)\n")
        self.commit("product change")
        code, line, report = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("src/app.py", line)
        self.assertEqual(report["checks"][0]["bound"]["kind"], "diff")

    def test_ancestor_with_test_only_diff_passes(self) -> None:
        self.all_reviews(self.head1)
        self.write("tests/test_app.py", "def test_x(): pass\n")
        self.write(f"measure/runs/{TRACK}/note.log", "log\n")
        self.commit("test only")
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["checks"][0]["bound"]["kind"], "ancestor-ok")

    def test_record_commit_binds_by_default_and_fails_when_strict(self) -> None:
        self.all_reviews(self.head1)
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan changed\n\n## Phase 1: Work\n")
        self.write("measure/tracks.md", "registry\n")
        self.commit("record only")
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["checks"][0]["bound"]["kind"], "ancestor-ok")
        code, line, _ = self.run_prereq("--strict-binding")
        self.assertEqual(code, 1)
        self.assertIn("plan.md", line)

    def test_record_and_product_commit_still_fails(self) -> None:
        self.all_reviews(self.head1)
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan changed\n")
        self.write("src/app.py", "print(9)\n")
        self.commit("record and product")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("src/app.py", line)
        self.assertNotIn("plan.md", line.split("Fix:")[0].split("beyond")[-1])

    def test_failing_verdict_on_head(self) -> None:
        self.all_reviews(self.head1)
        self.result("review-a", self.head1, status="fail", name="review-a-r2")
        newer = self.tmp / "measure" / "runs" / TRACK / "review-a-r2-" f"{self.head1[:8]}.json"
        newer.touch()
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("verdict is 'fail'", line)

    def test_missing_role_not_applicable_by_strategy(self) -> None:
        self.result("review-a", self.head1)
        self.write(f"measure/tracks/{TRACK}/test-strategy.md",
                   "| Phase | Review A | Review B | Review C | Adversarial | UX | Phase acceptance |\n|---|---|---|---|---|---|---|\n"
                   "| Phase 1, work | holds | not applicable | not applicable | not applicable | not applicable | holds |\n")
        self.head1 = self.commit("strategy")
        self.result("review-a", self.head1)
        code, line, _ = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))

    def test_adversarial_required_by_strategy(self) -> None:
        self.write(f"measure/tracks/{TRACK}/test-strategy.md",
                   "| Phase | Review A | Review B | Review C | Adversarial | UX | Phase acceptance |\n|---|---|---|---|---|---|---|\n"
                   "| Phase 1, work | holds | holds | holds | holds | not applicable | holds |\n")
        head = self.commit("strategy")
        self.all_reviews(head)
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("adversarial-testing: no result file", line)

    def test_result_of_another_phase_is_ignored(self) -> None:
        self.result("review-a", self.head1, phase="Phase 2: Other")
        self.result("review-b", self.head1)
        self.result("review-c", self.head1)
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("review-a: no result file", line)

    def test_unbound_result_has_no_head(self) -> None:
        self.all_reviews(self.head1)
        path = self.tmp / "measure" / "runs" / TRACK / f"review-c-{self.head1[:8]}.json"
        payload = json.loads(path.read_text())
        del payload["audited_head_sha"]
        path.write_text(json.dumps(payload))
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("audited_head_sha is missing", line)

    def test_unresolvable_phase_base_override_is_ignored(self) -> None:
        self.all_reviews(self.head1)
        code, line, _ = self.run_prereq("--phase-base", "0" * 40)
        self.assertEqual(code, 0)  # an unresolvable override is ignored, the plan heading wins
        self.assertEqual(line, "PREREQ PASS")

    def test_review_b_target_reports_head_only(self) -> None:
        code, line, report = self.run_prereq(target="review-b")
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["role_base_sha"], self.head1)

    def test_final_acceptance(self) -> None:
        self.result("phase-acceptance", self.head1)
        code, line, _ = self.run_prereq(target="final-acceptance", phase="")
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.write(f"measure/runs/{TRACK}/x.log", "x\n")
        self.write("src/app.py", "print(3)\n")
        self.commit("product")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="")
        self.assertEqual(code, 0, "a later product commit outside the track paths is covered")
        self.write(f"measure/tracks/{TRACK}/spec.md", "spec\n")
        self.commit("spec changed")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="")
        self.assertEqual(code, 1)
        self.assertIn("spec.md", line)

    def duel_side_b(self, role: str, status: str, newer: bool = True) -> None:
        """A duel side b result file `ROLE-duel-SHORTHEAD.json`, newer or older than the primary file."""
        self.result(role, self.head1, status, name=f"{role}-duel")
        side_b = self.tmp / "measure" / "runs" / TRACK / f"{role}-duel-{self.head1[:8]}.json"
        primary = self.tmp / "measure" / "runs" / TRACK / f"{role}-{self.head1[:8]}.json"
        os.utime(side_b, (200, 200) if newer else (50, 50))
        if primary.exists():
            os.utime(primary, (100, 100))

    def test_adversarial_target_requires_no_results(self) -> None:
        # The adversarial pass starts with the reviews on the Green HEAD, so it
        # needs no prerequisite result of its own.
        code, line, report = self.run_prereq(target="adversarial")
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["checks"], [])

    def test_duel_side_b_pass_does_not_mask_a_failed_side_a(self) -> None:
        for role in ("review-a", "review-b", "review-c"):
            with self.subTest(role=role):
                self.all_reviews(self.head1)
                self.result(role, self.head1, "fail")
                self.duel_side_b(role, "pass")
                code, line, report = self.run_prereq(target="phase-acceptance")
                self.assertEqual(code, 1, line)
                self.assertTrue(line.startswith("PREREQ FAIL:"), line)
                check = next(c for c in report["checks"] if c["role"] == role)
                self.assertNotIn("-duel-", str(check["file"]))

    def test_duel_side_b_pass_does_not_replace_a_missing_side_a(self) -> None:
        self.all_reviews(self.head1)
        (self.tmp / "measure" / "runs" / TRACK / f"review-a-{self.head1[:8]}.json").unlink()
        self.duel_side_b("review-a", "pass")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith("PREREQ FAIL: review-a: no result file"), line)

    def test_duel_side_b_fail_does_not_override_a_passing_side_a(self) -> None:
        for role in ("review-a", "review-b", "review-c"):
            with self.subTest(role=role):
                self.all_reviews(self.head1)
                self.duel_side_b(role, "fail")
                code, line, report = self.run_prereq()
                self.assertEqual((code, line), (0, "PREREQ PASS"))
                check = next(c for c in report["checks"] if c["role"] == role)
                self.assertNotIn("-duel-", str(check["file"]))

    def test_missing_plan_exits_2(self) -> None:
        proc = subprocess.run([sys.executable, str(SCRIPT), "--repo", str(self.tmp), "--track", "nope", "--phase", "Phase 1"], capture_output=True, text=True)
        self.assertEqual(proc.returncode, 2)
        self.assertTrue(proc.stdout.startswith("PREREQ FAIL:"))


if __name__ == "__main__":
    unittest.main()
