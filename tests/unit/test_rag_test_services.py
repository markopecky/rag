import pytest

from src.services.test_config_service import TestConfiguration, TestConfigurationService
from src.services.test_run_service import TestRunService


def test_configuration_validation_requires_files_and_selection():
    service = TestConfigurationService()

    with pytest.raises(ValueError):
        service.validate_configuration(files=[], model="gemini-2.0-flash", database="faiss")

    cfg = service.validate_configuration(files=[{"name": "sample.txt"}], model="gemini-2.0-flash", database="faiss")
    assert isinstance(cfg, TestConfiguration)
    assert cfg.selected_model == "gemini-2.0-flash"
    assert cfg.selected_database == "faiss"


def test_run_service_tracks_status_and_result_summary():
    service = TestRunService()
    run = service.create_run(configuration_id="cfg-1", model="gemini-2.0-flash", database="faiss")

    assert run.status == "queued"
    service.mark_running(run.id)
    assert run.status == "running"

    service.complete_run(run.id, result_summary="Success")
    assert run.status == "completed"
    assert run.result_summary == "Success"
