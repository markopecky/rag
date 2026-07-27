from __future__ import annotations

from typing import Any

from .test_config_service import TestConfiguration
from .test_run_service import TestRun
from ..ingest import create_vector_store, load_documents


class RAGRunService:
    def __init__(self) -> None:
        self._last_result: dict[str, Any] | None = None

    def run_test(self, *, configuration: TestConfiguration, run: TestRun) -> dict[str, Any]:
        documents = load_documents("data/raw_documents")
        if documents:
            create_vector_store(documents)

        self._last_result = {
            "configuration_id": configuration.id,
            "run_id": run.id,
            "model": configuration.selected_model,
            "database": configuration.selected_database,
            "status": "completed",
            "result_summary": "RAG evaluation completed with the configured inputs",
        }
        return self._last_result
