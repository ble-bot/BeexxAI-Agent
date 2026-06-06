import logging
import re
from typing import Tuple, Optional
from utils.llm_factory import get_llm
from langchain_core.messages import SystemMessage, HumanMessage
from langchain_core.output_parsers import StrOutputParser

logger = logging.getLogger(__name__)

class IntentOrchestrator:
    """
    Clasificador de intención de bajo costo para ahorrar tokens.
    Intenta resolver la intención con reglas rápidas antes de usar el LLM.
    """
    
    @staticmethod
    def classify_fast(message: str) -> Optional[str]:
        """Reglas heurísticas para ahorrar llamadas al LLM."""
        msg = message.lower()
        if any(w in msg for w in ["hola", "buenos días", "buenas tardes"]): return "GREETING"
        if any(w in msg for w in ["clima", "tiempo", "temperatura"]): return "CLIMATE"
        if any(w in msg for w in ["politica", "ens", "seguridad", "norma"]): return "RAG"
        return None

    async def classify_intent(self, message: str) -> str:
        """Clasifica la intención usando un modelo pequeño o reglas."""
        fast_intent = self.classify_fast(message)
        if fast_intent:
            logger.info(f"Intención detectada por reglas: {fast_intent}")
            return fast_intent

        # Si no hay regla clara, usamos un LLM con temperatura 0 y muy pocos tokens
        try:
            llm = get_llm(temperature=0)
            prompt = [
                SystemMessage(content="Clasifica la intención del usuario en una sola palabra: CLIMATE, RAG, GREETING, o GENERAL."),
                HumanMessage(content=message)
            ]
            # Usamos max_tokens para ahorrar
            response = await llm.bind(max_tokens=5).ainvoke(prompt)
            intent = response.content.strip().upper()
            return intent if intent in ["CLIMATE", "RAG", "GREETING", "GENERAL"] else "GENERAL"
        except Exception as e:
            logger.error(f"Error clasificando intención: {e}")
            return "GENERAL"

intent_classifier = IntentOrchestrator()
