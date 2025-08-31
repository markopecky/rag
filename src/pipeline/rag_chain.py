import os
import nltk
import simplemma
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate
from langchain_core.messages import HumanMessage, SystemMessage

# Relativní import opraven
from .retriever import create_retriever
from .generator import create_generator
from src.config import CZECH_STOPWORDS_PATH


# Zajisti stažení tokenizeru 'punkt' pro NLTK
try:
    nltk.data.find('tokenizers/punkt')
except LookupError:
    nltk.download('punkt')

class RAGPipeline:
    def __init__(self, vector_store):
        self.vector_store = vector_store
        self.retriever = create_retriever(vector_store)
        self.llm = ChatGoogleGenerativeAI(model="gemini-1.5-flash", temperature=0.3)
        self.qa_chain = create_generator(self.llm, self.retriever)
        # Nastavení českých stop slov a lemmatizeru
        self.stop_words = self.load_stopwords()
        self.lemmatizer = simplemma

    def load_stopwords(self):
        """Načte stop slova ze souboru specifikovaného v configu."""
        try:
            with open(CZECH_STOPWORDS_PATH, 'r', encoding='utf-8') as f:
                return set(f.read().splitlines())
        except FileNotFoundError:
            print(f"Varování: Soubor se stop slovy nebyl nalezen v {CZECH_STOPWORDS_PATH}. Pokračuji bez stop slov.")
            return set()

    def preprocess_text(self, text: str) -> set:
        """
        Preprocesing češtiny pomocí NLTK a simplemma:
        - Tokenizace
        - Odstranění stop slov
        - Lemmatizace
        - Odstranění interpunkce
        """
        import string
        # Odstranění interpunkce
        text = text.translate(str.maketrans("", "", string.punctuation))
        # Tokenizace
        tokens = nltk.word_tokenize(text.lower(), language='czech')
        # Odstranění stop slov a lemmatizace
        return {self.lemmatizer.lemmatize(token, lang=('cs',)) for token in tokens if token not in self.stop_words and token.isalpha()}

    def run(self, query: str):
        return self.qa_chain.invoke(query)

    def run_with_fallback(self, query: str):
        docs = self.retriever.get_relevant_documents(query)
        print(f"Získáno dokumentů: {len(docs)}")
        for doc in docs:
            print(f"Obsah dokumentu: {doc.page_content if hasattr(doc, 'page_content') else str(doc)}")
        query_words = self.preprocess_text(query)
        print(f"Klíčová slova z dotazu: {query_words}")
        has_relevant_doc = False
        for doc in docs:
            doc_text = doc.page_content if hasattr(doc, 'page_content') else str(doc)
            doc_words = self.preprocess_text(doc_text)
            print(f"Klíčová slova z dokumentu: {doc_words}")
            if query_words & doc_words:
                has_relevant_doc = True
                print(f"Nalezena shoda klíčových slov: {query_words & doc_words}")
                break
        if has_relevant_doc:
            print("Používám RAG s kontextem dokumentů")
            return self.qa_chain.invoke(query)
        else:
            print("Používám čistý LLM bez kontextu")
            messages = [HumanMessage(content=query)]
            try:
                response = self.llm.invoke(messages)
                return {"result": response.content if hasattr(response, 'content') else str(response)}
            except Exception as e:
                print(f"Chyba při generování odpovědi: {e}")
                return {"result": "Omlouvám se, ale nemohu na tuto otázku odpovědět."}
        print(f"Načteno stop slov: {len(self.stop_words)}").lemmatize