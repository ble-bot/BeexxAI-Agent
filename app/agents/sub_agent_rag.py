import logging
from utils.llm_factory import get_llm
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser

logger = logging.getLogger(__name__)

def run_sub_agent(user: str, context_doc: str) -> str:
    """
    Sub-agente experto que redacta la respuesta final basándose estrictamente en los fragmentos del RAG.
    """
    logger.info("Iniciando sub-agente RAG para generar respuesta final.")

    try:
        llm = get_llm(temperature=0.1)

        prompt = ChatPromptTemplate.from_messages([
            (
                "system",
                "Eres un sub-agente auditor experto en el Esquema Nacional de Seguridad (ENS) y análisis de documentos. "
                "Tu único objetivo es responder a la pregunta del usuario utilizando de forma estricta y literal la información "
                "extraída de los archivos locales. Si te preguntan por dimensiones de seguridad, asegúrate de buscar términos "
                "como disponibilidad, integridad, confidencialidad o trazabilidad. No inventes ni mezcles conceptos de procesos."
            ),
            (
                "human",
                "Información de contexto (PDFs):\n{contexto_documentos}\n\n"
                "Pregunta del usuario: {pregunta_usuario}\n\n"
                "Respuesta (SÉ EXTREMADAMENTE PRECISO, CONCISO Y RESPONDE EN ESPAÑOL):"
            ),
        ])

        chain = prompt | llm | StrOutputParser()

        response = chain.invoke({
            "contexto_documentos": context_doc,
            "pregunta_usuario": user
        })

        return response
    except Exception as e:
        logger.error(f"Error en sub_agent_rag: {str(e)}")
        raise e
