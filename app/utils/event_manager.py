import asyncio
import json
from typing import List
from fastapi import WebSocket

class EventManager:
    """Gestiona las conexiones WebSocket y el envío de eventos en tiempo real."""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []

    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        print(f"📡 [EventManager] Nueva conexión WebSocket. Total: {len(self.active_connections)}")

    def disconnect(self, websocket: WebSocket):
        if websocket in self.active_connections:
            self.active_connections.remove(websocket)
            print(f"🔌 [EventManager] Conexión cerrada. Total: {len(self.active_connections)}")

    async def broadcast(self, data: dict):
        """Envía datos a todos los clientes conectados."""
        if not self.active_connections:
            return

        message = json.dumps(data)
        disconnected = []
        
        for connection in self.active_connections:
            try:
                await connection.send_text(message)
            except Exception as e:
                print(f"⚠️ [EventManager] Error enviando a un cliente: {e}")
                disconnected.append(connection)
        
        # Limpieza de conexiones muertas
        for conn in disconnected:
            self.disconnect(conn)

# Instancia única para ser usada en todo el proyecto
event_manager = EventManager()
