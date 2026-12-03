"""Masalar, masa oturumu açma/kapatma ve QR bağlantıları."""

from __future__ import annotations

import base64
import io

import qrcode
from qrcode.image.svg import SvgPathImage
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.alan.para import tl, tl_metni
from app.alan.qr_imza import masa_kodu_olustur
from app.ayarlar import ayarlar
from app.guvenlik.yetki import Kimlik
from app.hatalar import cakisma
from app.modeller import Masa, MasaOturumu
from app.olaylar import olay_yayinla
from app.semalar.masa import (
    AcikOturumOzeti,
    MasaGuncelle,
    MasaOlustur,
    MasaYaniti,
    QrYaniti,
)
from app.servisler.donusum import oturum_yaniti
from app.servisler.ortak import (
    acik_oturum,
    aktif_bolmeyi_kapat,
    hesap_toplamlari,
    kalem_durum_sayilari,
    masa_bul,
    toplu_hesap_toplamlari,
)
from app.veritabani import simdi


def masa_yanitlari(db: Session, masalar: list[Masa]) -> list[MasaYaniti]:
    idler = [m.id for m in masalar]
    oturumlar = {
        o.masa_id: o
        for o in db.scalars(
            select(MasaOturumu).where(
                MasaOturumu.masa_id.in_(idler), MasaOturumu.durum == "acik"
            )
        )
    }
    oturum_idleri = [o.id for o in oturumlar.values()]
    toplamlar = toplu_hesap_toplamlari(db, oturum_idleri)
    durumlar = kalem_durum_sayilari(db, oturum_idleri)

    yanitlar = []
    for masa in masalar:
        oturum = oturumlar.get(masa.id)
        ozet = None
        if oturum is not None:
            toplam, odenen = toplamlar.get(oturum.id, (0, 0))
            ozet = AcikOturumOzeti(
                id=oturum.id,
                kisi_sayisi=oturum.kisi_sayisi,
                acilis=oturum.acilis,
                toplam=tl(toplam),
                toplam_kurus=toplam,
                odenen=tl(odenen),
                odenen_kurus=odenen,
                kalan=tl(toplam - odenen),
                kalan_kurus=toplam - odenen,
                kalem_durumlari=durumlar.get(oturum.id, {}),
            )
        yanitlar.append(
            MasaYaniti(
                id=masa.id,
                ad=masa.ad,
                bolge=masa.bolge,
                kapasite=masa.kapasite,
                sira=masa.sira,
                aktif=masa.aktif,
                durum="acik" if oturum else "kapali",
                oturum=ozet,
            )
        )
    return yanitlar


def masa_olustur(db: Session, istek: MasaOlustur) -> Masa:
    if db.scalar(select(Masa.id).where(Masa.ad == istek.ad)):
        raise cakisma(f"'{istek.ad}' adında bir masa zaten var")
    son_sira = db.scalar(select(Masa.sira).order_by(Masa.sira.desc()).limit(1)) or 0
    masa = Masa(ad=istek.ad, bolge=istek.bolge, kapasite=istek.kapasite, sira=son_sira + 1)
    db.add(masa)
    try:
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise cakisma(f"'{istek.ad}' adında bir masa zaten var") from hata
    return masa


def masa_guncelle(db: Session, masa_id: int, istek: MasaGuncelle) -> Masa:
    masa = db.get(Masa, masa_id)
    if masa is None:
        masa_bul(db, masa_id)  # 404 fırlatır
    degisiklikler = istek.model_dump(exclude_unset=True, exclude_none=True)
    for alan, deger in degisiklikler.items():
        setattr(masa, alan, deger)
    try:
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise cakisma("Bu masa adı başka bir masada kullanılıyor") from hata
    return masa


def oturum_ac(db: Session, masa_id: int, kisi_sayisi: int | None, kimlik: Kimlik) -> MasaOturumu:
    masa = masa_bul(db, masa_id, kilitle=True)  # aynı masayı aynı anda açma isteklerini sıraya sokar
    if acik_oturum(db, masa_id) is not None:
        raise cakisma(f"{masa.ad} zaten açık")
    oturum = MasaOturumu(
        masa_id=masa_id, durum="acik", kisi_sayisi=kisi_sayisi, acan_kullanici_id=kimlik.kullanici_id
    )
    db.add(oturum)
    try:
        db.commit()
    except IntegrityError as hata:
        db.rollback()
        raise cakisma(f"{masa.ad} zaten açık") from hata
    olay_yayinla(
        "oturum_acildi",
        {"masa_ad": masa.ad, "oturum": oturum_yaniti(oturum).model_dump(mode="json")},
        masa_id=masa_id,
    )
    return oturum


def masa_kapat(db: Session, masa_id: int, kimlik: Kimlik) -> MasaOturumu:
    masa = masa_bul(db, masa_id)
    oturum = acik_oturum(db, masa_id, kilitle=True)
    if oturum is None:
        raise cakisma(f"{masa.ad} zaten kapalı")
    toplam, odenen = hesap_toplamlari(db, oturum.id)
    kalan = toplam - odenen
    if kalan > 0:
        raise cakisma(
            f"Ödemesi tamamlanmamış masa kapatılamaz: {tl_metni(kalan)} TL ödenmedi"
        )
    oturum.durum = "kapali"
    oturum.kapanis = simdi()
    oturum.kapatan_kullanici_id = kimlik.kullanici_id
    aktif_bolmeyi_kapat(db, oturum.id)
    db.commit()
    olay_yayinla(
        "oturum_kapandi",
        {"masa_ad": masa.ad, "oturum": oturum_yaniti(oturum).model_dump(mode="json")},
        masa_id=masa_id,
    )
    return oturum


def _qr_svg(veri: str) -> str:
    gorsel = qrcode.make(veri, image_factory=SvgPathImage, box_size=10, border=2)
    tampon = io.BytesIO()
    gorsel.save(tampon)
    return "data:image/svg+xml;base64," + base64.b64encode(tampon.getvalue()).decode()


def qr_bilgisi(masa: Masa) -> QrYaniti:
    a = ayarlar()
    kod = masa_kodu_olustur(masa.id, a.qr_gizli_anahtar)
    baglanti = f"{a.genel_adres.rstrip('/')}/m/{kod}"
    return QrYaniti(
        masa_id=masa.id, masa_ad=masa.ad, kod=kod, baglanti=baglanti, qr_svg=_qr_svg(baglanti)
    )
