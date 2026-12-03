from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class MasaOlustur(BaseModel):
    ad: str = Field(min_length=1, max_length=40, examples=["Masa 13"])
    bolge: str = Field(default="Salon", min_length=1, max_length=30, examples=["Bahçe"])
    kapasite: int = Field(default=4, ge=1, le=50, examples=[4])


class MasaGuncelle(BaseModel):
    ad: str | None = Field(default=None, min_length=1, max_length=40)
    bolge: str | None = Field(default=None, min_length=1, max_length=30)
    kapasite: int | None = Field(default=None, ge=1, le=50)
    aktif: bool | None = None


class AcikOturumOzeti(BaseModel):
    id: int = Field(examples=[41])
    kisi_sayisi: int | None = Field(default=None, examples=[2])
    acilis: datetime
    toplam: float = Field(examples=[810.0])
    toplam_kurus: int = Field(examples=[81000])
    odenen: float = Field(examples=[0.0])
    odenen_kurus: int = Field(examples=[0])
    kalan: float = Field(examples=[810.0])
    kalan_kurus: int = Field(examples=[81000])
    kalem_durumlari: dict[str, int] = Field(examples=[{"alindi": 1, "hazir": 2}])


class MasaYaniti(BaseModel):
    id: int = Field(examples=[3])
    ad: str = Field(examples=["Masa 3"])
    bolge: str = Field(examples=["Salon"])
    kapasite: int = Field(examples=[4])
    sira: int = Field(examples=[3])
    aktif: bool = True
    durum: Literal["acik", "kapali"] = Field(examples=["acik"])
    oturum: AcikOturumOzeti | None = None


class OturumAcIstegi(BaseModel):
    kisi_sayisi: int | None = Field(default=None, ge=1, le=50, examples=[2])


class OturumYaniti(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[41])
    masa_id: int = Field(examples=[3])
    durum: Literal["acik", "kapali"] = Field(examples=["acik"])
    kisi_sayisi: int | None = Field(default=None, examples=[2])
    acilis: datetime
    kapanis: datetime | None = None


class QrYaniti(BaseModel):
    masa_id: int = Field(examples=[3])
    masa_ad: str = Field(examples=["Masa 3"])
    kod: str = Field(examples=["3.Xb2kQ9vL0aPzR7mN"])
    baglanti: str = Field(examples=["https://kekik.duckdns.org/m/3.Xb2kQ9vL0aPzR7mN"])
    qr_svg: str = Field(description="QR görseli (data:image/svg+xml;base64,...)")
