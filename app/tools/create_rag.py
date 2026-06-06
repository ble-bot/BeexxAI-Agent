import os
from pathlib import Path
from dotenv import load_dotenv

os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["HF_HUB_DISABLE_PROGRESS_BARS"] = "1"
os.environ["TOKENIZERS_PARALLELISM"] = "false"

BASE_DIR = Path(__file__).parent.parent.resolve()

load_dotenv(dotenv_path=BASE_DIR / "utils" / ".env")

from langchain_community.document_loaders import PyPDFDirectoryLoader, PyPDFLoader, TextLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain.tools import tool
from langchain_chroma import Chroma

path = BASE_DIR / "documents"
BASE_CHROMA = BASE_DIR / "db_chroma"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

def get_embeddings():
    return HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

def create_rag():
    if not path.is_dir():
        path.mkdir(parents=True, exist_ok=True)

    loaders = PyPDFDirectoryLoader(path)
    doc_load = loaders.load()

    if not doc_load:
        return f"No se encontraron ningun archivo PDF dentro de {path}"

    text_splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=150)
    fragments = text_splitter.split_documents(doc_load)
    
    Chroma.from_documents(
        documents=fragments,
        embedding=get_embeddings(),
        persist_directory=str(BASE_CHROMA),
    )

    return "La base de datos RAG ha sido creada con éxito."

def add_document(file_path: str):
    """Añade un documento individual (PDF o TXT) al índice RAG."""
    p = Path(file_path)
    if not p.exists():
        return f"Error: El archivo {file_path} no existe."

    if p.suffix.lower() == ".pdf":
        loader = PyPDFLoader(str(p))
    elif p.suffix.lower() in [".txt", ".md"]:
        loader = TextLoader(str(p), encoding="utf-8")
    else:
        return "Formato no soportado. Use PDF o TXT."

    doc_load = loader.load()
    text_splitter = RecursiveCharacterTextSplitter(chunk_size=700, chunk_overlap=150)
    fragments = text_splitter.split_documents(doc_load)

    db = Chroma(persist_directory=str(BASE_CHROMA), embedding_function=get_embeddings())
    db.add_documents(fragments)
    return f"Documento {p.name} indexado con éxito."

if __name__ == "__main__":
    create_rag()
