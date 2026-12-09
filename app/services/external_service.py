import logging
import httpx
from aiocache import cached

logger = logging.getLogger(__name__)

CITY_COORDS = {
    "madrid": {"latitude": 40.4168, "longitude": -3.7038},
    "barcelona": {"latitude": 41.3874, "longitude": 2.1686},
    "valencia": {"latitude": 39.4699, "longitude": -0.3763},
    "sevilla": {"latitude": 37.3891, "longitude": -5.9845},
    "bilbao": {"latitude": 43.2630, "longitude": -2.9350}
}


@cached(ttl=600)
async def get_city_weather(ciudad):
    ciudad_key = ciudad.strip().lower()

    coords = CITY_COORDS.get(ciudad_key)
    if not coords:
        return {
            "weather": {
                "message": "No hay coordenadas configuradas para esta ciudad"
            }
        }

    url = "https://api.open-meteo.com/v1/forecast"
    params = {
        "latitude": coords["latitude"],
        "longitude": coords["longitude"],
        "current_weather": "true"
    }

    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()

            current_weather = data.get("current_weather", {})

            return {
                "weather": {
                    "temperature": current_weather.get("temperature"),
                    "windspeed": current_weather.get("windspeed"),
                    "weathercode": current_weather.get("weathercode"),
                    "time": current_weather.get("time")
                }
            }

    except httpx.RequestError as e:
        logger.error("Error de red al consultar Open-Meteo: %s", str(e))
        return {"weather": None}

    except httpx.HTTPStatusError as e:
        logger.error("Error HTTP al consultar Open-Meteo: %s", str(e))
        return {"weather": None}
    except (ValueError, TypeError, AttributeError):
        logger.warning("Respuesta meteorológica no válida")
        return {"weather": None}
