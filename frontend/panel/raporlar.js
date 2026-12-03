// Raporlar: saatlik sipariş yoğunluğu ve en çok satanlar (Redis önbellekli, X-Cache),
// gün sonu raporu (worker'da çalışan arka plan işi) ve bildirimler.

import { api, istek } from "/ortak/api.js";
import { h, ikon } from "/ortak/dom.js";
import { goreli, para, sayi } from "/ortak/bicim.js";
import { dene, hataGoster } from "/ortak/ui.js";

const SVG = "http://www.w3.org/2000/svg";
const durum = { kok: null, geriSayim: null, isTakibi: null, bildirimler: null };

function bugunIso() {
  const t = new Date();
  return `${t.getFullYear()}-${String(t.getMonth() + 1).padStart(2, "0")}-${String(t.getDate()).padStart(2, "0")}`;
}

function svgEl(ad, ozellikler) {
  const el = document.createElementNS(SVG, ad);
  Object.entries(ozellikler).forEach(([k, v]) => el.setAttribute(k, String(v)));
  return el;
}

function saatlikGrafik(saatlik) {
  const gen = 720;
  const yuk = 240;
  const alt = 26;
  const enCok = Math.max(1, ...saatlik.map((s) => s.siparis_sayisi));
  const genislik = gen / 24;
  const svg = svgEl("svg", { viewBox: `0 0 ${gen} ${yuk + alt}`, role: "img", "aria-label": "Saatlik sipariş sayısı" });
  saatlik.forEach((s, i) => {
    const boy = Math.max(3, (s.siparis_sayisi / enCok) * (yuk - 20));
    const cubuk = svgEl("rect", {
      x: i * genislik + 4,
      y: yuk - boy,
      width: genislik - 8,
      height: boy,
      rx: 5,
      class: s.siparis_sayisi ? "cubuk" : "cubuk bos",
    });
    const ipucu = svgEl("title", {});
    ipucu.textContent = `${s.etiket} · ${s.siparis_sayisi} sipariş · ${para(s.ciro_kurus)}`;
    cubuk.append(ipucu);
    svg.append(cubuk);
    if (s.siparis_sayisi) {
      const deger = svgEl("text", { x: i * genislik + genislik / 2, y: yuk - boy - 6, "text-anchor": "middle", class: "eksen" });
      deger.textContent = String(s.siparis_sayisi);
      svg.append(deger);
    }
    if (i % 3 === 0) {
      const etiket = svgEl("text", { x: i * genislik + genislik / 2, y: yuk + 18, "text-anchor": "middle", class: "eksen" });
      etiket.textContent = s.etiket;
      svg.append(etiket);
    }
  });
  return h("div", { sinif: "grafik" }, svg);
}

function cokSatanlar(liste) {
  if (!liste.length) return h("p", { sinif: "cok-soluk" }, "Bu gün için satış yok.");
  const enCok = liste[0].adet;
  return h(
    "div",
    {},
    liste.map((u) =>
      h(
        "div",
        { sinif: "cok-satan" },
        h("span", {}, u.ad),
        h("span", { sinif: "rakam" }, `${u.adet} adet`),
        h("div", { sinif: "cok-satan-cubuk" }, h("span", { stil: { transform: `scaleX(${u.adet / enCok})` } })),
      ),
    ),
  );
}

async function raporuYukle(alan, tarih) {
  clearInterval(durum.geriSayim);
  let yanit;
  try {
    yanit = await istek("GET", `/api/raporlar/satis?tarih=${tarih}`);
  } catch (hata) {
    hataGoster(hata, "Rapor alınamadı");
    return;
  }
  const rapor = yanit.veri;
  const xCache = yanit.basliklar.get("X-Cache") || "?";
  let kalan = Number(yanit.basliklar.get("X-Cache-Kalan-Sn") || 0);
  const sayac = h("span", { sinif: "cok-soluk rakam" });
  const sayaciGuncelle = () => {
    sayac.textContent = kalan > 0 ? `önbellek ${kalan} sn sonra yenilenir` : "önbellek süresi doldu";
  };
  sayaciGuncelle();
  durum.geriSayim = setInterval(() => {
    kalan = Math.max(0, kalan - 1);
    sayaciGuncelle();
  }, 1000);
  alan.replaceChildren(
    h(
      "div",
      { sinif: "rapor-izgara" },
      h(
        "section",
        { sinif: "kart rapor-kart" },
        h(
          "div",
          { sinif: "detay-satir", stil: { marginBottom: "10px" } },
          h("h2", { stil: { margin: 0 } }, "Saatlik sipariş yoğunluğu"),
          h("div", { sinif: "detay-satir" }, h("span", { sinif: "cip onbellek-rozeti", veri: { deger: xCache } }, `X-Cache: ${xCache}`), sayac),
        ),
        h(
          "div",
          { sinif: "ozet-sayilar" },
          h("div", {}, h("b", {}, sayi(rapor.ozet.siparis_sayisi)), h("span", { sinif: "soluk" }, "sipariş")),
          h("div", {}, h("b", {}, para(rapor.ozet.ciro_kurus)), h("span", { sinif: "soluk" }, "ciro")),
        ),
        saatlikGrafik(rapor.saatlik),
      ),
      h("section", { sinif: "kart rapor-kart" }, h("h2", {}, "En çok satanlar"), cokSatanlar(rapor.en_cok_satanlar)),
    ),
  );
}

function bildirimKarti(b) {
  const ikonAdi = b.tur === "gun_sonu_raporu" ? "fis" : "saat";
  return h("div", { sinif: "bildirim" }, ikon(ikonAdi), h("div", {}, h("strong", {}, b.baslik), h("small", {}, goreli(b.olusturma))));
}

async function bildirimleriYukle() {
  try {
    const liste = await api.al("/api/bildirimler?boyut=12");
    durum.bildirimler?.replaceChildren(...(liste.ogeler.length ? liste.ogeler.map(bildirimKarti) : [h("p", { sinif: "cok-soluk" }, "Henüz bildirim yok.")]));
  } catch {
    /* bildirimler isteğe bağlı */
  }
}

function gunSonuBolumu() {
  const durumAlani = h("div", { sinif: "soluk", "aria-live": "polite" }, "Rapor worker servisinde, Redis kuyruğu üzerinden hazırlanır.");
  const dugme = h("button", { sinif: "btn btn-ana", type: "button" }, ikon("fis"), "Gün sonu raporunu üret");
  dugme.addEventListener("click", async () => {
    const is_ = await dene(dugme, () => api.gonder("/api/raporlar/gun-sonu", {}), "Rapor başlatılamadı");
    if (!is_) return;
    clearInterval(durum.isTakibi);
    durumAlani.replaceChildren(h("span", { sinif: "cip", veri: { durum: "hazirlaniyor" } }, "kuyrukta"), ` İş: ${is_.is_id.slice(0, 8)}…`);
    durum.isTakibi = setInterval(async () => {
      try {
        const d = await api.al(`/api/isler/${is_.is_id}`);
        if (d.durum === "tamamlandi" && d.sonuc) {
          clearInterval(durum.isTakibi);
          const s = d.sonuc;
          durumAlani.replaceChildren(
            h("span", { sinif: "cip", veri: { durum: "ok" } }, ikon("onay"), "tamamlandı"),
            h("div", { sinif: "ozet-sayilar", stil: { marginTop: "12px" } },
              h("div", {}, h("b", {}, sayi(s.siparis_sayisi)), h("span", { sinif: "soluk" }, "sipariş")),
              h("div", {}, h("b", {}, para(s.toplam_ciro_kurus)), h("span", { sinif: "soluk" }, "toplam ciro")),
              h("div", {}, h("b", {}, para(s.tahsilat_kurus)), h("span", { sinif: "soluk" }, "tahsilat"))),
          );
          bildirimleriYukle();
        } else if (d.durum === "basarisiz") {
          clearInterval(durum.isTakibi);
          durumAlani.replaceChildren(h("span", { sinif: "cip", veri: { durum: "hata" } }, "başarısız"), ` ${d.hata || ""}`);
        } else {
          durumAlani.firstChild.textContent = d.durum === "kuyrukta" ? "kuyrukta (worker bekleniyor)" : d.durum;
        }
      } catch {
        /* bir sonraki denemede tekrar bakılır */
      }
    }, 1000);
  });
  return h("section", { sinif: "kart rapor-kart" }, h("h2", {}, "Gün sonu raporu"), durumAlani, h("div", { stil: { marginTop: "14px" } }, dugme));
}

export const raporlarGorunumu = {
  async ciz(kok) {
    durum.kok = kok;
    const tarih = h("input", { sinif: "girdi", type: "date", value: bugunIso(), stil: { width: "auto" }, "aria-label": "Rapor tarihi" });
    const alan = h("div", {}, h("div", { sinif: "iskelet", stil: { height: "320px" } }));
    const yenile = h("button", { sinif: "btn", type: "button" }, ikon("yenile"), "Raporu iste");
    yenile.addEventListener("click", () => raporuYukle(alan, tarih.value));
    tarih.addEventListener("change", () => raporuYukle(alan, tarih.value));
    durum.bildirimler = h("div", { sinif: "bildirim-listesi" });
    kok.append(
      h("div", { sinif: "arac-cubugu" }, h("div", { sinif: "detay-satir" }, tarih, yenile), h("span", { sinif: "cok-soluk" }, "Her istek X-Cache başlığıyla HIT ya da MISS döner")),
      alan,
      h("div", { sinif: "rapor-izgara", stil: { marginTop: "16px" } }, gunSonuBolumu(), h("section", { sinif: "kart rapor-kart" }, h("h2", {}, "Bildirimler"), durum.bildirimler)),
    );
    await Promise.all([raporuYukle(alan, tarih.value), bildirimleriYukle()]);
  },
  olay(olay) {
    if (olay.tur === "bildirim") bildirimleriYukle();
  },
  yenile: () => bildirimleriYukle(),
  kapat() {
    clearInterval(durum.geriSayim);
    clearInterval(durum.isTakibi);
    durum.kok = null;
    durum.bildirimler = null;
  },
};
