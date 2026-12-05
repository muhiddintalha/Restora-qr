from __future__ import annotations

from decimal import Decimal
from typing import Annotated, Any

from pydantic import BaseModel, Field

# TL cinsinden tutar girişi: en fazla iki ondalık basamak (ör. 245.50)
TutarGirdisi = Annotated[
    Decimal, Field(ge=0, le=1_000_000, decimal_places=2, examples=[245.5])
]


class HataYaniti(BaseModel):
    hata: str = Field(examples=["Masa oturumu kapalı; garson masayı açmadan sipariş verilemez"])


_ACIKLAMALAR = {
    400: "Bozuk JSON gövdesi ya da geçersiz QR biçimi",
    401: "Token yok, geçersiz ya da süresi dolmuş",
    403: "Rolünüz bu işleme yetmiyor",
    404: "Kayıt bulunamadı",
    409: "İş kuralı ihlali (ör. kapalı masa, tükenen ürün, geri alınamayan durum)",
    413: "Gövde ya da dosya çok büyük",
    415: "Desteklenmeyen içerik ya da dosya türü",
    422: "Alanlar doğrulanamadı (ör. adet 0, boyut 100'den büyük)",
    429: "Çok fazla istek (hatalı giriş denemesi ya da aynı masadan sık sipariş); Retry-After kadar bekleyin",
    503: "Veritabanı, Redis ya da kuyruk geçici olarak kullanılamıyor",
}


def hata_yanitlari(*kodlar: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI belgesine uç noktanın dönebileceği hata kodlarını ekler."""
    return {kod: {"model": HataYaniti, "description": _ACIKLAMALAR[kod]} for kod in kodlar}
