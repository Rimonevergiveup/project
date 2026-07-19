"""
Custom logger configurations for the backend application.
"""
import logging
import sys

def setup_logger(name: str = "finder-backend") -> logging.Logger:
    """
    Sets up a stream and file logging handler.
    """
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    if not logger.handlers:
        formatter = logging.Formatter(
            "[%(asctime)s] %(levelname)s [%(name)s:%(filename)s:%(lineno)d] - %(message)s"
        )

        # Console handler
        stdout_handler = logging.StreamHandler(sys.stdout)
        stdout_handler.setFormatter(formatter)
        logger.addHandler(stdout_handler)

        # TODO: Add file log rotation handler under /logs/

    return logger

logger = setup_logger()


def get_logger(name: str) -> logging.Logger:
    """
    Return a named logger.

    Thin wrapper around ``logging.getLogger`` so callers use a consistent
    import path across the codebase::

        from app.core.logger import get_logger
        logger = get_logger(__name__)
    """
    return logging.getLogger(name)

