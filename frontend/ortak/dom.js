// Güvenli DOM üretimi: metinler her zaman textContent olarak eklenir.
// innerHTML kullanılmaz; ürün adı ya da müşteri notu gibi veriler sayfaya betik sokamaz.

export function h(etiket, ozellikler = {}, ...cocuklar) {
  const el = document.createElement(etiket);
  for (const [ad, deger] of Object.entries(ozellikler || {})) {
    if (deger === false || deger === null || deger === undefined) continue;
    if (ad === "sinif") el.className = deger;
    else if (ad === "veri") Object.assign(el.dataset, deger);
    else if (ad === "stil") Object.assign(el.style, deger);
    else if (ad.startsWith("on") && typeof deger === "function") {
      el.addEventListener(ad.slice(2), deger);
    } else if (deger === true) el.setAttribute(ad, "");
    else el.setAttribute(ad, String(deger));
  }
  cocuklariEkle(el, cocuklar);
  return el;
}

function cocuklariEkle(el, cocuklar) {
  for (const cocuk of cocuklar.flat(Infinity)) {
    if (cocuk === null || cocuk === undefined || cocuk === false) continue;
    el.append(cocuk instanceof Node ? cocuk : document.createTextNode(String(cocuk)));
  }
}

export const $ = (secici, kok = document) => kok.querySelector(secici);
export const $$ = (secici, kok = document) => [...kok.querySelectorAll(secici)];

export function bosalt(el) {
  el.replaceChildren();
  return el;
}

export function ikon(ad, sinif = "") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("class", `ikon ${sinif}`.trim());
  svg.setAttribute("aria-hidden", "true");
  const kullan = document.createElementNS(ns, "use");
  kullan.setAttribute("href", `/ortak/ikonlar.svg#i-${ad}`);
  svg.append(kullan);
  return svg;
}

// Ürün görseli yoksa kategoriye göre renkli, baş harfli bir karo üretir.
const KARO_RENKLERI = [
  ["#2f5e3a", "#e3eddf"],
  ["#8a5800", "#fbefd5"],
  ["#154270", "#e2ecf7"],
  ["#8a1f1a", "#f8e2de"],
  ["#57503f", "#eee6d6"],
  ["#1d5a37", "#dcefe2"],
];

export function karoRengi(anahtar) {
  return KARO_RENKLERI[Math.abs(Number(anahtar) || 0) % KARO_RENKLERI.length];
}

export function basHarfler(ad) {
  return String(ad)
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((k) => k[0].toLocaleUpperCase("tr-TR"))
    .join("");
}
