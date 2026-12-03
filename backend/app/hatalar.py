"""Hata biçimi: bütün hatalar {"hata": "açıklama"} gövdesi ve doğru durum koduyla döner."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy.exc import OperationalError
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger(__name__)


class ApiHatasi(Exception):
    def __init__(self, durum_kodu: int, mesaj: str, basliklar: Mapping[str, str] | None = None):
        super().__init__(mesaj)
        self.durum_kodu = durum_kodu
        self.mesaj = mesaj
        self.basliklar = dict(basliklar or {})


def gecersiz_istek(mesaj: str) -> ApiHatasi:
    return ApiHatasi(400, mesaj)


KIMLIK_MESAJI = "Kimlik doğrulama gerekli; Authorization: Bearer <token> gönderin"


def kimlik_gerekli(mesaj: str = KIMLIK_MESAJI) -> ApiHatasi:
    return ApiHatasi(401, mesaj, {"WWW-Authenticate": "Bearer"})


def yetki_yok(mesaj: str = "Bu işlem için yetkiniz yok") -> ApiHatasi:
    return ApiHatasi(403, mesaj)


def bulunamadi(mesaj: str = "Kayıt bulunamadı") -> ApiHatasi:
    return ApiHatasi(404, mesaj)


def cakisma(mesaj: str) -> ApiHatasi:
    return ApiHatasi(409, mesaj)


def cok_buyuk(mesaj: str) -> ApiHatasi:
    return ApiHatasi(413, mesaj)


def desteklenmeyen_tur(mesaj: str) -> ApiHatasi:
    return ApiHatasi(415, mesaj)


def islenemez(mesaj: str) -> ApiHatasi:
    return ApiHatasi(422, mesaj)


def cok_fazla_istek(mesaj: str, bekleme_sn: int) -> ApiHatasi:
    return ApiHatasi(429, mesaj, {"Retry-After": str(bekleme_sn)})


def servis_yok(mesaj: str) -> ApiHatasi:
    return ApiHatasi(503, mesaj)


def hata_yaniti(
    durum_kodu: int, mesaj: str, basliklar: Mapping[str, str] | None = None
) -> JSONResponse:
    return JSONResponse(status_code=durum_kodu, content={"hata": mesaj}, headers=basliklar)


_VARSAYILAN_MESAJLAR = {
    400: "Geçersiz istek",
    401: "Kimlik doğrulama gerekli",
    403: "Bu işlem için yetkiniz yok",
    404: "İstenen adres ya da kayıt bulunamadı",
    405: "Bu adres bu HTTP yöntemini desteklemiyor",
    409: "İstek mevcut durumla çakışıyor",
    413: "İstek gövdesi çok büyük",
    415: "Desteklenmeyen içerik türü",
    422: "İstek doğrulanamadı",
    429: "Çok fazla istek",
    500: "Beklenmeyen sunucu hatası",
    503: "Servis geçici olarak kullanılamıyor",
}

_INGILIZCE_VARSAYILANLAR = {"Not Found", "Method Not Allowed", "Unauthorized", "Forbidden"}

_SABIT_CEVIRILER = {
    "missing": "zorunlu alan",
    "int_parsing": "tam sayı olmalı",
    "int_type": "tam sayı olmalı",
    "int_from_float": "tam sayı olmalı",
    "float_parsing": "sayı olmalı",
    "float_type": "sayı olmalı",
    "decimal_parsing": "sayı olmalı",
    "decimal_type": "sayı olmalı",
    "bool_parsing": "true ya da false olmalı",
    "bool_type": "true ya da false olmalı",
    "string_type": "metin olmalı",
    "list_type": "liste olmalı",
    "dict_type": "nesne olmalı",
    "model_type": "nesne olmalı",
    "model_attributes_type": "JSON nesnesi olmalı",
    "date_parsing": "YYYY-AA-GG biçiminde tarih olmalı",
    "date_from_datetime_parsing": "YYYY-AA-GG biçiminde tarih olmalı",
    "string_pattern_mismatch": "biçimi geçersiz",
    "extra_forbidden": "tanınmayan alan",
    "decimal_max_places": "en fazla iki ondalık basamak içerebilir",
    "finite_number": "sonlu bir sayı olmalı",
}


def _hata_cevirisi(hata: Mapping[str, Any]) -> str:
    tur = hata.get("type", "")
    ctx = hata.get("ctx") or {}
    sinir_mesajlari = {
        "greater_than": "{gt} değerinden büyük olmalı",
        "greater_than_equal": "en az {ge} olmalı",
        "less_than": "{lt} değerinden küçük olmalı",
        "less_than_equal": "en fazla {le} olmalı",
        "string_too_short": "en az {min_length} karakter olmalı",
        "string_too_long": "en fazla {max_length} karakter olabilir",
        "too_short": "en az {min_length} öğe içermeli",
        "too_long": "en fazla {max_length} öğe içerebilir",
        "literal_error": "şunlardan biri olmalı: {expected}",
        "enum": "şunlardan biri olmalı: {expected}",
    }
    if tur in sinir_mesajlari:
        try:
            return sinir_mesajlari[tur].format(**ctx)
        except (KeyError, IndexError):
            return str(hata.get("msg", "geçersiz değer"))
    if tur == "value_error":
        return str(ctx.get("error") or hata.get("msg", "geçersiz değer"))
    return _SABIT_CEVIRILER.get(tur, str(hata.get("msg", "geçersiz değer")))


def dogrulama_mesaji(hatalar: list[Mapping[str, Any]]) -> str:
    parcalar = []
    for hata in hatalar[:4]:
        konum = ".".join(
            str(p) for p in hata.get("loc", ()) if p not in ("body", "query", "path", "header")
        )
        parcalar.append(f"{konum or 'istek gövdesi'}: {_hata_cevirisi(hata)}")
    ek = f" (+{len(hatalar) - 4} hata daha)" if len(hatalar) > 4 else ""
    return "Geçersiz istek — " + "; ".join(parcalar) + ek


def hata_isleyicilerini_kaydet(uygulama: FastAPI) -> None:
    @uygulama.exception_handler(ApiHatasi)
    async def _api_hatasi(_: Request, hata: ApiHatasi) -> JSONResponse:
        return hata_yaniti(hata.durum_kodu, hata.mesaj, hata.basliklar)

    @uygulama.exception_handler(StarletteHTTPException)
    async def _http_hatasi(_: Request, hata: StarletteHTTPException) -> JSONResponse:
        ayrinti = hata.detail if isinstance(hata.detail, str) else ""
        if not ayrinti or ayrinti in _INGILIZCE_VARSAYILANLAR:
            ayrinti = _VARSAYILAN_MESAJLAR.get(hata.status_code, "İstek işlenemedi")
        return hata_yaniti(hata.status_code, ayrinti, getattr(hata, "headers", None))

    @uygulama.exception_handler(RequestValidationError)
    async def _dogrulama_hatasi(_: Request, hata: RequestValidationError) -> JSONResponse:
        hatalar = list(hata.errors())
        if any(h.get("type") == "json_invalid" for h in hatalar):
            return hata_yaniti(400, "Geçersiz JSON gövdesi")
        return hata_yaniti(422, dogrulama_mesaji(hatalar))

    @uygulama.exception_handler(RedisError)
    async def _redis_hatasi(istek: Request, hata: RedisError) -> JSONResponse:
        log.warning("Redis hatası (%s %s): %s", istek.method, istek.url.path, hata)
        return hata_yaniti(503, "Redis'e şu an erişilemiyor; birazdan tekrar deneyin")

    @uygulama.exception_handler(OperationalError)
    async def _vt_hatasi(istek: Request, hata: OperationalError) -> JSONResponse:
        log.error("Veritabanı hatası (%s %s): %s", istek.method, istek.url.path, hata.orig)
        return hata_yaniti(503, "Veritabanına şu an erişilemiyor; birazdan tekrar deneyin")

    @uygulama.exception_handler(Exception)
    async def _beklenmeyen(istek: Request, hata: Exception) -> JSONResponse:
        log.exception("Beklenmeyen hata (%s %s)", istek.method, istek.url.path, exc_info=hata)
        return hata_yaniti(500, "Beklenmeyen sunucu hatası")
