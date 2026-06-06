import sqlite3
import json
import logging
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any
from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict

logger = logging.getLogger(__name__)

class ChatHistoryRepository:
    """
    Repositorio profesional para la gestión del historial de chat utilizando SQLite3.
    Implementa persistencia robusta, serialización de mensajes y gestión de sesiones.
    """
    
    def __init__(self, db_path: str = "memory/history.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(exist_ok=True)
        self._init_db()

    def _get_connection(self):
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        """Inicializa la estructura de tablas si no existen."""
        with self._get_connection() as conn:
            # Usuarios y Autenticación
            conn.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    user_id TEXT UNIQUE NOT NULL,
                    role TEXT DEFAULT 'user',
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Historial de chat
            conn.execute("""
                CREATE TABLE IF NOT EXISTS chat_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id TEXT NOT NULL,
                    session_id TEXT NOT NULL,
                    message_data TEXT NOT NULL,
                    timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            # Analíticas de rendimiento (con columna de costo añadida)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS analytics (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    agent_name TEXT NOT NULL,
                    latency REAL,
                    tokens INTEGER,
                    cost REAL DEFAULT 0,
                    date TEXT DEFAULT (date('now'))
                )
            """)
            
            # Verificación de migración (añadir columna cost si no existe)
            try:
                conn.execute("ALTER TABLE analytics ADD COLUMN cost REAL DEFAULT 0")
            except:
                pass # Ya existe

            conn.execute("CREATE INDEX IF NOT EXISTS idx_user_session ON chat_history (user_id, session_id)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_analytics_date ON analytics (date)")
            conn.commit()

    def add_analytics(self, agent_name: str, latency: float, tokens: int):
        """Registra métricas de ejecución para el dashboard histórico."""
        try:
            # Estimación de costo: $0.002 por 1000 tokens (promedio)
            cost = (tokens / 1000) * 0.002
            with self._get_connection() as conn:
                conn.execute(
                    "INSERT INTO analytics (agent_name, latency, tokens, cost) VALUES (?, ?, ?, ?)",
                    (agent_name, latency, tokens, cost)
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Error al guardar analíticas: {e}")

    def get_stats(self, days: int = 7) -> Dict[str, Any]:
        """Obtiene agregados para las gráficas del dashboard."""
        try:
            with self._get_connection() as conn:
                # Tokens por día
                cursor = conn.execute("""
                    SELECT date, SUM(tokens) as total_tokens, SUM(cost) as total_cost
                    FROM analytics 
                    WHERE date >= date('now', ?)
                    GROUP BY date ORDER BY date ASC
                """, (f"-{days} days",))
                rows = cursor.fetchall()
                tokens_by_day = {row[0]: row[1] for row in rows}
                cost_by_day = {row[0]: round(row[2], 4) for row in rows}

                # Uso por agente
                cursor = conn.execute("""
                    SELECT agent_name, COUNT(*) as count 
                    FROM analytics 
                    GROUP BY agent_name
                """)
                agent_usage = {row[0]: row[1] for row in cursor.fetchall()}

                return {
                    "tokens_by_day": tokens_by_day,
                    "cost_by_day": cost_by_day,
                    "agent_usage": agent_usage
                }
        except Exception as e:
            logger.error(f"Error al obtener estadísticas: {e}")
            return {"tokens_by_day": {}, "cost_by_day": {}, "agent_usage": {}}

    def add_message(self, user_id: str, message: BaseMessage, session_id: str = "default"):
        """Guarda un mensaje serializado en la base de datos."""
        try:
            # Convertimos el objeto BaseMessage a un diccionario serializable
            message_dict = messages_to_dict([message])[0]
            message_json = json.dumps(message_dict)

            with self._get_connection() as conn:
                conn.execute(
                    "INSERT INTO chat_history (user_id, session_id, message_data) VALUES (?, ?, ?)",
                    (user_id, session_id, message_json)
                )
                conn.commit()
        except Exception as e:
            logger.error(f"Error al persistir mensaje para {user_id}: {e}", exc_info=True)

    def get_user_sessions(self, user_id: str) -> List[Dict[str, Any]]:
        """Obtiene la lista de sesiones únicas y su último mensaje para un usuario."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute("""
                    SELECT session_id, MAX(timestamp) as last_activity
                    FROM chat_history 
                    WHERE user_id = ? 
                    GROUP BY session_id
                    ORDER BY last_activity DESC
                """, (user_id,))
                return [{"session_id": row[0], "last_activity": row[1]} for row in cursor.fetchall()]
        except Exception as e:
            logger.error(f"Error al obtener sesiones: {e}")
            return []

    def get_history(self, user_id: str, limit: int = 10, session_id: str = "default") -> List[BaseMessage]:
        """Recupera el historial de mensajes reconstruyendo los objetos LangChain."""
        try:
            with self._get_connection() as conn:
                cursor = conn.execute(
                    """
                    SELECT message_data FROM chat_history 
                    WHERE user_id = ? AND session_id = ? 
                    ORDER BY id DESC LIMIT ?
                    """,
                    (user_id, session_id, limit)
                )
                rows = cursor.fetchall()
                
                # Las filas vienen en orden DESC (nuevos primero), las invertimos para el LLM
                messages_dicts = [json.loads(row[0]) for row in reversed(rows)]
                return messages_from_dict(messages_dicts)
        except Exception as e:
            logger.error(f"Error al recuperar historial para {user_id}: {e}", exc_info=True)
            return []

    def clear_history(self, user_id: str, session_id: str = "default"):
        """Elimina el historial de un usuario/sesión."""
        with self._get_connection() as conn:
            conn.execute("DELETE FROM chat_history WHERE user_id = ? AND session_id = ?", (user_id, session_id))
            conn.commit()

    async def get_history_with_summary(self, user_id: str, limit: int = 10, session_id: str = "default") -> List[BaseMessage]:
        """
        Recupera el historial y, si es muy largo, propone un resumen (Lógica de memoria de largo plazo).
        """
        history = self.get_history(user_id, limit=limit, session_id=session_id)
        # Aquí se podría implementar la lógica de resumen si len(history) > threshold
        return history

# Instancia Singleton para el acceso global
chat_memory = ChatHistoryRepository()
