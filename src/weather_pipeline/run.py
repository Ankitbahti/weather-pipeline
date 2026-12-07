"""Run the whole v1 pipeline once: extract -> transform -> load."""

import logging
import time

from weather_pipeline import extract, load, transform

logger = logging.getLogger("weather_pipeline.run")

STEPS = [("extract", extract.main), ("transform", transform.main), ("load", load.main)]


def main() -> None:
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    started = time.monotonic()
    for name, step in STEPS:
        logger.info("Step %s: starting", name)
        try:
            step()
        except BaseException:
            logger.exception("Step %s: FAILED, stopping pipeline", name)
            raise
        logger.info("Step %s: done", name)
    logger.info("Pipeline succeeded in %.1f s", time.monotonic() - started)


if __name__ == "__main__":
    main()
