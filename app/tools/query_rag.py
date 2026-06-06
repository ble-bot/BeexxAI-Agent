import logging
from pathlib import Path
from langchain.tools import tool
from langchain_chroma import Chroma
from langchain_huggingface import HuggingFaceEmbeddings
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).parent.parent.resolve()
BASE_CHROMA = BASE_DIR / "db_chroma"

class QueryInput(BaseModel):
    query: str = Field(..., description="Consulta para buscar en la base de conocimiento.")

@tool("search_db", args_schema=QueryInput)
def search_db(query: str) -> str:
    """
    Busca información relevante dentro de los documentos (PDFs) indexados en el sistema mediante RAG.
    """
    logger.info(f"Iniciando búsqueda RAG para: {query[:50]}...")

    if not BASE_CHROMA.exists():
        logger.error(f"Base de datos Chroma no encontrada en {BASE_CHROMA}")
        return "Error: La base de conocimiento local no está disponible. Contacte al administrador."

    try:
        # Se recomienda cargar el modelo una sola vez en producción, pero aquí mantenemos la estructura
        embedding = HuggingFaceEmbeddings(
            model_name="sentence-transformers/all-MiniLM-L6-v2",
            cache_folder=str(BASE_DIR / "utils" / "embeddings_cache")
        )

        store_vector = Chroma(
            persist_directory=str(BASE_CHROMA), 
            embedding_function=embedding
        )

        results = store_vector.similarity_search(query, k=4)

        if not results:
            logger.warning(f"No se encontraron resultados para: {query}")
            return "No se encontró información específica en los documentos locales para responder a esta pregunta."

        context_completed = "\n\n".join([doc.page_content for doc in results])
        return context_completed

    except Exception as e:
        logger.error(f"Error crítico durante la búsqueda RAG: {str(e)}")
        return "Error interno al consultar la base de conocimiento."
