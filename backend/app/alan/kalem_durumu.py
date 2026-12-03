"""Sipariş kalemi durum makinesi.

Sıra: alındı → hazırlanıyor → hazır → servis edildi
Yalnızca bir sonraki duruma geçilebilir. Geriye dönüş, durum atlama ve aynı
duruma yeniden geçiş reddedilir (API bunları 409 olarak döner).
"""

from __future__ import annotations

DURUMLAR: tuple[str, ...] = ("alindi", "hazirlaniyor", "hazir", "servis_edildi")

ETIKETLER: dict[str, str] = {
    "alindi": "alındı",
    "hazirlaniyor": "hazırlanıyor",
    "hazir": "hazır",
    "servis_edildi": "servis edildi",
}

# Hazırlık tahmininde kuyrukta sayılan durumlar
KUYRUK_DURUMLARI: tuple[str, ...] = ("alindi", "hazirlaniyor")
# Mutfak ekranında görünen durumlar ("servis edildi" ekrandan kalkar)
EKRAN_DURUMLARI: tuple[str, ...] = ("alindi", "hazirlaniyor", "hazir")


class GecersizDurumGecisi(Exception):
    """İzin verilmeyen durum geçişi."""


def _sira(durum: str) -> int:
    try:
        return DURUMLAR.index(durum)
    except ValueError as hata:
        raise ValueError(f"Bilinmeyen kalem durumu: {durum}") from hata


def sonraki_durum(durum: str) -> str | None:
    sira = _sira(durum)
    return DURUMLAR[sira + 1] if sira + 1 < len(DURUMLAR) else None


def gecisi_dogrula(mevcut: str, yeni: str) -> None:
    i, j = _sira(mevcut), _sira(yeni)
    if j == i:
        raise GecersizDurumGecisi(f"Kalem zaten '{ETIKETLER[mevcut]}' durumunda")
    if j < i:
        raise GecersizDurumGecisi(
            f"Kalem durumu geri alınamaz: '{ETIKETLER[mevcut]}' → '{ETIKETLER[yeni]}'"
        )
    if j > i + 1:
        raise GecersizDurumGecisi(
            f"Durum atlanamaz: '{ETIKETLER[mevcut]}' durumundan sonra "
            f"'{ETIKETLER[DURUMLAR[i + 1]]}' gelir"
        )
