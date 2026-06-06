from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from utils.auth_manager import auth_manager
from pathlib import Path

router_pages = APIRouter()

BASE_DIR = Path(__file__).resolve().parent.parent
STATIC_DIR = BASE_DIR / "static"

def render_page(file_name: str):
    file_path = STATIC_DIR / file_name
    if not file_path.exists():
        return HTMLResponse(content="Page not found", status_code=404)
    with open(file_path, "r", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())

@router_pages.get("/", include_in_schema=False)
async def index(request: Request):
    """Raíz: Redirige según el estado de la sesión."""
    try:
        user = await auth_manager.get_current_user(request)
        if user["role"] == "admin":
            return RedirectResponse(url="/dashboard")
        return RedirectResponse(url="/chat")
    except:
        # Si no hay usuario o el token es inválido, vamos a login
        return RedirectResponse(url="/login")

@router_pages.get("/login", response_class=HTMLResponse)
async def login_page(request: Request):
    """Página de Login/Registro."""
    try:
        # Solo redirigimos fuera de login si el usuario YA es válido
        await auth_manager.get_current_user(request)
        return RedirectResponse(url="/")
    except:
        # Si falla (no hay token o es inválido), mostramos la página de login normal
        return render_page("login.html")

@router_pages.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request):
    """Página principal del Chat para usuarios."""
    try:
        await auth_manager.get_current_user(request)
        return render_page("index.html")
    except:
        return RedirectResponse(url="/login")

@router_pages.get("/dashboard", response_class=HTMLResponse)
async def admin_page(request: Request):
    """Página de Administración (Solo Admins)."""
    try:
        user = await auth_manager.get_current_user(request)
        if user["role"] != "admin":
            return RedirectResponse(url="/chat?error=not_admin")
        return render_page("admin.html")
    except HTTPException:
        return RedirectResponse(url="/login?error=session_expired")
    except Exception as e:
        return RedirectResponse(url="/login")
