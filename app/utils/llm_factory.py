import os
import logging
from langchain_openai import ChatOpenAI
from dotenv import load_dotenv
from pathlib import Path

# Cargar variables de entorno
BASE_DIR = Path(__file__).parent.parent.resolve()
load_dotenv(dotenv_path=BASE_DIR / "utils" / ".env")

logger = logging.getLogger(__name__)

def get_llm(temperature: float = 0.3):
    """
    Factoría para obtener una instancia configurada del LLM.
    """
    api_key = os.getenv("OPENAI_API_KEY")
    base_url = os.getenv("BASE_URL")
    model = os.getenv("LLM_MODEL")

    if not api_key:
        logger.error("OPENAI_API_KEY no encontrada en el entorno.")
        raise ValueError("Configuración de IA incompleta: Falta API Key.")

    return ChatOpenAI(
        api_key=api_key,
        base_url=base_url,
        model=model,
        temperature=temperature,
    )
