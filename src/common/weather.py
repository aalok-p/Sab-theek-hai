"""Open-Meteo weather, no API key. Docs: https://open-meteo.com/en/docs"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"

_CITY_COORDS = {
    "belagavi": (15.8497, 74.4977),
    "belgaum": (15.8497, 74.4977),
    "bengaluru": (12.9716, 77.5946),
    "bangalore": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "new delhi": (28.6139, 77.2090),
    "pune": (18.5204, 73.8567),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "kolkata": (22.5726, 88.3639),
    "ahmedabad": (23.0225, 72.5714),
    "jaipur": (26.9124, 75.7873),
    "lucknow": (26.8467, 80.9462),
    "kanpur": (26.4499, 80.3319),
    "nagpur": (21.1458, 79.0882),
    "indore": (22.7196, 75.8577),
    "bhopal": (23.2599, 77.4126),
    "patna": (25.5941, 85.1376),
    "mysuru": (12.2958, 76.6394),
    "mysore": (12.2958, 76.6394),
    "hubballi": (15.3647, 75.1240),
    "mangaluru": (12.9141, 74.8560),
}


def geocode_city(city: str, timeout: int = 8) -> tuple[float, float] | None:
    name = " ".join(str(city or "").split())
    if not name:
        return None
    known = _CITY_COORDS.get(name.lower())
    if known:
        return known
    query = urllib.parse.urlencode({"name": name, "count": 1, "language": "en", "format": "json"})
    try:
        with urllib.request.urlopen(f"{GEOCODE_URL}?{query}", timeout=timeout) as response:
            payload = json.loads(response.read().decode())
    except Exception:
        return None
    results = payload.get("results") or []
    if not results:
        return None
    first = results[0]
    try:
        return float(first["latitude"]), float(first["longitude"])
    except (KeyError, TypeError, ValueError):
        return None

_FOG_CODES = {45, 48}
_RAIN_CODES = {51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 80, 81, 82}
_SNOW_CODES = {71, 73, 75, 77, 85, 86}


def get_weather(lat: float, lon: float, timeout: int = 8) -> dict:
    """Return {temp_c, temp_min_c, summary, fog, rain} for the parent's city."""
    query = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_min,weather_code",
            "timezone": "Asia/Kolkata",
            "forecast_days": 1,
        }
    )
    with urllib.request.urlopen(f"{FORECAST_URL}?{query}", timeout=timeout) as response:
        payload = json.loads(response.read().decode())

    current = payload.get("current") or {}
    daily = payload.get("daily") or {}
    code = int(current.get("weather_code") or (daily.get("weather_code") or [0])[0] or 0)
    temp = current.get("temperature_2m")
    temp_min = (daily.get("temperature_2m_min") or [None])[0]

    fog = code in _FOG_CODES
    rain = code in _RAIN_CODES or code in _SNOW_CODES

    if fog:
        summary = "cold, fog"
    elif rain:
        summary = "rain"
    elif temp is not None and float(temp) < 12:
        summary = "cold"
    else:
        summary = "clear"

    return {
        "temp_c": round(float(temp), 1) if temp is not None else None,
        "temp_min_c": round(float(temp_min), 1) if temp_min is not None else None,
        "summary": summary,
        "fog": fog,
        "rain": rain,
    }


def weather_phrase(weather: dict | None) -> str:
    if not isinstance(weather, dict) or not weather:
        return ""
    parts: list[str] = []
    temp = weather.get("temp_c")
    cold = weather.get("summary") == "cold" or (
        temp is not None and float(temp) < 12
    )
    if cold:
        parts.append("cold")
    if weather.get("fog"):
        parts.append("foggy")
    if weather.get("rain"):
        parts.append("rainy")
    if not parts:
        return ""
    if len(parts) == 1:
        joined = parts[0]
    else:
        joined = ", ".join(parts[:-1]) + " and " + parts[-1]
    return joined + " morning"


def summary_with_weather(summary: str, weather: dict | None) -> str:
    clause = weather_phrase(weather)
    base = (summary or "").strip().rstrip(".")
    if not clause:
        return base + "." if base else ""
    if clause.lower() in base.lower():
        return base + "." if base else ""
    if not base:
        text = clause[0].upper() + clause[1:] + "."
        return text
    suffix = f"; {clause}."
    room = 120 - len(suffix)
    base = base[:room].rstrip(" ,;")
    text = base + suffix
    return text[0].upper() + text[1:]
