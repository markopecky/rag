import os
import pickle
from langchain_core.vectorstores import VectorStore
from langchain_core.documents import Document
from typing import List, Any, Optional, Dict

# Simple vector store class that inherits from LangChain's VectorStore
class SimpleVectorStore(VectorStore):
    def __init__(self, embedding_function):
        super().__init__()
        self.embedding_function = embedding_function
        self.documents = []
        self._embeddings = []
    
    def add_texts(self, texts: List[str], embeddings: Optional[List[List[float]]] = None, metadatas: Optional[List[Dict[str, Any]]] = None, **kwargs: Any) -> List[str]:
        if embeddings is None:
            embeddings = [self.embedding_function.embed_query(text) for text in texts]
        
        if metadatas is None:
            metadatas = [{} for _ in texts]
        
        ids = []
        for text, embedding, metadata in zip(texts, embeddings, metadatas):
            self.documents.append(text)
            self._embeddings.append(embedding)
            ids.append(str(len(self.documents) - 1))
        
        return ids
    
    def similarity_search(self, query: str, k: int = 4, **kwargs: Any) -> List[Document]:
        query_embedding = self.embedding_function.embed_query(query)
        
        # Simple cosine similarity search
        similarities = []
        for i, doc_embedding in enumerate(self._embeddings):
            # Calculate cosine similarity
            dot_product = sum(a * b for a, b in zip(query_embedding, doc_embedding))
            norm_a = sum(a * a for a in query_embedding) ** 0.5
            norm_b = sum(b * b for b in doc_embedding) ** 0.5
            
            if norm_a > 0 and norm_b > 0:
                similarity = dot_product / (norm_a * norm_b)
            else:
                similarity = 0
            
            similarities.append((similarity, i))
        
        # Sort by similarity and return top k
        similarities.sort(reverse=True)
        results = []
        for similarity, idx in similarities[:k]:
            doc = Document(page_content=self.documents[idx], metadata={})
            results.append(doc)
        
        return results
    
    def similarity_search_with_score(self, query: str, k: int = 4, **kwargs: Any) -> List[tuple[Document, float]]:
        query_embedding = self.embedding_function.embed_query(query)
        
        # Simple cosine similarity search
        similarities = []
        for i, doc_embedding in enumerate(self._embeddings):
            # Calculate cosine similarity
            dot_product = sum(a * b for a, b in zip(query_embedding, doc_embedding))
            norm_a = sum(a * a for a in query_embedding) ** 0.5
            norm_b = sum(b * b for b in doc_embedding) ** 0.5
            
            if norm_a > 0 and norm_b > 0:
                similarity = dot_product / (norm_a * norm_b)
            else:
                similarity = 0
            
            similarities.append((similarity, i))
        
        # Sort by similarity and return top k
        similarities.sort(reverse=True)
        results = []
        for similarity, idx in similarities[:k]:
            doc = Document(page_content=self.documents[idx], metadata={})
            results.append((doc, similarity))
        
        return results
    
    def save_local(self, path: str) -> None:
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "documents.pkl"), "wb") as f:
            pickle.dump(self.documents, f)
        with open(os.path.join(path, "embeddings.pkl"), "wb") as f:
            pickle.dump(self._embeddings, f)
    
    @classmethod
    def load_local(cls, path: str, embedding_function) -> "SimpleVectorStore":
        store = cls(embedding_function)
        with open(os.path.join(path, "documents.pkl"), "rb") as f:
            store.documents = pickle.load(f)
        with open(os.path.join(path, "embeddings.pkl"), "rb") as f:
            store._embeddings = pickle.load(f)
        return store
    
    @classmethod
    def from_texts(cls, texts: List[str], embedding: Any, metadatas: Optional[List[Dict[str, Any]]] = None, **kwargs: Any) -> "SimpleVectorStore":
        """Create a SimpleVectorStore from a list of texts."""
        store = cls(embedding)
        store.add_texts(texts, metadatas=metadatas)
        return store
    
    @property
    def embeddings(self) -> Any:
        return self._embeddings
    
    @embeddings.setter
    def embeddings(self, value: Any) -> None:
        self._embeddings = value
