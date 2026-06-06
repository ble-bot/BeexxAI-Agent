import requests
from geopy.geocoders import Nominatim
from mcp.server.fastmcp import FastMCP
mcp = FastMCP("ClimateMCP")


@mcp.tool()
def get_climate(location: str) -> str:
    """
    Utiliza esta herramienta cuando necesites saber el clima actual,
    la temperatura o el estado del tiempo de una ciudad o ubicación específica.
    Entrada: El nombre de una ciudad (ej. "Madrid", "Buenos Aires").
    """

    try:
        geolocator = Nominatim(user_agent="agent_climate_langchain.", timeout=10)

        geo_data = geolocator.geocode(location, language="es")

        if not geo_data:
            return f"No se puedo encontrar a {location}, por favor añade un pais."

        lat = geo_data.latitude
        lon = geo_data.longitude

        url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&current_weather=true"
        response = requests.get(url, timeout=10)

        if response.status_code == 200:
            data = response.json()
            current = data.get("current_weather", {})
            temp = current.get("temperature")
            windspeed = current.get("windspeed")

            return (
                f"El clima actual es {geo_data.address} es de {temp}°C"
                f"Con una velocidad del viento de {windspeed} k/h"
            )

        return f"No se pudo conectar al servicio meteorologico de {location}"

    except Exception as e:
        return f"Error al procesar el clima: {str(e)}"


if __name__ == "__main__":
    mcp.run()
