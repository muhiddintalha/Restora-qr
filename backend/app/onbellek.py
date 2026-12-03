"""Redis önbelleği. Redis kapalıysa önbellek atlanır (hep MISS), istek yine yanıtlanır."""

from __future__ import annotations

import logging

from redis.exceptions import RedisError

from app.redis_baglanti import redis_istemci

log = logging.getLogger(__name__)


def onbellekten_oku(anahtar: str) -> tuple[str, int] | None:
    """(değer, kalan saniye) ya da yoksa None."""
    try:
        boru = redis_istemci().pipeline()
        boru.get(anahtar)
        boru.ttl(anahtar)
        deger, kalan = boru.execute()
    except (RedisError, OSError) as hata:
        log.warning("Önbellek okunamadı: %s", hata)
        return None
    return (deger, max(int(kalan), 0)) if deger is not None else None


def onbellege_yaz(anahtar: str, deger: str, sure_sn: int) -> None:
    try:
        redis_istemci().set(anahtar, deger, ex=sure_sn)
    except (RedisError, OSError) as hata:
        log.warning("Önbelleğe yazılamadı: %s", hata)
