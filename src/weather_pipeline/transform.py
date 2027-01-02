"""Flatten raw Open-Meteo JSON into a typed hourly table and write Parquet."""

import json
import logging
from datetime import datetime
from pathlib import Path

import polars as pl

from weather_pipeline import extract
from weather_pipeline.extract import PROJECT_ROOT, SOURCE

logger = logging.getLogger(__name__)

RAW_DIR = PROJECT_ROOT / "data" / "raw" / f"source={SOURCE}"
CURATED_DIR = PROJECT_ROOT / "data" / "curated" / "weather_hourly"

# API name -> our name (units in the name, so nobody has to guess)
COLUMN_MAP = {
    "temperature_2m": "temperature_c",
    "relative_humidity_2m": "humidity_pct",
    "precipitation": "precipitation_mm",
    "wind_speed_10m": "wind_speed_kmh",
}

SCHEMA = {
    "city": pl.String,
    "observed_at_utc": pl.Datetime("us", "UTC"),
    "temperature_c": pl.Float64,
    "humidity_pct": pl.Float64,
    "precipitation_mm": pl.Float64,
    "wind_speed_kmh": pl.Float64,
    "is_forecast": pl.Boolean,
    "run_hour_utc": pl.Datetime("us", "UTC"),
    "extracted_at_utc": pl.Datetime("us", "UTC"),
}


def flatten(record: dict) -> pl.DataFrame:
    """Turn one raw record (parallel arrays) into one row per city-hour."""
    payload = record["payload"]
    hourly = payload["hourly"]
    df = pl.DataFrame(
        {
            "local_time": hourly["time"],
            **{new: hourly[old] for old, new in COLUMN_MAP.items()},
        }
    )
    df = df.with_columns(
        pl.lit(record["city"]).alias("city"),
        pl.col("local_time")
        .str.to_datetime("%Y-%m-%dT%H:%M")
        .dt.replace_time_zone(payload["timezone"])
        .dt.convert_time_zone("UTC")
        .alias("observed_at_utc"),
        pl.lit(record["run_hour_utc"])
        .str.to_datetime(time_zone="UTC")
        .alias("run_hour_utc"),
        pl.lit(record["extracted_at_utc"])
        .str.to_datetime(time_zone="UTC")
        .alias("extracted_at_utc"),
    )
    df = df.with_columns(
        (pl.col("observed_at_utc") > pl.col("run_hour_utc")).alias("is_forecast")
    )
    return df.select(list(SCHEMA)).cast(SCHEMA)


def transform_partition(raw_partition: Path, curated_dir: Path = CURATED_DIR) -> Path:
    """Read every city file in one dt/hour partition and write one Parquet file."""
    frames = [
        flatten(json.loads(p.read_text())) for p in sorted(raw_partition.glob("*.json"))
    ]
    df = pl.concat(frames)
    out = curated_dir / raw_partition.parent.name / raw_partition.name / "data.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    df.write_parquet(tmp)
    tmp.replace(out)  # same partition -> same file: re-runs overwrite, never duplicate
    logger.info("Wrote %d rows to %s", df.height, out)
    return out


def main(run_hour: datetime | None = None) -> None:
    """Transform one run hour's raw partition, or every partition if run_hour is None.

    run_hour must be timezone-aware; it is converted to UTC to match the raw layout.
    """
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    if run_hour is not None:
        if run_hour.tzinfo is None:
            raise ValueError("run_hour must be timezone-aware")
        partition = extract.raw_partition(RAW_DIR, run_hour)
        if not any(partition.glob("*.json")):
            raise SystemExit(f"No raw data found in {partition}.")
        transform_partition(partition, CURATED_DIR)
        return

    partitions = sorted(RAW_DIR.glob("dt=*/hour=*"))
    if not partitions:
        raise SystemExit(f"No raw data found under {RAW_DIR}. Run the extractor first.")
    for partition in partitions:
        transform_partition(partition, CURATED_DIR)


if __name__ == "__main__":
    main()
