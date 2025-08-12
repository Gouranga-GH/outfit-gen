from __future__ import annotations

import requests
from typing import Optional, Tuple
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type

from app.models import WeatherInfo
from app.utils.logging import get_logger


logger = get_logger(__name__)


WMO_CODE_TO_DESC = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    56: "Light freezing drizzle",
    57: "Dense freezing drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Slight snow fall",
    73: "Moderate snow fall",
    75: "Heavy snow fall",
    77: "Snow grains",
    80: "Slight rain showers",
    81: "Moderate rain showers",
    82: "Violent rain showers",
    85: "Slight snow showers",
    86: "Heavy snow showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


class WeatherService:
    GEO_URL = "https://geocoding-api.open-meteo.com/v1/search"
    WEATHER_URL = "https://api.open-meteo.com/v1/forecast"

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type((requests.RequestException,)),
    )
    def resolve_city(self, city: str) -> Optional[Tuple[float, float, str]]:
        params = {"name": city, "count": 1, "language": "en", "format": "json"}
        response = requests.get(self.GEO_URL, params=params, timeout=8)
        response.raise_for_status()
        data = response.json()
        results = data.get("results") or []
        if not results:
            return None
        result = results[0]
        lat = float(result["latitude"])  # type: ignore[index]
        lon = float(result["longitude"])  # type: ignore[index]
        name = f"{result.get('name', city)}, {result.get('country_code', '')}".strip().strip(',')
        return lat, lon, name

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=4),
        retry=retry_if_exception_type((requests.RequestException,)),
    )
    def get_current_weather(self, latitude: float, longitude: float) -> WeatherInfo:
        params = {
            "latitude": latitude,
            "longitude": longitude,
            "current": ",".join(
                [
                    "temperature_2m",
                    "apparent_temperature",
                    "precipitation",
                    "weather_code",
                    "wind_speed_10m",
                ]
            ),
            "temperature_unit": "celsius",
            "wind_speed_unit": "kmh",
            "precipitation_unit": "mm",
            "timezone": "auto",
        }
        response = requests.get(self.WEATHER_URL, params=params, timeout=8)
        response.raise_for_status()
        data = response.json()

        current = data.get("current", {})
        timezone = data.get("timezone")

        code = current.get("weather_code")
        description = WMO_CODE_TO_DESC.get(code, None)

        return WeatherInfo(
            latitude=latitude,
            longitude=longitude,
            timezone=timezone,
            temperature_c=current.get("temperature_2m"),
            apparent_temperature_c=current.get("apparent_temperature"),
            precipitation_mm=current.get("precipitation"),
            wind_speed_kmh=current.get("wind_speed_10m"),
            weather_code=code,
            weather_description=description,
        )

    @staticmethod
    def to_human_text(info: WeatherInfo) -> str:
        parts = []
        if info.weather_description:
            parts.append(info.weather_description)
        if info.temperature_c is not None:
            parts.append(f"Temp {info.temperature_c:.0f}°C")
        if info.apparent_temperature_c is not None:
            parts.append(f"Feels {info.apparent_temperature_c:.0f}°C")
        if info.precipitation_mm is not None:
            parts.append(f"Precip {info.precipitation_mm:.1f}mm")
        if info.wind_speed_kmh is not None:
            parts.append(f"Wind {info.wind_speed_kmh:.0f} km/h")
        return ", ".join(parts) if parts else "No current weather data"


