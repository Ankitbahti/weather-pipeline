import json

import polars as pl

from weather_pipeline.transform import SCHEMA, flatten, transform_partition

RECORD = {
    "source": "open_meteo",
    "city": "Delhi",
    "run_hour_utc": "2026-12-03T04:00:00+00:00",
    "extracted_at_utc": "2026-12-03T04:05:12.123456+00:00",
    "payload": {
        "timezone": "Asia/Kolkata",
        "hourly": {
            "time": ["2026-12-03T09:00", "2026-12-03T10:00"],
            "temperature_2m": [18.5, 20],
            "relative_humidity_2m": [60, 55],
            "precipitation": [0.0, None],
            "wind_speed_10m": [5.2, 6.1],
        },
    },
}


def test_flatten_returns_one_row_per_hour_with_schema():
    df = flatten(RECORD)
    assert df.height == 2
    assert df.schema == pl.Schema(SCHEMA)


def test_flatten_converts_ist_to_utc():
    df = flatten(RECORD)
    # 09:00 IST is 03:30 UTC
    assert df["observed_at_utc"][0].isoformat() == "2026-12-03T03:30:00+00:00"


def test_flatten_flags_forecast_hours():
    df = flatten(RECORD)
    # run hour is 04:00 UTC: 03:30 is past, 04:30 is forecast
    assert df["is_forecast"].to_list() == [False, True]


def test_transform_partition_is_idempotent(tmp_path):
    raw = tmp_path / "raw" / "dt=2026-12-03" / "hour=04"
    raw.mkdir(parents=True)
    (raw / "city=delhi.json").write_text(json.dumps(RECORD))
    curated = tmp_path / "curated"
    transform_partition(raw, curated)
    out = transform_partition(raw, curated)
    assert len(list(curated.rglob("*.parquet"))) == 1
    assert pl.read_parquet(out).height == 2
