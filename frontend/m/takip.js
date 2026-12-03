// "Siparişlerim" sekmesi: her kalemin mutfaktaki adımı canlı görünür.

import { $, h, ikon } from "/ortak/dom.js";
import { DURUM_ETIKETLERI, para, saat } from "/ortak/bicim.js";
import { durum } from "/m/durum.js";

const ADIMLAR = [
  ["alindi", "Alındı"],
  ["hazirlaniyor", "Hazırlanıyor"],
  ["hazir", "Hazır"],
  ["servis_edildi", "Servis"],
];

export function takipCiz(kok) {
  const siparisler = [...durum.siparisler].sort((a, b) => b.id - a.id);
  kok.append(
    h(
      "header",
      { sinif: "bolum-basligi" },
      h("h1", {}, "Siparişlerim"),
      h("p", {}, "Mutfaktaki her adım burada anında görünür."),
    ),
  );
  if (!siparisler.length) {
    kok.append(
      h(
        "div",
        { sinif: "bos-durum" },
        ikon("alev"),
        h("strong", {}, "Henüz sipariş yok"),
        h("span", {}, "Menüden seçtikleriniz burada canlı takip edilir."),
      ),
    );
    return;
  }
  kok.append(...siparisler.map(siparisKarti));
}

function tahminRozeti(siparis) {
  if (siparis.kalemler.every((k) => k.durum === "servis_edildi")) {
    return h("span", { sinif: "cip", veri: { durum: "hazir" } }, ikon("onay"), "Tamamlandı");
  }
  if (siparis.tahmini_hazirlik_dk == null) {
    return h("span", { sinif: "tahmin bekliyor" }, ikon("saat"), "Süre hesaplanıyor…");
  }
  return h(
    "span",
    { sinif: "tahmin", title: `Kuyrukta ${siparis.kuyruktaki_kalem ?? "?"} kalem var` },
    ikon("saat"),
    `≈ ${Math.ceil(siparis.tahmini_hazirlik_dk)} dk`,
  );
}

function siparisKarti(siparis) {
  return h(
    "article",
    { sinif: "kart siparis-kart" },
    h(
      "header",
      {},
      h(
        "div",
        {},
        h("h2", {}, `Sipariş #${siparis.id}`),
        h("small", { sinif: "cok-soluk" }, `${saat(siparis.olusturma)} · ${para(siparis.toplam_kurus)}`),
      ),
      tahminRozeti(siparis),
    ),
    siparis.kalemler.map(kalemTakibi),
  );
}

function kalemTakibi(kalem) {
  const sira = ADIMLAR.findIndex(([d]) => d === kalem.durum);
  const bitti = kalem.durum === "servis_edildi";
  return h(
    "div",
    { sinif: `kalem-takip${durum.vurgulanan.has(kalem.id) ? " vurgu" : ""}` },
    h(
      "div",
      { sinif: "kalem-takip-ust" },
      h(
        "div",
        {},
        h("strong", {}, `${kalem.adet}× ${kalem.urun_adi}`),
        kalem.secenekler.length ? h("small", {}, kalem.secenekler.map((s) => s.ad).join(" · ")) : null,
      ),
      h("span", { sinif: "cip", veri: { durum: kalem.durum } }, DURUM_ETIKETLERI[kalem.durum]),
    ),
    h(
      "ol",
      { sinif: "adimlar", "aria-label": `Durum: ${DURUM_ETIKETLERI[kalem.durum]}` },
      ADIMLAR.map(([, etiket], i) => {
        let sinif = "";
        if (i < sira || (bitti && i === sira)) sinif = "tamam";
        else if (i === sira) sinif = "simdi";
        return h("li", { sinif }, etiket);
      }),
    ),
  );
}

export function takipRozetiniGuncelle() {
  const bekleyen = durum.siparisler.flatMap((s) => s.kalemler).filter((k) => k.durum !== "servis_edildi").length;
  const rozet = $("#takip-rozeti");
  rozet.hidden = bekleyen === 0;
  rozet.textContent = String(bekleyen);
}
