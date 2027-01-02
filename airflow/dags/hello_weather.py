import pendulum
from airflow.sdk import dag, task


@dag(
    schedule="@hourly",
    start_date=pendulum.datetime(2026, 12, 29, tz="UTC"),
    catchup=False,
    tags=["learning"],
)
def hello_weather():
    @task
    def extract() -> dict:
        return {"city": "Delhi", "temp_c": 12.5}

    @task
    def transform(row: dict) -> dict:
        return {**row, "temp_f": round(row["temp_c"] * 9 / 5 + 32, 1)}

    @task
    def load(row: dict) -> None:
        print(f"Would load: {row}")

    load(transform(extract()))


hello_weather()
