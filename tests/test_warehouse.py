from datetime import UTC, datetime

import duckdb
import polars as pl

from weather_pipeline.transform import SCHEMA
from weather_pipeline.warehouse import build

CITIES = [{"name": "Delhi", "lat": 28.61, "lon": 77.21}]
HOUR = datetime(2026, 12, 3, 9, 30, tzinfo=UTC)


def write_version(path, temperature, extracted_hour):
    run = datetime(2026, 12, 3, extracted_hour, tzinfo=UTC)
    df = pl.DataFrame(
        {
            "city": ["Delhi"],
            "observed_at_utc": [HOUR],
            "temperature_c": [temperature],
            "humidity_pct": [60.0],
            "precipitation_mm": [0.0],
            "wind_speed_kmh": [5.0],
            "is_forecast": [HOUR > run],
            "run_hour_utc": [run],
            "extracted_at_utc": [run],
        }
    ).cast(SCHEMA)
    path.mkdir(parents=True)
    df.write_parquet(path / "data.parquet")


def test_fact_keeps_latest_version_per_city_hour(tmp_path):
    write_version(
        tmp_path / "dt=2026-12-03" / "hour=04", temperature=24.1, extracted_hour=4
    )
    write_version(
        tmp_path / "dt=2026-12-03" / "hour=12", temperature=25.6, extracted_hour=12
    )
    con = duckdb.connect()
    build(con, curated_glob=str(tmp_path / "**" / "*.parquet"), cities=CITIES)

    assert con.execute("SELECT count(*) FROM weather_versions").fetchone()[0] == 2
    rows = con.execute(
        "SELECT city_id, temperature_c, is_forecast FROM fct_weather_hourly"
    ).fetchall()
    assert rows == [(1, 25.6, False)]
