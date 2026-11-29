# New Track Workflow

Create a new track with spec and plan through interactive specification gathering.

## Contents

- Prerequisites
- 1.0 Setup Check
- 2.0 Track Initialization
  - 2.1 Get Track Description
  - 2.2 Interactive Specification Gathering
  - 2.3 Plan Generation
  - 2.4 Skill Recommendation
    - 2.4.1 Skill Reload Confirmation
  - 2.5 Create Artifacts

## Prerequisites

Validate every tool call. If any fails, halt immediately and inform the user.

## 1.0 Setup Check

Verify that the Measure environment is properly set up.

1. **Verify Core Context:** Using the **Universal File Resolution Protocol**, resolve and verify the existence of:
   - **Product Definition**
   - **Tech Stack**
   - **Workflow**

2. **Handle Failure:** If any of these are missing (or their resolved paths do not exist), Announce: "Measure is not set up. Please run setup first." and halt.

## 2.0 Track Initialization

### 2.1 Get Track Description

1. Check if user provided a description
2. If not, ask: "Please provide a brief description of the track (feature, bug fix, chore, etc.)"
3. Infer track type from description (Feature vs Bug/Chore/Refactor) - do not ask the user to classify
4. **Detect a Track Set:** Offer a track set when one of these is true:
   - The user asks for more than one track (for example "a set of tracks", "tracks for each", "one track per").
   - The scope splits into 3 or more units of work that each close on their own acceptance criteria (for example one per module, service, family, or game).

   If neither is true, do not ask; continue with §2.2. Otherwise ask (Exclusive Choice):
   - Header: `Track scope`
   - Question: "This request covers several units of work. Should I create one track or a track set?"
   - Options:
     - **Track set (Recommended)** — Several tracks from one set of shared decisions, with an overview page, two review gates, and one commit.
     - **One track** — One spec and one plan for the whole request.
     - Type your own answer
   - On **Track set**: read [new-track-set.md](new-track-set.md), follow it, and stop this workflow.
   - On **One track**: continue with §2.2.

### 2.2 Interactive Specification Gathering (**Specification**)

1. Announce: "I'll now guide you through a series of questions to build a comprehensive specification (`spec.md`) for this track."

2. **Graph Context Probe (optional, TypeScript projects only):** Before any questions, check whether the codebase graph is available so questioning can be informed by real structural data.

   **Availability + freshness gate** (both must pass):
   - **Availability:** `command -v build-graph >/dev/null 2>&1`
   - **Freshness:** `graph.db` exists at the project root and its mtime is within the last 24 hours.

   **If both pass and the Tech Stack includes TypeScript:**
   - Run `build-graph stats ./graph.db` once to capture the codebase shape.
   - From the user's track description, extract 1–3 keywords for the feature area and run `build-graph search ./graph.db <keyword>` for each.
   - Use the results to inform at least one questioning batch (e.g., reference existing modules by name, surface adjacent files, ask whether a found symbol is the right integration point).

   **If either check fails (or non-TS project):**
   - Emit exactly one of these notes (whichever applies first) to the user-visible output and continue with the classic grep-based path:
     - `Note: build-graph not on PATH — skipping graph-aware context probe.`
     - `Note: graph.db is missing — skipping graph-aware context probe.`
     - `` Note: graph.db is stale (>24h) — skipping graph-aware context probe. Run `build-graph scan . ./graph.db` to refresh. ``
   - Do not halt.

3. **Choose Spec Format (Mode Selection):** Before any other questions, ask the user how the spec should be structured.
   - Header: `Spec format`
   - Question: "How should this track's spec be structured?"
   - Options:
     - **Story-shaped spec (Recommended for features)** — Decompose requirements into user stories with Gherkin acceptance criteria, T-shirt sizes, and priorities. Enables sprint metadata and velocity tracking.
     - **Classic FR list** — Numbered functional requirements (FR-1, FR-2…). Best for bug fixes, chores, and simple refactors.
   - **Default suggestion:** If the inferred track type is `feature`, recommend Story-shaped. Otherwise recommend Classic.
   - Record the selection as `spec_mode = story | classic` and use it to branch the remaining steps in this section.

4. **Questioning Phase:** Ask questions to gather details for the `spec.md`. You must batch up to 4 related questions in a single prompt to streamline the process. Tailor questions based on `spec_mode` and the track type.
   - Wait for the user's response after each prompt.
   - **Question Classification:** Before formulating any question, classify its purpose as either "Additive" or "Exclusive Choice":
     - **Additive** (multi-select): For brainstorming and defining scope (e.g., features, goals). Use "(Select all that apply)".
     - **Exclusive Choice** (single answer): For foundational, singular commitments (e.g., selecting a primary technology).
   - **Format:** For each question:
     - Header: Short label (max 16 chars)
     - Provide 2-3 plausible options based on context, each with a label and description
     - Last option: "Type your own answer"
   - **If the Graph Context Probe (step 2) ran successfully:** Cite a specific finding from `build-graph` results in at least one batch of this Questioning Phase (e.g., "I see `validateToken` is called from 4 files including `auth/middleware.ts` — should the new behavior live there or in a sibling module?"). Generic, codebase-blind questions are forbidden when the graph was available.
   - **If `spec_mode = story` (Story-shaped path):**
     - First, ask for the **Sprint Goal**: a single sentence describing the outcome of completing this track. This becomes the spec's Overview anchor and the `sprint.goal` in metadata.
     - Then ask the user to enumerate the **user stories** for this track. For each story, gather (batched per story, ≤4 prompts):
       1. Short title (≤8 words) and the Connextra triplet (`As a <role>`, `I want <capability>`, `So that <outcome>`).
       2. Gherkin acceptance criteria (1–5 `Given … When … Then …` bullets per story).
       3. Estimate: `S | M | L | XL` (T-shirt size).
       4. Priority: `Must | Should | Could`.
     - Continue until the user signals "no more stories".
   - **If `spec_mode = classic` (Classic path):**
     - **For Features:** Ask 3-4 questions about functionality, implementation approach, interactions, inputs/outputs.
     - **For Bugs/Chores:** Ask 2-3 questions about reproduction steps, scope, success criteria.
   - **Brownfield:** Formulate questions specifically aware of the analyzed codebase. Do not ask generic questions when the answer is already in the files.
   - Confirm your understanding by summarizing before moving to drafting.

5. **Surface Relevant Tech Debt:** Resolve **Tech Debt Registry** (if it exists).
   - Check line count with `wc -l`. If over 50 lines, summarize or prune before loading.
   - If the file exists, scan for `Open` items relevant to the feature area.
   - If relevant items are found, present them: "There are open tech debt items that may relate to this track. Would you like to address any of them?"
   - If the file does not exist, skip silently.

   - For a feature track only (not a bug, a chore, or a track whose approach Daniel already set), call the move-37 skill once before you draft the spec; an unattended session records the moves in spec.md under "## Approaches considered", takes the recommendation, and never waits.

6. Draft **Specification** (`spec.md`) with:
   - Overview
   - **If `spec_mode = story`:** `## Stories` section (one `### Story S<n>: <title>` block per story — see schema below)
   - **If `spec_mode = classic`:** `## Functional Requirements` section (FR-1, FR-2, …)
   - Non-Functional Requirements (if applicable)
   - Acceptance Criteria (track-level)
   - Out of Scope

   **Story block schema (when `spec_mode = story`):**
   ```markdown
   ### Story S<n>: <short title>
   **As a** <role>
   **I want** <capability>
   **So that** <outcome>

   **Acceptance Criteria:**
   - Given <context>, When <action>, Then <observable outcome>.
   - Given …, When …, Then ….

   **Estimate:** S | M | L | XL
   **Priority:** Must | Should | Could
   ```

   **Backward-compat rule:** Any downstream workflow that reads `spec.md` must treat the absence of a `## Stories` section as classic mode and proceed silently — no halt, no warning, no migration prompt.

7. Present draft for review with embedded content:
   > "Please review the drafted Specification below. Does this accurately capture the requirements?"
   > ```markdown
   > [spec content]
   > ```
   > Options: **Approve** (proceed to planning) / **Revise** (modify requirements)

8. Revise until confirmed

### 2.3 Plan Generation (**Implementation Plan**)

1. Announce: "Now I will create an **Implementation Plan** (`plan.md`) based on the **Specification**."

2. Read:
   - Confirmed **Specification** content
   - **Workflow**
   - **Lessons Learned** (if it exists): Check line count with `wc -l` first. If over 50 lines, summarize or prune before loading. Use its contents to:
     - Identify known gotchas relevant to the track type or feature area.
     - Adjust task complexity estimates based on "Planning Improvements" entries.
     - Note relevant patterns in the generated plan.
   - If **Lessons Learned** does not exist, log a warning and continue.

3. **Blast-Radius Probe (optional, TypeScript projects only):** If the Graph Context Probe in §2.2 step 2 succeeded (build-graph available and graph.db fresh and project is TS), enrich the upcoming plan with blast-radius data.

   For each exported symbol named in the confirmed **Specification** (function, class, interface, schema), run:
   ```bash
   build-graph callers ./graph.db <SymbolName>
   ```
   Capture the caller count and the top-N caller file paths (N ≤ 5) per symbol. In the next step, every story-phase that touches one of these symbols must include a `_Blast radius:_` line under its heading listing the caller count and top callers.

   **If the §2.2 probe was skipped (any gate failed):** Skip this Blast-Radius Probe silently — no additional note (the §2.2 skip note already informed the user). Generate the plan without `_Blast radius:_` lines.

4. Generate **Implementation Plan** (`plan.md`):
   - Hierarchical structure: Phases → Tasks → Sub-tasks
   - **If `spec_mode = story` (story-shaped plan):**
     - Generate **one Phase per story** in the spec's `## Stories` section. Each phase uses the heading:
       ```markdown
       ## Phase S<n>: <story title>
       _Story ref: spec.md#story-s<n>_
       ```
       where `<n>` and `<story title>` match the `### Story S<n>: <title>` heading in `spec.md` exactly.
     - **If the Blast-Radius Probe (step 3) ran for this phase's exported symbols**, append an italicized line immediately under `_Story ref:_`:
       ```markdown
       _Blast radius: <SymbolA> (<n> callers: file1.ts, file2.ts, …), <SymbolB> (<n> callers: …)_
       ```
     - Inside each story-phase, enforce the Contract-First pipeline as sub-task families:
       1. **Contract & Schema Definition** tasks
       2. **Test** tasks
       3. **Implement** tasks
       4. **Generate Docs & Doctor** tasks
       For documentation-only or workflow-change tracks where the strict pipeline doesn't literally apply, use the equivalent ordering: Define acceptance criteria → Edit reference/asset files → Verify.
     - If **Workflow** defines "Phase Completion Verification Protocol", append to each story-phase:
       ```markdown
       - [ ] Task: Measure - User Manual Verification 'Phase S<n>: <story title>' (Protocol in workflow.md)
       ```
   - **If `spec_mode = classic` (classic plan):**
     - Use the existing phase structure. The plan must include the following phases in order:
       1. **Contract & Schema Definition:** Update or create strict schemas (e.g., Zod, OpenAPI) and contracts.
       2. **Test:** Write contract/unit tests for the new features.
       3. **Implement:** Implement the service/repo/backend/UI based on the contracts.
       4. **Generate Docs & Doctor:** Run `measure/generate.sh` to update generated facts, and run `measure/doctor.sh` to pass architectural linters.
     - **If the Blast-Radius Probe (step 3) ran for any phase's exported symbols**, append a `_Blast radius: …_` line under that phase heading using the same format as story-shaped plans.
     - If **Workflow** defines "Phase Completion Verification Protocol", append to each phase:
       ```markdown
       - [ ] Task: Measure - User Manual Verification '<Phase Name>' (Protocol in workflow.md)
       ```
   - Include `[ ]` status markers for every task and sub-task:
     ```markdown
     - [ ] Task: Define User Model Contract
         - [ ] Update Zod schema for User
         - [ ] Export schema from feature root
     ```

5. Present draft for review with embedded content:
   > "Please review the drafted Implementation Plan below. Does this look correct and cover all the necessary steps?"
   > ```markdown
   > [plan content]
   > ```
   > Options: **Approve** (proceed) / **Revise** (modify implementation steps)

6. Revise until confirmed

### 2.4 Skill Recommendation (Interactive)

1. **Analyze Needs:**
   - Use Vercel's Skills registry (`https://skills.sh/`).
   - Execute `npx -y skills search <query>` using keywords from the **Tech Stack** and confirmed **Specification**.
   - Review the results and identify relevant skills that are not yet installed (check `.claude/skills/`).

2. **Recommendation Loop:**
   - **If relevant missing skills are found:**
     - Ask: "I've identified some skills that could help with this track. Would you like to install any of them?"
     - Present options with labels and descriptions explaining relevance. Multi-select enabled.
   - **Install:** If the user selects any skills, for each:
     - Create directory at `.claude/skills/<skill-name>/`
     - Execute `npx -y skills add <skill-name>` or download from URL
   - **If no missing skills found:** Skip this section.

### 2.4.1 Skill Reload Confirmation

1. **Execution Trigger:** Run this step only when you installed new skills in the previous section.
2. **Notify and Pause:** "New skills installed. Please reload your skills to enable them. Let me know when you have done this." Do not ask a question here — make a statement and wait.
3. **Wait for Confirmation:** Pause and wait for the user to confirm they have reloaded the skills.

### 2.5 Create Artifacts

1. Check for existing track names:
   - Resolve **Tracks Directory**.
   - List directories in the **Tracks Directory**.
   - Extract short names from track IDs
   - If proposed name matches existing, halt and suggest different name

2. Generate Track ID: `shortname_YYYYMMDD`

3. Create directory in the **Tracks Directory**: `measure/tracks/<track_id>/`

4. Create `metadata.json`:
   ```json
   {
     "track_id": "<track_id>",
     "type": "feature",
     "status": "new",
     "created_at": "YYYY-MM-DDTHH:MM:SSZ",
     "updated_at": "YYYY-MM-DDTHH:MM:SSZ",
     "description": "<Initial user description>",
     "estimated_tasks": null,
     "actual_tasks": null,
     "deviation_notes": "",
     "sprint": {
       "goal": "<sprint goal from spec Overview>",
       "stories": [
         { "id": "S1", "title": "<story title>", "size": "S|M|L|XL", "priority": "Must|Should|Could", "status": "pending" }
       ],
       "demo_notes": null,
       "retro_ref": null
     }
   }
   ```

   **Sprint object rules:**
   - **Include** the `sprint` key ONLY when `type = "feature"` AND `spec_mode = story` (the spec has a `## Stories` section).
   - **Omit** the `sprint` key entirely (do not write `null` or `{}`) for: `bug`, `chore`, or any classic-FR-list feature track.
   - **Populate from spec:** `sprint.goal` is taken from the spec's Overview (or the explicit Sprint Goal captured in §2.2); each `sprint.stories[]` entry mirrors one `### Story S<n>:` block in `spec.md` (id, title, size, priority all match exactly; status starts as `"pending"`).
   - **Allowed `status` values:** `pending | in-progress | done | partial | dropped`.
   - **Downstream readers** must treat the absence of `sprint` as classic mode and proceed without warnings.

   **Set object rule:** Do NOT write a `set` key here. Only the track set workflow ([new-track-set.md](new-track-set.md) §2.9 step 4, and §3.0 step 5 when a track joins a set later) writes `set = {id, order, depends_on}` for the members of a track set. Readers treat the absence of `set` as a standalone track, with no warning.

5. **Create Track Index:** Create `measure/tracks/<track_id>/index.md` with:
   ```markdown
   # Track <track_id> Context

   - [Specification](./spec.md)
   - [Implementation Plan](./plan.md)
   - [Metadata](./metadata.json)
   ```

6. Write files:
   - **Specification** (`spec.md`)
   - **Implementation Plan** (`plan.md`)

7. Update **Tracks Registry** (`measure/tracks.md`):
   ```markdown

   ---

   - [ ] **Track: <Track Description>**
     *Link: [./tracks/<track_id>/](./tracks/<track_id>/)*
   ```

8. **Populate `estimated_tasks`:** Count the total number of top-level tasks in the finalized `plan.md` and write that value into `metadata.json` as `estimated_tasks`.

9. **Spec Review (fresh subagent):** Run one independent review of `spec.md` and `plan.md` before the track commit.
   1. Resolve the standard as `references/spec-review.md` in the base directory of this skill.
   2. When the harness has no tool that starts a subagent with a fresh context, tell the user: "This harness cannot start a fresh subagent, so the spec review did not run. I recorded this in spec-review.md." Write the not-run form to `measure/tracks/<track_id>/spec-review.md`, and add the line `- [Spec Review](./spec-review.md)` to the track `index.md`. The not-run form holds the line `Spec review: not run (no subagent tool)`. Then go to step 10, and do not wait. Never run the review in this context.
   3. Spawn one fresh subagent. Give the subagent the absolute paths of the standard, `spec.md`, and `plan.md`. Give it the absolute paths of the resolved Product Definition, Tech Stack, and Workflow. Give the subagent no conversation history, no answers from the questioning phase, and no summary of your own. Give it no secrets, credentials, tokens, or environment values.
   4. Check the returned text for a secret value (a key, a token, a password). When one occurs, replace the value with its file and line; when the location is unknown, write `secret redacted (location unknown)`. Write the returned text without other changes below the header lines of the Report Layout in `measure/tracks/<track_id>/spec-review.md`. The reviewer writes only the three `###` subsections of one round. The author (the main agent) writes the other lines. Set `Author model:` to the model id that the harness reports for this session, or `unknown`. Set `Reviewer:` to the subagent type and the model id that it was given, or `unknown`. Write `Date:`. Add the line `- [Spec Review](./spec-review.md)` to the track `index.md`.
   5. Show the user the two paraphrase sections and each Blocker and Major finding. Ask the user to compare the paraphrase with the intent and to pick the findings to fix.
      - Header: `Spec review findings`
      - Question: "Which findings should I fix? Name each finding by its id, for example F1 or F3."
      - Options:
        - **Fix the selected findings** — Apply the user's picks to `spec.md` and `plan.md`.
        - **Fix none** — Apply no fix.
        - Type your own answer
      Wait for the user's response.
   6. Apply the picked fixes to `spec.md` and `plan.md`. The author (the main agent) writes the `### Author Response` lines: one line for each finding, in the form that the standard gives: `FIX`, `CONTEST(<evidence>)`, `ESCALATE(<reason>)`, or `DECLINE`. Nit findings get `DECLINE` unless the user picks them.
   7. When `spec.md` or `plan.md` changed, or when a finding has a `CONTEST` disposition, run one second round with a new fresh subagent, even when neither file changed. Give it the same paths and the Round 1 findings with the author responses. Give it each CONTEST item with its evidence, and give it each ESCALATE item. The reviewer withdraws or keeps each CONTEST item. The author (the main agent) writes the `## Round 2` heading. Before you append the Round 2 text, check it for a secret value (a key, a token, a password), as in sub-step 4. When one occurs, replace the value with its file and line. Append the returned sections under that heading, and show the result to the user.
   8. There is at most one re-review. Show the user each ESCALATE item and each CONTEST item that the reviewer kept. Ask the user to decide each item.
      - Header: `Spec review dispositions`
      - Question: "Should I fix each item, or accept it as a risk? Name each item by its id."
      - Options:
        - **Fix the selected items** — Apply the user's picks to `spec.md` and `plan.md`.
        - **Accept the selected items as risks** — Record the items under `## Accepted Risks`.
        - Type your own answer
      Wait for the user's response.
      Ask the user to approve the commit or to stop.
      - Header: `Spec review commit`
      - Question: "Do you approve the commit? Approving also writes the remaining findings under `## Accepted Risks` and finalises the report."
      - Options:
        - **Approve the commit** — Continue to step 10.
        - **Stop** — End the workflow without a commit. The track files stay on disk uncommitted, and you tell the user so. To resume later, re-run this step (the review text and the pending report lines are already on disk), then commit after the user approves.
        - Type your own answer
      Wait for the user's response. Step 10 runs only after the user approves the commit.
      The author (the main agent) writes each remaining Blocker and Major finding under `## Accepted Risks` of the report. This happens only after the user approves the commit. Until then, the remaining findings stay in the round sections.
   9. When the plan changed, count the top-level tasks again and update `estimated_tasks`.

10. **Commit Changes:** Stage the **Tracks Registry** and all new track files. Commit with message `chore(measure): Add new track '<track_description>'`.

11. Announce completion:
    > "New track '<track_id>' has been created and added to the tracks file. You can now start implementation by running `implement`."

**Project metadata keys (after step 4).** Read every `metadata.json` in the Tracks Directory (or in `measure/archive/` when the directory has no track). Add the keys that every one of those files has and that the Measure schema does not have (for example `workstream` or `evidence`), with a value for this track. Do not copy a key that only some tracks have. If a project rule needs a field to be non-empty, fill it. ([new-track-set.md](new-track-set.md) §2.9 step 4 item 5 applies the same rule to set members.)
