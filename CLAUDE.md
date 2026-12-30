# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Hourly weather for Indian cities: Open-Meteo API → raw JSON → curated Parquet → S3 → Streamlit dashboard (live at https://india-weather-pipeline.streamlit.app/).

## Commands

Dependencies are managed with uv (Python 3.12).

```bash
uv sync                                        # install, including dev tools
uv run pytest                                  # all tests (offline; S3 is mocked with moto)
uv run pytest tests/test_transform.py::test_flatten_flags_forecast_hours   # single test
uv run ruff check .
uv run ruff format .

uv run python -m weather_pipeline.run          # full pipeline: extract -> transform -> load
uv run python -m weather_pipeline.extract      # one step; also: transform, load
uv run python -m weather_pipeline.warehouse    # rebuild data/warehouse.duckdb (not part of run)
uv run --group dashboard streamlit run dashboard/app.py
```

- `run` and `load` write to the real S3 bucket. They need `WEATHER_BUCKET` (from `.env`, see `.env.example`) and AWS credentials; the scheduled job uses `AWS_PROFILE=weather`.
- The `weather-pipeline` console script is an unused stub; use `python -m weather_pipeline.run`.
- `sql/analysis/*.sql` are ad hoc queries to run against `data/warehouse.duckdb`.

## Architecture

`run.py` calls each step module's `main()` in order and stops at the first failure. Steps communicate only through files in `data/` (gitignored):

1. **extract** writes `data/raw/source=open_meteo/dt=YYYY-MM-DD/hour=HH/city=<name>.json`. `dt`/`hour` are the UTC *run* hour, not the observation time. Each file wraps the API payload with run metadata and covers yesterday and today, so successive runs overlap heavily.
2. **transform** rebuilds *every* local raw partition on each run, writing one `data/curated/weather_hourly/dt=/hour=/data.parquet` per run hour.
3. **load** syncs `data/raw` and `data/curated` to the same paths in S3, skipping files whose MD5 matches the remote ETag. It never deletes remote objects.

One city failing does not stop the others from being saved, but extract then exits non-zero, so transform and load are skipped. The next successful run picks up the saved files.

Two independent consumers read the curated layer:

- **warehouse.py** builds a local DuckDB star schema from local Parquet: `dim_city` (from `config/cities.yaml`), the `weather_versions` view (all history) and `fct_weather_hourly`.
- **dashboard/app.py** queries S3 Parquet directly with DuckDB. It does not import the `weather_pipeline` package or use the warehouse, and has its own `dashboard/requirements.txt` that must be kept in step with its imports.

### Invariants

- **Idempotency:** the same run hour always maps to the same file, written to `.tmp` and then renamed. Re-runs overwrite, never duplicate.
- **Versions, not duplicates:** curated data holds many versions of each city-hour. Any query on it must keep the latest by `extracted_at_utc`. This logic exists twice, in `sql/fct_weather_hourly.sql` and in the dashboard's `QUERY`; change both together.
- **Time:** stored timestamps are UTC. The API returns IST (UTC+5:30), so `observed_at_utc` falls on the half hour. Convert to IST only for display.
- **`is_forecast`** means the observation is later than that row's run hour. Filter it out for analysis of actual weather.

### Adding a weather variable

Update `HOURLY_VARS` (extract), `COLUMN_MAP` and `SCHEMA` (transform), `sql/fct_weather_hourly.sql`, the dashboard `QUERY` if it is displayed, and the test fixtures. Because transform reprocesses all old raw files, which lack the new key, `flatten` must tolerate a missing variable or it will raise `KeyError`.

## Deployment

- The schedule is a crontab entry on the local machine (minute 15 of every hour, guarded by `flock`, logging to `logs/cron.log`), not anything in this repo. It runs from this working directory, so uncommitted changes and the checked-out branch affect the live pipeline.
- The Dockerfile runs the same pipeline but does not copy `sql/`, so `warehouse` does not work in the image.
- The dashboard reads Streamlit secrets: optional `bucket`, `source` (any Parquet glob, including a local path, which bypasses S3) and an `[aws]` section with `access_key_id` and `secret_access_key`. Without `[aws]` it uses the default AWS credential chain. Locally these live in `.streamlit/secrets.toml` (gitignored).
- `infra/s3-lifecycle.json` expires `raw/` in S3 after 90 days; curated data is kept.
