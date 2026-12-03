"""FastAPI uygulaması. Gunicorn ile çalışır: gunicorn app.main:app -k uvicorn_worker.UvicornWorker"""

from __future__ import annotations

from fastapi import FastAPI

from app.api import (
    akis,
    auth,
    gorsel,
    hesap,
    masalar,
    menu,
    mutfak,
    qr,
    raporlar,
    saglik,
    siparisler,
    sistem,
)
from app.ara_katman import GovdeBoyutuSiniri
from app.ayarlar import ayarlar
from app.hatalar import hata_isleyicilerini_kaydet
from app.loglama import loglari_ayarla

ACIKLAMA = """
Masadaki QR kodla sipariş, canlı mutfak ekranı ve bölünebilen hesap.

**Kimlik doğrulama** — `POST /api/auth/giris` ile token alın ve sağ üstteki **Authorize**
düğmesine yapıştırın. Demo hesapları: `yonetici`, `garson`, `mutfak` (parola: `.env`
dosyasındaki `SEED_PAROLA`, varsayılan `demo12345`).

**Müşteri** — hesap açmaz. Masanın QR bağlantısındaki kod (`GET /api/masalar/{id}/qr`)
`POST /api/qr/giris` ile müşteri token'ına çevrilir ya da `POST /api/qr/{kod}/siparisler`
ile doğrudan sipariş verilir.

**Hatalar** her zaman `{"hata": "açıklama"}` biçimindedir. Para alanları hem TL (`tutar`)
hem kuruş (`tutar_kurus`, tam sayı) olarak döner.
"""

ETIKETLER = [
    {"name": "Sağlık", "description": "Sistem sağlığı ve sürüm"},
    {"name": "Kimlik doğrulama", "description": "Kayıt, giriş (JWT) ve token sahibi"},
    {"name": "Müşteri (QR)", "description": "Hesap açmadan, imzalı QR bağlantısıyla giriş"},
    {"name": "Masalar", "description": "Masalar, masa oturumu ve QR"},
    {"name": "Menü", "description": "Kategoriler, ürünler, seçenekler, tükendi"},
    {"name": "Siparişler", "description": "Sipariş verme ve listeleme"},
    {"name": "Mutfak", "description": "Mutfak ekranı ve kalem durumları"},
    {"name": "Hesap ve ödeme", "description": "Hesabı bölme ve ödeme"},
    {"name": "Raporlar ve bildirimler", "description": "Önbellekli rapor ve arka plan işleri"},
    {"name": "Canlı akış (SSE)", "description": "Ekranlara anlık olaylar"},
    {"name": "Sistem", "description": "Servis durumları ve sunum araçları"},
]


def uygulama_olustur() -> FastAPI:
    a = ayarlar()
    loglari_ayarla(a.log_seviyesi)
    uygulama = FastAPI(
        title=f"{a.restoran_adi} · QR Sipariş API",
        version=a.calisan_surum[:12],
        description=ACIKLAMA,
        openapi_tags=ETIKETLER,
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        swagger_ui_parameters={
            "persistAuthorization": True,
            "displayRequestDuration": True,
            "docExpansion": "none",
            "tryItOutEnabled": True,
        },
    )
    uygulama.add_middleware(GovdeBoyutuSiniri)
    hata_isleyicilerini_kaydet(uygulama)
    for modul in (
        saglik,
        auth,
        qr,
        masalar,
        menu,
        gorsel,
        siparisler,
        mutfak,
        hesap,
        raporlar,
        akis,
        sistem,
    ):
        uygulama.include_router(modul.router)
    return uygulama


app = uygulama_olustur()
