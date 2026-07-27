import os
import time
import threading
from langchain_community.document_loaders import PyPDFLoader, TextLoader
from langchain_community.vectorstores import FAISS
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.embeddings import HuggingFaceEmbeddings
from dotenv import load_dotenv
from .config import VECTOR_DB_DIR, CHUNK_SIZE, CHUNK_OVERLAP, EMBEDDING_MODEL_NAME
from .vector_store import SimpleVectorStore

load_dotenv()

print("🔧 Inicializace ingest modulu...")
google_api_key = os.getenv("GOOGLE_API_KEY")
if not google_api_key:
    raise ValueError("❌ GOOGLE_API_KEY nebyl nalezen v proměnných prostředí.")
print("✅ Google API klíč načten")

def load_documents(directory):
    """
    Načte dokumenty ze zadaného adresáře.
    """
    print(f"📁 Načítám dokumenty z: {directory}")
    all_documents = []
    
    if not os.path.exists(directory):
        print(f"❌ Adresář {directory} neexistuje!")
        return all_documents
    
    for root, _, files in os.walk(directory):
        for file in files:
            file_path = os.path.join(root, file)
            print(f"📄 Zpracovávám soubor: {file}")
            
            try:
                if file.endswith(".pdf"):
                    loader = PyPDFLoader(file_path)
                    docs = loader.load()
                    print(f"   📊 PDF načten: {len(docs)} stránek")
                    all_documents.extend(docs)
                elif file.endswith(".txt"):
                    loader = TextLoader(file_path, encoding='utf-8')
                    docs = loader.load()
                    print(f"   📝 TXT načten: {len(docs)} dokumentů")
                    all_documents.extend(docs)
                else:
                    print(f"   ⚠️  Nepodporovaný formát: {file}")
            except Exception as e:
                print(f"   ❌ Chyba při načítání {file}: {e}")
    
    print(f"✅ Celkem načteno {len(all_documents)} dokumentů")
    return all_documents

def split_documents(documents):
    """
    Rozdělí dokumenty na menší části.
    """
    print(f"✂️  Rozděluji {len(documents)} dokumentů na chunky...")
    print(f"   📏 Velikost chunku: {CHUNK_SIZE}, překryv: {CHUNK_OVERLAP}")
    
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    
    start_time = time.time()
    chunks = text_splitter.split_documents(documents)
    end_time = time.time()
    
    print(f"✅ Vytvořeno {len(chunks)} chunků za {end_time - start_time:.2f}s")
    return chunks

def _embeddings():
    """
    Vytvoří embedding model.
    """
    print(f"🧠 Inicializuji lokální embedding model: {EMBEDDING_MODEL_NAME}...")
    try:
        emb = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL_NAME)
        print("✅ Lokální embedding model připraven")
        
        # Test the model with a simple embedding
        print("🧪 Testuji model...")
        test_text = "test"
        test_embedding = emb.embed_query(test_text)
        print(f"✅ Test úspěšný, embedding délka: {len(test_embedding)}")
        
        return emb
    except Exception as e:
        print(f"❌ Chyba při inicializaci lokálního embeddings: {e}")
        raise

def create_vector_store(documents):
    """
    Build or reopen SimpleVectorStore and return it.
    """
    print(f"🗄️  Vytvářím/otevírám SimpleVectorStore v: {VECTOR_DB_DIR}")
    
    # Vytvoření adresáře
    os.makedirs(VECTOR_DB_DIR, exist_ok=True)
    print(f"📁 Adresář {VECTOR_DB_DIR} připraven")
    
    # Inicializace embeddings
    emb = _embeddings()
    
    # Kontrola existence databáze
    db_path = os.path.join(VECTOR_DB_DIR, "simple_index")
    db_exists = os.path.exists(db_path)
    print(f"🔍 Existující DB nalezena: {db_exists}")
    
    if documents:
        print("🆕 Vytvářím novou SimpleVectorStore z dokumentů...")
        
        # Rozdělení dokumentů
        chunks = split_documents(documents)
        
        # Vytvoření vektorové databáze
        print("🚀 Generuji embeddings a ukládám do SimpleVectorStore...")
        print(f"   📊 Počet chunků k zpracování: {len(chunks)}")
        print(f"   🔑 Používám model: models/embedding-001")
        start_time = time.time()
        
        try:
            print("      🗄️  Vytvářím SimpleVectorStore...")
            
            # Generate embeddings first to avoid any issues
            print("      📝 Generuji embeddings pro všechny chunky...")
            embeddings_list = []
            for i, chunk in enumerate(chunks):
                print(f"         📄 Chunk {i+1}: '{chunk.page_content[:50]}...'")
                embedding = emb.embed_query(chunk.page_content)
                embeddings_list.append(embedding)
                print(f"         ✅ Chunk {i+1} embedding hotov, délka: {len(embedding)}")
            
            print("      🗄️  Vytvářím SimpleVectorStore index...")
            
            # Create our simple vector store
            vs = SimpleVectorStore(emb)
            vs.add_texts(
                texts=[chunk.page_content for chunk in chunks],
                embeddings=embeddings_list
            )
            
            print("      💾 Ukládám SimpleVectorStore databázi...")
            vs.save_local(db_path)
            print("      ✅ SimpleVectorStore databáze vytvořena a uložena")
            
            end_time = time.time()
            print(f"✅ Embeddings vygenerovány za {end_time - start_time:.2f}s")
            
            # Kontrola velikosti
            if os.path.exists(db_path):
                total_size = sum(os.path.getsize(os.path.join(db_path, f)) for f in os.listdir(db_path) if os.path.isfile(os.path.join(db_path, f)))
                print(f"📊 Velikost databáze: {total_size / (1024*1024):.2f} MB")
            
            return vs
                
        except Exception as e:
            print(f"❌ Chyba při vytváření SimpleVectorStore databáze: {e}")
            print(f"   🔍 Typ chyby: {type(e).__name__}")
            print(f"   📝 Detaily: {str(e)}")
            raise
            
    else:
        print("🔄 Otevírám existující SimpleVectorStore databázi...")
        
        try:
            vs = SimpleVectorStore.load_local(db_path, emb)
            print(f"✅ Existující SimpleVectorStore databáze načtena z '{db_path}'")
            
            # Kontrola dokumentů
            print(f"📊 Databáze obsahuje {len(vs.documents)} dokumentů")
            
            return vs
            
        except Exception as e:
            print(f"❌ Chyba při otevírání existující databáze: {e}")
            raise

def add_text_to_vector_store(vector_store, text: str, name: str = "Added Document"):
    """
    Přidá nový text do existující vektorové databáze.
    Text je automaticky rozdělen na chunks a zpracován.
    
    Args:
        vector_store: Instance SimpleVectorStore
        text: Textový obsah dokumentu k přidání
        name: Volitelný název dokumentu pro metadata
    """
    print(f"📝 Přidávám nový dokument: '{name}'")
    
    # Rozdělení textu na chunks
    text_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP
    )
    
    chunks = text_splitter.split_text(text)
    print(f"✂️  Text rozdělen na {len(chunks)} chunků")
    
    # Generování embeddings
    embeddings_list = []
    for i, chunk in enumerate(chunks):
        print(f"   📄 Zpracovávám chunk {i+1}/{len(chunks)}...")
        embedding = vector_store.embedding_function.embed_query(chunk)
        embeddings_list.append(embedding)
    
    # Přidání do vektorové databáze
    vector_store.add_texts(
        texts=chunks,
        embeddings=embeddings_list,
        metadatas=[{"source": name} for _ in chunks]
    )
    
    print(f"✅ Dokument '{name}' úspěšně přidán. Nyní databáze obsahuje {len(vector_store.documents)} dokumentů.")

if __name__ == "__main__":
    print("🚀 Spouštím ingest skript...")
    create_vector_store(load_documents("data/raw_documents"))
    print("🎉 Ingest dokončen!")