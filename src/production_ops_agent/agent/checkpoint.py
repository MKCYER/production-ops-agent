from __future__ import annotations

from contextlib import AbstractContextManager
from typing import Any

from production_ops_agent.config import Settings


class CheckpointerHandle:
    def __init__(self, settings: Settings) -> None:
        self._manager: AbstractContextManager[Any] | None = None
        if settings.checkpoint_backend == "postgres":
            from langgraph.checkpoint.postgres import PostgresSaver

            self._manager = PostgresSaver.from_conn_string(settings.checkpoint_dsn)
            self.checkpointer = self._manager.__enter__()
            if settings.checkpoint_setup:
                self.checkpointer.setup()
        else:
            from langgraph.checkpoint.memory import InMemorySaver

            self.checkpointer = InMemorySaver()

    def close(self) -> None:
        if self._manager is not None:
            self._manager.__exit__(None, None, None)
