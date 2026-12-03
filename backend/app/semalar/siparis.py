from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

KalemDurumu = Literal["alindi", "hazirlaniyor", "hazir", "servis_edildi"]


class KalemIstegi(BaseModel):
    urun_id: int = Field(ge=1, examples=[7])
    adet: int = Field(ge=1, examples=[2], description="1 ile SIPARIS_MAKS_ADET (varsayılan 50) arası")
    secenek_idleri: list[int] = Field(default_factory=list, max_length=12, examples=[[12, 15]])
    notu: str | None = Field(default=None, max_length=200, examples=["Soğansız olsun"])


class SiparisIstegi(BaseModel):
    kalemler: list[KalemIstegi] = Field(min_length=1, max_length=50)
    notu: str | None = Field(default=None, max_length=200, examples=["Çocuk için ek tabak"])
    masa_id: int | None = Field(
        default=None,
        ge=1,
        description="Personel sipariş girerken zorunludur; müşteri token'ında masa zaten bellidir",
    )


class SecimYaniti(BaseModel):
    id: int = Field(examples=[12])
    grup: str = Field(examples=["Porsiyon"])
    ad: str = Field(examples=["1,5 porsiyon"])
    ek_fiyat: float = Field(examples=[150.0])
    ek_fiyat_kurus: int = Field(examples=[15000])


class KalemYaniti(BaseModel):
    id: int = Field(examples=[118])
    siparis_id: int = Field(examples=[52])
    masa_id: int = Field(examples=[3])
    masa_ad: str = Field(examples=["Masa 3"])
    urun_id: int = Field(examples=[7])
    urun_adi: str = Field(examples=["Izgara köfte"])
    adet: int = Field(examples=[2])
    birim_fiyat: float = Field(examples=[540.0])
    birim_fiyat_kurus: int = Field(examples=[54000])
    tutar: float = Field(examples=[1080.0])
    tutar_kurus: int = Field(examples=[108000])
    secenekler: list[SecimYaniti] = []
    notu: str | None = None
    siparis_notu: str | None = None
    durum: KalemDurumu = Field(examples=["alindi"])
    durum_etiketi: str = Field(examples=["alındı"])
    durum_zamani: datetime
    olusturma: datetime


class SiparisYaniti(BaseModel):
    id: int = Field(examples=[52])
    oturum_id: int = Field(examples=[41])
    masa_id: int = Field(examples=[3])
    masa_ad: str = Field(examples=["Masa 3"])
    kaynak: str = Field(examples=["musteri"])
    notu: str | None = None
    toplam: float = Field(examples=[1180.0])
    toplam_kurus: int = Field(examples=[118000])
    tahmini_hazirlik_dk: float | None = Field(
        default=None, description="Worker hesaplar; birkaç saniye içinde dolar", examples=[9.7]
    )
    kuyruktaki_kalem: int | None = Field(default=None, examples=[7])
    olusturma: datetime
    kalemler: list[KalemYaniti]


class DurumIstegi(BaseModel):
    durum: KalemDurumu = Field(examples=["hazirlaniyor"])
