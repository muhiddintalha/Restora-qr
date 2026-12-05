// Mutfak ekranı: yeni siparişler sayfa yenilenmeden (SSE) düşer; kalemler buradan ilerletilir.
// "Servis edildi" olan kalemler ekrandan kalkar. Bağlantı koparsa liste baştan yüklenir.

import { api, hepsiniAl, tokenKaynagi, yetkisizOlunca } from "/ortak/api.js";
import { BAGLANTI_ETIKETLERI, canliAkisBaslat, gecikme, saatiEsitle, sunucuSimdi } from "/ortak/akis.js";
import { $, $$, h, ikon } from "/ortak/dom.js";
import { saniyeMetni, sayacMetni, SONRAKI_DURUM } from "/ortak/bicim.js";
import { cekmeceAc, hataGoster, tost, yukleniyor } from "/ortak/ui.js";
import { sesAcikMi, sesiAc, sesiAyarla, ZILLER } from "/ortak/ses.js";

const TOKEN_ANAHTARI = "kekik.mutfak.token";
const SES_ANAHTARI = "kekik.mutfak.ses";
const KOLONLAR = ["alindi", "hazirlaniyor", "hazir"];
const DUGME_ETIKETI = { alindi: "Başla", hazirlaniyor: "Hazır", hazir: "Servis edildi" };
const TOPLU_ETIKET = { alindi: "Tümünü başlat", hazirlaniyor: "Tümü hazır", hazir: "Tümü servis edildi" };
const GEC_DK = 10;
const COK_GEC_DK = 20;
const YENI_ROZET_MS = 30_000;
const PARLAMA_MS = 1800;

const durum = {
  kalemler: new Map(), // kalem id → kalem
  yeniler: new Map(), // sipariş id → { zaman, gecikme }
  parlayanlar: new Set(), // az önce durumu değişen kalemler
  fisler: new Map(), // "durum:siparisId" → fiş elemanı
  akis: null,
  stokCekmecesi: null,
};

const kolonlar = Object.fromEntries(
  KOLONLAR.map((d) => {
    const kok = $(`.kolon[data-durum="${d}"]`);
    return [d, { liste: $(".kolon-liste", kok), sayi: $(".kolon-sayi", kok) }];
  }),
);

const token = () => localStorage.getItem(TOKEN_ANAHTARI);
tokenKaynagi(token);
yetkisizOlunca(() => {
  localStorage.removeItem(TOKEN_ANAHTARI);
  durum.akis?.kapat();
  durum.akis = null;
  girisGoster("Oturumun süresi doldu; yeniden giriş yapın.");
});

/* ── Perde: giriş ve başlatma ─────────────────────────────── */

function perdeGoster(...icerik) {
  const perde = $("#perde");
  perde.replaceChildren(h("div", { sinif: "perde-kart" }, icerik));
  perde.hidden = false;
}

function perdeyiKapat() {
  $("#perde").hidden = true;
}

const logo = () => h("img", { src: "/ortak/logo.svg", alt: "", width: 64, height: 64 });

function girisGoster(mesaj = "") {
  const hataEl = h("p", { sinif: "perde-hata", role: "alert" }, mesaj);
  const kullanici = h("input", {
    sinif: "girdi",
    name: "kullanici_adi",
    value: "mutfak",
    autocomplete: "username",
    required: true,
  });
  const parola = h("input", {
    sinif: "girdi",
    name: "parola",
    type: "password",
    autocomplete: "current-password",
    required: true,
  });
  const dugme = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "submit" }, "Giriş yap ve başlat");
  const form = h(
    "form",
    {
      onsubmit: async (olay) => {
        olay.preventDefault();
        sesiAc();
        hataEl.textContent = "";
        yukleniyor(dugme, true);
        try {
          const yanit = await api.gonder(
            "/api/auth/giris",
            { kullanici_adi: kullanici.value.trim(), parola: parola.value },
            { token: null },
          );
          localStorage.setItem(TOKEN_ANAHTARI, yanit.token);
          await ekraniCalistir();
        } catch (hata) {
          hataEl.textContent = `${hata.durum ? `${hata.durum} · ` : ""}${hata.message}`;
        } finally {
          yukleniyor(dugme, false);
        }
      },
    },
    h("label", { sinif: "alan" }, h("span", {}, "Kullanıcı adı"), kullanici),
    h("label", { sinif: "alan" }, h("span", {}, "Parola"), parola),
    hataEl,
    dugme,
  );
  perdeGoster(
    logo(),
    h("h1", {}, "Mutfak ekranı"),
    h("p", {}, "Mutfak hesabıyla giriş yapın. Yeni siparişler bu ekrana sayfa yenilenmeden düşer."),
    form,
  );
  setTimeout(() => parola.focus(), 60);
}

function baslatmaGoster() {
  const dugme = h(
    "button",
    {
      sinif: "btn btn-ana btn-buyuk btn-tam",
      type: "button",
      onclick: async () => {
        sesiAc();
        yukleniyor(dugme, true);
        await ekraniCalistir();
        yukleniyor(dugme, false);
      },
    },
    ikon("oynat"),
    "Mutfak ekranını başlat",
  );
  perdeGoster(
    logo(),
    h("h1", {}, "Servise hazır mısınız?"),
    h("p", {}, "Başlattığınızda yeni siparişlerde zil çalar ve ekran uykuya geçmez."),
    dugme,
  );
}

/* ── Çalıştırma ve senkronizasyon ─────────────────────────── */

async function ekraniCalistir() {
  await saatiEsitle();
  if (!(await senkronize())) return;
  perdeyiKapat();
  uykuyuEngelle();
  durum.akis ??= canliAkisBaslat({
    olay: olayIsle,
    durumDegisti: baglantiDurumu,
    yenidenSenkronize: senkronize,
  });
}

async function senkronize() {
  try {
    const kalemler = await hepsiniAl("/api/mutfak/kalemler");
    durum.kalemler = new Map(kalemler.map((k) => [k.id, k]));
    ciz();
    return true;
  } catch (hata) {
    if (hata.durum === 401 || hata.durum === 403) {
      localStorage.removeItem(TOKEN_ANAHTARI);
      girisGoster(hata.durum === 403 ? "Bu hesap mutfak ekranını açamaz." : "Yeniden giriş yapın.");
    } else {
      hataGoster(hata, "Mutfak listesi alınamadı");
    }
    return false;
  }
}

async function uykuyuEngelle() {
  try {
    await navigator.wakeLock?.request("screen");
  } catch {
    /* HTTPS olmayan adreslerde desteklenmez; ekran yine çalışır */
  }
}

// Tablet uykudan ya da arka plandan dönünce: ekran kilidi düşmüş, bağlantı sessizce kopmuş ve
// tarayıcı sesi askıya almış olabilir. Kilidi yeniden alır, listeyi baştan çeker, sesi uyandırır.
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState !== "visible" || !durum.akis) return;
  uykuyuEngelle();
  senkronize();
  sesiAc();
});

let kopukZamanlayici = null;

function baglantiDurumu(yeni) {
  const el = $("#baglanti");
  el.dataset.durum = yeni;
  el.textContent = BAGLANTI_ETIKETLERI[yeni] || yeni;
  clearTimeout(kopukZamanlayici);
  if (yeni === "canli") {
    $("#kopuk-serit").hidden = true;
  } else if (yeni === "kopuk" || yeni === "sorunlu") {
    kopukZamanlayici = setTimeout(() => {
      $("#kopuk-serit").hidden = false;
    }, 2500);
  }
}

/* ── Canlı olaylar ────────────────────────────────────────── */

function olayIsle(olay) {
  if (olay.tur === "siparis_olustu") {
    const siparis = olay.veri.siparis;
    siparis.kalemler.forEach((k) => durum.kalemler.set(k.id, k));
    const ms = gecikme(olay);
    durum.yeniler.set(siparis.id, { zaman: Date.now(), gecikme: ms });
    setTimeout(ciz, YENI_ROZET_MS + 100);
    gecikmeGoster(ms);
    ZILLER.yeniSiparis();
    ciz();
    // Sıra eskiden yeniye korunur; yeni fiş görünmüyorsa sütun ona kayar
    durum.fisler.get(`alindi:${siparis.id}`)?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  } else if (olay.tur === "kalem_guncellendi") {
    kalemiUygula(olay.veri.kalem);
  } else if (olay.tur === "urun_guncellendi") {
    stokSatiriniGuncelle(olay.veri.urun);
  }
}

function kalemiUygula(kalem) {
  const onceki = durum.kalemler.get(kalem.id);
  if (onceki && onceki.durum === kalem.durum) return; // aynı değişiklik hem yanıtla hem olayla gelir
  if (kalem.durum === "servis_edildi") {
    durum.kalemler.delete(kalem.id);
  } else {
    durum.kalemler.set(kalem.id, kalem);
    durum.parlayanlar.add(kalem.id);
    setTimeout(() => durum.parlayanlar.delete(kalem.id), PARLAMA_MS);
  }
  ciz();
}

function gecikmeGoster(ms) {
  const el = $("#gecikme");
  el.replaceChildren(ikon("simsek"), `Ekrana ${saniyeMetni(ms)}`);
  el.title = "Son siparişin sunucudan bu ekrana ulaşma süresi";
  el.hidden = false;
}

/* ── Çizim: fişler anahtarlı güncellenir, yalnız yeni fiş animasyonla girer ── */

function kolonlaraGrupla() {
  const gruplar = Object.fromEntries(KOLONLAR.map((d) => [d, new Map()]));
  const sirali = [...durum.kalemler.values()].sort(
    (a, b) => a.siparis_id - b.siparis_id || a.id - b.id,
  );
  for (const kalem of sirali) {
    const kolon = gruplar[kalem.durum];
    if (!kolon) continue;
    if (!kolon.has(kalem.siparis_id)) kolon.set(kalem.siparis_id, []);
    kolon.get(kalem.siparis_id).push(kalem);
  }
  return gruplar;
}

function ciz() {
  const gruplar = kolonlaraGrupla();
  const gorulen = new Set();
  for (const d of KOLONLAR) {
    const { liste, sayi } = kolonlar[d];
    let onceki = null;
    let adet = 0;
    for (const [siparisId, kalemler] of gruplar[d]) {
      const anahtar = `${d}:${siparisId}`;
      gorulen.add(anahtar);
      adet += kalemler.length;
      let fis = durum.fisler.get(anahtar);
      if (!fis) {
        fis = h("article", { sinif: "fis giris", veri: { durum: d, siparis: siparisId } });
        fis.addEventListener("animationend", (e) => {
          if (e.animationName === "fis-giris") fis.classList.remove("giris");
        });
        durum.fisler.set(anahtar, fis);
      }
      fisiDoldur(fis, d, siparisId, kalemler);
      const hedef = onceki ? onceki.nextElementSibling : liste.firstElementChild;
      if (fis !== hedef) liste.insertBefore(fis, hedef);
      onceki = fis;
    }
    sayi.textContent = String(adet);
  }
  for (const [anahtar, fis] of durum.fisler) {
    if (gorulen.has(anahtar)) continue;
    durum.fisler.delete(anahtar);
    fis.classList.add("cikis");
    setTimeout(() => fis.remove(), 320);
  }
  ozetiGuncelle(gruplar);
  sayaclariGuncelle();
}

function fisiDoldur(fis, d, siparisId, kalemler) {
  const ilk = kalemler[0];
  const yeni = durum.yeniler.get(siparisId);
  const yeniMi = d === "alindi" && yeni && Date.now() - yeni.zaman < YENI_ROZET_MS;
  fis.classList.toggle("yeni", Boolean(yeniMi));

  const baslik = h(
    "header",
    { sinif: "fis-baslik" },
    h(
      "div",
      {},
      h("span", { sinif: "fis-masa" }, ilk.masa_ad),
      h(
        "span",
        { sinif: "fis-alt" },
        h("span", { sinif: "fis-no" }, `#${siparisId}`),
        yeniMi ? h("span", { sinif: "fis-yeni-rozet" }, "YENİ") : null,
        yeniMi ? h("span", { sinif: "fis-gecikme" }, ikon("simsek"), ` ${saniyeMetni(yeni.gecikme)}`) : null,
      ),
    ),
    h("time", { sinif: "fis-sayac", datetime: ilk.olusturma, veri: { baslangic: ilk.olusturma } }, "00:00"),
  );
  const liste = h("ul", { sinif: "fis-kalemler" }, kalemler.map(kalemSatiri));
  const siparisNotu = ilk.siparis_notu
    ? h("p", { sinif: "fis-siparis-notu" }, ikon("not"), ` ${ilk.siparis_notu}`)
    : null;
  const toplu =
    kalemler.length > 1
      ? h(
          "div",
          { sinif: "fis-alt-cubuk" },
          h(
            "button",
            { sinif: "fis-toplu", type: "button", onclick: (e) => topluIlerlet(kalemler, e.currentTarget) },
            TOPLU_ETIKET[d],
          ),
        )
      : null;
  fis.replaceChildren(...[baslik, liste, siparisNotu, toplu].filter(Boolean));
}

function kalemSatiri(kalem) {
  const secenekler = kalem.secenekler.map((s) => s.ad).join(" · ");
  return h(
    "li",
    { sinif: `fis-kalem${durum.parlayanlar.has(kalem.id) ? " parla" : ""}`, veri: { kalem: kalem.id } },
    h("span", { sinif: "fis-adet" }, `${kalem.adet}×`),
    h(
      "div",
      { sinif: "fis-urun" },
      h("strong", {}, kalem.urun_adi),
      secenekler ? h("small", {}, secenekler) : null,
      kalem.notu ? h("span", { sinif: "fis-not" }, ikon("not"), kalem.notu) : null,
    ),
    h(
      "button",
      { sinif: "fis-ilerlet", type: "button", onclick: (e) => ilerlet(kalem, e.currentTarget) },
      DUGME_ETIKETI[kalem.durum],
    ),
  );
}

function sayaclariGuncelle() {
  const simdi = sunucuSimdi();
  for (const el of $$(".fis-sayac")) {
    const gecen = simdi - Date.parse(el.dataset.baslangic);
    const dakika = gecen / 60000;
    el.textContent = sayacMetni(gecen);
    el.classList.toggle("gec", dakika >= GEC_DK && dakika < COK_GEC_DK);
    el.classList.toggle("cok-gec", dakika >= COK_GEC_DK);
  }
}

function ozetiGuncelle(gruplar) {
  const say = (d) => [...gruplar[d].values()].reduce((t, k) => t + k.length, 0);
  const mutfakta = say("alindi") + say("hazirlaniyor");
  $("#ozet").textContent = `Mutfakta ${mutfakta} kalem · servis bekleyen ${say("hazir")}`;
}

/* ── İşlemler ─────────────────────────────────────────────── */

async function durumuIlerlet(kalem) {
  const hedef = SONRAKI_DURUM[kalem.durum];
  const guncel = await api.yamala(`/api/kalemler/${kalem.id}/durum`, { durum: hedef });
  kalemiUygula(guncel);
  if (hedef === "hazir") ZILLER.hazir();
}

async function ilerlet(kalem, dugme) {
  yukleniyor(dugme, true);
  try {
    await durumuIlerlet(kalem);
  } catch (hata) {
    hataGoster(hata, "Durum değiştirilemedi");
    if (hata.durum === 409) senkronize();
  } finally {
    if (dugme.isConnected) yukleniyor(dugme, false);
  }
}

async function topluIlerlet(kalemler, dugme) {
  yukleniyor(dugme, true);
  try {
    for (const kalem of kalemler) await durumuIlerlet(kalem);
  } catch (hata) {
    hataGoster(hata, "Durum değiştirilemedi");
    if (hata.durum === 409) senkronize();
  } finally {
    if (dugme.isConnected) yukleniyor(dugme, false);
  }
}

/* ── Stok (tükendi) çekmecesi ─────────────────────────────── */

function stokSatiri(urun) {
  const girdi = h("input", {
    type: "checkbox",
    role: "switch",
    "aria-label": `${urun.ad} tükendi`,
    checked: urun.tukendi,
    onchange: async (olay) => {
      const tukendi = olay.target.checked;
      try {
        await api.yamala(`/api/urunler/${urun.id}/tukendi`, { tukendi });
        tost(tukendi ? `${urun.ad} tükendi olarak işaretlendi` : `${urun.ad} yeniden satışta`, {
          tur: tukendi ? "bilgi" : "basari",
        });
      } catch (hata) {
        olay.target.checked = !tukendi;
        hataGoster(hata);
      }
    },
  });
  return h(
    "label",
    { sinif: "stok-satir", veri: { urun: urun.id, ad: urun.ad.toLocaleLowerCase("tr-TR") } },
    h("span", {}, urun.ad),
    h("span", { sinif: "anahtar" }, girdi, h("span")),
  );
}

function stokSatiriniGuncelle(urun) {
  const girdi = durum.stokCekmecesi?.cekmece.querySelector(`[data-urun="${urun.id}"] input`);
  if (girdi) girdi.checked = urun.tukendi;
}

async function stokAc() {
  let menu;
  try {
    menu = await api.al("/api/menu", { token: null });
  } catch (hata) {
    hataGoster(hata, "Menü alınamadı");
    return;
  }
  const arama = h("input", {
    sinif: "girdi stok-arama",
    type: "search",
    placeholder: "Ürün ara…",
    "aria-label": "Ürün ara",
    oninput: () => {
      const aranan = arama.value.toLocaleLowerCase("tr-TR");
      $$(".stok-satir", icerik).forEach((s) => {
        s.hidden = aranan && !s.dataset.ad.includes(aranan);
      });
    },
  });
  const icerik = h(
    "div",
    {},
    h("p", { sinif: "soluk", stil: { color: "var(--metin-2)", marginBottom: "12px" } }, "Açık anahtar = tükendi. Müşteri ekranları anında güncellenir; tükenen ürün sipariş edilirse 409 döner."),
    arama,
    menu.kategoriler.map((k) =>
      h("section", { sinif: "stok-grup" }, h("h3", {}, k.ad), k.urunler.map(stokSatiri)),
    ),
  );
  durum.stokCekmecesi = cekmeceAc({
    baslik: "Stok durumu",
    icerik,
    yan: true,
    kapaninca: () => {
      durum.stokCekmecesi = null;
    },
  });
}

/* ── Üst çubuk ────────────────────────────────────────────── */

function sesDugmesiniCiz() {
  const dugme = $("#ses-dugmesi");
  dugme.replaceChildren(ikon(sesAcikMi() ? "ses" : "sessiz"));
  dugme.setAttribute("aria-label", sesAcikMi() ? "Sesi kapat" : "Sesi aç");
}

function cikisYap() {
  localStorage.removeItem(TOKEN_ANAHTARI);
  durum.akis?.kapat();
  durum.akis = null;
  durum.kalemler.clear();
  ciz();
  girisGoster();
}

function ustCubuguHazirla() {
  sesiAyarla(localStorage.getItem(SES_ANAHTARI) !== "0");
  sesDugmesiniCiz();
  $("#ses-dugmesi").addEventListener("click", () => {
    sesiAyarla(!sesAcikMi());
    localStorage.setItem(SES_ANAHTARI, sesAcikMi() ? "1" : "0");
    sesDugmesiniCiz();
    if (sesAcikMi()) {
      sesiAc();
      ZILLER.yeniSiparis();
    }
  });
  $("#tamekran-dugmesi").append(ikon("tamekran"));
  $("#tamekran-dugmesi").addEventListener("click", () => {
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen?.().catch(() => {});
  });
  $("#cikis-dugmesi").append(ikon("cikis"));
  $("#cikis-dugmesi").addEventListener("click", cikisYap);
  $("#stok-dugmesi").prepend(ikon("kitap"));
  $("#stok-dugmesi").addEventListener("click", stokAc);
}

function saatiGuncelle() {
  $("#saat").textContent = new Date(sunucuSimdi()).toLocaleTimeString("tr-TR");
}

function baslat() {
  ustCubuguHazirla();
  saatiGuncelle();
  setInterval(saatiGuncelle, 1000);
  setInterval(sayaclariGuncelle, 1000);
  api
    .al("/api/yapilandirma", { token: null })
    .then((y) => {
      $("#restoran-adi").textContent = y.restoran_adi;
      document.title = `Mutfak ekranı · ${y.restoran_adi}`;
    })
    .catch(() => {});
  if (token()) baslatmaGoster();
  else girisGoster();
}

baslat();
