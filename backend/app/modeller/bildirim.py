from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.veritabani import Taban, simdi


class Bildirim(Taban):
    """Arka plan işlerinin ürettiği bildirimler (/api/bildirimler)."""

    __tablename__ = "bildirimler"

    id: Mapped[int] = mapped_column(primary_key=True)
    tur: Mapped[str] = mapped_column(String(40), index=True)
    baslik: Mapped[str] = mapped_column(String(160))
    icerik: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    masa_id: Mapped[int | None] = mapped_column(ForeignKey("masalar.id"))
    siparis_id: Mapped[int | None] = mapped_column(ForeignKey("siparisler.id"))
    is_id: Mapped[str | None] = mapped_column(String(64))
    olusturma: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=simdi, server_default=func.now(), index=True
    )
