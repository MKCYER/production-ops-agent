from __future__ import annotations

import unittest

from production_ops_agent.agent.runtime import (
    AgentRuntime,
    InvalidRunStateError,
    RunNotFoundError,
)
from production_ops_agent.config import Settings


class AgentRuntimeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.runtime = AgentRuntime(
            Settings(planner_mode="rule_based", checkpoint_backend="memory")
        )

    def tearDown(self) -> None:
        self.runtime.close()

    def test_read_only_run_completes_without_approval(self) -> None:
        run = self.runtime.start(
            objective="检查 service: payment-api 的 CPU 指标",
            requester="tester",
            dry_run=True,
        )
        self.assertEqual(run["status"], "completed")
        self.assertEqual(run["pending_nodes"], [])

    def test_change_run_can_be_approved_and_resumed(self) -> None:
        run = self.runtime.start(
            objective="将 service: payment-api 发布到 v1.4.2",
            requester="tester",
            dry_run=True,
        )
        self.assertEqual(run["status"], "waiting_approval")
        self.assertEqual(run["pending_nodes"], ["approval"])
        resumed = self.runtime.approve(
            run["run_id"],
            approved=True,
            approver="reviewer",
            reason="test",
        )
        self.assertEqual(resumed["status"], "completed")

    def test_denied_change_is_rejected(self) -> None:
        run = self.runtime.start(
            objective="将 service: catalog-api 发布到 v2.0.0",
            requester="tester",
            dry_run=True,
        )
        denied = self.runtime.approve(
            run["run_id"],
            approved=False,
            approver="reviewer",
            reason="insufficient evidence",
        )
        self.assertEqual(denied["status"], "rejected")

    def test_missing_and_invalid_run_states_are_reported(self) -> None:
        with self.assertRaises(RunNotFoundError):
            self.runtime.get("missing-run")
        completed = self.runtime.start(
            objective="查看 service: payment-api 实例",
            requester="tester",
            dry_run=True,
        )
        with self.assertRaises(InvalidRunStateError):
            self.runtime.approve(
                completed["run_id"],
                approved=True,
                approver="reviewer",
            )


if __name__ == "__main__":
    unittest.main()
