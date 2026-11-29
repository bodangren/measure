---
title: 'How we built the Chibi Quest expansion of Primary Advantage with an AI agent workflow'
author: 'Daniel Bo and the Reading Advantage engineering team'
date: 'Reading Advantage (Thailand), Khon Kaen, Thailand'
bibliography: refs.bib
---

**Version:** v0.3\
**Date:** 2026-11-29

## Abstract {.unnumbered}

Our team used an AI agent workflow to build the Chibi Quest expansion of Primary Advantage in October and November 2026. This paper shows how the work was organized, what it produced and how the workflow caught bad work.

The workflow gives each group of work a written specification and a phased plan. It requires tests, a review by an agent from another model family and a gate at the end of each phase. The expansion brings a class quest with a shared boss battle and 3D story games into Primary Advantage. It adds a new cast of characters and a matching workbook look. In the 11 tracks that we read in full, gates rejected work 31 times. Section 5 describes three of the rejections and their fixes.

One agent month, the first month of the expansion work in the app, made 586 changes to app code. It ran from 2026-10-05 to 2026-11-04. The comparison year of twelve months before agent work made 361.

# Introduction

The work followed one process. This paper reports two counts that the process left in its records. The first is the number of times that gates refused work: 31 in the 11 tracks that we read in full (Section 5). The second is the number of changes made to the app. The agent month is the first month of the expansion work in the app, from 2026-10-05 to 2026-11-04. It made 586 changes, and the comparison year of twelve months before agent work made 361 (Section 6).

# The expansion

Primary Advantage is the primary school program of Reading Advantage (Thailand). It combines printed workbooks with an app. Chibi Quest is the game world of the student app. The expansion gives that world to every student page. It adds a class quest with a shared boss battle, 3D story games, a cast of characters and a matching look for new workbooks. Figure 1 shows the world in the public teaser and the class quest in the app.

![Figure 1. The Chibi Quest expansion. Left: a frame of the public teaser (youtu.be/IvmqOZJS3iQ), where the hero characters meet a group of monsters. Right: the class quest card on the student home page of the app, with the boss and the class goals.](figures/chibi-quest-world.png)

The expansion has eight groups of work (Table 1). Each group is a track. We read these eight tracks and three more in full. The three others are the first round of character art, the workbook lessons for levels 5 to 9 and the finished cast images. The cast images follow the character cast group. The 11 tracks give the process counts in Sections 3 and 5.

| Group of work | Repository |
| :--- | :--- |
| Quest look for every student page | App repository |
| Quest frame for daily activities | App repository |
| Class quest and boss battle | App repository |
| Port of the 3D story games | App repository |
| Removal of the earlier games | App repository |
| Quest look for the workbooks | Workbook repository |
| Character redesign | Asset repository |
| Character cast | Asset repository |

: Table 1. The eight groups of work of the expansion and the repository that holds each.

The work lived in three repositories: the app repository, the asset repository for 3D art and games, and the workbook repository. A commit is one saved step in the history of the code. We read every commit in six dated windows of these repositories, from 2026-07-17 to 2026-11-27. The windows hold 8,506 commits. They hold all work in these repositories, including work outside the expansion. The expansion work in the app began on 2026-10-05, and the first month of it is the agent month that Section 6 measures.

# How the work was organized

We run the work in a spec-driven workflow called Measure. Each group of work is a track. A track holds a written specification and a phased plan, and the plan lists the tasks. A task closes with a recorded result on its plan line, such as a commit, a file path or a link. The plan is therefore the record of the work: anyone can see what is done and what remains.

Figure 2 shows the path that each piece of work follows. The Red role writes tests that fail until the specified behavior exists. The Green role then writes the code that makes the tests pass. The run files of the 11 tracks hold 37 Red logs and 48 Green logs. These counts show that both roles ran, and they do not show that a test came before the code for each task. The failing test states what the code must do, so a reviewer can check the code against a test that another role wrote.

![Figure 2. The path of one piece of work. A producer is the agent that wrote the work under check. A failed review or gate returns the work to its producer. Final acceptance checks the finished track.](figures/workflow.png)

Several checks follow the code. The agent that wrote the work is its producer. Review A checks correctness and architecture, review B checks security and data risks, and review C checks interface and user flow. Adversarial testing probes edge cases, spec review checks the plan and vision review checks visual evidence. Phase acceptance checks a phase at a fixed revision, and final acceptance checks the finished track. Each check returns a verdict, pass or fail, and the checks gave 1,430 verdicts in the three repositories from 2026-10-05.

The workflow assigns each review to a model family other than the family of the agent that wrote the work. A model family is a line of AI models from one maker. We could match 911 reviews in the three repositories to the run that wrote the code. Of these, 858 (94.2%) came from a different family. Research on model judges reports that a model can favor its own output [@zheng2023judge; @wataoka2024bias]. Separate families aim to reduce that bias.

# What the work produced

The expansion touched a large volume of assets. The windows change 1,609 unique 3D model files, 14,871 unique image files and 2,041 unique audio files (Table 2). A file counts once per repository, even when a commit changes it twice. A regenerated file counts as a change. The counts show the volume of assets that the work touched.

| Output | Count |
| :--- | ---: |
| Unique 3D model files changed | 1,609 |
| Unique image files changed | 14,871 |
| Unique audio files changed | 2,041 |
| Changes to app code, 2026-10-05 to 2026-11-27 | 925 |

: Table 2. What the work touched, in the six windows.

The app received 925 changes to app code from 2026-10-05 to 2026-11-27. A change is a commit with a feat or fix subject that touches app code (Section 6). These are the changes that the speed comparison counts.

# What the gates caught

The checking roles reject work. From 2026-10-05, they returned 333 fail verdicts in 1,430 verdicts across the three repositories, a fail rate of 23.3%. A fail verdict marks work that the check refused to accept. Under the workflow, each refused change returns to the agent that wrote it.

We read the 11 tracks file by file. A failed gate is a fail from review A, B or C, adversarial testing, phase acceptance or final acceptance. The run record holds 28 failed gates in these tracks, and the result files hold 21. Eighteen appear in both, so the 11 tracks hold 31 failed gates. The count of 333 is larger because it covers every track in the three repositories and every checking role. We describe three of the 31 below in plain words, from their result files and fix commits.

**Case 1. A name that escaped its folder.** The tool that renders the 3D characters takes an asset name from the command line. In the character redesign, review B found that a name with `..` in it made the tool write files outside its output folder. The new option for flat-shaded views then deleted an existing folder at that place before it wrote its images. The reviewer ran the real tool to prove it.

The fix refuses an empty name, an absolute path and a name with `..` before the build. The tool now deletes the folder of flat views only when that folder sits inside the output folder. The next security review passed. The gate stopped the fault before the phase was accepted.

**Case 2. A look that spread to shipped books.** The workbook track made the Chibi Quest look the default for new Primary Advantage workbooks. Review A and review C found that the new default also changed a shipped book of another series. The code ignored the product type. A probe showed that a shipped book compiled with the classic look before the change and with the new look after it.

The fix limited the new default to Primary Advantage projects and refused to overwrite an existing project. Adversarial testing then found that a new project could take the id of a shipped book and hide its lessons. It also found that two saves at the same moment could erase the classic-look marker. A second fix refused such an id and wrote each file in one step, and the next rounds passed. The gates kept the new look away from books that were already in use.

**Case 3. A plan that no longer matched its files.** Final acceptance rejected the character redesign for two reasons. No phase gate covered Phases 6 to 9, and the plan named file checksums that no longer matched the delivered images. A plan-only commit corrected the plan, and a new phase gate then passed. A later final acceptance failed on gaps in the plan records. The project manager accepted these gaps and closed the track.

The records hold 22 sequences in which a fail is followed by the next pass in the same track and the same role. The run record alone gives this count. One pass can close several fails, so the count does not say how many of the 31 failed gates ended in a pass. Cases 1 and 2 follow the pattern. The workflow requires this sequence: a gate rejects the work, the producer fixes it, and the gate checks again.

The history holds few commits that undo an earlier change. Four of the 8,506 commits have a subject that starts with Revert. An undo with another subject is not in this count.

# Speed

We test one claim: one agent month made more changes to app code than the comparison year of twelve months. We test it on a count of changes made, and we do not assume it.

A change is a commit that touches app code. Its subject starts with feat or fix, the labels for a new feature and for a fix. Both periods use this rule, and we leave out files in the Measure folder, documentation, lockfiles and generated files. The comparison year runs from 2025-07-01 to 2026-06-30 in the earlier app repository. Our team's record states that this repository predates agent work. The agent month runs from 2026-10-05 to 2026-11-04, holds 31 days and starts on the first day of the expansion work in the app.

On this yardstick, one agent month made 586 changes to app code, and the comparison year made 361 (Table 3). The agent month made more changes than the twelve months of the comparison year together. Agents commit in smaller steps, so a count of changes does not measure progress.

| Period | Dates | Months | App-code changes | Per month |
| :--- | :--- | ---: | ---: | ---: |
| Comparison year | 2025-07-01 to 2026-06-30 | 12.00 | 361 | 30.08 |
| Agent month | 2026-10-05 to 2026-11-04 | 1.02 | 586 | 575.41 |

: Table 3. App-code changes in the two periods. The agent month spans 31 days, and a month counts 30.44 days.

The monthly mean of the comparison year is 30.08 changes, which spreads its 361 changes over all 12 months. The agent month made changes at 19.1 times that mean. Figure 3 shows each month. The busiest month of the comparison year made 63 changes, and the agent month made 586.

![Figure 3. App-code changes per month. Twelve bars show the comparison year, from 2025-07 to 2026-06, and the last bar shows the agent month. The month 2026-05 holds no counted change.](figures/app-code-changes-by-month.png)

Controlled studies of AI tools give mixed results on speed. One randomized experiment found that developers with a code assistant finished a task 55.8% faster [@peng2023copilot]. Another found that experienced open-source developers needed 19% more time with early-2025 AI tools [@becker2025early]. A speed claim therefore needs a measurement on the claimant's own work.

# How we counted

The population is every commit in six dated windows of the three repositories: 8,506 commits from 2026-07-17 to 2026-11-27. A script reads the full history at pinned head revisions and filters author time in the time zone UTC+7. Two builds at different clock times gave identical tables. The tables are in `research/paper2-chibi-quest-expansion/data/` at data commit 6a8e5fd, and `process-derived-number-map.csv` is at commit 8b5d2d4. The tables stay internal until a privacy pass, and they hold no student data and no school names.

The run record is a database that lists each run of an agent by role and result. We read its rows in the six windows. A result file is the report that a check writes into the run folder of its track. We count a fail once when it appears in a result file and in the run record, matched by the result path. A route names the endpoint and the effort setting of a run, and it shows the model family. The record does not verify the executed model, so we call the families recorded families, and we do not publish route names.

The monthly mean in Section 6 covers all 12 months of the comparison year. One month (2026-05) holds no counted change, and that mean counts it as zero. The mean over the 11 months with a record is 32.82 changes, and the agent month made 17.5 times that mean. We give it as a check on the 19.1 times in Section 6. We divide days by 30.44 to give a rate per month.

The agent month starts on 2026-10-05, the first day of the expansion work in the app. Markers of agent work in commit messages fall sharply in all three repositories from the week of 2026-10-26. This pattern is consistent with a change in commit tooling. We therefore date the agent month by the start of the work and make no claim about who wrote the code.

# Limits

The data come from one organization and have no control group, so no second group worked in the same period without agents. The comparison year lies in an earlier repository and holds different work. The comparison therefore counts changes and does not estimate the effect of the tools.

Software delivery research measures speed as lead time and deployment frequency [@forsgren2018accelerate]. Our records hold changes made. They hold no release dates and no dated school requests, so this paper does not measure how fast a school received a change. From now on we record the request date, the release date and the deployment date of each school request.

The run record holds no row for the first three windows. Six of the 11 tracks have no run folder, so the gate counts cover part of the work.

A passed gate shows that a check ran. It does not show that a release has no fault. The data hold no learning results.

# References {.unnumbered}

::: {#refs}
:::
