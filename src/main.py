from fastapi import FastAPI

from .api.routes.test_runs import router as test_runs_router

app = FastAPI(title="RAG Testing App API")
app.include_router(test_runs_router)
