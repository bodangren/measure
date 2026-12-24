"""The flake rule of the prerequisite check.

A test that fails in the full gate run, passes alone two times, and one more full
gate run that exits 0, does not fail the gate. Anything else stays red.
"""

from __future__ import annotations

import os
import sys
import unittest

import test_prereq as base  # a module import, so its cases do not run again here

sys.path.insert(0, str(base.SCRIPT.parent))
import measure_flake  # noqa: E402

NAME = "tests/test_app.py::test_flaky"
REGISTRY = "measure/tech-debt.md"
HEADER = (
    "# Tech Debt Registry\n\n"
    "| Date | Track | Item | Severity | Status | Notes |\n"
    "|------|-------|------|----------|--------|-------|\n"
)
ROWS = (
    "| 2026-01-01 | t | A \\|\\| B | Low | Open | still unresolved |\n"
    "| 2026-01-01 | t | a `|| true` suffix | Low | Resolved | done |\n"
)


class FlakeRuleTest(unittest.TestCase):
    git = base.PrereqTest.git
    write = base.PrereqTest.write
    commit = base.PrereqTest.commit
    result = base.PrereqTest.result
    all_reviews = base.PrereqTest.all_reviews
    run_prereq = base.PrereqTest.run_prereq
    gate_runner = base.PrereqTest.gate_runner

    def setUp(self) -> None:
        base.PrereqTest.setUp(self)
        self.all_reviews(self.head1)

    def counted(self, name: str, fails: str, output: str = f"FAILED {NAME}") -> str:
        """A command that logs each run and exits 1 on the runs that `fails` matches."""
        log = self.tools / name
        return (f"echo run >> {log}; n=$(wc -l < {log}); case $n in {fails}) "
                f"echo '{output}'; seq 1 99; exit 1;; esac")

    def runs(self, name: str) -> int:
        log = self.tools / name
        return len(log.read_text().splitlines()) if log.exists() else 0

    def flake(self, full: str, alone: str, name: str = NAME) -> tuple[int, str, dict]:
        runner, _log = self.gate_runner()
        env = {"PROJECT_LINT": "true", "PROJECT_CHECKS": "true", "PROJECT_TESTS": full}
        return self.run_prereq("--flake-test", name, "--flake-command", alone, env=env, runner=runner)

    def registry(self) -> bytes:
        return (self.tmp / REGISTRY).read_bytes()

    def test_counted_flake_passes_and_appends_one_row(self) -> None:
        self.write(REGISTRY, HEADER + ROWS)
        before = self.registry()
        code, line, report = self.flake(self.counted("full", "1"), self.counted("alone", "none"))
        self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)
        self.assertEqual((self.runs("full"), self.runs("alone")), (2, 2))
        after = self.registry()
        self.assertTrue(after.startswith(before), after)
        added = after[len(before):].decode()
        self.assertEqual(added.count("\n"), 1, added)
        self.assertIn(NAME, added)
        self.assertIn("| Low | Open |", added)
        self.assertNotIn("needs its own fix card", self.last_stdout)
        self.assertEqual(report["machine_checks"]["status"], "pass")
        # The second full run is a normal pass of PROJECT_TESTS, so the next check reuses it.
        code, line, _ = self.flake(self.counted("full", "1"), self.counted("alone", "none"))
        self.assertEqual((code, line, self.runs("full")), (0, "PREREQ PASS", 2), self.last_stdout)
        self.assertNotIn("add this row by hand", self.last_stdout)

    def test_everything_else_stays_red(self) -> None:
        cases = {
            "the second full run fails": ("1|2", "none", f"FAILED {NAME}", NAME),
            "the second run alone fails": ("1", "2", f"FAILED {NAME}", NAME),
            "the output names a longer test": ("1", "none", f"FAILED {NAME}_two", NAME),
            "the output names a test of another class": ("1", "none", "FAILED Other::test_flaky", "test_flaky"),
            "the output names another test": ("1", "none", "FAILED tests/test_app.py::test_other", NAME),
            "a spaced name starts a longer name": ("1", "none", "x renders the header twice", "renders the header"),
        }
        self.write(REGISTRY, HEADER + ROWS)
        for index, (label, (full, alone, output, name)) in enumerate(cases.items()):
            with self.subTest(label):
                before = self.registry()
                code, line, _ = self.flake(self.counted(f"full{index}", full, output),
                                           self.counted(f"alone{index}", alone), name)
                self.assertEqual(code, 1, self.last_stdout)
                self.assertTrue(line.startswith("PREREQ FAIL:"), line)
                self.assertEqual(self.registry(), before)

    def test_a_run_alone_that_changes_source_stays_red(self) -> None:
        self.write(REGISTRY, HEADER)
        code, line, _ = self.flake(self.counted("full", "1"), "echo x >> src/app.py")
        self.assertEqual(code, 1, self.last_stdout)
        self.assertIn("dirty", line)
        self.assertEqual((self.runs("full"), self.registry()), (1, HEADER.encode()))

    def test_part_of_a_node_test_name_stays_red(self) -> None:
        # The shape of the failed-test list of `node --test`: the only failed test is valid+retry.
        self.write(REGISTRY, HEADER)
        output = "Failed tests:\n\n\u2716 valid+retry (0.912ms)\n  AssertionError [ERR_ASSERTION]"
        code, line, _ = self.flake(self.counted("full", "1", output), "true", "valid")
        self.assertEqual(code, 1, self.last_stdout)
        self.assertIn("does not name valid as a whole name", self.last_stdout)
        self.assertEqual((self.runs("full"), self.registry()), (1, HEADER.encode()))

    def test_a_failure_line_must_hold_the_whole_name(self) -> None:
        node = "tests/test_app.py::test_flaky"
        whole = [
            ("valid", "\u2716 valid (0.9ms)"),
            ("valid", "not ok 2 - valid"),
            ("renders the header", "  \u2715 renders the header (5 ms)"),
            ("Suite \u203a renders", "  \u25cf Suite \u203a renders"),
            ("src/a.test.ts > Suite > valid", " FAIL  src/a.test.ts > Suite > valid"),
            (node, f"FAILED {node} - AssertionError: x"),
            (node, f"{node} FAILED                [ 50%]"),
            ("test_flaky", "FAIL: test_flaky (tests.test_app.T.test_flaky)"),
            ("TestFlaky", "    --- FAIL: TestFlaky (0.00s)"),
            ("tests::flaky", "test tests::flaky ... FAILED"),
            ("valid", "\x1b[31m\u2716 valid\x1b[0m (1ms)\r"),
        ]
        part = [("valid", f"\u2716 {longer} (1ms)") for longer in (
            "valid+retry", "valid[2]", "valid.other", "valid-x", "valid retry", "retry valid", "valid (retry)", "valid: x", "valid, twice")]
        part += [
            ("valid", "  \u25cf Suite \u203a valid"),
            ("valid", " FAIL  src/a.test.ts > valid"),
            ("valid", "not ok 1 - valid - when empty"),
            ("valid", "FAIL: valid (retry)"),
            ("valid", "\u2714 valid (1ms)"),
            ("valid", "valid"),
            ("test_flaky", f"FAILED {node}"),
            (node, f"FAILED {node}[case-1]"),
            (node, f"{node} PASSED"),
        ]
        for name, output in whole:
            with self.subTest(output=output):
                self.assertTrue(measure_flake.names_test(f"a\n{output}\nb", name))
        for name, output in part:
            with self.subTest(output=output):
                self.assertFalse(measure_flake.names_test(f"a\n{output}\nb", name))

    def test_the_state_is_checked_after_each_run_alone(self) -> None:
        self.write(REGISTRY, HEADER)
        log = self.tools / "alone"
        # The first run edits a source file. A second run would restore it.
        alone = (f"echo run >> {log}; if [ $(wc -l < {log}) = 1 ]; then echo x >> src/app.py; "
                 "else git checkout -q src/app.py; fi")
        code, line, _ = self.flake(self.counted("full", "1"), alone)
        self.assertEqual(code, 1, self.last_stdout)
        self.assertIn("dirty", line)
        self.assertEqual((self.runs("alone"), self.runs("full"), self.registry()), (1, 1, HEADER.encode()))

    @unittest.skipIf(os.geteuid() == 0, "root writes a read-only file")
    def test_a_read_only_registry_prints_the_row_and_a_reuse_says_so(self) -> None:
        self.write(REGISTRY, HEADER)
        (self.tmp / REGISTRY).chmod(0o444)
        for attempt in ("the counted flake", "the reused pass"):
            with self.subTest(attempt):
                code, line, _ = self.flake(self.counted("full", "1"), "true")
                self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)
                self.assertIn("add this row by hand", self.last_stdout)
                self.assertIn(f"| `{NAME}` flaky in PROJECT_TESTS |", self.last_stdout)
                self.assertEqual((self.runs("full"), self.registry()), (2, HEADER.encode()))

    def test_full_or_unknown_registry_is_not_written(self) -> None:
        full = HEADER + "".join(f"| 2026-01-01 | t | item {i} | Low | Resolved | x |\n" for i in range(46))
        self.assertEqual(full.count("\n"), 50)
        for index, (label, text) in enumerate({
            "at the line cap": full,
            "no table": "# Tech Debt Registry\n\n- a note\n",
            "text after the table": HEADER + "\nSee the archive.\n",
            "an unknown column": "| Date | Item | Owner | Status |\n|---|---|---|---|\n",
        }.items()):
            with self.subTest(label):
                self.write(REGISTRY, text)
                code, line, _ = self.flake(self.counted(f"full{index}", "1"), "true")
                self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)
                self.assertEqual(self.registry(), text.encode())
                self.assertIn("add this row by hand", self.last_stdout)
                self.assertIn(f"`{NAME}`", self.last_stdout)
                (self.tmp / ".git" / "measure-project-tests.json").unlink()

    def test_open_row_for_the_test_asks_for_a_fix_card(self) -> None:
        text = HEADER + f"| 2026-01-01 | t | `{NAME}` is flaky | Low | Open | x |\n"
        self.write(REGISTRY, text)
        code, line, _ = self.flake(self.counted("full", "1"), "true")
        self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)
        self.assertIn("needs its own fix card", self.last_stdout)
        self.assertTrue(self.registry().startswith(text.encode()))

    def test_a_name_in_another_cell_is_no_open_row(self) -> None:
        text = HEADER + f"| 2026-01-01 | other | unrelated item | Low | Open | quotes `{NAME}` |\n"
        self.write(REGISTRY, text)
        code, line, _ = self.flake(self.counted("full", "1"), "true")
        self.assertEqual((code, line), (0, "PREREQ PASS"), self.last_stdout)
        self.assertNotIn("needs its own fix card", self.last_stdout)
        self.assertIn(f"| `{NAME}` flaky in PROJECT_TESTS |".encode(), self.registry())

    def test_one_flake_flag_alone_is_a_usage_error(self) -> None:
        code, line, _ = self.run_prereq("--flake-test", NAME)
        self.assertEqual(code, 2, line)
        self.assertIn("--flake-command", line)


if __name__ == "__main__":
    unittest.main()
