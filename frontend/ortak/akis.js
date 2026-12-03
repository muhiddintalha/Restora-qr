// Canlı akış istemcisi (Server-Sent Events).
// Kısa ömürlü bilet alır, EventSource ile bağlanır; bağlantı koparsa yeni biletle
// kademeli olarak yeniden bağlanır ve ekrandan güncel durumu baştan çekmesini ister.

import { api } from "./api.js";

let saatFarki = 0; // sunucu saati - cihaz saati (ms)

export async function saatiEsitle() {
  try {
    const t0 = Date.now();
    const { zaman_ms: sunucu } = await api.al("/api/zaman", { token: null });
    const t1 = Date.now();
    saatFarki = sunucu - (t0 + t1) / 2;
  } catch {
    saatFarki = 0;
  }
}

/** Sunucu saatine göre şimdiki zaman (ms); cihaz saati yanlış olsa da sayaçlar doğru çalışır. */
export const sunucuSimdi = () => Date.now() + saatFarki;

/** Olayın sunucuda yayınlanmasından bu cihaza ulaşmasına kadar geçen süre (ms). */
export function gecikme(olay) {
  return Math.max(0, sunucuSimdi() - (olay.zaman_ms || sunucuSimdi()));
}

export function canliAkisBaslat({ olay, durumDegisti, yenidenSenkronize }) {
  let kaynak = null;
  let kapandi = false;
  let bekleme = 1000;
  let zamanlayici = null;

  const durum = (d) => durumDegisti?.(d);

  function planla() {
    clearTimeout(zamanlayici);
    zamanlayici = setTimeout(baglan, bekleme);
    bekleme = Math.min(bekleme * 2, 15000);
  }

  async function baglan() {
    if (kapandi) return;
    durum("baglaniyor");
    let bilet;
    try {
      ({ bilet } = await api.gonder("/api/akis/bilet"));
    } catch {
      durum("kopuk");
      planla();
      return;
    }
    kaynak = new EventSource(`/api/akis?bilet=${encodeURIComponent(bilet)}`);
    kaynak.onmessage = (mesaj) => {
      let veri;
      try {
        veri = JSON.parse(mesaj.data);
      } catch {
        return;
      }
      if (veri.tur === "baglandi") {
        // Sunucu abone olduktan sonra "bağlandı" der; liste bu andan sonra yüklenirse arada olay kaçmaz.
        bekleme = 1000;
        durum("canli");
        yenidenSenkronize?.();
      } else if (veri.tur === "yeniden_baglandi") {
        durum("canli");
        yenidenSenkronize?.();
      } else if (veri.tur === "baglanti_sorunu") {
        durum("sorunlu");
      } else {
        olay(veri);
      }
    };
    kaynak.onerror = () => {
      // Tarayıcının kendi yeniden bağlanması eski bileti kullanır; bağlantıyı biz yönetiriz.
      kaynak?.close();
      kaynak = null;
      if (kapandi) return;
      durum("kopuk");
      planla();
    };
  }

  window.addEventListener("online", () => {
    if (!kaynak && !kapandi) {
      bekleme = 500;
      planla();
    }
  });

  baglan();
  return {
    kapat() {
      kapandi = true;
      clearTimeout(zamanlayici);
      kaynak?.close();
    },
  };
}

export const BAGLANTI_ETIKETLERI = {
  canli: "Canlı",
  baglaniyor: "Bağlanıyor…",
  sorunlu: "Bağlantı sorunlu",
  kopuk: "Bağlantı koptu",
};
