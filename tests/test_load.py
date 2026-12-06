import boto3
from moto import mock_aws

from weather_pipeline.load import sync_layer

BUCKET = "test-weather-lake"


def make_files(root):
    part = root / "source=open_meteo" / "dt=2026-12-04" / "hour=10"
    part.mkdir(parents=True)
    (part / "city=delhi.json").write_text('{"temp": 20}')
    (part / "city=mumbai.json").write_text('{"temp": 28}')
    (part / "city=pune.json.tmp").write_text("half-written")
    return part


@mock_aws
def test_sync_uploads_with_same_layout_and_skips_tmp(tmp_path):
    s3 = boto3.client("s3", region_name="ap-south-1")
    s3.create_bucket(
        Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
    )
    make_files(tmp_path)

    assert sync_layer(s3, tmp_path, BUCKET, "raw") == (2, 0)
    keys = sorted(o["Key"] for o in s3.list_objects_v2(Bucket=BUCKET)["Contents"])
    assert keys == [
        "raw/source=open_meteo/dt=2026-12-04/hour=10/city=delhi.json",
        "raw/source=open_meteo/dt=2026-12-04/hour=10/city=mumbai.json",
    ]


@mock_aws
def test_sync_is_idempotent_and_uploads_only_changes(tmp_path):
    s3 = boto3.client("s3", region_name="ap-south-1")
    s3.create_bucket(
        Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-south-1"}
    )
    part = make_files(tmp_path)

    sync_layer(s3, tmp_path, BUCKET, "raw")
    assert sync_layer(s3, tmp_path, BUCKET, "raw") == (0, 2)

    (part / "city=delhi.json").write_text('{"temp": 21}')
    assert sync_layer(s3, tmp_path, BUCKET, "raw") == (1, 1)
