"""
Document manager for tracking and managing loaded documents in RAG system.
Maintains metadata about documents for listing and deletion.
"""
import json
import os
from datetime import datetime
from typing import List, Dict, Optional
from pathlib import Path


class DocumentManager:
    """Manages document metadata and deletion."""
    
    def __init__(self, metadata_file: str = "vector_db/documents_metadata.json"):
        self.metadata_file = metadata_file
        self.documents: Dict[str, Dict] = {}
        self._load_metadata()
    
    def _load_metadata(self):
        """Load document metadata from file."""
        if os.path.exists(self.metadata_file):
            try:
                with open(self.metadata_file, 'r', encoding='utf-8') as f:
                    self.documents = json.load(f)
            except Exception as e:
                print(f"⚠️ Error loading metadata: {e}")
                self.documents = {}
        else:
            self.documents = {}
    
    def _save_metadata(self):
        """Save document metadata to file."""
        try:
            os.makedirs(os.path.dirname(self.metadata_file), exist_ok=True)
            with open(self.metadata_file, 'w', encoding='utf-8') as f:
                json.dump(self.documents, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"❌ Error saving metadata: {e}")
    
    def add_document(self, doc_id: str, filename: str, size_bytes: int = 0, 
                    char_count: int = 0, doc_type: str = "text") -> Dict:
        """
        Register a new document in metadata.
        
        Args:
            doc_id: Unique document identifier
            filename: Original filename
            size_bytes: Size in bytes
            char_count: Character count of extracted text
            doc_type: Type of document (pdf, docx, txt, image, etc.)
        
        Returns:
            Document metadata dict
        """
        doc_meta = {
            "id": doc_id,
            "filename": filename,
            "type": doc_type,
            "size_bytes": size_bytes,
            "char_count": char_count,
            "added_at": datetime.now().isoformat(),
            "chunks": 0
        }
        
        self.documents[doc_id] = doc_meta
        self._save_metadata()
        return doc_meta
    
    def update_chunks(self, doc_id: str, chunk_count: int):
        """Update the chunk count for a document."""
        if doc_id in self.documents:
            self.documents[doc_id]["chunks"] = chunk_count
            self._save_metadata()
    
    def delete_document(self, doc_id: str) -> bool:
        """
        Remove document from metadata.
        
        Args:
            doc_id: Document identifier to delete
        
        Returns:
            True if successful, False otherwise
        """
        if doc_id in self.documents:
            del self.documents[doc_id]
            self._save_metadata()
            return True
        return False
    
    def get_documents(self) -> List[Dict]:
        """Get all registered documents."""
        return list(self.documents.values())
    
    def get_document(self, doc_id: str) -> Optional[Dict]:
        """Get specific document metadata."""
        return self.documents.get(doc_id)
    
    def get_documents_by_type(self, doc_type: str) -> List[Dict]:
        """Get documents filtered by type."""
        return [doc for doc in self.documents.values() 
                if doc.get("type") == doc_type]
    
    def get_total_stats(self) -> Dict:
        """Get overall statistics about loaded documents."""
        docs = list(self.documents.values())
        return {
            "total_documents": len(docs),
            "total_characters": sum(doc.get("char_count", 0) for doc in docs),
            "total_size_mb": sum(doc.get("size_bytes", 0) for doc in docs) / (1024 * 1024),
            "total_chunks": sum(doc.get("chunks", 0) for doc in docs),
            "by_type": self._count_by_type(docs)
        }
    
    def _count_by_type(self, docs: List[Dict]) -> Dict:
        """Count documents by type."""
        counts = {}
        for doc in docs:
            doc_type = doc.get("type", "unknown")
            counts[doc_type] = counts.get(doc_type, 0) + 1
        return counts
    
    def clear_all(self):
        """Clear all document metadata."""
        self.documents = {}
        self._save_metadata()


class VectorStoreManager:
    """Manages document deletion from vector store."""
    
    @staticmethod
    def delete_document_from_store(vector_store, doc_id: str) -> bool:
        """
        Delete a document from vector store by ID.
        
        Args:
            vector_store: Vector store instance
            doc_id: Document ID to delete (index-based)
        
        Returns:
            True if successful, False otherwise
        """
        try:
            doc_idx = int(doc_id)
            
            # Remove from documents and embeddings
            if 0 <= doc_idx < len(vector_store.documents):
                # Note: This creates a new list without the deleted item
                # For in-memory store, we swap the indices for simplicity
                vector_store.documents.pop(doc_idx)
                if doc_idx < len(vector_store._embeddings):
                    vector_store._embeddings.pop(doc_idx)
                return True
            return False
        except (ValueError, IndexError) as e:
            print(f"❌ Error deleting document: {e}")
            return False
    
    @staticmethod
    def rebuild_vector_store(vector_store, keep_indices: List[int]):
        """
        Rebuild vector store keeping only specified document indices.
        
        Args:
            vector_store: Vector store instance
            keep_indices: List of indices to keep
        """
        try:
            new_documents = []
            new_embeddings = []
            
            for idx in sorted(keep_indices):
                if 0 <= idx < len(vector_store.documents):
                    new_documents.append(vector_store.documents[idx])
                    if idx < len(vector_store._embeddings):
                        new_embeddings.append(vector_store._embeddings[idx])
            
            vector_store.documents = new_documents
            vector_store._embeddings = new_embeddings
            return True
        except Exception as e:
            print(f"❌ Error rebuilding vector store: {e}")
            return False


def create_document_id(filename: str, timestamp: Optional[str] = None) -> str:
    """
    Create a unique document ID from filename and timestamp.
    
    Args:
        filename: Original filename
        timestamp: Optional timestamp (uses current time if not provided)
    
    Returns:
        Unique document ID
    """
    if timestamp is None:
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Remove extension and clean filename
    clean_name = Path(filename).stem.replace(" ", "_").replace("-", "_")
    
    # Limit length
    clean_name = clean_name[:30]
    
    return f"{clean_name}_{timestamp}"
