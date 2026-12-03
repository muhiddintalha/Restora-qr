from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.veritabani import Taban, simdi


class Siparis(Taban):
    __tablename__ = "siparisler"
    __table_args__ = (
        CheckConstraint("kaynak IN ('musteri', 'garson', 'yonetici')", name="ck_siparisler_kaynak"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    oturum_id: Mapped[int] = mapped_column(ForeignKey("masa_oturumlari.id"), index=True)
    masa_id: Mapped[int] = mapped_column(ForeignKey("masalar.id"), index=True)
    kaynak: Mapped[str] = mapped_column(String(10))
    olusturan_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanicilar.id"))
    notu: Mapped[str | None] = mapped_column(String(200))
    toplam_kurus: Mapped[int]
    # Arka plan işi (worker) doldurur
    tahmini_hazirlik_dk: Mapped[float | None]
    kuyruktaki_kalem: Mapped[int | None]
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now(), index=True
    )

    kalemler: Mapped[list[SiparisKalemi]] = relationship(
        back_populates="siparis",
        order_by="SiparisKalemi.id",
        lazy="selectin",
        cascade="all, delete-orphan",
    )


class SiparisKalemi(Taban):
    """Sipariş kalemi. Ürün adı, fiyatı ve seçenekleri sipariş anındaki haliyle saklanır."""

    __tablename__ = "siparis_kalemleri"
    __table_args__ = (
        CheckConstraint("adet > 0", name="ck_siparis_kalemleri_adet"),
        CheckConstraint(
            "durum IN ('alindi', 'hazirlaniyor', 'hazir', 'servis_edildi')",
            name="ck_siparis_kalemleri_durum",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    siparis_id: Mapped[int] = mapped_column(
        ForeignKey("siparisler.id", ondelete="CASCADE"), index=True
    )
    oturum_id: Mapped[int] = mapped_column(ForeignKey("masa_oturumlari.id"), index=True)
    masa_id: Mapped[int] = mapped_column(ForeignKey("masalar.id"))
    urun_id: Mapped[int] = mapped_column(ForeignKey("urunler.id"), index=True)
    urun_adi: Mapped[str] = mapped_column(String(80))
    birim_fiyat_kurus: Mapped[int]
    adet: Mapped[int]
    secenekler: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )
    notu: Mapped[str | None] = mapped_column(String(200))
    tutar_kurus: Mapped[int]
    durum: Mapped[str] = mapped_column(
        String(20), default="alindi", server_default="alindi", index=True
    )
    durum_zamani: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )
    hazirlaniyor_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    hazir_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    servis_zamani: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )

    siparis: Mapped[Siparis] = relationship(back_populates="kalemler")
