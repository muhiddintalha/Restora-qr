// Sistem: servis durumları (web, veritabanı, redis, worker), çalışan sürüm ve kuyruk.
// Sunumda "Redis kapanırsa ne olur?" sorusunu canlı göstermek için 4 saniyede bir yenilenir.

import { api } from "/ortak/api.js";
import { h, ikon } from "/ortak/dom.js";

const SERVISLER = [
  ["web", "Web (Gunicorn)", "sunucu"],
  ["veritabani", "PostgreSQL", "kitap"],
  ["redis", "Redis", "simsek"],
  ["worker", "Worker (RQ)", "sef"],
];

const durum = { zamanlayici: null, alan: null };

function servisKarti(anahtar, ad, ikonAdi, deger) {
  const tamam = deger === "ok";
  return h(
    "section",
    { sinif: "kart servis-kart" },
    h("span", { sinif: "ust-baslik" }, ikon(ikonAdi), ` ${ad}`),
    h("strong", {}, tamam ? "Çalışıyor" : "Erişilemiyor"),
    h("span", { sinif: "cip cip-nokta", veri: { durum: tamam ? "ok" : "hata" } }, tamam ? "ok" : "hata"),
  );
}

async function yukle() {
  if (!durum.alan) return;
  let veri;
  try {
    veri = await api.al("/api/sistem");
  } catch (hata) {
    durum.alan.replaceChildren(h("div", { sinif: "bos-durum" }, ikon("uyari"), h("strong", {}, `${hata.durum || ""} ${hata.message}`)));
    return;
  }
  const k = veri.kuyruk;
  durum.alan.replaceChildren(
    h("div", { sinif: "servis-izgara" }, SERVISLER.map(([a, ad, ik]) => servisKarti(a, ad, ik, veri.servisler[a]))),
    h(
      "div",
      { sinif: "rapor-izgara" },
      h(
        "section",
        { sinif: "kart rapor-kart" },
        h("h2", {}, "Çalışan sürüm"),
        h("p", { sinif: "mono", stil: { fontSize: "1.1rem", overflowWrap: "anywhere" } }, veri.surum),
        h("p", { sinif: "soluk", stil: { marginTop: "8px" } }, "main dalına birleştirilen her commit otomatik dağıtılır; bu alan yeni SHA'yı gösterir."),
        h("div", { sinif: "detay-satir", stil: { marginTop: "14px", justifyContent: "flex-start" } },
          h("a", { sinif: "btn btn-kucuk", href: "/saglik", target: "_blank", rel: "noopener" }, ikon("dis"), "/saglik"),
          h("a", { sinif: "btn btn-kucuk", href: "/api/docs", target: "_blank", rel: "noopener" }, ikon("dis"), "API belgesi")),
      ),
      h(
        "section",
        { sinif: "kart rapor-kart" },
        h("h2", {}, "Kuyruk"),
        k
          ? h(
              "div",
              { sinif: "ozet-sayilar" },
              h("div", {}, h("b", {}, String(k.bekleyen_is)), h("span", { sinif: "soluk" }, "bekleyen iş")),
              h("div", {}, h("b", {}, String(k.calisan_is)), h("span", { sinif: "soluk" }, "çalışan")),
              h("div", {}, h("b", {}, String(k.basarisiz_is)), h("span", { sinif: "soluk" }, "başarısız")),
              h("div", {}, h("b", {}, String(k.worker_sayisi)), h("span", { sinif: "soluk" }, "worker")),
            )
          : h("p", { sinif: "cok-soluk" }, "Kuyruk bilgisi alınamıyor (Redis kapalı olabilir)."),
        h("p", { sinif: "cok-soluk" }, `Önbellek ${veri.ayarlar.onbellek_sn} sn · giriş sınırı ${veri.ayarlar.giris_deneme_limiti} deneme / ${veri.ayarlar.giris_deneme_penceresi_sn} sn · mutfak kapasitesi ${veri.ayarlar.mutfak_kapasitesi}`),
      ),
    ),
  );
}

export const sistemGorunumu = {
  async ciz(kok) {
    durum.alan = h("div", {}, h("div", { sinif: "iskelet", stil: { height: "160px" } }));
    kok.append(durum.alan);
    await yukle();
    durum.zamanlayici = setInterval(yukle, 4000);
  },
  yenile: () => yukle(),
  kapat() {
    clearInterval(durum.zamanlayici);
    durum.alan = null;
  },
};
