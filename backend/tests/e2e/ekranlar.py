"""Uçtan uca testlerde üç ekranı süren yardımcılar (sayfa nesneleri) ve cihaz boyutları.

Seçiciler önce kullanıcının gördüğü rol ve adları kullanır (düğme, iletişim kutusu, başlık); fiş ve
ürün kartı gibi listelerde arayüzün kendi veri öznitelikleri (data-siparis, data-urun) kullanılır.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

from playwright.sync_api import Locator, Page, Request, Response, expect

from tests.kabul.conftest import PAROLA

LAPTOP = {"viewport": {"width": 1440, "height": 900}}
TABLET = {"viewport": {"width": 1194, "height": 834}, "has_touch": True}
TELEFON = {"viewport": {"width": 390, "height": 844}, "device_scale_factor": 3, "is_mobile": True, "has_touch": True}

# Panel, QR bağlantısı bu adlardan biriyse "telefon okutamaz" uyarısı gösterir (frontend/panel/masalar.js).
YEREL_ADLAR = frozenset({"localhost", "127.0.0.1", "::1"})
SESSIZLIK_MS = 750


def sayaci_ayarla(grup: Locator, hedef: int) -> None:
    """Artır/Azalt düğmeli bir sayacı hedef değere getirir."""
    cikti = grup.locator("output")
    for _ in range(50):
        simdiki = int(cikti.inner_text())
        if simdiki == hedef:
            break
        grup.get_by_role("button", name="Artır" if simdiki < hedef else "Azalt").click()
    expect(cikti).to_have_text(str(hedef))


def _istek_mi(yol_sonu: str, yontem: str):
    return lambda yanit: yanit.url.endswith(yol_sonu) and yanit.request.method == yontem


@dataclass
class Panel:
    """Personel paneli (laptop): garson masayı açar, QR gösterir, servis eder, masayı kapatır."""

    sayfa: Page

    def giris(self, kullanici: str = "garson") -> None:
        self.sayfa.goto("/panel/", wait_until="domcontentloaded")
        self.sayfa.locator("input[name=kullanici_adi]").fill(kullanici)
        self.sayfa.locator("input[name=parola]").fill(PAROLA)
        self.sayfa.get_by_role("button", name="Giriş yap", exact=True).click()
        expect(self.sayfa.locator("#uygulama")).to_be_visible()
        expect(self.sayfa.locator("#baglanti")).to_have_attribute("data-durum", "canli")

    def masa_cekmecesi(self, masa_ad: str) -> Locator:
        self.sayfa.get_by_role("button", name=re.compile(rf"^{re.escape(masa_ad)}, ")).click()
        cekmece = self.sayfa.locator(".cekmece.yan")
        expect(cekmece.get_by_role("heading", name=masa_ad, exact=True)).to_be_visible()
        return cekmece

    def masayi_ac(self, cekmece: Locator, kisi: int) -> None:
        sayaci_ayarla(cekmece.get_by_role("group", name="Kişi sayısı"), kisi)
        with self.sayfa.expect_response(_istek_mi("/oturum", "POST")) as yanit:
            cekmece.get_by_role("button", name="Masayı aç").click()
        assert yanit.value.status == 201, yanit.value.text()
        expect(cekmece.get_by_role("button", name="Masayı kapat")).to_be_visible()

    def qr_goster(self, cekmece: Locator, masa_ad: str) -> Locator:
        """QR çekmecesini açar; görselin gerçekten çizildiğini doğrular."""
        cekmece.get_by_role("button", name="QR kodunu göster").click()
        qr = self.sayfa.get_by_role("dialog", name=f"{masa_ad} · QR kod")
        resim = qr.get_by_role("img", name=f"{masa_ad} için QR kod")
        expect(resim).to_be_visible()
        assert resim.evaluate("r => r.decode().then(() => r.naturalWidth)") > 0, "QR görseli çizilemedi"
        return qr

    def qr_kapat(self, qr: Locator) -> None:
        qr.get_by_role("button", name="Kapat").click()
        expect(qr).to_have_count(0)

    def servis_et(self, cekmece: Locator, urun_ad: str) -> None:
        satir = cekmece.locator(".kalem-satiri", has_text=urun_ad)
        with self.sayfa.expect_response(_istek_mi("/durum", "PATCH")) as yanit:
            satir.get_by_role("button", name="Servis et").click()
        assert yanit.value.status == 200, yanit.value.text()
        expect(satir.locator(".cip")).to_have_text("Servis edildi")

    def masayi_kapat(self, cekmece: Locator, masa_id: int) -> Response:
        with self.sayfa.expect_response(_istek_mi(f"/api/masalar/{masa_id}/kapat", "POST")) as yanit:
            cekmece.get_by_role("button", name="Masayı kapat").click()
        return yanit.value


@dataclass
class Musteri:
    """Müşteri ekranı (telefon): QR bağlantısıyla menü, sepet, sipariş takibi ve hesap."""

    sayfa: Page

    def ac(self, yol: str) -> None:
        self.sayfa.goto(yol, wait_until="domcontentloaded")
        expect(self.sayfa.get_by_role("navigation", name="Bölümler")).to_be_visible()
        expect(self.sayfa.locator("#masa-etiketi")).to_have_attribute("data-durum", "canli")

    def sepete_ekle(self, urun: dict, secenek: str, tutar: str) -> None:
        self.sayfa.locator(f'.urun-kart[data-urun="{urun["id"]}"]').click()
        detay = self.sayfa.get_by_role("dialog", name=urun["ad"])
        detay.locator("label.secenek-satiri", has_text=secenek).click()
        expect(detay.get_by_role("radio", name=re.compile(rf"^{re.escape(secenek)}"))).to_be_checked()
        ekle = detay.get_by_role("button", name=re.compile("^Sepete ekle"))
        expect(ekle).to_contain_text(tutar)
        ekle.click()
        expect(self.sayfa.locator("#sepet-cubugu")).to_contain_text(tutar)

    def siparis_ver(self, urun_ad: str, secenek: str) -> dict:
        """Sepeti mutfağa gönderir, takip sekmesine geçer; sunucunun döndüğü siparişi verir."""
        self.sayfa.locator("#sepet-cubugu button").click()
        sepet = self.sayfa.get_by_role("dialog", name="Sepetiniz")
        expect(sepet.locator(".sepet-satiri", has_text=urun_ad)).to_contain_text(secenek)
        with self.sayfa.expect_response(_istek_mi("/api/siparisler", "POST")) as yanit:
            sepet.get_by_role("button", name="Siparişi mutfağa gönder").click()
        assert yanit.value.status == 201, yanit.value.text()
        expect(sepet.get_by_text("Siparişiniz mutfakta!")).to_be_visible()
        sepet.get_by_role("button", name="Siparişimi izle").click()
        expect(sepet).to_have_count(0)
        return yanit.value.json()

    def kalem_durumu(self, urun_ad: str) -> Locator:
        return self.sayfa.locator(".kalem-takip", has_text=urun_ad).locator(".cip")

    def hesabi_esit_bol(self, kisi: int, tutarlar: tuple[str, ...]) -> dict:
        """Hesap sekmesinde önizlemeyi doğrulayıp hesabı eşit böler; sunucunun yanıtını verir."""
        self.sayfa.locator("button[data-sekme=hesap]").click()
        self.sayfa.get_by_role("group", name="Ödeme yöntemi").get_by_role("button", name="Eşit böl").click()
        sayaci_ayarla(self.sayfa.get_by_role("group", name="Kişi sayısı"), kisi)
        onizleme = self.sayfa.locator(".bolme-onizleme .parca-kart .fiyat")
        expect(onizleme).to_have_text([re.compile(re.escape(t)) for t in tutarlar])
        with self.sayfa.expect_response(_istek_mi("/hesap/bol", "POST")) as yanit:
            self.sayfa.get_by_role("button", name=f"Hesabı {kisi} kişiye böl").click()
        assert yanit.value.status == 200, yanit.value.text()
        expect(self.sayfa.get_by_role("button", name="Öde", exact=True)).to_have_count(kisi)
        return yanit.value.json()

    def parca_ode(self, sira: int) -> None:
        kart = self.sayfa.locator(".parca-kart").filter(has=self.sayfa.get_by_text(f"Kişi {sira}", exact=True))
        kart.get_by_role("button", name="Öde", exact=True).click()
        odeme = self.sayfa.get_by_role("dialog", name=f"Kişi {sira}", exact=True)
        with self.sayfa.expect_response(_istek_mi("/odemeler", "POST")) as yanit:
            odeme.get_by_role("button", name="Ödemeyi tamamla").click()
        assert yanit.value.status == 201, yanit.value.text()
        expect(odeme.get_by_text("Ödeme alındı", exact=True)).to_be_visible()
        odeme.get_by_role("button", name="Tamam").click()
        expect(kart.get_by_text("Ödendi", exact=True)).to_be_visible()


@dataclass
class Mutfak:
    """Mutfak ekranı (tablet): fişler canlı akışla düşer, kalemler Başla → Hazır ilerler.

    Liste isteklerini (/api/mutfak/kalemler) sayar: bir fişin listeyi yeniden çekerek değil canlı
    akışla geldiği, ekran görünür olunca listenin yeniden çekildiği bu sayaçla doğrulanır.
    """

    sayfa: Page
    liste_istekleri: list[float] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.sayfa.on("request", self._istek_geldi)

    def _istek_geldi(self, istek: Request) -> None:
        if "/api/mutfak/kalemler" in istek.url:
            self.liste_istekleri.append(time.monotonic())

    def ac(self) -> None:
        self.sayfa.goto("/mutfak/", wait_until="domcontentloaded")
        self.sayfa.locator("input[name=parola]").fill(PAROLA)
        self.sayfa.get_by_role("button", name="Giriş yap ve başlat").click()
        expect(self.sayfa.locator("#perde")).to_be_hidden()
        expect(self.sayfa.locator("#baglanti")).to_have_attribute("data-durum", "canli")
        self.liste_durulsun()

    def liste_durulsun(self, en_fazla_sn: float = 10) -> None:
        """Açılıştaki ve canlı akışa bağlanınca yapılan liste isteklerinin bitmesini bekler."""
        bitis = time.monotonic() + en_fazla_sn
        while time.monotonic() < bitis:
            son = self.liste_istekleri[-1] if self.liste_istekleri else 0.0
            if time.monotonic() - son >= SESSIZLIK_MS / 1000:
                return
            self.sayfa.wait_for_timeout(100)  # Playwright olayları bu bekleyişte işlenir
        raise AssertionError("Mutfak listesi istekleri durulmadı")

    def iz_birak(self) -> int:
        """Sayfaya yenilenince silinecek bir iz bırakır; o ana kadarki liste isteği sayısını verir."""
        self.sayfa.evaluate("() => { window.e2eIzi = 'ayni-sayfa'; }")
        return len(self.liste_istekleri)

    def iz_duruyor_mu(self) -> bool:
        return self.sayfa.evaluate("() => window.e2eIzi === 'ayni-sayfa'")

    def fis(self, siparis_id: int, durum: str) -> Locator:
        return self.sayfa.locator(f'.kolon[data-durum="{durum}"] article.fis[data-siparis="{siparis_id}"]')

    def ilerlet(self, siparis_id: int, durum: str, dugme: str, sonraki: str) -> None:
        self.fis(siparis_id, durum).get_by_role("button", name=dugme, exact=True).click()
        expect(self.fis(siparis_id, sonraki)).to_be_visible()

    def gorunurluk(self, durum: str) -> None:
        """Tabletin uykuya geçmesini ("hidden") ya da uyanmasını ("visible") taklit eder."""
        self.sayfa.evaluate(
            """(durum) => {
                Object.defineProperty(document, "visibilityState", { configurable: true, get: () => durum });
                document.dispatchEvent(new Event("visibilitychange"));
            }""",
            durum,
        )
