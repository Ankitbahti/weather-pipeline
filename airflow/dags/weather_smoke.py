import pendulum
from airflow.sdk import dag, task


@dag(
    schedule=None,
    start_date=pendulum.datetime(2026, 12, 1, tz="UTC"),
    catchup=False,
    tags=["learning"],
)
def weather_smoke():
    @task
    def check_env() -> None:
        import getpass
        import os

        import boto3

        from weather_pipeline import extract, transform

        print(
            "user:", getpass.getuser(), "uid:", os.getuid(), "HOME:", os.environ["HOME"]
        )
        print("cities:", len(extract.load_cities()), "RAW_DIR:", transform.RAW_DIR)
        probe = transform.RAW_DIR / ".airflow_write_test"
        probe.parent.mkdir(parents=True, exist_ok=True)
        probe.write_text("ok")
        probe.unlink()
        print("write: ok")
        print("aws:", boto3.client("sts").get_caller_identity()["Arn"])

    check_env()


weather_smoke()
