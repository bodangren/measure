# The Agent Result Block

Every role writes its `MEASURE_AGENT_RESULT` block to the supplied `.log` file and ends its final message with the same block. Allowed `status` values are `pass`, `fail`, `complete`, `partial`, and `blocked`; Red also writes `baseline_sha` (PM, 2026-12-12). The block opens with the whole line `MEASURE_AGENT_RESULT` and closes with the whole line `END_MEASURE_AGENT_RESULT`.

Copy the run id from the handoff into the first field. A handoff with no run id gives a block with no `run_id` line.

```
MEASURE_AGENT_RESULT
run_id: <the run id of the handoff>
role: <the role of this session>
status: <pass|fail|complete|partial|blocked>
track: <the track id>
phase: <the phase>
baseline_sha: <Red: the supplied phase_base_sha>
commits: <the commit SHAs>
tests_run: <the commands and their results>
files: <the files changed>
plan_updates: <the plan lines changed>
known_failures: <the failures that stay>
handoff: <the next step and its owner>
END_MEASURE_AGENT_RESULT
```

A field that does not apply to the role stays out. The `run_id` line stays first.
