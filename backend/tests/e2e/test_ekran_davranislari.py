"""Ekranların ortama tepkisi: uykudan dönen mutfak tableti ve yalnızca bu bilgisayarda açılan QR adresi."""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlparse

from playwright.sync_api import Page, expect

from tests.e2e.ekranlar import LAPTOP, SESSIZLIK_MS, TABLET, YEREL_ADLAR, Mutfak, Panel


def test_mutfak_ekrani_gorunur_olunca_listeyi_yeniden_ceker(cihaz: Callable[[dict], Page]) -> None:
    mutfak = Mutfak(cihaz(TABLET))
    mutfak.ac()
    once = len(mutfak.liste_istekleri)

    mutfak.gorunurluk("hidden")
    mutfak.sayfa.wait_for_timeout(SESSIZLIK_MS)
    assert len(mutfak.liste_istekleri) == once, "ekran gizliyken liste çekilmemeli"

    with mutfak.sayfa.expect_request(lambda istek: "/api/mutfak/kalemler" in istek.url, timeout=5000):
        mutfak.gorunurluk("visible")
    expect(mutfak.sayfa.locator("#baglanti")).to_have_attribute("data-durum", "canli")


def test_qr_uyarisi_yalniz_bu_bilgisayarda_acilan_adreste_gorunur(cihaz: Callable[[dict], Page], masa: dict) -> None:
    """GENEL_ADRES localhost kalırsa telefon QR'ı açamaz; panel bunu QR çekmecesinde söyler."""
    garson = Panel(cihaz(LAPTOP))
    garson.giris()
    qr = garson.qr_goster(garson.masa_cekmecesi(masa["ad"]), masa["ad"])
    yerel = urlparse(qr.locator("code").inner_text()).hostname in YEREL_ADLAR
    uyari = qr.locator(".qr-uyari")
    if yerel:  # CI ve .env.example: GENEL_ADRES=http://localhost
        expect(uyari).to_be_visible()
        expect(uyari).to_contain_text("GENEL_ADRES")
    else:
        expect(uyari).to_have_count(0)
