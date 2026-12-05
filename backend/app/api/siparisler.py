"""Siparişler. Müşteri kendi masasına, garson istediği masaya sipariş verir."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.guvenlik import GARSON, MUSTERI, YONETICI
from app.guvenlik.yetki import Kimlik, kimlik_al, rol_gerekli
from app.hatalar import islenemez
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri
from app.semalar.ortak import hata_yanitlari
from app.semalar.siparis import SiparisIstegi, SiparisYaniti
from app.servisler import siparis_servisi
from app.veritabani import vt

router = APIRouter(prefix="/api/siparisler", tags=["Siparişler"], route_class=JsonRota)


@router.post(
    "",
    status_code=201,
    response_model=SiparisYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422, 429),
    summary="Sipariş ver",
    description=(
        "Müşteri token'ıyla masa token'dan bulunur; garson masa_id göndermelidir. "
        "Masa oturumu kapalıysa 409 (T1), tükenen ürün varsa 409 (T2) döner. Müşteri siparişleri "
        "masa oturumu başına sınırlıdır (varsayılan dakikada 10, aşılınca 429); personel "
        "siparişleri sayılmaz."
    ),
)
def siparis_ver(
    govde: SiparisIstegi,
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(rol_gerekli(MUSTERI, GARSON, YONETICI)),
) -> SiparisYaniti:
    if kimlik.musteri_mi:
        masa_id = kimlik.masa_id
    elif govde.masa_id is None:
        raise islenemez("Geçersiz istek — masa_id: personel siparişinde zorunlu alan")
    else:
        masa_id = govde.masa_id
    return siparis_servisi.siparis_olustur(
        db, masa_id=masa_id, istek=govde, kaynak=kimlik.rol, kullanici_id=kimlik.kullanici_id
    )


@router.get(
    "",
    response_model=Sayfali[SiparisYaniti],
    responses=hata_yanitlari(401, 422),
    summary="Siparişleri listele",
    description="Müşteri yalnızca masasının açık oturumundaki siparişleri görür.",
)
def siparisleri_listele(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    masa_id: int | None = Query(default=None, ge=1),
    oturum_id: int | None = Query(default=None, ge=1),
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(kimlik_al),
) -> dict[str, Any]:
    if kimlik.musteri_mi:
        return siparis_servisi.musteri_siparisleri(db, sayfa, kimlik)
    return siparis_servisi.siparisleri_listele(db, sayfa, masa_id=masa_id, oturum_id=oturum_id)


@router.get(
    "/{siparis_id}",
    response_model=SiparisYaniti,
    responses=hata_yanitlari(401, 404),
    summary="Sipariş ayrıntısı",
)
def siparis_getir(
    siparis_id: int, db: Session = Depends(vt), kimlik: Kimlik = Depends(kimlik_al)
) -> SiparisYaniti:
    return siparis_servisi.siparis_getir(db, siparis_id, kimlik)
