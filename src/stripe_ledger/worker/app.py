import logging
import time

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger("worker")


def main() -> None:
    log.info("worker idle — consume loop is week 3; money posts via post_event() in tests")
    while True:
        time.sleep(5)
        log.info("still idle")
