from __future__ import annotations

from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, false, func, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.veritabani import Taban, simdi


class Kategori(Taban):
    __tablename__ = "kategoriler"

    id: Mapped[int] = mapped_column(primary_key=True)
    ad: Mapped[str] = mapped_column(String(50), unique=True)
    sira: Mapped[int] = mapped_column(default=0, server_default="0")
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())


class Urun(Taban):
    __tablename__ = "urunler"
    __table_args__ = (
        CheckConstraint("fiyat_kurus >= 0", name="ck_urunler_fiyat"),
        CheckConstraint("hazirlik_dk > 0", name="ck_urunler_hazirlik"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    kategori_id: Mapped[int] = mapped_column(ForeignKey("kategoriler.id"), index=True)
    ad: Mapped[str] = mapped_column(String(80))
    aciklama: Mapped[str | None] = mapped_column(String(300))
    fiyat_kurus: Mapped[int]
    hazirlik_dk: Mapped[int] = mapped_column(default=10, server_default="10")
    tukendi: Mapped[bool] = mapped_column(default=False, server_default=false())
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())
    gorsel: Mapped[str | None] = mapped_column(String(255))
    sira: Mapped[int] = mapped_column(default=0, server_default="0")
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )
    guncelleme: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, onupdate=simdi, server_default=func.now()
    )

    secenekler: Mapped[list[UrunSecenegi]] = relationship(
        back_populates="urun",
        order_by="(UrunSecenegi.sira, UrunSecenegi.id)",
        lazy="selectin",
    )


class UrunSecenegi(Taban):
    """Ürün seçeneği (ör. Boyut: Büyük +20 TL). tek_secim=True olan gruptan tek seçim yapılır."""

    __tablename__ = "urun_secenekleri"
    __table_args__ = (CheckConstraint("ek_fiyat_kurus >= 0", name="ck_urun_secenekleri_ek_fiyat"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    urun_id: Mapped[int] = mapped_column(ForeignKey("urunler.id", ondelete="CASCADE"), index=True)
    grup: Mapped[str] = mapped_column(String(40), default="Seçenekler", server_default="Seçenekler")
    ad: Mapped[str] = mapped_column(String(60))
    ek_fiyat_kurus: Mapped[int] = mapped_column(default=0, server_default="0")
    tek_secim: Mapped[bool] = mapped_column(default=False, server_default=false())
    sira: Mapped[int] = mapped_column(default=0, server_default="0")
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())

    urun: Mapped[Urun] = relationship(back_populates="secenekler")
