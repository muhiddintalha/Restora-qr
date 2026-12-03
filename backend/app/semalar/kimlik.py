from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class KayitIstegi(BaseModel):
    kullanici_adi: str = Field(
        min_length=3, max_length=30, pattern=r"^[A-Za-z0-9._-]+$", examples=["ayse.garson"]
    )
    parola: str = Field(min_length=8, max_length=72, examples=["guclu-parola-2026"])
    rol: Literal["garson", "mutfak", "yonetici"] = Field(
        default="garson",
        description="Açık kayıtta garson ya da mutfak seçilebilir; yönetici rolünü yalnızca yönetici verir",
    )
    ad: str | None = Field(default=None, max_length=60, examples=["Ayşe Demir"])

    @field_validator("parola")
    @classmethod
    def _bayt_siniri(cls, deger: str) -> str:
        if len(deger.encode("utf-8")) > 72:
            raise ValueError("parola en fazla 72 bayt olabilir")
        return deger


class KullaniciYaniti(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(examples=[5])
    kullanici_adi: str = Field(examples=["ayse.garson"])
    rol: str = Field(examples=["garson"])
    ad: str | None = Field(default=None, examples=["Ayşe Demir"])
    aktif: bool = True
    olusturma: datetime


class GirisIstegi(BaseModel):
    kullanici_adi: str = Field(min_length=1, max_length=64, examples=["garson"])
    parola: str = Field(min_length=1, max_length=256, examples=["demo12345"])


class TokenYaniti(BaseModel):
    token: str = Field(examples=["eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."])
    token_turu: Literal["bearer"] = "bearer"
    sure_sn: int = Field(examples=[28800])
    kullanici: KullaniciYaniti


class BenYaniti(BaseModel):
    rol: str = Field(examples=["garson"])
    kullanici_id: int | None = Field(default=None, examples=[2])
    kullanici_adi: str | None = Field(default=None, examples=["garson"])
    ad: str | None = Field(default=None, examples=["Elif Yıldız"])
    masa_id: int | None = Field(default=None, examples=[None])


class QrGirisIstegi(BaseModel):
    kod: str = Field(
        min_length=1,
        max_length=64,
        description="QR bağlantısının sonundaki kod: https://alan/m/<kod>",
        examples=["3.Xb2kQ9vL0aPzR7mN"],
    )


class MasaOzeti(BaseModel):
    id: int = Field(examples=[3])
    ad: str = Field(examples=["Masa 3"])
    bolge: str = Field(examples=["Salon"])


class OturumOzeti(BaseModel):
    id: int = Field(examples=[41])
    kisi_sayisi: int | None = Field(default=None, examples=[2])
    acilis: datetime


class QrGirisYaniti(BaseModel):
    token: str
    token_turu: Literal["bearer"] = "bearer"
    sure_sn: int = Field(examples=[14400])
    rol: Literal["musteri"] = "musteri"
    masa: MasaOzeti
    oturum: OturumOzeti | None = Field(
        default=None, description="Masa kapalıysa null; garson açınca canlı akışla bildirilir"
    )
