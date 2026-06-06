from datetime import datetime
import pytz
from geopy.geocoders import Nominatim
from timezonefinder import TimezoneFinder
from langchain.tools import tool

@tool
def get_time_by_location(location_name: str) -> str:
    """
    Obtiene la hora actual de un lugar específico mencionado en el chat.
    Utiliza geolocalización para determinar la zona horaria.
    """
    try:
        geolocator = Nominatim(user_agent="beexx_ai")
        location = geolocator.geocode(location_name)
        
        if not location:
            return f"No se pudo encontrar la ubicación: {location_name}"
            
        tf = TimezoneFinder()
        timezone_str = tf.timezone_at(lng=location.longitude, lat=location.latitude)
        
        if not timezone_str:
            return f"No se pudo determinar la zona horaria para: {location_name}"
            
        timezone = pytz.timezone(timezone_str)
        now = datetime.now(timezone)
        return f"La hora actual en {location_name} ({timezone_str}) es: {now.strftime('%H:%M:%S')} del {now.strftime('%d/%m/%Y')}"
    except Exception as e:
        return f"Error al obtener la hora: {str(e)}"
