"""A closeout needs a final acceptance that covers the current HEAD.

A record-only commit after the acceptance keeps the pass. A product change after
it makes the record stale, so the closeout refuses it (review finding N of the
close-on-green review).
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import unittest

import test_prereq as base  # a module import, so its cases do not run again here

TRACK = base.TRACK
CHECKER = base.SCRIPT.parent / "measure_interphase_checks.py"
FINAL = {
    "criteria_all_pass": True,
    "summary": "the card passes",
    "evidence": ["criteria met"],
    "commands": ["PROJECT_TESTS: true"],
    "changed_files": [],
    "retry_recommendation": "none",
    "confidence": "high",
}


class StaleFinalAcceptanceTest(unittest.TestCase):
    git = base.PrereqTest.git
    write = base.PrereqTest.write
    commit = base.PrereqTest.commit
    result = base.PrereqTest.result

    def setUp(self) -> None:
        base.PrereqTest.setUp(self)
        self.all_reviews(self.head1)

    def all_reviews(self, head: str) -> None:
        for role in ("review-a", "review-b", "review-c", "adversarial-testing"):
            self.result(role, head)

    def closeout(self) -> str:
        proc = subprocess.run([sys.executable, str(CHECKER), "closeout", "--repo", str(self.tmp), "--track", TRACK],
                              capture_output=True, text=True,
                              env={**os.environ, "MEASURE_LANE_STATE": str(self.tools / "lanes.json")})
        return proc.stdout

    def final(self, head: str) -> None:
        self.result("final-acceptance", head, **FINAL)

    def test_a_record_commit_after_the_acceptance_keeps_the_pass(self) -> None:
        self.final(self.head1)
        self.write(f"measure/runs/{TRACK}/note.log", "x\n")
        self.commit("records")
        self.assertNotIn("final acceptance is stale", self.closeout())

    def test_a_product_commit_after_the_acceptance_is_stale(self) -> None:
        self.final(self.head1)
        self.write("src/late.py", "x = 1\n")
        self.commit("late product code")
        output = self.closeout()
        self.assertIn("final acceptance is stale", output)
        self.assertIn("src/late.py", output)

    def test_a_record_without_an_audited_head_is_refused(self) -> None:
        self.final(self.head1)
        path = self.tmp / "measure" / "runs" / TRACK / f"final-acceptance-{self.head1[:8]}.json"
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload.pop("audited_head_sha")
        path.write_text(json.dumps(payload), encoding="utf-8")
        output = self.closeout()
        self.assertIn("names no audited_head_sha", output)


if __name__ == "__main__":
    unittest.main()
