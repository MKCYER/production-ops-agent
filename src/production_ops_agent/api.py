from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Request, status
from pydantic import BaseModel, Field

from production_ops_agent import __version__
from production_ops_agent.agent.runtime import (
    AgentRuntime,
    InvalidRunStateError,
    RunNotFoundError,
)
from production_ops_agent.config import Settings
from production_ops_agent.observability import configure_tracing

logger = logging.getLogger(__name__)


class RunCreate(BaseModel):
    objective: str = Field(min_length=3, max_length=4000)
    requester: str = Field(default="demo-user", min_length=1, max_length=128)
    dry_run: bool | None = None


class ApprovalRequest(BaseModel):
    approved: bool
    approver: str = Field(min_length=1, max_length=128)
    reason: str = Field(default="", max_length=1000)


class RunResponse(BaseModel):
    run_id: str
    objective: str
    requester: str
    dry_run: bool
    status: str
    summary: str = ""
    actions: list[dict[str, Any]] = Field(default_factory=list)
    approval_required: bool = False
    approval: dict[str, Any] | None = None
    results: list[dict[str, Any]] = Field(default_factory=list)
    verification: dict[str, Any] = Field(default_factory=dict)
    error: str | None = None
    pending_nodes: list[str] = Field(default_factory=list)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    settings.validate()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.tracer_provider = configure_tracing(settings)
        app.state.runtime = AgentRuntime(settings)
        try:
            yield
        finally:
            app.state.runtime.close()

    app = FastAPI(
        title="Production Ops Agent",
        version=__version__,
        description=(
            "LangGraph-based operations agent with local vLLM planning, durable "
            "checkpoints, human approval, and safe mock tools."
        ),
        lifespan=lifespan,
    )

    @app.get("/healthz")
    def healthz() -> dict[str, str]:
        return {"status": "ok", "version": __version__}

    @app.post(
        "/v1/runs",
        response_model=RunResponse,
        status_code=status.HTTP_201_CREATED,
    )
    def create_run(payload: RunCreate, request: Request) -> dict[str, Any]:
        try:
            return request.app.state.runtime.start(
                objective=payload.objective,
                requester=payload.requester,
                dry_run=payload.dry_run,
            )
        except Exception as exc:
            logger.exception("Failed to create run")
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=str(exc),
            ) from exc

    @app.get("/v1/runs/{run_id}", response_model=RunResponse)
    def get_run(run_id: str, request: Request) -> dict[str, Any]:
        try:
            return request.app.state.runtime.get(run_id)
        except RunNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Run not found",
            ) from exc

    @app.post("/v1/runs/{run_id}/approval", response_model=RunResponse)
    def submit_approval(
        run_id: str,
        payload: ApprovalRequest,
        request: Request,
    ) -> dict[str, Any]:
        try:
            return request.app.state.runtime.approve(
                run_id,
                approved=payload.approved,
                approver=payload.approver,
                reason=payload.reason,
            )
        except RunNotFoundError as exc:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Run not found",
            ) from exc
        except InvalidRunStateError as exc:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(exc),
            ) from exc

    return app


app = create_app()


def main() -> None:
    import uvicorn

    settings = Settings.from_env()
    uvicorn.run(
        "production_ops_agent.api:app",
        host=settings.host,
        port=settings.port,
    )


if __name__ == "__main__":
    main()
