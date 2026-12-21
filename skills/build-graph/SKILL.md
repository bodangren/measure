---
name: build-graph
description: |
  Build and query a SQLite knowledge graph of a TypeScript codebase. Use this
  skill for structural code questions, callers, dependencies, paths, impact,
  architecture, and documentation-contract audits.
---

# build-graph

`repo-graph` is the canonical executable. It scans TypeScript through the
shared ts-morph AST pipeline and persists one deterministic SQLite graph.

## First-contact workflow

From the repository root:

```bash
test -f graph.db && test "$(find graph.db -mmin -1440 -print)" || repo-graph scan . ./graph.db
repo-graph stats ./graph.db
```

After a small structural edit, update the graph with the changed files:

```bash
repo-graph update ./graph.db src/file1.ts src/file2.ts
```

Use `repo-graph` before grep for structural questions:

```bash
repo-graph search ./graph.db foo
repo-graph callers ./graph.db foo
repo-graph deps ./graph.db module.ts --downstream
repo-graph path ./graph.db A.ts B.ts
repo-graph inspect ./graph.db SymbolName
```

For monorepos, the scanner discovers package `tsconfig.json` boundaries and
stores the owning package in `nodes.package_id`. Use `--from-package=P` and
`--to-package=P` on `deps` and `callers` when narrowing cross-package queries.

## Commands

```bash
repo-graph init <db>
repo-graph scan <project-dir> <db> [--config <path>] [--include <glob>]
repo-graph update <db> [<file> ...] [--json]
repo-graph query [--json] <db> <sql>
repo-graph search <db> <keyword> [--json] [--limit N] [--type=T]
repo-graph deps <db> <node> [--downstream] [--json] [--depth N]
repo-graph callers <db> <function> [--json] [--depth N]
repo-graph path <db> <from> <to> [--json]
repo-graph stats <db> [--json]
repo-graph files <db> [pattern] [--json] [--limit N]
repo-graph inspect <db> <node> [--json]
repo-graph explore <db> <query> [--json] [--limit N] [--depth N] [--include-source]
repo-graph affected <db> [file ...] [--stdin] [--json] [--depth N] [--tests-only]
repo-graph impact <db> <node-or-file> [--json] [--depth N] [--edge-type T]
repo-graph audit <db> [--json] [--docs] [--include-internal]
repo-graph verify <db> <symbol> [--new-sig <signature> | --diff <git-ref>] [--changed <file>...] [--file <path>] [--guards <path>] [--depth N] [--json]
```

`--json` is the machine-readable form. Exit codes are 0 success, 1 not
found/issues, 2 ambiguous, 3 misuse, and 4 runtime failure. `verify` reuses
codes 0, 1, and 2 for pass, fail verdict, and no verdict.

`impact` uses a direction-preserving, cycle-safe BFS over persisted edges. A
file root remains a file root and expands to every explicitly contained
symbol; it never chooses one arbitrary child. Each relationship includes its
actual endpoints, traversal direction, depth, and persisted node path.
`affected` traverses only the declared impact edge types and returns only
graph-connected files classified by path-anchored test/route/component/data
access rules.

## Verify

Run `verify` before a commit that changes an exported symbol. The verb reads
the graph and never writes to it. It resolves one function, class, interface,
or type alias. It lists callers to depth 3 from the reach table, or from BFS
when the table is missing. It classifies the change as `additive`, `breaking`,
or `none`. It reports direct callers in files that are not in `--changed` or `--diff`.
It then evaluates the guard rules and prints each rule as pass or fail.

```bash
repo-graph verify ./graph.db normalizeRole --new-sig "(role: unknown, fallback?: string) => string" --changed src/auth.ts --json
repo-graph verify ./graph.db normalizeRole --diff HEAD~1 --json
```

`--new-sig` takes a signature such as `(a: number, b?: string) => number`.
`--diff <ref>` compares the working tree with a git ref and supplies the changed
files. It replaces `--new-sig` and `--changed`. `--file` resolves an ambiguous
name. `--depth N` defaults to 3. Exit code 0 means pass: additive, or breaking
with every direct caller changed, and all guards pass. Exit code 1 means a fail
verdict: an uncovered direct caller or implementor, or a failed guard. With the
JSON error object, exit code 1 is a missing database. Exit code 2 means no
verdict could be established: usage error, unknown symbol, ambiguity, unknown
baseline, stale file, bad guard file, failed git diff, or type consumers not in
the graph. The safe call is
`repo-graph verify <db> <symbol> --diff <pre-edit-commit-sha> --json`. Only
exit 0 allows the commit. Exit 2 is never a pass.

With `--json`, stdout is one JSON object with these stable keys:

```json
{
  "symbol": "normalizeRole",
  "file": "./src/auth.ts",
  "change": "breaking",
  "callers": [{"file": "./src/a.ts", "symbol": "caller", "depth": 1}, {"file": "./src/c.ts", "symbol": "indirect", "depth": 2}],
  "uncovered": [{"file": "./src/a.ts", "symbol": "caller", "depth": 1}],
  "uncoveredTransitive": [{"file": "./src/c.ts", "symbol": "indirect", "depth": 2}],
  "guards": [{"id": "auth-pair", "kind": "co-change", "pass": true}],
  "verdict": "fail",
  "freshness": {"stale": [], "missing": [], "checkedAt": 1795953425717}
}
```

A usage error emits `{"error": "..."}`. An ambiguous name adds a `candidates`
array.

The verdict is `pass`, `fail`, or `unknown`. An `unknown` verdict means a
breaking change to a class, interface, or type alias has no consumer edges in
the graph. The scan records `implements` and `extends` edges but no type-use
edges, so an empty caller list cannot prove coverage. The JSON adds a `message`
field: `type consumers are not in the graph: coverage unknown. Check the type
consumers with the compiler (tsc --noEmit)`. The exit code is 2.

Verify classifies by text. It reports `additive` or `none` only when it can show that every old use stays valid. All other changes are `breaking`. Additive changes are: a new optional trailing parameter or default value, a new export, an interface that gains an optional member, a type literal that gains an optional property, a wider parameter type, and a narrower return type. The rest of the declaration must be unchanged. Breaking changes include: a wider return type (a caller can assign the result to the old type), a changed generic or overload set, a removed return annotation, a class that gains a member, and a wider type alias. `none` means the declaration text is identical after comment and whitespace normalization. A TypeScript-compiler assignability check is the full fix.

The verdict uses direct callers and implementors (depth 1). A direct caller outside the changed set is in `uncovered`. Callers at depth 2 and deeper outside the changed set are in `uncoveredTransitive` as possible impact. They never change the exit code. `callers` lists every caller to `--depth`. The scan records `implements` and `extends` edges, so an implementor or extender of a changed interface or class is a direct caller.

With `--new-sig`, the old declaration comes from git HEAD (or from the graph signature column when a scan stores one). The edited working tree is never the old declaration. When git has no copy and the file changed after the scan, verify exits 2 with `old signature unknown: use --diff <ref>`. A stale file outside the changed set also gives exit 2 and advises `repo-graph update`. The defining file always counts as changed.

`--diff` resolves the ref once to a commit sha with `git rev-parse`. A range, a leading dash, or a ref that is not a commit gives exit 2. Only exported declarations can be verified. `--file` takes the exact path of the defining file, not a suffix. Paths are canonical: `./`, `..`, backslashes, and symlinks resolve to one real path.

The command line is strict. An unknown option, an extra positional, a missing value, a flag given as a value, a repeated option, or the `--flag=value` form gives exit 2 before the database opens. With `--json` the error is one JSON object. A missing database file gives exit 1 with `Database not found`.

Guard rules live in `<db-dir>/verify-guards.json` by default. `--guards <path>`
overrides the location.

```json
{
  "rules": [
    {"id": "pair-auth", "kind": "co-change", "when": "src/auth.ts", "require": ["src/session.ts", "src/**/auth.ts"]},
    {"id": "no-ui-to-db", "kind": "boundary", "when": "src/ui/**", "deny": "src/db/**"}
  ]
}
```

Each rule needs a text `id` and a `kind` of `co-change` or `boundary`. `when`,
`require`, and `deny` take one glob or an array of globs. `co-change` passes
when no changed file matches `when`, or when a changed file matches `require`.
`boundary` fails when a changed file matches `when` and `deny`, and an impact
edge joins the two sets. Paths match relative to the project root when they
sit inside it. A `boundary` rule reads edges of the scanned graph. It cannot see a
new edge in a pending edit.

## Contracts

A scan also stores HTTP and env contracts. HTTP ids have the form
`http:<METHOD> <path>`. The segments `[id]`, `:id`, and `${id}` become `{}`. Env
ids have the form `env:<NAME>`. Route handlers and env-file writes provide
contracts. Direct `fetch(...)` call sites and `process.env.NAME` reads consume
them. The `provides` and `consumes` edges carry `file` and `line` in metadata and
stay outside impact traversal.

Query a contract and its edges by id:

```bash
repo-graph query ./graph.db "SELECT id FROM nodes WHERE type='contract' AND id LIKE 'http:%'"
repo-graph query ./graph.db "SELECT source, metadata FROM edges WHERE target='env:DATABASE_URL'"
```

`repo-graph audit ./graph.db --json` adds the `contractOrphans` key. It holds
`matched`, `unresolved`, `deadRoutes`, `unservedFetches`, `unreadEnvs`, and
`unsetEnvs`. Each orphan entry holds `kind`, `contractId`, `file`, and `line`.
Text output adds a `contract_orphans` table. A provider without a consumer is a
dead route or an unread env. A consumer without a provider is an unserved fetch
or an unset env. Dynamic fetch targets that cannot be normalized are counted as
`unresolved`, not as orphans. Per-file counts sit under meta key
`contract_unresolved`. HTTP matching pairs exact canonical ids first, then
matches a literal fetch segment against a parameter route segment with the same
method and segment count. A graph without the contract-layer initialization
marker reports `initialized: false` with a `diagnostic` instead of partial
orphan results; run a full scan to initialize.

Framework-called routes go in `build-graph.config.json` below the project root:

```json
{"contracts": {"allow": ["http:GET /api/health", "http:POST /webhooks/example"]}}
```

Only dead-route orphans use the allow list. Env writes come from `.env`,
`.env.example`, `.env.local`, `turbo.json` (`env`, `globalEnv`, and task-level
`env` lists), docker-compose `environment` sections, and `next.config`
(`js`, `mjs`, `ts`). Only variable names and source lines are stored;
values are never stored. Discovery is project-root only. An env-file edit alone
does not refresh contracts in a bounded update; use a full scan. Wrapper fetch
calls, `process.env["NAME"]`, and destructured reads are not matched. A fetch
whose method cannot be resolved statically is counted as unresolved. Contract
checks are static dependency review evidence. They are not a security check and
not a coverage proof.

Orphan output is not reliable for env contracts (next.config providers). Treat unset-env and unread-env results as advisory.

## Schema

```sql
nodes(
  id, type, name, file_path, line_start, line_end, summary,
  documentation, tags, complexity, language_notes, layer_id, package_id
)
edges(id, source, target, type, direction, weight, metadata)
files(path, content_hash, size, modified_at, indexed_at, node_count, errors)
layers(id, name, description, node_ids)
tour_steps(order_index, title, description, node_ids)
meta(key, value)
```

Node types include `file`, `function`, `class`, `interface`, `type_alias`,
`variable`, `schema`, `field`, `route`, `param`, and `contract`. Edge types
include `contains`, `imports`, `extends`, `implements`, `calls`, `has_field`,
`references`, `renders`, `uses_hook`, `queries`, `mutates`, `param_flow`,
`tested_by`, `provides`, and `consumes`.

`documentation` is versioned JSON with normalized description, parameter
descriptions, return description, supported tags, and declaration form. The
same payload is available from `inspect`, search JSON, and persisted scans.

## Freshness and audit

Freshness compares the recorded file size, mtime, and SHA-256 content hash to
live files. Touching, editing, moving, or deleting a file is reported as
stale/missing until a successful scan or update. Full and update mutations
refresh `files` and the FTS index atomically with graph rows.

Use the documentation audit for exported/public API contracts:

```bash
repo-graph audit ./graph.db --docs --json
repo-graph audit ./graph.db --docs --include-internal
```

Categories include missing JSDoc/description, missing or mismatched params,
missing returns, duplicate/extra tags, and unsupported declaration forms.
Constructors, `void`, and `Promise<void>` do not require `@returns`.

Standalone audit also reconstructs supported scanner-derived field and route
identities from live source using the shared extractor. It does not require a
full graph rescan. In JSON output:

- `derivedNodes.current` contains persisted field/route identities still
  present in source;
- removed or renamed identities appear in `derivedNodes.stale` and
  `staleSymbols`;
- `unauditedSymbols` and `derivedNodes.unsupported` are only for source forms
  the shared extractor cannot identify, and include a reason.

Supported field/route forms must not be disclosed as unaudited. Unsupported
forms remain explicit audit findings so an audit cannot silently claim complete
coverage. The shared forms include the scanner's `defineTable`, `z.object`,
supported object-schema, and recognized route declaration extraction rules.

Import edges persist `ImportResolutionMetadata` in `edges.metadata`:

| `resolution` | `actionability` | Use |
|---|---|---|
| `resolved-internal` | `non-actionable` | Indexed internal target. |
| `intentionally-excluded` | `non-actionable` | `generated`, `declaration-only`, `non-typescript`, or `excluded-by-config`. |
| `external` | `non-actionable` | `external-package` or another external module. |
| `unresolved` | `actionable` | Missing internal target; `reason: missing-internal-target`. |
| `unresolved` | `non-actionable` | Unresolved package alias/module; `reason: unresolved-module`. |

The complete reason vocabulary is `generated`, `declaration-only`,
`non-typescript`, `excluded-by-config`, `external-package`,
`missing-internal-target`, and `unresolved-module`. Use the persisted metadata
when deciding whether an orphan import is actionable; do not infer it from
paths. Generated declarations and CSS imports are non-actionable, while a
missing internal TypeScript target remains an actionable audit failure.

Expected external and unresolved call targets are represented explicitly and
excluded from broken-internal-edge findings. Duplicate checks are scoped by
declaration identity, so parameters with the same name in different
functions are not false positives.

## Bounded incremental updates

For an explicit changed-file list, use the bounded update path and inspect its
receipt:

```bash
repo-graph update ./graph.db src/file1.ts src/file2.ts --json \
  >update.json 2>update.stderr
```

The default `ReconciliationClosureBudget` is `maxFiles: 512`, `maxDepth: 3`,
and `maxRelationshipOwners: 256`. Closure discovery records changed files,
reverse importers, relationship owners, and package owners with causes. The
normal result is `mode: "incremental"` with `fallbackToFullScan: false`.

Treat these fields as the operational work receipt:

- `changedFiles`, `scannedFiles`, and `affectedFiles` are the normalized path
  lists; `scannedFiles` includes read-only dependency context, while
  `affectedFiles` is the reconciled closure;
- `filesScanned` and `affectedFileCount` are the corresponding counts;
- `mutations` contains `nodesDeleted`, `nodesInserted`, `edgesDeleted`,
  `edgesInserted`, `filesUpdated`, `filesDeleted`, `ftsRowsUpdated`,
  `documentationRowsUpdated`, `placeholdersReconciled`, and
  `packageOwnershipUpdated`;
- `benchmark` contains `repositoryFileCount`, `graphFileCount`,
  `changedFileCount`, `affectedFileCount`, `scannedFileCount`, `elapsedMs`,
  `peakRssBytes`, `rowCounts` for nodes/edges/files/FTS rows, and `fallback`;
- `atomicity` asserts transactional publication, rollback on failure,
  preservation of unchanged rows, and repeats the mutation counts.

Benchmark proportionality is established from the repository/graph and
changed/affected/scanned file denominators. `scannedFileCount` can exceed
`affectedFileCount` because read-only context is included. `elapsedMs` and
`peakRssBytes` are receipts, not fixed machine-dependent SLAs.

Only these stable reasons permit an explicit update to fall back to a full
scan: `empty-input`, `missing-required-metadata`, `incompatible-schema`,
`affected-closure-too-large`, and `unsafe-resolution`. A fallback result has
`mode: "full-rescan"`, `fallbackToFullScan: true`, `fallbackReason`, and
`fallback.reason`/`fallback.message`. Its full-project file counts are not
evidence that the normal incremental path was bounded.

Update lifecycle diagnostics are a side channel. The CLI writes closure,
bounded-scan, persistence, fallback, and completion events to stderr; with
`--json`, stdout remains only the JSON result. Parse or redirect the two
streams independently and never accept mixed diagnostic text as JSON.

## Maintenance contract

After changing signatures, imports, schemas, or JSX, refresh the graph:

```bash
repo-graph update ./graph.db path/to/changed.ts
```

## Continuous improvement

When using `repo-graph` reveals a utility or `build-graph` skill problem, or
an improvement worth requesting, capture the observed behavior, expected
behavior, and a minimal reproduction for the required terminal checkpoint.
That checkpoint performs duplicate searches and records whether a report was
submitted, failed, or not warranted. The skill is named `build-graph`; all
executable examples invoke the canonical `repo-graph` binary. Never modify
`measure/automation-supervisor.py`.

## End-of-Workflow Defect/Friction Checkpoint

This is a required end-of-workflow checkpoint. Every workflow using this skill
must finish this checkpoint before it is declared complete, even when no issue
is reported. Record exactly one outcome: `submitted`, `submission-failed`, or
`no-report-warranted`.

1. **Guard the scope.** Report only a concrete defect or friction observed in
   the `repo-graph` utility or the `build-graph` skill during this workflow.
   Reports are limited to observed repo-graph utility or build-graph skill
   defects. Do not report unrelated defects from a consumer repository, and do
   not invent a report merely to satisfy this checkpoint.

2. **Search for duplicates first.** Before any issue creation, search both the
   open and closed issues in `bodangren/repo-graph`:

   ```bash
   gh issue list --repo bodangren/repo-graph --state open --search "<keywords>"
   gh issue list --repo bodangren/repo-graph --state closed --search "<keywords>"
   ```

   Record the searches and their relevant results. Do not create a duplicate;
   a consumer-repository symptom is not a repo-graph report unless this
   workflow observed a corresponding in-scope utility or skill defect.

3. **Record exactly one outcome.**
   - `submitted`: for an observed, in-scope, non-duplicate defect, create the
     issue with the canonical `repo-graph` utility context and record the
     created issue URL (for example, `https://github.com/bodangren/repo-graph/issues/123`):

     ```bash
     gh issue create --repo bodangren/repo-graph --title "<title>" --body "<observed behavior, expected behavior, and minimal reproduction>"
     ```
   - `submission-failed`: if issue creation was attempted but failed, record
     the actual underlying error returned by the submission command.
   - `no-report-warranted`: when no observed in-scope defect remains after the
     duplicate search, record this outcome and the concrete reason. Do not
     invent a report.

4. **Keep synchronization release-gated.** The Phase 1 baseline documents the
   pre-release tracked/installed checksum mismatch:

   | Copy | Path | SHA-256 |
   |---|---|---|
   | Tracked | `.agents/skills/build-graph/SKILL.md` | `dacbc72d35ca918d5765b888f2960c24e4c8141c366185eed77209c8bc880ca3` |
   | Installed | `/home/daniebo/.agents/skills/build-graph/SKILL.md` | `2c51a75013733725697a510a01d29c1abd091b4348866ead5dd1dbff984d1a6b` |

   During explicit release verification, compare both copies with
   `sha256sum` and record both paths, both values, and equality. Do not write
   outside the worktree or synchronize the installed copy during an ordinary
   workflow; installed-skill synchronization is release-gated and may happen
   only in the approved release-verification step. All executable examples in
   this checkpoint continue to use the canonical `repo-graph` name.
