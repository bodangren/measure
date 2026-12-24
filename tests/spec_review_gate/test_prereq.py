"""Tests for measure_prereq.py, the deterministic gate prerequisite check.

Each case builds a temporary git repository with one track, writes gate result
files bound to chosen heads, and runs the script as a process. The script must
print `PREREQ PASS` and exit 0, or print `PREREQ FAIL: ...` and exit 1.
"""

from __future__ import annotations

import hashlib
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
        self.write("README.md", "root\n")
        self.base = self.commit("root")
        self.write("src/app.py", "print(1)\n")
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan\n")
        self.write(f"measure/tracks/{TRACK}/metadata.json", '{"lane": "full"}')
        self.commit("work")
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work [phase_base_sha: {self.base}]\n- [x] Task 1.1: x\n")
        self.head1 = self.commit("plan")

    def git(self, *args: str) -> str:
        proc = subprocess.run(["git", "-C", str(self.tmp), *args], capture_output=True, text=True, check=True)
        return proc.stdout.strip()

    def write(self, rel: str, text: str) -> None:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def write_bytes(self, rel: str, data: bytes) -> None:
        path = self.tmp / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)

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
        for role in ("review-a", "review-b", "review-c", "adversarial-testing"):
            self.result(role, head)

    def run_prereq(self, *extra: str, target: str = "phase-acceptance", phase: str = "Phase 1", env: dict | None = None, runner: str | None = None) -> tuple[int, str, dict]:
        run_env = {key: value for key, value in os.environ.items() if key not in CLEARED_GATE_ENV}
        run_env["MEASURE_TRACK_SCOPE"] = str(self.scope_tool)
        run_env["MEASURE_LANE_STATE"] = str(self.tools / "lanes.json")
        if env is not None:
            run_env.update(env)
        args = [sys.executable, str(SCRIPT), "--repo", str(self.tmp), "--track", TRACK, "--phase", phase, "--for", target, *extra]
        if runner:
            args += ["--runner", runner]
        proc = subprocess.run(args, capture_output=True, text=True, env=run_env)
        self.last_stdout = proc.stdout
        self.last_stderr = proc.stderr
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
        self.assertEqual(self.stale(report), ["review-a", "review-c", "adversarial-testing"])

    def test_product_commit_with_no_failure_behind_it_needs_the_reviews(self) -> None:
        self.all_reviews(self.head1)
        head2 = self.fix("src/feature.py")
        self.result("review-b", head2, status="fail")
        self.result("review-b", self.fix())
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a", "review-c", "adversarial-testing"]))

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
        """Review A fails the first review and then `fixes` later rounds; B and C pass the first head."""
        self.all_reviews(self.head1)
        head = self.head1
        self.result("review-a", head, status="fail")
        for _ in range(fixes):
            head = self.fix(rel)
            self.result("review-a", head, status="fail")
        return head

    LINE = "- Carried review-a at {head}: follow_up_20261222 (no access, data, or user-step fault)"

    def carry(self, head: str, line: str = LINE, card: bool = True) -> str:
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        line = line.format(head=head[:8])
        plan.write_text(plan.read_text() + line + "\n\n## Phase 2: Other\n")
        link = f"./tracks/{self.CARD}/"
        self.write("measure/tracks.md", f"# Tracks\n\n- [ ] **Track: Follow-up**\n  *Link: [{link}]({link})*\n" if card else "# Tracks\n")
        return self.commit("carry")

    def test_after_the_round_limit_a_carried_role_passes_and_is_printed(self) -> None:
        self.carry(self.failed_rounds(1))
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, f"PREREQ PASS carried: review-a to {self.CARD}"))
        self.assertEqual(report["carried"], [{"phase": "1", "role": "review-a", "card": self.CARD}])
        self.result("phase-acceptance", report["head"])
        self.result("phase-acceptance", report["head"], phase="Phase 2: Other", name="phase-acceptance-p2")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="")
        self.assertEqual((code, line), (0, f"PREREQ PASS carried: review-a to {self.CARD}"))

    def test_without_the_carried_line_the_failed_role_stays_failed(self) -> None:
        self.failed_rounds(1)
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a"]))
        self.assertIn("- Carried review-a at ", report["problems"][0]["fix"])

    def test_the_carried_line_is_refused_before_the_limit(self) -> None:
        self.carry(self.failed_rounds(0))
        code, line, report = self.run_prereq()
        self.assertEqual((code, self.stale(report), report["carried"]), (1, ["review-a"], []))
        self.assertIn("carried line refused", line)

    def test_the_carried_line_is_refused_without_the_card_or_the_fault_statement(self) -> None:
        for line, card in ((self.LINE, False),
                           ("- Carried review-a at {head}: follow_up_20261222", True),
                           ("- Carried review-a at {head}: follow_up_20261222 (no access or data fault)", True),
                           (f"- Carried review-a at {{head}}: {TRACK} (no access, data, or user-step fault)", True),
                           ("- Carried review-b at {head}: follow_up_20261222 (no access, data, or user-step fault)", True)):
            with self.subTest(line=line, card=card):
                self.setUp()
                head = self.failed_rounds(1)
                with mock.patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2027-01-05T12:00:00Z"}):
                    self.carry(head, line, card)
                code, last, report = self.run_prereq()
                self.assertEqual((code, report["carried"]), (1, []))
                self.assertIn("carried line refused", last)

    def test_a_product_commit_after_the_carried_result_needs_review(self) -> None:
        self.carry(self.failed_rounds(1))
        later = self.fix("src/later.py")
        code, _, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-a", "review-b", "review-c", "adversarial-testing"]))
        self.result("review-a", later, status="fail")
        code, _, report = self.run_prereq()
        self.assertIn("review-a", self.stale(report), "the line covers only the result that it names")

    def skip_review_b(self) -> str:
        """Review A fails and Review C passes on a phase whose strategy skips Review B."""
        self.write(f"measure/tracks/{TRACK}/test-strategy.md", "| Phase | Review A | Review B | Review C | Adversarial |\n|---|---|---|---|---|\n| Phase 1 | required | not applicable | required | n/a |\n")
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

    def test_a_test_only_fix_counts_as_a_second_round(self) -> None:
        for rel in ("tests/test_app.py", "measure/tools/test_app.py", "measure/gates.json"):
            with self.subTest(rel=rel):
                self.setUp()
                self.carry(self.failed_rounds(1, rel))
                self.assertEqual(self.run_prereq()[:2], (0, f"PREREQ PASS carried: review-a to {self.CARD}"))

    def test_a_record_change_is_no_second_round(self) -> None:
        for rel in ("measure/tracks/x/plan.md", "measure/runs/x/note.json", "measure/workflow.md"):
            with self.subTest(rel=rel):
                self.setUp()
                self.carry(self.failed_rounds(1, rel))
                self.assertIn("round limit is not reached", self.run_prereq()[1])

    TOOL_DOC = "measure/tools/verify.md"

    def executable_doc(self) -> None:
        """A document under measure/ with the executable mode: card-type calls it code."""
        self.write(self.TOOL_DOC, "#!/bin/sh\nexit 0\n")
        (self.tmp / self.TOOL_DOC).chmod(0o755)

    def test_a_changed_executable_document_under_measure_breaks_a_pass(self) -> None:
        self.executable_doc()
        self.all_reviews(self.commit("tool"))
        self.fix(self.TOOL_DOC)
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1, line)
        self.assertIn(self.TOOL_DOC, line)

    def test_a_fix_of_an_executable_document_counts_as_a_round(self) -> None:
        self.executable_doc()
        self.head1 = self.commit("tool")
        self.carry(self.failed_rounds(1, self.TOOL_DOC))
        self.assertEqual(self.run_prereq()[:2], (0, f"PREREQ PASS carried: review-a to {self.CARD}"))

    def test_an_uncommitted_change_of_a_special_file_under_measure_is_a_dirty_tree(self) -> None:
        link = "measure/tools/current.md"

        def relink() -> None:
            (self.tmp / link).unlink()
            (self.tmp / link).symlink_to("other.md")

        def hidden() -> None:
            self.git("update-index", "--skip-worktree", self.TOOL_DOC)
            self.write(self.TOOL_DOC, "#!/bin/sh\nexit 1\n")

        changes = {
            "edited executable": lambda: self.write(self.TOOL_DOC, "#!/bin/sh\nexit 1\n"),
            "staged executable": lambda: (self.write(self.TOOL_DOC, "#!/bin/sh\nexit 1\n"), self.git("add", self.TOOL_DOC)),
            "removed executable bit": lambda: (self.tmp / self.TOOL_DOC).chmod(0o644),
            "deleted executable": lambda: (self.tmp / self.TOOL_DOC).unlink(),
            "changed link": relink,
            "hidden executable": hidden,
        }
        for name, change in changes.items():
            with self.subTest(name):
                self.setUp()
                self.executable_doc()
                (self.tmp / link).symlink_to("verify.md")
                self.all_reviews(self.commit("tool"))
                runner, log = self.gate_runner()
                change()
                code, line, _ = self.run_prereq(env=self.passing_gates(), runner=runner)
                self.assertEqual(code, 1, line)
                self.assertIn("dirty", line)
                self.assertFalse(log.exists())

    def test_only_the_original_executable_close_result_is_clean(self) -> None:
        self.all_reviews(self.head1)
        self.result("phase-acceptance", self.head1, status="fail", criteria_all_pass=True,
                    machine_check_only={"checks": ["PROJECT_TESTS"], "files": ["src/app.py"]},
                    blocking_findings=["F1 [Blocker] phase-acceptance: PROJECT_TESTS fails. Rationale: red gate"])
        self.write("src/app.py", "print(2)\n")
        head = self.commit("repair")
        code, line, report = self.run_prereq("--close-on-green", env=self.passing_gates())
        self.assertEqual(code, 0, line)
        rel = report["closed_on_green"]
        result = self.tmp / rel
        data = result.read_bytes()
        result.chmod(0o755)
        self.assertEqual(self.git("status", "--porcelain", "-uall"), "?? " + rel)
        self.assertEqual(self.git("rev-parse", "HEAD"), head)
        code, line, _ = self.run_prereq(env=self.passing_gates())
        self.assertEqual(code, 0, line)
        self.assertIn("closed on green", line)
        common = self.tmp / self.git("rev-parse", "--git-common-dir")
        digest = hashlib.sha256(data).hexdigest().encode()
        with self.subTest(case="path and digest"):
            records = (p.read_bytes() for p in common.rglob("*") if p.is_file())
            self.assertTrue(any(rel.encode() in record and digest in record for record in records))

        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_interphase_checks as checks
        for name in ("run.sh", "phase-acceptance-close-12345678.json"):
            with self.subTest(copy=name):
                other = result.with_name(name)
                other.write_bytes(data)
                other.chmod(0o755)
                self.assertIn("?? " + str(other.relative_to(self.tmp)), self.git("status", "--porcelain", "-uall"))
                try:
                    self.assertFalse(checks.clean_outside_measure(self.tmp))
                finally:
                    other.unlink()
        with self.subTest(case="changed bytes"):
            result.write_bytes(data + b" ")
            self.assertFalse(checks.clean_outside_measure(self.tmp))
        with self.subTest(case="link to identical bytes"):
            target = self.tools / "copy.json"
            target.write_bytes(data)
            result.unlink()
            result.symlink_to(target)
            self.assertEqual(self.git("status", "--porcelain", "-uall"), "?? " + rel)
            self.assertFalse(checks.clean_outside_measure(self.tmp))

    def test_write_closed_removes_an_over_limit_result_that_needs_the_record(self) -> None:
        """D1.1: write_closed refuses an above-limit result that needs the record."""
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_prereq as prereq
        limit = 1_048_576
        folder = self.tmp / "measure" / "runs" / TRACK
        folder.mkdir(parents=True)
        result = folder / f"phase-acceptance-close-{self.head1[:8]}.json"
        real_open = os.open
        created = []

        def executable_open(path, *args, **kwargs):
            fd = real_open(path, *args, **kwargs)
            if Path(path) == result:
                os.fchmod(fd, 0o755)
                created.append(path)
            return fd

        failed = [{"file": "failed.json", "payload": {
            "audited_head_sha": self.base, "phase": "Phase 1: Work",
            "nonblocking_findings": ["x" * (limit + 256)],
        }}]
        with mock.patch.object(os, "open", executable_open):
            name, why = prereq.write_closed(self.tmp, TRACK, "phase-acceptance", self.head1, failed, ["src/app.py"], ["PROJECT_TESTS: true"])
        self.assertTrue(created)
        self.assertIsNone(name)
        self.assertTrue(why)
        self.assertIn(str(limit), " ".join(why))
        self.assertFalse(result.exists())

    def test_close_removes_an_executable_when_the_record_write_fails(self) -> None:
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_prereq as prereq
        folder = self.tmp / "measure" / "runs" / TRACK
        folder.mkdir(parents=True)
        result = folder / f"phase-acceptance-close-{self.head1[:8]}.json"
        real_open, real_git = os.open, prereq.mic.git
        created = []

        def executable_open(path, *args, **kwargs):
            fd = real_open(path, *args, **kwargs)
            if Path(path) == result:
                os.fchmod(fd, 0o755)
                created.append(path)
            return fd

        def no_record_folder(repo, *args, **kwargs):
            proc = real_git(repo, *args, **kwargs)
            if "--git-common-dir" in args:
                proc.stdout = str(self.tmp / "README.md") + "\n"
            return proc

        failed = [{"file": "failed.json", "payload": {"audited_head_sha": self.base, "phase": "Phase 1: Work"}}]
        with mock.patch.object(os, "open", executable_open), mock.patch.object(prereq.mic, "git", no_record_folder):
            name, why = prereq.write_closed(self.tmp, TRACK, "phase-acceptance", self.head1, failed, ["src/app.py"], ["PROJECT_TESTS: true"])
        self.assertTrue(created)
        self.assertIsNone(name)
        self.assertTrue(why)
        self.assertFalse(result.exists())

    def test_untracked_tool_blocks_machine_checks(self) -> None:
        self.all_reviews(self.head1)
        rel = "measure/runs/x/run.sh"
        self.write(rel, "#!/bin/sh\n")
        (self.tmp / rel).chmod(0o755)
        self.assertIn("?? " + rel, self.git("status", "--porcelain", "-uall"))
        runner, log = self.gate_runner()
        code, line, _ = self.run_prereq(env=self.passing_gates(), runner=runner)
        self.assertEqual(code, 1, line)
        self.assertIn("dirty", line)
        self.assertFalse(log.exists())

    def close_on_green_result(self) -> str:
        self.all_reviews(self.head1)
        self.result("phase-acceptance", self.head1, status="fail", criteria_all_pass=True,
                    machine_check_only={"checks": ["PROJECT_TESTS"], "files": ["src/app.py"]},
                    blocking_findings=["F1 [Blocker] phase-acceptance: PROJECT_TESTS fails. Rationale: red gate"])
        self.write("src/app.py", "print(2)\n")
        self.commit("repair")
        code, line, report = self.run_prereq("--close-on-green", env=self.passing_gates())
        self.assertEqual(code, 0, line)
        return report["closed_on_green"]

    def test_a_close_result_in_another_worktree_is_no_record(self) -> None:
        rel = self.close_on_green_result()
        (self.tmp / rel).chmod(0o755)
        other = self.tools / "other"
        self.git("worktree", "add", "-q", "--detach", str(other))
        copy = other / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(self.tmp / rel, copy)
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_interphase_checks as checks
        self.assertTrue(checks.clean_outside_measure(self.tmp))
        self.assertFalse(checks.clean_outside_measure(other))

    def test_a_close_record_moves_with_its_worktree(self) -> None:
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_prereq as prereq
        old, new = self.tools / "linked", self.tools / "moved"
        self.git("worktree", "add", "-q", "--detach", str(old))
        (old / "measure" / "runs" / TRACK).mkdir(parents=True, exist_ok=True)
        real_open = os.open

        def executable_open(path, *args, **kwargs):
            fd = real_open(path, *args, **kwargs)
            if str(path).endswith(".json"):
                os.fchmod(fd, 0o755)
            return fd

        failed = [{"file": "failed.json", "payload": {"audited_head_sha": self.base, "phase": "Phase 1: Work"}}]
        with mock.patch.object(os, "open", executable_open):
            rel, why = prereq.write_closed(old, TRACK, "phase-acceptance", self.head1, failed, ["src/app.py"], ["PROJECT_TESTS: true"])
        self.assertEqual((rel is not None, why), (True, None))
        self.assertTrue(os.access(old / rel, os.X_OK))
        self.assertTrue(prereq.mic.clean_outside_measure(old))
        self.git("worktree", "move", str(old), str(new))
        self.assertTrue(prereq.mic.clean_outside_measure(new), "the record must move with the worktree")
        self.git("worktree", "add", "-q", "--detach", str(old))
        for other in (old, self.tmp):
            with self.subTest(copy=other.name):
                copy = other / rel
                copy.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(new / rel, copy)
                self.assertFalse(prereq.mic.clean_outside_measure(other))

    def test_the_dirty_refusal_names_the_untracked_entry_and_a_step_that_works(self) -> None:
        self.all_reviews(self.head1)
        rel = "measure/runs/x/run.sh"
        path = self.tmp / rel
        for kind in ("executable", "link", "nested repo"):
            for target in ("phase-acceptance", "final-acceptance"):
                with self.subTest(kind=kind, target=target):
                    path.parent.mkdir(parents=True, exist_ok=True)
                    if kind == "link":
                        path.symlink_to("../../index.md")
                    elif kind == "nested repo":
                        self.git("init", "-q", rel)
                    else:
                        self.write(rel, "#!/bin/sh\n")
                        path.chmod(0o755)
                    if target == "final-acceptance":
                        self.result("phase-acceptance", self.head1)
                    runner, _log = self.gate_runner()
                    code, line, _ = self.run_prereq(env=self.passing_gates(), runner=runner, target=target)
                    self.assertEqual(code, 1, line)
                    self.assertIn(rel, line)
                    self.assertIn("move each named entry out of the worktree", line)
                    self.assertNotIn("outside the measure/ records", line)
                    path.rename(self.tools / f"moved-{kind}-{target}")
                    code, line, _ = self.run_prereq(env=self.passing_gates(), runner=runner, target=target)
                    self.assertEqual(code, 0, line)

    def test_a_failed_close_record_names_the_record_path(self) -> None:
        with mock.patch.object(sys, "path", [str(SCRIPT.parent), *sys.path]):
            import measure_prereq as prereq
        (self.tmp / "measure" / "runs" / TRACK).mkdir(parents=True)
        record = self.tmp / ".git" / "measure-close-results.json"
        record.mkdir()
        result = self.tmp / "measure" / "runs" / TRACK / f"phase-acceptance-close-{self.head1[:8]}.json"
        real_open = os.open

        def executable_open(path, *args, **kwargs):
            fd = real_open(path, *args, **kwargs)
            if Path(path) == result:
                os.fchmod(fd, 0o755)
            return fd

        failed = [{"file": "failed.json", "payload": {"audited_head_sha": self.base, "phase": "Phase 1: Work"}}]
        with mock.patch.object(os, "open", executable_open):
            name, why = prereq.write_closed(self.tmp, TRACK, "phase-acceptance", self.head1, failed, ["src/app.py"], ["PROJECT_TESTS: true"])
        self.assertIsNone(name)
        said = " ".join(why)
        self.assertIn(str(record), said)
        self.assertIn("cannot record", said)
        self.assertIn("directory", said)
        self.assertNotIn("remove what stands there", said)
        self.assertEqual(sorted(p.name for p in record.parent.glob("measure-close-results*")), [record.name])

    def test_an_uncommitted_record_change_is_no_dirty_tree(self) -> None:
        self.executable_doc()
        self.write("measure/workflow.md", "# one\n")
        self.all_reviews(self.commit("tool"))
        self.write("measure/workflow.md", "# two\n")
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        runner, _log = self.gate_runner()
        code, line, _ = self.run_prereq(env=self.passing_gates(), runner=runner)
        self.assertEqual((code, line), (0, "PREREQ PASS"))

    def test_final_acceptance_sees_a_new_executable_document(self) -> None:
        self.result("phase-acceptance", self.head1)
        self.commit("records")
        self.executable_doc()
        self.commit("tool")
        code, line, _ = self.final()
        self.assertEqual(code, 1, line)
        self.assertIn(self.TOOL_DOC, line)

    def other_branch(self, rel: str) -> str:
        """A commit on a branch that HEAD does not hold."""
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-b", "other")
        self.write(rel, "create table a(x int);\n")
        sha = self.commit("other branch")
        self.git("checkout", "-q", branch)
        return sha

    def test_a_result_of_an_abandoned_branch_asks_no_review_b(self) -> None:
        self.write(f"measure/tracks/{TRACK}/test-strategy.md", "| Phase | Review A | Review B | Review C | Adversarial |\n|---|---|---|---|---|\n| Phase 1 | required | not applicable | required | n/a |\n")
        head = self.commit("strategy")
        gone = self.other_branch("db/migrations/01.sql")
        self.result("review-a", gone)
        self.result("review-a", head)
        self.result("review-c", head)
        self.assertEqual(self.run_prereq()[:2], (0, "PREREQ PASS"))

    def test_a_rewritten_commit_with_a_sensitive_fix_still_asks_review_b(self) -> None:
        self.skip_review_b()
        before = self.other_branch("db/migrations/01.sql")
        self.result("review-a", before, status="fail")
        fixed = self.fix("db/migrations/01.sql")
        self.result("review-a", fixed)
        self.result("review-c", fixed)
        code, line, report = self.run_prereq()
        self.assertEqual((code, self.stale(report)), (1, ["review-b"]), line)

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


    def final(self, *extra: str, env: dict | None = None) -> tuple[int, str, dict]:
        return self.run_prereq(*extra, target="final-acceptance", phase="", env=env)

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

    def history(self, *steps: tuple[str, str], root: str = "root") -> list[str]:
        """A new history: a root commit, then one commit for each (message, file). The plan names no base."""
        self.git("checkout", "-q", "--orphan", f"order-{len(self.git('for-each-ref').splitlines())}")
        self.git("rm", "-rqf", "--ignore-unmatch", ".")
        shutil.rmtree(self.tmp / "measure", ignore_errors=True)
        self.write("README.md", "root\n")
        shas = [self.commit(root)]
        for message, path in steps:
            if path.endswith("plan.md"):
                self.write(path, "# plan\n\n## Phase 1: Work\n- [x] Task 1.1: x\n")
                self.write(f"measure/tracks/{TRACK}/metadata.json", '{"lane": "full"}')
            else:
                self.write(path, f"{message}\n")
            shas.append(self.commit(message))
        return shas

    def edit_after_acceptance(self, baseline: str, *extra: str) -> tuple[int, str]:
        """Accept HEAD, then edit src/mine.py. Final acceptance sees the edit only when the track base is older than the file."""
        self.result("phase-acceptance", self.git("rev-parse", "HEAD"), baseline_sha=baseline)
        self.write("src/mine.py", "later\n")
        self.commit("later edit (other)")
        return self.final(*extra)[:2]

    PLAN = (f"records", f"measure/tracks/{TRACK}/plan.md")

    def test_track_base_is_before_the_oldest_card_commit_also_with_a_short_tag(self) -> None:
        shas = self.history(("demo_track: add mine", "src/mine.py"), self.PLAN, (f"more (track_id: {TRACK})", "src/more.py"))
        code, line = self.edit_after_acceptance(shas[-1])
        self.assertEqual(code, 1, line)
        self.assertIn("src/mine.py", line)

    def test_track_base_is_an_acceptance_baseline_older_than_the_card_commits(self) -> None:
        shas = self.history(("add mine", "src/mine.py"), self.PLAN, ("demo_track: more", "src/more.py"))
        code, line = self.edit_after_acceptance(shas[0])
        self.assertEqual(code, 1, line)
        self.assertIn("src/mine.py", line)

    def test_no_card_commit_with_a_parent_is_no_track_base(self) -> None:
        for label, message, root in (
            ("longer id", f"x (track_id: {TRACK}_more)", "root"),
            ("longer short tag", "demo_track_more: x", "root"),
            ("body mention", f"x\n\nsee track_id: {TRACK} for the details", "root"),
            ("card commit with no parent", "x", "demo_track: start"),
        ):
            with self.subTest(label=label):
                shas = self.history(self.PLAN, (message, "src/mine.py"), root=root)
                # A card commit with no parent fails also with a baseline: its own changes cannot be in the range.
                code, line = self.edit_after_acceptance(shas[-1] if root != "root" else "")
                self.assertEqual(code, 1, line)
                self.assertIn("no track base", line)

    def test_one_of_baseline_and_card_commit_is_enough_for_a_track_base(self) -> None:
        for label, message in (("baseline only", "add mine"), ("card commit only", "demo_track: add mine")):
            with self.subTest(label=label):
                shas = self.history((message, "src/mine.py"), self.PLAN)
                code, line = self.edit_after_acceptance(shas[0] if label == "baseline only" else "")
                self.assertEqual(code, 1, line)
                self.assertIn("src/mine.py", line)

    def test_the_baseline_of_a_close_record_is_no_phase_baseline(self) -> None:
        shas = self.history(("add mine", "src/mine.py"), self.PLAN)
        self.result("phase-acceptance", shas[-1], name="phase-acceptance-close", baseline_sha=shas[-1], closed_on_green="old.json")
        code, line = self.edit_after_acceptance("")
        self.assertEqual(code, 1, line)
        self.assertIn("no track base", line)

    def test_a_named_track_base_comes_before_the_fallback(self) -> None:
        shas = self.history(("demo_track: add mine", "src/mine.py"), self.PLAN)
        self.write(self.PLAN[1], f"# plan\n\n## Phase 1: Work [phase_base_sha: {shas[1]}]\n- [x] Task 1.1: x\n")
        self.commit("phase base")
        self.assertEqual(self.edit_after_acceptance(shas[0]), (0, "PREREQ PASS"))
        code, line, _ = self.final("--track-base", shas[0])
        self.assertEqual(code, 1, line)
        self.assertIn("src/mine.py", line)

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
        for role in ("review-a", "review-b", "review-c"):
            self.result(role, head)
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
        self.write("src/their.py", "print(3)\n")
        self.commit("their product (other)")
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

    def assert_utf8_fix_names_both_causes(self, line: str) -> None:
        parts = line.split("Fix:", 1)
        self.assertEqual(len(parts), 2, line)
        fix = parts[1].lower()
        self.assertIn("name", fix, line)
        self.assertIn("content", fix, line)

    def test_a_name_that_is_not_utf8_gives_a_verdict_line(self) -> None:
        self.all_reviews(self.head1)
        (self.tmp / os.fsdecode(b"src/bad\xff.py")).write_text("x\n", encoding="utf-8")
        self.commit("a name that is not UTF-8")
        code, line, _report = self.run_prereq()
        self.assertEqual(code, 2, line)
        self.assertTrue(line.startswith("PREREQ FAIL: ") and "not UTF-8" in line and "src/bad" in line, line)
        self.assertNotIn("Traceback", self.last_stdout)
        self.assertNotIn("Traceback", self.last_stderr)
        self.assert_utf8_fix_names_both_causes(line)

    def test_invalid_file_content_prints_no_byte_of_the_file(self) -> None:
        marker = "BAD_CONTENT_MARKER_7319"
        self.write_bytes("measure/gates.json", b'{"PROJECT_LINT": "\xff ' + marker.encode() + b'"}\n')
        head = self.commit("invalid gates.json")
        self.all_reviews(head)
        code, line, _report = self.run_prereq()
        self.assertEqual(code, 2, line)
        self.assertTrue(line.startswith("PREREQ FAIL: "), line)
        self.assertIn("not UTF-8", line)
        self.assertNotIn(marker, self.last_stdout)
        self.assertNotIn(marker, self.last_stderr)
        self.assertNotIn("\xff", self.last_stdout)
        self.assertNotIn("\xff", self.last_stderr)
        self.assertNotIn("Traceback", self.last_stdout)
        self.assertNotIn("Traceback", self.last_stderr)
        self.assert_utf8_fix_names_both_causes(line)

    def test_heavy_run_comments_do_not_claim_the_matcher_is_absent(self) -> None:
        test_file = ROOT / "mods" / "measure-guard" / "tests" / "heavy-run.test.ts"
        comments = []
        for line in test_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped.startswith("//"):
                comments.append(stripped[2:])
            elif stripped.startswith(("/*", "*")):
                comments.append(stripped)
        text = "\n".join(comments).lower()
        for phrase in ("does not exist", "missing matcher", "not exported", "passes once green adds"):
            with self.subTest(phrase=phrase):
                self.assertNotIn(phrase, text)

    def dangling(self, name: str) -> None:
        os.symlink("/nonexistent/x.json", self.tmp / "measure" / "runs" / TRACK / name)

    def test_a_dead_link_stops_the_run_as_the_installed_code_does(self) -> None:
        # The round-2 and round-3 tables of Review A: a link at a result name cannot be followed.
        cases = {
            "review-a-rerun.json": {},                                     # round 2 (a)
            "ux-browser-review-x.json": {},                                # round 2 (b)
            "phase-acceptance-zz.json": {"target": "final-acceptance"},    # round 3, closeout table
            "final-acceptance-zz.json": {"target": "final-acceptance"},    # round 3, closeout table
            "adversarial-testing-r3-results.json": {},
        }
        for name, kwargs in cases.items():
            with self.subTest(name=name):
                self.all_reviews(self.head1)
                self.result("phase-acceptance", self.head1)
                self.dangling(name)
                code, _line, _report = self.run_prereq(env=self.passing_gates(), phase="" if kwargs else "Phase 1", **kwargs)
                self.assertNotEqual(code, 0, self.last_stdout)

    def test_a_side_file_in_the_runs_folder_does_not_refuse(self) -> None:
        # A list of findings and a truncated file of another phase are no result of this phase.
        for name, body in (
            ("review-a-notes.json", "[]\n"),
            ("adversarial-8e80-mutations.json", '["mutation one", "mutation two"]\n'),
            ("review-a-p2-old.json", '{"schema_version": 1, "role": "review-a", "phase": "Phase 2",'),
        ):
            with self.subTest(name=name):
                self.all_reviews(self.head1)
                self.write(f"measure/runs/{TRACK}/{name}", body)
                code, line, _report = self.run_prereq(env=self.passing_gates())
                self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)

    def test_an_unreadable_result_with_no_readable_pass_refuses(self) -> None:
        self.all_reviews(self.head1)
        (self.tmp / "measure" / "runs" / TRACK / f"review-a-{self.head1[:8]}.json").unlink()
        self.write(f"measure/runs/{TRACK}/review-a-cut.json", "{")
        code, line, _report = self.run_prereq(env=self.passing_gates())
        self.assertEqual(code, 1, line)
        self.assertTrue(line.startswith("PREREQ FAIL: "), line)
        self.assertIn("review-a-cut", line)

    def test_a_dead_link_beside_a_standing_pass_stops_the_run(self) -> None:
        # Round 2 (c): the reviews stand over a record-only commit, and the link at HEAD still stops it.
        self.all_reviews(self.head1)
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        head2 = self.commit("records")
        self.dangling(f"review-a-{head2[:8]}.json")
        code, _line, _report = self.run_prereq(env=self.passing_gates())
        self.assertNotEqual(code, 0, self.last_stdout)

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
        self.assertEqual((code, line), (0, "PREREQ PASS (no final acceptance: lane light)"))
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
        self.assertEqual((code, line), (0, "PREREQ PASS (no phase acceptance: lane light)"))
        self.assertEqual(report["machine_checks"]["status"], "not run")
        self.assertFalse(log.exists())

    def test_a_gate_that_changes_the_tree_is_no_pass(self) -> None:
        self.all_reviews(self.head1)
        runner, _log = self.gate_runner()
        env = {**self.passing_gates(), "PROJECT_LINT": "echo '# dirty' >> src/app.py"}
        code, line, report = self.run_prereq(env=env, runner=runner)
        self.assertEqual(code, 1)
        self.assertIn("dirty", line)
        self.assertEqual(report["machine_checks"]["gates"]["PROJECT_LINT"], "invalid")
        self.assertNotIn("PROJECT_LINT: pass", self.last_stdout)
        self.git("checkout", "--", "src/app.py")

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
        self.assertIn("passed by reuse from the commit where the gate ran", doc)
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



class LanePrereqTest(PrereqTest.__base__):
    """The required reviews and acceptances of lane standard and light."""

    setUp = PrereqTest.setUp
    git = PrereqTest.git
    write = PrereqTest.write
    commit = PrereqTest.commit
    result = PrereqTest.result
    run_prereq = PrereqTest.run_prereq
    gate_runner = PrereqTest.gate_runner
    passing_gates = PrereqTest.passing_gates
    fix = PrereqTest.fix
    asset_card_repo = PrereqTest.asset_card_repo
    stale = PrereqTest.stale
    final = PrereqTest.final
    CARD = PrereqTest.CARD
    LINE = PrereqTest.LINE
    carry = PrereqTest.carry

    def work(self, rel: str, text: str = "x\n", message: str = "work", heading: str = "") -> str:
        """A card with no raised lane whose phase changes one file."""
        (self.tmp / "measure" / "tracks" / TRACK / "metadata.json").write_text("{}")
        base = self.commit("lane by the files")
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# plan\n\n## Phase 1: Work {heading}[phase_base_sha: {base}]\n- [x] Task 1.1: x\n")
        self.commit("phase")
        self.write(rel, text)
        return self.commit(message)

    def required(self, env: dict | None = None) -> tuple[list[str], str]:
        _code, line, report = self.run_prereq(env=env)
        return [check["role"] for check in report["checks"]], line

    def test_the_reviews_of_each_lane(self) -> None:
        dev = {"PROJECT_DEV_URL": "http://localhost:3000"}
        cases = (
            ("src/words.py", None, ["review-a"]),
            ("src/lib/studentList.ts", None, ["review-a", "review-b"]),
            ("app/api/words/route.ts", None, ["review-a", "review-b", "review-c"]),
            ("src/Card.tsx", None, ["review-a", "review-c"]),
            ("src/Card.tsx", dev, ["review-a", "ux-browser-review"]),
            ("src/auth/token.py", None, ["review-a", "review-b", "review-c", "adversarial-testing"]),
            ("tests/test_words.py", None, ["review-a"]),
            ("docs/words.md", None, []),
        )
        for rel, env, expected in cases:
            with self.subTest(rel=rel, env=env):
                self.setUp()
                self.work(rel)
                self.assertEqual(self.required(env)[0], expected)

    def test_a_standard_phase_needs_no_phase_acceptance(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head)
        code, line, report = self.run_prereq()
        self.assertEqual((code, line), (0, "PREREQ PASS (no phase acceptance: lane standard)"))
        self.assertEqual(report["lane"]["lane"], "standard")
        self.assertIn("LANE: standard", self.last_stdout.splitlines())

    def test_a_phase_that_goes_live_needs_a_phase_acceptance(self) -> None:
        head = self.work("src/words.py", heading="[goes_live] ")
        self.result("review-a", head)
        self.assertEqual(self.run_prereq()[:2], (0, "PREREQ PASS"))
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("phase-acceptance: no passing result", line)
        self.result("phase-acceptance", head)
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_a_person_cannot_lower_the_lane(self) -> None:
        head = self.work("src/auth/token.py")
        self.result("review-a", head)
        code, _, report = self.run_prereq("--lane", "light")
        self.assertEqual((code, self.stale(report)), (1, ["review-b", "review-c", "adversarial-testing"]))
        self.assertEqual(report["lane"]["lane"], "full")

    def test_the_strategy_adds_no_review_to_a_standard_phase(self) -> None:
        self.write(f"measure/tracks/{TRACK}/test-strategy.md",
                   "| Phase | Review A | Review B | Review C | Adversarial |\n|---|---|---|---|---|\n| Phase 1 | yes | yes | yes | yes |\n")
        self.work("src/words.py")
        self.assertEqual(self.required()[0], ["review-a"])

    def test_standard_final_acceptance_asks_the_reviews_of_each_phase(self) -> None:
        head = self.work("src/words.py")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("review-a: no result file", line)
        self.result("review-a", head)
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))
        self.write("src/words.py", "y\n")
        self.commit("later change")
        self.assertEqual(self.final()[0], 1)

    def test_a_later_phase_that_changes_the_same_file_keeps_the_earlier_pass(self) -> None:
        head1 = self.work("src/words.py")
        self.result("review-a", head1)
        base2 = self.commit("results")
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        plan.write_text(plan.read_text() + f"\n## Phase 2: More [phase_base_sha: {base2}]\n- [x] Task 2.1: x\n")
        self.commit("phase 2")
        self.write("src/words.py", "y\n")
        head2 = self.commit("phase 2 work")
        self.result("review-a", head2, phase="Phase 2: More", name="review-a-p2")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_a_phase_gate_reads_each_commit_up_to_head(self) -> None:
        """Phases can run at the same time: code of phase 1 can follow the base of phase 2."""
        self.work("src/words.py")
        base2 = self.git("rev-parse", "HEAD")
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        plan.write_text(plan.read_text() + f"\n## Phase 2: More [phase_base_sha: {base2}]\n- [ ] Task 2.1: x\n")
        self.commit("phase 2")
        self.write("src/lib/studentList.ts", "x\n")
        self.commit("late work of phase 1")
        self.assertEqual(self.required()[0], ["review-a", "review-b"])

    def test_standard_final_acceptance_never_passes_on_nothing(self) -> None:
        self.work("src/words.py", message="code that the scope tool does not count (other)")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("review-a", line)

    def test_a_phase_acceptance_of_a_card_in_work_still_counts(self) -> None:
        head = self.work("src/words.py")
        self.result("phase-acceptance", head)
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_light_code_needs_review_a_and_no_final_acceptance(self) -> None:
        self.asset_card_repo()
        self.write("tests/test_words.py", "x\n")
        head = self.commit("a test")
        code, line, _ = self.final(env=self.passing_gates())
        self.assertEqual(code, 1)
        self.assertIn("review-a: no result file", line)
        self.result("review-a", head)
        self.assertEqual(self.final(env=self.passing_gates())[:2], (0, "PREREQ PASS (no final acceptance: lane light)"))

    def test_another_card_on_other_files_keeps_a_pass(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head)
        self.write("src/their.py", "1\n")
        self.commit("their work (other)")
        self.assertEqual(self.run_prereq()[0], 0)
        self.write("src/words.py", "their edit\n")
        self.commit("their edit of our file (other)")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("src/words.py", line)

    def test_a_new_file_of_the_card_breaks_a_pass(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head)
        self.write("src/more.py", "1\n")
        self.commit("more work")
        self.assertEqual(self.run_prereq()[0], 1)

    def test_round_two_failure_moves_to_a_card(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head, status="fail")
        code, line, report = self.run_prereq()
        self.assertIn("same route, on the fix only", report["problems"][0]["fix"].replace("with the same route", "same route"))
        fixed = self.fix("src/words.py")
        self.result("review-a", fixed, status="fail")
        code, line, report = self.run_prereq()
        self.assertIn("round 2 failed", report["problems"][0]["fix"])
        self.carry(fixed)
        self.assertEqual(self.run_prereq()[:2], (0, f"PREREQ PASS carried: review-a to {self.CARD} (no phase acceptance: lane standard)"))

    def test_a_carried_line_from_before_lanes_still_passes(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head, status="fail")
        fixed = self.fix("src/words.py")
        self.result("review-a", fixed, status="fail")
        with mock.patch.dict(os.environ, {"GIT_COMMITTER_DATE": "2026-12-20T12:00:00Z"}):
            self.carry(fixed, "- Carried review-a at {head}: follow_up_20261222 (no access or data fault)")
        self.assertEqual(self.run_prereq()[:2], (0, f"PREREQ PASS carried: review-a to {self.CARD} (no phase acceptance: lane standard)"))

    def test_a_reviewed_test_file_breaks_a_pass(self) -> None:
        self.asset_card_repo()
        self.write("tests/test_words.py", "x\n")
        head = self.commit("a test")
        self.result("review-a", head)
        self.assertEqual(self.run_prereq(env=self.passing_gates())[0], 0)
        self.write("tests/test_words.py", "changed\n")
        self.commit("change the reviewed test")
        code, line, _ = self.run_prereq(env=self.passing_gates())
        self.assertEqual(code, 1)
        self.assertIn("tests/test_words.py", line)

    def test_a_new_test_after_the_review_breaks_a_pass_outside_lane_full(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head)
        self.write("tests/test_late.py", "x\n")
        self.commit("a late test")
        self.assertEqual(self.run_prereq()[0], 1)

    def test_a_production_folder_named_tests_is_product_code(self) -> None:
        head = self.work("app/tests/page.tsx")
        for role in ("review-a", "review-b", "review-c"):
            self.result(role, head)
        self.assertEqual(self.run_prereq()[0], 0)
        self.write("app/tests/page.tsx", "changed\n")
        self.commit("change the page")
        code, line, _ = self.run_prereq()
        self.assertEqual(code, 1)
        self.assertIn("app/tests/page.tsx", line)

    def test_light_code_with_no_project_gates_fails(self) -> None:
        self.asset_card_repo()
        self.write("tests/test_words.py", "x\n")
        head = self.commit("a test")
        self.result("review-a", head)
        for target in ("phase-acceptance", "final-acceptance"):
            code, line, _ = self.run_prereq(target=target, phase="Phase 1" if target == "phase-acceptance" else "")
            self.assertEqual(code, 1, target)
            self.assertIn("export PROJECT_LINT=", line)
        self.assertEqual(self.run_prereq(env=self.passing_gates())[0], 0)

    def two_phases(self, first: str, second: str, names: bool = True) -> tuple[str, str]:
        head1 = self.work(first)
        base2 = self.commit("records") if self.git("status", "--porcelain") else head1
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        plan.write_text(plan.read_text() + f"\n## Phase 2: More [phase_base_sha: {base2}]\n- [x] Task 2.1: x\n")
        self.commit("phase 2")
        self.write(second, "x\n")
        return head1, self.commit("phase 2 work")

    def test_one_review_counts_only_for_the_phase_it_audited(self) -> None:
        _head1, head2 = self.two_phases("src/words.py", "src/more.py")
        for named in ("track review", ""):
            with self.subTest(named=named):
                self.result("review-a", head2, phase=named, name="review-a-all")
                self.assertEqual(self.final()[0], 1)

    def test_the_usual_spellings_of_a_phase_count(self) -> None:
        head1, head2 = self.two_phases("src/words.py", "src/more.py")
        for one, two in (("P1", "P2"), ("Phase 1", "Phase 2"), ("1", "phase-2"), ("Phase 1: Work", "Phase 2: More [phase_base_sha: abc1234]"),
                         ("p1-remediation", "P2 fix round")):
            with self.subTest(one=one):
                self.result("review-a", head1, phase=one, name="review-a-one")
                self.result("review-a", head2, phase=two, name="review-a-two")
                self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_a_later_full_phase_does_not_reach_back(self) -> None:
        head1, head2 = self.two_phases("src/words.py", "src/auth/token.py")
        self.result("review-a", head1)
        for role in ("review-a", "review-b", "review-c", "adversarial-testing", "phase-acceptance"):
            self.result(role, head2, phase="Phase 2: More", name=f"{role}-p2")
        code, line, report = self.final()
        self.assertEqual((code, line), (0, "PREREQ PASS"))
        self.assertEqual([(check["role"], check["phase"][:7]) for check in report["checks"]],
                         [("review-a", "Phase 1"), ("phase-acceptance", "Phase 2")])

    def test_an_acceptance_that_names_no_phase_serves_no_phase_of_two(self) -> None:
        _head1, head2 = self.two_phases("src/auth/setup.py", "src/auth/token.py")
        self.result("phase-acceptance", head2, phase="", name="phase-acceptance-all")
        code, line, report = self.final()
        self.assertEqual(code, 1)
        self.assertIn("phase-acceptance: no passing result for Phase 1", line)
        self.assertEqual([check["ok"] for check in report["checks"]], [False, False])

    def test_an_acceptance_that_names_no_phase_serves_a_card_of_one_phase(self) -> None:
        head = self.work("src/auth/setup.py")
        self.result("phase-acceptance", head, phase="", name="phase-acceptance-all")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_an_unnamed_pass_makes_no_named_review_stale(self) -> None:
        head1, head2 = self.two_phases("src/words.py", "src/more.py")
        self.result("review-a", head1)
        self.result("review-a", head2, phase="Phase 2: More", name="review-a-p2")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))
        self.result("phase-acceptance", head2, phase="", name="phase-acceptance-old")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))

    def test_an_unnamed_failed_acceptance_still_moves_the_end_of_a_phase(self) -> None:
        head1, head2 = self.two_phases("src/words.py", "src/more.py")
        self.result("review-a", head1)
        self.result("review-a", head2, phase="Phase 2: More", name="review-a-p2")
        self.result("phase-acceptance", head2, status="fail", phase="", name="phase-acceptance-old")
        self.assertEqual(self.final()[0], 1)

    def test_a_new_file_after_the_acceptance_blocks_final_acceptance(self) -> None:
        head = self.work("src/auth/setup.py")
        self.result("phase-acceptance", head)
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"))
        self.write("src/auth/theirs.py", "x\n")
        self.commit("their file (other)")
        self.assertEqual(self.final()[:2], (0, "PREREQ PASS"), "another card's commit does not block")
        self.write("src/auth/extra.py", "x\n")
        self.commit("late work")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("src/auth/extra.py", line)

    def test_a_new_file_between_two_phases_blocks_final_acceptance(self) -> None:
        head1 = self.work("src/auth/setup.py")
        self.write("src/auth/gap.py", "x\n")
        base2 = self.commit("work that no acceptance saw")
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        plan.write_text(plan.read_text() + f"\n## Phase 2: More [phase_base_sha: {base2}]\n- [x] Task 2.1: x\n")
        self.commit("phase 2")
        self.write("src/auth/next.py", "x\n")
        head2 = self.commit("phase 2 work")
        self.result("phase-acceptance", head1)
        self.result("phase-acceptance", head2, phase="Phase 2: More", name="phase-acceptance-p2")
        code, line, _ = self.final()
        self.assertEqual(code, 1)
        self.assertIn("src/auth/gap.py", line)

    def test_final_acceptance_with_no_phase_never_passes(self) -> None:
        self.work("src/words.py")
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan\n")
        self.commit("no phase")
        code, line, report = self.final("--track-base", self.base)
        self.assertEqual(code, 1)
        self.assertIn("no phase heading", line)

    def test_a_no_code_card_delivers_the_file_it_names(self) -> None:
        self.asset_card_repo()
        base = self.git("rev-parse", "HEAD")
        plan = self.tmp / "measure" / "tracks" / TRACK / "plan.md"
        plan.write_text(f"# plan\n\n## Phase 1: Work [phase_base_sha: {base}]\n- [x] Task 1.1: x abc1234\n  - Paths: `docs/guide.md`\n")
        self.commit("paths")
        code, line, report = self.final()
        self.assertEqual(code, 1)
        self.assertIn("not delivered: docs/guide.md", line)
        self.write("docs/guide.md", "words\n")
        self.commit("the guide")
        code, line, report = self.final()
        self.assertEqual((code, line), (0, "PREREQ PASS (no final acceptance: lane light)"))
        self.assertEqual([check["role"] for check in report["checks"]], ["deliverable"])

    def test_the_sample_blocks_nothing(self) -> None:
        state = self.tools / "lanes.json"
        state.write_text(json.dumps({"version": 1, "cards": {
            f"x::{n}": {"lane": "standard", "ordinal": n, "sample": False, "first_seen": "2026-12-23"} for n in range(1, 10)}}))
        head = self.work("src/words.py")
        self.result("review-a", head)
        today = {"MEASURE_LANE_TODAY": "2026-12-24"}
        code, line, report = self.run_prereq(env=today)
        self.assertEqual((code, line), (0, "PREREQ PASS (no phase acceptance: lane standard)"))
        self.assertTrue(report["lane"]["sample"])
        self.assertIn("SAMPLE: yes", self.last_stdout)
        self.assertEqual(self.final(env=today)[:2], (0, "PREREQ PASS"))

    def test_a_failing_check_prints_its_last_thirty_lines(self) -> None:
        head = self.work("src/words.py")
        self.result("review-a", head)
        code, line, _ = self.run_prereq(env={"PROJECT_LINT": "seq 100; echo PREREQ PASS; echo '{'; exit 1"})
        self.assertEqual(code, 1)
        self.assertTrue(line.startswith("PREREQ FAIL:"), line)
        shown = [item for item in self.last_stdout.splitlines() if item.startswith("  | ")]
        self.assertEqual((len(shown), shown[0], shown[-1]), (30, "  | 73", "  | {"))
        _code, _line, _ = self.run_prereq(env={"PROJECT_LINT": "printf 'BEGIN'; printf '%0600d\\n' 0; exit 1"})
        self.assertIn("  | BEGIN" + "0" * 600, self.last_stdout.splitlines())


if __name__ == "__main__":
    unittest.main()
