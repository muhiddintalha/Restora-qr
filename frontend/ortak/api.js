// API istemcisi. Hatalar sunucunun {"hata": "..."} mesajı ve durum koduyla fırlatılır.

export class ApiHatasi extends Error {
  constructor(durum, mesaj, veri = null) {
    super(mesaj);
    this.durum = durum;
    this.veri = veri;
  }
}

let tokenSaglayici = () => null;
let yetkisizIsleyici = null;

export function tokenKaynagi(fn) {
  tokenSaglayici = fn;
}

export function yetkisizOlunca(fn) {
  yetkisizIsleyici = fn;
}

/**
 * Ham istek: { veri, durum, basliklar } döner, hata durumunda ApiHatasi fırlatır.
 * token: undefined → kayıtlı token, null → token gönderme.
 */
export async function istek(yontem, yol, { govde, token, form, basliklar = {} } = {}) {
  const kullanilacak = token === undefined ? tokenSaglayici() : token;
  const ayar = { method: yontem, headers: { Accept: "application/json", ...basliklar } };
  if (kullanilacak) ayar.headers.Authorization = `Bearer ${kullanilacak}`;
  if (form) {
    ayar.body = form;
  } else if (govde !== undefined) {
    if (!("Content-Type" in ayar.headers)) ayar.headers["Content-Type"] = "application/json";
    ayar.body = typeof govde === "string" ? govde : JSON.stringify(govde);
  }

  let yanit;
  try {
    yanit = await fetch(yol, ayar);
  } catch {
    throw new ApiHatasi(0, "Sunucuya ulaşılamıyor; bağlantınızı kontrol edin");
  }
  const metin = await yanit.text();
  let veri = null;
  try {
    veri = metin ? JSON.parse(metin) : null;
  } catch {
    veri = { hata: metin.slice(0, 200) };
  }
  if (!yanit.ok) {
    const hata = new ApiHatasi(yanit.status, veri?.hata || `İstek başarısız (${yanit.status})`, veri);
    if (yanit.status === 401 && kullanilacak && yetkisizIsleyici) yetkisizIsleyici(hata);
    throw hata;
  }
  return { veri, durum: yanit.status, basliklar: yanit.headers };
}

export const api = {
  al: (yol, secenek) => istek("GET", yol, secenek).then((y) => y.veri),
  gonder: (yol, govde, secenek = {}) => istek("POST", yol, { ...secenek, govde }).then((y) => y.veri),
  yamala: (yol, govde, secenek = {}) => istek("PATCH", yol, { ...secenek, govde }).then((y) => y.veri),
  sil: (yol, secenek) => istek("DELETE", yol, secenek).then((y) => y.veri),
};

/** Sayfalı bir listenin bütün sayfalarını çeker (boyut en fazla 100). */
export async function hepsiniAl(yol, secenek) {
  const ayirici = yol.includes("?") ? "&" : "?";
  const ilk = await api.al(`${yol}${ayirici}sayfa=1&boyut=100`, secenek);
  const ogeler = [...ilk.ogeler];
  for (let sayfa = 2; sayfa <= ilk.toplam_sayfa; sayfa += 1) {
    const sonraki = await api.al(`${yol}${ayirici}sayfa=${sayfa}&boyut=100`, secenek);
    ogeler.push(...sonraki.ogeler);
  }
  return ogeler;
}
