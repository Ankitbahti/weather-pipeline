"""Run the whole v1 pipeline once: extract -> transform -> load."""

import argparse
import logging
from datetime import UTC, datetime

from weather_pipeline import extract, load, transform

logger = logging.getLogger("weather_pipeline.run")

STEPS = [("extract", extract.main), ("transform", transform.main), ("load", load.main)]


def main(run_hour: datetime | None = None) -> None:
    run_hour = extract.floor_hour(run_hour or datetime.now(UTC))
    logger.info("Pipeline for run_hour=%s", run_hour.isoformat())
    steps = [
        ("extract", lambda: extract.main(run_hour)),
        ("transform", lambda: transform.main(run_hour)),
        ("load", load.main),  # whole-folder MD5 sync, already idempotent
    ]
    for name, step in steps:
        logger.info("Step %s: starting", name)
        try:
            step()
        except BaseException:
            logger.exception("Step %s: FAILED, stopping pipeline", name)
            raise
        logger.info("Step %s: done", name)
    # logger.info("Pipeline succeeded in %.1f s", time.monotonic() - started)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--hour", type=datetime.fromisoformat, help="e.g. 2026-12-30T09:00Z"
    )
    main(parser.parse_args().hour)
