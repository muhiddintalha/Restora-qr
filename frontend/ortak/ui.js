// Ortak arayüz parçaları: bildirim (tost), çekmece, yükleniyor durumu.

import { h, ikon } from "./dom.js";

let tostKutusu = null;

export function tost(mesaj, { tur = "bilgi", kod = null, baslik = null, sure = 4200 } = {}) {
  tostKutusu ??= document.body.appendChild(
    h("div", { sinif: "tost-kutusu", role: "status", "aria-live": "polite" }),
  );
  const isaret = kod
    ? h("span", { sinif: "tost-kod" }, String(kod))
    : ikon(tur === "basari" ? "onay" : tur === "hata" ? "uyari" : "zil");
  const el = h(
    "div",
    { sinif: `tost tost-${tur}` },
    isaret,
    h("div", { sinif: "tost-metin" }, baslik ? h("strong", {}, baslik) : null, h("span", {}, mesaj)),
  );
  tostKutusu.append(el);
  requestAnimationFrame(() => el.classList.add("gorunur"));
  setTimeout(() => {
    el.classList.remove("gorunur");
    setTimeout(() => el.remove(), 400);
  }, sure);
}

export function hataGoster(hata, baslik = null) {
  tost(hata?.message || String(hata), { tur: "hata", kod: hata?.durum || null, baslik, sure: 5200 });
}

/** Mobilde alttan, geniş ekranda (yan=true) sağdan açılan pencere. */
export function cekmeceAc({ baslik = "", icerik, yan = false, sinif = "", kapaninca = null }) {
  const perde = h("div", { sinif: "perde" });
  const baslikEl = h("h2", {}, baslik);
  const icerikAlani = h("div", { sinif: "cekmece-icerik" }, icerik);
  const cekmece = h(
    "section",
    { sinif: `cekmece ${yan ? "yan" : ""} ${sinif}`.trim(), role: "dialog", "aria-modal": "true", "aria-label": baslik },
    h("div", { sinif: "cekmece-tutamak", "aria-hidden": "true" }),
    h(
      "header",
      { sinif: "cekmece-baslik" },
      baslikEl,
      h("button", { sinif: "btn btn-ikon btn-hayalet", "aria-label": "Kapat", onclick: () => kapat() }, ikon("kapat")),
    ),
    icerikAlani,
  );
  const onceki = document.activeElement;

  function esc(e) {
    if (e.key === "Escape") kapat();
  }

  let kapali = false;
  function kapat() {
    if (kapali) return;
    kapali = true;
    perde.classList.remove("acik");
    cekmece.classList.remove("acik");
    document.removeEventListener("keydown", esc);
    setTimeout(() => {
      perde.remove();
      cekmece.remove();
    }, 420);
    onceki?.focus?.({ preventScroll: true });
    kapaninca?.();
  }

  perde.addEventListener("click", kapat);
  document.addEventListener("keydown", esc);
  document.body.append(perde, cekmece);
  requestAnimationFrame(() => {
    perde.classList.add("acik");
    cekmece.classList.add("acik");
  });
  return {
    kapat,
    cekmece,
    icerikAlani,
    basligiDegistir: (yeni) => {
      baslikEl.textContent = yeni;
    },
    icerigiDegistir: (yeni) => icerikAlani.replaceChildren(yeni),
  };
}

export function yukleniyor(dugme, calisiyor) {
  dugme.disabled = calisiyor;
  dugme.classList.toggle("yukleniyor", calisiyor);
}

/** İşlemi çalıştırır; hata olursa durum koduyla gösterir. */
export async function dene(dugme, is, hataBasligi = null) {
  if (dugme) yukleniyor(dugme, true);
  try {
    return await is();
  } catch (hata) {
    hataGoster(hata, hataBasligi);
    return undefined;
  } finally {
    if (dugme) yukleniyor(dugme, false);
  }
}
