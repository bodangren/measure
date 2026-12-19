# Implementation Plan: Research paper 2 v0.3 publication

Track: `research_paper2_20261129`

**Work on main. Push to origin/main only. Light card: no spec, no gates.**

## Phase 1: Publish paper 2 v0.3 (publication copy)

- [x] Task 1 Folder created: `research/paper2-chibi-quest-expansion/` with `figures/`, `data/` subfolders. Evidence: `ls research/paper2-chibi-quest-expansion/`. — 02e033d
- [x] Task 2 Files copied: paper2.pdf, paper2.md, paper2.tex, refs.bib, figures (3 PNG), school-leaders PDF+md, and only the data tables the numbers cite (overview, process_numbers, review_family_pairs, gates_by_role, derived-number-map, process-derived-number-map, speed_comparison, speed_by_month, marker_before_after, number-map, process_by_phase, snapshot.json). Evidence: `ls research/paper2-chibi-quest-expansion/ research/paper2-chibi-quest-expansion/data/`. — 02e033d
- [x] Task 3 Scrub: private paths replaced with the published data path or dir_NN labels in md/tex/README-upstream; stale upstream README replaced by a short data README naming each table. Evidence: `diff` shows only those lines; numbers identical. — 02e033d
- [x] Task 4 Tables identical after scrub: v0.2 speed/process tables byte-identical to the v0.3-number sources; frozen number-map/process_by_phase/snapshot byte-identical. Evidence: `diff -q` per file. — 02e033d
- [x] Task 5 PDF/figures clean and metadata clean: Creator/Producer blanked byte-exact (same file length, PDFs still parse); PNGs carry no text chunks; page counts 6 and 1. — 02e033d
- [x] Task 6 README lines: `research/README.md` paper-2 line with PDF and Markdown links; main README already links research/README.md (paper 1). Evidence: `research/README.md`. — 02e033d
- [x] Task 7 Scan clean: strict key/session/URL/home patterns return no hit; money, student-row, and private-name sweeps clean. Evidence: grep commands in the report. — 02e033d
- [x] Task 8 Push: commit 1 publication copy, verify; commit 2 sha+link on the card. — 02e033d
