"""Alembic ortamı: bağlantı ayarlarını uygulamanın ortam değişkenlerinden alır."""

from __future__ import annotations

from alembic import context
from sqlalchemy import create_engine, pool
from sqlalchemy.engine import URL

import app.modeller  # noqa: F401 — tabloları metadata'ya kaydeder
from app.ayarlar import ayarlar
from app.loglama import loglari_ayarla
from app.veritabani import Taban

loglari_ayarla(ayarlar().log_seviyesi)
hedef_metadata = Taban.metadata


def _url_metni() -> str:
    url = ayarlar().vt_url
    return url.render_as_string(hide_password=False) if isinstance(url, URL) else url


def offline_calistir() -> None:
    context.configure(
        url=_url_metni(),
        target_metadata=hedef_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def online_calistir() -> None:
    motor = create_engine(ayarlar().vt_url, poolclass=pool.NullPool)
    with motor.connect() as baglanti:
        context.configure(connection=baglanti, target_metadata=hedef_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    offline_calistir()
else:
    online_calistir()
