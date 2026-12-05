// Ses dosyası gerektirmeyen zil: Web Audio ile iki notalı yumuşak bir ton üretir.
// Tarayıcılar sesi ancak bir dokunuştan sonra açtığı için sesiAc() bir tıklamada çağrılmalıdır.

let baglam = null;
let acik = true;

export function sesiAc() {
  const Baglam = window.AudioContext || window.webkitAudioContext;
  if (!Baglam) return;
  baglam ??= new Baglam();
  sesiUyandir();
}

// Tablet uyuyunca ya da sekme arka plana geçince tarayıcı ses bağlamını askıya alabilir
// (özellikle iPad/Safari). Çalmadan önce uyandırmayı dener; izin yoksa sessizce vazgeçer.
function sesiUyandir() {
  if (baglam && baglam.state !== "running") baglam.resume().catch(() => {});
}

export function sesAcikMi() {
  return acik;
}

export function sesiAyarla(deger) {
  acik = deger;
}

export function zil(notalar = [880, 1318.5], sure = 0.16) {
  if (!baglam || !acik) return;
  sesiUyandir();
  const baslangic = baglam.currentTime;
  notalar.forEach((frekans, sira) => {
    const osilator = baglam.createOscillator();
    const kazanc = baglam.createGain();
    const t = baslangic + sira * sure;
    osilator.type = "sine";
    osilator.frequency.value = frekans;
    kazanc.gain.setValueAtTime(0.0001, t);
    kazanc.gain.exponentialRampToValueAtTime(0.28, t + 0.02);
    kazanc.gain.exponentialRampToValueAtTime(0.0001, t + sure * 2.4);
    osilator.connect(kazanc).connect(baglam.destination);
    osilator.start(t);
    osilator.stop(t + sure * 2.6);
  });
}

export const ZILLER = {
  yeniSiparis: () => zil([880, 1318.5]),
  hazir: () => zil([1046.5, 1318.5, 1568], 0.12),
  uyari: () => zil([440, 349.2], 0.2),
};
