from __future__ import annotations

import os
from dataclasses import dataclass


def _as_bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_int(value: str | None, default: int) -> int:
    return int(value) if value else default


@dataclass(frozen=True, slots=True)
class Settings:
    app_env: str = "development"
    log_level: str = "INFO"
    host: str = "0.0.0.0"
    port: int = 8080
    dry_run_default: bool = True
    allow_destructive: bool = False

    planner_mode: str = "rule_based"
    vllm_base_url: str = "http://localhost:8000/v1"
    vllm_api_key: str = "local"
    vllm_model: str = "Qwen/Qwen2.5-7B-Instruct"
    vllm_timeout_seconds: int = 60
    vllm_max_retries: int = 2

    checkpoint_backend: str = "memory"
    checkpoint_dsn: str = (
        "postgresql://ops_agent:ops_agent@localhost:5432/ops_agent?sslmode=disable"
    )
    checkpoint_setup: bool = True

    tracing_enabled: bool = False
    phoenix_collector_endpoint: str = "http://localhost:6006"
    phoenix_project_name: str = "production-ops-agent"

    @classmethod
    def from_env(cls) -> Settings:
        return cls(
            app_env=os.getenv("APP_ENV", "development"),
            log_level=os.getenv("LOG_LEVEL", "INFO"),
            host=os.getenv("HOST", "0.0.0.0"),
            port=_as_int(os.getenv("PORT"), 8080),
            dry_run_default=_as_bool(os.getenv("DRY_RUN_DEFAULT"), True),
            allow_destructive=_as_bool(os.getenv("ALLOW_DESTRUCTIVE"), False),
            planner_mode=os.getenv("PLANNER_MODE", "rule_based").strip().lower(),
            vllm_base_url=os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1").rstrip("/"),
            vllm_api_key=os.getenv("VLLM_API_KEY", "local"),
            vllm_model=os.getenv("VLLM_MODEL", "Qwen/Qwen2.5-7B-Instruct"),
            vllm_timeout_seconds=_as_int(os.getenv("VLLM_TIMEOUT_SECONDS"), 60),
            vllm_max_retries=_as_int(os.getenv("VLLM_MAX_RETRIES"), 2),
            checkpoint_backend=os.getenv("CHECKPOINT_BACKEND", "memory").strip().lower(),
            checkpoint_dsn=os.getenv(
                "CHECKPOINT_DSN",
                "postgresql://ops_agent:ops_agent@localhost:5432/ops_agent?sslmode=disable",
            ),
            checkpoint_setup=_as_bool(os.getenv("CHECKPOINT_SETUP"), True),
            tracing_enabled=_as_bool(os.getenv("TRACING_ENABLED"), False),
            phoenix_collector_endpoint=os.getenv(
                "PHOENIX_COLLECTOR_ENDPOINT", "http://localhost:6006"
            ),
            phoenix_project_name=os.getenv("PHOENIX_PROJECT_NAME", "production-ops-agent"),
        )

    def validate(self) -> None:
        if self.planner_mode not in {"rule_based", "vllm"}:
            raise ValueError("PLANNER_MODE must be 'rule_based' or 'vllm'")
        if self.checkpoint_backend not in {"memory", "postgres"}:
            raise ValueError("CHECKPOINT_BACKEND must be 'memory' or 'postgres'")
        if self.planner_mode == "vllm" and not self.vllm_model:
            raise ValueError("VLLM_MODEL is required when PLANNER_MODE=vllm")
