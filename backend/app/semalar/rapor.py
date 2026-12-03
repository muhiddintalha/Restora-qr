from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, Field


class SaatlikYogunluk(BaseModel):
    saat: int = Field(ge=0, le=23, examples=[13])
    etiket: str = Field(examples=["13:00"])
    siparis_sayisi: int = Field(examples=[9])
    ciro: float = Field(examples=[6420.0])
    ciro_kurus: int = Field(examples=[642000])


class CokSatan(BaseModel):
    urun_id: int = Field(examples=[8])
    ad: str = Field(examples=["Adana kebap"])
    adet: int = Field(examples=[17])
    ciro: float = Field(examples=[7650.0])
    ciro_kurus: int = Field(examples=[765000])


class RaporOzeti(BaseModel):
    siparis_sayisi: int = Field(examples=[57])
    ciro: float = Field(examples=[38710.0])
    ciro_kurus: int = Field(examples=[3871000])


class SatisRaporu(BaseModel):
    tarih: date
    saat_dilimi: str = Field(examples=["Europe/Istanbul"])
    hesaplanma: datetime
    saatlik: list[SaatlikYogunluk]
    en_cok_satanlar: list[CokSatan]
    ozet: RaporOzeti


class GunSonuIstegi(BaseModel):
    tarih: date | None = Field(default=None, description="Boşsa bugün (yerel saatle)")


class IsKabulYaniti(BaseModel):
    is_id: str = Field(examples=["5b0c3e0e-7a51-4f0b-9d4b-0b2f0f6b1c2d"])
    durum: str = Field(examples=["kuyrukta"])
    mesaj: str = Field(examples=["Gün sonu raporu kuyruğa alındı; worker hazırlayacak"])


class IsDurumuYaniti(BaseModel):
    is_id: str
    durum: str = Field(examples=["tamamlandi"])
    aciklama: str | None = None
    sonuc: dict[str, Any] | None = None
    hata: str | None = None
    kuyruga_girme: datetime | None = None
    bitis: datetime | None = None


class BildirimYaniti(BaseModel):
    id: int
    tur: str = Field(examples=["hazirlik_tahmini"])
    baslik: str = Field(examples=["Masa 3 · tahmini hazırlık 9 dk"])
    icerik: dict[str, Any] = Field(examples=[{"siparis_id": 52, "tahmini_dk": 9.7}])
    masa_id: int | None = None
    siparis_id: int | None = None
    is_id: str | None = None
    olusturma: datetime
