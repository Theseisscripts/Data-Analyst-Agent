"""Central logging setup for the local application."""

from __future__ import annotations

import logging


def configure_logging(level: str = "INFO") -> None:
    """Configure process logging once, without leaking environment secrets."""
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        force=False,
    )

