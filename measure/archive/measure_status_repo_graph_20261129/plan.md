# Implementation Plan: Add repo-graph to the roster

Track: `measure_status_repo_graph_20261129`

**Work on main. Push to origin/main only. Light card: no spec, no gates.**

## Phase 1: Add repo-graph to the measure-status roster

- [x] Task 1 Roster: add `rosterRepo('repo-graph')` after advantage-mmorpg in src/roster.ts; update src/roster.test.ts expectations (nine repos, repo-graph order); package.json filesystem glob + README glob list and repo counts updated; extension tests (444 pass) and typecheck pass; panel/main.js rebuilt with repo-graph (service bundle unchanged, no roster import). — bfb015f, bundle 3a6c9d0
