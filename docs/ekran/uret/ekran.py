"""README ekran görüntülerinin ham çekimleri: gerçekçi bir servis anı kurar, üç cihaz boyutunda çeker.

Masa açıp sipariş verdiği için yalnızca bu bilgisayardaki kurulumda çalışır. Sıra ve gereken paketler
için docs/ekran/uret/README.md'ye bakın. Parola SEED_PAROLA ortam değişkeninden, yoksa .env'den, o da
yoksa .env.example'dan okunur ve hiçbir yere yazdırılmaz.
"""

from __future__ import annotations

import argparse
import os
import re
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from playwright.sync_api import Browser, Page, expect, sync_playwright

KOK = Path(__file__).resolve().parents[3]
YEREL_ADLAR = frozenset({"localhost", "127.0.0.1", "::1"})
SIFIRLAMA = "docker compose exec web python -m app.seed --sifirla --demo"

LAPTOP = {"viewport": {"width": 1440, "height": 900}, "device_scale_factor": 2}
TABLET = {"viewport": {"width": 1194, "height": 834}, "device_scale_factor": 2, "has_touch": True}
TELEFON = {
    "viewport": {"width": 390, "height": 844},
    "device_scale_factor": 2,
    "has_touch": True,
    "is_mobile": True,
}

# Masalar arayla açılır: mutfak ekranında üç sütun da dolar, bekleme sayaçları farklı görünür.
# (masa, kişi, ((ürün, adet, seçenekler, varılacak durum), ...)); durum None: mutfak henüz başlamadı.
SERVIS_ANI = (
    (
        "Masa 3",
        4,
        (
            ("Izgara köfte", 1, ("1,5 porsiyon", "Patates kızartması"), "hazirlaniyor"),
            ("Humus", 1, (), "hazir"),
            ("Ayran", 2, (), "servis_edildi"),
        ),
    ),
    (
        "Bahçe 2",
        2,
        (("Kekik burger", 1, ("Orta", "Cheddar"), "hazirlaniyor"), ("Ev yapımı limonata", 1, (), "hazir")),
    ),
    ("Bahçe 4", 3, (("Mercimek çorbası", 3, (), "hazir"),)),
    (
        "Masa 5",
        5,
        (
            ("Adana kebap", 2, ("Acısız", "Közlenmiş biber"), None),
            ("Lahmacun", 2, (), None),
            ("Şalgam", 2, ("Acısız",), None),
        ),
    ),
)
MASA_ARALIGI_SN = 2
DURUM_SIRASI = ("hazirlaniyor", "hazir", "servis_edildi")
MUSTERI_MASASI, MUSTERI_KISI = "Masa 1", 3
SECENEKLI_URUN, IKINCI_URUN = "Izgara köfte", "Ayran"  # müşteri sepete bunları ekler
PANELDE_ACILAN_MASA = "Masa 3"


def ayar_oku(ad: str) -> str | None:
    """Değişkeni ortamdan, yoksa depo kökündeki .env'den, o da yoksa .env.example'dan okur."""
    if os.environ.get(ad):
        return os.environ[ad]
    for dosya in (KOK / ".env", KOK / ".env.example"):
        if dosya.is_file():
            eslesme = re.search(rf"^{ad}=(.*)$", dosya.read_text(encoding="utf-8"), re.M)
            if eslesme and eslesme.group(1).strip():
                return eslesme.group(1).strip()
    return None


def liste(yanit: httpx.Response) -> list[dict]:
    yanit.raise_for_status()
    veri = yanit.json()
    return veri["ogeler"] if isinstance(veri, dict) else veri


class ServisAni:
    """Çekimlerden önce veriyi API üzerinden hazırlar (masa açar, sipariş verir, kalemleri ilerletir)."""

    def __init__(self, api: httpx.Client, parola: str) -> None:
        self.api = api
        self.garson, self.mutfak = self._giris("garson", parola), self._giris("mutfak", parola)
        menu = api.get("/api/menu")
        menu.raise_for_status()
        self.urunler = {u["ad"]: u for k in menu.json()["kategoriler"] for u in k["urunler"]}
        self.masalar = {m["ad"]: m for m in liste(api.get("/api/masalar", headers=self.garson))}

    def _giris(self, rol: str, parola: str) -> dict[str, str]:
        yanit = self.api.post("/api/auth/giris", json={"kullanici_adi": rol, "parola": parola})
        yanit.raise_for_status()
        return {"Authorization": f"Bearer {yanit.json()['token']}"}

    def masa_ac(self, ad: str, kisi: int) -> str:
        """Masayı açar, QR kodunu döndürür."""
        masa = self.masalar[ad]
        yanit = self.api.post(
            f"/api/masalar/{masa['id']}/oturum", json={"kisi_sayisi": kisi}, headers=self.garson
        )
        if yanit.is_error:
            raise SystemExit(
                f"{ad} açılamadı ({yanit.status_code}). Veritabanı temiz demo hâlinde olmalı: {SIFIRLAMA}"
            )
        qr = self.api.get(f"/api/masalar/{masa['id']}/qr", headers=self.garson)
        qr.raise_for_status()
        return qr.json()["kod"]

    def kalem(self, urun_ad: str, adet: int, secenekler: tuple[str, ...]) -> dict:
        urun = self.urunler[urun_ad]
        kimlikler = {s["ad"]: s["id"] for s in urun["secenekler"]}
        return {"urun_id": urun["id"], "adet": adet, "secenek_idleri": [kimlikler[s] for s in secenekler]}

    def ilerlet(self, kalem_id: int, hedef: str | None) -> None:
        if hedef is None:
            return
        for durum in DURUM_SIRASI[: DURUM_SIRASI.index(hedef) + 1]:
            yanit = self.api.patch(
                f"/api/kalemler/{kalem_id}/durum", json={"durum": durum}, headers=self.mutfak
            )
            yanit.raise_for_status()

    def kur(self) -> str:
        """Dört masada farklı aşamalarda siparişler; müşteri ekranı için açılan masanın kodunu döndürür."""
        for sira, (masa_ad, kisi, kalemler) in enumerate(SERVIS_ANI):
            if sira:
                time.sleep(MASA_ARALIGI_SN)
            kod = self.masa_ac(masa_ad, kisi)
            yanit = self.api.post(
                f"/api/qr/{kod}/siparisler",
                json={"kalemler": [self.kalem(u, a, s) for u, a, s, _ in kalemler]},
            )
            yanit.raise_for_status()
            for kalem, (*_, hedef) in zip(yanit.json()["kalemler"], kalemler, strict=True):
                self.ilerlet(kalem["id"], hedef)
        return self.masa_ac(MUSTERI_MASASI, MUSTERI_KISI)


class Cekim:
    """Tarayıcıda ekranları gezip ham PNG'leri çeker."""

    def __init__(self, tarayici: Browser, adres: str, parola: str, cikti: Path) -> None:
        self.tarayici, self.adres, self.parola, self.cikti = tarayici, adres, parola, cikti

    def sayfa(self, cihaz: dict) -> Page:
        return self.tarayici.new_context(**cihaz, base_url=self.adres, locale="tr-TR").new_page()

    def cek(self, sayfa: Page, ad: str, bekle_ms: int = 700) -> None:
        sayfa.evaluate("document.fonts.ready")
        sayfa.wait_for_timeout(bekle_ms)  # geçiş animasyonları otursun
        sayfa.screenshot(path=self.cikti / f"{ad}.png")
        print("çekildi:", ad)

    def panel_girisi(self, sayfa: Page, rol: str) -> None:
        sayfa.goto("/panel/")
        sayfa.locator("input[name=kullanici_adi]").fill(rol)
        sayfa.locator("input[name=parola]").fill(self.parola)
        sayfa.get_by_role("button", name="Giriş yap", exact=True).click()
        expect(sayfa.locator("#uygulama")).to_be_visible()

    def garson_paneli(self) -> None:
        sayfa = self.sayfa(LAPTOP)
        self.panel_girisi(sayfa, "garson")
        expect(sayfa.locator(".masa-karo.acik")).to_have_count(len(SERVIS_ANI) + 1)
        self.cek(sayfa, "panel-masalar", 1500)
        sayfa.get_by_role("button", name=re.compile(rf"^{PANELDE_ACILAN_MASA}, ")).click()
        expect(
            sayfa.locator(".cekmece.yan").get_by_role("heading", name=PANELDE_ACILAN_MASA, exact=True)
        ).to_be_visible()
        self.cek(sayfa, "panel-masa", 800)
        sayfa.context.close()

    def urun_ekle(self, sayfa: Page, urun_ad: str, cekim: str | None = None) -> None:
        sayfa.get_by_role("button", name=re.compile(rf"^{urun_ad}, ")).click()
        detay = sayfa.get_by_role("dialog", name=urun_ad)
        expect(detay).to_be_visible()
        if cekim:
            self.cek(sayfa, cekim)
        detay.get_by_role("button", name=re.compile("^Sepete ekle")).click()
        expect(detay).to_have_count(0)

    def musteri(self, kod: str) -> None:
        sayfa = self.sayfa(TELEFON)
        sayfa.goto(f"/m/{kod}")
        expect(sayfa.locator(".urun-kart").first).to_be_visible()
        self.cek(sayfa, "musteri-menu")
        self.urun_ekle(sayfa, SECENEKLI_URUN, "musteri-urun")
        self.urun_ekle(sayfa, IKINCI_URUN)
        sayfa.locator("#sepet-cubugu button").click()
        sepet = sayfa.get_by_role("dialog", name="Sepetiniz")
        expect(sepet.locator(".sepet-satiri")).to_have_count(2)
        self.cek(sayfa, "musteri-sepet")
        sepet.get_by_role("button", name="Siparişi mutfağa gönder").click()
        expect(sepet.get_by_text("Siparişiniz mutfakta!")).to_be_visible()
        self.cek(sayfa, "musteri-gonderildi", 900)
        sepet.get_by_role("button", name="Siparişimi izle").click()
        expect(sepet).to_have_count(0)
        expect(sayfa.locator(".tahmin:not(.bekliyor)")).to_be_visible(timeout=15_000)  # worker'ın tahmini
        self.cek(sayfa, "musteri-takip")
        sayfa.locator("button[data-sekme=hesap]").click()
        self.cek(sayfa, "musteri-hesap", 1500)
        sayfa.context.close()

    def mutfak_ekrani(self) -> None:
        sayfa = self.sayfa(TABLET)
        sayfa.goto("/mutfak/")
        sayfa.locator("input[name=parola]").fill(self.parola)
        sayfa.get_by_role("button", name="Giriş yap ve başlat").click()
        expect(sayfa.locator("#perde")).to_be_hidden()
        expect(sayfa.locator("#baglanti")).to_have_attribute("data-durum", "canli")
        self.cek(sayfa, "mutfak", 2500)
        sayfa.context.close()

    def yonetici_paneli(self) -> None:
        sayfa = self.sayfa(LAPTOP)
        self.panel_girisi(sayfa, "yonetici")
        sayfa.goto("/panel/#/raporlar")
        self.cek(sayfa, "panel-raporlar", 3000)
        sayfa.goto("/panel/#/sistem")
        self.cek(sayfa, "panel-sistem", 2500)
        sayfa.goto("/panel/#/kurallar")
        sayfa.get_by_role("button", name="Tümünü sırayla çalıştır").click()
        sayfa.wait_for_function(
            """() => {
                const kartlar = [...document.querySelectorAll(".lab-izgara > *")];
                return kartlar.length > 0 && kartlar.every((k) => k.matches(".gecti, .kaldi"));
            }""",
            timeout=120_000,
        )
        kalan = sayfa.locator(".lab-izgara > .kaldi").count()
        if kalan:
            raise SystemExit(
                f"Kural Laboratuvarı'nda {kalan} senaryo beklenen kodu döndürmedi; görsel çekilmedi."
            )
        sayfa.evaluate("window.scrollTo(0, 0)")
        self.cek(sayfa, "panel-kurallar")
        sayfa.context.close()


def main() -> None:
    ayristirici = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ayristirici.add_argument("--adres", default="http://localhost", help="yerel kurulumun adresi")
    ayristirici.add_argument("--cikti", type=Path, default=Path(__file__).resolve().parent / "ham")
    ayristirici.add_argument(
        "--kanal",
        default="chrome",
        help="Playwright tarayıcı kanalı; boş verilirse indirilen Chromium kullanılır",
    )
    arg = ayristirici.parse_args()
    adres = arg.adres.rstrip("/")
    if urlparse(adres).hostname not in YEREL_ADLAR:
        raise SystemExit(
            "Bu betik masa açıp sipariş verir; yalnızca bu bilgisayardaki kurulumda (localhost) çalışır."
        )
    parola = ayar_oku("SEED_PAROLA")
    if not parola:
        raise SystemExit("SEED_PAROLA bulunamadı (ortam değişkeni, .env ya da .env.example).")
    arg.cikti.mkdir(parents=True, exist_ok=True)

    with httpx.Client(base_url=adres, timeout=20) as api:
        kod = ServisAni(api, parola).kur()
    with sync_playwright() as p:
        tarayici = p.chromium.launch(channel=arg.kanal or None)
        cekim = Cekim(tarayici, adres, parola, arg.cikti)
        cekim.garson_paneli()
        cekim.musteri(kod)
        cekim.mutfak_ekrani()
        cekim.yonetici_paneli()
        tarayici.close()


if __name__ == "__main__":
    main()
