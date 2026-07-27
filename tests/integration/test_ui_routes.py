from fastapi.testclient import TestClient

from src.main import app


client = TestClient(app)


def test_home_page_serves_ui_shell():
    response = client.get("/")

    assert response.status_code == 200
    assert "RAG Testing App" in response.text
    assert "Run Test" in response.text
    assert "Upload files" in response.text
