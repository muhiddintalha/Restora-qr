"""Bir masanın açılışından kısmi ödemeye kadar tam akış: üç cihaz, gerçek tarayıcı, canlı akış.

Garson masayı açar ve QR kodunu gösterir → müşteri telefonda seçenekli bir ürünü sipariş eder →
fiş mutfak ekranına sayfa yenilenmeden düşer, Başla → Hazır → garson servis eder → müşteri hesabı
eşit 3'e bölüp bir parçayı öder → ödenmemiş masa kapatılamaz (409).
"""

from __future__ import annotations

from collections.abc import Callable
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Page, expect

from tests.e2e.ekranlar import LAPTOP, TABLET, TELEFON, Musteri, Mutfak, Panel


def test_masa_acilisindan_kismi_odemeye_uc_cihazda_akis(
    cihaz: Callable[[dict], Page], api: httpx.Client, masa: dict, urun: dict
) -> None:
    garson, mutfak = Panel(cihaz(LAPTOP)), Mutfak(cihaz(TABLET))
    garson.giris()
    mutfak.ac()

    # 1. Garson masayı 3 kişiyle açar ve QR kodunu gösterir
    cekmece = garson.masa_cekmecesi(masa["ad"])
    garson.masayi_ac(cekmece, kisi=3)
    qr = garson.qr_goster(cekmece, masa["ad"])
    qr_yolu = urlparse(qr.locator("code").inner_text()).path
    assert qr_yolu.startswith("/m/"), qr_yolu
    garson.qr_kapat(qr)

    # 2. Müşteri QR bağlantısını telefonda açar, seçenekli ürünü sepete ekleyip sipariş verir
    musteri = Musteri(cihaz(TELEFON))
    musteri.ac(qr_yolu)
    musteri.sepete_ekle(urun, "Büyük", "100,00")
    liste_istegi = mutfak.iz_birak()
    siparis = musteri.siparis_ver(urun["ad"], "Büyük")

    # 3. Fiş mutfağa canlı akışla düşer: sayfa yenilenmez, liste yeniden çekilmez
    fis = mutfak.fis(siparis["id"], "alindi")
    expect(fis).to_contain_text(urun["ad"])
    expect(fis).to_contain_text("Büyük")
    assert mutfak.iz_duruyor_mu(), "mutfak sayfası yenilendi"
    assert len(mutfak.liste_istekleri) == liste_istegi, "fiş canlı akışla değil, liste yeniden çekilerek geldi"
    mutfak.ilerlet(siparis["id"], "alindi", "Başla", "hazirlaniyor")
    mutfak.ilerlet(siparis["id"], "hazirlaniyor", "Hazır", "hazir")

    # 4. Garson servis eder: kalem mutfak ekranından kalkar, müşteri durumu canlı görür
    garson.servis_et(cekmece, urun["ad"])
    expect(mutfak.fis(siparis["id"], "hazir")).to_have_count(0)
    expect(musteri.kalem_durumu(urun["ad"])).to_have_text("Servis edildi")

    # 5. Müşteri hesabı eşit 3'e böler (kuruş farkı son kişiye) ve bir parçayı öder
    bolme = musteri.hesabi_esit_bol(3, ("33,33", "33,33", "33,34"))
    assert [p["tutar_kurus"] for p in bolme["aktif_bolme"]["parcalar"]] == [3333, 3333, 3334]
    musteri.parca_ode(1)
    expect(cekmece.get_by_role("heading", name="Hesap · 3 parçaya bölündü")).to_be_visible()
    expect(cekmece.locator(".buyuk-tutar")).to_contain_text("66,67")

    # 6. Ödenmemiş masa kapatılamaz: 409, panelde hata kodlu bildirim, masa açık kalır
    yanit = garson.masayi_kapat(cekmece, masa["id"])
    assert yanit.status == 409, yanit.text()
    expect(garson.sayfa.locator(".tost-hata .tost-kod")).to_have_text("409")
    expect(cekmece.get_by_role("button", name="Masayı kapat")).to_be_visible()
    assert api.get(f"/api/masalar/{masa['id']}").json()["oturum"] is not None
