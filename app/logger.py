import logging
from pathlib import Path


def configure_logger(log_dir: Path) -> logging.Logger:
    """Create a basic logger for future app modules."""
    log_dir.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("MediaDateOrganizer")
    logger.setLevel(logging.INFO)
    return logger
