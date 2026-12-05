"""Müşteri girişi: masadaki imzalı QR bağlantısı müşterinin tek kimliğidir (hesap açmadan)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Path
from sqlalchemy.orm import Session

from app.alan.qr_imza import QrBicimHatasi, QrImzaHatasi, masa_kodunu_coz
from app.api.rota import JsonRota
from app.ayarlar import ayarlar
from app.guvenlik import MUSTERI
from app.guvenlik.token import token_uret
from app.hatalar import gecersiz_istek, yetki_yok
from app.semalar.kimlik import MasaOzeti, OturumOzeti, QrGirisIstegi, QrGirisYaniti
from app.semalar.ortak import hata_yanitlari
from app.semalar.siparis import SiparisIstegi, SiparisYaniti
from app.servisler.ortak import acik_oturum, masa_bul
from app.servisler.siparis_servisi import siparis_olustur
from app.veritabani import vt

router = APIRouter(prefix="/api/qr", tags=["Müşteri (QR)"], route_class=JsonRota)


def qr_kodunu_dogrula(kod: str) -> int:
    try:
        return masa_kodunu_coz(kod, ayarlar().qr_gizli_anahtar)
    except QrBicimHatasi as hata:
        raise gecersiz_istek(str(hata)) from hata
    except QrImzaHatasi as hata:
        raise yetki_yok(str(hata)) from hata


@router.post(
    "/giris",
    response_model=QrGirisYaniti,
    responses=hata_yanitlari(400, 403, 404, 422),
    summary="QR kodunu müşteri token'ına çevir",
    description="İmzası bozuk kod 403, biçimi bozuk kod 400 döner. Masa kapalı olsa da token "
    "verilir; sipariş denemesi o durumda 409 alır.",
)
def qr_giris(govde: QrGirisIstegi, db: Session = Depends(vt)) -> QrGirisYaniti:
    masa = masa_bul(db, qr_kodunu_dogrula(govde.kod))
    sure_sn = ayarlar().musteri_token_sure_dk * 60
    token = token_uret(
        konu=f"masa:{masa.id}", rol=MUSTERI, tur="musteri", sure_sn=sure_sn, ek={"masa_id": masa.id}
    )
    oturum = acik_oturum(db, masa.id)
    return QrGirisYaniti(
        token=token,
        sure_sn=sure_sn,
        masa=MasaOzeti(id=masa.id, ad=masa.ad, bolge=masa.bolge),
        oturum=OturumOzeti(id=oturum.id, kisi_sayisi=oturum.kisi_sayisi, acilis=oturum.acilis)
        if oturum
        else None,
    )


@router.post(
    "/{kod}/siparisler",
    status_code=201,
    response_model=SiparisYaniti,
    responses=hata_yanitlari(400, 403, 404, 409, 422, 429),
    summary="QR bağlantısıyla doğrudan sipariş ver",
    description="Token gerekmez; bağlantıdaki imzalı kod masayı belirler. Masa oturumu kapalıysa "
    "409, ürün tükendiyse 409, imza bozuksa 403 döner. Aynı masa oturumundan pencere içinde "
    "SIPARIS_SIKLIK_LIMITI'nden fazla sipariş gelirse (varsayılan dakikada 10) 429 döner.",
)
def qr_ile_siparis(
    govde: SiparisIstegi,
    kod: str = Path(max_length=64, examples=["3.Xb2kQ9vL0aPzR7mN"]),
    db: Session = Depends(vt),
) -> SiparisYaniti:
    masa_id = qr_kodunu_dogrula(kod)
    return siparis_olustur(db, masa_id=masa_id, istek=govde, kaynak=MUSTERI, kullanici_id=None)
