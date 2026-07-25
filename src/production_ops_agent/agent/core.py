from __future__ import annotations

from typing import Any

from production_ops_agent.agent.state import AgentState
from production_ops_agent.domain import PlannedAction, RiskLevel, RunStatus
from production_ops_agent.planner import Planner
from production_ops_agent.policy import SafetyPolicy
from production_ops_agent.tools.registry import ToolRegistry


class OpsWorkflowCore:
    """Pure workflow logic; LangGraph supplies orchestration and persistence."""

    def __init__(
        self,
        planner: Planner,
        registry: ToolRegistry,
        policy: SafetyPolicy,
    ) -> None:
        self._planner = planner
        self._registry = registry
        self._policy = policy

    def plan(self, state: AgentState) -> AgentState:
        summary, raw_actions = self._planner.plan(
            state["objective"], self._registry.planner_catalog()
        )
        actions = [self._registry.enrich(action) for action in raw_actions]
        self._policy.validate_plan(actions)
        approval_required = self._policy.approval_required(actions)
        return {
            "summary": summary,
            "actions": [action.to_dict() for action in actions],
            "approval_required": approval_required,
            "status": (
                RunStatus.WAITING_APPROVAL.value if approval_required else RunStatus.EXECUTING.value
            ),
            "error": None,
        }

    def execute(self, state: AgentState) -> AgentState:
        approval = state.get("approval") or {}
        approved = bool(approval.get("approved")) or not state.get("approval_required", False)
        results: list[dict[str, Any]] = []
        for index, raw_action in enumerate(state.get("actions", [])):
            action = PlannedAction(
                tool=raw_action["tool"],
                arguments=raw_action["arguments"],
                reason=raw_action["reason"],
                risk=RiskLevel(raw_action["risk"]),
            )
            result = self._registry.execute(
                action,
                approved=approved,
                dry_run=state["dry_run"],
                run_id=state["run_id"],
                action_index=index,
            )
            results.append(result.to_dict())
            if not result.success:
                return {
                    "results": results,
                    "status": RunStatus.FAILED.value,
                    "error": result.error,
                }
        return {
            "results": results,
            "status": RunStatus.VERIFYING.value,
            "error": None,
        }

    @staticmethod
    def verify(state: AgentState) -> AgentState:
        results = state.get("results", [])
        success = bool(results) and all(result.get("success") for result in results)
        return {
            "verification": {
                "success": success,
                "checks": len(results),
                "message": (
                    "All planned actions completed successfully."
                    if success
                    else "One or more actions failed verification."
                ),
            },
            "status": (RunStatus.COMPLETED.value if success else RunStatus.FAILED.value),
            "error": None if success else "Verification failed",
        }
