"""Uygulama logları stdout'a yazılır (docker compose logs ile görülür)."""

from __future__ import annotations

import logging
import sys


def loglari_ayarla(seviye: str = "INFO") -> None:
    logging.basicConfig(
        level=seviye.upper(),
        stream=sys.stdout,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
        force=True,
    )
