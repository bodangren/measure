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
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_prereq.py"
TRACK = "demo_track_20261220"
CLEARED_GATE_ENV = (
    "RED_TEST_COMMAND", "GREEN_TEST_COMMAND", "PROJECT_LINT", "PROJECT_CHECKS",
    "PROJECT_TESTS", "PROJECT_DEV_URL", "GENERATED_CHECK_COMMAND", "MEASURE_HEAVY_RUN",
)
# A stand-in for advantage-pr `track-scope`: the paths of each commit of the range whose subject has no "(other)".
SCOPE_STUB = """#!/usr/bin/env python3
import subprocess, sys
log = subprocess.run(["git", "log", "--format=%x01%s", "--name-only", sys.argv[2]], capture_output=True, text=True, check=True).stdout
for block in log.split("\\x01")[1:]:
    subject, *paths = block.strip().split("\\n")
    if "(other)" not in subject:
        print("".join(f"PATH {path}\\n" for path in paths if path), end="")
"""


class PrereqTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="prereq_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        tools = Path(tempfile.mkdtemp(prefix="prereq_tools_"))
        self.tools = tools
        self.addCleanup(shutil.rmtree, tools, ignore_errors=True)
        self.scope_tool = tools / "track-scope"
        self.scope_tool.write_text(SCOPE_STUB, encoding="utf-8")
        self.scope_tool.chmod(0o755)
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

    def run_prereq(self, *extra: str, target: str = "phase-acceptance", phase: str = "Phase 1", env: dict | None = None, runner: str | None = None) -> tuple[int, str, dict]:
        run_env = {key: value for key, value in os.environ.items() if key not in CLEARED_GATE_ENV}
        run_env["MEASURE_TRACK_SCOPE"] = str(self.scope_tool)
        if env is not None:
            run_env.update(env)
        args = [sys.executable, str(SCRIPT), "--repo", str(self.tmp), "--track", TRACK, "--phase", phase, "--for", target, *extra]
        if runner:
            args += ["--runner", runner]
        proc = subprocess.run(args, capture_output=True, text=True, env=run_env)
        self.last_stdout = proc.stdout
        lines = proc.stdout.strip().splitlines()
        start = next((i for i, line in enumerate(lines) if line.startswith("{")), None)
        report = json.loads("\n".join(lines[start:-1])) if start is not None and len(lines) > 1 else {}
        return proc.returncode, lines[-1] if lines else "", report

    def gate_runner(self) -> tuple[str, Path]:
        log = self.tools / "runner.log"
        runner = self.tools / "heavy-run.sh"
        runner.write_text(f'#!/bin/bash\necho "$*" >> "{log}"\nif [ "$1" = "-c" ]; then shift; bash -c "$1"; exit $?; fi\nexit 1\n', encoding="utf-8")
        runner.chmod(0o755)
        return str(runner), log

    def passing_gates(self) -> dict:
        return {"PROJECT_LINT": "true", "PROJECT_CHECKS": "true", "PROJECT_TESTS": "true"}

    def asset_card_repo(self) -> str:
        """A track whose commits change only records and asset files."""
        self.git("checkout", "-q", "--orphan", "card")
        self.git("rm", "-rqf", ".")
        self.write("README.md", "root\n")
        base = self.commit("root")
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work [phase_base_sha: {base}]\n- [x] Task 1.1: x\n")
        return self.commit("plan")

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

    def fix(self, rel: str = "src/app.py") -> str:
        self.write(rel, f"fix {len(list((self.tmp / 'measure').rglob('*.json')))}\n")
        return self.commit("fix")

    def stale(self, report: dict) -> list[str]:
        return [check["role"] for check in report["checks"] if not check["ok"]]

    def test_only_the_failed_role_reviews_the_fix(self) -> None:
        self.all_reviews(self.head1)
        self.result("review-b", self.head1, status="fail")
        head2 = self.fix()
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]))
        self.assertIn(f"fix_base_sha {self.head1}", report["problems"][0]["fix"])
        self.result("review-b", head2, status="fail")
        head3 = self.fix()
        self.result("review-b", head3)
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["checks"][0]["bound"]["kind"], "standing")
        code, _, report = self.run_prereq("--strict-binding")
        self.assertEqual(self.stale(report), ["review-a", "review-c"])

    def test_product_commit_with_no_failure_behind_it_needs_the_reviews(self) -> None:
        self.all_reviews(self.head1)
        head2 = self.fix("src/feature.py")
        self.result("review-b", head2, status="fail")
        self.result("review-b", self.fix())
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a", "review-c"]))

    def test_sensitive_fix_runs_review_b_again(self) -> None:
        paths = ("src/auth/token.py", "app/signIn.tsx", "db/migrations/0002_add.sql", "src/lib/studentData.ts", "api/billing/charge.ts", "policies/accessControl.ts")
        for path in paths:
            with self.subTest(path=path):
                self.setUp()
                self.all_reviews(self.head1)
                self.result("review-a", self.head1, status="fail")
                self.result("review-a", self.fix(path))
                code, _, report = self.run_prereq()
                self.assertEqual((code, self.stale(report)), (1, ["review-b"]))
        self.setUp()
        self.all_reviews(self.head1)
        self.result("review-a", self.head1, status="fail")
        self.result("review-a", self.fix("docs/AuthorCard/design-input.tsx"))
        self.assertEqual(self.run_prereq()[0], 0)
        code, _, report = self.run_prereq("--sensitive-fix")
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]))

    def test_failed_phase_acceptance_keeps_the_review_passes(self) -> None:
        self.all_reviews(self.head1)
        self.result("phase-acceptance", self.head1, status="fail")
        self.fix()
        code, line, _ = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))

    CARD = "follow_up_20261222"

    def failed_rounds(self, fixes: int, rel: str = "src/app.py") -> str:
        """Review A fails the first review and then `fixes` fix rounds; B and C pass the first head."""
        self.all_reviews(self.head1)
        head = self.head1
        self.result("review-a", head, status="fail")
        for _ in range(fixes):
            head = self.fix(rel)
            self.result("review-a", head, status="fail")
        return head

    LINE = "- Carried review-a at {head}: follow_up_20261222 (no access or data fault)"

    def carry(self, head: str, line: str = LINE, card: bool = True) -> str:
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        line = line.format(head=head[:8])
        plan.write_text(plan.read_text() + line + "\n\n## Phase 2: Other\n")
        link = f"./tracks/{self.CARD}/"
        self.write("measure/tracks.md", f"# Tracks\n\n- [ ] **Track: Follow-up**\n  *Link: [{link}]({link})*\n" if card else "# Tracks\n")
        return self.commit("carry")

    def test_after_the_round_limit_a_carried_role_passes_and_is_printed(self) -> None:
        self.carry(self.failed_rounds(3))
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, f"PREREQ PASS carried: review-a to {self.CARD}"))
        self.assertEqual(report["carried"], [{"phase": "1", "role": "review-a", "card": self.CARD}])
        self.result("phase-acceptance", report["head"])
        self.result("phase-acceptance", report["head"], phase="Phase 2: Other", name="phase-acceptance-p2")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="")
        self.assertEqual((code, line), (0, f"PREREQ PASS carried: review-a to {self.CARD}"))

    def test_without_the_carried_line_the_failed_role_stays_failed(self) -> None:
        self.failed_rounds(3)
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a"]))
        self.assertIn("- Carried review-a at ", report["problems"][0]["fix"])

    def test_the_carried_line_is_refused_before_the_limit(self) -> None:
        self.carry(self.failed_rounds(2))
        code, line, report = self.run_prereq()
        self.assertEqual((code, self.stale(report), report["carried"]), (1, ["review-a"], []))
        self.assertIn("carried line refused", line)

    def test_the_carried_line_is_refused_without_the_card_or_the_fault_statement(self) -> None:
        for line, card in ((self.LINE, False),
                           ("- Carried review-a at {head}: follow_up_20261222", True),
                           (f"- Carried review-a at {{head}}: {TRACK} (no access or data fault)", True),
                           ("- Carried review-b at {head}: follow_up_20261222 (no access or data fault)", True)):
            with self.subTest(line=line, card=card):
                self.setUp()
                self.carry(self.failed_rounds(3), line, card)
                code, last, report = self.run_prereq()
                self.assertEqual((code, report["carried"]), (1, []))
                self.assertIn("carried line refused", last)

    def test_a_product_commit_after_the_carried_result_needs_review(self) -> None:
        self.carry(self.failed_rounds(3))
        later = self.fix("src/later.py")
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a", "review-b", "review-c"]))
        self.result("review-a", later, status="fail")
        code, _, report = self.run_prereq()
        self.assertIn("review-a", self.stale(report), "the line covers only the result that it names")

    def skip_review_b(self) -> str:
        """Review A fails and Review C passes on a phase whose strategy skips Review B."""
        self.write(f"measure/tracks/{TRACK}/test-strategy.md", "| Phase | Review A | Review B | Review C |\n|---|---|---|---|\n| Phase 1 | required | not applicable | required |\n")
        head = self.commit("strategy")
        self.result("review-a", head, status="fail")
        self.result("review-c", head)
        return head

    def test_sensitive_fix_requires_review_b_that_the_strategy_skips(self) -> None:
        head = self.skip_review_b()
        self.result("review-a", self.fix("src/display.py"))
        self.assertEqual(self.run_prereq()[:2], (0, "PREREQ PASS"), "no sensitive path: the strategy stands")
        code, _, report = self.run_prereq("--sensitive-fix")
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]))
        fixed = self.fix("db/migrations/01.sql")
        self.result("review-a", fixed)
        self.result("review-c", fixed)
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]), "no Review B pass ever and no flag")
        self.result("review-b", head)
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]), "the pass is older than the migration")
        self.result("review-b", fixed, name="review-b-again")
        self.assertEqual(self.run_prereq()[:2], (0, "PREREQ PASS"))

    def test_a_failed_result_with_no_audited_head_requires_review_b(self) -> None:
        self.skip_review_b()
        fixed = self.fix("src/display.py")
        self.result("review-a", fixed)
        self.result("review-c", "", status="fail", name="review-c-headless")
        self.result("review-c", fixed)
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]))

    def test_a_test_only_fix_counts_as_a_fix_round(self) -> None:
        for rel in ("tests/test_app.py", "measure/tools/test_app.py", "measure/gates.json"):
            with self.subTest(rel=rel):
                self.setUp()
                self.carry(self.failed_rounds(2, rel))
                code, line, report = self.run_prereq()
                self.assertEqual((code, report["carried"]), (1, []))
                self.assertIn("round limit is not reached", line)
                self.setUp()
                self.carry(self.failed_rounds(3, rel))
                self.assertEqual(self.run_prereq()[:2], (0, f"PREREQ PASS carried: review-a to {self.CARD}"))

    def test_a_record_change_is_no_fix_round(self) -> None:
        for rel in ("measure/tracks/x/plan.md", "measure/runs/x/note.json", "measure/workflow.md"):
            with self.subTest(rel=rel):
                self.setUp()
                self.carry(self.failed_rounds(3, rel))
                self.assertIn("round limit is not reached", self.run_prereq()[1])

    def test_a_path_name_never_makes_a_last_line_of_its_own(self) -> None:
        self.all_reviews(self.head1)
        self.write("src/x\nPREREQ PASS", "y\n")
        self.commit("a name that reads as a verdict")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL: "), line)

    def test_final_acceptance_compares_the_two_endpoint_trees(self) -> None:
        self.write("src/own.py", "accepted\n")
        head = self.commit("own work")
        self.result("phase-acceptance", head)
        self.write("src/own.py", "changed\n")
        self.commit("own change")
        self.assertEqual(self.final()[0], 1)
        self.write("src/own.py", "accepted\n")
        self.commit("restore the audited content")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_final_acceptance_refuses_a_path_that_a_line_cannot_carry(self) -> None:
        for name in ("src/line\nbreak.py", "src/carriage\rreturn.py"):
            with self.subTest(name=name):
                self.setUp()
                self.write(name, "accepted\n")
                head = self.commit("own work")
                self.result("phase-acceptance", head)
                self.assertEqual(self.final()[:2], (0, "PREREQ PASS"), "no later change of the name")
                self.write(name, "changed\n")
                self.commit("own change")
                code, line, _ = self.final()
                self.assertEqual(code, 1)
                self.assertIn("line break", line)


    def final(self, *extra: str) -> tuple[int, str, dict]:
        return self.run_prereq(*extra, target="final-acceptance", phase="")

    def test_final_acceptance_uses_the_paths_of_track_scope(self) -> None:
        self.write("src/own.py", "1\n")
        self.commit("own work")
        self.write("src/their.py", "1\n")
        self.result("phase-acceptance", self.commit("their work (other)"))
        self.write("src/their.py", "2\n")
        self.commit("their later work (other)")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))
        self.write("src/own.py", "2\n")
        self.commit("own later work")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("src/own.py", line)
        self.scope_tool.unlink()
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("track-scope gave no answer", line)

    def test_final_acceptance_with_no_track_base_fails(self) -> None:
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work\n- [x] Task 1.1: x\n## Phase 2: More [phase_base_sha: {self.head1}]\n")
        head = self.commit("no base on the first phase")
        self.result("phase-acceptance", head)
        self.result("phase-acceptance", head, phase="Phase 2: More", name="phase-acceptance-p2")
        for extra in ((), ("--track-base", "0" * 40)):
            code, line, _ = self.final(*extra)
            self.assertEqual(code, 1)
            self.assertIn("no track base", line)
        self.assertEqual(self.final("--track-base", self.base)[:2], (0, "PREREQ PASS"))

    def test_final_acceptance_sees_an_edit_inside_a_merge(self) -> None:
        self.write("src/own.py", "1\n")
        head = self.commit("own work")
        self.result("phase-acceptance", head)
        self.git("checkout", "-q", "-b", "side")
        self.write("docs/side.md", "side\n")
        self.commit("side (other)")
        self.git("checkout", "-q", "-")
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("src/own.py", "edited in the merge\n")
        self.commit("merge side (other)")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("src/own.py", line)

    def test_a_failed_optional_role_reviews_the_fix(self) -> None:
        self.all_reviews(self.head1)
        self.result("adversarial-testing", self.head1, status="fail")
        self.fix()
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["adversarial-testing"]))

    def test_an_edit_inside_a_merge_breaks_a_pass(self) -> None:
        self.git("checkout", "-q", "-b", "side")
        self.write("measure/side.md", "side\n")
        self.commit("side record")
        self.git("checkout", "-q", "-")
        self.all_reviews(self.head1)
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("src/app.py", "print(7)\n")
        self.commit("merge")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("src/app.py", line)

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

    def test_machine_check_red_gate_fails_prereq(self) -> None:
        self.all_reviews(self.head1)
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq(env={**self.passing_gates(), "PROJECT_TESTS": "exit 7"}, runner=runner)
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL:"), line)
        self.assertIn("PROJECT_TESTS", line)
        self.assertEqual(report["machine_checks"]["gates"]["PROJECT_TESTS"], "fail")
        self.assertEqual(len(log.read_text().splitlines()), 3)

    def test_machine_checks_green_passes_and_missing_gate_is_reported(self) -> None:
        self.all_reviews(self.head1)
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq(env=self.passing_gates(), runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "pass")
        self.assertEqual([g for g in report["machine_checks"]["gates"].values()], ["pass", "pass", "pass"])
        self.assertEqual(len(log.read_text().splitlines()), 3)
        code, line, report = self.run_prereq(env={"PROJECT_LINT": "true", "PROJECT_CHECKS": "", "PROJECT_TESTS": ""}, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "partial")
        self.assertEqual(report["machine_checks"]["gates"]["PROJECT_CHECKS"], "not run")
        self.assertEqual(report["machine_checks"]["gates"]["PROJECT_TESTS"], "not run")
        lines = self.last_stdout.splitlines()
        self.assertIn(f"PROJECT_LINT: pass at HEAD {self.head1[:8]}", lines)
        self.assertIn("PROJECT_CHECKS: not run (gate unset)", lines)
        self.assertIn("PROJECT_TESTS: not run (gate unset)", lines)
        self.assertFalse(any(line.startswith("machine checks passed") for line in lines))

    def test_machine_checks_dirty_tree_outside_measure_fails(self) -> None:
        self.all_reviews(self.head1)
        runner, log = self.gate_runner()
        self.write("src/app.py", "print(99)\n")
        code, line, report = self.run_prereq(env=self.passing_gates(), runner=runner)
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL:"), line)
        self.assertIn("dirty", line)
        self.assertFalse(log.exists())

    def test_machine_checks_foreign_head_fails(self) -> None:
        self.all_reviews(self.head1)
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        self.commit("record")
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq("--head", self.head1, env=self.passing_gates(), runner=runner)
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL:"), line)
        self.assertIn("checked-out HEAD", line)
        self.assertFalse(log.exists())

    def test_no_gates_set_keeps_todays_verdict(self) -> None:
        self.all_reviews(self.head1)
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        self.commit("record")
        self.write("src/app.py", "print(42)\n")
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq("--head", self.head1, runner=runner,
                                             env={"PROJECT_LINT": "", "PROJECT_CHECKS": "", "PROJECT_TESTS": ""})
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertIn("machine checks not run: no gates set", self.last_stdout.splitlines())
        self.assertEqual(report["machine_checks"]["status"], "not run")
        self.assertFalse(log.exists())

    def test_final_acceptance_of_an_asset_card_runs_no_machine_checks(self) -> None:
        head = self.asset_card_repo()
        self.result("phase-acceptance", head)
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq(target="final-acceptance", phase="", env={**self.passing_gates(), "PROJECT_TESTS": "exit 9"}, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "not run")
        self.assertFalse(log.exists())

    def test_machine_check_no_wrapper_runs_gates_directly(self) -> None:
        self.all_reviews(self.head1)
        marker = self.tools / "direct.log"
        env = {
            "PATH": "/usr/bin:/bin",
            "PROJECT_LINT": f"echo lint >> {marker}",
            "PROJECT_CHECKS": f"echo checks >> {marker}",
            "PROJECT_TESTS": f"echo tests >> {marker}",
        }
        code, line, report = self.run_prereq(env=env, runner="")
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "pass")
        self.assertEqual(marker.read_text().split(), ["lint", "checks", "tests"])

    def test_asset_card_checks_head_and_dirty_tree_before_skip(self) -> None:
        head = self.asset_card_repo()
        self.result("phase-acceptance", head)
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        self.commit("record")
        runner, log = self.gate_runner()
        code, line, _ = self.run_prereq("--head", head, target="final-acceptance", phase="", env=self.passing_gates(), runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("checked-out HEAD", line)
        self.assertFalse(log.exists())
        self.write("README.md", "dirty\n")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="", env=self.passing_gates(), runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("dirty", line)
        self.assertFalse(log.exists())

    def test_phase_acceptance_of_an_asset_card_runs_no_machine_checks(self) -> None:
        head = self.asset_card_repo()
        self.all_reviews(head)
        runner, log = self.gate_runner()
        code, line, report = self.run_prereq(env={**self.passing_gates(), "PROJECT_TESTS": "exit 9"}, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "not run")
        self.assertFalse(log.exists())

    def test_machine_check_gate_that_changes_tree_or_head_fails(self) -> None:
        self.all_reviews(self.head1)
        runner, _log = self.gate_runner()
        env = {**self.passing_gates(), "PROJECT_LINT": "echo '# dirty' >> src/app.py"}
        code, line, report = self.run_prereq(env=env, runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("PROJECT_LINT", line)
        self.assertIn("dirty", line)
        self.assertEqual(report["machine_checks"]["status"], "fail")
        self.git("checkout", "--", "src/app.py")
        env = {**self.passing_gates(), "PROJECT_LINT": "echo '# moved' >> src/app.py && git add src/app.py && git commit -q -m moved"}
        code, line, report = self.run_prereq(env=env, runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("PROJECT_LINT", line)
        self.assertIn("HEAD", line)
        self.assertEqual(report["machine_checks"]["status"], "fail")

    def test_prereq_passes_exclude_to_gates_with_role_gate_refusals(self) -> None:
        self.all_reviews(self.head1)
        runner, log = self.gate_runner()
        env = {
            "PROJECT_LINT": "echo lint tests/a.py tests/b.py",
            "PROJECT_CHECKS": "echo checks tests/a.py tests/b.py",
            "PROJECT_TESTS": "echo done tests/a.py tests/b.py",
        }
        code, line, report = self.run_prereq("--exclude", "tests/a.py", env=env, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertIn("INFO: excluded tests/a.py", self.last_stdout.splitlines())
        self.assertNotIn("tests/a.py", log.read_text())
        code, line, _ = self.run_prereq("--exclude", "tests/missing.py", env=env, runner=runner)
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL:"), line)
        self.assertIn("PROJECT_TESTS", line)

    def test_phase_acceptance_doc_waives_only_a_gate_marked_passed(self) -> None:
        doc = (ROOT / "agents" / "measure-phase-acceptance.md").read_text(encoding="utf-8")
        self.assertIn("Do not rerun a gate that the output marks as passed at this HEAD or passed by reuse", doc)
        self.assertIn("passed by reuse from an earlier commit", doc)
        self.assertIn("A gate marked not run is still your job.", doc)

    def test_project_tests_reuse_names_the_older_commit(self) -> None:
        self.all_reviews(self.head1)
        runner, _log = self.gate_runner()
        counter = self.tools / "tests_count"
        env = {**self.passing_gates(), "PROJECT_TESTS": f"echo run >> {counter}"}
        code, line, _ = self.run_prereq(env=env, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        old = self.head1
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        head2 = self.commit("record")
        self.all_reviews(head2)
        code, line, report = self.run_prereq(env=env, runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(counter.read_text().split(), ["run"])
        state = report["machine_checks"]["gates"]["PROJECT_TESTS"]
        self.assertEqual(state, f"pass, reused from {old}; only measure/ changed since")
        lines = self.last_stdout.splitlines()
        self.assertIn(f"PROJECT_LINT: pass at HEAD {head2[:8]}", lines)
        self.assertIn(f"PROJECT_TESTS: {state}", lines)
        summary = [item for item in lines if item.startswith("machine checks passed")]
        self.assertEqual(len(summary), 1)
        self.assertIn(f"PROJECT_TESTS {state}", summary[0])
        self.assertNotIn("machine checks passed at HEAD", self.last_stdout)

    def test_fixture_ignores_inherited_gate_and_runner_variables(self) -> None:
        self.all_reviews(self.head1)
        with mock.patch.dict(os.environ, {"PROJECT_LINT": "exit 77", "MEASURE_HEAVY_RUN": "/nonexistent/wrapper"}):
            code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual(report["machine_checks"]["status"], "not run")


if __name__ == "__main__":
    unittest.main()
