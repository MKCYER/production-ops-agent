from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import StrEnum
from typing import Any


class RiskLevel(StrEnum):
    READ_ONLY = "read_only"
    CHANGE = "change"
    DESTRUCTIVE = "destructive"


class RunStatus(StrEnum):
    PLANNING = "planning"
    WAITING_APPROVAL = "waiting_approval"
    EXECUTING = "executing"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    REJECTED = "rejected"
    FAILED = "failed"


@dataclass(frozen=True, slots=True)
class PlannedAction:
    tool: str
    arguments: dict[str, Any]
    reason: str
    risk: RiskLevel = RiskLevel.READ_ONLY

    def to_dict(self) -> dict[str, Any]:
        result = asdict(self)
        result["risk"] = self.risk.value
        return result


@dataclass(frozen=True, slots=True)
class ToolResult:
    tool: str
    success: bool
    output: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True, slots=True)
class ApprovalDecision:
    approved: bool
    approver: str
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
