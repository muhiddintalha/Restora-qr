"""Giriş denemesi sınırı: aynı kullanıcı için pencere içinde en fazla N deneme.

Her deneme, şifre kontrol edilmeden önce Redis'te atomik olarak sayılır; böylece
aynı anda gelen 6 istekten biri kesinlikle 429 alır. Başarılı giriş sayacı sıfırlar.
Redis kapalıysa süreç içi bellekteki yedek sayaç kullanılır (koruma kalkmaz).
"""

from __future__ import annotations

import logging
import threading
import time
from contextlib import suppress
from functools import lru_cache

from redis.exceptions import RedisError

from app.ayarlar import ayarlar
from app.redis_baglanti import redis_istemci

log = logging.getLogger(__name__)


class GirisSinirlayici:
    def __init__(self, limit: int, pencere_sn: int) -> None:
        self.limit = limit
        self.pencere_sn = pencere_sn
        self._bellek: dict[str, tuple[int, float]] = {}
        self._kilit = threading.Lock()

    @staticmethod
    def _anahtar(kullanici_adi: str) -> str:
        return f"giris:deneme:{kullanici_adi}"

    def deneme_kaydet(self, kullanici_adi: str) -> int | None:
        """Denemeyi sayar. Sınır aşıldıysa beklenmesi gereken saniyeyi, aşılmadıysa None döner."""
        try:
            boru = redis_istemci().pipeline()
            boru.incr(self._anahtar(kullanici_adi))
            boru.expire(self._anahtar(kullanici_adi), self.pencere_sn, nx=True)
            boru.ttl(self._anahtar(kullanici_adi))
            sayi, _, kalan = boru.execute()
        except (RedisError, OSError) as hata:
            log.warning("Giriş sınırı Redis'te tutulamadı, bellek kullanılıyor: %s", hata)
            sayi, kalan = self._bellekte_say(kullanici_adi)
        if int(sayi) > self.limit:
            return max(int(kalan), 1) if int(kalan) > 0 else self.pencere_sn
        return None

    def basarili_giris(self, kullanici_adi: str) -> None:
        with suppress(RedisError, OSError):
            redis_istemci().delete(self._anahtar(kullanici_adi))
        with self._kilit:
            self._bellek.pop(kullanici_adi, None)

    def _bellekte_say(self, kullanici_adi: str) -> tuple[int, int]:
        simdi = time.monotonic()
        with self._kilit:
            sayi, bitis = self._bellek.get(kullanici_adi, (0, simdi + self.pencere_sn))
            if simdi >= bitis:
                sayi, bitis = 0, simdi + self.pencere_sn
            sayi += 1
            self._bellek[kullanici_adi] = (sayi, bitis)
            return sayi, int(bitis - simdi) + 1


@lru_cache
def giris_sinirlayici() -> GirisSinirlayici:
    a = ayarlar()
    return GirisSinirlayici(a.giris_deneme_limiti, a.giris_deneme_penceresi_sn)
