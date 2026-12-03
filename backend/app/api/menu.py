"""Menü, kategoriler, ürünler, ürün seçenekleri ve "tükendi" işareti."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.guvenlik import MUTFAK, YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.modeller import Kategori, Urun, UrunSecenegi
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri, sayfala, sayfali_yanit
from app.semalar.menu import (
    KategoriOlustur,
    KategoriYaniti,
    MenuYaniti,
    SecenekOlustur,
    SecenekYaniti,
    SilmeYaniti,
    TukendiIstegi,
    UrunGuncelle,
    UrunOlustur,
    UrunYaniti,
)
from app.semalar.ortak import hata_yanitlari
from app.servisler import menu_servisi
from app.servisler.donusum import secenek_yaniti, urun_yaniti
from app.veritabani import vt

router = APIRouter(prefix="/api", tags=["Menü"], route_class=JsonRota)


@router.get("/menu", response_model=MenuYaniti, summary="Kategorilere göre menü (herkese açık)")
def menu_getir(db: Session = Depends(vt)) -> MenuYaniti:
    return menu_servisi.menu(db)


@router.get(
    "/kategoriler",
    response_model=Sayfali[KategoriYaniti],
    responses=hata_yanitlari(422),
    summary="Kategorileri listele",
)
def kategorileri_listele(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri), db: Session = Depends(vt)
) -> dict[str, Any]:
    sorgu = select(Kategori).where(Kategori.aktif).order_by(Kategori.sira, Kategori.id)
    kategoriler, toplam = sayfala(db, sorgu, sayfa)
    return sayfali_yanit(
        [KategoriYaniti(id=k.id, ad=k.ad, sira=k.sira, aktif=k.aktif) for k in kategoriler],
        toplam,
        sayfa,
    )


@router.post(
    "/kategoriler",
    status_code=201,
    response_model=KategoriYaniti,
    responses=hata_yanitlari(400, 401, 403, 409, 422),
    summary="Kategori ekle (yönetici)",
)
def kategori_ekle(
    govde: KategoriOlustur, db: Session = Depends(vt), _: Kimlik = Depends(rol_gerekli(YONETICI))
) -> KategoriYaniti:
    k = menu_servisi.kategori_olustur(db, govde)
    return KategoriYaniti(id=k.id, ad=k.ad, sira=k.sira, aktif=k.aktif)


@router.get(
    "/urunler",
    response_model=Sayfali[UrunYaniti],
    responses=hata_yanitlari(422),
    summary="Ürünleri listele",
)
def urunleri_listele(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    kategori_id: int | None = Query(default=None, ge=1),
    ara: str | None = Query(default=None, max_length=50, description="Ürün adında arama"),
    db: Session = Depends(vt),
) -> dict[str, Any]:
    sorgu = select(Urun).where(Urun.aktif).order_by(Urun.kategori_id, Urun.sira, Urun.id)
    if kategori_id is not None:
        sorgu = sorgu.where(Urun.kategori_id == kategori_id)
    if ara:
        sorgu = sorgu.where(Urun.ad.ilike(f"%{ara}%"))
    urunler, toplam = sayfala(db, sorgu, sayfa)
    return sayfali_yanit([urun_yaniti(u) for u in urunler], toplam, sayfa)


@router.post(
    "/urunler",
    status_code=201,
    response_model=UrunYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 422),
    summary="Menüye ürün ekle (yönetici)",
    description="Mutfak ve garson rolleri 403 alır.",
)
def urun_ekle(
    govde: UrunOlustur, db: Session = Depends(vt), _: Kimlik = Depends(rol_gerekli(YONETICI))
) -> UrunYaniti:
    return urun_yaniti(menu_servisi.urun_olustur(db, govde))


@router.get(
    "/urunler/{urun_id}",
    response_model=UrunYaniti,
    responses=hata_yanitlari(404),
    summary="Ürün ayrıntısı",
)
def urun_getir(urun_id: int, db: Session = Depends(vt)) -> UrunYaniti:
    return urun_yaniti(menu_servisi.urun_bul(db, urun_id))


@router.patch(
    "/urunler/{urun_id}",
    response_model=UrunYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 422),
    summary="Ürünü güncelle (yönetici)",
)
def urun_duzenle(
    urun_id: int,
    govde: UrunGuncelle,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> UrunYaniti:
    return urun_yaniti(menu_servisi.urun_guncelle(db, urun_id, govde))


@router.patch(
    "/urunler/{urun_id}/tukendi",
    response_model=UrunYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 422),
    summary="Ürünü tükendi / var olarak işaretle (mutfak)",
    description="Tükendi işaretli ürün sipariş edilince 409 döner.",
)
def tukendi_isaretle(
    urun_id: int,
    govde: TukendiIstegi,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(MUTFAK, YONETICI)),
) -> UrunYaniti:
    return urun_yaniti(menu_servisi.tukendi_ayarla(db, urun_id, govde.tukendi))


@router.get(
    "/urunler/{urun_id}/secenekler",
    response_model=Sayfali[SecenekYaniti],
    responses=hata_yanitlari(404, 422),
    summary="Ürün seçeneklerini listele",
)
def secenekleri_listele(
    urun_id: int, sayfa: SayfaIstegi = Depends(sayfa_parametreleri), db: Session = Depends(vt)
) -> dict[str, Any]:
    menu_servisi.urun_bul(db, urun_id)
    sorgu = (
        select(UrunSecenegi)
        .where(UrunSecenegi.urun_id == urun_id, UrunSecenegi.aktif)
        .order_by(UrunSecenegi.sira, UrunSecenegi.id)
    )
    secenekler, toplam = sayfala(db, sorgu, sayfa)
    return sayfali_yanit([secenek_yaniti(s) for s in secenekler], toplam, sayfa)


@router.post(
    "/urunler/{urun_id}/secenekler",
    status_code=201,
    response_model=SecenekYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 422),
    summary="Ürüne seçenek ekle (yönetici)",
)
def secenek_ekle(
    urun_id: int,
    govde: SecenekOlustur,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> SecenekYaniti:
    return secenek_yaniti(menu_servisi.secenek_ekle(db, urun_id, govde))


@router.delete(
    "/secenekler/{secenek_id}",
    response_model=SilmeYaniti,
    responses=hata_yanitlari(401, 403, 404),
    summary="Seçeneği kaldır (yönetici)",
)
def secenek_sil(
    secenek_id: int, db: Session = Depends(vt), _: Kimlik = Depends(rol_gerekli(YONETICI))
) -> SilmeYaniti:
    menu_servisi.secenek_sil(db, secenek_id)
    return SilmeYaniti()
