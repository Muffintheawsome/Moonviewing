"""Logging configuration: a rotating log file in the data folder + the console."""
from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from .configuration import data_dir

_configured = False


def setup_logging(level: int = logging.INFO, log_dir: Path | None = None) -> Path:
    """Configure the ``macroforge`` logger once; returns the log file path."""
    global _configured
    log_dir = log_dir or (data_dir() / "logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    path = log_dir / "macroforge.log"
    if _configured:
        return path
    logger = logging.getLogger("macroforge")
    logger.setLevel(level)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    try:
        fh = logging.handlers.RotatingFileHandler(path, maxBytes=1_000_000, backupCount=3, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except OSError:  # read-only data dir etc. - never crash because of logging
        pass
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    logger.addHandler(sh)
    logger.propagate = False
    _configured = True
    return path


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(f"macroforge.{name}")
