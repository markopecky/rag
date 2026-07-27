from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import uuid


@dataclass
class TestConfiguration:
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    selected_model: str = ""
    selected_database: str = ""
    files: list[dict[str, Any]] = field(default_factory=list)


class TestConfigurationService:
    def __init__(self, supported_models: list[str] | None = None, supported_databases: list[str] | None = None) -> None:
        self.supported_models = supported_models or ["gemini-2.0-flash", "gemini-2.0-flash-lite"]
        self.supported_databases = supported_databases or ["faiss", "chromadb"]

    def validate_configuration(self, *, files: list[dict[str, Any]], model: str, database: str) -> TestConfiguration:
        if not files:
            raise ValueError("At least one file is required")
        if model not in self.supported_models:
            raise ValueError(f"Unsupported model: {model}")
        if database not in self.supported_databases:
            raise ValueError(f"Unsupported database: {database}")

        return TestConfiguration(selected_model=model, selected_database=database, files=files)
