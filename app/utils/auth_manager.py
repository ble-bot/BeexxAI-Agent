import os
import jwt
from datetime import datetime, timedelta
from typing import Optional
from passlib.context import CryptContext
from fastapi import Request, HTTPException, status, WebSocket
from starlette.requests import HTTPConnection
from utils.memory_manager import chat_memory
import sqlite3
import secrets

# Configuración de Seguridad
SECRET_KEY = os.getenv("SECRET_KEY", "beexx_ai_stable_key_32_bytes_long")
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24 * 7 # 1 Semana

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

class AuthManager:
    def get_password_hash(self, password):
        return pwd_context.hash(password[:72])

    def verify_password(self, plain_password, hashed_password):
        return pwd_context.verify(plain_password[:72], hashed_password)

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None):
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
        return encoded_jwt

    def get_user_by_email(self, email: str):
        try:
            with chat_memory._get_connection() as conn:
                cursor = conn.execute("SELECT * FROM users WHERE email = ?", (email,))
                row = cursor.fetchone()
                if row:
                    return {
                        "id": row[0],
                        "email": row[1],
                        "hashed_password": row[2],
                        "user_id": row[3],
                        "role": row[4]
                    }
        except Exception as e:
            print(f"Error fetching user: {e}")
        return None

    def create_user(self, email: str, password: str, role: str = "user"):
        hashed_password = self.get_password_hash(password)
        user_id = "USER_" + secrets.token_hex(8).upper()
        try:
            with chat_memory._get_connection() as conn:
                conn.execute(
                    "INSERT INTO users (email, hashed_password, user_id, role) VALUES (?, ?, ?, ?)",
                    (email, hashed_password, user_id, role)
                )
                conn.commit()
            return user_id
        except sqlite3.IntegrityError:
            return None

    async def get_current_user(self, connection: HTTPConnection):
        token = connection.cookies.get("beexx_access_token")
        if not token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="No autenticado",
            )
        try:
            payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
            email: str = payload.get("sub")
            if email is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token inválido")
            
            user = self.get_user_by_email(email)
            if user is None:
                raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
            return user
        except jwt.PyJWTError:
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sesión expirada")

    async def check_admin(self, connection: HTTPConnection):
        user = await self.get_current_user(connection)
        if user["role"] != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acceso restringido a administradores"
            )
        return user

auth_manager = AuthManager()
