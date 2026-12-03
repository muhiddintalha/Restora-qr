from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, String, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.veritabani import Taban, simdi

ROLLER = ("yonetici", "garson", "mutfak")


class Kullanici(Taban):
    """Personel hesabı. Müşteriler hesap açmaz; QR kodla masa token'ı alır."""

    __tablename__ = "kullanicilar"
    __table_args__ = (
        CheckConstraint("rol IN ('yonetici', 'garson', 'mutfak')", name="ck_kullanicilar_rol"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kullanici_adi: Mapped[str] = mapped_column(String(30), unique=True)
    parola_hash: Mapped[str] = mapped_column(String(100))  # bcrypt özeti ($2b$...)
    rol: Mapped[str] = mapped_column(String(20))
    ad: Mapped[str | None] = mapped_column(String(60))
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )
