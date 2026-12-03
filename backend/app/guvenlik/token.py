"""JWT üretimi ve doğrulaması.

Token türleri ("aud" alanı):
  personel — giriş yapan garson/mutfak/yönetici
  musteri  — QR kodla masaya bağlanan müşteri (hesap açmadan)
  akis     — SSE canlı akışına bağlanmak için kısa ömürlü bilet
Bir türün token'ı başka bir tür için kullanılamaz.
"""

from __future__ import annotations

import secrets
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.ayarlar import ayarlar
from app.hatalar import kimlik_gerekli

YAYINCI = "restoran-qr"
ALGORITMA = "HS256"
_AYRILMIS = {"iss", "aud", "sub", "iat", "nbf", "exp", "jti", "rol"}


def token_uret(
    *, konu: str, rol: str, tur: str, sure_sn: int, ek: dict[str, Any] | None = None
) -> str:
    simdi = datetime.now(UTC)
    yuk: dict[str, Any] = {
        "iss": YAYINCI,
        "aud": tur,
        "sub": konu,
        "rol": rol,
        "iat": simdi,
        "nbf": simdi,
        "exp": simdi + timedelta(seconds=sure_sn),
        "jti": secrets.token_urlsafe(8),
    }
    yuk.update({k: v for k, v in (ek or {}).items() if k not in _AYRILMIS})
    return jwt.encode(yuk, ayarlar().jwt_gizli_anahtar, algorithm=ALGORITMA)


def token_coz(token: str, *, turler: Iterable[str]) -> dict[str, Any]:
    try:
        return jwt.decode(
            token,
            ayarlar().jwt_gizli_anahtar,
            algorithms=[ALGORITMA],
            audience=list(turler),
            issuer=YAYINCI,
            leeway=5,
            options={"require": ["exp", "iat", "sub", "aud", "iss"]},
        )
    except jwt.ExpiredSignatureError as hata:
        raise kimlik_gerekli("Token'ın süresi doldu; yeniden giriş yapın") from hata
    except jwt.InvalidAudienceError as hata:
        raise kimlik_gerekli("Bu token bu işlem için kullanılamaz") from hata
    except jwt.PyJWTError as hata:
        raise kimlik_gerekli("Geçersiz token") from hata
