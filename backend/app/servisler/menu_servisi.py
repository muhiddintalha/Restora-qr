"""Menü: kategoriler, ürünler, seçenekler, "tükendi" işareti ve ürün görselleri."""

from __future__ import annotations

import secrets
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.alan.para import kurus_cevir
from app.ayarlar import ayarlar
from app.hatalar import bulunamadi, cakisma, cok_buyuk, desteklenmeyen_tur, islenemez
from app.modeller import Kategori, Urun, UrunSecenegi
from app.olaylar import olay_yayinla
from app.semalar.menu import (
    KategoriOlustur,
    MenuKategorisi,
    MenuYaniti,
    SecenekOlustur,
    UrunGuncelle,
    UrunOlustur,
)
from app.servisler.donusum import urun_yaniti

IZINLI_GORSEL_TURLERI = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}


def menu(db: Session) -> MenuYaniti:
    kategoriler = db.scalars(
        select(Kategori).where(Kategori.aktif).order_by(Kategori.sira, Kategori.id)
    ).all()
    urunler = db.scalars(select(Urun).where(Urun.aktif).order_by(Urun.sira, Urun.id)).all()
    gruplu: dict[int, list] = {}
    for urun in urunler:
        gruplu.setdefault(urun.kategori_id, []).append(urun_yaniti(urun))
    return MenuYaniti(
        restoran_adi=ayarlar().restoran_adi,
        kategoriler=[
            MenuKategorisi(id=k.id, ad=k.ad, sira=k.sira, urunler=gruplu.get(k.id, []))
            for k in kategoriler
        ],
    )


def kategori_olustur(db: Session, istek: KategoriOlustur) -> Kategori:
    if db.scalar(select(Kategori.id).where(Kategori.ad == istek.ad)):
        raise cakisma(f"'{istek.ad}' kategorisi zaten var")
    kategori = Kategori(ad=istek.ad, sira=istek.sira)
    db.add(kategori)
    try:
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise cakisma(f"'{istek.ad}' kategorisi zaten var") from hata
    olay_yayinla("menu_guncellendi", {})
    return kategori


def urun_bul(db: Session, urun_id: int) -> Urun:
    urun = db.get(Urun, urun_id)
    if urun is None:
        raise bulunamadi("Ürün bulunamadı")
    return urun


def _kategori_dogrula(db: Session, kategori_id: int) -> None:
    if db.get(Kategori, kategori_id) is None:
        raise bulunamadi("Kategori bulunamadı")


def urun_olustur(db: Session, istek: UrunOlustur) -> Urun:
    _kategori_dogrula(db, istek.kategori_id)
    urun = Urun(
        kategori_id=istek.kategori_id,
        ad=istek.ad,
        aciklama=istek.aciklama,
        fiyat_kurus=kurus_cevir(istek.fiyat),
        hazirlik_dk=istek.hazirlik_dk,
        sira=istek.sira,
    )
    db.add(urun)
    db.commit()
    db.refresh(urun)
    olay_yayinla("menu_guncellendi", {"urun": urun_yaniti(urun).model_dump(mode="json")})
    return urun


def urun_guncelle(db: Session, urun_id: int, istek: UrunGuncelle) -> Urun:
    urun = urun_bul(db, urun_id)
    degisiklikler = istek.model_dump(exclude_unset=True, exclude_none=True)
    if "kategori_id" in degisiklikler:
        _kategori_dogrula(db, degisiklikler["kategori_id"])
    if "fiyat" in degisiklikler:
        degisiklikler["fiyat_kurus"] = kurus_cevir(degisiklikler.pop("fiyat"))
    for alan, deger in degisiklikler.items():
        setattr(urun, alan, deger)
    db.commit()
    db.refresh(urun)
    olay_yayinla("urun_guncellendi", {"urun": urun_yaniti(urun).model_dump(mode="json")})
    return urun


def tukendi_ayarla(db: Session, urun_id: int, tukendi: bool) -> Urun:
    """Mutfak ürünü tükendi/var olarak işaretler; müşteri ekranları anında güncellenir."""
    urun = db.scalar(select(Urun).where(Urun.id == urun_id).with_for_update())
    if urun is None:
        raise bulunamadi("Ürün bulunamadı")
    urun.tukendi = tukendi
    db.commit()
    db.refresh(urun)
    olay_yayinla("urun_guncellendi", {"urun": urun_yaniti(urun).model_dump(mode="json")})
    return urun


def secenek_ekle(db: Session, urun_id: int, istek: SecenekOlustur) -> UrunSecenegi:
    urun_bul(db, urun_id)
    secenek = UrunSecenegi(
        urun_id=urun_id,
        grup=istek.grup,
        ad=istek.ad,
        ek_fiyat_kurus=kurus_cevir(istek.ek_fiyat),
        tek_secim=istek.tek_secim,
        sira=istek.sira,
    )
    db.add(secenek)
    db.commit()
    olay_yayinla("menu_guncellendi", {})
    return secenek


def secenek_sil(db: Session, secenek_id: int) -> None:
    secenek = db.get(UrunSecenegi, secenek_id)
    if secenek is None or not secenek.aktif:
        raise bulunamadi("Seçenek bulunamadı")
    secenek.aktif = False  # geçmiş siparişler bozulmasın diye kayıt silinmez
    db.commit()
    olay_yayinla("menu_guncellendi", {})


def _gorsel_uzantisi(veri: bytes) -> str | None:
    """Dosya türünü uzantıya ya da başlığa değil, içeriğin ilk baytlarına bakarak belirler."""
    if veri.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if veri.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if len(veri) >= 12 and veri[:4] == b"RIFF" and veri[8:12] == b"WEBP":
        return "webp"
    return None


def gorsel_kaydet(db: Session, urun_id: int, icerik_turu: str | None, veri: bytes) -> Urun:
    urun = urun_bul(db, urun_id)
    azami = ayarlar().yukleme_maks_bayt
    if len(veri) > azami:
        raise cok_buyuk(f"Görsel en fazla {azami // 1024} KB olabilir")
    if not veri:
        raise islenemez("Geçersiz istek — dosya: boş dosya yüklenemez")
    tur = (icerik_turu or "").split(";", 1)[0].strip().lower()
    uzanti = _gorsel_uzantisi(veri)
    if tur not in IZINLI_GORSEL_TURLERI or uzanti is None:
        raise desteklenmeyen_tur("Yalnızca JPEG, PNG ya da WEBP görsel yüklenebilir")

    klasor = Path(ayarlar().yukleme_klasoru) / "urunler"
    klasor.mkdir(parents=True, exist_ok=True)
    dosya_adi = f"{urun.id}-{secrets.token_hex(4)}.{uzanti}"
    gecici = klasor / f".{dosya_adi}.yukleniyor"
    gecici.write_bytes(veri)
    gecici.replace(klasor / dosya_adi)

    if urun.gorsel:
        eski = klasor / Path(urun.gorsel).name  # yalnızca kendi klasörümüzdeki dosya silinir
        eski.unlink(missing_ok=True)
    urun.gorsel = f"/yuklemeler/urunler/{dosya_adi}"
    db.commit()
    db.refresh(urun)
    olay_yayinla("urun_guncellendi", {"urun": urun_yaniti(urun).model_dump(mode="json")})
    return urun
