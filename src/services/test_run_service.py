from __future__ import annotations

from dataclasses import dataclass, field
import uuid
from typing import Any


@dataclass
class TestRun:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    configuration_id: str = ""
    model: str = ""
    database: str = ""
    status: str = "queued"
    result_summary: str | None = None
    error_message: str | None = None
    metrics: dict[str, Any] = field(default_factory=dict)


class TestRunService:
    def __init__(self) -> None:
        self._runs: dict[str, TestRun] = {}

    def create_run(self, *, configuration_id: str, model: str, database: str) -> TestRun:
        run = TestRun(configuration_id=configuration_id, model=model, database=database)
        self._runs[run.id] = run
        return run

    def mark_running(self, run_id: str) -> TestRun:
        run = self._runs[run_id]
        run.status = "running"
        return run

    def complete_run(self, run_id: str, *, result_summary: str, error_message: str | None = None) -> TestRun:
        run = self._runs[run_id]
        run.status = "completed" if not error_message else "failed"
        run.result_summary = result_summary
        run.error_message = error_message
        return run
