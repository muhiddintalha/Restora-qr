"""JSON gövdeli uç noktalar için ortak istek ön işleme.

- Gövde JSON olarak çözülemiyorsa (Content-Type ne olursa olsun) → 400
- Gövde açıkça JSON dışı bir türdeyse (XML, multipart, görsel...) → 415
- curl -d gibi Content-Type'ı eksik ya da text/plain/form gönderen istemcilerin
  geçerli JSON gövdeleri kabul edilir. API çerez değil Bearer token kullandığı
  için bu esneklik CSRF riski doğurmaz.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Coroutine
from typing import Any

from fastapi import Request, Response
from fastapi.routing import APIRoute
from starlette.types import Message

from app.hatalar import desteklenmeyen_tur, gecersiz_istek

_ESNEK_TURLER = {"", "text/plain", "application/x-www-form-urlencoded"}


def _json_turu_mu(tur: str) -> bool:
    return tur == "application/json" or tur.endswith("+json")


def _json_istegine_cevir(istek: Request, govde: bytes) -> Request:
    basliklar = [(k, v) for k, v in istek.scope["headers"] if k != b"content-type"]
    basliklar.append((b"content-type", b"application/json"))

    async def receive() -> Message:
        return {"type": "http.request", "body": govde, "more_body": False}

    return Request({**istek.scope, "headers": basliklar}, receive)


class JsonRota(APIRoute):
    def get_route_handler(self) -> Callable[[Request], Coroutine[Any, Any, Response]]:
        asil_isleyici = super().get_route_handler()

        async def isleyici(istek: Request) -> Response:
            if istek.method in ("POST", "PUT", "PATCH"):
                govde = await istek.body()
                if govde.strip():
                    tur = istek.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if not _json_turu_mu(tur) and tur not in _ESNEK_TURLER:
                        raise desteklenmeyen_tur("İstek gövdesi application/json olmalı")
                    try:
                        json.loads(govde)
                    except ValueError as hata:
                        raise gecersiz_istek("Geçersiz JSON gövdesi") from hata
                    if not _json_turu_mu(tur):
                        istek = _json_istegine_cevir(istek, govde)
            return await asil_isleyici(istek)

        return isleyici
