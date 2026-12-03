// Müşteri ekranının ortak görsel parçaları.

import { basHarfler, h, karoRengi } from "/ortak/dom.js";

/** Ürün görseli; görsel yoksa kategoriye göre renkli baş harf karosu. */
export function urunGorseli(urun) {
  if (urun.gorsel) {
    return h("img", { src: urun.gorsel, alt: "", loading: "lazy", width: 208, height: 208 });
  }
  const [metin, zemin] = karoRengi(urun.kategori_id);
  return h("div", { sinif: "monogram", stil: { color: metin, backgroundColor: zemin } }, basHarfler(urun.ad));
}

/** Çizilerek beliren onay işaretli başarı görünümü. */
export function basariGorunumu(baslik, metin, dugmeMetni, tiklaninca) {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("viewBox", "0 0 84 84");
  svg.setAttribute("aria-hidden", "true");
  const daire = document.createElementNS(ns, "circle");
  daire.setAttribute("cx", "42");
  daire.setAttribute("cy", "42");
  daire.setAttribute("r", "39");
  const isaret = document.createElementNS(ns, "path");
  isaret.setAttribute("d", "M25 43 37 55 60 31");
  svg.append(daire, isaret);
  return h(
    "div",
    { sinif: "basari", role: "status" },
    svg,
    h("h3", { stil: { fontSize: "var(--boy-2xl)" } }, baslik),
    h("p", { sinif: "soluk" }, metin),
    dugmeMetni
      ? h("button", { sinif: "btn btn-ana btn-buyuk btn-tam", type: "button", onclick: tiklaninca }, dugmeMetni)
      : null,
  );
}
