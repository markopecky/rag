import os
from dotenv import load_dotenv

load_dotenv()

# Konfigurace klíčů a modelů pro Google Gemini
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
LLM_MODEL_NAME = "gemini-1.5-pro"
EMBEDDING_MODEL_NAME = "models/embedding-001"

# Konfigurace ChromaDB
VECTOR_DB_DIR = "vector_db"

# Konfigurace pro rozdělování textu
CHUNK_SIZE = 1000
CHUNK_OVERLAP = 200

# Adresáře s daty
RAW_DOCS_DIR = "data/raw_documents"