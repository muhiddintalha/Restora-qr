// Türkçe biçimlendirme yardımcıları.

const paraBicimi = new Intl.NumberFormat("tr-TR", {
  style: "currency",
  currency: "TRY",
  minimumFractionDigits: 2,
});

/** Kuruşu TL metnine çevirir: 123450 → "₺1.234,50" */
export const para = (kurus) => paraBicimi.format((Number(kurus) || 0) / 100);

export const sayi = (n) => new Intl.NumberFormat("tr-TR").format(n);

/** Milisaniyeyi dakika:saniye sayacına çevirir: 252000 → "04:12" */
export function sayacMetni(ms) {
  const toplam = Math.max(0, Math.floor(ms / 1000));
  const dk = Math.floor(toplam / 60);
  const sn = toplam % 60;
  return `${String(dk).padStart(2, "0")}:${String(sn).padStart(2, "0")}`;
}

export function saat(iso) {
  return new Date(iso).toLocaleTimeString("tr-TR", { hour: "2-digit", minute: "2-digit" });
}

export function tarihMetni(iso) {
  return new Date(iso).toLocaleDateString("tr-TR", { day: "numeric", month: "long", weekday: "long" });
}

export function goreli(iso) {
  const fark = (Date.now() - new Date(iso).getTime()) / 1000;
  if (fark < 45) return "az önce";
  if (fark < 3600) return `${Math.round(fark / 60)} dk önce`;
  if (fark < 86400) return `${Math.round(fark / 3600)} sa önce`;
  return new Date(iso).toLocaleDateString("tr-TR");
}

/** 312 → "0,3 sn" */
export function saniyeMetni(ms) {
  return `${(ms / 1000).toLocaleString("tr-TR", { minimumFractionDigits: 1, maximumFractionDigits: 1 })} sn`;
}

export const DURUM_ETIKETLERI = {
  alindi: "Alındı",
  hazirlaniyor: "Hazırlanıyor",
  hazir: "Hazır",
  servis_edildi: "Servis edildi",
};

export const SONRAKI_DURUM = {
  alindi: "hazirlaniyor",
  hazirlaniyor: "hazir",
  hazir: "servis_edildi",
};
