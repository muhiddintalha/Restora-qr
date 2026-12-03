"""Canlı akış (Server-Sent Events).

Ekran önce kısa ömürlü bir bilet alır (POST /api/akis/bilet), sonra
GET /api/akis?bilet=... ile bağlanır. Web sunucusu Redis pub/sub kanalını dinler
ve olayları ekrana iletir: yeni sipariş mutfak ekranına sayfa yenilenmeden,
genellikle 1 saniyeden kısa sürede düşer. Personel bütün olayları, müşteri
yalnızca kendi masasının olaylarını ve menü değişikliklerini görür.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator
from contextlib import suppress
from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from redis.exceptions import RedisError

from app.ayarlar import ayarlar
from app.guvenlik import PERSONEL_ROLLERI
from app.guvenlik.token import token_coz, token_uret
from app.guvenlik.yetki import Kimlik, kimlik_al
from app.olaylar import KANAL
from app.redis_baglanti import yayin_redis
from app.semalar.ortak import hata_yanitlari

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/akis", tags=["Canlı akış (SSE)"])

PING_ARALIGI_SN = 15.0
_HERKESE_ACIK_OLAYLAR = {"urun_guncellendi", "menu_guncellendi"}


class BiletYaniti(BaseModel):
    bilet: str
    sure_sn: int = Field(examples=[300])


@router.post(
    "/bilet",
    response_model=BiletYaniti,
    responses=hata_yanitlari(401),
    summary="Canlı akış bileti al",
    description="Tarayıcının EventSource nesnesi başlık gönderemediği için akışa kısa ömürlü "
    "bir biletle bağlanılır; bilet API çağrılarında kullanılamaz.",
)
def bilet_al(kimlik: Kimlik = Depends(kimlik_al)) -> BiletYaniti:
    sure = ayarlar().akis_bilet_sure_sn
    konu = str(kimlik.kullanici_id) if kimlik.kullanici_id else f"masa:{kimlik.masa_id}"
    bilet = token_uret(
        konu=konu, rol=kimlik.rol, tur="akis", sure_sn=sure, ek={"masa_id": kimlik.masa_id}
    )
    return BiletYaniti(bilet=bilet, sure_sn=sure)


def _gorebilir_mi(rol: str, masa_id: int | None, olay: dict[str, Any]) -> bool:
    if rol in PERSONEL_ROLLERI or olay.get("tur") in _HERKESE_ACIK_OLAYLAR:
        return True
    return masa_id is not None and olay.get("masa_id") == masa_id


def _sse(veri: dict[str, Any], *, yeniden_deneme_ms: int | None = None) -> str:
    on_ek = f"retry: {yeniden_deneme_ms}\n" if yeniden_deneme_ms else ""
    return on_ek + "data: " + json.dumps(veri, ensure_ascii=False, separators=(",", ":")) + "\n\n"


def _baglandi(rol: str, masa_id: int | None) -> str:
    return _sse(
        {"tur": "baglandi", "rol": rol, "masa_id": masa_id, "zaman_ms": int(time.time() * 1000)},
        yeniden_deneme_ms=3000,
    )


async def _olay_akisi(istek: Request, rol: str, masa_id: int | None) -> AsyncIterator[str]:
    bekleme = 1.0
    koptu = False
    ilk = True
    while not await istek.is_disconnected():
        abonelik = None
        try:
            abonelik = yayin_redis().pubsub(ignore_subscribe_messages=True)
            # Önce abone olunur, sonra "bağlandı" denir: ekran listeyi bu andan sonra
            # yüklediği için arada verilen bir sipariş kaçmaz.
            await abonelik.subscribe(KANAL)
            if ilk:
                yield _baglandi(rol, masa_id)
                ilk = False
            elif koptu:  # Redis geri geldi: ekranlar kaçırdıklarını baştan çeksin
                yield _sse({"tur": "yeniden_baglandi", "zaman_ms": int(time.time() * 1000)})
                koptu, bekleme = False, 1.0
            while not await istek.is_disconnected():
                mesaj = await abonelik.get_message(timeout=PING_ARALIGI_SN)
                if mesaj is None:
                    yield ": ping\n\n"
                    continue
                olay = json.loads(mesaj["data"])
                if _gorebilir_mi(rol, masa_id, olay):
                    yield _sse(olay)
        except (RedisError, OSError) as hata:
            log.warning("Canlı akış: Redis bağlantısı yok (%s); yeniden denenecek", hata)
            if ilk:
                yield _baglandi(rol, masa_id)
                ilk = False
            if not koptu:
                yield _sse({"tur": "baglanti_sorunu", "kaynak": "redis"})
            koptu = True
            await asyncio.sleep(bekleme)
            bekleme = min(bekleme * 2, 10.0)
        finally:
            if abonelik is not None:
                with suppress(RedisError, OSError):
                    await abonelik.aclose()


@router.get(
    "",
    response_class=StreamingResponse,
    responses={
        200: {"content": {"text/event-stream": {}}, "description": "Olay akışı"},
        **hata_yanitlari(401),
    },
    summary="Canlı olay akışı (SSE)",
)
async def akis(istek: Request, bilet: str = Query(min_length=10, max_length=2048)) -> StreamingResponse:
    yuk = token_coz(bilet, turler=("akis",))
    masa_id = yuk.get("masa_id")
    return StreamingResponse(
        _olay_akisi(istek, str(yuk.get("rol")), int(masa_id) if masa_id else None),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache, no-transform", "X-Accel-Buffering": "no"},
    )
