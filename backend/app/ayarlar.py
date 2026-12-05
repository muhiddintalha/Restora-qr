"""Uygulama ayarları.

Bütün ayarlar ve süreler ortam değişkenleriyle değiştirilebilir (ör. ONBELLEK_SN=10).
Gizli anahtarlar eksik ya da kısa ise uygulama açılışta hata vererek durur.
"""

from __future__ import annotations

from functools import cached_property, lru_cache
from pathlib import Path
from zoneinfo import ZoneInfo

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


class Ayarlar(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    # Genel
    restoran_adi: str = "Kekik Lokanta"
    genel_adres: str = "http://localhost"
    saat_dilimi: str = "Europe/Istanbul"
    log_seviyesi: str = "INFO"
    demo_modu: bool = False

    # Veritabanı
    postgres_host: str = "postgres"
    postgres_port: int = 5432
    postgres_db: str = "restoran"
    postgres_user: str = "restoran"
    postgres_password: str = ""
    veritabani_url: str | None = None
    vt_havuz_boyutu: int = Field(default=5, ge=1)
    vt_baglanti_zaman_asimi_sn: int = Field(default=3, ge=1)
    vt_sorgu_zaman_asimi_ms: int = Field(default=10_000, ge=100)

    # Redis
    redis_url: str = "redis://redis:6379/0"
    redis_zaman_asimi_sn: float = Field(default=1.5, gt=0)

    # Kimlik doğrulama
    jwt_gizli_anahtar: str = Field(min_length=16)
    qr_gizli_anahtar: str = Field(min_length=16)
    jwt_sure_dk: int = Field(default=480, ge=1)
    musteri_token_sure_dk: int = Field(default=240, ge=1)
    akis_bilet_sure_sn: int = Field(default=300, ge=10)
    bcrypt_tur: int = Field(default=12, ge=4, le=15)
    kayit_acik: bool = True
    giris_deneme_limiti: int = Field(default=5, ge=1)
    giris_deneme_penceresi_sn: int = Field(default=60, ge=1)

    # API
    sayfa_varsayilan_boyut: int = Field(default=20, ge=1, le=100)
    sayfa_maks_boyut: int = Field(default=100, ge=1, le=100)
    istek_maks_bayt: int = Field(default=1_048_576, ge=1024)

    # Dosya yükleme
    yukleme_klasoru: str = "/srv/yuklemeler"
    yukleme_maks_bayt: int = Field(default=2_097_152, ge=1024)

    # Önbellek
    onbellek_sn: int = Field(default=60, ge=1)

    # İş kuralı sınırları
    siparis_maks_adet: int = Field(default=50, ge=1)
    siparis_maks_kalem: int = Field(default=30, ge=1)
    hesap_maks_kisi: int = Field(default=50, ge=1)
    # Masa oturumu başına müşteri siparişi sınırı (aşılınca 429)
    siparis_siklik_limiti: int = Field(default=10, ge=1)
    siparis_siklik_penceresi_sn: int = Field(default=60, ge=1)

    # Hazırlık süresi tahmini
    tahmin_taban_dk: float = Field(default=5, ge=0)
    tahmin_kalem_basi_dk: float = Field(default=2, gt=0)
    mutfak_kapasitesi: int = Field(default=3, ge=1)

    # Arka plan işleri
    kuyruk_adi: str = "varsayilan"
    is_zaman_asimi_sn: int = Field(default=120, ge=1)
    is_sonuc_saklama_sn: int = Field(default=86_400, ge=60)

    # Örnek veri
    seed_parola: str = Field(default="demo12345", min_length=8)

    # Sürüm (boşsa imajdaki SURUM dosyasından okunur)
    surum: str | None = None
    surum_dosyasi: str = "/app/SURUM"

    @property
    def vt_url(self) -> URL | str:
        if self.veritabani_url:
            return self.veritabani_url
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password,
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def bolge(self) -> ZoneInfo:
        return ZoneInfo(self.saat_dilimi)

    @cached_property
    def calisan_surum(self) -> str:
        if self.surum and self.surum.strip():
            return self.surum.strip()
        dosya = Path(self.surum_dosyasi)
        if dosya.is_file():
            icerik = dosya.read_text(encoding="utf-8").strip()
            if icerik:
                return icerik
        return "bilinmiyor"


@lru_cache
def ayarlar() -> Ayarlar:
    return Ayarlar()
