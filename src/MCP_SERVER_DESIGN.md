# MCP Server Architecture Design for RAG System

**Version**: 1.0  
**Date**: 2024  
**Status**: Design (Pre-Implementation)  
**Author**: Copilot

---

## Executive Summary

This document defines the architecture for an **MCP (Model Context Protocol) server** that wraps the existing RAG (Retrieval-Augmented Generation) system. The MCP server exposes RAG capabilities through standardized Protocol operations, enabling clients like Claude, IDE extensions, and CLI tools to:

- Query documents using RAG
- Ingest new documents (text & files)
- Manage document lifecycle (list, delete)
- Access document metadata

**Design Principle**: Minimal changes to existing code. The MCP server acts as a thin adapter layer that reuses existing modules as-is without modification.

---

## Architecture Overview

### 1. Component Stack

```
┌─────────────────────────────────────────────────────────────────┐
│ MCP Clients (Claude, IDE Extensions, CLI Tools, etc.)          │
└────────────────────┬────────────────────────────────────────────┘
                     │ (MCP Protocol: JSON-RPC over stdio/SSE)
┌────────────────────▼────────────────────────────────────────────┐
│ src/mcp_server.py (MCP Server)                                  │
│ ┌──────────────────────────────────────────────────────────────┐│
│ │ Tool Handlers                                                ││
│ │ ├─ query_rag()                                               ││
│ │ ├─ ingest_text()                                             ││
│ │ ├─ ingest_file()                                             ││
│ │ ├─ list_documents()                                          ││
│ │ └─ delete_document()                                         ││
│ ├──────────────────────────────────────────────────────────────┤│
│ │ Resource Handlers                                            ││
│ │ ├─ file://documents/list                                     ││
│ │ └─ file://documents/{doc_id}                                 ││
│ └──────────────────────────────────────────────────────────────┘│
│                          (Adapter Layer)                         │
└────────────────────┬────────────────────────────────────────────┘
                     │ (Direct Python imports)
┌────────────────────▼────────────────────────────────────────────┐
│ Existing RAG Modules (Unchanged)                                │
│ ├─ src/ingest.py (load_documents, create_vector_store, etc.)   │
│ ├─ src/pipeline/rag_chain.py (RAGPipeline)                     │
│ ├─ src/file_processor.py (extract_text_from_*)                 │
│ ├─ src/document_manager.py (DocumentManager)                   │
│ └─ src/vector_store.py (SimpleVectorStore)                     │
└────────────────────┬────────────────────────────────────────────┘
                     │
┌────────────────────▼────────────────────────────────────────────┐
│ Data Layer                                                       │
│ ├─ vector_db/simple_index/ (documents.pkl, embeddings.pkl)     │
│ ├─ vector_db/documents_metadata.json                            │
│ └─ External: Google Gemini 2.0 Flash LLM                        │
└─────────────────────────────────────────────────────────────────┘
```

### 2. Module Reuse Pattern

The MCP server is **not** a re-implementation. It delegates all business logic to existing modules:

| MCP Tool/Resource | Delegates To | Method/Interface |
|---|---|---|
| `query_rag` | `RAGPipeline` (src/pipeline/rag_chain.py) | `.run(query: str) → Dict` |
| `ingest_text` | `ingest.py` + `DocumentManager` | `add_text_to_vector_store()` |
| `ingest_file` | `file_processor.py` + `ingest.py` | `process_uploaded_file()` then `add_text_to_vector_store()` |
| `list_documents` | `DocumentManager` | `.get_documents() → List[Dict]` |
| `delete_document` | `DocumentManager` + `VectorStoreManager` | `.delete_document(doc_id) → bool` |
| `file://documents/list` | `DocumentManager` | `.get_documents() + .get_total_stats()` |
| `file://documents/{doc_id}` | `DocumentManager` | `.get_document(doc_id: str) → Dict` |

**No changes to existing modules** — the adapter only calls public methods.

---

## MCP Tools Definition

### Tool 1: `query_rag`

**Purpose**: Query the RAG system with a user question. Returns answer + source documents.

**Signature**:
```
query_rag(query: string) → {
  response: string,
  source_documents: array<{
    text: string,
    metadata: object
  }>,
  fell_back_to_llm: boolean
}
```

**Parameters**:

| Name | Type | Required | Description |
|---|---|---|---|
| `query` | string | Yes | User question or query (e.g., "What are the key findings?") |

**Response Schema** (JSON):
```json
{
  "response": "The key findings indicate that...",
  "source_documents": [
    {
      "text": "First 200 chars of chunk 1...",
      "metadata": {
        "chunk_index": 5,
        "document_id": "report_20240115_143022",
        "source_file": "annual_report.pdf",
        "similarity_score": 0.87
      }
    },
    {
      "text": "First 200 chars of chunk 2...",
      "metadata": {
        "chunk_index": 12,
        "document_id": "report_20240115_143022",
        "source_file": "annual_report.pdf",
        "similarity_score": 0.82
      }
    }
  ],
  "fell_back_to_llm": false
}
```

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| Query is empty string | 400 | `{"error": "Query cannot be empty"}` |
| Vector store is empty (no documents ingested) | 200 | `{"response": "...", "source_documents": [], "fell_back_to_llm": true}` |
| GOOGLE_API_KEY not set | 500 | `{"error": "LLM not configured"}` |
| RAG pipeline fails | 500 | `{"error": "Query processing failed: {reason}"}` |

**Behavior Notes**:
- If documents found: Uses RAG (retrieves top-4 most similar chunks, passes to Gemini with context)
- If no documents: Falls back to pure LLM response (no context)
- Preprocessing: Query is expanded with Czech synonyms, lemmatized, stopwords removed (via `RAGPipeline.preprocess_text()`)
- All chunks from top-k results included in `source_documents`

**Implementation Notes**:
```python
# Pseudocode
def query_rag(query: str):
    if not query.strip():
        raise ValueError("Query cannot be empty")
    
    rag_result = pipeline.run(query)
    # rag_result structure:
    # {
    #   'answer': str,
    #   'context': List[str],  # retrieved chunks
    #   'metadata': List[Dict]  # chunk metadata
    # }
    
    return {
        'response': rag_result['answer'],
        'source_documents': [
            {
                'text': chunk[:200],  # Truncate for brevity
                'metadata': {
                    'chunk_index': i,
                    'document_id': rag_result['metadata'][i]['doc_id'],
                    'source_file': rag_result['metadata'][i]['filename'],
                    'similarity_score': rag_result['metadata'][i]['score']
                }
            }
            for i, chunk in enumerate(rag_result['context'])
        ],
        'fell_back_to_llm': len(rag_result['context']) == 0
    }
```

---

### Tool 2: `ingest_text`

**Purpose**: Add new text content to the RAG system. Chunks, embeds, and indexes text.

**Signature**:
```
ingest_text(
  text: string,
  name?: string
) → {
  doc_id: string,
  char_count: integer,
  chunk_count: integer,
  message: string
}
```

**Parameters**:

| Name | Type | Required | Description |
|---|---|---|---|
| `text` | string | Yes | Text content to ingest (e.g., "Here is the document content...") |
| `name` | string | No | User-friendly document name (e.g., "Q4 Report"). If omitted, auto-generated from timestamp. |

**Response Schema**:
```json
{
  "doc_id": "q4_report_20240115_143022",
  "char_count": 15420,
  "chunk_count": 15,
  "message": "Document 'Q4 Report' ingested successfully (15,420 characters, 15 chunks)"
}
```

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| Text is empty/whitespace-only | 400 | `{"error": "Text content cannot be empty"}` |
| Text too large (>10MB) | 413 | `{"error": "Text exceeds 10MB limit"}` |
| Chunking fails | 500 | `{"error": "Text processing failed: {reason}"}` |
| Embedding generation fails | 500 | `{"error": "Vector generation failed: {reason}"}` |
| Vector store save fails | 500 | `{"error": "Failed to persist changes: {reason}"}` |

**Behavior Notes**:
- Uses `RecursiveCharacterTextSplitter` (chunk_size=1000, overlap=200)
- Generates embeddings via local `all-MiniLM-L6-v2` model (no API cost)
- Document ID format: `{clean_name}_{ISO_timestamp}`
- Metadata automatically registered via `DocumentManager`

**Implementation Notes**:
```python
# Pseudocode
def ingest_text(text: str, name: Optional[str] = None):
    if not text.strip():
        raise ValueError("Text content cannot be empty")
    
    if len(text) > 10_000_000:  # 10MB
        raise ValueError("Text exceeds 10MB limit")
    
    doc_name = name or f"text_{datetime.now().isoformat()}"
    
    # Call existing ingest module
    chunks = split_documents([Document(page_content=text)])
    embeddings = [embed(chunk.page_content) for chunk in chunks]
    
    vector_store.add(chunks, embeddings)
    doc_id = create_document_id(doc_name, timestamp=now())
    
    document_manager.add_document(
        doc_id=doc_id,
        filename=doc_name,
        size_bytes=len(text.encode('utf-8')),
        char_count=len(text),
        doc_type='text',
        chunk_count=len(chunks)
    )
    
    vector_store.save()
    
    return {
        'doc_id': doc_id,
        'char_count': len(text),
        'chunk_count': len(chunks),
        'message': f"Document '{doc_name}' ingested successfully ..."
    }
```

---

### Tool 3: `ingest_file`

**Purpose**: Upload and ingest a file (PDF, DOCX, TXT, image, etc.). Extracts text, chunks, embeds, indexes.

**Signature**:
```
ingest_file(filepath: string) → {
  doc_id: string,
  filename: string,
  file_type: string,
  char_count: integer,
  chunk_count: integer,
  message: string
}
```

**Parameters**:

| Name | Type | Required | Description |
|---|---|---|---|
| `filepath` | string | Yes | Absolute or relative path to file on local filesystem (e.g., "/path/to/report.pdf") |

**Response Schema**:
```json
{
  "doc_id": "report_20240115_143022",
  "filename": "annual_report.pdf",
  "file_type": "pdf",
  "char_count": 45230,
  "chunk_count": 45,
  "message": "File 'annual_report.pdf' ingested successfully (45,230 characters, 45 chunks)"
}
```

**Supported File Types**:
| Extension | Handler | Behavior |
|---|---|---|
| `.pdf` | PyPDF2 | Extract text per page, append `[Page N]` markers |
| `.docx` | python-docx | Extract paragraphs & table contents |
| `.txt` | UTF-8 decode | Direct text reading |
| `.md` | UTF-8 decode | Markdown (treated as text) |
| `.jpg`, `.png`, `.bmp`, `.gif`, `.tiff` | Tesseract OCR | Extract text via OCR (Czech+English support) |

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| File not found | 404 | `{"error": "File not found: {filepath}"}` |
| Unsupported extension | 400 | `{"error": "Unsupported file type: {ext}. Supported: {list}"}` |
| File too large (>50MB) | 413 | `{"error": "File exceeds 50MB limit"}` |
| Text extraction fails | 500 | `{"error": "Failed to extract text from {filename}: {reason}"}` |
| Embedding generation fails | 500 | `{"error": "Vector generation failed: {reason}"}` |
| Vector store save fails | 500 | `{"error": "Failed to persist changes: {reason}"}` |

**Behavior Notes**:
- Accepts both absolute and relative paths
- File size limit: 50MB
- Extension validation before processing
- Uses `file_processor.process_uploaded_file()` for extraction
- If OCR fails on images, returns empty text (graceful degradation)
- Document ID derived from filename + timestamp

**Implementation Notes**:
```python
# Pseudocode
def ingest_file(filepath: str):
    # Validate file existence
    if not os.path.exists(filepath):
        raise FileNotFoundError(f"File not found: {filepath}")
    
    filename = os.path.basename(filepath)
    file_size = os.path.getsize(filepath)
    
    # Validate size & extension
    validation_error = validate_file(filename, file_size, max_size_mb=50)
    if validation_error:
        raise ValueError(validation_error)
    
    # Read file
    with open(filepath, 'rb') as f:
        file_content = f.read()
    
    # Extract text
    extracted_text, error = process_uploaded_file(filename, file_content)
    if error:
        raise RuntimeError(f"Failed to extract text: {error}")
    
    # Process like ingest_text
    chunks = split_documents([Document(page_content=extracted_text)])
    embeddings = [embed(chunk.page_content) for chunk in chunks]
    
    vector_store.add(chunks, embeddings)
    doc_id = create_document_id(filename, timestamp=now())
    
    document_manager.add_document(
        doc_id=doc_id,
        filename=filename,
        size_bytes=file_size,
        char_count=len(extracted_text),
        doc_type=extract_extension(filename),
        chunk_count=len(chunks)
    )
    
    vector_store.save()
    
    return {
        'doc_id': doc_id,
        'filename': filename,
        'file_type': extract_extension(filename),
        'char_count': len(extracted_text),
        'chunk_count': len(chunks),
        'message': f"File '{filename}' ingested successfully ..."
    }
```

---

### Tool 4: `list_documents`

**Purpose**: Retrieve metadata about all ingested documents and aggregate statistics.

**Signature**:
```
list_documents() → {
  documents: array<{
    id: string,
    filename: string,
    type: string,
    size_bytes: integer,
    char_count: integer,
    chunk_count: integer,
    added_at: string
  }>,
  stats: {
    total_documents: integer,
    total_characters: integer,
    total_size_mb: number,
    total_chunks: integer,
    by_type: object
  }
}
```

**Parameters**: None

**Response Schema**:
```json
{
  "documents": [
    {
      "id": "annual_report_20240115_143022",
      "filename": "annual_report.pdf",
      "type": "pdf",
      "size_bytes": 524288,
      "char_count": 45230,
      "chunk_count": 45,
      "added_at": "2024-01-15T14:30:22.123456Z"
    },
    {
      "id": "notes_20240115_150500",
      "filename": "meeting_notes.txt",
      "type": "txt",
      "size_bytes": 5120,
      "char_count": 4250,
      "chunk_count": 5,
      "added_at": "2024-01-15T15:05:00.654321Z"
    }
  ],
  "stats": {
    "total_documents": 2,
    "total_characters": 49480,
    "total_size_mb": 0.50,
    "total_chunks": 50,
    "by_type": {
      "pdf": 1,
      "txt": 1
    }
  }
}
```

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| Metadata file corrupted | 500 | `{"error": "Failed to load document metadata: {reason}"}` |

**Behavior Notes**:
- Returns empty `documents` array if no documents ingested
- Stats calculated from metadata in `vector_db/documents_metadata.json`
- Timestamps in ISO 8601 format with UTC timezone
- No documents deleted from vector store (metadata always in sync)

**Implementation Notes**:
```python
# Pseudocode
def list_documents():
    docs = document_manager.get_documents()
    stats = document_manager.get_total_stats()
    
    return {
        'documents': docs,
        'stats': stats
    }
```

---

### Tool 5: `delete_document`

**Purpose**: Remove a document from the RAG system (both metadata and vector store indices).

**Signature**:
```
delete_document(doc_id: string) → {
  doc_id: string,
  filename: string,
  message: string
}
```

**Parameters**:

| Name | Type | Required | Description |
|---|---|---|---|
| `doc_id` | string | Yes | Document ID to delete (e.g., "annual_report_20240115_143022") |

**Response Schema**:
```json
{
  "doc_id": "annual_report_20240115_143022",
  "filename": "annual_report.pdf",
  "message": "Document 'annual_report.pdf' deleted successfully"
}
```

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| Document ID not found | 404 | `{"error": "Document not found: {doc_id}"}` |
| Vector store removal fails | 500 | `{"error": "Failed to remove from vector store: {reason}"}` |
| Metadata update fails | 500 | `{"error": "Failed to update metadata: {reason}"}` |

**Behavior Notes**:
- Removes document from both:
  1. `documents.pkl` / `embeddings.pkl` (via vector store)
  2. `documents_metadata.json`
- Rebuilds vector store index to maintain consistency
- Operation is atomic (all-or-nothing)

**Implementation Notes**:
```python
# Pseudocode
def delete_document(doc_id: str):
    # Verify doc exists
    doc = document_manager.get_document(doc_id)
    if not doc:
        raise ValueError(f"Document not found: {doc_id}")
    
    # Get chunk range for this document
    chunk_indices = get_chunk_indices_for_doc(doc_id)
    
    # Remove from vector store
    remaining_indices = [i for i in range(len(vector_store.documents)) 
                        if i not in chunk_indices]
    rebuild_vector_store(vector_store, remaining_indices)
    
    # Remove from metadata
    document_manager.delete_document(doc_id)
    
    # Persist changes
    vector_store.save()
    
    return {
        'doc_id': doc_id,
        'filename': doc['filename'],
        'message': f"Document '{doc['filename']}' deleted successfully"
    }
```

---

## MCP Resources Definition

Resources are **read-only** representations of data accessible to clients. They do NOT support write operations.

### Resource 1: `file://documents/list`

**Purpose**: Read-only access to the complete document list and statistics (same data as `list_documents` tool, but as a resource).

**URI**: `file://documents/list`

**MIME Type**: `application/json`

**Content Schema**:
```json
{
  "documents": [
    { /* see list_documents response */ }
  ],
  "stats": { /* see list_documents response */ }
}
```

**Update Frequency**: Dynamically generated (real-time)

**Error Handling**:
- If metadata corrupted: Returns HTTP 500 with error message
- If no documents exist: Returns valid JSON with empty arrays

**Use Cases**:
- Client wants to browse documents without calling a tool
- Subscribe to document list changes (via client polling or event subscriptions)

---

### Resource 2: `file://documents/{doc_id}`

**Purpose**: Read-only access to detailed metadata for a single document.

**URI Format**: `file://documents/{doc_id}` (e.g., `file://documents/annual_report_20240115_143022`)

**MIME Type**: `application/json`

**Content Schema**:
```json
{
  "id": "annual_report_20240115_143022",
  "filename": "annual_report.pdf",
  "type": "pdf",
  "size_bytes": 524288,
  "char_count": 45230,
  "chunk_count": 45,
  "added_at": "2024-01-15T14:30:22.123456Z",
  "summary": {
    "avg_chunk_size": 1005,
    "type_description": "PDF document"
  }
}
```

**Error Cases**:
| Error | HTTP Status | Response |
|---|---|---|
| Document ID not found | 404 | `{"error": "Document not found: {doc_id}"}` |
| Metadata corrupted | 500 | `{"error": "Failed to load document metadata: {reason}"}` |

**Behavior Notes**:
- Returns 404 if `doc_id` doesn't exist
- `summary` field includes computed stats (avg_chunk_size, type_description)
- No access to chunk contents (only metadata)

**Use Cases**:
- Client wants details about a specific document
- Verify document exists before deletion
- Get document statistics for UI/reporting

---

## Integration Points & Notes

### 1. How MCP Server Coexists with Web UI

The MCP server can run **alongside** the FastAPI web server:

```
Scenario A: Single Process (Current web server only)
  python -m src.main
  → Serves web UI on http://localhost:8000

Scenario B: MCP Server Only
  python -m src.mcp_server
  → MCP protocol on stdio (for IDE extensions, Claude, CLI tools)
  → No web UI

Scenario C: Both in Same Process (Future)
  python -m src.main --with-mcp
  → Web UI on http://localhost:8000
  → MCP server on stdio (multiplexed)
  → Shared vector store & metadata

Scenario D: Separate Processes
  Terminal 1: python -m src.main
  Terminal 2: python -m src.mcp_server
  → Separate processes, shared filesystem (vector_db/)
  → Both read/write to same pickle files (requires careful locking)
```

**Recommended**: Scenario B or C (either MCP-only or integrated).
**Not Recommended**: Scenario D (concurrent filesystem access to pickles without locking).

### 2. Vector Store Thread Safety

Current implementation (`SimpleVectorStore` using pickles) is **not thread-safe**. The MCP server should:

- **Option 1 (Simple)**: Run in single-threaded mode (default for stdio MCP servers)
- **Option 2 (Production)**: Add file-level locking (fcntl on Unix, msvcrt on Windows) to pickle writes
- **Option 3 (Future)**: Migrate to SQLite or PostgreSQL for true concurrency

For initial implementation, use **Option 1** (single-threaded).

### 3. Environment Configuration

The MCP server requires:

```bash
# .env or environment variables
GOOGLE_API_KEY=<your-gemini-api-key>  # Required
VECTOR_DB_DIR=vector_db              # Default: vector_db
CHUNK_SIZE=1000                       # Default: 1000
CHUNK_OVERLAP=200                     # Default: 200
```

All configuration injected from environment, same as web server.

### 4. Logging & Observability

MCP servers communicate via JSON-RPC, so:
- **Stdout/Stderr**: Reserved for MCP protocol (JSON-RPC messages)
- **Logging**: Must go to file or syslog, not stdout

Implementation should:
```python
import logging

# Configure file logging
logging.basicConfig(
    filename='mcp_server.log',
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Do NOT use print() for logs
logger.info("Vector store loaded")
```

### 5. Error Recovery & Resilience

MCP server should handle:
- **Corrupted metadata**: Reload from last known-good state or reinitialize
- **Missing vector store**: Return error to client ("Vector store not initialized")
- **API rate limits**: Retry with exponential backoff for Gemini calls
- **Network failures**: Return error to client

Error responses follow MCP spec:
```json
{
  "jsonrpc": "2.0",
  "error": {
    "code": -32600,
    "message": "Invalid Request",
    "data": {
      "details": "Document not found"
    }
  },
  "id": 1
}
```

---

## Example: Client Usage Scenarios

### Scenario 1: Claude Asking Questions About Documents

**User**: "Summarize the key findings from my documents"

**Under the Hood**:
1. Claude calls `list_documents()` → checks what documents exist
2. Claude calls `query_rag(query="key findings")` → gets answer + sources
3. Claude references sources in its response

**MCP Protocol Flow**:
```json
// Client Request 1: List documents
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "list_documents",
    "arguments": {}
  },
  "id": 1
}

// Server Response 1
{
  "jsonrpc": "2.0",
  "result": {
    "documents": [...],
    "stats": { "total_documents": 3, ... }
  },
  "id": 1
}

// Client Request 2: Query RAG
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "query_rag",
    "arguments": {
      "query": "What are the key findings?"
    }
  },
  "id": 2
}

// Server Response 2
{
  "jsonrpc": "2.0",
  "result": {
    "response": "The key findings indicate...",
    "source_documents": [
      {
        "text": "Finding 1: ...",
        "metadata": { "document_id": "report_...", ... }
      }
    ],
    "fell_back_to_llm": false
  },
  "id": 2
}
```

**Expected Behavior**:
- Claude synthesizes answer with proper source attribution
- If no documents found, Claude acknowledges ("You haven't provided any documents yet")

---

### Scenario 2: IDE Extension Uploading a File

**User**: In VS Code, right-click on `report.pdf` → "Index in RAG"

**Under the Hood**:
1. IDE extension calls `ingest_file(filepath="/absolute/path/to/report.pdf")`
2. MCP server extracts text, chunks, embeds, and indexes
3. IDE shows success notification

**MCP Protocol Flow**:
```json
// Client Request
{
  "jsonrpc": "2.0",
  "method": "tools/call",
  "params": {
    "name": "ingest_file",
    "arguments": {
      "filepath": "/home/user/Documents/report.pdf"
    }
  },
  "id": 1
}

// Server Response
{
  "jsonrpc": "2.0",
  "result": {
    "doc_id": "report_20240115_143022",
    "filename": "report.pdf",
    "file_type": "pdf",
    "char_count": 45230,
    "chunk_count": 45,
    "message": "File 'report.pdf' ingested successfully (45,230 characters, 45 chunks)"
  },
  "id": 1
}
```

**Expected Behavior**:
- IDE displays toast: "✅ Indexed report.pdf (45 chunks)"
- Subsequent queries automatically include this document

---

### Scenario 3: CLI Tool Batch Ingestion

**Command**:
```bash
find ./docs -name "*.pdf" | xargs mcp-rag-client ingest-batch
```

**Pseudocode (Client Implementation)**:
```python
# mcp_client.py (example, not part of MCP server)
def ingest_batch(file_paths):
    for filepath in file_paths:
        result = call_mcp_tool("ingest_file", {"filepath": filepath})
        print(f"✅ {result['filename']} ({result['chunk_count']} chunks)")
```

**Expected Behavior**:
- Each file processed sequentially
- Progress displayed in real-time
- Errors reported but batch continues

---

### Scenario 4: Management Tool Listing & Cleanup

**Command**:
```bash
mcp-rag-client list --sort-by-size --filter-type=pdf
```

**Under the Hood**:
1. Calls `list_documents()` or reads resource `file://documents/list`
2. Client filters by type, sorts by size
3. Displays in table format

**Expected Output**:
```
Document ID                      Filename              Type   Size    Chunks  Added
─────────────────────────────────────────────────────────────────────────────────
report_20240115_143022          annual_report.pdf    pdf    512KB   45      2024-01-15
notes_20240115_150500           meeting_notes.txt    txt    5KB     5       2024-01-15
```

**Example Cleanup**:
```bash
# Delete a specific document
mcp-rag-client delete report_20240115_143022

# Client calls: delete_document("report_20240115_143022")
# Response: {"message": "Document 'annual_report.pdf' deleted successfully"}
```

---

## Implementation Checklist (For Developer)

Once architecture is approved, implementation follows this checklist:

### Phase 1: MCP Server Setup
- [ ] Install `mcp` package (Python MCP SDK)
- [ ] Create `src/mcp_server.py` with MCP server class
- [ ] Define Tool & Resource declarations
- [ ] Add entry point: `python -m src.mcp_server`

### Phase 2: Tool Implementation
- [ ] Implement `query_rag()` tool handler
- [ ] Implement `ingest_text()` tool handler
- [ ] Implement `ingest_file()` tool handler
- [ ] Implement `list_documents()` tool handler
- [ ] Implement `delete_document()` tool handler

### Phase 3: Resource Implementation
- [ ] Implement `file://documents/list` resource
- [ ] Implement `file://documents/{doc_id}` resource

### Phase 4: Error Handling & Validation
- [ ] Add input validation (empty strings, file paths, etc.)
- [ ] Add comprehensive error responses
- [ ] Add logging to file (not stdout)
- [ ] Test error cases

### Phase 5: Testing
- [ ] Unit tests for tool handlers
- [ ] Integration tests with actual vector store
- [ ] E2E tests with MCP protocol
- [ ] Verify coexistence with FastAPI server

### Phase 6: Deployment & Documentation
- [ ] Update `requirements.txt` with `mcp` package
- [ ] Create CLI entry point (`mcp-rag-server` command)
- [ ] Document how to run: `python -m src.mcp_server`
- [ ] Add example client code

---

## Technical Specifications

### 1. MCP Protocol Version
- **Protocol**: Model Context Protocol (MCP) v1.0
- **Transport**: Stdio (default, recommended)
- **Alternative**: SSE (Server-Sent Events) via HTTP

### 2. Python Environment
- **Python Version**: 3.9+ (same as existing RAG system)
- **MCP SDK**: `mcp` package (latest stable from PyPI)
- **Dependencies**: No new dependencies except `mcp` (reuse all existing modules)

### 3. Configuration
```python
# Inherited from existing src/config.py
GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY")
VECTOR_DB_DIR = os.getenv("VECTOR_DB_DIR", "vector_db")
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", 1000))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", 200))

# New MCP-specific
MCP_TRANSPORT = os.getenv("MCP_TRANSPORT", "stdio")  # stdio or sse
MCP_LOG_FILE = os.getenv("MCP_LOG_FILE", "mcp_server.log")
```

### 4. Performance Targets
- **Query Response**: <5s (LLM call latency)
- **Ingest Text**: <2s (embedding + vector store save)
- **Ingest File (PDF, 50MB)**: <30s (extraction + embedding + save)
- **List Documents**: <100ms

### 5. Scalability Considerations
- Current pickle-based vector store supports ~10K documents before performance degrades
- For >100K documents, recommend migration to FAISS or PostgreSQL/pgvector
- MCP server handles one client at a time (single-threaded stdio)

---

## Migration Path & Backwards Compatibility

### No Breaking Changes to Existing Code
- **Web Server (`src/main.py`)**: Continues unchanged
- **RAG Pipeline**: No modifications
- **Document Manager**: No modifications
- **Vector Store**: No modifications
- **Metadata Format**: No changes

### Future Enhancement: Unified Server
```python
# In src/main.py (future)
@app.on_event("startup")
async def startup():
    # Load MCP server as concurrent task
    if os.getenv("ENABLE_MCP", "false") == "true":
        asyncio.create_task(run_mcp_server())
```

---

## Reference Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│ External Clients                                                │
│ ├─ Claude (via Copilot integration)                             │
│ ├─ IDE Extensions (VS Code, JetBrains)                          │
│ ├─ CLI Tools (mcp-rag-client)                                   │
│ └─ Custom Applications                                          │
└───────────────────────────┬─────────────────────────────────────┘
                            │
                   ┌────────▼─────────┐
                   │  MCP Protocol    │
                   │  (JSON-RPC)      │
                   └────────┬─────────┘
                            │
        ┌───────────────────┼───────────────────┐
        │                   │                   │
   ┌────▼──────┐  ┌────────▼─────────┐  ┌─────▼────────┐
   │ MCP Tools │  │ MCP Resources    │  │  Web Server  │
   └────┬──────┘  └────────┬─────────┘  └─────┬────────┘
        │                  │                   │
        └──────────────────┼───────────────────┘
                           │
              ┌────────────▼───────────────┐
              │ Existing RAG Modules       │
              │ (No Changes)               │
              │ ├─ RAGPipeline             │
              │ ├─ DocumentManager         │
              │ ├─ file_processor          │
              │ ├─ ingest                  │
              │ └─ SimpleVectorStore       │
              └────────────┬────────────────┘
                           │
              ┌────────────▼───────────────┐
              │ Data Layer                 │
              │ ├─ vector_db/simple_index/ │
              │ ├─ documents_metadata.json │
              │ └─ Google Gemini API       │
              └────────────────────────────┘
```

---

## Summary

This MCP Server Architecture provides:

1. **Non-invasive Integration**: Wraps existing RAG system without modifications
2. **Multiple Client Support**: Claude, IDE extensions, CLI tools, custom apps
3. **Complete API**: 5 tools + 2 resources covering all RAG operations
4. **Error Handling**: Comprehensive error cases and graceful degradation
5. **Scalability**: Single-threaded initially, migration path for larger deployments
6. **Backwards Compatibility**: Web server continues to work unchanged

The architecture is ready for implementation by a developer using this document as the specification.
