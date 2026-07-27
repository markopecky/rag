from __future__ import annotations

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ...services.rag_runner_service import RAGRunService
from ...services.test_config_service import TestConfigurationService
from ...services.test_run_service import TestRunService

router = APIRouter(prefix="/api/test-runs", tags=["test-runs"])

config_service = TestConfigurationService()
run_service = TestRunService()
rag_service = RAGRunService()


class CreateRunRequest(BaseModel):
    configurationId: str
    files: list[dict]
    model: str
    database: str


class CreateRunResponse(BaseModel):
    runId: str
    status: str
    message: str


@router.post("", response_model=CreateRunResponse)
def create_test_run(payload: CreateRunRequest) -> CreateRunResponse:
    try:
        configuration = config_service.validate_configuration(files=payload.files, model=payload.model, database=payload.database)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    run = run_service.create_run(configuration_id=payload.configurationId, model=configuration.selected_model, database=configuration.selected_database)
    run_service.mark_running(run.id)
    result = rag_service.run_test(configuration=configuration, run=run)
    run_service.complete_run(run.id, result_summary=result["result_summary"])
    return CreateRunResponse(runId=run.id, status="completed", message="Test run completed")


@router.get("/{run_id}")
def get_test_run(run_id: str) -> dict:
    run = run_service._runs.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found")
    return {
        "runId": run.id,
        "status": run.status,
        "resultSummary": run.result_summary,
        "errorMessage": run.error_message,
        "metrics": run.metrics,
    }
