import os
import requests
from dotenv import load_dotenv
from pathlib import Path

# Forzar la carga exacta de tu archivo .env
BASE_DIR = Path(__file__).parent.parent.resolve()
load_dotenv(dotenv_path=BASE_DIR / "utils" / ".env")

def verificar_key_openrouter():
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    
    if not api_key:
        print("❌ Error: No se encontró la variable OPENROUTER_API_KEY en tu archivo .env")
        return

    print(f"🔍 Analizando clave que inicia en: {api_key[:12]}...")

    # Endpoint oficial de OpenRouter para consultar el estado de la Key
    url = "https://openrouter.ai/api/v1/user/key"
    headers = {
        "Authorization": f"Bearer {api_key}"
    }

    try:
        response = requests.get(url, headers=headers, timeout=10)
        
        if response.status_code == 200:
            data = response.json().get("data", {})
            print("\n✅ ¡La API Key está ACTIVA y disponible!")
            print(f"   • Nombre de la clave: {data.get('label', 'Sin nombre')}")
            print(f"   • Límite de créditos: ${data.get('limit', 'Ilimitado')}")
            print(f"   • Créditos usados: ${data.get('usage', '0.00')}")
        elif response.status_code == 401:
            print("\n❌ API Key RECHAZADA (401 - Unauthorized).")
            print("   Motivo: OpenRouter no reconoce esta clave. Está mal copiada, expiró o fue eliminada.")
            print(f"   Respuesta del servidor: {response.text}")
        else:
            print(f"\n⚠️ Estado inesperado del servidor: {response.status_code}")
            print(f"   Respuesta: {response.text}")

    except Exception as e:
        print(f"\n❌ Error de conexión al verificar la clave: {e}")

if __name__ == "__main__":
    verificar_key_openrouter()
