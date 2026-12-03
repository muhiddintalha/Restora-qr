"""Masaya özel, imzalı QR kodları.

Kod biçimi: "<masa_id>.<imza>"  (ör. "7.Qm9zdW5kYS1pbXph")
İmza, HMAC-SHA256(gizli anahtar, "masa:<id>") değerinin base64url ilk 16
karakteridir. Gizli anahtarı bilmeyen biri başka bir masanın kodunu üretemez;
kodun herhangi bir karakteri değişirse imza tutmaz.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import re

IMZA_UZUNLUGU = 16
_KOD_DESENI = re.compile(rf"(\d{{1,9}})\.([A-Za-z0-9_-]{{{IMZA_UZUNLUGU}}})")


class QrBicimHatasi(ValueError):
    """Kod beklenen biçimde değil (API: 400)."""


class QrImzaHatasi(ValueError):
    """Kodun imzası tutmuyor (API: 403)."""


def _imza(masa_id: int, anahtar: str) -> str:
    ozet = hmac.new(anahtar.encode(), f"masa:{masa_id}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(ozet).decode().rstrip("=")[:IMZA_UZUNLUGU]


def masa_kodu_olustur(masa_id: int, anahtar: str) -> str:
    if masa_id < 1:
        raise ValueError("Masa kimliği pozitif olmalı")
    return f"{masa_id}.{_imza(masa_id, anahtar)}"


def masa_kodunu_coz(kod: str, anahtar: str) -> int:
    """Kodu doğrular ve masa kimliğini döner."""
    eslesme = _KOD_DESENI.fullmatch(kod.strip()) if isinstance(kod, str) else None
    if eslesme is None or int(eslesme.group(1)) < 1:
        raise QrBicimHatasi("QR kodunun biçimi geçersiz")
    masa_id = int(eslesme.group(1))
    if not hmac.compare_digest(eslesme.group(2), _imza(masa_id, anahtar)):
        raise QrImzaHatasi("QR kodunun imzası geçersiz; bağlantı değiştirilmiş olabilir")
    return masa_id
