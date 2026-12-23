"""The role text keeps the facts that a word cut once removed.

Each fact here has no other source: the quota stop values, the reuse wording of
the phase acceptance, the UX Blocker rule, and the Green scope. A word cut must
replace text, so this file also holds the word limit of the skill and its roles.
"""

from __future__ import annotations

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
AGENTS = ROOT / "agents"
SKILL = ROOT / "skills" / "measure-orchestrator"
WORD_LIMIT = 25126


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class RoleFactsTest(unittest.TestCase):
    def test_the_orchestrator_states_the_quota_stops(self) -> None:
        body = text(AGENTS / "measure-orchestrator.md")
        self.assertIn("Claude and Codex stop at 95 %", body)
        self.assertIn("Ark by its daily budget", body)

    def test_the_phase_acceptance_names_the_commit_where_the_gate_ran(self) -> None:
        body = text(AGENTS / "measure-phase-acceptance.md")
        self.assertIn("passed by reuse from the commit where the gate ran", body)
        self.assertNotIn("passed by reuse from an earlier commit", body)

    def test_the_ux_role_names_no_link_it_does_not_give(self) -> None:
        body = text(AGENTS / "measure-ux-browser-review.md")
        self.assertNotIn("Daniel's link", body)

    def test_a_listed_ux_fault_defers_to_the_blocker_rule(self) -> None:
        body = text(AGENTS / "measure-ux-browser-review.md")
        self.assertIn("unless the Blocker rule below names it", body)

    def test_the_green_scope_does_not_reach_past_the_task(self) -> None:
        body = text(AGENTS / "measure-jr-green.md")
        self.assertNotIn("Change the sister pages also", body)
        self.assertIn("Change sister pages only when the task names them", body)

    def test_the_skill_and_its_roles_stay_under_the_word_limit(self) -> None:
        files = [SKILL / "SKILL.md", *sorted((SKILL / "references").glob("*.md")), *sorted(AGENTS.glob("measure-*.md"))]
        count = sum(len(path.read_text(encoding="utf-8").split()) for path in files)
        self.assertLessEqual(count, WORD_LIMIT, count)


if __name__ == "__main__":
    unittest.main()
