// Personel paneli: giriş, rol bazlı gezinme, canlı akış ve görünümler.
// Token sekme başına saklanır (sessionStorage): aynı tarayıcıda bir sekme garson,
// diğeri yönetici olarak açık kalabilir.

import { api, tokenKaynagi, yetkisizOlunca } from "/ortak/api.js";
import { BAGLANTI_ETIKETLERI, canliAkisBaslat, saatiEsitle, sunucuSimdi } from "/ortak/akis.js";
import { $, $$, h, ikon } from "/ortak/dom.js";
import { hataGoster, yukleniyor } from "/ortak/ui.js";
import { sesiAc } from "/ortak/ses.js";
import { masalarGorunumu } from "/panel/masalar.js";
import { kurallarGorunumu } from "/panel/kurallar.js";
import { raporlarGorunumu } from "/panel/raporlar.js";
import { sistemGorunumu } from "/panel/sistem.js";

const TOKEN_ANAHTARI = "kekik.panel.token";
const KULLANICI_ANAHTARI = "kekik.panel.kullanici";
const ROL_ETIKETI = { yonetici: "Yönetici", garson: "Garson", mutfak: "Mutfak" };

const GORUNUMLER = {
  masalar: { baslik: "Masalar", ust: "Salon planı", ikon: "masalar", roller: ["garson", "yonetici"], modul: masalarGorunumu },
  raporlar: { baslik: "Raporlar", ust: "Satış ve arka plan işleri", ikon: "grafik", roller: ["yonetici"], modul: raporlarGorunumu },
  kurallar: { baslik: "Kural Laboratuvarı", ust: "İş kuralları ve durum kodları", ikon: "lab", roller: ["yonetici"], modul: kurallarGorunumu },
  sistem: { baslik: "Sistem", ust: "Servisler ve sürüm", ikon: "sunucu", roller: ["yonetici"], modul: sistemGorunumu },
};

const durum = { kullanici: null, aktif: null, akis: null };
const token = () => sessionStorage.getItem(TOKEN_ANAHTARI);
tokenKaynagi(token);
yetkisizOlunca(() => cikisYap("Oturumun süresi doldu; yeniden giriş yapın."));

/* ── Giriş ────────────────────────────────────────────────── */

function girisGoster(mesaj = "") {
  $("#uygulama").hidden = true;
  const kutu = $("#giris");
  kutu.hidden = false;
  const hataEl = h("p", { sinif: "giris-hata", role: "alert" }, mesaj);
  const kullanici = h("input", { sinif: "girdi", name: "kullanici_adi", autocomplete: "username", required: true, value: "garson" });
  const parola = h("input", { sinif: "girdi", name: "parola", type: "password", autocomplete: "current-password", required: true });
  const dugme = h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "submit" }, "Giriş yap");
  const hizliSecim = h(
    "div",
    { sinif: "segment", role: "group", "aria-label": "Hesap" },
    ["garson", "yonetici"].map((ad) =>
      h(
        "button",
        {
          type: "button",
          "aria-pressed": String(ad === "garson"),
          onclick: (olay) => {
            kullanici.value = ad;
            $$("button", hizliSecim).forEach((b) => b.setAttribute("aria-pressed", String(b === olay.currentTarget)));
            parola.focus();
          },
        },
        ROL_ETIKETI[ad],
      ),
    ),
  );
  const form = h(
    "form",
    {
      sinif: "kart giris-kart",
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
          if (yanit.kullanici.rol === "mutfak") {
            hataEl.textContent = "Mutfak hesabı mutfak ekranını kullanır: /mutfak";
            return;
          }
          sessionStorage.setItem(TOKEN_ANAHTARI, yanit.token);
          sessionStorage.setItem(KULLANICI_ANAHTARI, JSON.stringify(yanit.kullanici));
          baslat();
        } catch (hata) {
          hataEl.textContent = `${hata.durum ? `${hata.durum} · ` : ""}${hata.message}`;
        } finally {
          yukleniyor(dugme, false);
        }
      },
    },
    h("img", { src: "/ortak/logo.svg", alt: "", width: 56, height: 56 }),
    h("div", {}, h("span", { sinif: "ust-baslik" }, "Kekik Lokanta"), h("h1", {}, "Personel girişi")),
    h("p", { sinif: "soluk" }, "Garson masaları açar, servis eder ve hesabı kapatır. Yönetici ayrıca rapor, sistem ve Kural Laboratuvarı'nı görür."),
    hizliSecim,
    h("label", { sinif: "alan" }, h("span", {}, "Kullanıcı adı"), kullanici),
    h("label", { sinif: "alan" }, h("span", {}, "Parola"), parola),
    hataEl,
    dugme,
  );
  kutu.replaceChildren(form);
  setTimeout(() => parola.focus(), 60);
}

function cikisYap(mesaj = "") {
  sessionStorage.removeItem(TOKEN_ANAHTARI);
  sessionStorage.removeItem(KULLANICI_ANAHTARI);
  durum.akis?.kapat();
  durum.akis = null;
  durum.aktif?.kapat?.();
  durum.aktif = null;
  durum.kullanici = null;
  girisGoster(mesaj);
}

/* ── Kabuk ve yönlendirme ─────────────────────────────────── */

const izinliGorunumler = () =>
  Object.entries(GORUNUMLER).filter(([, g]) => g.roller.includes(durum.kullanici.rol));

function gezinmeyiCiz() {
  $("#gezinme").replaceChildren(
    ...izinliGorunumler().map(([ad, g]) => h("a", { href: `#/${ad}`, veri: { gorunum: ad } }, ikon(g.ikon), g.baslik)),
  );
  $("#kullanici-cipi").replaceChildren(
    h("strong", {}, durum.kullanici.ad || durum.kullanici.kullanici_adi),
    h("small", {}, ROL_ETIKETI[durum.kullanici.rol]),
  );
}

async function gorunumuCiz() {
  const izinli = izinliGorunumler();
  const istenen = location.hash.replace(/^#\/?/, "");
  const [ad, gorunum] = izinli.find(([a]) => a === istenen) || izinli[0];
  durum.aktif?.kapat?.();
  durum.aktif = gorunum.modul;
  $("#sayfa-basligi").textContent = gorunum.baslik;
  $("#sayfa-ust-basligi").textContent = gorunum.ust;
  document.title = `${gorunum.baslik} · Kekik Lokanta`;
  $$("#gezinme a").forEach((a) => {
    if (a.dataset.gorunum === ad) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  });
  const kok = $("#gorunum");
  kok.replaceChildren();
  try {
    await gorunum.modul.ciz(kok, { kullanici: durum.kullanici, token });
  } catch (hata) {
    hataGoster(hata, "Sayfa yüklenemedi");
  }
}

function baglantiDurumu(yeni) {
  const el = $("#baglanti");
  el.dataset.durum = yeni;
  el.textContent = BAGLANTI_ETIKETLERI[yeni] || yeni;
}

function baslat() {
  durum.kullanici = JSON.parse(sessionStorage.getItem(KULLANICI_ANAHTARI) || "null");
  if (!token() || !durum.kullanici) {
    girisGoster();
    return;
  }
  $("#giris").hidden = true;
  $("#uygulama").hidden = false;
  gezinmeyiCiz();
  saatiEsitle();
  durum.akis ??= canliAkisBaslat({
    olay: (olay) => durum.aktif?.olay?.(olay),
    durumDegisti: baglantiDurumu,
    yenidenSenkronize: () => durum.aktif?.yenile?.(),
  });
  gorunumuCiz();
}

window.addEventListener("hashchange", () => durum.kullanici && gorunumuCiz());
document.addEventListener("click", () => sesiAc(), { once: true });
$("#cikis").addEventListener("click", () => cikisYap());
setInterval(() => {
  $("#saat").textContent = new Date(sunucuSimdi()).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
}, 1000);
api
  .al("/api/yapilandirma", { token: null })
  .then((y) => {
    $("#restoran-adi").textContent = y.restoran_adi;
  })
  .catch(() => {});

baslat();
