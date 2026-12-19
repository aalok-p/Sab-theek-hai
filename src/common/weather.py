"""Open-Meteo weather, no API key. Docs: https://open-meteo.com/en/docs"""

from __future__ import annotations

import json
import urllib.parse
import urllib.request

FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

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
