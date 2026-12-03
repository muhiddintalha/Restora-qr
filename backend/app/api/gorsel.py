"""Ürün görseli yükleme (multipart). Tür denetimi 415, boyut denetimi 413 döner."""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.orm import Session

from app.ayarlar import ayarlar
from app.guvenlik import YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.semalar.menu import UrunYaniti
from app.semalar.ortak import hata_yanitlari
from app.servisler import menu_servisi
from app.servisler.donusum import urun_yaniti
from app.veritabani import vt

router = APIRouter(prefix="/api", tags=["Menü"])


@router.post(
    "/urunler/{urun_id}/gorsel",
    response_model=UrunYaniti,
    responses=hata_yanitlari(401, 403, 404, 413, 415, 422),
    summary="Ürün görseli yükle (yönetici)",
    description="Yalnızca JPEG, PNG ya da WEBP; en fazla YUKLEME_MAKS_BAYT (varsayılan 2 MB). "
    "Tür, dosya içeriğinin ilk baytlarından denetlenir.",
)
def gorsel_yukle(
    urun_id: int,
    dosya: UploadFile = File(description="Görsel dosyası"),
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> UrunYaniti:
    veri = dosya.file.read(ayarlar().yukleme_maks_bayt + 1)
    return urun_yaniti(menu_servisi.gorsel_kaydet(db, urun_id, dosya.content_type, veri))
