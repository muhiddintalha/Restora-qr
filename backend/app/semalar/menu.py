from __future__ import annotations

from pydantic import BaseModel, Field

from app.semalar.ortak import TutarGirdisi


class KategoriOlustur(BaseModel):
    ad: str = Field(min_length=1, max_length=50, examples=["Kahvaltılıklar"])
    sira: int = Field(default=0, ge=0, le=1000)


class KategoriYaniti(BaseModel):
    id: int = Field(examples=[1])
    ad: str = Field(examples=["Çorbalar"])
    sira: int = Field(examples=[1])
    aktif: bool = True


class SecenekOlustur(BaseModel):
    grup: str = Field(default="Seçenekler", min_length=1, max_length=40, examples=["Boyut"])
    ad: str = Field(min_length=1, max_length=60, examples=["Büyük boy"])
    ek_fiyat: TutarGirdisi = Field(default=0, examples=[20])
    tek_secim: bool = Field(default=False, description="True ise bu gruptan yalnızca bir seçim yapılır")
    sira: int = Field(default=0, ge=0, le=1000)


class SecenekYaniti(BaseModel):
    id: int = Field(examples=[12])
    urun_id: int = Field(examples=[7])
    grup: str = Field(examples=["Porsiyon"])
    ad: str = Field(examples=["1,5 porsiyon"])
    ek_fiyat: float = Field(examples=[150.0])
    ek_fiyat_kurus: int = Field(examples=[15000])
    tek_secim: bool = Field(examples=[True])
    sira: int = Field(examples=[2])
    aktif: bool = True


class UrunOlustur(BaseModel):
    kategori_id: int = Field(ge=1, examples=[3])
    ad: str = Field(min_length=1, max_length=80, examples=["Beyti kebap"])
    aciklama: str | None = Field(default=None, max_length=300, examples=["Lavaşa sarılı, yoğurtlu"])
    fiyat: TutarGirdisi = Field(examples=[480])
    hazirlik_dk: int = Field(default=10, ge=1, le=240, examples=[18])
    sira: int = Field(default=0, ge=0, le=1000)


class UrunGuncelle(BaseModel):
    kategori_id: int | None = Field(default=None, ge=1)
    ad: str | None = Field(default=None, min_length=1, max_length=80)
    aciklama: str | None = Field(default=None, max_length=300)
    fiyat: TutarGirdisi | None = None
    hazirlik_dk: int | None = Field(default=None, ge=1, le=240)
    sira: int | None = Field(default=None, ge=0, le=1000)
    tukendi: bool | None = None
    aktif: bool | None = None


class TukendiIstegi(BaseModel):
    tukendi: bool = Field(examples=[True])


class UrunYaniti(BaseModel):
    id: int = Field(examples=[7])
    kategori_id: int = Field(examples=[3])
    ad: str = Field(examples=["Izgara köfte"])
    aciklama: str | None = Field(default=None, examples=["Kasap köfte, közlenmiş biber"])
    fiyat: float = Field(examples=[390.0])
    fiyat_kurus: int = Field(examples=[39000])
    hazirlik_dk: int = Field(examples=[15])
    tukendi: bool = Field(examples=[False])
    aktif: bool = True
    gorsel: str | None = Field(default=None, examples=["/yuklemeler/urunler/7-a1b2c3.webp"])
    sira: int = Field(examples=[1])
    secenekler: list[SecenekYaniti] = []


class MenuKategorisi(BaseModel):
    id: int
    ad: str
    sira: int
    urunler: list[UrunYaniti]


class MenuYaniti(BaseModel):
    restoran_adi: str = Field(examples=["Kekik Lokanta"])
    kategoriler: list[MenuKategorisi]


class SilmeYaniti(BaseModel):
    silindi: bool = True
