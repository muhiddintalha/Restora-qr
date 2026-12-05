"""İstek sınırları: aynı anahtarla sabit bir pencere içinde en fazla N istek.

İki yerde kullanılır:
- Giriş: kullanıcı adı başına deneme. Sayaç parola kontrolünden önce artar; aynı anda gelen
  6 istekten biri kesinlikle 429 alır. Başarılı giriş sayacı sıfırlar.
- Sipariş: masa oturumu başına müşteri siparişi. IP'ye bakılmaz; aynı ağın (NAT) arkasındaki
  telefonlar birbirini engellemez, yeni açılan oturum sıfırdan başlar. Reddedilen istek de
  sayılır (ör. tükenen ürün): sınır, sonucu ne olursa olsun istek sıklığını keser.

Pencere sabittir: ilk istekle başlar, uzamaz. İki pencerenin sınırında kısa sürede limitin iki
katına kadar istek geçebilir; bu iki kullanım için yeterlidir.

Sayaç Redis'te atomik tutulur (INCR, ilk istekte EXPIRE NX). Redis'e ulaşılamazsa süreç içi
bellekteki yedek sayaç kullanılır: koruma kalkmaz, ama her Gunicorn süreci kendi sayacını tutar.
"""

from __future__ import annotations

import logging
import math
import threading
import time
from collections.abc import Callable
from contextlib import suppress
from functools import lru_cache

import redis
from redis.exceptions import RedisError

from app.ayarlar import ayarlar
from app.hatalar import cok_fazla_istek
from app.redis_baglanti import redis_istemci

log = logging.getLogger(__name__)

# Yedek sayaç bu kadar anahtara ulaşınca süresi dolanlar atılır. Temizlik pencere başına en çok
# bir kez yapılır: her istek bütün sözlüğü taramaz, bellekte en çok iki pencerelik anahtar kalır.
BELLEK_TEMIZLEME_ESIGI = 1_000


class PencereSayaci:
    def __init__(
        self,
        onek: str,
        limit: int,
        pencere_sn: int,
        *,
        redis_saglayici: Callable[[], redis.Redis] = redis_istemci,
        saat: Callable[[], float] = time.monotonic,
    ) -> None:
        self.onek = onek
        self.limit = limit
        self.pencere_sn = pencere_sn
        self._redis = redis_saglayici
        self._saat = saat
        self._bellek: dict[str, tuple[int, float]] = {}
        self._son_temizlik = -math.inf
        self._kilit = threading.Lock()

    def _anahtar(self, kimlik: str) -> str:
        return f"{self.onek}:{kimlik}"

    def kaydet(self, kimlik: str) -> int | None:
        """İsteği sayar. Sınır aşıldıysa beklenmesi gereken saniyeyi, aşılmadıysa None döner."""
        anahtar = self._anahtar(kimlik)
        try:
            boru = self._redis().pipeline()
            boru.incr(anahtar)
            boru.expire(anahtar, self.pencere_sn, nx=True)
            boru.ttl(anahtar)
            sayi, _, kalan = boru.execute()
        except (RedisError, OSError) as hata:
            log.warning("%s sayacı Redis'te tutulamadı, bellek kullanılıyor: %s", self.onek, hata)
            sayi, kalan = self._bellekte_say(anahtar)
        if int(sayi) <= self.limit:
            return None
        # TTL saniyeye yuvarlanır, son yarım saniyede 0 olur; negatifse anahtarın süresi yoktur.
        return max(int(kalan), 1) if int(kalan) >= 0 else self.pencere_sn

    def sifirla(self, kimlik: str) -> None:
        anahtar = self._anahtar(kimlik)
        with suppress(RedisError, OSError):
            self._redis().delete(anahtar)
        with self._kilit:
            self._bellek.pop(anahtar, None)

    def _bellekte_say(self, anahtar: str) -> tuple[int, int]:
        simdi = self._saat()
        with self._kilit:
            temizlik_zamani = simdi - self._son_temizlik >= self.pencere_sn
            if temizlik_zamani and len(self._bellek) >= BELLEK_TEMIZLEME_ESIGI:
                self._bellek = {a: d for a, d in self._bellek.items() if d[1] > simdi}
                self._son_temizlik = simdi
            sayi, bitis = self._bellek.get(anahtar, (0, simdi + self.pencere_sn))
            if simdi >= bitis:
                sayi, bitis = 0, simdi + self.pencere_sn
            self._bellek[anahtar] = (sayi + 1, bitis)
            return sayi + 1, math.ceil(bitis - simdi)


@lru_cache
def giris_sinirlayici() -> PencereSayaci:
    a = ayarlar()
    return PencereSayaci("giris:deneme", a.giris_deneme_limiti, a.giris_deneme_penceresi_sn)


@lru_cache
def siparis_sinirlayici() -> PencereSayaci:
    a = ayarlar()
    return PencereSayaci("siparis:oturum", a.siparis_siklik_limiti, a.siparis_siklik_penceresi_sn)


def siparis_sinirini_uygula(oturum_id: int, sinirlayici: PencereSayaci | None = None) -> None:
    """Müşteri siparişini masa oturumu başına sayar; sınır aşıldıysa 429 ve Retry-After döner."""
    sayac = sinirlayici or siparis_sinirlayici()
    bekleme = sayac.kaydet(str(oturum_id))
    if bekleme is not None:
        raise cok_fazla_istek(
            f"Bu masadan {sayac.pencere_sn} sn içinde en fazla {sayac.limit} sipariş verilebilir; "
            f"{bekleme} sn sonra tekrar deneyin",
            bekleme,
        )
