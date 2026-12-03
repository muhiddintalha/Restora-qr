// Menü sekmesi: karşılama, kategori şeridi, ürün kartları, ürün ayrıntısı ve sepet.

import { api } from "/ortak/api.js";
import { $, $$, h, ikon } from "/ortak/dom.js";
import { para } from "/ortak/bicim.js";
import { cekmeceAc, dene, tost } from "/ortak/ui.js";
import { durum, sepetAdedi, sepetiKaydet, sepetToplami, yay } from "/m/durum.js";
import { basariGorunumu, urunGorseli } from "/m/parcalar.js";

const AZAMI_ADET = 50;
let kaydirmaGozlemcisi = null;

export function menuCiz(kok) {
  kok.append(
    karsilamaKarti(),
    kategoriSeridi(),
    ...durum.menu.kategoriler.filter((k) => k.urunler.length).map(menuBolumu),
  );
  kaydirmaTakibi(kok);
}

function karsilamaKarti() {
  const acik = Boolean(durum.oturum);
  return h(
    "section",
    { "aria-label": "Masa bilgisi" },
    h(
      "div",
      { sinif: "karsilama" },
      h("span", { sinif: "ust-baslik" }, `${durum.masa.bolge} · ${durum.menu.restoran_adi}`),
      h("h1", {}, durum.masa.ad),
      h(
        "p",
        {},
        acik
          ? "Hoş geldiniz! Siparişiniz doğrudan mutfağa gider; hazırlanışını buradan canlı izleyebilirsiniz."
          : "Menümüze göz atabilir, seçtiklerinizi sepete ekleyebilirsiniz.",
      ),
    ),
    acik
      ? null
      : h(
          "div",
          { sinif: "kapali-uyari", role: "status" },
          ikon("saat"),
          h(
            "div",
            {},
            h("strong", {}, "Masanız henüz açılmadı"),
            "Garsonunuz masayı açtığında sipariş verebilirsiniz; bu ekran kendiliğinden güncellenir.",
          ),
        ),
  );
}

function kategoriSeridi() {
  return h(
    "nav",
    { sinif: "kategori-seridi", "aria-label": "Kategoriler" },
    durum.menu.kategoriler
      .filter((k) => k.urunler.length)
      .map((k) =>
        h(
          "button",
          {
            type: "button",
            veri: { kategori: k.id },
            onclick: () => $(`#kategori-${k.id}`)?.scrollIntoView({ behavior: "smooth", block: "start" }),
          },
          k.ad,
        ),
      ),
  );
}

function kaydirmaTakibi(kok) {
  kaydirmaGozlemcisi?.disconnect();
  kaydirmaGozlemcisi = new IntersectionObserver(
    (girisler) => {
      const gorunen = girisler.filter((g) => g.isIntersecting).sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top)[0];
      if (!gorunen) return;
      const id = gorunen.target.dataset.kategori;
      $$(".kategori-seridi button", kok).forEach((b) => {
        const secili = b.dataset.kategori === id;
        b.setAttribute("aria-current", String(secili));
        if (secili) b.scrollIntoView({ block: "nearest", inline: "center", behavior: "smooth" });
      });
    },
    { rootMargin: "-140px 0px -55% 0px" },
  );
  $$(".menu-bolumu", kok).forEach((b) => kaydirmaGozlemcisi.observe(b));
}

function menuBolumu(kategori) {
  return h(
    "section",
    { sinif: "menu-bolumu", id: `kategori-${kategori.id}`, veri: { kategori: kategori.id } },
    h("h2", {}, kategori.ad, h("small", {}, `${kategori.urunler.length} lezzet`)),
    h("div", { sinif: "urun-listesi" }, kategori.urunler.map((u) => urunKarti(durum.urunler.get(u.id) || u))),
  );
}

export function urunKarti(urun) {
  return h(
    "button",
    {
      sinif: `urun-kart${urun.tukendi ? " tukendi" : ""}`,
      type: "button",
      veri: { urun: urun.id },
      "aria-label": `${urun.ad}, ${para(urun.fiyat_kurus)}${urun.tukendi ? ", tükendi" : ""}`,
      onclick: () => {
        const guncel = durum.urunler.get(urun.id) || urun;
        if (guncel.tukendi) tost(`${guncel.ad} şu an tükendi`, { tur: "bilgi", sure: 2400 });
        else urunDetayiAc(guncel);
      },
    },
    h(
      "div",
      {},
      h("h3", {}, urun.ad),
      urun.aciklama ? h("p", {}, urun.aciklama) : null,
      h("span", { sinif: "fiyat" }, para(urun.fiyat_kurus)),
    ),
    h(
      "div",
      { sinif: "urun-gorsel" },
      urunGorseli(urun),
      urun.tukendi ? h("span", { sinif: "damga" }, "TÜKENDİ") : h("span", { sinif: "ekle-isareti" }, ikon("arti")),
    ),
  );
}

/** Canlı akıştan gelen ürün değişikliğini (ör. tükendi) kartta anında gösterir. */
export function urunKartiniYenile(urun) {
  const kart = $(`.urun-kart[data-urun="${urun.id}"]`);
  if (kart) kart.replaceWith(urunKarti(urun));
}

function secenekGruplari(urun) {
  const gruplar = new Map();
  for (const secenek of urun.secenekler) {
    if (!gruplar.has(secenek.grup)) gruplar.set(secenek.grup, { ad: secenek.grup, tek: secenek.tek_secim, secenekler: [] });
    gruplar.get(secenek.grup).secenekler.push(secenek);
  }
  return [...gruplar.values()];
}

function urunDetayiAc(urun) {
  let adet = 1;
  const gruplar = secenekGruplari(urun);
  const secimler = new Map(gruplar.filter((g) => g.tek).map((g) => [g.ad, new Set([g.secenekler[0].id])]));
  const secilenIdler = () => [...secimler.values()].flatMap((s) => [...s]).sort((a, b) => a - b);
  const birimFiyat = () =>
    urun.fiyat_kurus +
    secilenIdler().reduce((t, id) => t + (urun.secenekler.find((s) => s.id === id)?.ek_fiyat_kurus || 0), 0);

  const adetCiktisi = h("output", { "aria-live": "polite" }, "1");
  const ekleDugmesi = h("button", { sinif: "btn btn-ana btn-buyuk", type: "button" });
  const notAlani = h("textarea", {
    sinif: "girdi",
    maxlength: 200,
    rows: 2,
    placeholder: "Ör. soğansız, az pişmiş…",
  });
  const guncelle = () => {
    adetCiktisi.textContent = String(adet);
    ekleDugmesi.replaceChildren(ikon("canta"), `Sepete ekle · ${para(birimFiyat() * adet)}`);
  };

  const grupElemanlari = gruplar.map((grup, sira) =>
    h(
      "div",
      { sinif: "secenek-grubu", role: grup.tek ? "radiogroup" : "group", "aria-label": grup.ad },
      h("header", {}, h("h4", {}, grup.ad), h("span", { sinif: "cip" }, grup.tek ? "Birini seçin" : "İsteğe bağlı")),
      grup.secenekler.map((secenek, i) =>
        h(
          "label",
          { sinif: "secenek-satiri" },
          h("input", {
            type: grup.tek ? "radio" : "checkbox",
            name: `grup-${urun.id}-${sira}`,
            checked: grup.tek && i === 0,
            onchange: (olay) => {
              if (grup.tek) secimler.set(grup.ad, new Set([secenek.id]));
              else {
                const kume = new Set(secimler.get(grup.ad) || []);
                if (olay.target.checked) kume.add(secenek.id);
                else kume.delete(secenek.id);
                secimler.set(grup.ad, kume);
              }
              guncelle();
            },
          }),
          h("span", {}, secenek.ad),
          h("span", { sinif: "ek-fiyat" }, secenek.ek_fiyat_kurus ? `+${para(secenek.ek_fiyat_kurus)}` : ""),
        ),
      ),
    ),
  );

  const sayac = h(
    "div",
    { sinif: "sayac", role: "group", "aria-label": "Adet" },
    h("button", { type: "button", "aria-label": "Azalt", onclick: () => { adet = Math.max(1, adet - 1); guncelle(); } }, ikon("eksi")),
    adetCiktisi,
    h("button", { type: "button", "aria-label": "Artır", onclick: () => { adet = Math.min(AZAMI_ADET, adet + 1); guncelle(); } }, ikon("arti")),
  );

  const pencere = cekmeceAc({
    baslik: urun.ad,
    icerik: h(
      "div",
      { sinif: "urun-detay" },
      h("div", { sinif: "urun-detay-gorsel" }, urunGorseli(urun)),
      urun.aciklama ? h("p", {}, urun.aciklama) : null,
      h("span", { sinif: "fiyat" }, para(urun.fiyat_kurus)),
      grupElemanlari,
      h("label", { sinif: "alan", stil: { marginTop: "20px" } }, h("span", {}, "Mutfağa not (isteğe bağlı)"), notAlani),
      h("div", { sinif: "detay-alt" }, sayac, ekleDugmesi),
    ),
  });

  ekleDugmesi.addEventListener("click", () => {
    const idler = secilenIdler();
    const notu = notAlani.value.trim() || null;
    const anahtar = `${urun.id}|${idler.join(",")}|${notu || ""}`;
    const mevcut = durum.sepet.find((k) => k.anahtar === anahtar);
    durum.sepet = mevcut
      ? durum.sepet.map((k) => (k.anahtar === anahtar ? { ...k, adet: Math.min(AZAMI_ADET, k.adet + adet) } : k))
      : [
          ...durum.sepet,
          {
            anahtar,
            urun_id: urun.id,
            ad: urun.ad,
            adet,
            secenek_idleri: idler,
            secenek_adlari: idler.map((id) => urun.secenekler.find((s) => s.id === id)?.ad).filter(Boolean),
            birim_kurus: birimFiyat(),
            notu,
          },
        ];
    sepetiKaydet();
    pencere.kapat();
    tost(`${urun.ad} sepete eklendi`, { tur: "basari", sure: 1800 });
    zipla();
  });
  guncelle();
}

/* ── Sepet ────────────────────────────────────────────────── */

export function sepetCubugunuCiz() {
  const cubuk = $("#sepet-cubugu");
  const adet = sepetAdedi();
  cubuk.hidden = adet === 0 || durum.sekme !== "menu";
  if (cubuk.hidden) return;
  cubuk.replaceChildren(
    h(
      "button",
      { type: "button", onclick: sepetiAc },
      h("span", {}, h("span", { sinif: "adet-rozeti" }, String(adet)), "Sepeti gör"),
      h("span", { sinif: "fiyat" }, para(sepetToplami())),
    ),
  );
}

function zipla() {
  const cubuk = $("#sepet-cubugu");
  cubuk.classList.remove("zipla");
  void cubuk.offsetWidth; // animasyonu yeniden başlatmak için
  cubuk.classList.add("zipla");
}

function adetiDegistir(anahtar, fark) {
  durum.sepet = durum.sepet
    .map((k) => (k.anahtar === anahtar ? { ...k, adet: Math.min(AZAMI_ADET, k.adet + fark) } : k))
    .filter((k) => k.adet > 0);
  sepetiKaydet();
}

function sepetiAc() {
  const liste = h("div");
  const toplam = h("span", { sinif: "fiyat" });
  const notAlani = h("textarea", { sinif: "girdi", maxlength: 200, rows: 2, placeholder: "Siparişin tamamı için not" });
  const gonderDugmesi = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "button" }, ikon("alev"), "Siparişi mutfağa gönder");

  const satir = (k) =>
    h(
      "div",
      { sinif: "sepet-satiri" },
      h(
        "div",
        {},
        h("strong", {}, k.ad),
        k.secenek_adlari.length ? h("small", {}, k.secenek_adlari.join(" · ")) : null,
        k.notu ? h("small", { stil: { display: "block" } }, `Not: ${k.notu}`) : null,
        h("small", { sinif: "fiyat", stil: { display: "block", color: "var(--murekkep)" } }, para(k.birim_kurus * k.adet)),
      ),
      h(
        "div",
        { sinif: "sayac" },
        h("button", { type: "button", "aria-label": `${k.ad} azalt`, onclick: () => { adetiDegistir(k.anahtar, -1); ciz(); } }, ikon(k.adet === 1 ? "cop" : "eksi")),
        h("output", {}, String(k.adet)),
        h("button", { type: "button", "aria-label": `${k.ad} artır`, onclick: () => { adetiDegistir(k.anahtar, 1); ciz(); } }, ikon("arti")),
      ),
    );

  function ciz() {
    if (!durum.sepet.length) {
      pencere.kapat();
      return;
    }
    liste.replaceChildren(...durum.sepet.map(satir));
    toplam.textContent = para(sepetToplami());
  }

  const pencere = cekmeceAc({
    baslik: "Sepetiniz",
    icerik: h(
      "div",
      {},
      liste,
      h("label", { sinif: "alan", stil: { marginTop: "16px" } }, h("span", {}, "Sipariş notu (isteğe bağlı)"), notAlani),
      h("div", { sinif: "toplam-satiri" }, h("span", {}, "Toplam"), toplam),
      durum.oturum
        ? null
        : h("p", { sinif: "kapali-uyari", stil: { marginBottom: "14px" } }, ikon("saat"), h("span", {}, "Masanız henüz açılmadı; garson masayı açınca gönderebilirsiniz.")),
      gonderDugmesi,
    ),
  });

  gonderDugmesi.addEventListener("click", async () => {
    const govde = {
      kalemler: durum.sepet.map((k) => ({
        urun_id: k.urun_id,
        adet: k.adet,
        secenek_idleri: k.secenek_idleri,
        notu: k.notu,
      })),
      notu: notAlani.value.trim() || null,
    };
    const siparis = await dene(gonderDugmesi, () => api.gonder("/api/siparisler", govde), "Sipariş gönderilemedi");
    if (!siparis) return;
    durum.sepet = [];
    sepetiKaydet();
    yay("siparis", siparis);
    pencere.icerigiDegistir(
      basariGorunumu(
        "Siparişiniz mutfakta!",
        `#${siparis.id} numaralı siparişiniz alındı. Hazırlanışını “Siparişlerim” sekmesinden canlı izleyebilirsiniz.`,
        "Siparişimi izle",
        () => {
          pencere.kapat();
          yay("sekme", "takip");
        },
      ),
    );
  });
  ciz();
}
