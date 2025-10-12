# Retrieval-Augmented Generation (RAG) System with Gemini

This project is a complete Retrieval-Augmented Generation (RAG) application that uses Google's Gemini models to answer questions based on a local collection of documents. It features a web interface for easy interaction, a robust ingestion pipeline for processing various document types, and a modular architecture for easy extension.

## Features

-   **Multi-Modal Document Ingestion**: Process and index text from `.pdf`, `.txt`, and image files (`.png`, `.jpg`).
-   **Local Vector Store**: Uses a custom `SimpleVectorStore` (or can be configured for others like FAISS/ChromaDB) to store document embeddings locally.
-   **Google Gemini Integration**: Leverages the power of Gemini models for both generating answers and creating embeddings.
-   **Web Interface**: A simple and clean web UI built with FastAPI and HTML for asking questions and receiving answers.
-   **Modular Architecture**: The code is organized into distinct modules for ingestion, retrieval, and generation, making it easy to understand and maintain.
-   **Configurable**: Key parameters like model names, chunk size, and file paths can be easily modified in a central configuration file.

## How It Works

The application operates in two main phases:

1.  **Ingestion Phase**:
    -   Documents from the `data/raw_documents` directory are loaded.
    -   Text is extracted and split into smaller, manageable chunks.
    -   An embedding model (e.g., Google's `embedding-001` or a local model) converts these chunks into numerical vectors.
    -   These vectors are stored in a local vector database, creating a searchable knowledge base.

2.  **Query Phase**:
    -   A user submits a question through the web interface.
    -   The system converts the user's question into a vector.
    -   It then searches the vector database to find the document chunks with the most similar vectors (i.e., the most relevant information).
    -   These relevant chunks are passed as context, along with the original question, to a Gemini language model.
    -   The model generates a comprehensive answer based on the provided context, which is then displayed to the user.

## Project Structure

The repository is organized to separate concerns, making the codebase clean and scalable.

```
.
├── data/
│   ├── raw_documents/      # Place your source documents here
│   └── czech_stopwords.txt # Custom stopwords for text processing
├── src/
│   ├── __init__.py
│   ├── config.py           # Central configuration for models, paths, etc.
│   ├── ingest.py           # Logic for loading, chunking, and embedding documents.
│   ├── main.py             # FastAPI application entry point.
│   ├── query.py            # Handles the logic for querying the RAG pipeline.
│   ├── vector_store.py     # A custom, simple vector store implementation.
│   ├── pipeline/
│   │   ├── __init__.py
│   │   ├── rag_chain.py    # The main class that orchestrates the RAG pipeline.
│   │   ├── retriever.py    # Creates and configures the document retriever.
│   │   └── generator.py    # Creates and configures the language model generator.
│   └── models/
│       └── documents.py    # Pydantic models for API request/response.
├── static/
│   └── index.html          # The frontend HTML for the web interface.
├── .env                    # Stores secret keys (e.g., GOOGLE_API_KEY).
├── requirements.txt        # Python package dependencies.
└── README.md               # This file.
```

## Setup and Installation

1.  **Clone the repository:**
    ```bash
    git clone <your-repository-url>
    cd <repository-name>
    ```

2.  **Create and activate a virtual environment:**
    ```bash
    python -m venv venv
    .\\venv\\Scripts\\Activate.ps1
    ```

3.  **Install the required dependencies:**
    ```bash
    pip install -r requirements.txt
    ```

4.  **Configure your API Key:**
    -   Create a file named `.env` in the root of the project.
    -   Add your Google API key to the file:
        ```
        GOOGLE_API_KEY="your_google_api_key_here"
        ```

## How to Run

1.  **Ingest Your Documents:**
    -   Place the documents you want to query into the `data/raw_documents` folder.
    -   Run the ingestion script. This only needs to be done once, or whenever you add new documents.
        ```bash
        python -m src.ingest
        ```

2.  **Launch the Web Application:**
    -   Start the FastAPI server:
        ```bash
        uvicorn src.main:app --reload
        ```

3.  **Use the Application:**
    -   Open your web browser and navigate to `http://127.0.0.1:8000`.
    -   Type your question in the input box and get an answer from your documents!
