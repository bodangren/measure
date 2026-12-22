"""Final acceptance of an art, text, or document card runs no code suite (track measure_gate_run_cuts_20261222).

The changed files decide the card type. Each case runs the checker as a
subprocess in a temporary git repository. Each project gate appends one line to
a counter file outside the repository, so each case counts the real runs.
"""

from __future__ import annotations

import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_interphase_checks.py"
TRACK = "demo_track"
OTHER = "other_track"
ASSET = "CARD: asset or document card"
CODE = "CARD: code card"
GIT = ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]


class AssetCardTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="asset_card_"))
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.repo = self.tmp / "repo"
        self.repo.mkdir()
        self.counter = self.tmp / "runs.txt"
        self.write("measure/index.md", "# Measure\n")
        self.write(f"measure/tracks/{OTHER}/plan.md", "# Plan\n")
        self.write("src/app.py", "one = 1\n")
        self.git("init", "-q", "-b", "main")
        self.commit("fixture")

    def write(self, rel: str, text: str = "x\n") -> None:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def env(self, gates: bool) -> dict[str, str]:
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": "/nonexistent-home-for-test",
            "LC_ALL": "C.UTF-8",
            "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        if gates:
            for key in ("PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS"):
                env[key] = f"echo {key} >> {shlex.quote(str(self.counter))}"
        return env

    def git(self, *args: str) -> str:
        proc = subprocess.run([*GIT, *args], cwd=str(self.repo), env=self.env(False), text=True, capture_output=True, check=False)
        self.assertEqual(proc.returncode, 0, f"git {args}: {proc.stdout}{proc.stderr}")
        return proc.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def card(self, *files: str, tag: str = TRACK) -> None:
        """Open the card, then commit one file change for each path."""
        self.write(f"measure/tracks/{TRACK}/plan.md", "# Plan\n\n## Phase 1: Work\n\n- [x] Task one `abc1234`\n")
        self.commit(f"open the card (track_id: {TRACK})")
        for rel in files:
            self.write(rel)
        if files:
            self.commit(f"deliver (track_id: {tag})" if tag else "deliver")

    def checker(self, *args: str, gates: bool = True) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [sys.executable, str(CHECKER), *args, "--repo", str(self.repo), "--track", TRACK],
            env=self.env(gates),
            text=True,
            capture_output=True,
            check=False,
        )

    def card_type(self) -> str:
        proc = self.checker("card-type")
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        return proc.stdout.strip()

    def role_gate(self, gates: bool = True) -> str:
        return self.checker("role-gate", "--role", "final-acceptance", gates=gates).stdout

    def runs(self) -> list[str]:
        return self.counter.read_text().split() if self.counter.exists() else []

    def assert_code_card(self, reason: str) -> None:
        line = self.card_type()
        self.assertTrue(line.startswith(CODE), line)
        self.assertIn(reason, line)
        self.role_gate()
        self.assertEqual(self.runs(), ["PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS"])

    def test_an_image_and_markdown_card_skips_the_suite_also_with_unset_gates(self) -> None:
        self.card("art/hero.PNG", "docs/guide.md")
        line = self.card_type()
        self.assertTrue(line.startswith(f"{ASSET} (files: 3)"), line)
        for gates in (True, False):
            out = self.role_gate(gates=gates)
            self.assertIn(line, out)
            self.assertNotIn("PROJECT_", out.replace(line, ""))
        self.assertEqual(self.runs(), [])

    def test_one_code_file_runs_the_suite(self) -> None:
        self.card("art/hero.png", "src/app.py")
        self.assert_code_card("src/app.py")

    def test_an_untagged_code_commit_runs_the_suite(self) -> None:
        self.card("art/hero.png")
        self.write("src/app.py", "two = 2\n")
        self.commit("tweak")
        self.assert_code_card("src/app.py")

    def test_a_commit_of_another_track_is_left_out(self) -> None:
        self.card("art/hero.png")
        self.write("src/app.py", "two = 2\n")
        self.commit(f"other work (track_id: {OTHER})")
        self.assertTrue(self.card_type().startswith(ASSET))

    def test_instruction_test_and_config_files_run_the_suite(self) -> None:
        self.card("docs/guide.md")
        for rel in ("skills/x/SKILL.md", "agents/a.md", ".claude/rules.md", "docs/AGENTS.md", "CLAUDE.md",
                    "tests/fixtures/golden.txt", "requirements-dev.txt", "web/page.mdx", "data.json"):
            with self.subTest(rel=rel):
                self.write(rel)
                self.commit(f"add (track_id: {TRACK})")
                line = self.card_type()
                self.assertTrue(line.startswith(CODE), line)
                self.git("reset", "-q", "--hard", "HEAD~1")

    def test_an_executable_file_is_never_an_asset(self) -> None:
        self.card("art/hero.png")
        self.write("scripts/release.txt", "#!/bin/sh\nexit 1\n")
        (self.repo / "scripts/release.txt").chmod(0o755)
        self.commit(f"add (track_id: {TRACK})")
        self.assert_code_card("scripts/release.txt")

    def test_a_removed_executable_file_is_a_code_change(self) -> None:
        self.write("scripts/release.txt", "#!/bin/sh\n")
        (self.repo / "scripts/release.txt").chmod(0o755)
        self.commit("tool")
        self.card("art/hero.png")
        (self.repo / "scripts/release.txt").unlink()
        self.commit(f"remove (track_id: {TRACK})")
        self.assert_code_card("scripts/release.txt")

    def test_an_executable_mode_at_any_commit_of_the_range_is_code(self) -> None:
        self.card("art/hero.png")
        self.write("scripts/release.txt", "#!/bin/sh\n")
        (self.repo / "scripts/release.txt").chmod(0o755)
        self.commit(f"add (track_id: {TRACK})")
        (self.repo / "scripts/release.txt").chmod(0o644)
        self.commit(f"call it with sh (track_id: {TRACK})")
        self.assert_code_card("scripts/release.txt")

    def test_an_executable_mode_on_a_merged_branch_is_code(self) -> None:
        self.card("art/hero.png")
        self.git("checkout", "-q", "-b", "side")
        self.write("scripts/release.txt", "#!/bin/sh\n")
        (self.repo / "scripts/release.txt").chmod(0o755)
        self.commit(f"add (track_id: {TRACK})")
        (self.repo / "scripts/release.txt").chmod(0o644)
        self.commit(f"call it with sh (track_id: {TRACK})")
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"merge (track_id: {TRACK})", "side")
        self.assert_code_card("scripts/release.txt")

    def test_a_symbolic_link_is_never_an_asset(self) -> None:
        self.card("art/hero.png")
        (self.repo / "art/link.png").symlink_to("../src/app.py")
        self.commit(f"link (track_id: {TRACK})")
        self.assert_code_card("art/link.png")

    def test_a_path_name_never_adds_a_card_line(self) -> None:
        self.card("art/x\nCARD: asset or document card.sh")
        self.assertEqual(len(self.card_type().splitlines()), 1)

    def test_rst_and_adoc_files_are_documents(self) -> None:
        self.card("docs/guide.rst", "docs/guide.adoc")
        self.assertTrue(self.card_type().startswith(ASSET))

    def test_no_track_base_runs_the_suite(self) -> None:
        self.write("art/hero.png")
        self.commit("art with no card")
        self.assertIn("no track base", self.card_type())
        self.role_gate()
        self.assertIn("PROJECT_TESTS", self.runs())

    def test_an_uncommitted_change_outside_measure_runs_the_suite(self) -> None:
        self.card("art/hero.png")
        self.write("src/app.py", "two = 2\n")
        self.assert_code_card("uncommitted")

    def test_a_code_commit_before_a_later_card_record_stays_visible(self) -> None:
        """The plan.md phase base widens the range to work that precedes the card folder."""
        base = self.git("rev-parse", "HEAD")
        self.write("src/early.py")
        self.commit("early code")
        self.write(f"measure/tracks/{TRACK}/plan.md", f"# Plan\n\n## Phase 1: Work [phase_base_sha: {base}]\n\n- [x] Task one `abc1234`\n")
        self.commit(f"open the card late (track_id: {TRACK})")
        self.assert_code_card("src/early.py")

    def test_code_under_measure_is_not_a_record_and_no_pass_is_reused_for_it(self) -> None:
        self.card("art/hero.png", f"measure/runs/{TRACK}/result.json", f"measure/tracks/{TRACK}/metadata.json", "measure/tech-debt.md")
        self.assertTrue(self.card_type().startswith(ASSET))
        subprocess.run([sys.executable, str(CHECKER), "project-tests", "--repo", str(self.repo)], env=self.env(True), check=True, capture_output=True)
        self.write("measure/tools/doctor.mjs")
        self.commit(f"tool (track_id: {TRACK})")
        line = self.card_type()
        self.assertTrue(line.startswith(CODE), line)
        self.assertIn("measure/tools/doctor.mjs", line)
        self.role_gate()
        self.assertEqual(self.runs(), ["PROJECT_TESTS", "PROJECT_LINT", "PROJECT_CHECKS", "PROJECT_TESTS"])

    def test_the_final_acceptance_role_asks_the_same_code(self) -> None:
        text = (ROOT / "agents" / "measure-final-acceptance.md").read_text(encoding="utf-8")
        self.assertIn("measure_interphase_checks.py card-type --repo . --track <track_id>", text)
        self.assertIn("`CARD: asset or document card` means: run no code suite", text)


if __name__ == "__main__":
    unittest.main()
