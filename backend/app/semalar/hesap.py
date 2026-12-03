from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.semalar.ortak import TutarGirdisi


class ParcaAtamasi(BaseModel):
    kalem_id: int = Field(ge=1, examples=[118])
    adet: int | None = Field(
        default=None, ge=1, description="Boşsa kalemin kalan bütün adetleri", examples=[1]
    )


class ParcaIstegi(BaseModel):
    kalemler: list[ParcaAtamasi] = Field(default_factory=list, max_length=100)


class HesapBolIstegi(BaseModel):
    """Eşit bölme için kisi_sayisi, kalem bazında bölme için parcalar gönderin."""

    yontem: Literal["esit", "kalem"] = Field(examples=["esit"])
    kisi_sayisi: int | None = Field(default=None, ge=1, examples=[3])
    parcalar: list[ParcaIstegi] | None = Field(default=None, min_length=1, max_length=50)

    @model_validator(mode="after")
    def _yonteme_gore_alanlar(self) -> HesapBolIstegi:
        if self.yontem == "esit" and self.kisi_sayisi is None:
            raise ValueError("eşit bölmede kisi_sayisi zorunlu")
        if self.yontem == "kalem" and not self.parcalar:
            raise ValueError("kalem bazında bölmede parcalar zorunlu")
        return self


class OdemeIstegi(BaseModel):
    parca_id: int | None = Field(
        default=None, ge=1, description="Bölünmüş hesapta ödenecek parça", examples=[7]
    )
    tutar: TutarGirdisi | None = Field(
        default=None, description="Bölme yoksa ödenecek tutar; boşsa kalanın tamamı"
    )
    yontem: Literal["nakit", "kart"] = Field(default="kart", examples=["kart"])


class ParcaYaniti(BaseModel):
    id: int = Field(examples=[7])
    sira: int = Field(examples=[3])
    tutar: float = Field(examples=[33.34])
    tutar_kurus: int = Field(examples=[3334])
    odendi: bool = Field(examples=[False])
    kalemler: list[dict[str, Any]] | None = None


class BolmeYaniti(BaseModel):
    id: int
    yontem: Literal["esit", "kalem"]
    kisi_sayisi: int = Field(examples=[3])
    tutar: float = Field(examples=[100.0])
    tutar_kurus: int = Field(examples=[10000])
    olusturma: datetime
    parcalar: list[ParcaYaniti]


class OdemeYaniti(BaseModel):
    id: int
    oturum_id: int
    parca_id: int | None = None
    tutar: float = Field(examples=[33.34])
    tutar_kurus: int = Field(examples=[3334])
    yontem: str = Field(examples=["kart"])
    olusturma: datetime


class HesapKalemi(BaseModel):
    id: int
    urun_adi: str
    adet: int
    birim_fiyat: float
    birim_fiyat_kurus: int
    tutar: float
    tutar_kurus: int
    durum: str
    secenekler: list[dict[str, Any]] = []


class HesapOturumu(BaseModel):
    id: int
    masa_id: int
    masa_ad: str
    durum: Literal["acik", "kapali"]
    kisi_sayisi: int | None = None
    acilis: datetime
    kapanis: datetime | None = None


class HesapYaniti(BaseModel):
    oturum: HesapOturumu
    toplam: float = Field(examples=[100.0])
    toplam_kurus: int = Field(examples=[10000])
    odenen: float = Field(examples=[66.66])
    odenen_kurus: int = Field(examples=[6666])
    kalan: float = Field(examples=[33.34])
    kalan_kurus: int = Field(examples=[3334])
    kalemler: list[HesapKalemi]
    aktif_bolme: BolmeYaniti | None = None
    odemeler: list[OdemeYaniti]
