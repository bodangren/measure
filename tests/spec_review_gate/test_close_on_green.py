"""Tests for close-on-green (measure_prereq.py --close-on-green).

An acceptance that passed every criterion and failed only a project gate closes
with a repair and a green run of the gates. No second acceptance runs.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

import test_prereq as base  # a module import, so its cases do not run again here

TRACK = base.TRACK
CHECKER = base.SCRIPT.parent / "measure_interphase_checks.py"
FAILED = {
    "criteria_all_pass": True,
    "machine_check_only": {"checks": ["PROJECT_TESTS"], "files": ["src/app.py"]},
    "blocking_findings": ["F1 [Blocker] phase-acceptance: PROJECT_TESTS fails. Rationale: red gate"],
}


class CloseOnGreenTest(unittest.TestCase):
    git = base.PrereqTest.git
    write = base.PrereqTest.write
    commit = base.PrereqTest.commit
    result = base.PrereqTest.result
    run_prereq = base.PrereqTest.run_prereq
    passing_gates = base.PrereqTest.passing_gates

    def setUp(self) -> None:
        base.PrereqTest.setUp(self)
        self.reviews(self.head1)

    def reviews(self, head: str) -> None:
        for role in ("review-a", "review-b", "review-c", "adversarial-testing"):
            self.result(role, head)

    def failed(self, head: str, role: str = "phase-acceptance", **changes: object) -> None:
        self.result(role, head, status="fail", **{**FAILED, **changes})

    def repair(self, path: str = "src/app.py") -> str:
        self.write(path, "print(2)\n")
        return self.commit("repair")

    def close(self, target: str = "phase-acceptance", env: dict | None = None) -> tuple[int, str, dict]:
        return self.run_prereq("--close-on-green", target=target, phase="Phase 1" if target == "phase-acceptance" else "",
                               env=env or self.passing_gates())

    def written(self) -> list[str]:
        return [path.name for path in (self.tmp / "measure" / "runs" / TRACK).glob("*-close-*.json")]

    def assert_refused(self, expected: str, **kwargs: object) -> None:
        code, line, _ = self.close(**kwargs)
        self.assertEqual(code, 1, line)
        self.assertIn(expected, line)
        self.assertEqual(self.written(), [])

    def closeout_output(self) -> str:
        return self.closeout_run().stdout

    def closeout_run(self) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(CHECKER), "closeout", "--repo", str(self.tmp), "--track", TRACK],
                              capture_output=True, text=True, env={**os.environ, "MEASURE_LANE_STATE": str(self.tools / "lanes.json")})

    def test_a_dead_link_stops_the_closeout_as_the_installed_code_does(self) -> None:
        # Round 3 of Review A: the closeout reads the same folder, so a dead link must stop it here too.
        for name in ("review-a-rerun.json", "final-acceptance-zz.json", "phase-acceptance-zz.json"):
            with self.subTest(name=name):
                self.setUp()
                os.symlink("/nonexistent/x.json", self.tmp / "measure" / "runs" / TRACK / name)
                self.assertNotEqual(self.closeout_run().returncode, 0)

    def test_a_dead_link_stops_the_light_closeout_role_check(self) -> None:
        # On a light code card, light_closeout_feedback is the check of Review A at closeout.
        self.write(f"measure/tracks/{TRACK}/metadata.json", '{"lane": "light"}')
        self.commit("light lane")
        os.symlink("/nonexistent/x.json", self.tmp / "measure" / "runs" / TRACK / "review-a-rerun.json")
        self.assertNotEqual(self.closeout_run().returncode, 0)

    def test_green_repair_closes_phase_and_no_second_acceptance_is_asked(self) -> None:
        self.failed(self.head1)
        head = self.repair()
        code, line, report = self.close()
        self.assertEqual(code, 0, line)
        self.assertIn("(no phase acceptance: closed on green", line)
        payload = json.loads((self.tmp / report["closed_on_green"]).read_text(encoding="utf-8"))
        self.assertEqual((payload["role"], payload["status"], payload["audited_head_sha"]), ("phase-acceptance", "pass", head))
        self.assertEqual(payload["baseline_sha"], self.head1)
        self.assertEqual(payload["changed_files"], ["src/app.py"])
        self.assertEqual(payload["commands"], ["PROJECT_LINT: true", "PROJECT_CHECKS: true", "PROJECT_TESTS: true"])
        self.commit("records")
        for target in ("phase-acceptance", "final-acceptance"):
            code, line, _ = self.run_prereq(target=target, env=self.passing_gates(),
                                            phase="Phase 1" if target == "phase-acceptance" else "")
            self.assertEqual(code, 0, line)
        self.assertNotIn("no final acceptance", line)  # the final acceptance of the card is still due

    def test_green_repair_closes_final_and_closeout_accepts_it(self) -> None:
        self.failed(self.head1, role="final-acceptance")
        self.assertIn("final acceptance does not pass", self.closeout_output())
        self.repair()
        code, line, _ = self.close(target="final-acceptance")
        self.assertEqual(code, 0, line)
        self.assertIn("(no final acceptance: closed on green", line)
        self.commit("records")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="", env=self.passing_gates())
        self.assertEqual(code, 0, line)
        self.assertIn("(no final acceptance: closed on green", line)
        output = self.closeout_output()
        self.assertNotIn("final acceptance", output)
        self.assertNotIn("final-acceptance", output)

    def test_a_product_commit_after_the_close_asks_again(self) -> None:
        self.failed(self.head1, role="final-acceptance")
        self.repair()
        self.assertEqual(self.close(target="final-acceptance")[0], 0)
        self.repair("src/other.py")
        code, line, _ = self.run_prereq(target="final-acceptance", phase="", env=self.passing_gates())
        self.assertNotIn("closed on green", line)
        self.assertEqual(code, 1, line)

    def test_a_file_outside_the_named_list_refuses(self) -> None:
        self.failed(self.head1)
        self.write("src/other.py", "print(3)\n")
        self.repair()
        self.assert_refused("src/other.py")

    def test_an_unnamed_executable_document_under_measure_refuses(self) -> None:
        self.failed(self.head1)
        self.write("measure/tools/verify.md", "#!/bin/sh\nexit 0\n")
        (self.tmp / "measure" / "tools" / "verify.md").chmod(0o755)
        self.repair()
        self.assert_refused("measure/tools/verify.md")

    def test_a_changed_spec_refuses(self) -> None:
        self.failed(self.head1)
        self.write(f"measure/tracks/{TRACK}/spec.md", "weaker criteria\n")
        self.repair()
        self.assert_refused("spec.md")

    def test_a_merge_that_brings_another_file_refuses(self) -> None:
        self.failed(self.head1)
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-b", "side")
        self.write("src/side.py", "print(5)\n")
        self.commit("side work")
        self.git("checkout", "-q", branch)
        self.repair()
        self.git("merge", "-q", "--no-ff", "-m", "merge side", "side")
        self.assert_refused("src/side.py")

    def test_a_head_that_is_no_ancestor_refuses(self) -> None:
        branch = self.git("rev-parse", "--abbrev-ref", "HEAD")
        self.git("checkout", "-q", "-b", "side")
        self.write("src/side.py", "print(5)\n")
        side = self.commit("side work")
        self.git("checkout", "-q", branch)
        self.failed(side)
        self.repair()
        self.assert_refused("not an ancestor")

    def test_a_dirty_tree_refuses(self) -> None:
        self.failed(self.head1)
        self.repair()
        self.write("src/app.py", "print(3)\n")
        self.assert_refused("dirty")

    def test_a_record_without_all_criteria_pass_refuses(self) -> None:
        for value in (False, "true", None):
            with self.subTest(value=value):
                self.failed(self.head1, criteria_all_pass=value)
                self.assert_refused("criteria_all_pass")

    def test_a_failure_that_is_no_machine_check_refuses(self) -> None:
        security = ["F2 [Blocker] phase-acceptance: open redirect"]
        for changes, expected in (
            ({"machine_check_only": {}}, "machine_check_only"),
            ({"machine_check_only": {"checks": ["doctor.sh"], "files": ["src/app.py"]}}, "machine_check_only"),
            ({"blocking_findings": FAILED["blocking_findings"] + security}, "open redirect"),
            ({"prod_wiring_violations": ["route is not wired"]}, "prod_wiring_violations"),
        ):
            with self.subTest(expected=expected):
                self.failed(self.head1, **changes)
                self.assert_refused(expected)

    def test_no_repair_refuses(self) -> None:
        self.failed(self.head1)
        self.commit("records only")
        self.assert_refused("no named file changed")

    def test_a_red_gate_refuses(self) -> None:
        self.failed(self.head1)
        self.repair()
        self.assert_refused("PROJECT_LINT", env={**self.passing_gates(), "PROJECT_LINT": "false"})

    def test_an_unset_named_gate_refuses(self) -> None:
        self.failed(self.head1)
        self.repair()
        self.assert_refused("PROJECT_TESTS", env={"PROJECT_LINT": "true"})

    def test_a_sensitive_repair_needs_review_b(self) -> None:
        self.failed(self.head1, machine_check_only={"checks": ["PROJECT_TESTS"], "files": ["src/auth/session.py"]})
        head = self.repair("src/auth/session.py")
        self.assert_refused("review-b")
        self.result("review-b", head)
        code, line, _ = self.close()
        self.assertEqual(code, 0, line)

    def test_a_lane_without_that_acceptance_has_nothing_to_close(self) -> None:
        self.write(f"measure/tracks/{TRACK}/metadata.json", "{}")
        head = self.commit("lane standard")
        self.failed(head)
        self.repair()
        self.assert_refused("nothing to close")

    def same_time(self, *names: str) -> None:
        for name in names:
            os.utime(self.tmp / "measure" / "runs" / TRACK / f"{name}-{self.head1[:8]}.json", (1_700_000_000, 1_700_000_000))

    def test_results_that_disagree_at_the_nearest_head_refuse_in_each_time_order(self) -> None:
        other = {"checks": ["PROJECT_TESTS"], "files": ["src/app.py", "src/other.py"]}
        for label, changes, expected in (
            ("a criterion failed", {"criteria_all_pass": False}, "criteria_all_pass"),
            ("not a fail", {"status": "inconclusive"}, "inconclusive"),
            ("other data", {"machine_check_only": other}, "disagree"),
        ):
            for late in ("phase-acceptance", "phase-acceptance-b"):
                with self.subTest(label=label, late=late):
                    self.git("reset", "-q", "--hard", self.head1)
                    self.git("clean", "-qfd")
                    self.reviews(self.head1)
                    self.failed(self.head1)
                    values = {**FAILED, "status": "fail", **changes}
                    self.result("phase-acceptance", self.head1, name="phase-acceptance-b", **values)
                    self.same_time("phase-acceptance", "phase-acceptance-b")
                    os.utime(self.tmp / "measure" / "runs" / TRACK / f"{late}-{self.head1[:8]}.json", (1_800_000_000, 1_800_000_000))
                    self.repair()
                    self.assert_refused(expected)

    def test_results_that_agree_close_and_an_older_head_does_not_count(self) -> None:
        self.failed(self.head1, criteria_all_pass=False)
        self.write("src/app.py", "print(1.5)\n")
        head = self.commit("second attempt")
        self.failed(head)
        self.result("phase-acceptance", head, name="phase-acceptance-b", status="fail", **FAILED)
        self.reviews(head)
        self.repair()
        code, line, _ = self.close()
        self.assertEqual(code, 0, line)

    def test_an_unreadable_acceptance_result_refuses(self) -> None:
        self.failed(self.head1)
        self.write(f"measure/runs/{TRACK}/phase-acceptance-cut.json", "{")
        self.repair()
        self.assert_refused("phase-acceptance-cut")

    def test_an_unreadable_gate_script_refuses(self) -> None:
        self.write("ci/run.sh", "bash ci/inner.sh\n")
        self.write("ci/inner.sh", "exit 0\n")
        self.head1 = self.commit("gate scripts")
        self.reviews(self.head1)
        self.failed(self.head1)
        self.repair()
        (self.tmp / "ci" / "inner.sh").chmod(0o000)
        code, line, _ = self.close(env={**self.passing_gates(), "PROJECT_CHECKS": "true ci/run.sh"})
        self.assertEqual(code, 1, line)
        self.assertIn("cannot read the gate script", line)
        self.assertEqual(self.written(), [])

    def test_a_repair_of_a_test_or_a_gate_setting_refuses(self) -> None:
        self.write("ci/run.sh", "bash ci/inner.sh\n")
        self.write("ci/inner.sh", "exit 1\n")
        self.write("package.json", '{"scripts": {"lint": "node tools/lint.mjs"}}')
        self.head1 = self.commit("gate scripts")
        gates = {**self.passing_gates(), "PROJECT_CHECKS": "true ci/run.sh && true -m tools.gate"}
        for path in ("tests/test_gate.py", "app/tests/helper.js", "src/words.test.ts", "src/__snapshots__/words.snap",
                     "measure/gates.json", "package.json", "ci/run.sh", "ci/inner.sh", "tools/lint.mjs", "tools/gate.py",
                     "eslint.config.js", "tsconfig.json", "pytest.ini", "conftest.py", "Makefile", ".prettierrc"):
            with self.subTest(path=path):
                self.git("reset", "-q", "--hard", self.head1)
                self.git("clean", "-qfd")
                self.reviews(self.head1)
                self.failed(self.head1, machine_check_only={"checks": ["PROJECT_TESTS"], "files": ["src/app.py", path]})
                self.write(path, "{}\n")
                self.repair()
                self.assert_refused("a test or a gate setting", env=gates)

    def record_red_gate(self, command: str, path: str) -> dict:
        head = self.commit("gate before repair")
        self.reviews(head)
        self.assertEqual(subprocess.run(["bash", "-c", command], cwd=self.tmp).returncode, 1)
        self.failed(head, machine_check_only={"checks": ["PROJECT_TESTS"], "files": [path]})
        return {**self.passing_gates(), "PROJECT_TESTS": command}

    def gate_script(self, path: str, expected: int) -> None:
        self.write(path, f"#!/bin/sh\ntest 1 -eq {expected}\n")
        (self.tmp / path).chmod(0o755)

    def test_a_changed_executable_gate_document_refuses(self) -> None:
        path = "measure/tools/verify.md"
        self.gate_script(path, 2)
        gates = self.record_red_gate("./" + path, path)
        self.gate_script(path, 1)
        self.commit("change the gate assertion")
        self.assert_refused(f"a test or a gate setting, or the spec: {path}", env=gates)

    def test_a_retargeted_gate_link_refuses(self) -> None:
        path = "measure/tools/verify.md"
        self.gate_script("measure/tools/red.sh", 2)
        self.gate_script("measure/tools/green.sh", 1)
        link = self.tmp / path
        link.symlink_to("red.sh")
        gates = self.record_red_gate("./" + path, path)
        link.unlink()
        link.symlink_to("green.sh")
        self.commit("retarget the gate link")
        self.assert_refused(f"a test or a gate setting, or the spec: {path}", env=gates)

    def assert_gate_closes(self, gates: dict) -> None:
        self.commit("repair the named file")
        code, line, report = self.close(env=gates)
        self.assertEqual(code, 0, line)
        self.assertTrue((self.tmp / report["closed_on_green"]).is_file())

    def test_a_changed_gate_link_target_still_closes(self) -> None:
        target = "measure/tools/check.sh"
        self.gate_script(target, 2)
        (self.tmp / "measure/tools/verify.md").symlink_to("check.sh")
        gates = self.record_red_gate("./measure/tools/verify.md", target)
        self.gate_script(target, 1)
        self.assert_gate_closes(gates)

    def test_a_plain_document_read_by_a_gate_still_closes(self) -> None:
        path = "measure/tools/result.md"
        self.write("ci/run.sh", f"grep -qx pass {path}\n")
        self.write(path, "fail\n")
        gates = self.record_red_gate("bash ci/run.sh", path)
        self.write(path, "pass\n")
        self.assert_gate_closes(gates)

    def test_a_plain_script_in_a_record_folder_still_closes(self) -> None:
        path = "measure/runs/verify.sh"
        self.write(path, "exit 1\n")
        gates = self.record_red_gate("bash " + path, path)
        self.write(path, "exit 0\n")
        self.assert_gate_closes(gates)

    def test_gate_names_built_only_by_a_variable_or_glob_still_close(self) -> None:
        path = "measure/tools/verify.md"
        for command in ('name=verify; ./measure/tools/"$name".md', "./measure/tools/ver*.md"):
            with self.subTest(command=command):
                self.setUp()
                self.gate_script(path, 2)
                gates = self.record_red_gate(command, path)
                self.gate_script(path, 1)
                self.assert_gate_closes(gates)

    def other_card(self, *paths: str, tag: str = " (other) (track_id: other_20261220)") -> None:
        for path in paths:
            self.write(path, "print(9)\n")
        self.commit("other work" + tag)

    def two_cards(self) -> None:
        self.write("measure/tracks/other_20261220/plan.md", "# plan\n")
        self.write("src/lib.py", "x = 1\n")
        self.head1 = self.commit("this card adds lib")
        self.reviews(self.head1)

    def test_another_cards_commit_does_not_refuse(self) -> None:
        self.two_cards()
        self.failed(self.head1)
        self.other_card("src/theirs.py", "tests/test_theirs.py")
        self.repair()
        code, line, _ = self.close()
        self.assertEqual(code, 0, line)

    def test_another_cards_commit_on_a_file_of_this_card_refuses(self) -> None:
        self.two_cards()
        self.failed(self.head1)
        self.other_card("src/lib.py")
        self.repair()
        self.assert_refused("src/lib.py")

    def test_another_cards_commit_is_no_repair(self) -> None:
        self.two_cards()
        self.failed(self.head1)
        self.other_card("src/app.py")
        self.assert_refused("no named file changed")

    def test_a_failed_result_with_a_close_marker_is_no_receipt(self) -> None:
        # Review A F1 of 64ec7d8: a failed result that holds closed_on_green is not a receipt.
        # It must not be dropped, so the run checks it and refuses.
        self.failed(self.head1)
        self.failed(self.head1, name="phase-acceptance-marked", closed_on_green="old.json", criteria_all_pass=False)
        self.repair()
        self.assert_refused("criteria_all_pass")

    def test_a_second_close_run_at_one_head_passes(self) -> None:
        self.failed(self.head1)
        self.repair()
        code, line, _ = self.close()
        self.assertEqual(code, 0, line)
        self.commit("records")
        code, line, report = self.close()
        self.assertEqual(code, 0, line)
        self.assertIn("closed on green", line)
        self.assertEqual(len(self.written()), 1)

    def test_a_later_spec_change_asks_again(self) -> None:
        self.failed(self.head1, role="final-acceptance")
        self.repair()
        self.assertEqual(self.close(target="final-acceptance")[0], 0)
        self.write(f"measure/tracks/{TRACK}/spec.md", "new criterion\n")
        self.commit("new criterion")
        code, line, report = self.run_prereq(target="final-acceptance", phase="", env=self.passing_gates())
        self.assertEqual(code, 1, line)
        self.assertNotIn("closed on green", line)
        self.assertIsNone(report["closed_on_green"])

    def close_path(self, head: str) -> Path:
        return self.tmp / "measure" / "runs" / TRACK / f"phase-acceptance-close-{head[:8]}.json"

    def test_the_close_never_replaces_a_file_or_follows_a_link(self) -> None:
        other = '{"role": "review-c", "status": "pass"}'
        for kind in ("file", "link", "dangling link", "linked folder"):
            with self.subTest(kind=kind):
                self.git("reset", "-q", "--hard", self.head1)
                self.git("clean", "-qfdx")
                self.reviews(self.head1)
                self.failed(self.head1)
                head = self.repair()
                target = self.tools / f"{kind}.json"
                target.write_text(other, encoding="utf-8")
                if kind == "file":
                    self.close_path(head).write_text(other, encoding="utf-8")
                    kept = self.close_path(head)
                elif kind == "linked folder":
                    folder = self.close_path(head).parent
                    moved = self.tools / "run_folder"
                    folder.rename(moved)
                    folder.symlink_to(moved, target_is_directory=True)
                    kept = target
                else:
                    if kind == "dangling link":
                        target.unlink()
                    self.close_path(head).symlink_to(target)
                    kept = target
                code, line, _ = self.close()
                self.assertEqual(code, 1, line)
                if kind == "dangling link":
                    self.assertFalse(target.exists())
                else:
                    self.assertEqual(kept.read_text(encoding="utf-8"), other)
                if kind == "linked folder":
                    self.assertEqual(list(moved.glob("*-close-*.json")), [])
                    folder.unlink()

    def test_a_track_that_is_no_plain_id_refuses(self) -> None:
        for track in ("../../../escape", "a/b", "..", "/tmp/x"):
            with self.subTest(track=track):
                code, line, _ = self.run_prereq("--track", track, "--close-on-green")
                self.assertEqual(code, 2, line)
                self.assertIn("not a track id", line)

    def test_the_gate_export_and_closeout_routing_lines_stand(self) -> None:
        for name, line in (
            ("measure-orchestrator.md", "Export `PROJECT_LINT`, `PROJECT_CHECKS`, and `PROJECT_TESTS` in the same shell call.\n"),
            ("measure-final-acceptance.md", "The orchestrator will route to `measure-closeout` for\nthe archive move."),
        ):
            self.assertIn(line, (base.ROOT / "agents" / name).read_text(encoding="utf-8"), name)

    def test_a_close_that_leaves_a_test_file_out_refuses(self) -> None:
        both = "true tests/test_a.py tests/test_b.py --ignore=tests/old"
        # Each gate names the files, so --exclude can cut the file out of each one and the gates stay green.
        self.write("measure/gates.json", json.dumps({key: both for key in ("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS")}))
        for name in ("tests/test_a.py", "tests/test_b.py"):
            self.write(name, "\n")
        self.head1 = self.commit("committed gate")
        self.reviews(self.head1)
        self.failed(self.head1)
        self.repair()
        env = {"PROJECT_DEV_URL": ""}  # no gate command in the environment
        code, line, _ = self.run_prereq("--close-on-green", "--exclude", "tests/test_b.py", env=env)
        self.assertEqual(code, 1, line)
        self.assertIn("--exclude tests/test_b.py", line)
        self.assertEqual(self.written(), [])
        for label, extra, expected in (
            ("cut by hand", {"PROJECT_TESTS": "true tests/test_a.py --ignore=tests/old"}, "leaves out tests/test_b.py"),
            ("folder dropped", {"PROJECT_TESTS": "true"}, "leaves out tests/test_a.py"),
            ("new option", {"PROJECT_TESTS": f"{both} --deselect tests/test_b.py"}, "--deselect tests/test_b.py"),
            ("option in another gate", {"PROJECT_CHECKS": f"{both} --exclude=tests/test_b.py"}, "--exclude=tests/test_b.py"),
            ("runner variable", {"PYTEST_ADDOPTS": "--ignore=tests/test_b.py"}, "PYTEST_ADDOPTS"),
        ):
            with self.subTest(label=label):
                self.assert_refused(expected, env={**env, **extra})
        code, line, _ = self.close(env={**env, "PROJECT_TESTS": both})  # the committed command, its own option included
        self.assertEqual(code, 0, line)

    def test_a_close_with_no_track_base_refuses(self) -> None:
        self.write(f"measure/tracks/{TRACK}/plan.md", "# plan\n\n## Phase 1: Work\n- [x] Task 1.1: x\n")
        self.head1 = self.commit("plan with no base")
        self.reviews(self.head1)
        self.failed(self.head1)
        self.repair()
        self.assert_refused("no track base")

    def test_acceptor_text_names_the_fields(self) -> None:
        for name in ("measure-phase-acceptance.md", "measure-final-acceptance.md"):
            text = (base.ROOT / "agents" / name).read_text(encoding="utf-8")
            for field in ("criteria_all_pass", "machine_check_only", '"checks"', '"files"'):
                self.assertIn(field, text, name)


if __name__ == "__main__":
    unittest.main()
