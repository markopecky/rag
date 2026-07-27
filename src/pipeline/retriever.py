import os
from langchain_community.vectorstores import Chroma
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain.retrievers import ParentDocumentRetriever
from langchain.storage import InMemoryStore
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_core.documents import Document
from langchain_core.retrievers import BaseRetriever
from typing import List

class SimpleVectorStoreRetriever(BaseRetriever):
    """Wrapper pro SimpleVectorStore, který implementuje BaseRetriever rozhraní."""
    
    def __init__(self, vector_store):
        super().__init__()
        self._vector_store = vector_store
        
        # Přidáváme atributy, které LangChain očekává
        self.tags = []
        self.metadata = {}
    
    def get_relevant_documents(self, query: str) -> List[Document]:
        """Implementuje BaseRetriever rozhraní."""
        # Získáme relevantní dokumenty z vector store
        results = self._vector_store.similarity_search(query, k=4)
        
        # Konvertujeme na Document objekty, pokud nejsou
        documents = []
        for result in results:
            if hasattr(result, 'page_content'):
                documents.append(result)
            else:
                # Pokud je to string, vytvoříme Document
                from langchain_core.documents import Document
                documents.append(Document(page_content=str(result), metadata={}))
        
        return documents
    
    async def aget_relevant_documents(self, query: str) -> List[Document]:
        """Asynchronní verze pro BaseRetriever."""
        return self.get_relevant_documents(query)

def create_retriever(vector_store, chunk_size: int = 2000, chunk_overlap: int = 200, embeddings=None):
    """
    Vytváří retriever pro vyhledávání relevantních dokumentů.
    """
    if embeddings is None:
        embeddings = GoogleGenerativeAIEmbeddings(model="models/embedding-001")

    # Pro SimpleVectorStore použijeme náš wrapper
    if hasattr(vector_store, 'similarity_search'):
        # Vrátíme wrapper, který implementuje BaseRetriever rozhraní
        return SimpleVectorStoreRetriever(vector_store)
    else:
        # Fallback pro jiné typy vector store
        store = InMemoryStore()
        child_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap
        )
        
        retriever = ParentDocumentRetriever(
            vectorstore=vector_store,
            docstore=store,
            child_splitter=child_splitter
        )
        return retriever
