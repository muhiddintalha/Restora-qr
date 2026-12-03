"""Önbellekli satış raporu, gün sonu raporu (arka plan işi), iş durumu ve bildirimler."""

from __future__ import annotations

import json
from datetime import date
from typing import Any

from fastapi import APIRouter, Body, Depends, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.ayarlar import ayarlar
from app.guvenlik import GARSON, MUTFAK, YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.hatalar import bulunamadi, servis_yok
from app.kuyruk import is_durumu, is_ekle
from app.modeller import Bildirim
from app.onbellek import onbellege_yaz, onbellekten_oku
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri, sayfala, sayfali_yanit
from app.semalar.ortak import hata_yanitlari
from app.semalar.rapor import (
    BildirimYaniti,
    GunSonuIstegi,
    IsDurumuYaniti,
    IsKabulYaniti,
    SatisRaporu,
)
from app.servisler.donusum import bildirim_yaniti
from app.servisler.rapor_servisi import bugun, satis_raporu_hesapla
from app.veritabani import vt

router = APIRouter(prefix="/api", tags=["Raporlar ve bildirimler"], route_class=JsonRota)


@router.get(
    "/raporlar/satis",
    response_model=SatisRaporu,
    responses={
        200: {
            "description": "Yanıttaki X-Cache başlığı HIT ya da MISS değerini taşır",
            "headers": {"X-Cache": {"description": "HIT ya da MISS", "schema": {"type": "string"}}},
        },
        **hata_yanitlari(401, 403, 422),
    },
    summary="Saatlik sipariş yoğunluğu ve en çok satanlar (önbellekli)",
    description="Sonuç Redis'te ONBELLEK_SN (varsayılan 60) saniye tutulur.",
)
def satis_raporu(
    tarih: date | None = Query(default=None, description="YYYY-AA-GG; boşsa bugün"),
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> Response:
    gun = tarih or bugun()
    anahtar = f"rapor:satis:{gun.isoformat()}"
    onbellekte = onbellekten_oku(anahtar)
    if onbellekte is not None:
        deger, kalan_sn = onbellekte
        return Response(
            content=deger,
            media_type="application/json",
            headers={"X-Cache": "HIT", "X-Cache-Kalan-Sn": str(kalan_sn)},
        )
    rapor = satis_raporu_hesapla(db, gun)
    sure = ayarlar().onbellek_sn
    onbellege_yaz(anahtar, json.dumps(rapor, ensure_ascii=False), sure)
    return JSONResponse(rapor, headers={"X-Cache": "MISS", "X-Cache-Kalan-Sn": str(sure)})


@router.post(
    "/raporlar/gun-sonu",
    status_code=202,
    response_model=IsKabulYaniti,
    responses=hata_yanitlari(400, 401, 403, 422, 503),
    summary="Gün sonu raporunu arka planda üret",
    description=(
        "İş Redis kuyruğuna girer, worker hazırlar. Worker kapalıysa iş kuyrukta bekler ve worker "
        "açılınca kendiliğinden tamamlanır. Sonuç /api/bildirimler ve /api/isler/{is_id} adresinde."
    ),
)
def gun_sonu_raporu(
    govde: GunSonuIstegi | None = Body(default=None),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> IsKabulYaniti:
    gun = (govde.tarih if govde else None) or bugun()
    is_id = is_ekle(
        "app.isler.gun_sonu.gun_sonu_raporu_uret",
        gun.isoformat(),
        aciklama=f"Gün sonu raporu · {gun:%d.%m.%Y}",
    )
    if is_id is None:
        raise servis_yok("Kuyruk servisine (Redis) şu an erişilemiyor; rapor başlatılamadı")
    return IsKabulYaniti(
        is_id=is_id, durum="kuyrukta", mesaj="Gün sonu raporu kuyruğa alındı; worker hazırlayacak"
    )


@router.get(
    "/isler/{is_id}",
    response_model=IsDurumuYaniti,
    responses=hata_yanitlari(401, 403, 404, 503),
    summary="Arka plan işinin durumu",
)
def is_durumu_getir(is_id: str, _: Kimlik = Depends(rol_gerekli(YONETICI))) -> dict[str, Any]:
    durum = is_durumu(is_id)
    if durum is None:
        raise bulunamadi("İş bulunamadı (süresi dolmuş olabilir)")
    return durum


@router.get(
    "/bildirimler",
    response_model=Sayfali[BildirimYaniti],
    responses=hata_yanitlari(401, 403, 422),
    summary="Arka plan işlerinin ürettiği bildirimler",
    description="tur: hazirlik_tahmini ya da gun_sonu_raporu. En yeni bildirim en üstte.",
)
def bildirimler(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    tur: str | None = Query(default=None, max_length=40, examples=["gun_sonu_raporu"]),
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(GARSON, MUTFAK, YONETICI)),
) -> dict[str, Any]:
    sorgu = select(Bildirim).order_by(Bildirim.id.desc())
    if tur:
        sorgu = sorgu.where(Bildirim.tur == tur)
    kayitlar, toplam = sayfala(db, sorgu, sayfa)
    return sayfali_yanit([bildirim_yaniti(b) for b in kayitlar], toplam, sayfa)
