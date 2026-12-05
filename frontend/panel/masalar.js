// Masa planı: masaları bölgelere göre gösterir; masaya tıklayınca açma/kapatma, QR,
// servis ve tahsilat işlemleri sağdan açılan panelde yapılır. Her şey canlı güncellenir.

import { api, hepsiniAl } from "/ortak/api.js";
import { h, ikon } from "/ortak/dom.js";
import { DURUM_ETIKETLERI, para, saat } from "/ortak/bicim.js";
import { cekmeceAc, dene, tost } from "/ortak/ui.js";
import { ZILLER } from "/ortak/ses.js";

const CANLI_OLAYLAR = new Set([
  "siparis_olustu",
  "kalem_guncellendi",
  "oturum_acildi",
  "oturum_kapandi",
  "hesap_guncellendi",
  "odeme_alindi",
]);

const durum = { kok: null, masalar: [], acik: null, zamanlayici: null, sureSayaci: null, kisi: 2 };

export const masalarGorunumu = {
  async ciz(kok) {
    durum.kok = kok;
    await yukle();
    durum.sureSayaci = setInterval(sureleriGuncelle, 30_000);
  },
  yenile: () => yukle().catch(() => {}),
  olay(olay) {
    if (olay.tur === "kalem_guncellendi" && olay.veri.kalem.durum === "hazir") {
      ZILLER.hazir();
      tost(`${olay.veri.kalem.urun_adi} hazır — servis edebilirsiniz`, { tur: "basari", baslik: olay.veri.kalem.masa_ad });
    } else if (olay.tur === "siparis_olustu") {
      tost(`Yeni sipariş #${olay.veri.siparis.id} mutfağa iletildi`, { baslik: olay.veri.siparis.masa_ad });
    }
    if (!CANLI_OLAYLAR.has(olay.tur)) return;
    clearTimeout(durum.zamanlayici);
    durum.zamanlayici = setTimeout(() => {
      yukle().catch(() => {});
      if (durum.acik && (olay.masa_id == null || olay.masa_id === durum.acik.masaId)) {
        detayiDoldur().catch(() => {});
      }
    }, 250);
  },
  kapat() {
    clearInterval(durum.sureSayaci);
    durum.acik?.pencere.kapat();
    durum.acik = null;
    durum.kok = null;
  },
};

async function yukle() {
  durum.masalar = await hepsiniAl("/api/masalar");
  ciz();
}

function ciz() {
  if (!durum.kok) return;
  const bolgeler = new Map();
  for (const masa of durum.masalar) {
    if (!bolgeler.has(masa.bolge)) bolgeler.set(masa.bolge, []);
    bolgeler.get(masa.bolge).push(masa);
  }
  const dolu = durum.masalar.filter((m) => m.oturum).length;
  durum.kok.replaceChildren(
    h(
      "div",
      { sinif: "arac-cubugu" },
      h(
        "div",
        { sinif: "lejant" },
        h("span", { sinif: "cip" }, `${dolu} / ${durum.masalar.length} masa dolu`),
        h("span", { sinif: "cip", veri: { durum: "hazirlaniyor" } }, "Mutfakta"),
        h("span", { sinif: "cip cip-nokta", veri: { durum: "hazir" } }, "Servis bekliyor"),
        h("span", { sinif: "cip", veri: { durum: "alindi" } }, "Ödendi, kapatılabilir"),
      ),
      h("button", { sinif: "btn btn-kucuk", type: "button", onclick: () => yukle() }, ikon("yenile"), "Yenile"),
    ),
    ...[...bolgeler].map(([bolge, masalar]) =>
      h(
        "section",
        { sinif: "bolge" },
        h("h2", {}, bolge, h("small", {}, `${masalar.filter((m) => m.oturum).length} dolu`)),
        h("div", { sinif: "masa-izgara" }, masalar.map(masaKarosu)),
      ),
    ),
  );
  sureleriGuncelle();
}

function masaKarosu(masa) {
  const o = masa.oturum;
  const d = o?.kalem_durumlari || {};
  const mutfakta = (d.alindi || 0) + (d.hazirlaniyor || 0);
  const hazir = d.hazir || 0;
  const odendi = o && o.toplam_kurus > 0 && o.kalan_kurus === 0;
  return h(
    "button",
    {
      sinif: `masa-karo ${o ? "acik" : "kapali"}${hazir ? " hazir-var" : ""}${odendi ? " odendi" : ""}`,
      type: "button",
      "aria-label": `${masa.ad}, ${o ? "açık" : "boş"}`,
      onclick: () => masaAyrintisiniAc(masa.id),
    },
    h("div", { sinif: "masa-ust" }, h("strong", {}, masa.ad), h("span", {}, ikon("kisiler"), String(o?.kisi_sayisi ?? masa.kapasite))),
    o ? h("div", { sinif: "masa-tutar" }, para(o.kalan_kurus)) : h("div", { sinif: "masa-bos" }, "Boş"),
    o
      ? h(
          "div",
          { sinif: "masa-rozetler" },
          mutfakta ? h("span", { sinif: "cip", veri: { durum: "hazirlaniyor" } }, `${mutfakta} mutfakta`) : null,
          hazir ? h("span", { sinif: "cip cip-nokta", veri: { durum: "hazir" } }, `${hazir} hazır`) : null,
          odendi ? h("span", { sinif: "cip", veri: { durum: "alindi" } }, ikon("onay"), "Ödendi") : null,
        )
      : null,
    o ? h("time", { sinif: "masa-sure", veri: { acilis: o.acilis } }) : null,
  );
}

function sureleriGuncelle() {
  durum.kok?.querySelectorAll(".masa-sure").forEach((el) => {
    const dk = Math.max(0, Math.round((Date.now() - Date.parse(el.dataset.acilis)) / 60000));
    el.textContent = dk < 60 ? `${dk} dk` : `${Math.floor(dk / 60)} sa ${dk % 60} dk`;
  });
}

/* ── Masa ayrıntısı ───────────────────────────────────────── */

async function masaAyrintisiniAc(masaId) {
  durum.acik?.pencere.kapat();
  const pencere = cekmeceAc({
    baslik: "",
    yan: true,
    icerik: h("div", { sinif: "iskelet", stil: { height: "240px" } }),
    kapaninca: () => {
      if (durum.acik?.pencere === pencere) durum.acik = null;
    },
  });
  durum.acik = { masaId, pencere };
  await detayiDoldur();
}

async function detayiDoldur() {
  const acik = durum.acik;
  if (!acik) return;
  const masa = await api.al(`/api/masalar/${acik.masaId}`);
  const bolumler = [durumBolumu(masa)];
  if (masa.oturum) {
    const [siparisler, hesap] = await Promise.all([
      api.al(`/api/siparisler?oturum_id=${masa.oturum.id}&boyut=100`),
      api.al(`/api/oturumlar/${masa.oturum.id}/hesap`),
    ]);
    bolumler.push(siparisBolumu(siparisler.ogeler), hesapBolumu(hesap));
  }
  bolumler.push(qrBolumu(masa));
  if (durum.acik !== acik) return;
  acik.pencere.basligiDegistir(masa.ad);
  acik.pencere.icerigiDegistir(h("div", {}, bolumler));
}

async function islemYap(dugme, is, basariMesaji) {
  const sonuc = await dene(dugme, is);
  if (sonuc === undefined) return;
  if (basariMesaji) tost(basariMesaji, { tur: "basari" });
  await Promise.all([yukle(), detayiDoldur()]).catch(() => {});
}

function durumBolumu(masa) {
  if (masa.oturum) {
    const kapat = h("button", { sinif: "btn btn-tehlike", type: "button" }, "Masayı kapat");
    kapat.addEventListener("click", () =>
      islemYap(kapat, () => api.gonder(`/api/masalar/${masa.id}/kapat`), `${masa.ad} kapatıldı`),
    );
    return h(
      "section",
      { sinif: "detay-bolum" },
      h("h3", {}, "Durum"),
      h(
        "div",
        { sinif: "detay-satir" },
        h(
          "div",
          {},
          h("span", { sinif: "cip", veri: { durum: "acik" } }, "Açık"),
          h("span", { sinif: "soluk", stil: { marginLeft: "10px" } }, `${masa.oturum.kisi_sayisi ?? "?"} kişi · ${saat(masa.oturum.acilis)}'ten beri`),
        ),
        kapat,
      ),
    );
  }
  const cikti = h("output", {}, String(durum.kisi));
  const degistir = (fark) => {
    durum.kisi = Math.min(20, Math.max(1, durum.kisi + fark));
    cikti.textContent = String(durum.kisi);
  };
  const ac = h("button", { sinif: "btn btn-ana", type: "button" }, ikon("oynat"), "Masayı aç");
  ac.addEventListener("click", () =>
    islemYap(ac, () => api.gonder(`/api/masalar/${masa.id}/oturum`, { kisi_sayisi: durum.kisi }), `${masa.ad} açıldı`),
  );
  return h(
    "section",
    { sinif: "detay-bolum" },
    h("h3", {}, "Masa boş"),
    h(
      "div",
      { sinif: "detay-satir" },
      h(
        "div",
        { sinif: "sayac", role: "group", "aria-label": "Kişi sayısı" },
        h("button", { type: "button", "aria-label": "Azalt", onclick: () => degistir(-1) }, ikon("eksi")),
        cikti,
        h("button", { type: "button", "aria-label": "Artır", onclick: () => degistir(1) }, ikon("arti")),
      ),
      ac,
    ),
    h("p", { sinif: "cok-soluk", stil: { marginTop: "10px", fontSize: "var(--boy-sm)" } }, "Kural: masa oturumunu yalnızca garson açar; başka roller 403 alır."),
  );
}

function siparisBolumu(siparisler) {
  const kalemler = siparisler.flatMap((s) => s.kalemler).sort((a, b) => a.id - b.id);
  return h(
    "section",
    { sinif: "detay-bolum" },
    h("h3", {}, `Siparişler (${kalemler.length} kalem)`),
    kalemler.length
      ? kalemler.map((k) => {
          const servis = h("button", { sinif: "btn btn-ana btn-kucuk", type: "button" }, "Servis et");
          servis.addEventListener("click", () =>
            islemYap(servis, () => api.yamala(`/api/kalemler/${k.id}/durum`, { durum: "servis_edildi" }), null),
          );
          return h(
            "div",
            { sinif: "kalem-satiri" },
            h("div", {}, h("strong", {}, `${k.adet}× ${k.urun_adi}`), k.secenekler.length ? h("small", {}, k.secenekler.map((s) => s.ad).join(" · ")) : null),
            h("span", { sinif: "cip", veri: { durum: k.durum } }, DURUM_ETIKETLERI[k.durum]),
            k.durum === "hazir" ? servis : h("span"),
          );
        })
      : h("p", { sinif: "cok-soluk" }, "Henüz sipariş yok. Müşteri QR kodla sipariş verebilir."),
  );
}

function odemeDugmesi(oturumId, metin, govde, sinif = "btn-ana") {
  const dugme = h("button", { sinif: `btn ${sinif} btn-kucuk`, type: "button" }, metin);
  dugme.addEventListener("click", () =>
    islemYap(dugme, () => api.gonder(`/api/oturumlar/${oturumId}/odemeler`, govde), "Ödeme alındı"),
  );
  return dugme;
}

function hesapBolumu(hesap) {
  const oturumId = hesap.oturum.id;
  let islemler;
  if (hesap.kalan_kurus <= 0) {
    islemler = h("span", { sinif: "cip", veri: { durum: "ok" } }, ikon("onay"), hesap.toplam_kurus ? "Hesap ödendi — masa kapatılabilir" : "Hesap boş");
  } else if (hesap.aktif_bolme) {
    islemler = h(
      "div",
      {},
      hesap.aktif_bolme.parcalar.map((p) =>
        h(
          "div",
          { sinif: "kalem-satiri" },
          h("strong", {}, `Kişi ${p.sira} · ${para(p.tutar_kurus)}`),
          p.odendi ? h("span", { sinif: "cip", veri: { durum: "ok" } }, "Ödendi") : odemeDugmesi(oturumId, "Nakit", { parca_id: p.id, yontem: "nakit" }, "btn-ikincil"),
          p.odendi ? h("span") : odemeDugmesi(oturumId, "Kart", { parca_id: p.id, yontem: "kart" }),
        ),
      ),
    );
  } else {
    islemler = h(
      "div",
      { sinif: "detay-satir", stil: { justifyContent: "flex-start" } },
      odemeDugmesi(oturumId, "Nakit tahsil et", { yontem: "nakit" }, "btn-ikincil"),
      odemeDugmesi(oturumId, "Kartla tahsil et", { yontem: "kart" }),
    );
  }
  return h(
    "section",
    { sinif: "detay-bolum" },
    h("h3", {}, hesap.aktif_bolme ? `Hesap · ${hesap.aktif_bolme.kisi_sayisi} parçaya bölündü` : "Hesap"),
    h(
      "div",
      { sinif: "detay-satir", stil: { marginBottom: "12px" } },
      h("div", {}, h("span", { sinif: "ust-baslik" }, "Kalan"), h("div", { sinif: "buyuk-tutar" }, para(hesap.kalan_kurus))),
      h("div", { sinif: "soluk", stil: { textAlign: "right" } }, `Toplam ${para(hesap.toplam_kurus)}`, h("br"), `Ödenen ${para(hesap.odenen_kurus)}`),
    ),
    islemler,
  );
}

// GENEL_ADRES localhost kalırsa QR'daki bağlantı telefonda açılmaz (telefon kendine bağlanır).
const YEREL_ADLAR = new Set(["localhost", "127.0.0.1", "[::1]"]);

function yalnizBuBilgisayardaMi(baglanti) {
  try {
    return YEREL_ADLAR.has(new URL(baglanti).hostname);
  } catch {
    return false;
  }
}

function qrBolumu(masa) {
  const goster = h("button", { sinif: "btn", type: "button" }, ikon("qr"), "QR kodunu göster");
  goster.addEventListener("click", async () => {
    const qr = await dene(goster, () => api.al(`/api/masalar/${masa.id}/qr`));
    if (!qr) return;
    cekmeceAc({
      baslik: `${qr.masa_ad} · QR kod`,
      icerik: h(
        "div",
        { sinif: "qr-buyuk" },
        h("img", { src: qr.qr_svg, alt: `${qr.masa_ad} için QR kod`, width: 360, height: 360 }),
        h("p", { sinif: "soluk" }, "Telefon kamerasıyla okutun; menü bu masaya bağlı olarak açılır."),
        h("code", {}, qr.baglanti),
        yalnizBuBilgisayardaMi(qr.baglanti)
          ? h(
              "p",
              { sinif: "qr-uyari", role: "note" },
              "Bu adres yalnızca bu bilgisayarda açılır; telefon okutamaz. Telefondan denemek için .env'de " +
                "GENEL_ADRES'i bilgisayarın ağ adresine (ör. http://192.168.1.20) çevirip docker compose up -d çalıştırın.",
            )
          : null,
      ),
    });
  });
  return h("section", { sinif: "detay-bolum" }, h("h3", {}, "Masa kartı"), goster);
}
