"""Sağlık, sürüm ve arayüzün ihtiyaç duyduğu genel bilgiler."""

from __future__ import annotations

import time
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.ayarlar import ayarlar
from app.redis_baglanti import redis_erisilebilir_mi
from app.veritabani import vt_erisilebilir_mi

router = APIRouter(tags=["Sağlık"])


class SaglikYaniti(BaseModel):
    durum: Literal["ok", "hata"] = Field(examples=["ok"])
    veritabani: Literal["ok", "hata"] = Field(examples=["ok"])
    redis: Literal["ok", "hata"] = Field(examples=["ok"])
    surum: str = Field(description="Çalışan imajın commit SHA'sı", examples=["3f9c2e1a7b..."])


class YapilandirmaYaniti(BaseModel):
    restoran_adi: str = Field(examples=["Kekik Lokanta"])
    surum: str
    saat_dilimi: str = Field(examples=["Europe/Istanbul"])
    onbellek_sn: int = Field(examples=[60])
    demo_modu: bool


class ZamanYaniti(BaseModel):
    zaman_ms: int = Field(description="Sunucu saati (Unix ms); gecikme ölçümü için")


@router.get(
    "/saglik",
    response_model=SaglikYaniti,
    responses={503: {"model": SaglikYaniti, "description": "Veritabanı ya da Redis erişilemiyor"}},
    summary="Sistem sağlığı",
)
def saglik() -> JSONResponse:
    veritabani = "ok" if vt_erisilebilir_mi() else "hata"
    redis = "ok" if redis_erisilebilir_mi() else "hata"
    durum = "ok" if veritabani == redis == "ok" else "hata"
    govde = {
        "durum": durum,
        "veritabani": veritabani,
        "redis": redis,
        "surum": ayarlar().calisan_surum,
    }
    return JSONResponse(govde, status_code=200 if durum == "ok" else 503)


@router.get("/api/yapilandirma", response_model=YapilandirmaYaniti, summary="Arayüz ayarları")
def yapilandirma() -> YapilandirmaYaniti:
    a = ayarlar()
    return YapilandirmaYaniti(
        restoran_adi=a.restoran_adi,
        surum=a.calisan_surum,
        saat_dilimi=a.saat_dilimi,
        onbellek_sn=a.onbellek_sn,
        demo_modu=a.demo_modu,
    )


@router.get("/api/zaman", response_model=ZamanYaniti, summary="Sunucu saati")
def zaman() -> ZamanYaniti:
    return ZamanYaniti(zaman_ms=int(time.time() * 1000))
