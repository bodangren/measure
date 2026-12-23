# Plan: Follow-ups of the gate exclude check

Status: planned, created 2026-12-23.

- Paths: skills/measure-orchestrator/scripts, tests, mods/measure-guard/tests

Source: Review A run 16025 and Review B run 16027 of `b27a633`.

## Phase 1: Follow-ups

- [ ] F2 (run 16025): `--exclude` does not detect a folder inside a colon or comma list, such as `--files=tests:other` or a list that also holds a URL. The installed rule stays until the gate can tell which option takes paths.
- [ ] A link that a glob reaches only after its first glob character: `**` reads one folder deep, and a `..` is removed as text, as in `bridg*/jump/../*.test.js`.
- [ ] F4 (run 16025): the test of a name that is not UTF-8 does not read stderr, so it cannot fail on a traceback.
- [ ] F5 (run 16025): a comment in `mods/measure-guard/tests/heavy-run.test.ts` says that `heavyRunDecision` does not exist.
- [ ] N1 (run 16027): the disk search of a glob word follows a link or a `..` to folders outside the repository. It lists names only.
- [ ] N2 (run 16027): `RA_TMP_FALLBACK=.` puts the temporary files of a gate command in the folder of the caller.
- [ ] N3 (run 16027): the `not UTF-8` verdict also covers a file read, and its `Fix:` text can then mislead.
- [ ] N4 (run 16027): `tests/dsh/test-registry.sh` takes over five minutes. It starts one `basename` process for each line and each archive folder.
