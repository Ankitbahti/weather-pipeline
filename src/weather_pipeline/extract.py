"""Extract hourly weather from Open-Meteo for the configured cities."""
from pathlib import Path

import requests
import yaml

API_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARS = ["temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m"]
CITIES_FILE = Path(__file__).resolve().parents[2] / "config" / "cities.yaml"


def load_cities(path: Path = CITIES_FILE) -> list[dict]:
    with path.open() as f:
        return yaml.safe_load(f)["cities"]


def fetch_city(city: dict) -> dict:
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "hourly": ",".join(HOURLY_VARS),
        "timezone": "Asia/Kolkata",
        "past_days": 1,
        "forecast_days": 1,
    }
    response = requests.get(API_URL, params=params, timeout=30)
    response.raise_for_status()  # turn HTTP errors into exceptions
    return response.json()


def main() -> None:
    for city in load_cities():
        data = fetch_city(city)
        hours = len(data["hourly"]["time"])
        first_temp = data["hourly"]["temperature_2m"][0]
        print(f"{city['name']}: {hours} hourly rows, first temperature {first_temp} °C")


if __name__ == "__main__":
    main()