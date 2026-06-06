from fastapi import APIRouter, HTTPException, status, Response, Depends, Form
from pydantic import BaseModel, EmailStr
from utils.auth_manager import auth_manager, ACCESS_TOKEN_EXPIRE_MINUTES
from utils.memory_manager import chat_memory
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)
router_auth = APIRouter()

class UserLogin(BaseModel):
    email: EmailStr
    password: str

@router_auth.post("/register", status_code=status.HTTP_201_CREATED)
async def register(email: str = Form(...), password: str = Form(...)):
    """Registro de nuevo usuario."""
    # Validación básica (EmailStr ya hace parte del trabajo si usáramos BaseModel)
    if not email.endswith("@gmail.com"):
         # El usuario pidió validar Gmails específicamente
         raise HTTPException(status_code=400, detail="Solo se permiten correos @gmail.com")
    
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="La contraseña debe tener al menos 8 caracteres")

    # Si es el primer usuario, lo hacemos admin
    role = "user"
    with chat_memory._get_connection() as conn:
        cursor = conn.execute("SELECT COUNT(*) FROM users")
        if cursor.fetchone()[0] == 0:
            role = "admin"

    user_id = auth_manager.create_user(email, password, role)
    if not user_id:
        raise HTTPException(status_code=400, detail="El correo ya está registrado")
    
    return {"message": "Usuario registrado con éxito", "user_id": user_id}

@router_auth.post("/login")
async def login(response: Response, email: str = Form(...), password: str = Form(...)):
    """Inicio de sesión con cookies."""
    user = auth_manager.get_user_by_email(email)
    if not user or not auth_manager.verify_password(password, user["hashed_password"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales incorrectas",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = auth_manager.create_access_token(
        data={"sub": user["email"], "role": user["role"]}, 
        expires_delta=access_token_expires
    )
    
    # Seteamos la cookie segura
    response.set_cookie(
        key="beexx_access_token",
        value=access_token,
        httponly=True,
        max_age=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        expires=ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        samesite="lax",
        secure=False  # Cambiar a True en producción con HTTPS
    )
    
    return {"message": "Login exitoso", "role": user["role"], "user_id": user["user_id"]}

@router_auth.post("/logout")
async def logout(response: Response):
    response.delete_cookie("beexx_access_token")
    return {"message": "Sesión cerrada"}

@router_auth.get("/me")
async def get_me(user: dict = Depends(auth_manager.get_current_user)):
    return {"email": user["email"], "role": user["role"], "user_id": user["user_id"]}
