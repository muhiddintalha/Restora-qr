from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text, true
from sqlalchemy.orm import Mapped, mapped_column

from app.veritabani import Taban, simdi


class Masa(Taban):
    __tablename__ = "masalar"

    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(40), unique=True)
    bolge: Mapped[str] = mapped_column(String(30), default="Salon", server_default="Salon")
    kapasite: Mapped[int] = mapped_column(default=4, server_default="4")
    sira: Mapped[int] = mapped_column(default=0, server_default="0")
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )


class MasaOturumu(Taban):
    """Garsonun açtığı masa oturumu. Bir masada aynı anda tek açık oturum olabilir."""

    __tablename__ = "masa_oturumlari"
    __table_args__ = (
        CheckConstraint("durum IN ('acik', 'kapali')", name="ck_masa_oturumlari_durum"),
        # Eşzamanlı iki "masayı aç" isteğinden yalnızca biri başarılı olabilir
        Index(
            "uq_masa_oturumlari_tek_acik",
            "masa_id",
            unique=True,
            postgresql_where=text("durum = 'acik'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    masa_id: Mapped[int] = mapped_column(ForeignKey("masalar.id"), index=True)
    durum: Mapped[str] = mapped_column(String(10), default="acik", server_default="acik")
    kisi_sayisi: Mapped[int | None]
    acan_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanicilar.id"))
    kapatan_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanicilar.id"))
    acilis: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )
    kapanis: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
