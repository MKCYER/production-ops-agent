from __future__ import annotations

import unittest

from production_ops_agent.domain import PlannedAction, RiskLevel
from production_ops_agent.policy import PolicyViolation, SafetyPolicy


class SafetyPolicyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.policy = SafetyPolicy(allowed_tools=frozenset({"metrics.query", "deployment.execute"}))

    def test_read_only_plan_does_not_require_approval(self) -> None:
        actions = [
            PlannedAction(
                tool="metrics.query",
                arguments={"service": "payment-api"},
                reason="diagnose",
                risk=RiskLevel.READ_ONLY,
            )
        ]
        self.policy.validate_plan(actions)
        self.assertFalse(self.policy.approval_required(actions))

    def test_change_plan_requires_approval(self) -> None:
        actions = [
            PlannedAction(
                tool="deployment.execute",
                arguments={"service": "payment-api", "version": "v1.2.3"},
                reason="deploy",
                risk=RiskLevel.CHANGE,
            )
        ]
        self.assertTrue(self.policy.approval_required(actions))

    def test_unknown_tool_is_rejected(self) -> None:
        actions = [
            PlannedAction(
                tool="shell.exec",
                arguments={"command": "echo unsafe"},
                reason="not allowlisted",
            )
        ]
        with self.assertRaises(PolicyViolation):
            self.policy.validate_plan(actions)


if __name__ == "__main__":
    unittest.main()
