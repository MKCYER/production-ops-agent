from __future__ import annotations

import unittest

from production_ops_agent.agent.core import OpsWorkflowCore
from production_ops_agent.domain import RunStatus
from production_ops_agent.planner import RuleBasedPlanner
from production_ops_agent.policy import SafetyPolicy
from production_ops_agent.tools import build_default_registry


class WorkflowCoreTests(unittest.TestCase):
    def setUp(self) -> None:
        self.registry = build_default_registry()
        self.core = OpsWorkflowCore(
            planner=RuleBasedPlanner(),
            registry=self.registry,
            policy=SafetyPolicy(allowed_tools=self.registry.allowed_tools),
        )

    def test_read_only_workflow_completes(self) -> None:
        state = {
            "run_id": "read-run",
            "objective": "检查 service: payment-api 的 CPU 指标",
            "requester": "tester",
            "dry_run": True,
        }
        state.update(self.core.plan(state))
        self.assertFalse(state["approval_required"])
        state.update(self.core.execute(state))
        state.update(self.core.verify(state))
        self.assertEqual(state["status"], RunStatus.COMPLETED.value)
        self.assertTrue(state["verification"]["success"])

    def test_change_workflow_waits_then_dry_runs(self) -> None:
        state = {
            "run_id": "change-run",
            "objective": "将 service: payment-api 发布到 v1.4.2",
            "requester": "tester",
            "dry_run": True,
        }
        state.update(self.core.plan(state))
        self.assertTrue(state["approval_required"])
        self.assertEqual(state["status"], RunStatus.WAITING_APPROVAL.value)
        state["approval"] = {
            "approved": True,
            "approver": "reviewer",
            "reason": "test",
        }
        state.update(self.core.execute(state))
        state.update(self.core.verify(state))
        self.assertEqual(state["status"], RunStatus.COMPLETED.value)
        self.assertEqual(state["results"][-1]["output"]["status"], "dry_run")


if __name__ == "__main__":
    unittest.main()
