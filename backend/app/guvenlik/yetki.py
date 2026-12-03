"""Kimlik ve rol bağımlılıkları. Token yoksa 401, rol uygun değilse 403."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.guvenlik import MUSTERI, ROL_ETIKETLERI
from app.guvenlik.token import token_coz
from app.hatalar import kimlik_gerekli, yetki_yok
from app.modeller import Kullanici
from app.veritabani import vt

_bearer = HTTPBearer(
    auto_error=False,
    scheme_name="Token",
    description=(
        "Personel: POST /api/auth/giris ile alınan token. "
        "Müşteri: POST /api/qr/giris ile QR kodundan alınan token."
    ),
)


@dataclass(frozen=True)
class Kimlik:
    rol: str
    kullanici_id: int | None = None
    kullanici_adi: str | None = None
    ad: str | None = None
    masa_id: int | None = None

    @property
    def musteri_mi(self) -> bool:
        return self.rol == MUSTERI


def _kimligi_coz(token: str, db: Session) -> Kimlik:
    yuk = token_coz(token, turler=("personel", "musteri"))
    if yuk.get("aud") == "musteri":
        return Kimlik(rol=MUSTERI, masa_id=int(yuk["masa_id"]))
    kullanici = db.get(Kullanici, int(yuk["sub"]))
    if kullanici is None or not kullanici.aktif:
        raise kimlik_gerekli("Hesap bulunamadı ya da devre dışı")
    return Kimlik(
        rol=kullanici.rol,
        kullanici_id=kullanici.id,
        kullanici_adi=kullanici.kullanici_adi,
        ad=kullanici.ad,
    )


def kimlik_al(
    kimlik_bilgisi: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(vt),
) -> Kimlik:
    if kimlik_bilgisi is None:
        raise kimlik_gerekli()
    return _kimligi_coz(kimlik_bilgisi.credentials, db)


def istege_bagli_kimlik(
    kimlik_bilgisi: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(vt),
) -> Kimlik | None:
    if kimlik_bilgisi is None:
        return None
    return _kimligi_coz(kimlik_bilgisi.credentials, db)


def rol_gerekli(*roller: str) -> Callable[..., Kimlik]:
    etiket = ", ".join(ROL_ETIKETLERI.get(r, r) for r in roller)

    def kontrol(kimlik: Kimlik = Depends(kimlik_al)) -> Kimlik:
        if kimlik.rol not in roller:
            raise yetki_yok(f"Bu işlem için yetkiniz yok (gereken rol: {etiket})")
        return kimlik

    return kontrol
