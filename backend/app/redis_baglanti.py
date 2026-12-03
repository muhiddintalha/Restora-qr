"""Redis istemcileri.

Web tarafındaki istemciler kısa zaman aşımıyla çalışır ve yeniden denemez:
Redis kapalıyken istekler uzun süre beklemez, hızlıca "erişilemiyor" der.
"""

from __future__ import annotations

from functools import lru_cache

import redis
import redis.asyncio as aioredis
from redis.backoff import NoBackoff
from redis.retry import Retry

from app.ayarlar import ayarlar


def _yeniden_denemesiz() -> Retry:
    return Retry(NoBackoff(), 0)


@lru_cache
def redis_istemci() -> redis.Redis:
    """Metin tabanlı işler: önbellek, giriş denemesi sayacı, olay yayını."""
    a = ayarlar()
    return redis.Redis.from_url(
        a.redis_url,
        decode_responses=True,
        socket_connect_timeout=a.redis_zaman_asimi_sn,
        socket_timeout=a.redis_zaman_asimi_sn,
        retry=_yeniden_denemesiz(),
        health_check_interval=15,
    )


@lru_cache
def kuyruk_redis() -> redis.Redis:
    """Web tarafında RQ kuyruğuna iş eklemek için (RQ ikili veri saklar)."""
    a = ayarlar()
    return redis.Redis.from_url(
        a.redis_url,
        socket_connect_timeout=a.redis_zaman_asimi_sn,
        socket_timeout=a.redis_zaman_asimi_sn,
        retry=_yeniden_denemesiz(),
    )


def isci_redis() -> redis.Redis:
    """Worker için: kuyruğu bloklayarak dinlediğinden okuma zaman aşımı yoktur."""
    a = ayarlar()
    return redis.Redis.from_url(
        a.redis_url,
        socket_connect_timeout=a.redis_zaman_asimi_sn,
        health_check_interval=30,
    )


_yayin_istemcisi: aioredis.Redis | None = None


def yayin_redis() -> aioredis.Redis:
    """SSE akışı için async istemci (süreç başına bir tane)."""
    global _yayin_istemcisi
    if _yayin_istemcisi is None:
        _yayin_istemcisi = aioredis.Redis.from_url(
            ayarlar().redis_url,
            decode_responses=True,
            socket_connect_timeout=ayarlar().redis_zaman_asimi_sn,
            retry=_yeniden_denemesiz(),
        )
    return _yayin_istemcisi


def redis_erisilebilir_mi() -> bool:
    try:
        return bool(redis_istemci().ping())
    except (redis.RedisError, OSError):
        return False
