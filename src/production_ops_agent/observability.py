from __future__ import annotations

import logging
import os
from typing import Any

from production_ops_agent.config import Settings

logger = logging.getLogger(__name__)


def configure_tracing(settings: Settings) -> Any | None:
    if not settings.tracing_enabled:
        logger.info("Tracing is disabled")
        return None
    os.environ.setdefault("PHOENIX_COLLECTOR_ENDPOINT", settings.phoenix_collector_endpoint)
    os.environ.setdefault("PHOENIX_PROJECT_NAME", settings.phoenix_project_name)
    try:
        from phoenix.otel import register

        provider = register(
            project_name=settings.phoenix_project_name,
            auto_instrument=True,
            batch=True,
        )
        logger.info(
            "Phoenix tracing configured",
            extra={"project_name": settings.phoenix_project_name},
        )
        return provider
    except Exception:
        logger.exception("Phoenix tracing initialization failed")
        if settings.app_env == "production":
            raise
        return None
