"""Live dashboard: hourly weather for Indian cities, read straight from the S3 data lake."""

from datetime import UTC, datetime

import boto3
import duckdb
import pandas as pd
import streamlit as st

st.set_page_config(page_title="India Weather Monitor", page_icon="🌦️", layout="wide")

QUERY = """
WITH latest AS (
    SELECT city, observed_at_utc, temperature_c, humidity_pct, precipitation_mm,
           wind_speed_kmh, is_forecast, extracted_at_utc
    FROM read_parquet(?, hive_partitioning = true)
    QUALIFY ROW_NUMBER() OVER (
        PARTITION BY city, observed_at_utc ORDER BY extracted_at_utc DESC
    ) = 1
)
SELECT city,
       observed_at_utc AT TIME ZONE 'Asia/Kolkata' AS observed_at_ist,
       temperature_c, humidity_pct, precipitation_mm, wind_speed_kmh,
       is_forecast, extracted_at_utc
FROM latest
ORDER BY city, observed_at_utc
"""


def connect() -> duckdb.DuckDBPyConnection:
    """DuckDB with S3 access: Streamlit secrets in the cloud, your aws login locally."""
    if "aws" in st.secrets:
        session = boto3.Session(
            aws_access_key_id=st.secrets["aws"]["access_key_id"],
            aws_secret_access_key=st.secrets["aws"]["secret_access_key"],
            region_name="ap-south-1",
        )
    else:
        session = boto3.Session(region_name="ap-south-1")
    creds = session.get_credentials().get_frozen_credentials()
    con = duckdb.connect()
    con.execute(
        "CREATE SECRET s3 (TYPE s3, KEY_ID ?, SECRET ?, SESSION_TOKEN ?, REGION 'ap-south-1')",
        [creds.access_key, creds.secret_key, creds.token or ""],
    )
    return con


@st.cache_data(ttl=600, show_spinner="Reading the data lake...")
def load_weather(source: str):
    con = connect() if source.startswith("s3://") else duckdb.connect()
    return con.execute(QUERY, [source]).df()


def main() -> None:
    bucket = st.secrets.get("bucket", "ankitbahti-weather-lake")
    source = st.secrets.get(
        "source", f"s3://{bucket}/curated/weather_hourly/**/*.parquet"
    )
    df = load_weather(source)

    st.title("India Weather Monitor")
    last_run = df["extracted_at_utc"].max()
    minutes_ago = int((datetime.now(UTC) - last_run).total_seconds() // 60)
    st.caption(
        f"Hourly pipeline: Open-Meteo → S3 (Parquet) → DuckDB. "
        f"Last updated {minutes_ago} min ago. Times in IST."
    )
    if minutes_ago > 120:
        st.warning("Data is more than 2 hours old: the pipeline may be down.")

        past = df[~df["is_forecast"]]
    now_rows = past.sort_values("observed_at_ist").groupby("city").tail(1)
    cols = st.columns(len(now_rows))
    for col, row in zip(cols, now_rows.itertuples()):
        col.metric(row.city, f"{row.temperature_c:.1f} °C")
        col.caption(
            f"{row.humidity_pct:.0f}% humidity · {row.wind_speed_kmh:.0f} km/h wind"
        )

    st.subheader("Temperature, last 48 hours and next forecast hours")
    chart = df.pivot_table(
        index="observed_at_ist", columns="city", values="temperature_c"
    )
    chart = chart.asfreq(
        "h"
    )  # one row per hour: missing hours become gaps, not fake straight lines
    chart = chart.loc[
        chart.index.max() - pd.Timedelta(hours=72) :
    ]  # last 48 h + forecast
    st.line_chart(chart, y_label="°C")


main()
