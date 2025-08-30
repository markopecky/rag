import os
import uvicorn
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager

from .ingest import create_vector_store, load_documents
from .pipeline.rag_chain import RAGPipeline
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Spouštění aplikace...")

    print("Fáze 1: Načítání dokumentů...")
    documents = load_documents("data/raw_documents")

    if documents:
        print(f"Nalezeno {len(documents)} dokumentů. Fáze 2: Vytváření vektorové databáze...")
        vector_store = create_vector_store(documents)
        print("Vektorová databáze vytvořena a uložena v 'db/'")

        print("Fáze 3: Inicializace RAG pipeline...")
        app.state.rag_pipeline = RAGPipeline(vector_store)
        print("Aplikace spuštěna a připravena na dotazy.")
    else:
        app.state.rag_pipeline = RAGPipeline(None)
        print("Upozornění: Složka s dokumenty je prázdná. Aplikace je spuštěna, ale bez schopnosti odpovídat na dotazy o dokumentech.")

    yield
    print("Vypínání aplikace...")

app = FastAPI(lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def serve_index():
    with open(os.path.join("static", "index.html"), "r", encoding="utf-8") as f:
        return f.read()

@app.post("/chat")
async def chat(request: Request):
    data = await request.json()
    message = data.get("message")
    if not message:
        return {"response": "Prosím, zadejte zprávu."}

    pipeline = app.state.rag_pipeline
    if not pipeline.vector_store:
        return {"response": "Aplikace nebyla správně inicializována. Nejsou k dispozici žádné dokumenty."}

    try:
        response = pipeline.run_with_fallback(message)
        # Pokud je response dict, vezmi klíč 'result', jinak ponech
        if isinstance(response, dict) and "result" in response:
            response = response["result"]
        return {"response": response}
    except Exception as e:
        print(f"Chyba při zpracování požadavku: {e}")
        return {"response": "Omlouváme se, došlo k chybě. Zkuste to prosím znovu."}
