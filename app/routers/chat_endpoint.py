from fastapi import APIRouter, HTTPException, status, Depends, UploadFile, File
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from agents.agent_orchestrating import agent_orchestrating, agent_orchestrating_stream
from utils.auth_manager import auth_manager
from utils.memory_manager import chat_memory
from tools.create_rag import add_document
from pathlib import Path
import logging
import json
import shutil
from langchain_core.messages import messages_to_dict

# Configuración básica de logging
logger = logging.getLogger(__name__)

router_chat = APIRouter()

# Directorio de subidas
UPLOAD_DIR = Path("documents")
UPLOAD_DIR.mkdir(exist_ok=True)

class MessageInput(BaseModel):
    message: str = Field(..., min_length=1, description="Mensaje del usuario.")

@router_chat.post("/chat", status_code=status.HTTP_200_OK)
async def chat_message(data: MessageInput, current_user: dict = Depends(auth_manager.get_current_user)):
    """ Endpoint principal para interactuar con el orquestador de IA (Síncrono). """
    try:
        user_id = current_user["user_id"]
        response = await agent_orchestrating(data.message, user_id=user_id)
        return {"response": response}
    except Exception as e:
        logger.error(f"Error procesando mensaje: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Ocurrió un error interno al procesar tu solicitud."
        )

@router_chat.post("/stream")
async def chat_stream(data: MessageInput, current_user: dict = Depends(auth_manager.get_current_user)):
    """ Endpoint con Server-Sent Events (SSE) para streaming de tokens. """
    async def event_generator():
        try:
            user_id = current_user["user_id"]
            async for token in agent_orchestrating_stream(data.message, user_id=user_id):
                yield f"data: {json.dumps({'token': token})}\n\n"
        except Exception as e:
            logger.error(f"Error en stream generator: {e}")
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")

@router_chat.post("/upload")
async def upload_document(file: UploadFile = File(...), current_user: dict = Depends(auth_manager.check_admin)):
    """ Sube un documento e indexa automáticamente en RAG. Solo admins. """
    if not file.filename.lower().endswith(('.pdf', '.txt', '.md')):
        raise HTTPException(status_code=400, detail="Formato de archivo no soportado.")
    
    file_path = UPLOAD_DIR / file.filename
    try:
        with file_path.open("wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        result = add_document(str(file_path))
        return {"message": result, "filename": file.filename}
    except Exception as e:
        logger.error(f"Error subiendo archivo: {e}")
        raise HTTPException(status_code=500, detail=f"Error al procesar archivo: {str(e)}")

@router_chat.get("/history")
async def get_sessions(current_user: dict = Depends(auth_manager.get_current_user)):
    """ Lista todas las sesiones del usuario actual. """
    sessions = chat_memory.get_user_sessions(current_user["user_id"])
    return {"sessions": sessions}

@router_chat.get("/history/{session_id}")
async def get_session_messages(session_id: str, current_user: dict = Depends(auth_manager.get_current_user)):
    """ Recupera los mensajes de una sesión específica. """
    messages = chat_memory.get_history(current_user["user_id"], limit=50, session_id=session_id)
    return {"messages": messages_to_dict(messages)}
