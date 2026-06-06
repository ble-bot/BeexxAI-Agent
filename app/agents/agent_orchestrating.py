import asyncio
import time
import logging
from pathlib import Path

# Importación de herramientas y sub-agentes
from tools.query_rag import search_db
from tools.calculator import calculator
from tools.time_tool import get_time_by_location
from agents.sub_agent_climate import agent_climate
from agents.sub_agent_rag import run_sub_agent
from utils.event_manager import event_manager
from utils.llm_factory import get_llm
from utils.memory_manager import chat_memory
from utils.intent_classifier import intent_classifier
from langchain_core.messages import HumanMessage, AIMessage, SystemMessage

logger = logging.getLogger(__name__)

# 1. DEFINICIÓN DEL TOOL MAP
TOOL_MAP = {
    "search_db": lambda args, msg: run_sub_agent(
        user=msg, context_doc=search_db.invoke(args)
    ),
    "agent_climate": lambda args, msg: agent_climate.ainvoke(args),
    "calculator": lambda args, msg: calculator.invoke(args),
    "get_time_by_location": lambda args, msg: get_time_by_location.invoke(args),
}

async def agent_orchestrating(message: str, user_id: str = "default_user"):
    """
    Versión síncrona (no-stream) que consume el generador de stream.
    Mantenida para compatibilidad con tests y endpoints legacy.
    """
    full_response = ""
    async for token in agent_orchestrating_stream(message, user_id=user_id):
        if not token.startswith("⚠️"):
            full_response += token
    return full_response

async def agent_orchestrating_stream(message: str, user_id: str = "default_user"):
    """
    Versión con soporte para streaming (generador asíncrono).
    """
    start_time = time.time()
    logger.info(f"Stream: Procesando mensaje de {user_id}: '{message[:50]}...'")
    
    await event_manager.broadcast({
        "type": "log", "message": f"Orquestador (Stream) detectando intención...", "agent": "Orquestador"
    })

    try:
        history = chat_memory.get_history(user_id, limit=10)
        intent = await intent_classifier.classify_intent(message)
        
        # 1. ATAJOS (GREETING/RAG) - Se envuelven en el generador
        if intent == "GREETING" and len(history) == 0:
            resp = "¡Hola! Soy BeexxAI, tu auditor experto en ENS y asistente de clima. ¿En qué puedo ayudarte hoy?"
            # Guardamos en memoria
            chat_memory.add_message(user_id, HumanMessage(content=message))
            chat_memory.add_message(user_id, AIMessage(content=resp))
            
            latency = round(time.time() - start_time, 2)
            chat_memory.add_analytics("GREETING", latency, 0)
            await event_manager.broadcast({"type": "metrics", "latency": latency, "tokens": 0, "agent": "GREETING"})

            # Streaming del atajo
            for token in resp.split(" "):
                yield token + " "
                await asyncio.sleep(0.01) # Simular fluidez
            return

        if intent == "RAG":
            await event_manager.broadcast({"type": "log", "message": "Atajo RAG directo.", "agent": "Orquestador"})
            result = run_sub_agent(user=message, context_doc=search_db.invoke({"query": message}))
            chat_memory.add_message(user_id, HumanMessage(content=message))
            chat_memory.add_message(user_id, AIMessage(content=result))
            
            latency = round(time.time() - start_time, 2)
            tokens_est = len(result) // 4
            chat_memory.add_analytics("RAG_Shortcut", latency, tokens_est)
            await event_manager.broadcast({"type": "metrics", "latency": latency, "tokens": tokens_est, "agent": "RAG"})

            for token in result.split(" "):
                yield token + " "
                await asyncio.sleep(0.01)
            return

        # 2. PROCESAMIENTO CON LLM Y STREAMING
        system_prompt = SystemMessage(content=(
            "Eres BeexxAI, un asistente auditor experto y conversacional. "
            "Utiliza siempre el historial para personalizar tus respuestas. "
            "Si el usuario ya te dijo su nombre, úsalo. Sé conciso y profesional."
        ))
        prompt_full = [system_prompt] + history + [HumanMessage(content=message)]

        llm = get_llm(temperature=0.3)
        tools_sys = [search_db, agent_climate, calculator, get_time_by_location]
        llm_with_tools = llm.bind_tools(tools_sys, parallel_tool_calls=True) 

        # Primero invocamos para ver si hay tool_calls (astream no siempre es trivial con tools en todos los modelos)
        # Nota: Algunos modelos permiten stream de tools, pero por estabilidad en OpenRouter, verificamos primero.
        initial_response = await llm_with_tools.ainvoke(prompt_full)
        
        if initial_response.tool_calls:
            # Lógica de Herramientas (No es streaming de tokens, sino de resultado final)
            tool_call = initial_response.tool_calls[0] 
            name_tool = tool_call["name"]
            arguments = tool_call["args"]

            await event_manager.broadcast({"type": "log", "message": f"Ejecutando: {name_tool}", "agent": "Orquestador"})
            result = TOOL_MAP[name_tool](arguments, message)
            if asyncio.iscoroutine(result) or hasattr(result, "__await__"):
                result = await result
            
            # Guardar en memoria
            chat_memory.add_message(user_id, HumanMessage(content=message))
            chat_memory.add_message(user_id, AIMessage(content=result))
            
            latency = round(time.time() - start_time, 2)
            tokens_est = len(result) // 4
            chat_memory.add_analytics(name_tool, latency, tokens_est)
            await event_manager.broadcast({"type": "metrics", "latency": latency, "tokens": tokens_est, "agent": name_tool})

            # Streaming del resultado de la herramienta
            for token in result.split(" "):
                yield token + " "
                await asyncio.sleep(0.01)
        else:
            # Lógica Conversacional PURA -> STREAMING REAL
            full_content = ""
            async for chunk in llm.astream(prompt_full):
                if chunk.content:
                    full_content += chunk.content
                    yield chunk.content
            
            # Al terminar, guardamos en memoria
            chat_memory.add_message(user_id, HumanMessage(content=message))
            chat_memory.add_message(user_id, AIMessage(content=full_content))

            latency = round(time.time() - start_time, 2)
            tokens_est = len(full_content) // 4
            chat_memory.add_analytics("Conversacional", latency, tokens_est)
            await event_manager.broadcast({"type": "metrics", "latency": latency, "tokens": tokens_est, "agent": "Conversacional"})

    except Exception as e:
        logger.exception(f"Fallo en Stream: {str(e)}")
        yield f"⚠️ Error: {str(e)}"
