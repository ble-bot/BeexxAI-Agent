# BeexxAI — Enterprise AI Orchestration Platform

**BeexxAI** es una plataforma de orquestación de inteligencia artificial de nivel empresarial. Combina **FastAPI**, **LangChain**, **RAG** sobre documentos ENS (Esquema Nacional de Seguridad), **agentes climáticos vía MCP**, **WebSockets** en tiempo real para monitorización administrativa, **Streaming Server-Sent Events (SSE)** para el chat, y un **clasificador de intenciones híbrido** que minimiza el consumo de tokens. El frontend es una SPA vanilla (HTML/CSS/JS) con diseño glassmorphism cyberpunk y soporte responsive.

---

## Arquitectura General

```
cliente (Browser/SPA)
  │  HTTP / SSE / WebSocket
  ▼
FastAPI (Uvicorn)
  │
  ├── Router Pages       → /, /login, /chat, /dashboard
  ├── Router Auth        → /auth/login, /auth/register, /auth/logout, /auth/me
  ├── Router Chat        → /ai/chat, /ai/stream (SSE), /ai/upload, /ai/history
  ├── Router Dashboard   → /admin/api/stats, /admin/ws/dashboard
  │
  ├── Orquestador (agents/agent_orchestrating.py)
  │     ├── Classifier (utils/intent_classifier.py)
  │     ├── Sub-Agente RAG (agents/sub_agent_rag.py)
  │     ├── Sub-Agente Clima (agents/sub_agent_climate.py)
  │     └── Tools: calculator, time_tool, search_db
  │
  ├── RAG Pipeline
  │     ├── ChromaDB (vector store persistente)
  │     ├── HuggingFace Embeddings (all-MiniLM-L6-v2)
  │     └── Document Loaders (PyPDF, Text)
  │
  ├── MCP Server (mcp/climate_server/get_climate.py)
  ├── SQLite (usuarios, historial de chat, analíticas)
  └── LLM Factory (utils/llm_factory.py) → OpenRouter / OpenAI compatible
```

---

## Componentes del Proyecto

### 1. Servidor Web — `main.py`

- **FastAPI** con ciclo de vida `lifespan` que crea el administrador por defecto al arrancar.
- Middleware CORS abierto `allow_origins=["*"]`.
- Archivos estáticos servidos en `/assets` desde `static/`.
- Cuatro grupos de rutas:
  1. **Pages** (`/`, `/login`, `/chat`, `/dashboard`) — renderiza HTML plano, con redirecciones según autenticación y rol.
  2. **Auth** (`/auth/*`) — registro, login (JWT en cookie httponly), logout, consulta de perfil.
  3. **Chat AI** (`/ai/*`) — protegido por JWT; endpoints síncrono (`/chat`), streaming SSE (`/stream`), subida de documentos (`/upload`), historial (`/history`).
  4. **Dashboard Admin** (`/admin/*`) — solo administradores; estadísticas históricas y WebSocket en tiempo real.
- Usuario administrador por defecto: `admin@gmail.com` / `admin1234`.

### 2. Frontend — `static/`

| Archivo | Descripción |
|---|---|
| `login.html` | Página de login y registro. Diseño cyberpunk con glassmorphism, animaciones CSS. Validación de email @gmail.com tanto en cliente como en servidor. |
| `index.html` | Interfaz principal del chat. Sidebar con historial de sesiones persistente, área de mensajes con renderizado Markdown (`marked.js`), subida de archivos, auto-resize de textarea, responsive design (sidebar colapsable en móviles). |
| `admin.html` | Dashboard administrativo con dos vistas: **System Monitor** (feed en vivo vía WebSocket, métricas de latencia/tokens/costo) y **Performance Analytics** (gráficos de barras de tokens y costos acumulados en 7 días). Gráficos en CSS puro, sin librerías externas. Reconexión automática de WebSocket. |
| `app.js` | Lógica completa del frontend: autenticación, carga de historial, streaming SSE con `ReadableStream`, subida de documentos con feedback visual, gestión de sesiones, auto-refresh del historial tras cada mensaje. |
| `global.css` | Variables CSS (tema oscuro cyberpunk), clases reutilizables (`.glass-panel`, `.btn-primary`, `.btn-secondary`, `.badge`), sidebar, scrollbar personalizado. |
| `styles.css` | Estilos específicos del chat (mensajes, input, animaciones, responsive breakpoints). |

**Flujo de streaming**: El frontend consume `POST /ai/stream` con `response.body.getReader()` (streaming nativo del browser). Cada línea SSE `data: {"token":"..."}` se renderiza en vivo con `marked.parse()`. Soporta recuperación de errores y deshabilitación del botón de envío durante la transmisión.

### 3. Autenticación — `utils/auth_manager.py`

- **JWT** (PyJWT) con algoritmo HS256.
- Tokens con expiración de **7 días** (`ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7`).
- Cookies `httponly`, `samesite=lax`, `secure=False` (cambiar a `True` en producción con HTTPS).
- Hash de contraseñas con **bcrypt** via `passlib`. Truncamiento a 72 caracteres por seguridad.
- `SECRET_KEY` configurable via env; fallback a clave por defecto (solo para desarrollo).
- Dos dependencias FastAPI reutilizables:
  - `get_current_user(HTTPConnection)` — extrae y valida el token JWT de la cookie, retorna el usuario.
  - `check_admin(HTTPConnection)` — extiende `get_current_user` y verifica rol `admin`.
- Generación de `user_id` único con formato `USER_<hex_16>`.

### 4. Persistencia — `utils/memory_manager.py`

- **SQLite3** con tres tablas:

| Tabla | Columnas |
|---|---|
| `users` | `id`, `email` (UNIQUE), `hashed_password`, `user_id` (UNIQUE), `role`, `created_at` |
| `chat_history` | `id`, `user_id`, `session_id`, `message_data` (JSON), `timestamp` |
| `analytics` | `id`, `agent_name`, `latency`, `tokens`, `cost` (USD), `date` |

- Serialización de mensajes LangChain via `messages_to_dict` / `messages_from_dict`.
- **Estimación de costos**: $0.002 por cada 1000 tokens (promedio multiproveedor).
- **Métricas del dashboard** (`get_stats`): tokens/día, costo/día, uso por agente en los últimos N días.
- Índices en `(user_id, session_id)` y `date` para rendimiento en consultas.
- Método `clear_history` para borrado de sesiones.
- Método `add_analytics` para registrar métricas post-ejecución.
- **Singleton**: instancia global `chat_memory`.

### 5. Clasificador de Intenciones — `utils/intent_classifier.py`

Estrategia **híbrida de bajo costo** que evita llamadas innecesarias al LLM:

1. **Reglas heurísticas rápidas (costo cero)**:
   - `hola`, `buenos días`, `buenas tardes` → `GREETING`
   - `clima`, `tiempo`, `temperatura` → `CLIMATE`
   - `politica`, `ens`, `seguridad`, `norma` → `RAG`

2. **Fallback con LLM** (temperatura 0, `max_tokens=5`) para casos ambiguos → `GENERAL`.

Si la clasificación rápida acierta, se **ahorra completamente** el costo de la inferencia.

### 6. Fábrica de LLM — `utils/llm_factory.py`

- Lee variables de entorno desde `utils/.env`.
- Parámetros configurables: `OPENAI_API_KEY`, `BASE_URL`, `LLM_MODEL`.
- Retorna `ChatOpenAI` de LangChain, compatible con cualquier proveedor OpenAI-compatible (OpenRouter, OpenAI directo, Azure OpenAI, etc.).
- Lanza `ValueError` si falta la API Key.

### 7. Orquestador Central — `agents/agent_orchestrating.py`

El núcleo de todo el sistema de IA. Implementa dos modos de operación:

**`agent_orchestrating_stream(message, user_id)`** (generador asíncrono):
1. Recupera historial del usuario (últimos 10 mensajes).
2. Clasifica la intención.
3. **Atajos** (sin llamar al LLM principal):
   - `GREETING` + sin historial → Respuesta fija de bienvenida con presentación.
   - `RAG` → Consulta directa a ChromaDB + sub-agente RAG.
4. **Procesamiento normal con LLM**:
   - System prompt como "auditor experto y conversacional".
   - LLM con herramientas vinculadas (`bind_tools` con `parallel_tool_calls=True`).
   - Si el LLM invoca una herramienta, se ejecuta y se devuelve el resultado completo.
   - Si no, se genera **streaming real token por token** (`llm.astream`).
5. Cada paso: guarda en memoria, registra analíticas (latencia, tokens, costo estimado), y emite eventos vía `EventManager.broadcast` para el dashboard.
6. Manejo de excepciones con logging y yield de mensaje de error.

**`agent_orchestrating(message, user_id)`**: versión síncrona que consume el generador de stream. Mantenida para compatibilidad con tests y endpoints legacy.

**Tool Map**:

| Herramienta | Descripción |
|---|---|
| `search_db` | Búsqueda semántica en ChromaDB + Sub-agente RAG para respuesta experta ENS |
| `agent_climate` | Consulta meteorológica en tiempo real vía MCP (Open-Meteo) |
| `calculator` | Evaluación segura de expresiones matemáticas con `simpleeval` |
| `get_time_by_location` | Hora actual de cualquier ciudad del mundo (geopy + timezonefinder + pytz) |

### 8. Sub-Agente RAG — `agents/sub_agent_rag.py`

- Recibe fragmentos de contexto (desde ChromaDB) + pregunta del usuario.
- Prompt de sistema: "sub-agente auditor experto en ENS".
- **Temperatura ultrabaja (0.1)** para respuestas estrictamente literales, sin invención.
- Encadenamiento: `ChatPromptTemplate → LLM → StrOutputParser`.

### 9. Sub-Agente Clima — `agents/sub_agent_climate.py`

- Utiliza **MCP (MultiServerMCPClient)** de LangChain para conectarse a un servidor MCP local via `stdio`.
- El servidor MCP (`mcp/climate_server/get_climate.py`) es un `FastMCP` que:
  - Geolocaliza la ciudad con **Nominatim (OpenStreetMap)**.
  - Consulta **Open-Meteo API** (gratuita, sin API key) para temperatura y velocidad del viento.
- Crea un agente LangChain con `create_agent` y las herramientas MCP expuestas.
- Cierra la conexión MCP en el bloque `finally` con manejo seguro de `client is not None`.
- Errores envueltos en `ValueError`.

### 10. Pipeline RAG — `tools/`, `db_chroma/`

**Indexación** (`tools/create_rag.py`):
- Carga documentos PDF, TXT o MD desde `documents/`.
- División en chunks de **700 caracteres** con **150 de solapamiento** (`RecursiveCharacterTextSplitter`).
- Generación de embeddings con **`sentence-transformers/all-MiniLM-L6-v2`** (384 dimensiones).
- Almacenamiento en **ChromaDB** (directorio `db_chroma/`).
- Función `add_document(file_path)` para indexación incremental de documentos individuales.
- Función `create_rag()` para indexación masiva de todo el directorio.

**Consulta** (`tools/query_rag.py`):
- `search_db(query: str)` — herramienta LangChain con esquema Pydantic (`QueryInput`).
- Búsqueda de similitud coseno, **top-k=4**.
- Caché local de modelos en `utils/embeddings_cache`.
- Manejo de errores: ChromaDB no encontrada, resultados vacíos, excepciones internas.

### 11. Herramientas Auxiliares

| Herramienta | Descripción |
|---|---|
| `tools/calculator.py` | Evaluación segura con `simpleeval`. Soporta `sqrt`, `sin`, `cos`, `tan`, `pow`, `abs`, `log` y constantes matemáticas. |
| `tools/time_tool.py` | Geolocalización con `geopy` + `timezonefinder` + `pytz` para obtener la hora exacta de cualquier ubicación del mundo. |

### 12. Event Manager — `utils/event_manager.py`

Singleton que gestiona todas las conexiones WebSocket activas:

- `connect(websocket)` — acepta conexión y agrega a la lista.
- `disconnect(websocket)` — remueve conexión de la lista.
- `broadcast(data)` — envía JSON a todos los clientes conectados con limpieza automática de conexiones muertas (manejo de excepciones por socket).

### 13. Dashboard en Tiempo Real

- **Endpoint REST**: `GET /admin/api/stats` → retorna `tokens_by_day`, `cost_by_day`, `agent_usage` (últimos 7 días).
- **WebSocket**: `WS /admin/ws/dashboard` → recibe eventos `{"type": "log"}` con mensajes de agente, y eventos `{"type": "metrics"}` con latencia/tokens/agente.
- Interfaz con dos vistas intercambiables:
  - **System Monitor**: feed de eventos cronológicos, tarjetas de latencia/tokens/costo, gráfico de uso diario.
  - **Performance Analytics**: gráficos detallados de tokens y costos por día.
- Reconexión automática de WebSocket cada 5 segundos en caso de caída.
- Polling de respaldo cada 15 segundos para refrescar gráficos.

### 14. Utilidad de Verificación — `utils/check_key.py`

Script independiente para diagnosticar el estado de la API Key de OpenRouter:

- Lee `OPENAI_API_KEY` del archivo `.env`.
- Consulta el endpoint `https://openrouter.ai/api/v1/user/key` con autenticación Bearer.
- Muestra nombre de la clave, límite de créditos y créditos usados.
- Detecta claves rechazadas (401), errores de conexión y estados inesperados.

### 15. Servidor MCP de Clima — `mcp/climate_server/get_climate.py`

Servidor **MCP (Model Context Protocol)** independiente utilizando `FastMCP`:

- Expone una herramienta `get_climate(location: str)`.
- Geolocaliza con Nominatim (OpenStreetMap).
- Consulta Open-Meteo API para datos actuales (temperatura, velocidad del viento).
- Sin dependencia de API keys externas (Open-Meteo es gratuito y sin autenticación).

---

## Estructura del Proyecto

```
app/
├── main.py                        # Entry point FastAPI
├── requirements.txt               # Dependencias del proyecto
├── Dockerfile                     # Imagen Python 3.13-slim
├── docker-compose.yml             # Orquestación con volúmenes persistentes
├── README.md                      # Documentación del proyecto
│
├── agents/
│   ├── agent_orchestrating.py     # Orquestador principal (sync + stream)
│   ├── sub_agent_climate.py       # Agente meteorológico vía MCP
│   ├── sub_agent_rag.py           # Agente de respuesta basada en RAG
│   └── conversational.py          # (placeholder para futura implementación)
│
├── tools/
│   ├── create_rag.py              # Indexación de documentos en ChromaDB
│   ├── query_rag.py               # Búsqueda semántica en ChromaDB
│   ├── calculator.py              # Calculadora matemática segura
│   └── time_tool.py               # Hora mundial por geolocalización
│
├── mcp/
│   └── climate_server/
│       └── get_climate.py         # Servidor FastMCP para consulta climática
│
├── routers/
│   ├── chat_endpoint.py           # Endpoints de chat y subida de documentos
│   ├── dashboard.py               # Dashboard admin (REST + WebSocket)
│   ├── auth.py                    # Autenticación y registro de usuarios
│   └── pages.py                   # Renderizado de páginas HTML estáticas
│
├── utils/
│   ├── auth_manager.py            # JWT, bcrypt, dependencias FastAPI
│   ├── memory_manager.py          # SQLite, historial de chat, analíticas
│   ├── event_manager.py           # WebSocket broadcasting en tiempo real
│   ├── intent_classifier.py       # Clasificador híbrido (reglas + LLM)
│   ├── llm_factory.py             # Factoría de ChatOpenAI
│   ├── check_key.py               # Verificador de API Key OpenRouter
│   ├── .env                       # Variables de entorno (no versionado)
│   └── embeddings_cache/          # Caché local de modelos HuggingFace
│
├── static/
│   ├── login.html                 # Página de inicio de sesión/registro
│   ├── index.html                 # Interfaz principal del chat
│   ├── admin.html                 # Dashboard administrativo
│   ├── app.js                     # Lógica frontend (SPA con streaming SSE)
│   ├── global.css                 # Estilos globales y variables CSS
│   └── styles.css                 # Estilos adicionales del chat
│
├── documents/
│   └── PoliticaGestionENS_copia.pdf  # Documento de ejemplo para RAG
│
├── db_chroma/                     # Base de datos vectorial ChromaDB (persistente)
├── memory/
│   └── history.db                 # Base de datos SQLite (usuarios, chat, analíticas)
│
└── tests/
    └── test_backend.py            # Tests de integración y unidad (pytest)
```

---

## Despliegue

### Requisitos

- Python 3.13+
- pip

### Variables de Entorno

Crear `utils/.env` a partir de `.env.example`:

```env
OPENAI_API_KEY=sk-or-v1-...
BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=openai/gpt-3.5-turbo
HOST=0.0.0.0
PORT=8080
SECRET_KEY=genera_una_clave_aleatoria_aqui
HF_TOKEN=tu_token_hf_aqui
```

### Docker (recomendado)

```bash
docker-compose up --build
```

El servicio expone el puerto `8080` y monta volúmenes para `memory/` y `db_chroma/` con persistencia entre reinicios.

### Manual

```bash
pip install -r requirements.txt
python main.py
```

### Verificar API Key

```bash
python utils/check_key.py
```

---

## Testing

```bash
pip install pytest pytest-asyncio httpx
pytest tests/ -v
```

Cobertura actual (7 tests):

| Test | Descripción |
|---|---|
| `test_sqlite_persistence` | Escritura, lectura y tipo de mensajes LangChain en SQLite |
| `test_sqlite_order` | Orden cronológico correcto del historial |
| `test_intent_fast_rules` | Clasificación heurística (saludo, clima, RAG, desconocido) |
| `test_intent_llm_fallback` | Clasificación con LLM (usa regla rápida de saludo) |
| `test_api_root_redirect` | Redirección a `/login` sin sesión (307) |
| `test_api_chat_validation_unauthorized` | 401 sin cookie de autenticación |
| `test_api_chat_validation_authorized` | 422 con mensaje vacío y token válido |

---

## Flujo de una Pregunta (Ejemplo Completo)

1. **Usuario** escribe: *"¿Qué dice la política de ENS sobre disponibilidad?"*
2. **Frontend**: `POST /ai/stream` con `{"message": "..."}`.
3. **chat_endpoint.py**: extrae `user_id` del JWT en la cookie.
4. **Orquestador** (`agent_orchestrating_stream`):
   - Recupera historial de SQLite (últimos 10).
   - Clasifica intención → `RAG` (heurística: palabra "politica").
   - Atajo RAG: ejecuta `search_db({"query": "..."})`.
   - ChromaDB devuelve 4 fragmentos del PDF indexado.
   - Sub-agente RAG sintetiza respuesta estrictamente basada en los fragmentos.
5. **Streaming**: cada token se envía al frontend via SSE: `data: {"token": "..."}\n\n`.
6. **Frontend**: renderiza Markdown en vivo con `marked.js`.
7. **Post-ejecución**:
   - Mensajes persistidos en SQLite (humano + asistente).
   - Analítica registrada: latencia, tokens, costo estimado.
   - `EventManager.broadcast` envía métricas al dashboard admin.
8. **Dashboard**: logs y métricas se actualizan en tiempo real vía WebSocket.

---

## Stack Tecnológico

| Capa | Tecnología |
|---|---|
| Backend | Python 3.13, FastAPI 0.136, Uvicorn 0.47 |
| Frontend | HTML5, CSS3, JavaScript vanilla (SPA) |
| IA/LLM | LangChain 1.3, LangGraph 1.2, OpenRouter API |
| Vector DB | ChromaDB 1.5 (persistencia local) |
| Embeddings | sentence-transformers 5.5 (all-MiniLM-L6-v2) |
| MCP | langchain-mcp-adapters 0.2, FastMCP 1.27 |
| Base de datos | SQLite3 |
| Autenticación | JWT (PyJWT 2.13), bcrypt (passlib 1.7) |
| APIs externas | Open-Meteo (clima), Nominatim/OSM (geolocalización) |
| Contenedores | Docker, Docker Compose |
| Testing | pytest 9.0, pytest-asyncio, TestClient (FastAPI) |

---

## API Reference

### Autenticación

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/auth/register` | Registro de nuevo usuario (solo @gmail.com, min 8 caracteres) |
| POST | `/auth/login` | Inicio de sesión, setea cookie JWT httponly |
| POST | `/auth/logout` | Elimina la cookie de sesión |
| GET | `/auth/me` | Retorna email, rol y user_id del usuario autenticado |

### Chat

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/ai/chat` | Chat síncrono (retorna respuesta completa en JSON) |
| POST | `/ai/stream` | Chat con streaming SSE de tokens |
| POST | `/ai/upload` | Subir documento (PDF/TXT/MD) para indexación RAG. Solo admins. |
| GET | `/ai/history` | Lista todas las sesiones del usuario autenticado |
| GET | `/ai/history/{session_id}` | Mensajes de una sesión específica |

### Dashboard (Admin)

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/admin/api/stats` | Estadísticas agregadas de los últimos 7 días |
| WS | `/admin/ws/dashboard` | WebSocket para eventos en tiempo real (logs + métricas) |

### Páginas

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/` | Redirección según estado de sesión |
| GET | `/login` | Página de inicio de sesión |
| GET | `/chat` | Página principal del chat (requiere autenticación) |
| GET | `/dashboard` | Dashboard admin (requiere rol admin) |

---

## Seguridad

- Autenticación basada en cookies **httponly** (inaccesibles desde JavaScript).
- Contraseñas hasheadas con **bcrypt**.
- Tokens JWT con expiración de 7 días.
- Roles de usuario (`user` / `admin`) con protección de rutas a nivel de dependencias FastAPI.
- Evaluación de expresiones matemáticas segura (`simpleeval`), sin `eval()`.
- Validación de tipos de archivo en subida (extensión `.pdf`, `.txt`, `.md`).
- Versión del modelo de embeddings sin conexión a internet externa (cacheable localmente).
- CORS abierto solo recomendado para desarrollo.

---

## Contribución

1. Hacer fork del repositorio.
2. Crear rama feature (`git checkout -b feature/nueva-funcionalidad`).
3. Hacer commit de los cambios.
4. Hacer push a la rama.
5. Abrir un Pull Request.

---

## Licencia

Uso interno — BeexxAI Enterprise Solution v1.0.0
