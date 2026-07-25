from __future__ import annotations

import logging
import uuid
from typing import Any

from production_ops_agent.agent.checkpoint import CheckpointerHandle
from production_ops_agent.agent.core import OpsWorkflowCore
from production_ops_agent.agent.state import AgentState
from production_ops_agent.config import Settings
from production_ops_agent.domain import RunStatus
from production_ops_agent.planner import build_planner
from production_ops_agent.policy import SafetyPolicy
from production_ops_agent.tools import build_default_registry

logger = logging.getLogger(__name__)


class RunNotFoundError(KeyError):
    pass


class InvalidRunStateError(RuntimeError):
    pass


class AgentRuntime:
    def __init__(self, settings: Settings) -> None:
        from langgraph.graph import END, START, StateGraph

        self._settings = settings
        self._checkpoint = CheckpointerHandle(settings)
        registry = build_default_registry()
        policy = SafetyPolicy(
            allowed_tools=registry.allowed_tools,
            allow_destructive=settings.allow_destructive,
        )
        self._core = OpsWorkflowCore(build_planner(settings), registry, policy)

        builder = StateGraph(AgentState)
        builder.add_node("plan", self._plan_node)
        builder.add_node("approval", self._approval_node)
        builder.add_node("execute", self._execute_node)
        builder.add_node("verify", self._verify_node)
        builder.add_edge(START, "plan")
        builder.add_conditional_edges(
            "plan",
            self._after_plan,
            {"approval": "approval", "execute": "execute", "end": END},
        )
        builder.add_conditional_edges(
            "approval",
            self._after_approval,
            {"execute": "execute", "end": END},
        )
        builder.add_conditional_edges(
            "execute",
            self._after_execute,
            {"verify": "verify", "end": END},
        )
        builder.add_edge("verify", END)
        self._graph = builder.compile(checkpointer=self._checkpoint.checkpointer)

    def start(
        self,
        *,
        objective: str,
        requester: str,
        dry_run: bool | None = None,
    ) -> dict[str, Any]:
        run_id = str(uuid.uuid4())
        initial: AgentState = {
            "run_id": run_id,
            "objective": objective,
            "requester": requester,
            "dry_run": (self._settings.dry_run_default if dry_run is None else bool(dry_run)),
            "status": RunStatus.PLANNING.value,
            "summary": "",
            "actions": [],
            "approval_required": False,
            "approval": None,
            "results": [],
            "verification": {},
            "error": None,
        }
        try:
            self._graph.invoke(initial, config=self._config(run_id))
        except Exception:
            logger.exception("Agent run failed", extra={"run_id": run_id})
            raise
        return self.get(run_id)

    def approve(
        self,
        run_id: str,
        *,
        approved: bool,
        approver: str,
        reason: str = "",
    ) -> dict[str, Any]:
        from langgraph.types import Command

        current = self.get(run_id)
        if current["status"] != RunStatus.WAITING_APPROVAL.value:
            raise InvalidRunStateError(
                f"Run {run_id} is not waiting for approval: {current['status']}"
            )
        decision = {
            "approved": approved,
            "approver": approver,
            "reason": reason,
        }
        self._graph.invoke(Command(resume=decision), config=self._config(run_id))
        return self.get(run_id)

    def get(self, run_id: str) -> dict[str, Any]:
        snapshot = self._graph.get_state(self._config(run_id))
        if not snapshot.values:
            raise RunNotFoundError(run_id)
        result = dict(snapshot.values)
        result["pending_nodes"] = list(snapshot.next)
        return result

    def close(self) -> None:
        self._checkpoint.close()

    def _plan_node(self, state: AgentState) -> AgentState:
        try:
            return self._core.plan(state)
        except Exception as exc:
            logger.exception("Planning failed", extra={"run_id": state.get("run_id")})
            return {
                "status": RunStatus.FAILED.value,
                "error": str(exc),
            }

    @staticmethod
    def _approval_node(state: AgentState) -> AgentState:
        from langgraph.types import interrupt

        decision = interrupt(
            {
                "type": "tool_approval",
                "run_id": state["run_id"],
                "summary": state.get("summary", ""),
                "actions": state.get("actions", []),
                "dry_run": state["dry_run"],
            }
        )
        if not isinstance(decision, dict) or not decision.get("approved"):
            normalized = (
                decision
                if isinstance(decision, dict)
                else {"approved": False, "approver": "unknown", "reason": "invalid decision"}
            )
            return {
                "approval": normalized,
                "status": RunStatus.REJECTED.value,
                "error": None,
            }
        return {
            "approval": decision,
            "status": RunStatus.EXECUTING.value,
            "error": None,
        }

    def _execute_node(self, state: AgentState) -> AgentState:
        return self._core.execute(state)

    def _verify_node(self, state: AgentState) -> AgentState:
        return self._core.verify(state)

    @staticmethod
    def _after_plan(state: AgentState) -> str:
        if state.get("status") == RunStatus.FAILED.value:
            return "end"
        return "approval" if state.get("approval_required") else "execute"

    @staticmethod
    def _after_approval(state: AgentState) -> str:
        return "execute" if state.get("status") == RunStatus.EXECUTING.value else "end"

    @staticmethod
    def _after_execute(state: AgentState) -> str:
        return "verify" if state.get("status") == RunStatus.VERIFYING.value else "end"

    @staticmethod
    def _config(run_id: str) -> dict[str, dict[str, str]]:
        return {"configurable": {"thread_id": run_id}}
