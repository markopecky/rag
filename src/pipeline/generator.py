from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.chains import RetrievalQA
from langchain.prompts import PromptTemplate

def create_generator(llm, retriever):
    """Nastaví RetrievalQA řetězec pro generování odpovědí."""
    # Vytvoření prompty pro QA chain
    prompt_template = """Použij následující kontext k zodpovězení otázky. Pokud odpověď není v kontextu, řekni to.

Kontext: {context}

Otázka: {question}

Odpověď v češtině:"""

    PROMPT = PromptTemplate(
        template=prompt_template,
        input_variables=["context", "question"]
    )

    qa_chain = RetrievalQA.from_chain_type(
        llm=llm,
        chain_type="stuff",
        retriever=retriever,
        return_source_documents=True,
        chain_type_kwargs={
            "prompt": PROMPT,
            "verbose": True
        }
    )
    return qa_chain
