"""Masalar, masa oturumu (aç/kapat) ve QR bağlantıları."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.guvenlik import GARSON, YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.modeller import Masa, MasaOturumu
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri, sayfala, sayfali_yanit
from app.semalar.masa import (
    MasaGuncelle,
    MasaOlustur,
    MasaYaniti,
    OturumAcIstegi,
    OturumYaniti,
    QrYaniti,
)
from app.semalar.ortak import hata_yanitlari
from app.servisler import masa_servisi
from app.servisler.ortak import masa_bul
from app.veritabani import vt

router = APIRouter(prefix="/api/masalar", tags=["Masalar"], route_class=JsonRota)


@router.get(
    "",
    response_model=Sayfali[MasaYaniti],
    responses=hata_yanitlari(401, 403, 422),
    summary="Masaları listele (açık oturum özetiyle)",
)
def masalari_listele(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    bolge: str | None = None,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(GARSON, YONETICI)),
) -> dict[str, Any]:
    sorgu = select(Masa).where(Masa.aktif).order_by(Masa.sira, Masa.id)
    if bolge:
        sorgu = sorgu.where(Masa.bolge == bolge)
    masalar, toplam = sayfala(db, sorgu, sayfa)
    return sayfali_yanit(masa_servisi.masa_yanitlari(db, masalar), toplam, sayfa)


@router.post(
    "",
    status_code=201,
    response_model=MasaYaniti,
    responses=hata_yanitlari(400, 401, 403, 409, 422),
    summary="Masa ekle (yönetici)",
)
def masa_ekle(
    govde: MasaOlustur,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> MasaYaniti:
    masa = masa_servisi.masa_olustur(db, govde)
    return masa_servisi.masa_yanitlari(db, [masa])[0]


@router.get(
    "/{masa_id}",
    response_model=MasaYaniti,
    responses=hata_yanitlari(401, 403, 404),
    summary="Masa ayrıntısı",
)
def masa_getir(
    masa_id: int, db: Session = Depends(vt), _: Kimlik = Depends(rol_gerekli(GARSON, YONETICI))
) -> MasaYaniti:
    return masa_servisi.masa_yanitlari(db, [masa_bul(db, masa_id)])[0]


@router.patch(
    "/{masa_id}",
    response_model=MasaYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422),
    summary="Masayı güncelle (yönetici)",
)
def masa_duzenle(
    masa_id: int,
    govde: MasaGuncelle,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> MasaYaniti:
    masa = masa_servisi.masa_guncelle(db, masa_id, govde)
    return masa_servisi.masa_yanitlari(db, [masa])[0]


@router.get(
    "/{masa_id}/qr",
    response_model=QrYaniti,
    responses=hata_yanitlari(401, 403, 404),
    summary="Masanın imzalı QR bağlantısı",
)
def masa_qr(
    masa_id: int, db: Session = Depends(vt), _: Kimlik = Depends(rol_gerekli(GARSON, YONETICI))
) -> QrYaniti:
    return masa_servisi.qr_bilgisi(masa_bul(db, masa_id))


@router.post(
    "/{masa_id}/oturum",
    status_code=201,
    response_model=OturumYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422),
    summary="Masa oturumunu aç (yalnızca garson)",
    description="Masa oturumunu yalnızca garson açar; müşteri ya da diğer roller 403 alır. "
    "Masa zaten açıksa 409 döner.",
)
def oturum_ac(
    masa_id: int,
    govde: OturumAcIstegi | None = Body(default=None),
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(rol_gerekli(GARSON)),
) -> MasaOturumu:
    kisi_sayisi = govde.kisi_sayisi if govde else None
    return masa_servisi.oturum_ac(db, masa_id, kisi_sayisi, kimlik)


@router.post(
    "/{masa_id}/kapat",
    response_model=OturumYaniti,
    responses=hata_yanitlari(401, 403, 404, 409),
    summary="Masayı kapat (ödeme tamamlanmış olmalı)",
    description="Ödemesi tamamlanmamış masa kapatılamaz (409). Mutfak rolü 403 alır.",
)
def masa_kapat(
    masa_id: int, db: Session = Depends(vt), kimlik: Kimlik = Depends(rol_gerekli(GARSON, YONETICI))
) -> MasaOturumu:
    return masa_servisi.masa_kapat(db, masa_id, kimlik)
