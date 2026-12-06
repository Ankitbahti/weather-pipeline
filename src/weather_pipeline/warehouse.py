"""Build a local DuckDB warehouse (star schema) from curated Parquet."""

import logging

import duckdb

from weather_pipeline.extract import PROJECT_ROOT, load_cities

logger = logging.getLogger(__name__)

SQL_DIR = PROJECT_ROOT / "sql"
WAREHOUSE_PATH = PROJECT_ROOT / "data" / "warehouse.duckdb"
CURATED_GLOB = str(
    PROJECT_ROOT / "data" / "curated" / "weather_hourly" / "**" / "*.parquet"
)


def build(
    con: duckdb.DuckDBPyConnection,
    curated_glob: str = CURATED_GLOB,
    cities: list[dict] | None = None,
) -> None:
    cities = cities if cities is not None else load_cities()

    # Dimension: one row per city, with a surrogate key
    con.execute(
        "CREATE OR REPLACE TABLE dim_city "
        "(city_id INTEGER PRIMARY KEY, city VARCHAR NOT NULL UNIQUE, latitude DOUBLE, longitude DOUBLE)"
    )
    con.executemany(
        "INSERT INTO dim_city VALUES (?, ?, ?, ?)",
        [(i, c["name"], c["lat"], c["lon"]) for i, c in enumerate(cities, start=1)],
    )

    # History: every version of every hour, straight from Parquet (nothing is deleted)
    con.execute(
        "CREATE OR REPLACE VIEW weather_versions AS "
        f"SELECT * FROM read_parquet('{curated_glob}', hive_partitioning = true)"
    )

    # Fact: latest version per city-hour
    con.execute((SQL_DIR / "fct_weather_hourly.sql").read_text())


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    with duckdb.connect(str(WAREHOUSE_PATH)) as con:
        build(con)
        versions = con.execute("SELECT count(*) FROM weather_versions").fetchone()[0]
        facts = con.execute("SELECT count(*) FROM fct_weather_hourly").fetchone()[0]
    logger.info(
        "Built %s: %d versions -> %d fact rows", WAREHOUSE_PATH, versions, facts
    )


if __name__ == "__main__":
    main()
