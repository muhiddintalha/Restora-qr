"""Worker servisi: Redis kuyruğundaki arka plan işlerini çalıştırır.

Redis bağlantısı koparsa çökmeden bekler ve Redis geri gelince kendiliğinden devam eder.
"""

from __future__ import annotations

import logging
import socket
import time
import uuid

from redis.exceptions import RedisError
from rq import Worker

from app.ayarlar import ayarlar
from app.loglama import loglari_ayarla
from app.redis_baglanti import isci_redis

log = logging.getLogger("worker")


def main() -> None:
    a = ayarlar()
    loglari_ayarla(a.log_seviyesi)
    while True:
        try:
            baglanti = isci_redis()
            baglanti.ping()
            ad = f"isci-{socket.gethostname()}-{uuid.uuid4().hex[:6]}"
            isci = Worker([a.kuyruk_adi], connection=baglanti, name=ad)
            log.info("Worker başladı: %s (kuyruk: %s)", ad, a.kuyruk_adi)
            isci.work(logging_level=a.log_seviyesi.upper())
            log.info("Worker durdu")
            return
        except (RedisError, OSError) as hata:
            log.warning("Redis'e bağlanılamadı, 3 sn sonra yeniden denenecek: %s", hata)
            time.sleep(3)


if __name__ == "__main__":
    main()
