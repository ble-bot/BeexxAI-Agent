import uvicorn
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from routers.chat_endpoint import router_chat as router
from routers.dashboard import router_dashboard
from routers.auth import router_auth
from routers.pages import router_pages
from utils.auth_manager import auth_manager
from dotenv import load_dotenv
from pathlib import Path
import os

# Cargar variables de entorno al inicio
BASE_DIR = Path(__file__).resolve().parent
load_dotenv(dotenv_path=BASE_DIR / "utils" / ".env")

# Silenciar advertencias de HuggingFace y FileLock (comunes en ciertos filesystems)
os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
os.environ["FILELOCK_SOFT_LOCK"] = "true"
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Crear administrador por defecto si no existe
    if not auth_manager.get_user_by_email("admin@gmail.com"):
        auth_manager.create_user("admin@gmail.com", "admin1234", role="admin")
    yield

app = FastAPI(
    title="BeexxAI", 
    description="Enterprise AI Solution", 
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Servir archivos estáticos
app.mount("/assets", StaticFiles(directory="static"), name="static")

# 1. Rutas de Páginas (Frontend Clean URLs)
app.include_router(router_pages, tags=["VIEWS"])

# 2. Rutas de Autenticación
app.include_router(router_auth, prefix="/auth", tags=["AUTH"])

# 3. API de Chat (Protegida)
app.include_router(
    router, 
    prefix="/ai", 
    tags=["CHAT AI"],
    dependencies=[Depends(auth_manager.get_current_user)]
)

# 4. API de Dashboard (Admin Only)
app.include_router(
    router_dashboard, 
    prefix="/admin", 
    tags=["DASHBOARD ANALYTICS"],
    dependencies=[Depends(auth_manager.check_admin)]
)

if __name__ == "__main__":
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 8080))
    uvicorn.run("main:app", host=host, port=port, reload=True)
