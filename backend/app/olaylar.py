"""Canlı olaylar: Redis pub/sub kanalına yayınlanır, SSE akışı ekranlara iletir.

Olaylar veritabanı işlemi (commit) tamamlandıktan sonra yayınlanır; böylece
ekranlar hiçbir zaman geri alınmış bir değişikliği görmez. Redis kapalıysa
olay yayınlanamaz ama asıl işlem başarılı kalır; ekranlar yeniden bağlanınca
güncel durumu baştan çeker.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Any

from redis.exceptions import RedisError

from app.redis_baglanti import redis_istemci

log = logging.getLogger(__name__)

KANAL = "restoran:olaylar"


def olay_yayinla(tur: str, veri: dict[str, Any], *, masa_id: int | None = None) -> None:
    olay = {"tur": tur, "masa_id": masa_id, "zaman_ms": int(time.time() * 1000), "veri": veri}
    try:
        redis_istemci().publish(KANAL, json.dumps(olay, ensure_ascii=False, default=str))
    except (RedisError, OSError) as hata:
        log.warning("Olay yayınlanamadı (%s): %s", tur, hata)
