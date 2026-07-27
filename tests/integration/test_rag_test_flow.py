from src.services.test_config_service import TestConfigurationService
from src.services.test_run_service import TestRunService


def test_end_to_end_configuration_and_run_flow():
    config_service = TestConfigurationService()
    run_service = TestRunService()

    cfg = config_service.validate_configuration(
        files=[{"name": "doc.txt"}],
        model="gemini-2.0-flash",
        database="faiss",
    )
    run = run_service.create_run(configuration_id=cfg.id, model=cfg.selected_model, database=cfg.selected_database)

    run_service.mark_running(run.id)
    run_service.complete_run(run.id, result_summary="Completed")

    assert run.status == "completed"
    assert run.result_summary == "Completed"
