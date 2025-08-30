import os
import nltk
from snowballstemmer import stemmer
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import LLMChain
from langchain.prompts import PromptTemplate
from langchain_core.messages import HumanMessage, SystemMessage

# Relativní import opraven
from .retriever import create_retriever
from .generator import create_generator

# Zajisti stažení stopwords pro češtinu při prvním běhu
try:
    nltk.data.find('corpora/stopwords')
except LookupError:
    nltk.download('stopwords')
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
        # Nastavení českých stop slov a stemmeru
        from nltk.corpus import stopwords
        self.stop_words = set(stopwords.words('czech'))
        self.stemmer = stemmer('czech')

    def preprocess_text(self, text: str) -> set:
        """
        Preprocessing češtiny pomocí NLTK a snowballstemmer:
        - Tokenizace
        - Odstranění stop slov
        - Stemování
        - Odstranění interpunkce
        """
        import string
        # Odstranění interpunkce
        text = text.translate(str.maketrans("", "", string.punctuation))
        # Tokenizace
        tokens = nltk.word_tokenize(text.lower(), language='czech')
        # Odstranění stop slov a stemování
        return {self.stemmer.stemWord(token) for token in tokens if token not in self.stop_words and token.isalpha()}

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
