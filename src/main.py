from fastapi import FastAPI
from fastapi.responses import HTMLResponse

from .api.routes.test_runs import router as test_runs_router
from .ui import get_ui_html

app = FastAPI(title="RAG Testing App API")
app.include_router(test_runs_router)


@app.get("/", response_class=HTMLResponse)
def home() -> HTMLResponse:
    return get_ui_html()
