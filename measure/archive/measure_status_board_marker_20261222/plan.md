# Plan: measure-status board: the track line marker decides the column

Status: planned, created 2026-12-22. Light card: no spec, no review, no gates.

Source: PM, 2026-12-22. It starts after gates by risk.

## Phase 1

- [x] T1: extensions/measure-status/src/board.ts near line 343 counts a track as in progress when any task is done, also when the track line is planned (Verbal showed 13 in progress, it has 2). The marker of the track line decides. Rebuild the panel. `153b4e3`
