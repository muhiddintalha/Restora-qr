"""Parola özetleme (bcrypt). Veritabanına parola değil, $2b$... özeti yazılır."""

from __future__ import annotations

from functools import lru_cache

import bcrypt

from app.ayarlar import ayarlar


def parola_hashle(parola: str) -> str:
    return bcrypt.hashpw(parola.encode("utf-8"), bcrypt.gensalt(ayarlar().bcrypt_tur)).decode()


@lru_cache
def _sahte_ozet() -> bytes:
    # Kullanıcı bulunamadığında da aynı sürede yanıt vermek için kullanılır
    # (yanıt süresinden kullanıcı adının var olup olmadığı anlaşılmasın).
    return bcrypt.hashpw(b"zamanlama-esitleme", bcrypt.gensalt(ayarlar().bcrypt_tur))


def parola_dogrula(parola: str, ozet: str | None) -> bool:
    hedef = ozet.encode() if ozet else _sahte_ozet()
    try:
        eslesti = bcrypt.checkpw(parola.encode("utf-8"), hedef)
    except ValueError:  # 72 bayttan uzun parola ya da bozuk özet
        return False
    return eslesti and ozet is not None
