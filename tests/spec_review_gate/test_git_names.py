"""Every script reads the names that git lists exactly: no strip, no quotes, no newline change."""

import subprocess
import sys
import tempfile
import shutil
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[2] / "skills" / "measure-orchestrator" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import measure_exclusions  # noqa: E402
import measure_interphase_checks  # noqa: E402
import measure_prereq  # noqa: E402

NAMES = {"src/line\nbreak.ts", "src/carriage\rreturn.ts", "src/ข้อมูล.ts", "src/trailing.ts ", 'src/"quoted".ts'}


class GitNamesTest(unittest.TestCase):
    def setUp(self) -> None:
        self.repo = Path(tempfile.mkdtemp(prefix="git_names_"))
        self.addCleanup(shutil.rmtree, self.repo, ignore_errors=True)
        self.git("init", "-q")
        self.base = self.commit("base")
        for name in NAMES:
            path = self.repo / name
            path.parent.mkdir(exist_ok=True)
            path.write_text("x\n", encoding="utf-8")
        self.commit("names")

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", str(self.repo), "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)
        return self.git("rev-parse", "HEAD")

    def test_the_role_gate_readers(self) -> None:
        checks = measure_interphase_checks
        head = self.git("rev-parse", "HEAD")
        self.assertEqual(checks.diff_names(self.repo, f"{self.base}..HEAD"), NAMES)
        self.assertEqual(set(checks.changed_files(self.repo, self.base)), NAMES)
        self.assertEqual(set(checks.committed_files(self.repo, self.base)), NAMES)
        self.assertEqual(checks.commit_paths(self.repo, head), NAMES)
        for name in NAMES:
            (self.repo / name).write_text("y\n", encoding="utf-8")
        self.assertEqual(checks.worktree_files(self.repo), NAMES)

    def test_a_git_warning_is_no_part_of_a_name(self) -> None:
        self.git("config", "core.autocrlf", "true")
        (self.repo / "src" / "trailing.ts ").write_text("y\n", encoding="utf-8")
        self.assertEqual(measure_interphase_checks.worktree_files(self.repo), {"src/trailing.ts "})

    def test_the_prereq_and_exclusion_readers(self) -> None:
        self.assertEqual(set(measure_prereq.product_paths(self.repo, "t", self.base, "HEAD")), NAMES)
        listed = measure_exclusions.git(self.repo, "ls-tree", "-r", "--name-only", "-z", "HEAD")
        self.assertEqual({name for name in listed.split("\0") if name}, NAMES)


if __name__ == "__main__":
    unittest.main()
