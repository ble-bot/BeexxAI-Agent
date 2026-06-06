import pytest
import os
import sqlite3
from pathlib import Path
from utils.memory_manager import ChatHistoryRepository
from utils.intent_classifier import intent_classifier
from langchain_core.messages import HumanMessage, AIMessage

# --- FIXTURES ---

@pytest.fixture
def temp_db():
    """Crea una base de datos temporal para pruebas."""
    db_path = "memory/test_history.db"
    repo = ChatHistoryRepository(db_path=db_path)
    yield repo
    # Limpieza después de los tests
    if Path(db_path).exists():
        os.remove(db_path)

# --- TESTS DE MEMORIA (SQLite) ---

def test_sqlite_persistence(temp_db):
    user_id = "test_user"
    msg = HumanMessage(content="Hola test")
    
    temp_db.add_message(user_id, msg)
    history = temp_db.get_history(user_id, limit=1)
    
    assert len(history) == 1
    assert history[0].content == "Hola test"
    assert isinstance(history[0], HumanMessage)

def test_sqlite_order(temp_db):
    user_id = "test_order"
    temp_db.add_message(user_id, HumanMessage(content="Primero"))
    temp_db.add_message(user_id, HumanMessage(content="Segundo"))
    
    history = temp_db.get_history(user_id, limit=2)
    assert history[0].content == "Primero"
    assert history[1].content == "Segundo"

# --- TESTS DE INTENCIONES (Ahorro de Tokens) ---

@pytest.mark.asyncio
async def test_intent_fast_rules():
    # Test de reglas heurísticas (Costo 0)
    assert intent_classifier.classify_fast("Hola, ¿cómo estás?") == "GREETING"
    assert intent_classifier.classify_fast("¿Qué clima hace en Madrid?") == "CLIMATE"
    assert intent_classifier.classify_fast("Dime la política del ENS") == "RAG"
    assert intent_classifier.classify_fast("Algo aleatorio") is None

@pytest.mark.asyncio
async def test_intent_llm_fallback():
    # Nota: Este test no necesita mocker aquí porque "hola" entra por fast_rule
    intent = await intent_classifier.classify_intent("hola") 
    assert intent == "GREETING"

# --- TESTS DE API (Integration) ---
# Se requiere httpx y la app corriendo o el TestClient de FastAPI

from fastapi.testclient import TestClient
from main import app

client = TestClient(app)

def test_api_root_redirect():
    # El root redirige a /login si no hay sesión
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/login"

def test_api_chat_validation_unauthorized():
    # Sin cookie de sesión, debe dar 401
    response = client.post("/ai/chat", json={"message": "", "user_id": "test"})
    assert response.status_code == 401

def test_api_chat_validation_authorized():
    # Simulamos login para obtener el token
    # Primero nos aseguramos que el usuario existe (el lifespan lo crea, pero aquí forzamos o usamos el de defecto)
    from utils.auth_manager import auth_manager
    token = auth_manager.create_access_token(data={"sub": "admin@gmail.com"})
    
    # Enviamos la cookie
    client.cookies.set("beexx_access_token", token)
    
    # Test de validación de Pydantic (mensaje vacío)
    response = client.post("/ai/chat", json={"message": ""})
    assert response.status_code == 422 # Unprocessable Entity
