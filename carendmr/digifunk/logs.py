"""Protokolldatei ``logs/digifunk.log`` (Anforderung E2) – Fehler ohne Konsole nachvollziehen."""
from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

LOG_FILE = "digifunk.log"


def configure_digifunk_logging(log_directory: Path) -> Path:
    log_directory = Path(log_directory)
    log_directory.mkdir(parents=True, exist_ok=True)
    path = log_directory / LOG_FILE
    logger = logging.getLogger("carendmr")
    logger.setLevel(logging.INFO)
    for handler in list(logger.handlers):
        if getattr(handler, "_digifunk", False):
            logger.removeHandler(handler)
            handler.close()
    handler = RotatingFileHandler(path, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(name)s | %(message)s",
                                           datefmt="%Y-%m-%d %H:%M:%S"))
    handler._digifunk = True  # type: ignore[attr-defined]
    logger.addHandler(handler)
    return path
