# Plan: Clear refusal for a vision-review route

Status: done, created 2026-12-24, completed 2026-12-24. Due 2026-12-27.

- Paths: mods/measure-guard, plugins/dsh-measure-guard, plugins/opencode-measure-guard

Source: PM item, 2026-12-24.

## Phase 1: Refusal message

- [x] Task 1.1: Give a clear refusal for a `vision-review` route with a brief that names no picture. `46fbf5a`
  - Evidence: mod tests 195/195, DSH role-spawn 15/15, OpenCode role-spawn and trial side b 176/176, both parity scripts ok. Built, not installed.
  - Change the spawn-route guard in `mods/measure-guard/hooks/guards.ts` and the same core in `plugins/dsh-measure-guard` and `plugins/opencode-measure-guard`.
  - The case: a `measure-ux-browser-review` spawn, a model that the `vision-review` list holds and the `review-c` list does not hold, and no picture word in the text.
  - The refusal says exactly: "This route is approved for vision-review only. If this review reads screens, write 'vision-review' in the spawn text."
  - Keep the check itself. Only the message changes.
  - Test: the short text with such a route gives the new message.
  - Test: the same text plus `vision-review` passes.
  - Test: a route on neither list gets the refusal of today.
  - Check that the word `vision-review` in the text counts as a picture word, and make it count if it does not. At planning it counts: `UX_PICTURE_RE` holds `vision`.
  - The change installs with the next normal install.

## Closeout

- Merge: `a69d453` on main.
- Live: the OpenCode copy was installed 2026-12-24 21:24:02 +07. Its guard source is identical to the repository.
- Not proven: the running server reads the new copy again only after a restart.
- No other copy is installed on this machine.
- Final acceptance: pass, run 17050, at `a69d453`.
- CI: run 51603987194, success, on `a69d453`.
