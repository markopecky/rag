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
from src.synonyms import SYNONYM_DICT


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

    def _expand_query(self, query: str) -> str:
        """
        Rozšíří dotaz o synonyma a příbuzná slova ze slovníku.
        """
        words = self.preprocess_text(query)
        expanded_words = list(words)
        
        for word in words:
            if word in SYNONYM_DICT:
                # Přidání synonym do dotazu
                expanded_words.extend(SYNONYM_DICT[word])
        
        # Sestavení nového dotazu z unikátních slov
        return ' '.join(set(expanded_words))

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
        """
        Hlavní metoda RAG pipeline. Nejprve se pokusí najít relevantní dokumenty
        a použije je jako kontext. Pokud nejsou nalezeny žádné relevantní dokumenty,
        použije čistý LLM (bez kontextu).
        """
        # Fáze 1: Vyhledání relevantních dokumentů
        expanded_query = self._expand_query(query)
        print(f"Původní dotaz: {query}")
        print(f"Rozšířený dotaz: {expanded_query}")
        
        docs = self.retriever.get_relevant_documents(expanded_query)
        
        print(f"Získáno dokumentů: {len(docs)}")

        # Fáze 2: Rozhodnutí o použití RAG
        # Použijeme RAG, pokud byly nalezeny nějaké relevantní dokumenty.
        if docs:
            print("Nalezeny relevantní dokumenty, používám RAG s kontextem.")
            try:
                return self.qa_chain.invoke(query)
            except Exception as e:
                print(f"Chyba při generování odpovědi: {e}")
                return {"result": "Omlouváme se, došlo k chybě. Zkuste to prosím znovu."}
        else:
            print("Nebyly nalezeny žádné relevantní dokumenty, používám čistý LLM bez kontextu.")
            # Fáze 3: Fallback na čistý LLM
            messages = [HumanMessage(content=query)]
            try:
                response = self.llm.invoke(messages)
                return {"result": response.content if hasattr(response, 'content') else str(response)}
            except Exception as e:
                print(f"Chyba při generování odpovědi: {e}")
                return {"result": "Omlouváme se, došlo k chybě. Zkuste to prosím znovu."}
