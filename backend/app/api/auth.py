"""Kayıt, giriş (JWT) ve oturumdaki kimlik."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.ayarlar import ayarlar
from app.guvenlik import YONETICI
from app.guvenlik.giris_siniri import giris_sinirlayici
from app.guvenlik.parola import parola_dogrula, parola_hashle
from app.guvenlik.token import token_uret
from app.guvenlik.yetki import Kimlik, istege_bagli_kimlik, kimlik_al
from app.hatalar import cakisma, cok_fazla_istek, kimlik_gerekli, yetki_yok
from app.modeller import Kullanici
from app.semalar.kimlik import (
    BenYaniti,
    GirisIstegi,
    KayitIstegi,
    KullaniciYaniti,
    TokenYaniti,
)
from app.semalar.ortak import hata_yanitlari
from app.veritabani import vt

router = APIRouter(prefix="/api/auth", tags=["Kimlik doğrulama"], route_class=JsonRota)


@router.post(
    "/kayit",
    status_code=201,
    response_model=KullaniciYaniti,
    responses=hata_yanitlari(400, 401, 403, 409, 422),
    summary="Personel kaydı",
    description=(
        "Açık kayıtta garson ya da mutfak rolü alınabilir. Yönetici rolüyle kayıt için "
        "isteği bir yöneticinin token'ıyla gönderin."
    ),
)
def kayit(
    govde: KayitIstegi,
    db: Session = Depends(vt),
    kimlik: Kimlik | None = Depends(istege_bagli_kimlik),
) -> Kullanici:
    yonetici_mi = kimlik is not None and kimlik.rol == YONETICI
    if govde.rol == YONETICI and not yonetici_mi:
        raise yetki_yok("Yönetici hesabını yalnızca bir yönetici oluşturabilir")
    if not ayarlar().kayit_acik and not yonetici_mi:
        raise yetki_yok("Kayıt kapalı; hesabınızı yönetici oluşturmalı")

    kullanici_adi = govde.kullanici_adi.lower()
    if db.scalar(select(Kullanici.id).where(Kullanici.kullanici_adi == kullanici_adi)):
        raise cakisma("Bu kullanıcı adı zaten kayıtlı")
    kullanici = Kullanici(
        kullanici_adi=kullanici_adi,
        parola_hash=parola_hashle(govde.parola),
        rol=govde.rol,
        ad=govde.ad,
    )
    db.add(kullanici)
    try:
        db.commit()
    except IntegrityError as hata:  # aynı anda iki kayıt isteği
        db.rollback()
        raise cakisma("Bu kullanıcı adı zaten kayıtlı") from hata
    return kullanici


@router.post(
    "/giris",
    response_model=TokenYaniti,
    responses=hata_yanitlari(400, 401, 422, 429),
    summary="Giriş yap, JWT al",
    description="Aynı kullanıcı adıyla dakikada 5 hatalı denemeden sonra 429 döner.",
)
def giris(govde: GirisIstegi, db: Session = Depends(vt)) -> TokenYaniti:
    kullanici_adi = govde.kullanici_adi.strip().lower()
    sinirlayici = giris_sinirlayici()
    bekleme = sinirlayici.deneme_kaydet(kullanici_adi)
    if bekleme is not None:
        raise cok_fazla_istek(
            f"Bu kullanıcı için çok fazla hatalı giriş denemesi; {bekleme} sn sonra tekrar deneyin",
            bekleme,
        )
    kullanici = db.scalar(select(Kullanici).where(Kullanici.kullanici_adi == kullanici_adi))
    parola_dogru = parola_dogrula(govde.parola, kullanici.parola_hash if kullanici else None)
    if kullanici is None or not parola_dogru or not kullanici.aktif:
        raise kimlik_gerekli("Kullanıcı adı ya da parola hatalı")

    sinirlayici.basarili_giris(kullanici_adi)
    sure_sn = ayarlar().jwt_sure_dk * 60
    token = token_uret(konu=str(kullanici.id), rol=kullanici.rol, tur="personel", sure_sn=sure_sn)
    return TokenYaniti(
        token=token, sure_sn=sure_sn, kullanici=KullaniciYaniti.model_validate(kullanici)
    )


@router.get(
    "/ben",
    response_model=BenYaniti,
    responses=hata_yanitlari(401),
    summary="Token'ın sahibi",
)
def ben(kimlik: Kimlik = Depends(kimlik_al)) -> BenYaniti:
    return BenYaniti(
        rol=kimlik.rol,
        kullanici_id=kimlik.kullanici_id,
        kullanici_adi=kimlik.kullanici_adi,
        ad=kimlik.ad,
        masa_id=kimlik.masa_id,
    )
