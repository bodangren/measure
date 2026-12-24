"""`PROJECT_TESTS` reuses an earlier pass (track measure_gate_run_cuts_20261222).

A green run records the commit and the final command in the git common folder.
A later call reuses it only when the command is the same, the tree diff since
that commit lists only `measure/` paths, and the work tree is clean outside
`measure/`. Each case runs the checker as a subprocess in a temporary git
repository. The suite appends one line to a counter file outside the
repository, so each case counts the real runs.
"""

from __future__ import annotations

import fnmatch
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_interphase_checks.py"
FINAL_ROLE = ROOT / "agents" / "measure-final-acceptance.md"
TRACK = "demo_track"
REUSED = "PROJECT_TESTS: PASS reused from "
GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


class ProjectTestsReuseTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="project_tests_reuse_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.counter = self.tmp / "runs.txt"
        self.command = f"echo run >> {shlex.quote(str(self.counter))}"
        self.write("measure/index.md", "# Measure\n")
        self.write("measure/tracks.md", "# Tracks\n")
        self.write(f"measure/tracks/{TRACK}/plan.md", "# Plan\n")
        self.write("src.txt", "one\n")
        self.git("init", "-q", "-b", "main")
        self.commit("fixture")

    def write(self, rel: str, text: str, repo: Path | None = None) -> None:
        path = (repo or self.repo) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def env(self, command: str) -> dict[str, str]:
        return {
            "PATH": "/usr/bin:/bin",
            "HOME": "/nonexistent-home-for-test",
            "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PROJECT_TESTS": command,
        }

    def git(self, *args: str, repo: Path | None = None) -> str:
        proc = subprocess.run([*GIT, *args], cwd=str(repo or self.repo), env=self.env(""), text=True, capture_output=True, check=False)
        self.assertEqual(proc.returncode, 0, f"git {args}: {proc.stdout}{proc.stderr}")
        return proc.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def checker(self, *args: str, command: str | None = None, repo: Path | None = None) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CHECKER), *args, "--repo", str(repo or self.repo)],
            env=self.env(self.command if command is None else command),
            text=True,
            capture_output=True,
            check=False,
        )

    def project_tests(self, *extra: str, **kwargs) -> str:
        proc = self.checker("project-tests", *extra, **kwargs)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc.stdout

    def runs(self) -> int:
        return len(self.counter.read_text().splitlines()) if self.counter.exists() else 0

    def first_pass(self) -> str:
        head = self.git("rev-parse", "HEAD")
        self.assertNotIn(REUSED, self.project_tests())
        self.assertEqual(self.runs(), 1)
        return head

    def assert_runs_again(self, **kwargs) -> None:
        self.assertNotIn(REUSED, self.project_tests(**kwargs))
        self.assertEqual(self.runs(), 2)

    def test_untracked_entries_in_records(self) -> None:
        with mock.patch.object(sys, "path", [str(CHECKER.parent), *sys.path]):
            import measure_interphase_checks as checks

        for kind in ("executable", "executable without fileMode", "link", "nested repo"):
            with self.subTest(kind=kind):
                self.setUp()
                self.git("config", "core.fileMode", "false" if "without" in kind else "true")
                rel = "measure/runs/x/run.sh"
                path = self.repo / rel
                path.parent.mkdir(parents=True)
                if kind == "link":
                    path.symlink_to("../../index.md")
                elif kind == "nested repo":
                    self.git("init", "-q", rel)
                else:
                    self.write(rel, "#!/bin/sh\n")
                    path.chmod(0o755)
                self.assertEqual(self.git("status", "--porcelain", "-uall"), "?? " + rel + ("/" if kind == "nested repo" else ""))
                self.assertFalse(checks.clean_outside_measure(self.repo))

    def test_records_and_unchanged_tools_allow_reuse(self) -> None:
        self.write("measure/archive/tool", "#!/bin/sh\n")
        (self.repo / "measure/archive/tool").chmod(0o755)
        (self.repo / "measure/archive/link").symlink_to("tool")
        self.write(".gitignore", "measure/ignored\n")
        self.commit("tools")
        head = self.first_pass()
        for suffix in ("json", "log", "md"):
            self.write(f"measure/runs/x/result.{suffix}", "{}\n")
        self.write("measure/ignored", "#!/bin/sh\n")
        (self.repo / "measure/ignored").chmod(0o755)
        self.assertIn(REUSED + head, self.project_tests())
        self.assertEqual(self.runs(), 1)

    def test_untracked_executable_prevents_reuse_and_recording(self) -> None:
        for mode in ("true", "false"):
            with self.subTest(fileMode=mode):
                self.setUp()
                self.git("config", "core.fileMode", mode)
                head = self.first_pass()
                record = self.repo / self.git("rev-parse", "--git-common-dir") / "measure-project-tests.json"
                before = json.loads(record.read_bytes())
                self.assertEqual(before[0]["commit"], head)
                rel = "measure/runs/x/run.sh"
                self.write(rel, "#!/bin/sh\n")
                (self.repo / rel).chmod(0o755)
                self.assertEqual(self.git("status", "--porcelain", "-uall"), "?? " + rel)
                output = self.project_tests()
                self.assertEqual(self.runs(), 2, output)
                self.assertNotIn(REUSED, output)
                self.assertIn("PROJECT_TESTS pass not recorded", output)
                self.assertEqual(json.loads(record.read_bytes()), before)

    def test_untracked_executable_pass_not_recorded_names_the_entry(self) -> None:
        """D1.2 / Review C F3: the not-recorded line names the untracked entry, not HEAD moved."""
        head = self.first_pass()
        rel = "measure/runs/x/run.sh"
        self.write(rel, "#!/bin/sh\n")
        (self.repo / rel).chmod(0o755)
        output = self.project_tests()
        self.assertEqual(self.runs(), 2, output)
        self.assertIn("PROJECT_TESTS pass not recorded", output)
        self.assertIn(rel, output)
        self.assertNotIn("HEAD moved", output)

    def test_close_result_size_limit_constant(self) -> None:
        """D1.1: one shared size limit constant."""
        with mock.patch.object(sys, "path", [str(CHECKER.parent), *sys.path]):
            import measure_interphase_checks as mic

        self.assertEqual(getattr(mic, "CLOSE_RESULT_SIZE_LIMIT", None), 1_048_576)

    def test_untracked_executable_above_limit_returns_false_without_reading_whole_file(self) -> None:
        """D1.1: an executable above the limit returns false before hashing, no whole-file read."""
        with mock.patch.object(sys, "path", [str(CHECKER.parent), *sys.path]):
            import measure_interphase_checks as mic

        limit = 1_048_576
        rel = "measure/runs/x/big.sh"
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"#!/bin/sh\n" + b"x" * (limit + 1))
        path.chmod(0o755)
        self.assertEqual(self.git("status", "--porcelain", "-uall"), "?? " + rel)

        real_read = Path.read_bytes
        read_calls: list[str] = []

        def seen(self_path: Path) -> bytes:
            read_calls.append(str(self_path))
            return real_read(self_path)

        with mock.patch.object(Path, "read_bytes", seen):
            self.assertFalse(mic.untracked_record(self.repo, rel))
        self.assertNotIn(str(path), read_calls)

    def test_recorded_executable_at_limit_stays_clean(self) -> None:
        """D1.1 keep-passing: a recorded executable at the limit is recognized."""
        with mock.patch.object(sys, "path", [str(CHECKER.parent), *sys.path]):
            import measure_interphase_checks as mic

        limit = 1_048_576
        small_rel = "measure/runs/x/small.sh"
        small = self.repo / small_rel
        small.parent.mkdir(parents=True, exist_ok=True)
        small.write_bytes(b"y" * limit)
        small.chmod(0o755)
        data = b"y" * limit
        self.assertIsNone(mic.record_close_result(self.repo, small_rel, data))
        self.assertTrue(mic.untracked_record(self.repo, small_rel))

    def test_record_close_result_refuses_over_limit_and_keeps_record(self) -> None:
        """D1.1: record_close_result refuses data above the limit and leaves the record unchanged."""
        with mock.patch.object(sys, "path", [str(CHECKER.parent), *sys.path]):
            import measure_interphase_checks as mic

        limit = 1_048_576
        record = self.repo / self.git("rev-parse", "--git-common-dir") / mic.CLOSE_RESULT_RECORD
        small_rel = "measure/runs/x/ok.sh"
        small_data = b"small"
        self.assertIsNone(mic.record_close_result(self.repo, small_rel, small_data))
        before = json.loads(record.read_bytes())

        big_rel = "measure/runs/x/big.sh"
        big_data = b"z" * (limit + 1)
        problem = mic.record_close_result(self.repo, big_rel, big_data)
        self.assertIsNotNone(problem)
        self.assertIn(str(limit), str(problem))
        self.assertEqual(json.loads(record.read_bytes()), before)

    def test_reuse_after_a_measure_only_commit(self) -> None:
        recorded = self.first_pass()
        self.write("measure/runs/demo_track/result.json", "{}\n")
        self.commit("record")
        self.write("measure/untracked.md", "note\n")
        self.assertIn(REUSED + recorded, self.project_tests())
        self.assertEqual(self.runs(), 1)

    def test_run_again_after_a_product_change(self) -> None:
        self.first_pass()
        self.write("src.txt", "two\n")
        self.commit("product")
        self.assert_runs_again()

    def test_run_again_after_an_edit_inside_a_merge_resolution(self) -> None:
        self.first_pass()
        self.git("checkout", "-q", "-b", "side")
        self.write("measure/side.md", "side\n")
        self.commit("side record")
        self.git("checkout", "-q", "main")
        self.write("measure/main.md", "main\n")
        self.commit("main record")
        self.git("merge", "-q", "--no-ff", "--no-commit", "side")
        self.write("src.txt", "edited in the merge\n")
        self.commit("merge")
        self.assert_runs_again()

    def test_run_again_on_a_dirty_file(self) -> None:
        self.first_pass()
        self.write("src.txt", "dirty\n")
        self.assert_runs_again()

    def test_run_again_on_an_untracked_file(self) -> None:
        self.first_pass()
        self.git("config", "status.showUntrackedFiles", "no")
        self.write("new/test_new.py", "x = 1\n")
        self.assert_runs_again()

    def test_run_again_on_a_changed_command(self) -> None:
        self.first_pass()
        self.assert_runs_again(command=self.command + " && true")

    def test_run_again_through_another_runner(self) -> None:
        runners = []
        for name in ("first.sh", "second.sh"):
            runner = self.tmp / name
            runner.write_text('#!/bin/sh\nexec /bin/sh "$@"\n', encoding="utf-8")
            runner.chmod(0o755)
            runners.append(str(runner))
        for runner in (runners[0], runners[1]):
            self.assertNotIn(REUSED, self.project_tests("--runner", runner))
        self.assertIn(REUSED, self.project_tests("--runner", runners[0]))
        self.assertNotIn(REUSED, self.project_tests())
        self.assertEqual(self.runs(), 3)

    def test_a_reuse_with_an_unreadable_registry_still_prints_its_row(self) -> None:
        recorded = self.first_pass()
        record_path = Path(self.git("rev-parse", "--git-common-dir")) / "measure-project-tests.json"
        record_path = (self.repo / record_path).resolve()
        records = json.loads(record_path.read_text(encoding="utf-8"))
        records[0]["flake_row"] = "| 2026-12-24 | t | i | Low | Open | n |"
        record_path.write_text(json.dumps(records), encoding="utf-8")
        self.write(f"measure/runs/{TRACK}/result.json", "{}\n")
        self.commit("record")
        registry = self.repo / "measure" / "tech-debt.md"
        registry.write_text("| Date | Track |\n", encoding="utf-8")
        registry.chmod(0o000)
        try:
            output = self.project_tests()
        finally:
            registry.chmod(0o644)
        self.assertIn(REUSED + recorded, output)
        self.assertIn("cannot read", output)
        self.assertIn("| 2026-12-24 | t | i | Low | Open | n |", output)
        self.assertEqual(self.runs(), 1)

    def test_a_file_that_git_hides_stops_the_reuse_and_the_record(self) -> None:
        for flag in ("--assume-unchanged", "--skip-worktree"):
            with self.subTest(flag=flag):
                self.setUp()
                self.first_pass()
                self.git("update-index", flag, "src.txt")
                self.write("src.txt", "hidden change\n")
                self.assertNotIn(REUSED, self.project_tests())
                self.assertNotIn(REUSED, self.project_tests())
                self.assertEqual(self.runs(), 3)

    def test_failed_run_records_nothing(self) -> None:
        flag = self.tmp / "flag"
        command = f"{self.command} && test -f {shlex.quote(str(flag))}"
        proc = self.checker("project-tests", command=command)
        self.assertEqual(proc.returncode, 1, proc.stdout)
        self.assertIn("FAIL: PROJECT_TESTS failed", proc.stdout)
        flag.touch()
        self.assert_runs_again(command=command)

    def test_pass_on_a_dirty_tree_records_nothing(self) -> None:
        self.write("src.txt", "dirty\n")
        self.assertIn("not recorded", self.project_tests())
        self.git("checkout", "-q", "--", "src.txt")
        self.assert_runs_again()

    def test_pass_with_a_moved_head_records_nothing(self) -> None:
        command = f"{self.command} && {shlex.join(GIT)} commit -q --allow-empty -m during"
        self.assertIn("not recorded", self.project_tests(command=command))
        self.assert_runs_again(command=command)

    def test_a_second_worktree_reuses_the_pass(self) -> None:
        recorded = self.first_pass()
        other = self.tmp / "other"
        self.git("worktree", "add", "-q", "-b", "other", str(other))
        self.assertIn(REUSED + recorded, self.project_tests(repo=other))
        self.assertEqual(self.runs(), 1)

    def test_role_gates_reuse_the_pass(self) -> None:
        recorded = self.first_pass()
        for role in ("adversarial-testing", "final-acceptance"):
            proc = self.checker("role-gate", "--role", role, "--track", TRACK)
            self.assertIn(REUSED + recorded, proc.stdout, role)
        self.assertEqual(self.runs(), 1)

    def test_final_acceptance_role_calls_the_command_and_may_run_it(self) -> None:
        text = FINAL_ROLE.read_text(encoding="utf-8")
        self.assertIn("measure_interphase_checks.py project-tests --repo .", text)
        command = "python3 /h/.agents/skills/measure-orchestrator/scripts/measure_interphase_checks.py project-tests --repo . --exclude tests/a.py"
        rules = []
        for line in text.split("\n---\n", 1)[0].splitlines():
            key, _, value = line.strip().lstrip("- ").partition(": ")
            if key == "action":
                rules.append([value])
            elif key in ("resource", "effect"):
                rules[-1].append(value.strip('"'))
        effects = [effect for action, pattern, effect in rules if action == "shell" and fnmatch.fnmatchcase(command, pattern)]
        self.assertEqual(effects[-1:], ["allow"])


if __name__ == "__main__":
    unittest.main()
