"""Tarayıcı uçtan uca testleri: ayaktaki sisteme (docker compose up) gerçek bir tarayıcıyla bakar.

Çalıştırma (backend klasöründe, sistem ayaktayken):
    KABUL_ADRESI=http://localhost pytest tests/e2e -v --browser-channel chrome
`--browser-channel chrome` makinede kurulu Google Chrome'u kullanır. Chrome yoksa bir kez
`playwright install chromium` çalıştırıp bu seçeneği kaldırın.

Garson, müşteri ve mutfak ayrı tarayıcı bağlamlarında (laptop, telefon, tablet boyutunda) açılır;
her biri ayrı oturumdur. Testler kendi masasını ve ürününü oluşturur, bitince gizler; demo verisi
bozulmaz. Google Fonts istekleri kesilir: testler dış ağa bağlı kalmaz, arayüz yedek yazı tipine düşer.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable, Iterator

import httpx
import pytest
from playwright.sync_api import BrowserContext, Page

from tests.kabul.conftest import ADRES, PAROLA, yetki

DIS_YAZI_TIPLERI = re.compile(r"^https://fonts\.(googleapis|gstatic)\.com/")


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    for item in items:
        if "e2e" in str(item.fspath):
            item.add_marker(pytest.mark.e2e)


@pytest.fixture(scope="session", autouse=True)
def sistem_ayakta() -> None:
    try:
        httpx.get(f"{ADRES}/saglik", timeout=5)
    except httpx.HTTPError:
        pytest.skip(f"Sistem {ADRES} adresinde çalışmıyor; önce: docker compose up -d")


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict) -> dict:
    return {
        **browser_context_args,
        "base_url": ADRES,
        "locale": "tr-TR",
        "timezone_id": "Europe/Istanbul",
        "reduced_motion": "reduce",
    }


@pytest.fixture(scope="session")
def api() -> Iterator[httpx.Client]:
    """Test verisini hazırlamak için yönetici yetkili HTTP istemcisi."""
    with httpx.Client(base_url=ADRES, timeout=15) as istemci:
        yanit = istemci.post("/api/auth/giris", json={"kullanici_adi": "yonetici", "parola": PAROLA})
        assert yanit.status_code == 200, yanit.text
        istemci.headers.update(yetki(yanit.json()["token"]))
        yield istemci


@pytest.fixture
def masa(api: httpx.Client) -> Iterator[dict]:
    """Bu teste ait boş masa; panelde kendi bölgesinde görünür."""
    yanit = api.post("/api/masalar", json={"ad": f"E2E {uuid.uuid4().hex[:6]}", "bolge": "E2E", "kapasite": 4})
    assert yanit.status_code == 201, yanit.text
    yield yanit.json()
    api.patch(f"/api/masalar/{yanit.json()['id']}", json={"aktif": False})


@pytest.fixture
def urun(api: httpx.Client) -> Iterator[dict]:
    """80 TL'lik ürün; tek seçimli "Porsiyon" grubu: Normal (+0) ya da Büyük (+20 TL)."""
    kategori_id = api.get("/api/kategoriler").json()["ogeler"][0]["id"]
    yanit = api.post(
        "/api/urunler",
        json={"kategori_id": kategori_id, "ad": f"E2E köfte {uuid.uuid4().hex[:6]}", "fiyat": 80, "sira": 0},
    )
    assert yanit.status_code == 201, yanit.text
    urun = yanit.json()
    for sira, (ad, ek_fiyat) in enumerate((("Normal", 0), ("Büyük", 20))):
        secenek = api.post(
            f"/api/urunler/{urun['id']}/secenekler",
            json={"grup": "Porsiyon", "ad": ad, "ek_fiyat": ek_fiyat, "tek_secim": True, "sira": sira},
        )
        assert secenek.status_code == 201, secenek.text
    yield urun
    api.patch(f"/api/urunler/{urun['id']}", json={"aktif": False})


@pytest.fixture
def cihaz(new_context: Callable[..., BrowserContext]) -> Callable[[dict], Page]:
    """Verilen cihaz boyutunda yeni bir tarayıcı bağlamı (ayrı oturum) ve sayfa açar."""

    def ac(ayar: dict) -> Page:
        baglam = new_context(**ayar)
        baglam.route(DIS_YAZI_TIPLERI, lambda rota: rota.abort())
        return baglam.new_page()

    return ac
