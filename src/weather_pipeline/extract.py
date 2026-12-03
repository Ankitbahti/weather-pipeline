"""Extract hourly weather from Open-Meteo and land raw JSON by date and hour."""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

import requests
import yaml
from tenacity import (
    before_sleep_log,
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
)

logger = logging.getLogger(__name__)

API_URL = "https://api.open-meteo.com/v1/forecast"
HOURLY_VARS = [
    "temperature_2m",
    "relative_humidity_2m",
    "precipitation",
    "wind_speed_10m",
]
SOURCE = "open_meteo"
PROJECT_ROOT = Path(__file__).resolve().parents[2]
CITIES_FILE = PROJECT_ROOT / "config" / "cities.yaml"
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def load_cities(path: Path = CITIES_FILE) -> list[dict]:
    with path.open() as f:
        return yaml.safe_load(f)["cities"]


def is_retryable(exc: BaseException) -> bool:
    """Retry network problems, rate limits (429) and server errors (5xx). Never retry other 4xx."""
    if isinstance(exc, (requests.ConnectionError, requests.Timeout)):
        return True
    if isinstance(exc, requests.HTTPError) and exc.response is not None:
        status = exc.response.status_code
        return status == 429 or status >= 500
    return False


@retry(
    retry=retry_if_exception(is_retryable),
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=1, min=2, max=30),
    before_sleep=before_sleep_log(logger, logging.WARNING),
    reraise=True,
)
def fetch_city(city: dict) -> dict:
    params = {
        "latitude": city["lat"],
        "longitude": city["lon"],
        "hourly": ",".join(HOURLY_VARS),
        "timezone": "Asia/Kolkata",
        "past_days": 1,
        "forecast_days": 1,
    }
    logger.info("Requesting %s", city["name"])
    response = requests.get(API_URL, params=params, timeout=30)
    response.raise_for_status()
    return response.json()


def raw_path(base_dir: Path, city_name: str, run_hour: datetime) -> Path:
    return (
        base_dir
        / f"source={SOURCE}"
        / f"dt={run_hour:%Y-%m-%d}"
        / f"hour={run_hour:%H}"
        / f"city={city_name.lower()}.json"
    )


def save_raw(
    payload: dict, city: dict, run_hour: datetime, base_dir: Path = RAW_DIR
) -> Path:
    path = raw_path(base_dir, city["name"], run_hour)
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "source": SOURCE,
        "city": city["name"],
        "run_hour_utc": run_hour.isoformat(),
        "extracted_at_utc": datetime.now(UTC).isoformat(),
        "payload": payload,
    }
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(record))
    tmp.replace(path)  # atomic rename: readers never see a half-written file
    return path


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    run_hour = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    failures = []
    for city in load_cities():
        try:
            payload = fetch_city(city)
        except Exception:
            logger.exception("Failed to extract %s", city["name"])
            failures.append(city["name"])
            continue
        path = save_raw(payload, city, run_hour)
        rows = len(payload["hourly"]["time"])
        logger.info("Saved %s (%d hourly rows) to %s", city["name"], rows, path)
    if failures:
        raise SystemExit(f"Extraction failed for: {', '.join(failures)}")


if __name__ == "__main__":
    main()
