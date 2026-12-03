// Müşteri ekranının paylaşılan durumu ve küçük bir olay yayıcısı.

export const durum = {
  kod: null,
  masa: null,
  oturum: null, // { id, kisi_sayisi, acilis } ya da masa kapalıysa null
  menu: null,
  urunler: new Map(), // urun id → ürün
  sepet: [], // { anahtar, urun_id, ad, adet, secenek_idleri, secenek_adlari, birim_kurus, notu }
  siparisler: [],
  hesap: null,
  sekme: "menu",
  vurgulanan: new Set(), // az önce durumu değişen kalemler
};

const dinleyiciler = new Map();

export function dinle(ad, fn) {
  if (!dinleyiciler.has(ad)) dinleyiciler.set(ad, new Set());
  dinleyiciler.get(ad).add(fn);
}

export function yay(ad, veri) {
  dinleyiciler.get(ad)?.forEach((fn) => fn(veri));
}

const sepetAnahtari = () => `kekik.sepet.${durum.masa?.id}`;

export function sepetiKaydet() {
  localStorage.setItem(sepetAnahtari(), JSON.stringify(durum.sepet));
  yay("sepet");
}

export function sepetiYukle() {
  try {
    durum.sepet = JSON.parse(localStorage.getItem(sepetAnahtari()) || "[]");
  } catch {
    durum.sepet = [];
  }
}

export const sepetToplami = () => durum.sepet.reduce((t, k) => t + k.birim_kurus * k.adet, 0);
export const sepetAdedi = () => durum.sepet.reduce((t, k) => t + k.adet, 0);
