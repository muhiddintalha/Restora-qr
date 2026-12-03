"""Veritabanı bağlantısı ve oturum yönetimi (SQLAlchemy 2 + psycopg 3)."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from functools import lru_cache

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.ayarlar import ayarlar


class Taban(DeclarativeBase):
    """Bütün tabloların ortak tabanı."""


def simdi() -> datetime:
    return datetime.now(UTC)


@lru_cache
def motor() -> Engine:
    a = ayarlar()
    return create_engine(
        a.vt_url,
        pool_pre_ping=True,
        pool_size=a.vt_havuz_boyutu,
        max_overflow=5,
        pool_timeout=5,
        connect_args={
            "connect_timeout": a.vt_baglanti_zaman_asimi_sn,
            "options": f"-c statement_timeout={a.vt_sorgu_zaman_asimi_ms} -c timezone=UTC",
        },
    )


@lru_cache
def oturum_yapici() -> sessionmaker[Session]:
    return sessionmaker(bind=motor(), expire_on_commit=False)


def vt() -> Iterator[Session]:
    """FastAPI bağımlılığı: istek başına bir veritabanı oturumu."""
    oturum = oturum_yapici()()
    try:
        yield oturum
    finally:
        oturum.close()


@contextmanager
def vt_oturumu() -> Iterator[Session]:
    """Arka plan işleri ve komutlar için veritabanı oturumu."""
    oturum = oturum_yapici()()
    try:
        yield oturum
    finally:
        oturum.close()


def vt_erisilebilir_mi() -> bool:
    try:
        with motor().connect() as baglanti:
            baglanti.execute(text("SELECT 1"))
        return True
    except Exception:  # noqa: BLE001 — sağlık kontrolü her hatada "erişilemiyor" demeli
        return False
