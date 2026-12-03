// Kural Laboratuvarı: iş kurallarını ve hata kodlarını canlı sistemde tek tıkla dener.
// Her senaryo gerçek API isteği gönderir; istek, durum kodu ve yanıt perdede görünür.
// Garson/mutfak rolleri için yönetici, DEMO_MODU açıkken /api/demo/token ile token alır.
// Yan etkili senaryolar son masada ("laboratuvar masası") çalışır ve kendini toparlar.

import { h, ikon } from "/ortak/dom.js";
import { yukleniyor } from "/ortak/ui.js";

let yoneticiToken = () => null;
const onbellek = new Map();

class LabHatasi extends Error {}

async function istek(yontem, yol, { govde, hamGovde, token = yoneticiToken(), form, basliklar = {} } = {}) {
  const ayar = { method: yontem, headers: { ...basliklar } };
  if (token) ayar.headers.Authorization = `Bearer ${token}`;
  if (form) ayar.body = form;
  else if (hamGovde !== undefined) ayar.body = hamGovde;
  else if (govde !== undefined) {
    ayar.headers["Content-Type"] = "application/json";
    ayar.body = JSON.stringify(govde);
  }
  const t0 = performance.now();
  const yanit = await fetch(yol, ayar);
  const metin = await yanit.text();
  let veri;
  try {
    veri = metin ? JSON.parse(metin) : null;
  } catch {
    veri = metin.slice(0, 160);
  }
  return { yontem, yol, durum: yanit.status, veri, basliklar: yanit.headers, sure: Math.round(performance.now() - t0) };
}

async function zorunlu(yanitSozu, aciklama) {
  const y = await yanitSozu;
  if (y.durum >= 400) throw new LabHatasi(`${aciklama}: ${y.durum} ${y.veri?.hata || ""}`);
  return y.veri;
}

const baglam = {
  async rolToken(rol) {
    if (!onbellek.has(rol)) {
      const veri = await zorunlu(istek("POST", "/api/demo/token", { govde: { rol } }), `${rol} token'ı alınamadı (DEMO_MODU açık mı?)`);
      onbellek.set(rol, veri.token);
    }
    return onbellek.get(rol);
  },
  async masalar() {
    return (await zorunlu(istek("GET", "/api/masalar?boyut=100"), "Masalar alınamadı")).ogeler;
  },
  async labMasasi() {
    const masalar = await this.masalar();
    let masa = masalar[masalar.length - 1];
    if (!masa.oturum) {
      await zorunlu(istek("POST", `/api/masalar/${masa.id}/oturum`, { govde: { kisi_sayisi: 3 }, token: await this.rolToken("garson") }), "Laboratuvar masası açılamadı");
      masa = (await this.masalar()).find((m) => m.id === masa.id);
    }
    return masa;
  },
  async kapaliMasa() {
    const masalar = await this.masalar();
    const masa = masalar.slice(0, -1).find((m) => !m.oturum);
    if (!masa) throw new LabHatasi("Boş masa bulunamadı; bir masayı kapatıp yeniden deneyin");
    return masa;
  },
  async kod(masaId) {
    return (await zorunlu(istek("GET", `/api/masalar/${masaId}/qr`), "QR kodu alınamadı")).kod;
  },
  async urun() {
    const urunler = (await zorunlu(istek("GET", "/api/urunler?boyut=100", { token: null }), "Ürünler alınamadı")).ogeler;
    return urunler.find((u) => u.ad === "Çay" && !u.tukendi) || urunler.find((u) => !u.tukendi);
  },
  async labSiparisi() {
    const masa = await this.labMasasi();
    const urun = await this.urun();
    const kod = await this.kod(masa.id);
    return { masa, urun, siparis: istek("POST", `/api/qr/${kod}/siparisler`, { govde: { kalemler: [{ urun_id: urun.id, adet: 1 }] }, token: null }) };
  },
};

const SENARYOLAR = [
  {
    baslik: "Token olmadan istek",
    kural: "Korumalı uç noktalar token yoksa 401 döner.",
    beklenen: "401",
    calis: async () => [await istek("GET", "/api/masalar", { token: null })],
  },
  {
    baslik: "Bozuk JSON gövdesi",
    kural: "Çözülemeyen JSON 400 ve {\"hata\": …} gövdesiyle reddedilir.",
    beklenen: "400",
    calis: async () => [await istek("POST", "/api/auth/giris", { hamGovde: '{"kullanici_adi": ', basliklar: { "Content-Type": "application/json" }, token: null })],
  },
  {
    baslik: "Sayfa boyutu sınırı",
    kural: "Liste uç noktalarında boyut en fazla 100 olabilir.",
    beklenen: "422",
    calis: async () => [await istek("GET", "/api/urunler?sayfa=1&boyut=101", { token: null })],
  },
  {
    baslik: "İmzası bozuk QR bağlantısı",
    kural: "QR kodu masaya özel ve imzalıdır; imzası değişen bağlantı reddedilir.",
    beklenen: "403",
    calis: async () => {
      const masa = await baglam.kapaliMasa();
      const kod = await baglam.kod(masa.id);
      const bozuk = kod.slice(0, -1) + (kod.endsWith("A") ? "B" : "A");
      return [await istek("POST", "/api/qr/giris", { govde: { kod: bozuk }, token: null })];
    },
  },
  {
    baslik: "Müşteri masa oturumu açamaz",
    kural: "Masa oturumunu yalnızca garson açar; müşteri token'ı 403 alır.",
    beklenen: "403",
    calis: async () => {
      const masa = await baglam.kapaliMasa();
      const giris = await zorunlu(istek("POST", "/api/qr/giris", { govde: { kod: await baglam.kod(masa.id) }, token: null }), "QR girişi yapılamadı");
      return [await istek("POST", `/api/masalar/${masa.id}/oturum`, { govde: { kisi_sayisi: 2 }, token: giris.token })];
    },
  },
  {
    baslik: "Mutfak menüye ürün ekleyemez",
    kural: "Ürün eklemek yöneticinin işidir; mutfak rolü 403 alır.",
    beklenen: "403",
    calis: async () => [
      await istek("POST", "/api/urunler", { govde: { kategori_id: 1, ad: "Yetkisiz ürün", fiyat: 10 }, token: await baglam.rolToken("mutfak") }),
    ],
  },
  {
    baslik: "Mutfak masa kapatamaz",
    kural: "Masayı garson ya da yönetici kapatır; mutfak rolü 403 alır.",
    beklenen: "403",
    calis: async () => {
      const masa = await baglam.labMasasi();
      return [await istek("POST", `/api/masalar/${masa.id}/kapat`, { token: await baglam.rolToken("mutfak") })];
    },
  },
  {
    baslik: "T1 · Kapalı masaya sipariş",
    kural: "Oturumu kapalı masanın bağlantısıyla sipariş verilemez.",
    beklenen: "409",
    calis: async () => {
      const masa = await baglam.kapaliMasa();
      const urun = await baglam.urun();
      const kod = await baglam.kod(masa.id);
      return [await istek("POST", `/api/qr/${kod}/siparisler`, { govde: { kalemler: [{ urun_id: urun.id, adet: 1 }] }, token: null })];
    },
  },
  {
    baslik: "T2 · Tükenen ürün sipariş edilemez",
    kural: "Mutfak ürünü tükendi yapınca o ürünün siparişi 409 döner.",
    beklenen: "409",
    dogrula: (adimlar) => adimlar[1]?.durum === 409,
    calis: async () => {
      const masa = await baglam.labMasasi();
      const urun = await baglam.urun();
      const kod = await baglam.kod(masa.id);
      const adimlar = [await istek("PATCH", `/api/urunler/${urun.id}/tukendi`, { govde: { tukendi: true } })];
      adimlar.push(await istek("POST", `/api/qr/${kod}/siparisler`, { govde: { kalemler: [{ urun_id: urun.id, adet: 1 }] }, token: null }));
      adimlar.push(await istek("PATCH", `/api/urunler/${urun.id}/tukendi`, { govde: { tukendi: false } }));
      return adimlar;
    },
  },
  {
    baslik: "T3 · Kalem durumu geri alınamaz",
    kural: "Hazır kalemi tekrar hazırlanıyor yapmak 409 döner.",
    beklenen: "409",
    dogrula: (adimlar) => adimlar[3]?.durum === 409,
    calis: async () => {
      const { siparis } = await baglam.labSiparisi();
      const ilk = await siparis;
      const kalemId = ilk.veri?.kalemler?.[0]?.id;
      if (!kalemId) return [ilk];
      const yol = `/api/kalemler/${kalemId}/durum`;
      const adimlar = [ilk];
      for (const yeni of ["hazirlaniyor", "hazir", "hazirlaniyor", "servis_edildi"]) {
        adimlar.push(await istek("PATCH", yol, { govde: { durum: yeni } }));
      }
      return adimlar;
    },
  },
  {
    baslik: "Ödenmemiş masa kapatılamaz",
    kural: "Hesap ödenmeden masa kapatılırsa 409 döner.",
    beklenen: "409",
    dogrula: (adimlar) => adimlar[adimlar.length - 1]?.durum === 409,
    calis: async () => {
      const { masa, siparis } = await baglam.labSiparisi();
      return [await siparis, await istek("POST", `/api/masalar/${masa.id}/kapat`)];
    },
  },
  {
    baslik: "Hesap bölme · kuruş farkı",
    kural: "Eşit bölmede parçaların toplamı hesaba eşittir; kuruş farkı son kişiye eklenir.",
    beklenen: "200 · Σ = hesap",
    dogrula: (adimlar) => {
      const b = adimlar[adimlar.length - 1]?.veri?.aktif_bolme;
      return Boolean(b) && b.parcalar.reduce((t, p) => t + p.tutar_kurus, 0) === b.tutar_kurus;
    },
    calis: async () => {
      const { masa, siparis } = await baglam.labSiparisi(); // bölünecek bir tutar olsun
      const ilk = await siparis;
      const y = await istek("POST", `/api/oturumlar/${masa.oturum.id}/hesap/bol`, { govde: { yontem: "esit", kisi_sayisi: 3 } });
      const b = y.veri?.aktif_bolme;
      if (b) y.not = `Parçalar: ${b.parcalar.map((p) => (p.tutar_kurus / 100).toFixed(2)).join(" + ")} = ${(b.tutar_kurus / 100).toFixed(2)} TL`;
      return [ilk, y];
    },
  },
  {
    baslik: "Ödeme sonrası masa kapanır",
    kural: "Kalan tutar ödenince kapatma 200 döner (varsa önceki bölme iptal edilir).",
    beklenen: "200",
    calis: async () => {
      const masa = await baglam.labMasasi();
      const hesap = await istek("GET", `/api/oturumlar/${masa.oturum.id}/hesap`);
      hesap.not = `Kalan: ${((hesap.veri?.kalan_kurus || 0) / 100).toFixed(2)} TL`;
      const adimlar = [hesap];
      if (hesap.veri?.aktif_bolme) adimlar.push(await istek("DELETE", `/api/oturumlar/${masa.oturum.id}/hesap/bolme`));
      if ((hesap.veri?.kalan_kurus || 0) > 0) {
        adimlar.push(await istek("POST", `/api/oturumlar/${masa.oturum.id}/odemeler`, { govde: { yontem: "kart" } }));
      }
      adimlar.push(await istek("POST", `/api/masalar/${masa.id}/kapat`));
      return adimlar;
    },
  },
  {
    baslik: "Dosya türü denetimi",
    kural: "Ürün görseli yalnızca JPEG, PNG ya da WEBP olabilir.",
    beklenen: "415",
    calis: async () => {
      const urun = await baglam.urun();
      const form = new FormData();
      form.append("dosya", new Blob(["bu bir görsel değil"], { type: "text/plain" }), "not.txt");
      return [await istek("POST", `/api/urunler/${urun.id}/gorsel`, { form })];
    },
  },
  {
    baslik: "Dosya boyutu denetimi",
    kural: "2 MB'tan büyük görsel reddedilir.",
    beklenen: "413",
    calis: async () => {
      const urun = await baglam.urun();
      const veri = new Uint8Array(2.3 * 1024 * 1024);
      veri.set([0xff, 0xd8, 0xff, 0xe0]);
      const form = new FormData();
      form.append("dosya", new Blob([veri], { type: "image/jpeg" }), "buyuk.jpg");
      return [await istek("POST", `/api/urunler/${urun.id}/gorsel`, { form })];
    },
  },
  {
    baslik: "Giriş denemesi sınırı",
    kural: "Aynı kullanıcı adıyla dakikada 5 hatalı denemeden sonra 429 döner.",
    beklenen: "401 ×5 → 429",
    dogrula: (adimlar) => adimlar.slice(0, 5).every((a) => a.durum === 401) && adimlar[5]?.durum === 429,
    calis: async () => {
      const kullanici = `lab-${Date.now()}`;
      const adimlar = [];
      for (let i = 0; i < 6; i += 1) {
        adimlar.push(await istek("POST", "/api/auth/giris", { govde: { kullanici_adi: kullanici, parola: "yanlis-parola" }, token: null }));
      }
      return adimlar;
    },
  },
  {
    baslik: "Önbellekli rapor",
    kural: "Rapor Redis'te ONBELLEK_SN saniye tutulur; ikinci istek önbellekten gelir.",
    beklenen: "X-Cache: HIT",
    dogrula: (adimlar) => adimlar[1]?.basliklar.get("X-Cache") === "HIT",
    calis: async () => {
      const ilk = await istek("GET", "/api/raporlar/satis");
      const ikinci = await istek("GET", "/api/raporlar/satis");
      [ilk, ikinci].forEach((y) => {
        y.not = `X-Cache: ${y.basliklar.get("X-Cache")}`;
        y.veri = null;
      });
      return [ilk, ikinci];
    },
  },
];

function adimSatiri(adim) {
  const sinif = `kod kod-${String(adim.durum)[0]}`;
  const govde = adim.not || (adim.veri ? JSON.stringify(adim.veri) : "");
  return h(
    "div",
    { sinif: "satir" },
    h("span", { sinif: "istek" }, `${adim.yontem} ${adim.yol} → `),
    h("span", { sinif }, String(adim.durum)),
    h("span", { sinif: "istek" }, ` ${adim.sure} ms`),
    govde ? h("span", { sinif: "govde" }, govde.length > 220 ? `${govde.slice(0, 220)}…` : govde) : null,
  );
}

function senaryoKarti(senaryo, sonucDegisti) {
  const terminal = h("div", { sinif: "terminal", "aria-live": "polite" });
  const rozet = h("span", { sinif: "cip" }, "Denenmedi");
  const dugme = h("button", { sinif: "btn btn-koyu btn-kucuk", type: "button" }, ikon("oynat"), "Dene");
  const kart = h(
    "article",
    { sinif: "lab-kart" },
    h("header", {}, h("h3", {}, senaryo.baslik), h("span", { sinif: "beklenen", title: "Beklenen sonuç" }, senaryo.beklenen)),
    h("p", {}, senaryo.kural),
    terminal,
    h("div", { sinif: "lab-alt" }, rozet, dugme),
  );

  async function calistir() {
    yukleniyor(dugme, true);
    kart.classList.remove("gecti", "kaldi");
    terminal.replaceChildren();
    let gecti = false;
    try {
      const adimlar = await senaryo.calis();
      adimlar.forEach((a) => terminal.append(adimSatiri(a)));
      const son = adimlar[adimlar.length - 1];
      gecti = senaryo.dogrula ? senaryo.dogrula(adimlar) : String(son?.durum) === senaryo.beklenen;
    } catch (hata) {
      terminal.append(h("div", { sinif: "satir" }, h("span", { sinif: "kod kod-5" }, "HATA"), ` ${hata.message}`));
    } finally {
      yukleniyor(dugme, false);
    }
    kart.classList.add(gecti ? "gecti" : "kaldi");
    rozet.dataset.durum = gecti ? "ok" : "hata";
    rozet.replaceChildren(ikon(gecti ? "onay" : "uyari"), gecti ? "Beklenen kod döndü" : "Beklenmeyen sonuç");
    sonucDegisti(senaryo, gecti);
    return gecti;
  }
  dugme.addEventListener("click", calistir);
  return { kart, calistir };
}

export const kurallarGorunumu = {
  async ciz(kok, { token }) {
    yoneticiToken = token;
    onbellek.clear();
    const sonuclar = new Map();
    const ozet = h("span", { sinif: "lab-ozet" }, `0 / ${SENARYOLAR.length}`);
    const sonucDegisti = (senaryo, gecti) => {
      sonuclar.set(senaryo, gecti);
      const gecen = [...sonuclar.values()].filter(Boolean).length;
      ozet.textContent = `${gecen} / ${SENARYOLAR.length} beklenen kodu döndü`;
    };
    const kartlar = SENARYOLAR.map((s) => senaryoKarti(s, sonucDegisti));
    const hepsi = h("button", { sinif: "btn btn-ana", type: "button" }, ikon("oynat"), "Tümünü sırayla çalıştır");
    hepsi.addEventListener("click", async () => {
      yukleniyor(hepsi, true);
      for (const k of kartlar) {
        k.kart.scrollIntoView({ behavior: "smooth", block: "center" });
        await k.calistir();
      }
      yukleniyor(hepsi, false);
    });
    kok.append(
      h(
        "div",
        { sinif: "arac-cubugu" },
        h("p", { sinif: "soluk", stil: { maxWidth: "70ch" } }, "Her kart gerçek bir API isteği gönderir ve dönen durum kodunu gösterir. Yan etkili senaryolar son masada çalışır; sıra bozulmasın diye “Tümünü sırayla çalıştır” önerilir."),
        h("div", { sinif: "detay-satir" }, ozet, hepsi),
      ),
      h("div", { sinif: "lab-izgara" }, kartlar.map((k) => k.kart)),
    );
  },
};
