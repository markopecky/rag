import os
from langchain_community.vectorstores import Chroma
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain.chains import RetrievalQA

# Načtení vektorové databáze
def load_vector_store():
    """Načte existující vektorovou databázi."""
    embeddings = OpenAIEmbeddings()
    vector_store = Chroma(
        persist_directory="./db",
        embedding_function=embeddings
    )
    return vector_store

# Nastavení RAG pipeline
def setup_rag_chain(vector_store):
    """Nastaví RetrievalQA řetězec pro dotazování."""
    llm = ChatOpenAI(model_name="gpt-4o")
    retriever = vector_store.as_retriever()
    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",  # Spojí relevantní části do jednoho kontextu
        retriever=retriever
    )
    return qa_chain

# Spuštění dotazu
def run_query(qa_chain, query):
    """Spustí dotaz a vrátí odpověď z LLM."""
    try:
        response = qa_chain.run(query)
        return response
    except Exception as e:
        return f"Došlo k chybě při zpracování dotazu: {e}"

if __name__ == "__main__":
    if not os.path.exists("./db"):
        print("Vektorová databáze nebyla nalezena. Nejprve spusťte 'ingest.py'.")
    else:
        vector_store = load_vector_store()
        qa_chain = setup_rag_chain(vector_store)

        print("Aplikace RAG je připravena. Pro ukončení napište 'konec'.")

        while True:
            user_query = input("Váš dotaz: ")
            if user_query.lower() == 'konec':
                break

            response = run_query(qa_chain, user_query)
            print("-" * 50)
            print(f"Odpověď: {response}")
            print("-" * 50)
