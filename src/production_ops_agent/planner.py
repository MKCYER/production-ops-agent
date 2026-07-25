from __future__ import annotations

import json
import re
import time
from abc import ABC, abstractmethod
from typing import Any

from production_ops_agent.config import Settings
from production_ops_agent.domain import PlannedAction


class PlannerError(RuntimeError):
    """Raised when the planner cannot return a valid, safe plan."""


class Planner(ABC):
    @abstractmethod
    def plan(
        self,
        objective: str,
        tool_catalog: list[dict[str, Any]],
    ) -> tuple[str, list[PlannedAction]]:
        """Return a concise summary and an ordered list of actions."""


class RuleBasedPlanner(Planner):
    """Offline planner for tests and demos where no GPU endpoint is available."""

    def plan(
        self,
        objective: str,
        tool_catalog: list[dict[str, Any]],
    ) -> tuple[str, list[PlannedAction]]:
        del tool_catalog
        normalized = objective.lower()
        service = _extract_service(objective)
        version = _extract_version(objective)

        actions: list[PlannedAction] = []
        if any(word in normalized for word in ("日志", "log", "报错", "error")):
            actions.append(
                PlannedAction(
                    tool="logs.search",
                    arguments={"service": service, "query": "level:error"},
                    reason="先收集近期错误日志，缩小故障范围。",
                )
            )
        if any(word in normalized for word in ("指标", "metric", "cpu", "内存", "故障", "异常")):
            actions.append(
                PlannedAction(
                    tool="metrics.query",
                    arguments={"service": service, "window": "15m"},
                    reason="读取关键指标，判断影响范围和当前健康状态。",
                )
            )
        if any(
            word in normalized for word in ("部署", "发布", "升级", "deploy", "release", "upgrade")
        ):
            actions.extend(
                [
                    PlannedAction(
                        tool="deployment.plan",
                        arguments={
                            "service": service,
                            "version": version,
                            "strategy": "canary",
                        },
                        reason="生成带回滚步骤的金丝雀发布方案。",
                    ),
                    PlannedAction(
                        tool="deployment.execute",
                        arguments={
                            "service": service,
                            "version": version,
                            "strategy": "canary",
                        },
                        reason="在审批后模拟执行发布。",
                    ),
                ]
            )
        if not actions:
            actions.append(
                PlannedAction(
                    tool="inventory.lookup",
                    arguments={"service": service, "environment": "staging"},
                    reason="先读取服务清单，补充执行上下文。",
                )
            )
        return f"为 {service} 生成 {len(actions)} 步运维计划。", actions


class VLLMPlanner(Planner):
    """Planner backed by a local vLLM OpenAI-compatible endpoint."""

    def __init__(self, settings: Settings) -> None:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise PlannerError("Install the project dependencies to use PLANNER_MODE=vllm") from exc
        self._client = OpenAI(
            base_url=settings.vllm_base_url,
            api_key=settings.vllm_api_key,
            timeout=settings.vllm_timeout_seconds,
            max_retries=0,
        )
        self._model = settings.vllm_model
        self._max_retries = settings.vllm_max_retries

    def plan(
        self,
        objective: str,
        tool_catalog: list[dict[str, Any]],
    ) -> tuple[str, list[PlannedAction]]:
        prompt = {
            "objective": objective,
            "available_tools": tool_catalog,
            "constraints": [
                "Use only available tool names.",
                "Do not invent credentials, hosts, or command output.",
                "Prefer read-only diagnosis before change actions.",
                "Return JSON only.",
            ],
            "output_schema": {
                "summary": "string",
                "actions": [
                    {
                        "tool": "string",
                        "arguments": {"key": "value"},
                        "reason": "string",
                    }
                ],
            },
        }
        last_error: Exception | None = None
        for attempt in range(self._max_retries + 1):
            try:
                response = self._client.chat.completions.create(
                    model=self._model,
                    temperature=0,
                    max_tokens=1024,
                    response_format={"type": "json_object"},
                    messages=[
                        {
                            "role": "system",
                            "content": (
                                "You are a production operations planner. Produce a minimal, "
                                "auditable tool plan. Never claim a tool already ran."
                            ),
                        },
                        {
                            "role": "user",
                            "content": json.dumps(prompt, ensure_ascii=False),
                        },
                    ],
                )
                content = response.choices[0].message.content or ""
                return _parse_plan(content)
            except Exception as exc:
                last_error = exc
                if attempt < self._max_retries:
                    time.sleep(min(2**attempt, 4))
        raise PlannerError(f"vLLM planner failed after retries: {last_error}")


def build_planner(settings: Settings) -> Planner:
    if settings.planner_mode == "vllm":
        return VLLMPlanner(settings)
    return RuleBasedPlanner()


def _parse_plan(content: str) -> tuple[str, list[PlannedAction]]:
    try:
        payload = json.loads(content)
    except json.JSONDecodeError as exc:
        raise PlannerError("Planner returned invalid JSON") from exc
    if not isinstance(payload, dict):
        raise PlannerError("Planner response must be a JSON object")
    summary = payload.get("summary")
    raw_actions = payload.get("actions")
    if not isinstance(summary, str) or not summary.strip():
        raise PlannerError("Planner response is missing summary")
    if not isinstance(raw_actions, list) or not raw_actions:
        raise PlannerError("Planner response must include at least one action")
    actions: list[PlannedAction] = []
    for item in raw_actions:
        if not isinstance(item, dict):
            raise PlannerError("Each action must be a JSON object")
        tool = item.get("tool")
        arguments = item.get("arguments")
        reason = item.get("reason")
        if not isinstance(tool, str) or not tool:
            raise PlannerError("Action tool must be a non-empty string")
        if not isinstance(arguments, dict):
            raise PlannerError("Action arguments must be a JSON object")
        if not isinstance(reason, str) or not reason:
            raise PlannerError("Action reason must be a non-empty string")
        actions.append(PlannedAction(tool=tool, arguments=arguments, reason=reason))
    return summary, actions


def _extract_service(objective: str) -> str:
    match = re.search(r"(?:服务|service)[：:\s]+([A-Za-z0-9_.-]+)", objective, re.IGNORECASE)
    if match:
        return match.group(1)
    tokens = re.findall(r"[A-Za-z][A-Za-z0-9_.-]{2,}", objective)
    stopwords = {
        "deploy",
        "release",
        "upgrade",
        "service",
        "logs",
        "metrics",
        "check",
        "version",
    }
    return next((token for token in tokens if token.lower() not in stopwords), "demo-service")


def _extract_version(objective: str) -> str:
    match = re.search(r"\bv?\d+\.\d+(?:\.\d+)?(?:[-+][A-Za-z0-9.-]+)?\b", objective)
    return match.group(0) if match else "v-next"
