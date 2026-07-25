from __future__ import annotations

import unittest

from production_ops_agent.domain import PlannedAction, RiskLevel
from production_ops_agent.tools.registry import MockOpsBackend, build_default_registry


class ToolRegistryTests(unittest.TestCase):
    def setUp(self) -> None:
        self.backend = MockOpsBackend()
        self.registry = build_default_registry(self.backend)
        self.action = PlannedAction(
            tool="deployment.execute",
            arguments={
                "service": "payment-api",
                "version": "v1.2.3",
                "strategy": "canary",
            },
            reason="approved deployment",
            risk=RiskLevel.CHANGE,
        )

    def test_change_is_blocked_without_approval(self) -> None:
        result = self.registry.execute(
            self.action,
            approved=False,
            dry_run=False,
            run_id="run-1",
            action_index=0,
        )
        self.assertFalse(result.success)
        self.assertIn("Approval", result.error or "")

    def test_dry_run_never_calls_change_backend(self) -> None:
        result = self.registry.execute(
            self.action,
            approved=True,
            dry_run=True,
            run_id="run-1",
            action_index=0,
        )
        self.assertTrue(result.success)
        self.assertEqual(result.output["status"], "dry_run")
        self.assertEqual(self.backend.idempotency_cache, {})

    def test_idempotency_key_deduplicates_repeated_execution(self) -> None:
        first = self.registry.execute(
            self.action,
            approved=True,
            dry_run=False,
            run_id="run-1",
            action_index=0,
        )
        second = self.registry.execute(
            self.action,
            approved=True,
            dry_run=False,
            run_id="run-1",
            action_index=0,
        )
        self.assertTrue(first.success)
        self.assertFalse(first.output["deduplicated"])
        self.assertTrue(second.output["deduplicated"])
        self.assertEqual(first.output["operation_id"], second.output["operation_id"])


if __name__ == "__main__":
    unittest.main()
