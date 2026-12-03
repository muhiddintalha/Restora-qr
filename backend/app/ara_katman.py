"""İstek gövdesi boyut sınırı: sınırı aşan istekler işlenmeden 413 ile reddedilir."""

from __future__ import annotations

from starlette.types import ASGIApp, Receive, Scope, Send

from app.ayarlar import ayarlar
from app.hatalar import hata_yaniti

_MULTIPART_PAYI = 64 * 1024  # dosya yüklemelerinde form başlıkları için pay


def _icerik_uzunlugu(scope: Scope) -> int | None:
    for ad, deger in scope.get("headers", ()):
        if ad == b"content-length":
            try:
                return int(deger)
            except ValueError:
                return None
    return None


class GovdeBoyutuSiniri:
    def __init__(self, uygulama: ASGIApp) -> None:
        self.uygulama = uygulama

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and scope["method"] in ("POST", "PUT", "PATCH"):
            a = ayarlar()
            dosya_mi = scope["path"].endswith("/gorsel")
            sinir = a.yukleme_maks_bayt + _MULTIPART_PAYI if dosya_mi else a.istek_maks_bayt
            uzunluk = _icerik_uzunlugu(scope)
            if uzunluk is not None and uzunluk > sinir:
                azami = a.yukleme_maks_bayt if dosya_mi else a.istek_maks_bayt
                yanit = hata_yaniti(413, f"İstek gövdesi çok büyük (en fazla {azami // 1024} KB)")
                await yanit(scope, receive, send)
                return
        await self.uygulama(scope, receive, send)
