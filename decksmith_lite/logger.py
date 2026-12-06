"""
This module configures the logging for the application.

Log messages go to stderr (so stdout stays clean for piped image output)
and to a log file in the user's log directory.
"""

import logging
import sys

from platformdirs import PlatformDirs

LOG_FILE_NAME = "decksmith-lite.log"

console_format = logging.Formatter("%(message)s")
file_format = logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """
    Sets up the logging configuration.

    Args:
        level (int): The logging level for the handlers.

    Returns:
        logging.Logger: The configured logger.
    """
    log = logging.getLogger("decksmith-lite")
    log.setLevel(level)
    if log.hasHandlers():
        return log

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setLevel(level)
    console_handler.setFormatter(console_format)
    log.addHandler(console_handler)

    try:
        log_file_path = PlatformDirs("decksmith-lite").user_log_path / LOG_FILE_NAME
        log_file_path.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file_path, encoding="utf-8")
        file_handler.setLevel(level)
        file_handler.setFormatter(file_format)
        log.addHandler(file_handler)
    except OSError:
        log.warning(
            "Could not open log file in the user log directory. "
            "Logging to the console only."
        )

    return log


logger = setup_logging()
