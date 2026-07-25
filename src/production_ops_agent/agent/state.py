from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    run_id: str
    objective: str
    requester: str
    dry_run: bool
    status: str
    summary: str
    actions: list[dict[str, Any]]
    approval_required: bool
    approval: dict[str, Any] | None
    results: list[dict[str, Any]]
    verification: dict[str, Any]
    error: str | None
