from __future__ import annotations

import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from production_ops_agent.domain import PlannedAction, RiskLevel, ToolResult

ToolHandler = Callable[[dict[str, Any]], dict[str, Any]]


class ToolExecutionError(RuntimeError):
    """Raised when a tool call is invalid or blocked."""


@dataclass(frozen=True, slots=True)
class ToolSpec:
    name: str
    description: str
    risk: RiskLevel
    required_arguments: frozenset[str]
    handler: ToolHandler

    def planner_view(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "risk": self.risk.value,
            "required_arguments": sorted(self.required_arguments),
        }


@dataclass(slots=True)
class MockOpsBackend:
    """Deterministic backend that never connects to real infrastructure."""

    idempotency_cache: dict[str, dict[str, Any]] = field(default_factory=dict)

    def inventory_lookup(self, arguments: dict[str, Any]) -> dict[str, Any]:
        service = str(arguments["service"])
        return {
            "service": service,
            "environment": arguments.get("environment", "staging"),
            "instances": [
                {"host": f"{service}-01", "status": "healthy"},
                {"host": f"{service}-02", "status": "healthy"},
            ],
            "source": "mock",
        }

    def metrics_query(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "service": arguments["service"],
            "window": arguments.get("window", "15m"),
            "cpu_percent": 42.5,
            "memory_percent": 61.2,
            "error_rate": 0.003,
            "source": "mock",
        }

    def logs_search(self, arguments: dict[str, Any]) -> dict[str, Any]:
        return {
            "service": arguments["service"],
            "query": arguments.get("query", "level:error"),
            "matches": [
                {
                    "timestamp": "2026-01-01T00:00:00Z",
                    "level": "ERROR",
                    "message": "Mock timeout while calling dependency",
                }
            ],
            "source": "mock",
        }

    def deployment_plan(self, arguments: dict[str, Any]) -> dict[str, Any]:
        service = str(arguments["service"])
        version = str(arguments["version"])
        return {
            "service": service,
            "version": version,
            "strategy": arguments.get("strategy", "canary"),
            "steps": [
                "validate artifact",
                "deploy canary",
                "verify health metrics",
                "promote or roll back",
            ],
            "rollback": f"restore {service} to previous version",
            "source": "mock",
        }

    def deployment_execute(self, arguments: dict[str, Any]) -> dict[str, Any]:
        key = str(arguments["idempotency_key"])
        if key in self.idempotency_cache:
            return {**self.idempotency_cache[key], "deduplicated": True}
        result = {
            "operation_id": key,
            "service": arguments["service"],
            "version": arguments["version"],
            "strategy": arguments.get("strategy", "canary"),
            "status": "simulated_success",
            "source": "mock",
            "deduplicated": False,
        }
        self.idempotency_cache[key] = result
        return result


class ToolRegistry:
    def __init__(self, specs: list[ToolSpec]) -> None:
        self._specs = {spec.name: spec for spec in specs}

    @property
    def allowed_tools(self) -> frozenset[str]:
        return frozenset(self._specs)

    def planner_catalog(self) -> list[dict[str, Any]]:
        return [self._specs[name].planner_view() for name in sorted(self._specs)]

    def enrich(self, action: PlannedAction) -> PlannedAction:
        spec = self._specs.get(action.tool)
        if spec is None:
            raise ToolExecutionError(f"Unknown tool: {action.tool}")
        missing = spec.required_arguments.difference(action.arguments)
        if missing:
            raise ToolExecutionError(
                f"Missing arguments for {action.tool}: {', '.join(sorted(missing))}"
            )
        return PlannedAction(
            tool=action.tool,
            arguments=dict(action.arguments),
            reason=action.reason,
            risk=spec.risk,
        )

    def execute(
        self,
        action: PlannedAction,
        *,
        approved: bool,
        dry_run: bool,
        run_id: str,
        action_index: int,
    ) -> ToolResult:
        spec = self._specs.get(action.tool)
        if spec is None:
            return ToolResult(tool=action.tool, success=False, error="Unknown tool")
        if spec.risk is not RiskLevel.READ_ONLY and not approved:
            return ToolResult(
                tool=action.tool,
                success=False,
                error="Approval is required for change actions",
            )
        arguments = dict(action.arguments)
        if spec.risk is not RiskLevel.READ_ONLY:
            arguments.setdefault(
                "idempotency_key",
                _idempotency_key(run_id, action_index, action.tool, arguments),
            )
        if dry_run and spec.risk is not RiskLevel.READ_ONLY:
            return ToolResult(
                tool=action.tool,
                success=True,
                output={
                    "status": "dry_run",
                    "would_execute": action.tool,
                    "arguments": arguments,
                },
            )
        try:
            return ToolResult(tool=action.tool, success=True, output=spec.handler(arguments))
        except Exception as exc:
            return ToolResult(tool=action.tool, success=False, error=str(exc))


def _idempotency_key(
    run_id: str,
    action_index: int,
    tool: str,
    arguments: dict[str, Any],
) -> str:
    raw = json.dumps(
        {
            "run_id": run_id,
            "action_index": action_index,
            "tool": tool,
            "arguments": arguments,
        },
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


def build_default_registry(backend: MockOpsBackend | None = None) -> ToolRegistry:
    backend = backend or MockOpsBackend()
    return ToolRegistry(
        [
            ToolSpec(
                name="inventory.lookup",
                description="Look up service instances and their health state.",
                risk=RiskLevel.READ_ONLY,
                required_arguments=frozenset({"service"}),
                handler=backend.inventory_lookup,
            ),
            ToolSpec(
                name="metrics.query",
                description="Query service CPU, memory, and error-rate metrics.",
                risk=RiskLevel.READ_ONLY,
                required_arguments=frozenset({"service"}),
                handler=backend.metrics_query,
            ),
            ToolSpec(
                name="logs.search",
                description="Search application logs using a bounded query.",
                risk=RiskLevel.READ_ONLY,
                required_arguments=frozenset({"service"}),
                handler=backend.logs_search,
            ),
            ToolSpec(
                name="deployment.plan",
                description="Create a deployment and rollback plan without changing systems.",
                risk=RiskLevel.READ_ONLY,
                required_arguments=frozenset({"service", "version"}),
                handler=backend.deployment_plan,
            ),
            ToolSpec(
                name="deployment.execute",
                description="Simulate an approved canary deployment with an idempotency key.",
                risk=RiskLevel.CHANGE,
                required_arguments=frozenset({"service", "version"}),
                handler=backend.deployment_execute,
            ),
        ]
    )
