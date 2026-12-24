"""Heavy-run wrapper and exclude tests for `role-gate` (track role_gate_heavy_run_20261118).

The gate runs each gate command through a heavy-run wrapper when one is set.
The wrapper resolves in this order: `--runner <path>`, the `MEASURE_HEAVY_RUN`
env var, then `heavy-run.sh` on PATH. With no wrapper, the gate runs the
command directly and prints one note line. The wrapper takes the gate shell
string with `-c` and returns the command exit code.

`--exclude <file>` is repeatable. Each excluded file stays out of the gate
test run. A gate command that names no matching test file fails closed
instead of running the file. Each excluded file prints one INFO line.

Each case runs the checker of the repository as a subprocess in a temporary
git repository with a jr-green fixture (an `[x]` plan task with a SHA, a
Green commit past the baseline, and a valid result block). Each subprocess
gets an explicit environment, so no host gate variable reaches it.
"""

from __future__ import annotations

import os
import shlex
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECKER = ROOT / "skills" / "measure-orchestrator" / "scripts" / "measure_interphase_checks.py"

TRACK = "demo_track"
PHASE = "Phase S1: Fixture"
PASS_LINE = "PASS: jr-green gate passed"
NO_WRAPPER_NOTE = "INFO: no heavy-run wrapper found; running gate commands directly"

BLOCK_LINES = [
    "MEASURE_AGENT_RESULT",
    "role: jr-green",
    "status: complete",
    f"track: {TRACK}",
    "phase: Phase S1: Fixture",
    "commits: abc1234",
    "tests_run: true: pass",
    "files_changed: src.txt",
    "plan_updates: none",
    "known_failures: none",
    "handoff: none",
]


def clean_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    """Build an explicit environment. Nothing from the host gate variables is copied."""
    env = {
        "PATH": "/usr/bin:/bin",
        "HOME": "/nonexistent-home-for-test",
        "LC_ALL": "C.UTF-8",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_CONFIG_NOSYSTEM": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if extra:
        env.update(extra)
    return env


def write_wrapper(path: Path, log: Path) -> None:
    """Write a fake heavy-run wrapper: log the call, run the -c string, keep its exit code."""
    path.write_text(
        "#!/bin/bash\n"
        f'echo "wrapper called: $*" >> "{log}"\n'
        'if [ "$1" = "-c" ]; then\n'
        "  shift\n"
        '  bash -c "$1"\n'
        "  exit $?\n"
        "fi\n"
        'exec "$@"\n',
        encoding="utf-8",
    )
    path.chmod(path.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)


class RoleGateHeavyRunTest(unittest.TestCase):
    """End-to-end heavy-run wrapper and --exclude tests on the jr-green gate."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="role_gate_heavy_run_")
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.assertTrue(os.path.isdir(self.tmp), "mkdtemp did not return a folder")
        self.repo = Path(self.tmp) / "repo"
        self.repo.mkdir()
        self.log = Path(self.tmp) / "jr-green.log"
        self.write("measure/index.md", "# Measure\n")
        self.write("measure/tracks.md", "# Tracks\n")
        self.write(
            f"measure/tracks/{TRACK}/plan.md",
            "# Plan\n\n## Phase S1: Fixture\n\n- [x] Task 1.1: Fixture task abc1234\n",
        )
        self.git("init", "-q")
        self.git("add", "measure/index.md", "measure/tracks.md", f"measure/tracks/{TRACK}/plan.md")
        self.git("commit", "-q", "-m", "fixture")
        self.baseline = self.git("rev-parse", "HEAD").stdout.strip()
        self.assertRegex(self.baseline, r"^[0-9a-f]{40}$")
        self.write("src.txt", "green change\n")
        self.git("add", "src.txt")
        self.git("commit", "-q", "-m", "green change")
        self.write_log([*BLOCK_LINES, "END_MEASURE_AGENT_RESULT"])

    # ------------------------------------------------------------------ helpers
    def write(self, rel: str, text: str) -> Path:
        path = self.repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
        return path

    def git(self, *args: str) -> subprocess.CompletedProcess:
        proc = subprocess.run(
            ["git", "-c", "user.name=test", "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false", *args],
            cwd=str(self.repo),
            env=clean_env(),
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        if proc.returncode != 0:
            self.fail(f"fixture git {' '.join(args)} failed: {proc.stdout}")
        return proc

    def write_log(self, lines: list[str]) -> None:
        self.log.write_bytes(("\n".join(lines) + "\n").encode("utf-8"))

    def make_wrapper(self, name: str) -> tuple[Path, Path]:
        script = Path(self.tmp) / name
        log = Path(self.tmp) / f"{name}.log"
        write_wrapper(script, log)
        return script, log

    def gate(
        self,
        *,
        green: str = "true",
        runner: str | None = None,
        excludes: list[str] | None = None,
        env: dict[str, str] | None = None,
    ) -> tuple[int, str]:
        args = [
            "role-gate", "--repo", str(self.repo), "--role", "jr-green",
            "--track", TRACK, "--phase", PHASE, "--baseline", self.baseline,
            "--log-file", str(self.log),
        ]
        if runner is not None:
            args += ["--runner", runner]
        for item in excludes or []:
            args += ["--exclude", item]
        base = clean_env({"GREEN_TEST_COMMAND": green})
        if env:
            base.update(env)
        proc = subprocess.run(
            [sys.executable, "-I", str(CHECKER), *args],
            cwd=self.tmp,
            env=base,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        return proc.returncode, proc.stdout

    def assert_gate_pass(self, **kwargs: object) -> str:
        code, out = self.gate(**kwargs)  # type: ignore[arg-type]
        self.assertEqual(code, 0, f"exit {code}, expected 0; output:\n{out}")
        self.assertNotIn("Traceback", out)
        self.assertIn(PASS_LINE, out)
        return out

    def assert_gate_fails(self, message: str, **kwargs: object) -> str:
        code, out = self.gate(**kwargs)  # type: ignore[arg-type]
        self.assertEqual(code, 1, f"exit {code}, expected 1; output:\n{out}")
        self.assertNotIn("Traceback", out)
        self.assertIn(message, out)
        self.assertNotIn(PASS_LINE, out)
        return out

    # ------------------------------------------------------------------ wrapper
    def test_wrapper_from_flag_runs_the_command(self) -> None:
        """Case 1: --runner sends the gate command through the wrapper."""
        script, log = self.make_wrapper("flag_wrapper.sh")
        out = self.assert_gate_pass(runner=str(script))
        self.assertIn("wrapper called:", log.read_text(encoding="utf-8"))
        self.assertNotIn(NO_WRAPPER_NOTE, out)

    def test_wrapper_from_env_runs_the_command(self) -> None:
        """Case 2: MEASURE_HEAVY_RUN sends the gate command through the wrapper."""
        script, log = self.make_wrapper("env_wrapper.sh")
        out = self.assert_gate_pass(env={"MEASURE_HEAVY_RUN": str(script)})
        self.assertIn("wrapper called:", log.read_text(encoding="utf-8"))
        self.assertNotIn(NO_WRAPPER_NOTE, out)

    def test_wrapper_flag_wins_over_env(self) -> None:
        """Case 3: --runner wins over MEASURE_HEAVY_RUN."""
        flag_script, flag_log = self.make_wrapper("order_flag.sh")
        env_script, env_log = self.make_wrapper("order_env.sh")
        self.assert_gate_pass(
            runner=str(flag_script), env={"MEASURE_HEAVY_RUN": str(env_script)}
        )
        self.assertIn("wrapper called:", flag_log.read_text(encoding="utf-8"))
        self.assertFalse(env_log.exists(), "the env wrapper must not run when --runner is set")

    def test_no_wrapper_runs_direct_with_note(self) -> None:
        """Case 4: no wrapper runs the command directly and prints one note line."""
        out = self.assert_gate_pass()
        self.assertIn(NO_WRAPPER_NOTE, out)
        self.assertEqual(out.count(NO_WRAPPER_NOTE), 1)

    # ------------------------------------------------------------------ exit code
    def test_exit_code_zero_passes_through_wrapper(self) -> None:
        """Case 5: a passing command through the wrapper passes the gate."""
        script, log = self.make_wrapper("zero_wrapper.sh")
        self.assert_gate_pass(green="true", runner=str(script))
        self.assertIn("wrapper called:", log.read_text(encoding="utf-8"))

    def test_exit_code_nonzero_passes_through_wrapper(self) -> None:
        """Case 6: a failing command through the wrapper fails the gate."""
        script, log = self.make_wrapper("nonzero_wrapper.sh")
        out = self.assert_gate_fails("GREEN_TEST_COMMAND failed", green="false", runner=str(script))
        self.assertIn("wrapper called:", log.read_text(encoding="utf-8"))
        self.assertIn("exit 1", out)

    # ------------------------------------------------------------------ TMPDIR
    def test_a_gate_command_gets_the_tmpdir_fallback_and_keeps_a_caller_tmpdir(self) -> None:
        """With no TMPDIR the command gets the fallback folder (mode 700); a caller TMPDIR stays."""
        seen = Path(self.tmp) / "seen.txt"
        green = f'printf %s "$TMPDIR" > "{seen}"'
        fallback = Path(self.tmp) / "fallback"
        own = str(Path(self.tmp) / "own")
        for env, expected in (
            ({"RA_TMP_FALLBACK": str(fallback)}, str(fallback)),
            ({"RA_TMP_FALLBACK": str(fallback), "TMPDIR": ""}, str(fallback)),
            ({"RA_TMP_FALLBACK": str(fallback), "TMPDIR": own}, own),
        ):
            with self.subTest(env=env):
                self.assert_gate_pass(green=green, env=env)
                self.assertEqual(seen.read_text(encoding="utf-8"), expected)
        self.assertEqual(stat.S_IMODE(fallback.stat().st_mode), 0o700)
        self.assert_gate_pass(green=green)
        self.assertEqual(seen.read_text(encoding="utf-8"), f"/var/tmp/ra-tmp-{os.getuid()}")

    def test_a_relative_tmpdir_fallback_is_under_the_folder_of_the_caller(self) -> None:
        """The gate command runs in --repo, so it gets the absolute path of the folder."""
        seen = Path(self.tmp) / "seen.txt"
        self.assert_gate_pass(green=f'printf %s "$TMPDIR" > "{seen}"', env={"RA_TMP_FALLBACK": "rel-tmp"})
        self.assertEqual(seen.read_text(encoding="utf-8"), os.path.join(os.path.realpath(self.tmp), "rel-tmp"))
        self.assertFalse((self.repo / "rel-tmp").exists())

    def test_a_parent_step_after_a_link_in_the_fallback_is_read_as_the_shell_reads_it(self) -> None:
        caller = Path(os.path.realpath(self.tmp))
        (caller / "actual" / "nested").mkdir(parents=True)
        (caller / "shortcut").symlink_to("actual/nested")
        (caller / "scratch").write_text("a file, not a folder\n", encoding="utf-8")
        seen = caller / "seen.txt"
        green = f'mktemp >/dev/null && printf %s "$TMPDIR" > "{seen}"'
        for fallback in ("shortcut/../scratch", f"{caller}/shortcut/../scratch"):
            with self.subTest(fallback=fallback):
                self.assert_gate_pass(green=green, env={"RA_TMP_FALLBACK": fallback})
                self.assertEqual(seen.read_text(encoding="utf-8"), str(caller / "actual" / "scratch"))

    # ------------------------------------------------------------------ excludes
    def test_one_exclude_leaves_the_file_out(self) -> None:
        """Case 7: one --exclude file is missing from the command the wrapper runs."""
        script, log = self.make_wrapper("exclude_one.sh")
        out = self.assert_gate_pass(
            green="echo a.test.js b.test.js c.test.js",
            runner=str(script),
            excludes=["b.test.js"],
        )
        self.assertIn("INFO: excluded b.test.js", out)
        logged = log.read_text(encoding="utf-8")
        self.assertIn("a.test.js", logged)
        self.assertIn("c.test.js", logged)
        self.assertNotIn("b.test.js", logged)

    def test_two_excludes_leave_both_files_out(self) -> None:
        """Case 8: two --exclude files are both missing from the command the wrapper runs."""
        script, log = self.make_wrapper("exclude_two.sh")
        out = self.assert_gate_pass(
            green="echo a.test.js b.test.js c.test.js",
            runner=str(script),
            excludes=["b.test.js", "c.test.js"],
        )
        self.assertIn("INFO: excluded b.test.js", out)
        self.assertIn("INFO: excluded c.test.js", out)
        logged = log.read_text(encoding="utf-8")
        self.assertIn("a.test.js", logged)
        self.assertNotIn("b.test.js", logged)
        self.assertNotIn("c.test.js", logged)

    def assert_exclude_refused(self, why: str, green: str, exclude: str = "tests/g_b.test.js") -> str:
        for rel in ("tests/g_a.test.js", "tests/g_b.test.js", "tests/unit/c.test.js"):
            self.write(rel, "pass\n")
        script, log = self.make_wrapper("exclude_refused.sh")
        out = self.assert_gate_fails(
            f"--exclude {exclude} cannot be applied to GREEN_TEST_COMMAND: ",
            green=green, runner=str(script), excludes=[exclude],
        )
        self.assertIn(why, out)
        self.assertFalse(log.exists(), "no part of a refused command runs")
        return out

    def test_a_glob_or_folder_that_still_picks_up_the_file_is_refused(self) -> None:
        """Case 9: the gate never expands a glob or a folder; it refuses the exclusion."""
        for word in (
            "tests/g_*.test.js", "'tests/*.js'", "tests/g_?.test.js", "tests/g_[ab].test.js", "tests/g_{a,b}.test.js",
            "**/*.js", "t*", "tests", "tests/", "./tests/", ".", "./...", "--dir=tests", "--match=tests/*.js",
            "tests/g_b.test.js::one", "./tests//g_b.test.js:12", "'jest tests/g_b.test.js'", "--file=tests/g_b.test.js",
            "--files=tests/g_a.test.js:tests/g_b.test.js", "--files=tests/g_a.test.js,tests/g_b.test.js",
        ):
            with self.subTest(word=word):
                green = f"echo tests/g_a.test.js tests/g_b.test.js {word}"
                if word.startswith(("tests/g_b.test.js::", "./tests//")):
                    self.write("tests/g_a.test.js", "pass\n")
                    script, log = self.make_wrapper("exclude_node.sh")
                    self.assert_gate_pass(green=green, runner=str(script), excludes=["tests/g_b.test.js"])
                    self.assertIn("-c echo tests/g_a.test.js\n", log.read_text(encoding="utf-8"))
                    log.unlink()
                else:
                    self.assert_exclude_refused("would still pick up the file", green)

    def test_a_glob_under_a_quoted_folder_with_a_space_is_refused(self) -> None:
        for rel in ("my tests/g_a.test.js", "my tests/g_b.test.js"):
            self.write(rel, "pass\n")
        self.assert_exclude_refused(
            "would still pick up the file",
            "echo tests/g_a.test.js 'my tests/g_b.test.js' 'my tests/*.test.js'", exclude="my tests/g_b.test.js",
        )

    def test_a_glob_through_a_symbolic_link_is_refused(self) -> None:
        (self.repo / "link").symlink_to("tests")
        for word in ("link/*.test.js", "li*/g_b.test.js", "link/**/*.test.js"):
            with self.subTest(word=word):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js tests/g_b.test.js {word}")

    @unittest.skipUnless(shutil.which("node"), "node is not on this machine")
    def test_a_list_in_a_node_name_filter_names_no_folder(self) -> None:
        """`--test-name-pattern` takes test names: `tests` in its list is not the folder."""
        self.write("tests/keep.test.js", "require('node:test')('unit', () => {});\n")
        self.write("tests/drop.test.js", "process.exit(1);\n")
        for names in ("unit:tests", "unit,tests"):
            with self.subTest(names=names):
                script, log = self.make_wrapper("exclude_node_names.sh")
                green = f"{shlex.quote(shutil.which('node'))} --test --test-name-pattern={names} tests/keep.test.js"
                self.assert_gate_pass(green=f"{green} tests/drop.test.js", runner=str(script), excludes=["tests/drop.test.js"])
                self.assertIn(f"-c {green}\n", log.read_text(encoding="utf-8"))

    def test_a_home_glob_through_a_link_is_refused(self) -> None:
        """The shell reads an unquoted `~/` as the home folder, so the link is below it."""
        home = Path(self.tmp) / "home"
        home.mkdir()
        (home / "alias").symlink_to(self.repo / "tests")
        for word in ("~/alias/*.test.js", "~/alias/g_?.test.js", "~/al*/g_b.test.js"):
            with self.subTest(word=word):
                for rel in ("tests/g_a.test.js", "tests/g_b.test.js"):
                    self.write(rel, "pass\n")
                script, log = self.make_wrapper("exclude_home.sh")
                self.assert_gate_fails(
                    "would still pick up the file", green=f"echo tests/g_a.test.js tests/g_b.test.js {word}",
                    runner=str(script), excludes=["tests/g_b.test.js"], env={"HOME": str(home)},
                )
                self.assertFalse(log.exists(), "no part of a refused command runs")

    def test_a_deep_file_through_a_symbolic_link_is_refused(self) -> None:
        (self.repo / "link").symlink_to("tests")
        deep = "tests/unit/a/b/d.test.js"
        self.write(deep, "pass\n")
        for word in ("link/**/*.test.js", "link/unit/**/d.test.js"):
            with self.subTest(word=word):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js {deep} {word}", exclude=deep)

    def test_a_list_item_that_names_a_folder_holding_the_file_is_refused(self) -> None:
        """Every item of a delimited value names a folder and can select the file."""
        for word in (
            "--files=tests:other",
            "--files tests:other",
            "tests,other",
            "--files=https://example.invalid,tests",
            "--files=:tests",
            "-g unit,tests",
        ):
            with self.subTest(word=word):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js tests/g_b.test.js {word}")

    def test_a_colon_word_after_an_option_without_equals_names_a_folder(self) -> None:
        self.write("test/a.test.js", "pass\n")
        self.write("test/b.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_silent_script.sh")
        self.assert_gate_fails(
            "would still pick up the file",
            green="echo test/a.test.js test/b.test.js npm run --silent test:unit",
            runner=str(script),
            excludes=["test/b.test.js"],
        )
        self.assertFalse(log.exists(), "no part of a refused command runs")

    def test_name_option_lists_name_no_folder_in_both_forms(self) -> None:
        self.write("tests/keep.test.js", "pass\n")
        self.write("tests/drop.test.js", "pass\n")
        options = (
            "--test-name-pattern", "--test-skip-pattern", "--testNamePattern",
            "--grep", "--grep-invert", "--fgrep",
        )
        for option in options:
            for names in ("unit:tests", "unit,tests"):
                for form in (f"{option}={names}", f"{option} {names}"):
                    with self.subTest(form=form):
                        script, log = self.make_wrapper("exclude_name_option.sh")
                        green = f"echo tests/keep.test.js tests/drop.test.js {form}"
                        self.assert_gate_pass(green=green, runner=str(script), excludes=["tests/drop.test.js"])
                        self.assertIn(f"-c echo tests/keep.test.js {form}\n", log.read_text(encoding="utf-8"))

    def test_a_script_name_after_a_command_without_an_option_is_accepted(self) -> None:
        self.write("test/a.test.js", "pass\n")
        self.write("test/b.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_npm_script.sh")
        self.assert_gate_pass(green="echo test/a.test.js test/b.test.js npm run test:unit", runner=str(script), excludes=["test/b.test.js"])
        self.assertIn("-c echo test/a.test.js npm run test:unit\n", log.read_text(encoding="utf-8"))

    def test_an_empty_list_item_names_nothing(self) -> None:
        self.write("tests/keep.test.js", "pass\n")
        self.write("tests/drop.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_empty_item.sh")
        self.assert_gate_pass(green="echo tests/keep.test.js tests/drop.test.js --files=:other", runner=str(script), excludes=["tests/drop.test.js"])
        self.assertIn("-c echo tests/keep.test.js --files=:other\n", log.read_text(encoding="utf-8"))

    def test_a_name_option_value_covers_no_word_after_it(self) -> None:
        for words in ("--grep=unit tests,other", "--files=tests::one,other", "--files=tests/unit/c.test.js:3,tests"):
            with self.subTest(words=words):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js tests/g_b.test.js {words}")

    def test_text_inside_an_argument_is_not_a_command(self) -> None:
        for words in ('--files="other --grep near,tests"', "'jest --grep unit,tests'"):
            with self.subTest(words=words):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js tests/g_b.test.js {words}")
        drop = "test group/drop.test.js"
        self.write(drop, "pass\n")
        self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js '{drop}' -c 'other,test group'", exclude=drop)

    def test_a_list_is_read_in_the_command_that_runs(self) -> None:
        for words in ("--files tests/g_b.test.js tests:other", "--files tests/g_b.test.js ./tests/g_b.test.js tests:other"):
            with self.subTest(words=words):
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js {words}")

    def test_a_name_option_value_is_not_removed(self) -> None:
        for option in ("--grep", "--test-name-pattern"):
            with self.subTest(option=option):
                green = f"echo tests/g_a.test.js {option} tests/g_b.test.js unit,tests"
                self.assert_exclude_refused("value of a name option", green)

    def test_a_whole_argument_keeps_its_name_list_or_script_name(self) -> None:
        self.write("tests/keep.test.js", "pass\n")
        self.write("tests/drop.test.js", "pass\n")
        for words in ('run "suite -slow tests:unit"', "--grep 'a b,tests'", "'--test-name-pattern=a b,tests'"):
            with self.subTest(words=words):
                script, log = self.make_wrapper("exclude_whole_argument.sh")
                green = f"echo tests/keep.test.js tests/drop.test.js {words}"
                self.assert_gate_pass(green=green, runner=str(script), excludes=["tests/drop.test.js"])
                self.assertIn(f"-c echo tests/keep.test.js {words}\n", log.read_text(encoding="utf-8"))

    def test_a_glob_after_a_wildcard_and_a_link_parent_step_is_refused(self) -> None:
        (self.repo / "bridge").mkdir()
        (self.repo / "tests" / "unit").mkdir(parents=True)
        (self.repo / "bridge" / "jump").symlink_to("../tests/unit")
        self.assert_exclude_refused("would still pick up the file", "echo tests/g_a.test.js tests/g_b.test.js bridg*/jump/../*.test.js")

    def test_a_glob_with_a_parent_step_that_does_not_reach_the_file_still_passes(self) -> None:
        (self.repo / "bridge").mkdir()
        (self.repo / "tests" / "unit").mkdir(parents=True)
        (self.repo / "bridge" / "jump").symlink_to("../tests/unit")
        deep = "tests/unit/deep/drop.test.js"
        self.write("tests/g_a.test.js", "pass\n")
        self.write(deep, "pass\n")
        script, log = self.make_wrapper("exclude_parent_safe.sh")
        self.assert_gate_pass(green=f"echo tests/g_a.test.js {deep} bridg*/jump/../*.test.js", runner=str(script), excludes=[deep])
        self.assertIn("-c echo tests/g_a.test.js bridg*/jump/../*.test.js\n", log.read_text(encoding="utf-8"))

    def test_link_globs_that_select_the_excluded_file(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        (self.repo / "al2").symlink_to("target")
        for pattern, drop in (
            ("alias/**/unit/**/drop.test.js", "tests/unit/a/drop.test.js"),
            ("al2/{x/plugi?,y/close*}.test.js", "target/y/closeout.test.js"),
            ("alias/{zz,{unit/a,yy}}/drop.test.js", "tests/unit/a/drop.test.js"),
            ("al2/**/unit/{a/drop,b}.test.js", "target/q/unit/a/drop.test.js"),
        ):
            with self.subTest(pattern=pattern):
                self.write(drop, "pass\n")
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js {drop} {pattern}", exclude=drop)

    def test_a_quoted_glob_character_is_a_name_to_the_shell(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        for folder, word in (
            ("{auth,ui}", "alias/'{auth,ui}'/*/drop.test.js"),
            ("{auth,ui}", 'alias/"{auth,ui}"/*/drop.test.js'),
            ("{auth,ui}", "alias/{'{auth,ui}',zz}/*/drop.test.js"),
            ("[id]", "alias/'[id]'/*/drop.test.js"),
            ("[id]", "tests/'[id]'/*/drop.test.js"),
            ("a*b", "--files=alias/'a*b'/*/drop.test.js"),
        ):
            with self.subTest(word=word):
                drop = f"tests/{folder}/unit/drop.test.js"
                self.write(drop, "pass\n")
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                green = f"echo tests/g_a.test.js {shlex.quote(drop)} {word}"
                self.assert_exclude_refused("would still pick up the file", green, exclude=drop)

    def test_a_quoted_glob_that_cannot_reach_the_file_still_passes(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        drop = "tests/unit/a/drop.test.js"
        self.write("tests/keep.test.js", "pass\n")
        self.write(drop, "pass\n")
        script, log = self.make_wrapper("exclude_quoted_safe.sh")
        words = "tests/keep.test.js \"alias/{x,y}/*.test.js\" '--pattern=src/[ab]*.js'"
        self.assert_gate_pass(green=f"echo {drop} {words}", runner=str(script), excludes=[drop])
        self.assertIn(f"-c echo {words}\n", log.read_text(encoding="utf-8"))

    def test_brace_lists_above_the_bound_are_refused(self) -> None:
        (self.repo / "al2").symlink_to("target")
        (self.repo / "target").mkdir()
        many = "{a,b}" * 14
        for word in (
            f"al2/{many}.test.js", "al2/{" + ",".join(["a"] * 400) + "}.test.js", "{al2,src}/*." + many,
            "al{2,zz}/**/" + many, "src/{x,../al2}/" + many, f"--files=al2/{many}.test.js", many + "/x.test.js",
        ):
            with self.subTest(word=word[:30]):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused("name each test file, or write fewer brace lists",
                                            f"echo tests/g_a.test.js tests/g_b.test.js {word}")

    def test_brace_lists_with_no_link_have_no_bound_outside_folders(self) -> None:
        spaces = ",".join(f"ws{index}" for index in range(16))
        kinds = "{test,spec,unit,e2e}.{js,jsx,ts,tsx,mjs,cjs}"
        self.write("tests/g_a.test.js", "pass\n")
        self.write("packages/ws0/src/a.test.js", "pass\n")
        # Outside folders / non-folder forms: no bound, still accepted.
        for i, word in enumerate((
            f"packages/{{{spaces}}}/**/*.{kinds}", f"packages/{{{spaces}}}/src/a.{kinds}",
            "src/" + "{a,b}" * 22 + ".test.js", "src/{" + ",".join(["a"] * 400) + "}.test.js",
        )):
            with self.subTest(word=word[:40]):
                script, log = self.make_wrapper(f"exclude_brace_no_link_{i}.sh")
                green = f"echo tests/g_a.test.js {word}"
                self.assert_gate_pass(green=f"{green} tests/g_b.test.js", runner=str(script), excludes=["tests/g_b.test.js"])
                self.assertIn(f"-c {green}\n", log.read_text(encoding="utf-8"))
        # No-link folder form: bound stays fail-closed, message names the bound only.
        many = ",".join(["a"] * 400)
        word = f"packages/{{{many}}}/src/*.test.js"
        (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
        out = self.assert_exclude_refused(
            "name each test file, or write fewer brace lists",
            f"echo tests/g_a.test.js tests/g_b.test.js {word}",
        )
        self.assertIn("256", out)
        self.assertNotIn("through a link", out)

    def test_a_link_behind_a_brace_list_is_still_found(self) -> None:
        (self.repo / "al2").symlink_to("target")
        drop = "target/a/drop.test.js"
        self.write(drop, "pass\n")
        for word in ("{al2,src}/*/drop.test.js", "al{2,zz}/?/drop.test.js", "{src,al2/a}/drop.test.js"):
            with self.subTest(word=word):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js {drop} {word}", exclude=drop)


    def test_realistic_brace_lists_still_pass(self) -> None:
        self.write("tests/g_a.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_brace_real.sh")
        words = "tests/g_a.test.js src/{a,b,c}/**/*.{test,spec}.{js,jsx,ts,tsx} " + "src/" + "{x}" * 2000 + ".js"
        self.assert_gate_pass(green=f"echo tests/g_b.test.js {words}", runner=str(script), excludes=["tests/g_b.test.js"])
        self.assertIn(f"-c echo {words}\n", log.read_text(encoding="utf-8"))

    def test_nested_brace_list_that_selects_the_file_is_refused(self) -> None:
        drop = "tests/unit/a/drop.test.js"
        self.write(drop, "pass\n")
        for pattern in (
            "tests/unit/a/{keep,{drop,x}}.test.js",
            "tests/unit/{b,{a,c}}/drop.test.js",
            "tests/unit/a/{{drop,x},keep}.test.js",
            "tests/unit/a/{keep,drop}.test.js",
        ):
            with self.subTest(pattern=pattern):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused(
                    "would still pick up the file",
                    f"echo {drop} {pattern}",
                    exclude=drop,
                )
        self.write("src/keep.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_nested_brace_safe.sh")
        self.assert_gate_pass(
            green=f"echo {drop} src/keep.test.js src/{{a,{{b,c}}}}/*.test.js",
            runner=str(script),
            excludes=[drop],
        )
        self.assertIn("-c echo src/keep.test.js src/{a,{b,c}}/*.test.js\n", log.read_text(encoding="utf-8"))

    def test_safe_nested_brace_list_without_the_excluded_file_passes(self) -> None:
        """X1.1 / Review F1: a safe nested list selects no excluded file and must pass."""
        drop = "tests/unit/a/drop.test.js"
        self.write("tests/unit/a/keep.test.js", "pass\n")
        self.write("tests/unit/a/other.test.js", "pass\n")
        self.write("tests/unit/a/third.test.js", "pass\n")
        self.write(drop, "pass\n")
        script, log = self.make_wrapper("exclude_nested_brace_safe_outer.sh")
        pattern = "tests/unit/a/{keep,{other,third}}.test.js"
        green = f"echo {drop} {pattern}"
        out = self.assert_gate_pass(green=green, runner=str(script), excludes=[drop])
        self.assertIn("INFO: excluded tests/unit/a/drop.test.js", out)
        logged = log.read_text(encoding="utf-8")
        self.assertIn(f"-c echo {pattern}\n", logged)
        self.assertNotIn("drop.test.js", logged.split("-c ", 1)[1])

    def test_mixed_recursive_glob_that_selects_the_excluded_file_is_refused(self) -> None:
        """X1.2 / Review A F10 and Review F4: two recursive parts can still select the excluded file."""
        drop = "tests/unit/a/drop.test.js"
        self.write(drop, "pass\n")
        for pattern in ("tests/**/unit/**/drop.test.js", "tests/**/unit/**/????.test.js"):
            with self.subTest(pattern=pattern):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused(
                    "would still pick up the file",
                    f"echo tests/g_a.test.js {drop} {pattern}",
                    exclude=drop,
                )
        # target form: one fix covers both forms
        target_drop = "target/long/x/drop.test.js"
        self.write(target_drop, "pass\n")
        self.write("target/x/control.test.js", "pass\n")
        self.assert_exclude_refused(
            "would still pick up the file",
            f"echo tests/g_a.test.js {target_drop} target/**/**/?/**",
            exclude=target_drop,
        )

    def test_mixed_recursive_glob_that_cannot_select_the_excluded_file_still_passes(self) -> None:
        """X1.2 keep-passing: a recursive glob that cannot select the excluded file stays accepted."""
        drop = "tests/unit/a/drop.test.js"
        self.write(drop, "pass\n")
        self.write("src/keep.test.js", "pass\n")
        for i, pattern in enumerate(("src/**/*.test.js", "tests/other/**/*.test.js", "tests/**/unit/**/?.test.js")):
            with self.subTest(safe=pattern):
                safe_script, safe_log = self.make_wrapper(f"exclude_mixed_recursive_safe_{i}.sh")
                green = f"echo tests/g_a.test.js {drop} {pattern}"
                self.assert_gate_pass(green=green, runner=str(safe_script), excludes=[drop])
                self.assertIn(f"-c echo tests/g_a.test.js {pattern}\n", safe_log.read_text(encoding="utf-8"))

    def test_a_star_star_inside_a_name_does_not_match_a_folder(self) -> None:
        """X1.4 / Review A F6: only a whole **/ path component is removed from the fallback mask."""
        (self.repo / "alias").symlink_to("tests")
        self.write("tests/keep.test.js", "pass\n")
        self.write("tests/adrop.test.js", "pass\n")
        # a** is inside a name: bash does not select tests/adrop.test.js
        script, log = self.make_wrapper("exclude_name_starstar.sh")
        green = "echo tests/adrop.test.js alias/a**/drop.test.js"
        out = self.assert_gate_pass(green=green, runner=str(script), excludes=["tests/adrop.test.js"])
        self.assertIn("INFO: excluded tests/adrop.test.js", out)
        logged = log.read_text(encoding="utf-8")
        self.assertIn("-c echo alias/a**/drop.test.js\n", logged)
        self.assertNotIn("tests/adrop.test.js", logged.split("-c ", 1)[1])

    def test_a_whole_star_star_component_through_a_link_still_refused_with_name_star(self) -> None:
        """X1.4 keep-passing: a whole **/ component stays refused."""
        (self.repo / "alias").symlink_to("tests")
        self.write("tests/a/drop.test.js", "pass\n")
        self.assert_exclude_refused(
            "would still pick up the file",
            "echo tests/g_a.test.js tests/a/drop.test.js alias/**/drop.test.js",
            exclude="tests/a/drop.test.js",
        )

    def picks_up_in_time(self, word: str, exclude: str) -> str:
        code = (
            "import sys; sys.path.insert(0, sys.argv[1]); import measure_interphase_checks as c; "
            "from pathlib import Path; print(c.picks_up(Path(sys.argv[2]), sys.argv[3], sys.argv[4]))"
        )
        args = [sys.executable, "-I", "-c", code, str(CHECKER.parent), str(self.repo), word, exclude]
        return subprocess.run(args, env=clean_env(), capture_output=True, text=True, timeout=30, check=True).stdout.strip()

    def test_many_recursive_parts_through_a_link_end(self) -> None:
        deep = "target/" + "d/" * 18 + "drop.test.js"
        self.write(deep, "pass\n")
        (self.repo / "al2").symlink_to("target")
        self.assertEqual(self.picks_up_in_time("al2/" + "**/" * 14 + "none.js", deep), "False")

    def test_loops_of_links_do_not_multiply_the_work(self) -> None:
        self.write("target/drop.test.js", "pass\n")
        for name in "abcd":
            (self.repo / "target" / name).symlink_to(".")
        (self.repo / "al2").symlink_to("target")
        for head in ("al2", "target"):
            with self.subTest(head=head):
                self.assertEqual(self.picks_up_in_time(head + "/*" * 12 + "/none.js", "target/drop.test.js"), "False")
                self.assertEqual(self.picks_up_in_time(head + "/*" * 12 + "/drop.test.js", "target/drop.test.js"), "True")

    def test_link_globs_keep_each_single_star_in_one_folder(self) -> None:
        (self.repo / "al2").symlink_to("target")
        for rel in ("tests/keep.test.js", "target/x/plugin.test.js", "target/y/goal.test.js", "target/a/unit/c/drop.test.js"):
            self.write(rel, "pass\n")
        for i, (pattern, drop) in enumerate((
            ("al2/*/unit/**/drop.test.js", "target/a/b/unit/c/drop.test.js"),
            ("al2/{x/plugi?,y/goa?}.test.js", "target/y/closeout.test.js"),
        )):
            with self.subTest(pattern=pattern):
                self.write(drop, "pass\n")
                script, log = self.make_wrapper(f"link_safe_{i}.sh")
                green = f"echo tests/keep.test.js {drop} {pattern}"
                self.assert_gate_pass(green=green, runner=str(script), excludes=[drop])
                self.assertIn(f"-c echo tests/keep.test.js {pattern}\n", log.read_text())
                self.assertNotIn(drop, log.read_text())

    def test_link_glob_without_exclusion_keeps_the_command(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        self.write("tests/unit/a/drop.test.js", "pass\n")
        script, log = self.make_wrapper("link_whole.sh")
        green = "echo tests/unit/a/drop.test.js alias/**/unit/**/drop.test.js"
        self.assert_gate_pass(green=green, runner=str(script))
        self.assertIn(f"-c {green}\n", log.read_text())

    def test_a_recursive_glob_through_a_link_to_the_file_is_refused(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        far = "tests/unit/a/b/far.test.js"
        self.write(far, "pass\n")
        self.assert_exclude_refused("would still pick up the file", f"echo {far} al*/**/far.test.js", exclude=far)

    def test_a_recursive_glob_that_selects_the_folder_of_the_file_is_refused(self) -> None:
        (self.repo / "alias").symlink_to("tests")
        drop = "tests/a/b/unit/drop.test.js"
        self.write(drop, "pass\n")
        self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js {drop} al*/**/unit", exclude=drop)

    def test_a_recursive_glob_with_a_parent_step_after_a_wildcard_is_refused(self) -> None:
        (self.repo / "bridge").mkdir()
        (self.repo / "bridge" / "one").mkdir()
        self.assert_exclude_refused("would still pick up the file", "echo tests/g_a.test.js tests/g_b.test.js bridge/*/../**/*.test.js")

    def test_a_recursive_glob_below_a_link_to_a_folder_with_a_second_link_is_refused(self) -> None:
        outer = self.repo / "outer"
        outer.mkdir()
        hold = self.repo / "hold"
        hold.mkdir()
        (outer / "first").symlink_to("../hold")
        (hold / "second").symlink_to("../tests")
        self.assert_exclude_refused("would still pick up the file", "echo tests/g_a.test.js tests/g_b.test.js outer/**/*.test.js")

    def test_a_recursive_glob_that_cannot_read_a_folder_is_refused(self) -> None:
        unreadable = "x" * 300  # longer than a file name can be, for each user
        self.assert_exclude_refused("would still pick up the file", f"echo tests/g_a.test.js tests/g_b.test.js {unreadable}/**/*.test.js")

    def test_a_recursive_glob_with_no_link_under_its_literal_head_still_passes(self) -> None:
        self.write("src/a.test.js", "pass\n")
        self.write("src/nested/b.test.js", "pass\n")
        self.write("tests/g_a.test.js", "pass\n")
        self.write("tests/g_b.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_recursive_safe.sh")
        self.assert_gate_pass(green="echo tests/g_a.test.js tests/g_b.test.js src/**/*.test.js", runner=str(script), excludes=["tests/g_b.test.js"])
        self.assertIn("-c echo tests/g_a.test.js src/**/*.test.js\n", log.read_text(encoding="utf-8"))

    def test_recursive_glob_in_nested_list_with_parent_steps_is_refused(self) -> None:
        for pattern in ("../{**,{q,x}}/../../tests/g_b.test.js",
                        "../{{q,x},**}/../../tests/g_b.test.js",
                        "../{q,{**,x}}/../../tests/g_b.test.js"):
            with self.subTest(pattern=pattern):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused(
                    "would still pick up the file",
                    f"node --test tests/g_a.test.js tests/g_b.test.js '{pattern}'",
                    exclude="tests/g_b.test.js",
                )

    def test_recursive_glob_with_literal_head_outside_repo_is_refused(self) -> None:
        parent = self.repo.resolve().parent
        repo_abs = self.repo.resolve()
        (parent / "shared").mkdir(exist_ok=True)
        (parent / "shared" / "a.test.js").write_text("pass\n", encoding="utf-8")
        self.write("src/a.test.js", "pass\n")
        for pattern in (
            "../**/*.test.js",
            "../**/g_b.test.js",
            "tests/../../**/*.test.js",
            f"{parent}/**/*.test.js",
        ):
            with self.subTest(pattern=pattern):
                (Path(self.tmp) / "exclude_refused.sh.log").unlink(missing_ok=True)
                self.assert_exclude_refused(
                    "would still pick up the file",
                    f"echo tests/g_a.test.js tests/g_b.test.js {pattern}",
                    exclude="tests/g_b.test.js",
                )
        for pattern in (
            "src/**/*.test.js",
            f"{repo_abs}/src/**/*.test.js",
            "../shared/**/*.test.js",
            "../**/*.spec.js",
        ):
            with self.subTest(pattern=pattern):
                script, log = self.make_wrapper("exclude_recursive_outside_safe.sh")
                self.assert_gate_pass(
                    green=f"echo tests/g_a.test.js tests/g_b.test.js {pattern}",
                    runner=str(script),
                    excludes=["tests/g_b.test.js"],
                )
                logged = log.read_text(encoding="utf-8")
                self.assertIn(f"-c echo tests/g_a.test.js {pattern}\n", logged)
                self.assertNotIn("tests/g_b.test.js", logged)

    def test_a_glob_through_a_link_and_a_parent_step_is_refused(self) -> None:
        """The shell follows the link before `..`, so `bridge/jump/..` is `tests`."""
        (self.repo / "bridge").mkdir()
        (self.repo / "bridge" / "jump").symlink_to("../tests/unit")
        self.assert_exclude_refused("would still pick up the file", "echo tests/g_a.test.js tests/g_b.test.js bridge/jump/../*.test.js")

    def test_a_one_level_glob_through_a_link_does_not_reach_a_deep_file(self) -> None:
        (self.repo / "link").symlink_to("tests")
        deep = "tests/unit/a/b/d.test.js"
        for rel in ("tests/g_a.test.js", deep):
            self.write(rel, "pass\n")
        script, log = self.make_wrapper("exclude_shallow.sh")
        self.assert_gate_pass(green=f"echo tests/g_a.test.js {deep} link/*.test.js", runner=str(script), excludes=[deep])
        self.assertIn("-c echo tests/g_a.test.js link/*.test.js\n", log.read_text(encoding="utf-8"))

    def test_a_script_name_with_a_colon_names_no_folder(self) -> None:
        """`test:unit` is a script name: it does not select the folder `test`."""
        self.write("test/a.test.js", "pass\n")
        self.write("test/b.test.js", "pass\n")
        script, log = self.make_wrapper("exclude_colon.sh")
        self.assert_gate_pass(green="echo test:unit test/a.test.js test/b.test.js", runner=str(script), excludes=["test/b.test.js"])
        self.assertIn("-c echo test:unit test/a.test.js\n", log.read_text(encoding="utf-8"))

    def test_two_overlapping_globs_are_refused(self) -> None:
        self.assert_exclude_refused("would still pick up the file", "echo tests/g_*.test.js tests/*.test.js")

    def test_a_folder_glob_that_holds_the_file_is_refused(self) -> None:
        self.assert_exclude_refused("would still pick up the file", "echo **/unit tests/g_a.test.js", exclude="tests/unit/c.test.js")

    def test_a_folder_is_no_exclusion(self) -> None:
        """A file under an excluded folder would still run, so the gate takes files only."""
        self.assert_exclude_refused("names a folder", "echo tests tests/g_a.test.js tests/unit/*.js", exclude="tests")

    def test_exclude_keeps_every_other_word_as_written(self) -> None:
        script, log = self.make_wrapper("exclude_words.sh")
        words = "a.test.js '*.txt' 'say *.txt now' \"two  spaces\" x=''"
        self.write("only.txt", "x\n")
        self.assert_gate_pass(green=f"echo b.test.js {words}", runner=str(script), excludes=["b.test.js"])
        self.assertIn(f"-c echo {words}\n", log.read_text(encoding="utf-8"))

    def test_exclude_never_leaves_a_runner_with_no_test_file(self) -> None:
        """A runner with no test file left runs everything, also the excluded file."""
        for green in (
            "./bin/tool a.test.js",
            "echo --config vitest.config.ts a.test.js",
            "echo --import ./setup.js --test a.test.js",
            "echo -c pytest.ini a.test.js",
        ):
            with self.subTest(green=green):
                script, log = self.make_wrapper("exclude_bare.sh")
                self.assert_gate_fails("no test file is left", green=green, runner=str(script), excludes=["a.test.js"])
                self.assertFalse(log.exists())

    def test_exclude_command_cannot_take_fails_closed(self) -> None:
        """Case 10: a command that names no matching test file fails instead of running it."""
        script, log = self.make_wrapper("exclude_closed.sh")
        marker = Path(self.tmp) / "must_not_run"
        out = self.assert_gate_fails(
            "--exclude missing.test.js cannot be applied to GREEN_TEST_COMMAND",
            green=f"touch {marker} && echo done",
            runner=str(script),
            excludes=["missing.test.js"],
        )
        self.assertIn("INFO: excluded missing.test.js", out)
        self.assertFalse(marker.exists(), "the gate command must not run when the exclude cannot apply")
        self.assertFalse(log.exists(), "the wrapper must not run when the exclude cannot apply")

    def test_exclude_never_changes_a_command_with_shell_syntax(self) -> None:
        """Case 11: with && or other shell syntax the gate refuses; else the command runs as written."""
        script, log = self.make_wrapper("exclude_shell.sh")
        for green in (
            "true a.test.js b.test.js && false",
            "true a.test.js b.test.js; false",
            "false a.test.js b.test.js || false",
            "true a.test.js b.test.js | false",
            'test -n "$HOME" a.test.js b.test.js',
            "true a.test.js b.test.js # && false",
            "! true a.test.js b.test.js",
        ):
            with self.subTest(green=green):
                self.assert_gate_fails(
                    "--exclude a.test.js cannot be applied to GREEN_TEST_COMMAND: the command has shell syntax",
                    green=green, runner=str(script), excludes=["a.test.js"],
                )
        self.assertFalse(log.exists(), "no part of a refused command runs")
        self.assert_gate_pass(green="true a.test.js b.test.js other/*.js 'c d'", runner=str(script), excludes=["a.test.js"])
        self.assertIn("-c true b.test.js other/*.js 'c d'", log.read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
