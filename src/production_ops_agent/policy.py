from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from production_ops_agent.domain import PlannedAction, RiskLevel


class PolicyViolation(RuntimeError):
    """Raised when a planned action is outside the configured safety policy."""


@dataclass(frozen=True, slots=True)
class SafetyPolicy:
    allowed_tools: frozenset[str]
    allow_destructive: bool = False

    def validate_plan(self, actions: Iterable[PlannedAction]) -> None:
        for action in actions:
            if action.tool not in self.allowed_tools:
                raise PolicyViolation(f"Tool is not allowlisted: {action.tool}")
            if action.risk is RiskLevel.DESTRUCTIVE and not self.allow_destructive:
                raise PolicyViolation(f"Destructive action is disabled by policy: {action.tool}")

    @staticmethod
    def approval_required(actions: Iterable[PlannedAction]) -> bool:
        return any(action.risk is not RiskLevel.READ_ONLY for action in actions)
