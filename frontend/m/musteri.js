// Müşteri ekranı: masadaki QR kod /m/<kod> adresini açar. Müşteri hesap açmaz;
// kod, masaya bağlı kısa ömürlü bir müşteri token'ına çevrilir.

import { api, tokenKaynagi, yetkisizOlunca } from "/ortak/api.js";
import { BAGLANTI_ETIKETLERI, canliAkisBaslat, saatiEsitle } from "/ortak/akis.js";
import { $, $$, h, ikon } from "/ortak/dom.js";
import { hataGoster, tost } from "/ortak/ui.js";
import { dinle, durum, sepetiYukle } from "/m/durum.js";
import { menuCiz, sepetCubugunuCiz, urunKartiniYenile } from "/m/menu.js";
import { takipCiz, takipRozetiniGuncelle } from "/m/takip.js";
import { hesabiYenile, hesapCiz } from "/m/hesap.js";

const CIZICILER = { menu: menuCiz, takip: takipCiz, hesap: hesapCiz };
const VURGU_MS = 2200;

let token = null;
tokenKaynagi(() => token);
yetkisizOlunca(() => location.reload()); // token süresi dolarsa QR koduyla yeniden giriş

/* ── Çizim ────────────────────────────────────────────────── */

function sekmeyiCiz() {
  const kok = $("#icerik");
  kok.replaceChildren();
  CIZICILER[durum.sekme](kok);
  $$(".m-sekmeler button").forEach((b) => {
    if (b.dataset.sekme === durum.sekme) b.setAttribute("aria-current", "page");
    else b.removeAttribute("aria-current");
  });
  sepetCubugunuCiz();
}

function sekmeyeGec(sekme) {
  durum.sekme = sekme;
  window.scrollTo({ top: 0 });
  sekmeyiCiz();
  $("#icerik").focus({ preventScroll: true });
  // Hesap ekranı açılırken tutarlar sunucudan tazelenir (önizleme hep güncel toplamla yapılır)
  if (sekme === "hesap") hesabiYenile().catch(() => {});
}

function masaEtiketi(baglanti) {
  const etiket = $("#masa-etiketi");
  etiket.dataset.durum = baglanti;
  const ek = baglanti === "canli" ? (durum.oturum ? "" : " · kapalı") : ` · ${BAGLANTI_ETIKETLERI[baglanti]}`;
  etiket.textContent = `${durum.masa?.ad || ""}${ek}`;
}

function mesajEkrani(ikonAdi, baslik, metin, kod = null) {
  $(".m-sekmeler").hidden = true;
  $("#sepet-cubugu").hidden = true;
  $("#icerik").replaceChildren(
    h(
      "section",
      { sinif: "tam-ekran-mesaj" },
      ikon(ikonAdi),
      kod ? h("span", { sinif: "hata-kodu" }, `HTTP ${kod}`) : null,
      h("h1", {}, baslik),
      h("p", {}, metin),
    ),
  );
}

/* ── Veri ─────────────────────────────────────────────────── */

async function giris(kod) {
  const yanit = await api.gonder("/api/qr/giris", { kod }, { token: null });
  token = yanit.token;
  durum.masa = yanit.masa;
  durum.oturum = yanit.oturum;
}

async function menuyuYukle() {
  durum.menu = await api.al("/api/menu", { token: null });
  durum.urunler = new Map(durum.menu.kategoriler.flatMap((k) => k.urunler).map((u) => [u.id, u]));
}

async function siparisleriYukle() {
  durum.siparisler = (await api.al("/api/siparisler?boyut=100")).ogeler;
}

async function hepsiniYenile() {
  await giris(durum.kod);
  await Promise.all([menuyuYukle(), siparisleriYukle(), hesabiYenile()]);
  takipRozetiniGuncelle();
  sekmeyiCiz();
  masaEtiketi($("#masa-etiketi").dataset.durum);
}

/* ── Canlı olaylar ────────────────────────────────────────── */

function siparisiEkle(siparis) {
  durum.siparisler = [...durum.siparisler.filter((s) => s.id !== siparis.id), siparis];
  takipRozetiniGuncelle();
  if (durum.sekme === "takip") sekmeyiCiz();
  hesabiYenile().catch(() => {});
}

function kalemiGuncelle(kalem) {
  let degisti = false;
  durum.siparisler = durum.siparisler.map((s) => {
    if (s.id !== kalem.siparis_id) return s;
    return {
      ...s,
      kalemler: s.kalemler.map((k) => {
        if (k.id !== kalem.id || k.durum === kalem.durum) return k;
        degisti = true;
        return { ...k, durum: kalem.durum, durum_etiketi: kalem.durum_etiketi, durum_zamani: kalem.durum_zamani };
      }),
    };
  });
  if (!degisti) return;
  durum.vurgulanan.add(kalem.id);
  setTimeout(() => durum.vurgulanan.delete(kalem.id), VURGU_MS);
  if (kalem.durum === "hazir") {
    navigator.vibrate?.([90, 50, 90]);
    tost(`${kalem.urun_adi} hazır! Garsonunuz birazdan getiriyor.`, { tur: "basari" });
  }
  takipRozetiniGuncelle();
  if (durum.sekme === "takip") sekmeyiCiz();
}

function olayIsle(olay) {
  const veri = olay.veri || {};
  switch (olay.tur) {
    case "oturum_acildi":
      durum.oturum = { id: veri.oturum.id, kisi_sayisi: veri.oturum.kisi_sayisi, acilis: veri.oturum.acilis };
      durum.siparisler = [];
      tost("Masanız açıldı — sipariş verebilirsiniz.", { tur: "basari" });
      hesabiYenile().catch(() => {});
      masaEtiketi("canli");
      sekmeyiCiz();
      break;
    case "oturum_kapandi":
      durum.oturum = null;
      durum.hesap = null;
      masaEtiketi("canli");
      mesajEkrani("yaprak", "Afiyet olsun!", "Masanız kapatıldı. Bizi tercih ettiğiniz için teşekkür ederiz; yine bekleriz.");
      break;
    case "siparis_olustu":
      siparisiEkle(veri.siparis);
      break;
    case "kalem_guncellendi":
      kalemiGuncelle(veri.kalem);
      break;
    case "hazirlik_tahmini":
      durum.siparisler = durum.siparisler.map((s) =>
        s.id === veri.siparis_id ? { ...s, tahmini_hazirlik_dk: veri.tahmini_dk, kuyruktaki_kalem: veri.kuyruktaki_kalem } : s,
      );
      if (durum.sekme === "takip") sekmeyiCiz();
      break;
    case "hesap_guncellendi":
    case "odeme_alindi":
      hesabiYenile().catch(() => {});
      break;
    case "urun_guncellendi":
      durum.urunler.set(veri.urun.id, veri.urun);
      if (durum.sekme === "menu") urunKartiniYenile(veri.urun);
      break;
    case "menu_guncellendi":
      menuyuYukle().then(() => durum.sekme === "menu" && sekmeyiCiz()).catch(() => {});
      break;
    default:
      break;
  }
}

/* ── Başlatma ─────────────────────────────────────────────── */

function kodu_oku() {
  const parca = location.pathname.replace(/^\/m\/?/, "").split("/")[0];
  return decodeURIComponent(parca || "");
}

async function baslat() {
  durum.kod = kodu_oku();
  if (!durum.kod) {
    mesajEkrani("qr", "QR kodunu okutun", "Bu sayfa masanızdaki QR kodla açılır. Telefonunuzun kamerasını masa kartındaki koda tutun.");
    return;
  }
  try {
    await giris(durum.kod);
  } catch (hata) {
    const baslik = hata.durum === 403 ? "QR kodu doğrulanamadı" : hata.durum === 404 ? "Masa bulunamadı" : "QR kodu geçersiz";
    mesajEkrani("uyari", baslik, `${hata.message}. Lütfen masadaki kodu yeniden okutun ya da garsonunuza haber verin.`, hata.durum);
    return;
  }

  sepetiYukle();
  try {
    await Promise.all([menuyuYukle(), siparisleriYukle(), hesabiYenile(), saatiEsitle()]);
  } catch (hata) {
    hataGoster(hata, "Menü yüklenemedi");
    return;
  }
  document.title = `${durum.masa.ad} · ${durum.menu.restoran_adi}`;
  $("#restoran-adi").textContent = durum.menu.restoran_adi;
  $(".m-sekmeler").hidden = false;
  $$(".m-sekmeler button").forEach((b) => b.addEventListener("click", () => sekmeyeGec(b.dataset.sekme)));

  dinle("sepet", sepetCubugunuCiz);
  dinle("sekme", sekmeyeGec);
  dinle("siparis", siparisiEkle);
  dinle("hesap", () => durum.sekme === "hesap" && sekmeyiCiz());

  takipRozetiniGuncelle();
  sekmeyiCiz();
  masaEtiketi("baglaniyor");
  canliAkisBaslat({
    olay: olayIsle,
    durumDegisti: masaEtiketi,
    yenidenSenkronize: () => hepsiniYenile().catch(() => {}),
  });
}

baslat();
