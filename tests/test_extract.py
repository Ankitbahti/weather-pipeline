import json
from datetime import UTC, datetime

import requests

from weather_pipeline.extract import is_retryable, raw_path, save_raw

RUN_HOUR = datetime(2026, 12, 3, 4, tzinfo=UTC)
CITY = {"name": "Delhi", "lat": 28.61, "lon": 77.21}


def http_error(status: int) -> requests.HTTPError:
    response = requests.Response()
    response.status_code = status
    return requests.HTTPError(response=response)


def test_retries_rate_limits_server_errors_and_timeouts():
    assert is_retryable(http_error(429))
    assert is_retryable(http_error(503))
    assert is_retryable(requests.Timeout())


def test_does_not_retry_client_errors():
    assert not is_retryable(http_error(400))
    assert not is_retryable(ValueError("bad data"))


def test_raw_path_is_partitioned_by_date_and_hour(tmp_path):
    expected = (
        tmp_path / "source=open_meteo" / "dt=2026-12-03" / "hour=04" / "city=delhi.json"
    )
    assert raw_path(tmp_path, "Delhi", RUN_HOUR) == expected


def test_save_raw_is_idempotent(tmp_path):
    save_raw({"hourly": {"time": ["first"]}}, CITY, RUN_HOUR, base_dir=tmp_path)
    save_raw({"hourly": {"time": ["second"]}}, CITY, RUN_HOUR, base_dir=tmp_path)
    files = list(tmp_path.rglob("*.json"))
    assert len(files) == 1
    assert json.loads(files[0].read_text())["payload"]["hourly"]["time"] == ["second"]
