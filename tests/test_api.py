from __future__ import annotations

import unittest

from fastapi.testclient import TestClient

from production_ops_agent.api import create_app
from production_ops_agent.config import Settings


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        app = create_app(Settings(planner_mode="rule_based", checkpoint_backend="memory"))
        self.client_context = TestClient(app)
        self.client = self.client_context.__enter__()

    def tearDown(self) -> None:
        self.client_context.__exit__(None, None, None)

    def test_health_and_approval_flow(self) -> None:
        health = self.client.get("/healthz")
        self.assertEqual(health.status_code, 200)

        created = self.client.post(
            "/v1/runs",
            json={
                "objective": "将 service: payment-api 发布到 v1.4.2",
                "requester": "api-test",
                "dry_run": True,
            },
        )
        self.assertEqual(created.status_code, 201)
        run = created.json()
        self.assertEqual(run["status"], "waiting_approval")

        approved = self.client.post(
            f"/v1/runs/{run['run_id']}/approval",
            json={
                "approved": True,
                "approver": "api-reviewer",
                "reason": "test",
            },
        )
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "completed")

        fetched = self.client.get(f"/v1/runs/{run['run_id']}")
        self.assertEqual(fetched.status_code, 200)
        self.assertEqual(fetched.json()["status"], "completed")

    def test_missing_run_returns_404(self) -> None:
        response = self.client.get("/v1/runs/not-found")
        self.assertEqual(response.status_code, 404)


if __name__ == "__main__":
    unittest.main()
