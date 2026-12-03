"""Kabul testleri: çalışan sisteme (docker compose up) dışarıdan, HTTP üzerinden bakar.

Çalıştırma:  KABUL_ADRESI=http://localhost pytest tests/kabul -v
Sistem ayakta değilse testler atlanır. Her test kendi masasını ve ürününü oluşturur,
bitince gizler (aktif=false); demo verisi bozulmaz.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import httpx
import pytest

ADRES = os.environ.get("KABUL_ADRESI", "http://localhost").rstrip("/")
PAROLA = os.environ.get("SEED_PAROLA", "demo12345")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "kabul" in str(item.fspath):
            item.add_marker(pytest.mark.kabul)


def yetki(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture(scope="session")
def istemci() -> Iterator[httpx.Client]:
    try:
        httpx.get(f"{ADRES}/saglik", timeout=5)
    except httpx.HTTPError:
        pytest.skip(f"Sistem {ADRES} adresinde çalışmıyor; önce: docker compose up -d")
    with httpx.Client(base_url=ADRES, timeout=15) as c:
        yield c


@pytest.fixture(scope="session")
def tokenlar(istemci: httpx.Client) -> dict[str, str]:
    sonuc = {}
    for rol in ("yonetici", "garson", "mutfak"):
        yanit = istemci.post("/api/auth/giris", json={"kullanici_adi": rol, "parola": PAROLA})
        assert yanit.status_code == 200, yanit.text
        sonuc[rol] = yanit.json()["token"]
    return sonuc


@pytest.fixture
def bos_masa(istemci: httpx.Client, tokenlar: dict[str, str]) -> Iterator[dict]:
    yonetici = yetki(tokenlar["yonetici"])
    yanit = istemci.post(
        "/api/masalar", json={"ad": f"Test {uuid.uuid4().hex[:6]}", "bolge": "Test"}, headers=yonetici
    )
    assert yanit.status_code == 201, yanit.text
    masa = yanit.json()
    masa["kod"] = istemci.get(f"/api/masalar/{masa['id']}/qr", headers=yonetici).json()["kod"]
    yield masa
    istemci.patch(f"/api/masalar/{masa['id']}", json={"aktif": False}, headers=yonetici)


@pytest.fixture
def acik_masa(istemci: httpx.Client, tokenlar: dict[str, str], bos_masa: dict) -> dict:
    yanit = istemci.post(
        f"/api/masalar/{bos_masa['id']}/oturum", json={"kisi_sayisi": 3}, headers=yetki(tokenlar["garson"])
    )
    assert yanit.status_code == 201, yanit.text
    return {**bos_masa, "oturum_id": yanit.json()["id"]}


@pytest.fixture
def urun(istemci: httpx.Client, tokenlar: dict[str, str]) -> Iterator[dict]:
    """Fiyatı tam 100,00 TL olan geçici ürün (kuruş farkı testleri için)."""
    yonetici = yetki(tokenlar["yonetici"])
    kategori_id = istemci.get("/api/kategoriler").json()["ogeler"][0]["id"]
    yanit = istemci.post(
        "/api/urunler",
        json={"kategori_id": kategori_id, "ad": f"Test ürünü {uuid.uuid4().hex[:6]}", "fiyat": 100},
        headers=yonetici,
    )
    assert yanit.status_code == 201, yanit.text
    yield yanit.json()
    istemci.patch(f"/api/urunler/{yanit.json()['id']}", json={"aktif": False}, headers=yonetici)


def siparis_ver(istemci: httpx.Client, kod: str, urun_id: int, adet: int = 1) -> httpx.Response:
    return istemci.post(f"/api/qr/{kod}/siparisler", json={"kalemler": [{"urun_id": urun_id, "adet": adet}]})
