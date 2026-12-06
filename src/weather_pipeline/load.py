"""Upload local raw and curated partitions to S3, skipping files that are already there."""

import hashlib
import logging
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv

from weather_pipeline.extract import PROJECT_ROOT

logger = logging.getLogger(__name__)

DATA_DIR = PROJECT_ROOT / "data"
LAYERS = ("raw", "curated")  # local data/<layer>/... -> s3://<bucket>/<layer>/...


def local_md5(path: Path) -> str:
    return hashlib.md5(path.read_bytes(), usedforsecurity=False).hexdigest()


def remote_etags(s3, bucket: str, prefix: str) -> dict[str, str]:
    """Map every key under prefix to its ETag (the MD5 for single-part uploads)."""
    etags = {}
    for page in s3.get_paginator("list_objects_v2").paginate(
        Bucket=bucket, Prefix=f"{prefix}/"
    ):
        for obj in page.get("Contents", []):
            etags[obj["Key"]] = obj["ETag"].strip('"')
    return etags


def sync_layer(s3, local_dir: Path, bucket: str, prefix: str) -> tuple[int, int]:
    """Upload new or changed files. Returns (uploaded, skipped)."""
    existing = remote_etags(s3, bucket, prefix)
    uploaded = skipped = 0
    for path in sorted(local_dir.rglob("*")):
        if not path.is_file() or path.name.endswith(".tmp"):
            continue
        key = f"{prefix}/{path.relative_to(local_dir).as_posix()}"
        if existing.get(key) == local_md5(path):
            skipped += 1
            continue
        s3.upload_file(str(path), bucket, key)
        uploaded += 1
    return uploaded, skipped


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    load_dotenv(PROJECT_ROOT / ".env")
    bucket = os.environ["WEATHER_BUCKET"]
    s3 = boto3.client("s3")
    for layer in LAYERS:
        uploaded, skipped = sync_layer(s3, DATA_DIR / layer, bucket, layer)
        logger.info(
            "%s: uploaded %d, skipped %d unchanged -> s3://%s/%s/",
            layer,
            uploaded,
            skipped,
            bucket,
            layer,
        )


if __name__ == "__main__":
    main()
