// "Hesap" sekmesi: toplam/ödenen/kalan, hesabı bölme (eşit ya da kalem bazında) ve ödeme.
// Ödeme bir simülasyondur; kart bilgisi istenmez.

import { api } from "/ortak/api.js";
import { h, ikon } from "/ortak/dom.js";
import { para, saat } from "/ortak/bicim.js";
import { cekmeceAc, dene } from "/ortak/ui.js";
import { durum, yay } from "/m/durum.js";
import { basariGorunumu } from "/m/parcalar.js";

// Sekme yeniden çizilse de kullanıcının seçimleri korunur
const secim = { yontem: "tamami", kisi: 2, kalemKisi: 2, atamalar: new Map() };

/** Sunucudaki kuralın aynısı: herkes aşağı yuvarlanmış payı öder, kuruş farkı son kişiye eklenir. */
export function esitBol(toplam, kisi) {
  const taban = Math.floor(toplam / kisi);
  return [...Array(kisi - 1).fill(taban), toplam - taban * (kisi - 1)];
}

export async function hesabiYenile() {
  if (!durum.oturum) {
    durum.hesap = null;
  } else {
    durum.hesap = await api.al(`/api/oturumlar/${durum.oturum.id}/hesap`);
  }
  yay("hesap");
}

export function hesapCiz(kok) {
  kok.append(
    h(
      "header",
      { sinif: "bolum-basligi" },
      h("h1", {}, "Hesap"),
      h("p", {}, "Tek seferde, eşit ya da kalem bazında bölerek ödeyebilirsiniz."),
    ),
  );
  const hesap = durum.hesap;
  if (!durum.oturum || !hesap) {
    kok.append(bosDurum("fis", "Masanız açık değil", "Garsonunuz masayı açınca hesabınız burada görünür."));
    return;
  }
  if (hesap.toplam_kurus === 0) {
    kok.append(bosDurum("fis", "Hesabınız henüz boş", "Sipariş verdiğinizde tutarlar burada birikir."));
    return;
  }
  kok.append(ozetKarti(hesap));
  if (hesap.kalan_kurus <= 0) kok.append(odendiKarti());
  else if (hesap.aktif_bolme) kok.append(parcalarBolumu(hesap));
  else kok.append(odemeSecenekleri(hesap));
  kok.append(kalemlerBolumu(hesap));
  if (hesap.odemeler.length) kok.append(odemelerBolumu(hesap));
}

function bosDurum(ikonAdi, baslik, metin) {
  return h("div", { sinif: "bos-durum" }, ikon(ikonAdi), h("strong", {}, baslik), h("span", {}, metin));
}

function ozetKarti(hesap) {
  const oran = hesap.toplam_kurus ? hesap.odenen_kurus / hesap.toplam_kurus : 0;
  return h(
    "section",
    { sinif: "kart hesap-ozet", "aria-label": "Hesap özeti" },
    h("span", { sinif: "ust-baslik" }, "Kalan tutar"),
    h("div", { sinif: "kalan" }, para(hesap.kalan_kurus)),
    h("div", { sinif: "ilerleme", "aria-hidden": "true" }, h("span", { stil: { transform: `scaleX(${oran})` } })),
    h(
      "div",
      { sinif: "hesap-satirlari" },
      h("span", {}, "Toplam"),
      h("b", {}, para(hesap.toplam_kurus)),
      h("span", {}, "Ödenen"),
      h("b", {}, para(hesap.odenen_kurus)),
    ),
  );
}

function odendiKarti() {
  return h(
    "section",
    { sinif: "hesap-bolumu" },
    basariGorunumu("Hesap ödendi", "Teşekkür ederiz! Garsonunuz masanızı kapatacak. Afiyet olsun."),
  );
}

function odemeSecenekleri(hesap) {
  const kalemAcik = hesap.odenen_kurus === 0;
  if (!kalemAcik && secim.yontem === "kalem") secim.yontem = "esit";
  const bolum = h("section", { sinif: "hesap-bolumu" }, h("h2", {}, "Nasıl ödemek istersiniz?"));
  const icerik = h("div");
  const yontemler = [
    ["tamami", "Tamamı"],
    ["esit", "Eşit böl"],
    ["kalem", "Kalem bazında"],
  ];
  const segment = h(
    "div",
    { sinif: "segment yontem-secimi", role: "group", "aria-label": "Ödeme yöntemi" },
    yontemler.map(([anahtar, etiket]) =>
      h(
        "button",
        {
          type: "button",
          "aria-pressed": String(secim.yontem === anahtar),
          disabled: anahtar === "kalem" && !kalemAcik,
          onclick: () => {
            secim.yontem = anahtar;
            yay("hesap");
          },
        },
        etiket,
      ),
    ),
  );
  if (secim.yontem === "tamami") icerik.append(tamaminiOde(hesap));
  else if (secim.yontem === "esit") icerik.append(esitBolme(hesap));
  else icerik.append(kalemBolme(hesap));
  if (!kalemAcik) {
    icerik.append(h("p", { sinif: "not-metni" }, "Ödeme başladığı için kalan tutar yalnızca eşit bölünebilir."));
  }
  bolum.append(segment, icerik);
  return bolum;
}

function tamaminiOde(hesap) {
  return h(
    "button",
    {
      sinif: "btn btn-ana btn-buyuk btn-tam",
      type: "button",
      onclick: () => odemeAc({ tutar: hesap.kalan_kurus, parcaId: null, etiket: "Hesabın tamamı" }),
    },
    ikon("kart"),
    `Kalanı öde · ${para(hesap.kalan_kurus)}`,
  );
}

function kisiSayaci(deger, en, enFazla, degisti) {
  return h(
    "div",
    { sinif: "sayac", role: "group", "aria-label": "Kişi sayısı" },
    h("button", { type: "button", "aria-label": "Azalt", onclick: () => degisti(Math.max(en, deger - 1)) }, ikon("eksi")),
    h("output", {}, String(deger)),
    h("button", { type: "button", "aria-label": "Artır", onclick: () => degisti(Math.min(enFazla, deger + 1)) }, ikon("arti")),
  );
}

function onizlemeSatiri(sira, tutar, ek = null) {
  return h(
    "div",
    { sinif: "parca-kart" },
    h("span", { sinif: "kisi" }, String(sira)),
    h("div", {}, h("strong", {}, `Kişi ${sira}`), ek ? h("small", {}, ek) : null),
    h("span", { sinif: "fiyat" }, para(tutar)),
  );
}

function esitBolme(hesap) {
  if (!secim.kisiAyarlandi) {
    secim.kisi = Math.max(2, durum.oturum?.kisi_sayisi || 2);
    secim.kisiAyarlandi = true;
  }
  const parcalar = esitBol(hesap.kalan_kurus, secim.kisi);
  const farkVar = parcalar[parcalar.length - 1] !== parcalar[0];
  const bolDugmesi = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "button" }, ikon("bol"), `Hesabı ${secim.kisi} kişiye böl`);
  bolDugmesi.addEventListener("click", async () => {
    const yeni = await dene(bolDugmesi, () =>
      api.gonder(`/api/oturumlar/${durum.oturum.id}/hesap/bol`, { yontem: "esit", kisi_sayisi: secim.kisi }),
    );
    if (yeni) {
      durum.hesap = yeni;
      yay("hesap");
    }
  });
  return h(
    "div",
    {},
    h(
      "div",
      { stil: { display: "flex", alignItems: "center", justifyContent: "space-between" } },
      h("strong", {}, "Kaç kişi?"),
      kisiSayaci(secim.kisi, 2, 20, (n) => {
        secim.kisi = n;
        yay("hesap");
      }),
    ),
    h(
      "div",
      { sinif: "bolme-onizleme" },
      parcalar.map((tutar, i) =>
        onizlemeSatiri(i + 1, tutar, farkVar && i === parcalar.length - 1 ? "kuruş farkı bu kişiye eklendi" : null),
      ),
    ),
    bolDugmesi,
  );
}

function kalemBolme(hesap) {
  const kisi = secim.kalemKisi;
  const kimin = (kalemId) => Math.min(secim.atamalar.get(kalemId) || kisi, kisi);
  const toplamlar = Array(kisi).fill(0);
  hesap.kalemler.forEach((k) => {
    toplamlar[kimin(k.id) - 1] += k.tutar_kurus;
  });
  const bolDugmesi = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "button" }, ikon("bol"), "Kalemlere göre böl");
  bolDugmesi.addEventListener("click", async () => {
    const parcalar = Array.from({ length: kisi }, (_, i) => ({
      kalemler: hesap.kalemler.filter((k) => kimin(k.id) === i + 1).map((k) => ({ kalem_id: k.id })),
    }));
    const yeni = await dene(bolDugmesi, () =>
      api.gonder(`/api/oturumlar/${durum.oturum.id}/hesap/bol`, { yontem: "kalem", parcalar }),
    );
    if (yeni) {
      durum.hesap = yeni;
      yay("hesap");
    }
  });
  return h(
    "div",
    {},
    h(
      "div",
      { stil: { display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "8px" } },
      h("strong", {}, "Kaç kişi?"),
      kisiSayaci(kisi, 2, 6, (n) => {
        secim.kalemKisi = n;
        yay("hesap");
      }),
    ),
    hesap.kalemler.map((k) =>
      h(
        "div",
        { sinif: "kalem-atama" },
        h("div", {}, h("strong", {}, `${k.adet}× ${k.urun_adi}`), h("small", { sinif: "soluk", stil: { display: "block" } }, para(k.tutar_kurus))),
        h(
          "div",
          { sinif: "kisi-secici", role: "group", "aria-label": `${k.urun_adi} kimin?` },
          Array.from({ length: kisi }, (_, i) =>
            h(
              "button",
              {
                type: "button",
                "aria-pressed": String(kimin(k.id) === i + 1),
                "aria-label": `Kişi ${i + 1}`,
                onclick: () => {
                  secim.atamalar.set(k.id, i + 1);
                  yay("hesap");
                },
              },
              String(i + 1),
            ),
          ),
        ),
      ),
    ),
    h("div", { sinif: "bolme-onizleme" }, toplamlar.map((t, i) => onizlemeSatiri(i + 1, t))),
    h("p", { sinif: "not-metni" }, `Seçilmeyen kalemler son kişiye (Kişi ${kisi}) eklenir; parçaların toplamı hesaba eşittir.`),
    bolDugmesi,
  );
}

function parcalarBolumu(hesap) {
  const bolme = hesap.aktif_bolme;
  const sonParca = bolme.parcalar[bolme.parcalar.length - 1];
  const farkVar = bolme.yontem === "esit" && sonParca.tutar_kurus !== bolme.parcalar[0].tutar_kurus;
  const iptal = h("button", { sinif: "btn btn-hayalet btn-kucuk", type: "button" }, "Bölmeyi iptal et");
  iptal.addEventListener("click", async () => {
    const yeni = await dene(iptal, () => api.sil(`/api/oturumlar/${durum.oturum.id}/hesap/bolme`));
    if (yeni) {
      durum.hesap = yeni;
      yay("hesap");
    }
  });
  return h(
    "section",
    { sinif: "hesap-bolumu" },
    h(
      "div",
      { stil: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "12px" } },
      h("h2", { stil: { margin: 0 } }, bolme.yontem === "esit" ? `${bolme.kisi_sayisi} kişiye eşit` : "Kalem bazında"),
      iptal,
    ),
    h(
      "div",
      { sinif: "bolme-onizleme" },
      bolme.parcalar.map((p) => {
        const kalemAdlari = (p.kalemler || [])
          .map((a) => hesap.kalemler.find((k) => k.id === a.kalem_id)?.urun_adi)
          .filter(Boolean)
          .join(", ");
        const ek = kalemAdlari || (farkVar && p.id === sonParca.id ? "kuruş farkı dahil" : null);
        return h(
          "div",
          { sinif: `parca-kart${p.odendi ? " odendi" : ""}` },
          h("span", { sinif: "kisi" }, p.odendi ? ikon("onay") : String(p.sira)),
          h("div", {}, h("strong", {}, `Kişi ${p.sira}`), ek ? h("small", {}, ek) : null, h("span", { sinif: "fiyat" }, para(p.tutar_kurus))),
          p.odendi
            ? h("span", { sinif: "cip", veri: { durum: "hazir" } }, "Ödendi")
            : h(
                "button",
                {
                  sinif: "btn btn-ana btn-kucuk",
                  type: "button",
                  onclick: () => odemeAc({ tutar: p.tutar_kurus, parcaId: p.id, etiket: `Kişi ${p.sira}` }),
                },
                "Öde",
              ),
        );
      }),
    ),
  );
}

function kalemlerBolumu(hesap) {
  return h(
    "section",
    { sinif: "hesap-bolumu" },
    h("h2", {}, "Adisyon"),
    h(
      "div",
      { sinif: "kart", stil: { padding: "4px 16px" } },
      hesap.kalemler.map((k) =>
        h(
          "div",
          { sinif: "sepet-satiri" },
          h("div", {}, h("strong", {}, `${k.adet}× ${k.urun_adi}`), k.secenekler.length ? h("small", {}, k.secenekler.map((s) => s.ad).join(" · ")) : null),
          h("span", { sinif: "fiyat" }, para(k.tutar_kurus)),
        ),
      ),
    ),
  );
}

function odemelerBolumu(hesap) {
  return h(
    "section",
    { sinif: "hesap-bolumu" },
    h("h2", {}, "Ödemeler"),
    hesap.odemeler.map((o) =>
      h(
        "div",
        { sinif: "sepet-satiri" },
        h("div", {}, h("strong", {}, o.yontem === "kart" ? "Kart" : "Nakit"), h("small", {}, saat(o.olusturma))),
        h("span", { sinif: "fiyat" }, para(o.tutar_kurus)),
      ),
    ),
  );
}

function odemeAc({ tutar, parcaId, etiket }) {
  const yontemSecici = (deger, ikonAdi, metin) =>
    h("label", {}, h("input", { type: "radio", name: "odeme-yontemi", value: deger, checked: deger === "kart" }), ikon(ikonAdi), metin);
  const yontemler = h("div", { sinif: "odeme-yontemleri", role: "radiogroup", "aria-label": "Ödeme yöntemi" }, yontemSecici("kart", "kart", "Kart"), yontemSecici("nakit", "nakit", "Nakit"));
  const ode = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "button", stil: { marginTop: "18px" } }, "Ödemeyi tamamla");
  const pencere = cekmeceAc({
    baslik: etiket,
    icerik: h(
      "div",
      {},
      h("div", { sinif: "odeme-tutari" }, para(tutar)),
      yontemler,
      h("p", { sinif: "not-metni", stil: { textAlign: "center" } }, "Bu bir ödeme simülasyonudur; kart bilgisi istenmez."),
      ode,
    ),
  });
  ode.addEventListener("click", async () => {
    const yontem = yontemler.querySelector("input:checked")?.value || "kart";
    const govde = parcaId ? { parca_id: parcaId, yontem } : { yontem };
    const odeme = await dene(ode, () => api.gonder(`/api/oturumlar/${durum.oturum.id}/odemeler`, govde), "Ödeme alınamadı");
    if (!odeme) return;
    pencere.icerigiDegistir(basariGorunumu("Ödeme alındı", `${para(odeme.tutar_kurus)} ${yontem === "kart" ? "kartla" : "nakit"} ödendi.`, "Tamam", () => pencere.kapat()));
    await hesabiYenile().catch(() => {});
  });
}
