"""Sistem ekranı (servis durumları, kuyruk) ve sunum için demo rol token'ı."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.ayarlar import ayarlar
from app.guvenlik import YONETICI
from app.guvenlik.token import token_uret
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.hatalar import bulunamadi, yetki_yok
from app.kuyruk import kuyruk_istatistigi
from app.modeller import Kullanici
from app.redis_baglanti import redis_erisilebilir_mi
from app.semalar.ortak import hata_yanitlari
from app.veritabani import vt, vt_erisilebilir_mi

router = APIRouter(prefix="/api", tags=["Sistem"], route_class=JsonRota)


class DemoTokenIstegi(BaseModel):
    rol: Literal["garson", "mutfak"] = Field(examples=["mutfak"])


class DemoTokenYaniti(BaseModel):
    token: str
    rol: str
    kullanici_adi: str
    sure_sn: int


@router.get(
    "/sistem",
    responses=hata_yanitlari(401, 403),
    summary="Servis durumları, sürüm ve kuyruk bilgisi (yönetici)",
)
def sistem(_: Kimlik = Depends(rol_gerekli(YONETICI))) -> dict[str, Any]:
    a = ayarlar()
    try:
        kuyruk = kuyruk_istatistigi()
    except (RedisError, OSError):
        kuyruk = None
    return {
        "surum": a.calisan_surum,
        "restoran_adi": a.restoran_adi,
        "servisler": {
            "web": "ok",
            "veritabani": "ok" if vt_erisilebilir_mi() else "hata",
            "redis": "ok" if redis_erisilebilir_mi() else "hata",
            "worker": "ok" if kuyruk and kuyruk["worker_sayisi"] > 0 else "hata",
        },
        "kuyruk": kuyruk,
        "ayarlar": {
            "onbellek_sn": a.onbellek_sn,
            "giris_deneme_limiti": a.giris_deneme_limiti,
            "giris_deneme_penceresi_sn": a.giris_deneme_penceresi_sn,
            "mutfak_kapasitesi": a.mutfak_kapasitesi,
        },
    }


@router.post(
    "/demo/token",
    response_model=DemoTokenYaniti,
    responses=hata_yanitlari(401, 403, 404, 422),
    summary="Kural Laboratuvarı için rol token'ı (yalnızca DEMO_MODU=true iken, yönetici)",
    description="Sunumda yetki kurallarını (ör. mutfak rolü ürün ekleyemez → 403) parola "
    "yazmadan gösterebilmek için. DEMO_MODU kapalıyken 403 döner.",
)
def demo_token(
    govde: DemoTokenIstegi,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(YONETICI)),
) -> DemoTokenYaniti:
    if not ayarlar().demo_modu:
        raise yetki_yok("Demo modu kapalı (DEMO_MODU=false)")
    kullanici = db.scalar(
        select(Kullanici)
        .where(Kullanici.rol == govde.rol, Kullanici.aktif)
        .order_by(Kullanici.id)
        .limit(1)
    )
    if kullanici is None:
        raise bulunamadi(f"'{govde.rol}' rolünde aktif kullanıcı yok")
    sure = 15 * 60
    token = token_uret(konu=str(kullanici.id), rol=kullanici.rol, tur="personel", sure_sn=sure)
    return DemoTokenYaniti(
        token=token, rol=kullanici.rol, kullanici_adi=kullanici.kullanici_adi, sure_sn=sure
    )
