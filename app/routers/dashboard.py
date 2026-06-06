from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from utils.event_manager import event_manager
from utils.memory_manager import chat_memory

router_dashboard = APIRouter()

@router_dashboard.get("/api/stats")
async def get_dashboard_stats():
    """Retorna estadísticas históricas para el dashboard."""
    return chat_memory.get_stats(days=7)

@router_dashboard.websocket("/ws/dashboard")
async def websocket_endpoint(websocket: WebSocket):
    await event_manager.connect(websocket)
    try:
        while True:
            # Mantener la conexión abierta y escuchar posibles mensajes del cliente
            data = await websocket.receive_text()
            # Podríamos procesar comandos desde el dashboard aquí si fuera necesario
    except WebSocketDisconnect:
        event_manager.disconnect(websocket)
    except Exception as e:
        print(f"❌ [Dashboard Router] Error en WebSocket: {e}")
        event_manager.disconnect(websocket)
