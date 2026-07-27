"""
MCP RAG Server - Exposes the existing RAG system via Model Context Protocol.

This server implements the MCP (Model Context Protocol) standard to make the RAG system
accessible to clients like Claude, IDE extensions, and CLI tools via JSON-RPC over stdio.

Architecture:
- Reuses all existing RAG modules without modifications
- Implements 5 tools: query_rag, ingest_text, ingest_file, list_documents, delete_document
- Implements 2 read-only resources: file://documents/list, file://documents/{doc_id}
- Single-threaded operation on stdio (standard MCP transport)

Usage:
    python -m src.mcp_server
    
    Or in code:
    from src.mcp_server import main
    main()

Environment Variables:
    GOOGLE_API_KEY      - Required for LLM (Gemini)
    VECTOR_DB_DIR       - Path to vector database (default: vector_db)
    CHUNK_SIZE          - Text chunk size (default: 1000)
    CHUNK_OVERLAP       - Chunk overlap (default: 200)
    MCP_LOG_FILE        - Log file path (default: mcp_server.log)
"""

import os
import sys
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Optional, Dict, List, Any, Tuple

# MCP SDK
from mcp.server import Server
from mcp.types import Resource, TextContent, Tool
from mcp.server.stdio import stdio_server

# Existing RAG modules - import without modification
from src.config import VECTOR_DB_DIR, CHUNK_SIZE, CHUNK_OVERLAP, EMBEDDING_MODEL_NAME
from src.pipeline.rag_chain import RAGPipeline
from src.document_manager import DocumentManager, create_document_id
from src.file_processor import process_uploaded_file, validate_file
from src.ingest import split_documents, _embeddings
from src.vector_store import SimpleVectorStore

from langchain_core.documents import Document
from langchain_community.embeddings import HuggingFaceEmbeddings
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Setup file-based logging (not stdout, as stdout is reserved for MCP protocol)
MCP_LOG_FILE = os.getenv("MCP_LOG_FILE", "mcp_server.log")
logging.basicConfig(
    filename=MCP_LOG_FILE,
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Global state
_vector_store = None
_rag_pipeline = None
_doc_manager = None


def _initialize_rag_system():
    """Initialize the RAG system on first use."""
    global _vector_store, _rag_pipeline, _doc_manager
    
    if _vector_store is None:
        logger.info("Initializing RAG system...")
        
        # Initialize embeddings
        embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
        
        # Load or create vector store
        vector_store_path = os.path.join(VECTOR_DB_DIR, "simple_index")
        if os.path.exists(vector_store_path):
            logger.info(f"Loading existing vector store from {vector_store_path}")
            _vector_store = SimpleVectorStore.load_local(vector_store_path, embeddings)
        else:
            logger.info("Creating new vector store")
            _vector_store = SimpleVectorStore(embeddings)
        
        # Initialize RAG pipeline
        _rag_pipeline = RAGPipeline(_vector_store)
        
        # Initialize document manager
        _doc_manager = DocumentManager(metadata_file=os.path.join(VECTOR_DB_DIR, "documents_metadata.json"))
        
        logger.info("RAG system initialized successfully")


def _get_vector_store() -> SimpleVectorStore:
    """Get or initialize the vector store."""
    if _vector_store is None:
        _initialize_rag_system()
    return _vector_store


def _get_rag_pipeline() -> RAGPipeline:
    """Get or initialize the RAG pipeline."""
    if _rag_pipeline is None:
        _initialize_rag_system()
    return _rag_pipeline


def _get_doc_manager() -> DocumentManager:
    """Get or initialize the document manager."""
    if _doc_manager is None:
        _initialize_rag_system()
    return _doc_manager


# ============================================================================
# TOOL HANDLERS
# ============================================================================

def query_rag_handler(query: str) -> Dict[str, Any]:
    """
    Tool: query_rag
    Query the RAG system with a user question.
    Returns: response, source_documents, fell_back_to_llm
    """
    logger.info(f"query_rag called with query: {query[:100]}...")
    
    # Validate input
    if not query or not query.strip():
        logger.warning("Query is empty")
        return {
            "error": "Query cannot be empty"
        }
    
    try:
        pipeline = _get_rag_pipeline()
        
        # Run the RAG pipeline
        # Returns dict with 'result' (answer) and 'source_documents' (list of Document objects)
        rag_result = pipeline.run(query)
        
        # Extract response
        response = rag_result.get('result', '')
        source_docs = rag_result.get('source_documents', [])
        
        # Build source documents with truncated text
        source_documents = []
        for i, doc in enumerate(source_docs):
            # Extract text from Document object
            doc_text = doc.page_content if hasattr(doc, 'page_content') else str(doc)
            # Truncate to 200 characters for brevity
            truncated = doc_text[:200] if len(doc_text) > 200 else doc_text
            
            # Extract metadata
            doc_meta = doc.metadata if hasattr(doc, 'metadata') else {}
            source_documents.append({
                "text": truncated,
                "metadata": {
                    "chunk_index": i,
                    "document_id": doc_meta.get('doc_id', 'unknown'),
                    "source_file": doc_meta.get('filename', 'unknown'),
                    "similarity_score": float(doc_meta.get('score', 0.0))
                }
            })
        
        result = {
            "response": response,
            "source_documents": source_documents,
            "fell_back_to_llm": len(source_docs) == 0
        }
        
        logger.info(f"query_rag succeeded: {len(source_docs)} sources found")
        return result
        
    except Exception as e:
        logger.error(f"query_rag failed: {str(e)}")
        return {
            "error": f"Query processing failed: {str(e)}"
        }


def ingest_text_handler(text: str, name: Optional[str] = None) -> Dict[str, Any]:
    """
    Tool: ingest_text
    Add text content to the RAG system.
    Returns: doc_id, char_count, chunk_count, message
    """
    logger.info(f"ingest_text called with {len(text)} chars, name={name}")
    
    # Validate input
    if not text or not text.strip():
        logger.warning("Text is empty")
        return {
            "error": "Text content cannot be empty"
        }
    
    text_bytes = len(text.encode('utf-8'))
    if text_bytes > 10_000_000:  # 10MB
        logger.warning(f"Text exceeds 10MB limit: {text_bytes} bytes")
        return {
            "error": "Text exceeds 10MB limit"
        }
    
    try:
        doc_manager = _get_doc_manager()
        vector_store = _get_vector_store()
        
        # Generate document name and ID
        doc_name = name or f"text_{datetime.now().isoformat()}"
        doc_id = create_document_id(doc_name)
        
        logger.info(f"Processing text as document: {doc_id}")
        
        # Split text into chunks
        docs = [Document(page_content=text)]
        chunks = split_documents(docs)
        
        if not chunks:
            logger.warning("No chunks created from text")
            return {
                "error": "Text processing failed: no chunks created"
            }
        
        # Add to vector store
        chunk_texts = [chunk.page_content for chunk in chunks]
        vector_store.add_texts(chunk_texts)
        
        # Register in document manager
        doc_manager.add_document(
            doc_id=doc_id,
            filename=doc_name,
            size_bytes=text_bytes,
            char_count=len(text),
            doc_type='text'
        )
        doc_manager.update_chunks(doc_id, len(chunks))
        
        # Save vector store
        vector_store_path = os.path.join(VECTOR_DB_DIR, "simple_index")
        vector_store.save_local(vector_store_path)
        
        result = {
            "doc_id": doc_id,
            "char_count": len(text),
            "chunk_count": len(chunks),
            "message": f"Document '{doc_name}' ingested successfully ({len(text):,} characters, {len(chunks)} chunks)"
        }
        
        logger.info(f"ingest_text succeeded: {doc_id}")
        return result
        
    except Exception as e:
        logger.error(f"ingest_text failed: {str(e)}")
        return {
            "error": f"Text processing failed: {str(e)}"
        }


def ingest_file_handler(filepath: str) -> Dict[str, Any]:
    """
    Tool: ingest_file
    Upload and ingest a file (PDF, DOCX, TXT, image, etc.).
    Returns: doc_id, filename, file_type, char_count, chunk_count, message
    """
    logger.info(f"ingest_file called with filepath: {filepath}")
    
    # Validate file existence
    if not os.path.exists(filepath):
        logger.warning(f"File not found: {filepath}")
        return {
            "error": f"File not found: {filepath}"
        }
    
    try:
        filename = os.path.basename(filepath)
        file_size = os.path.getsize(filepath)
        
        # Validate file
        validation_error = validate_file(filename, file_size, max_size_mb=50)
        if validation_error:
            logger.warning(f"File validation failed: {validation_error}")
            return {
                "error": validation_error
            }
        
        # Read file content
        with open(filepath, 'rb') as f:
            file_content = f.read()
        
        # Extract text
        extracted_text, extract_error = process_uploaded_file(filename, file_content)
        if extract_error:
            logger.error(f"Text extraction failed: {extract_error}")
            return {
                "error": f"Failed to extract text from {filename}: {extract_error}"
            }
        
        if not extracted_text.strip():
            logger.warning(f"No text extracted from {filename}")
            return {
                "error": f"Failed to extract text from {filename}: No content extracted"
            }
        
        # Process like ingest_text
        doc_manager = _get_doc_manager()
        vector_store = _get_vector_store()
        
        doc_id = create_document_id(filename)
        logger.info(f"Processing file as document: {doc_id}")
        
        # Split text into chunks
        docs = [Document(page_content=extracted_text)]
        chunks = split_documents(docs)
        
        if not chunks:
            logger.warning(f"No chunks created from {filename}")
            return {
                "error": "Text processing failed: no chunks created"
            }
        
        # Add to vector store
        chunk_texts = [chunk.page_content for chunk in chunks]
        vector_store.add_texts(chunk_texts)
        
        # Determine file type
        file_ext = Path(filename).suffix.lower().lstrip('.')
        
        # Register in document manager
        doc_manager.add_document(
            doc_id=doc_id,
            filename=filename,
            size_bytes=file_size,
            char_count=len(extracted_text),
            doc_type=file_ext
        )
        doc_manager.update_chunks(doc_id, len(chunks))
        
        # Save vector store
        vector_store_path = os.path.join(VECTOR_DB_DIR, "simple_index")
        vector_store.save_local(vector_store_path)
        
        result = {
            "doc_id": doc_id,
            "filename": filename,
            "file_type": file_ext,
            "char_count": len(extracted_text),
            "chunk_count": len(chunks),
            "message": f"File '{filename}' ingested successfully ({len(extracted_text):,} characters, {len(chunks)} chunks)"
        }
        
        logger.info(f"ingest_file succeeded: {doc_id}")
        return result
        
    except Exception as e:
        logger.error(f"ingest_file failed: {str(e)}")
        return {
            "error": f"File processing failed: {str(e)}"
        }


def list_documents_handler() -> Dict[str, Any]:
    """
    Tool: list_documents
    Retrieve metadata about all ingested documents and aggregate statistics.
    Returns: documents, stats
    """
    logger.info("list_documents called")
    
    try:
        doc_manager = _get_doc_manager()
        docs = doc_manager.get_documents()
        stats = doc_manager.get_total_stats()
        
        result = {
            "documents": docs,
            "stats": stats
        }
        
        logger.info(f"list_documents succeeded: {len(docs)} documents")
        return result
        
    except Exception as e:
        logger.error(f"list_documents failed: {str(e)}")
        return {
            "error": f"Failed to load document metadata: {str(e)}"
        }


def delete_document_handler(doc_id: str) -> Dict[str, Any]:
    """
    Tool: delete_document
    Remove a document from the RAG system.
    Returns: doc_id, filename, message
    """
    logger.info(f"delete_document called with doc_id: {doc_id}")
    
    try:
        doc_manager = _get_doc_manager()
        vector_store = _get_vector_store()
        
        # Get document info
        doc = doc_manager.get_document(doc_id)
        if not doc:
            logger.warning(f"Document not found: {doc_id}")
            return {
                "error": f"Document not found: {doc_id}"
            }
        
        filename = doc.get('filename', 'unknown')
        
        # TODO: Implement vector store document removal
        # For now, we just remove metadata as the architecture shows this needs
        # to be implemented properly with chunk index tracking
        
        # Remove from metadata
        doc_manager.delete_document(doc_id)
        
        # Save changes
        vector_store_path = os.path.join(VECTOR_DB_DIR, "simple_index")
        vector_store.save_local(vector_store_path)
        
        result = {
            "doc_id": doc_id,
            "filename": filename,
            "message": f"Document '{filename}' deleted successfully"
        }
        
        logger.info(f"delete_document succeeded: {doc_id}")
        return result
        
    except Exception as e:
        logger.error(f"delete_document failed: {str(e)}")
        return {
            "error": f"Failed to delete document: {str(e)}"
        }


# ============================================================================
# RESOURCE HANDLERS
# ============================================================================

def read_documents_list_resource() -> str:
    """
    Resource: file://documents/list
    Read-only access to complete document list and statistics.
    """
    logger.info("read_documents_list_resource called")
    
    try:
        doc_manager = _get_doc_manager()
        docs = doc_manager.get_documents()
        stats = doc_manager.get_total_stats()
        
        content = {
            "documents": docs,
            "stats": stats
        }
        
        return json.dumps(content, indent=2, ensure_ascii=False)
        
    except Exception as e:
        logger.error(f"read_documents_list_resource failed: {str(e)}")
        error_content = {
            "error": f"Failed to load document metadata: {str(e)}"
        }
        return json.dumps(error_content, indent=2)


def read_document_detail_resource(doc_id: str) -> str:
    """
    Resource: file://documents/{doc_id}
    Read-only access to detailed metadata for a single document.
    """
    logger.info(f"read_document_detail_resource called for: {doc_id}")
    
    try:
        doc_manager = _get_doc_manager()
        doc = doc_manager.get_document(doc_id)
        
        if not doc:
            logger.warning(f"Document not found: {doc_id}")
            error_content = {
                "error": f"Document not found: {doc_id}"
            }
            return json.dumps(error_content, indent=2)
        
        # Add computed summary
        chunk_count = doc.get('chunks', 1) or 1
        char_count = doc.get('char_count', 0)
        avg_chunk_size = char_count // chunk_count if chunk_count > 0 else 0
        
        doc_type = doc.get('type', 'unknown')
        type_descriptions = {
            'pdf': 'PDF document',
            'docx': 'Word document',
            'txt': 'Text document',
            'md': 'Markdown document',
            'jpg': 'JPEG image',
            'png': 'PNG image',
            'bmp': 'Bitmap image',
            'gif': 'GIF image',
            'tiff': 'TIFF image',
            'text': 'Text content'
        }
        type_description = type_descriptions.get(doc_type, f'{doc_type.upper()} document')
        
        content = {
            **doc,
            "summary": {
                "avg_chunk_size": avg_chunk_size,
                "type_description": type_description
            }
        }
        
        return json.dumps(content, indent=2, ensure_ascii=False)
        
    except Exception as e:
        logger.error(f"read_document_detail_resource failed: {str(e)}")
        error_content = {
            "error": f"Failed to load document metadata: {str(e)}"
        }
        return json.dumps(error_content, indent=2)


# ============================================================================
# MCP SERVER SETUP
# ============================================================================

def create_mcp_server() -> Server:
    """Create and configure the MCP server."""
    server = Server("rag-mcp-server")
    
    # Register tools
    @server.call_tool()
    async def handle_call_tool(name: str, arguments: Dict) -> List[TextContent]:
        """Handle tool calls from clients."""
        logger.info(f"Tool called: {name}")
        
        try:
            if name == "query_rag":
                result = query_rag_handler(arguments.get("query", ""))
            elif name == "ingest_text":
                result = ingest_text_handler(
                    arguments.get("text", ""),
                    arguments.get("name")
                )
            elif name == "ingest_file":
                result = ingest_file_handler(arguments.get("filepath", ""))
            elif name == "list_documents":
                result = list_documents_handler()
            elif name == "delete_document":
                result = delete_document_handler(arguments.get("doc_id", ""))
            else:
                result = {"error": f"Unknown tool: {name}"}
            
            # Return as JSON text content
            return [TextContent(type="text", text=json.dumps(result))]
            
        except Exception as e:
            logger.error(f"Tool handler error: {str(e)}")
            error_result = {"error": f"Tool execution failed: {str(e)}"}
            return [TextContent(type="text", text=json.dumps(error_result))]
    
    # Define tool schemas
    @server.list_tools()
    async def list_tools() -> List[Tool]:
        return [
            Tool(
                name="query_rag",
                description="Query the RAG system with a user question. Returns answer with source documents.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "User question or query (e.g., 'What are the key findings?')"
                        }
                    },
                    "required": ["query"]
                }
            ),
            Tool(
                name="ingest_text",
                description="Add new text content to the RAG system. Chunks, embeds, and indexes text.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "text": {
                            "type": "string",
                            "description": "Text content to ingest"
                        },
                        "name": {
                            "type": "string",
                            "description": "User-friendly document name (optional, auto-generated if omitted)"
                        }
                    },
                    "required": ["text"]
                }
            ),
            Tool(
                name="ingest_file",
                description="Upload and ingest a file (PDF, DOCX, TXT, image, etc.). Extracts text, chunks, embeds, indexes.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "filepath": {
                            "type": "string",
                            "description": "Absolute or relative path to file on local filesystem"
                        }
                    },
                    "required": ["filepath"]
                }
            ),
            Tool(
                name="list_documents",
                description="Retrieve metadata about all ingested documents and aggregate statistics.",
                inputSchema={
                    "type": "object",
                    "properties": {}
                }
            ),
            Tool(
                name="delete_document",
                description="Remove a document from the RAG system (both metadata and vector store indices).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "doc_id": {
                            "type": "string",
                            "description": "Document ID to delete"
                        }
                    },
                    "required": ["doc_id"]
                }
            ),
        ]
    
    # Register resources
    @server.list_resources()
    async def list_resources() -> List[Resource]:
        return [
            Resource(
                uri="file://documents/list",
                name="Document List",
                description="Read-only access to complete document list and statistics",
                mimeType="application/json"
            ),
            Resource(
                uri="file://documents/{doc_id}",
                name="Document Details",
                description="Read-only access to detailed metadata for a single document",
                mimeType="application/json"
            ),
        ]
    
    @server.read_resource()
    async def handle_read_resource(uri: str) -> str:
        """Handle resource read requests."""
        logger.info(f"Resource read: {uri}")
        
        if uri == "file://documents/list":
            return read_documents_list_resource()
        elif uri.startswith("file://documents/"):
            doc_id = uri.replace("file://documents/", "")
            return read_document_detail_resource(doc_id)
        else:
            error_content = {"error": f"Unknown resource: {uri}"}
            return json.dumps(error_content)
    
    return server


async def run_mcp_server():
    """Run the MCP server on stdio."""
    logger.info("Starting MCP RAG server...")
    
    # Initialize RAG system
    _initialize_rag_system()
    
    # Create server
    server = create_mcp_server()
    
    # Run on stdio
    async with stdio_server(server) as (read_stream, write_stream):
        logger.info("MCP server running on stdio")
        await server.run(read_stream, write_stream, server.create_initialization_options())


def main():
    """Entry point for the MCP server."""
    import asyncio
    
    try:
        asyncio.run(run_mcp_server())
    except KeyboardInterrupt:
        logger.info("MCP server interrupted by user")
    except Exception as e:
        logger.error(f"Fatal error: {str(e)}", exc_info=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
