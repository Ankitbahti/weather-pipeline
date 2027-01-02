from datetime import timedelta

import pendulum
from airflow.sdk import dag, task


def _run_hour(context):
    # Manual runs may have no logical_date in Airflow 3; fall back to when it was triggered
    return context.get("logical_date") or context["dag_run"].run_after


@dag(
    schedule="15 * * * *",  # like cron: :15 gives the API time to publish the hour
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,  # we backfill on purpose, not by accident
    max_active_runs=2,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["weather"],
)
def weather_hourly():
    @task
    def extract(**context) -> str:
        from weather_pipeline import extract as ex

        run_hour = ex.floor_hour(_run_hour(context))  # 09:15 tick -> 09:00
        ex.main(run_hour)
        return run_hour.isoformat()  # small XCom: a string, not data

    @task
    def transform(run_hour: str) -> None:
        from datetime import datetime

        from weather_pipeline import transform as tr

        tr.main(datetime.fromisoformat(run_hour))

    @task
    def load() -> None:
        from weather_pipeline import load as ld

        ld.main()

    transform(extract()) >> load()


weather_hourly()
