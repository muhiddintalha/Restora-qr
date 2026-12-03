from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, func, text, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.veritabani import Taban, simdi


class HesapBolme(Taban):
    """Hesabın bölünmesi. Bir oturumda aynı anda tek aktif bölme olabilir."""

    __tablename__ = "hesap_bolmeleri"
    __table_args__ = (
        CheckConstraint("yontem IN ('esit', 'kalem')", name="ck_hesap_bolmeleri_yontem"),
        Index(
            "uq_hesap_bolmeleri_tek_aktif",
            "oturum_id",
            unique=True,
            postgresql_where=text("aktif"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    oturum_id: Mapped[int] = mapped_column(ForeignKey("masa_oturumlari.id"), index=True)
    yontem: Mapped[str] = mapped_column(String(10))
    tutar_kurus: Mapped[int]  # bölünen tutar (bölme anındaki kalan)
    kisi_sayisi: Mapped[int]
    aktif: Mapped[bool] = mapped_column(default=True, server_default=true())
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now()
    )

    parcalar: Mapped[list[HesapParcasi]] = relationship(
        order_by="HesapParcasi.sira", lazy="selectin", cascade="all, delete-orphan"
    )


class HesapParcasi(Taban):
    __tablename__ = "hesap_parcalari"

    id: Mapped[int] = mapped_column(primary_key=True)
    bolme_id: Mapped[int] = mapped_column(
        ForeignKey("hesap_bolmeleri.id", ondelete="CASCADE"), index=True
    )
    sira: Mapped[int]
    tutar_kurus: Mapped[int]
    # Kalem bazında bölmede bu parçanın kalemleri: [{"kalem_id": 3, "adet": 1}, ...]
    kalemler: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)


class Odeme(Taban):
    __tablename__ = "odemeler"
    __table_args__ = (
        CheckConstraint("tutar_kurus > 0", name="ck_odemeler_tutar"),
        CheckConstraint("yontem IN ('nakit', 'kart')", name="ck_odemeler_yontem"),
        # Bir hesap parçası yalnızca bir kez ödenebilir (eşzamanlı ödemelere karşı)
        Index(
            "uq_odemeler_parca",
            "parca_id",
            unique=True,
            postgresql_where=text("parca_id IS NOT NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    oturum_id: Mapped[int] = mapped_column(ForeignKey("masa_oturumlari.id"), index=True)
    parca_id: Mapped[int | None] = mapped_column(ForeignKey("hesap_parcalari.id"))
    tutar_kurus: Mapped[int]
    yontem: Mapped[str] = mapped_column(String(10))
    alan_kullanici_id: Mapped[int | None] = mapped_column(ForeignKey("kullanicilar.id"))
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now(), index=True
    )
