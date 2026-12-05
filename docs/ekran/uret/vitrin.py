"""Ham çekimlerden README görsellerini üretir: üç cihazlı vitrin ve boyutlandırılmış ekranlar.

Önce ekran.py çalışmış olmalı. Ayrıntılar: docs/ekran/uret/README.md
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

BURASI = Path(__file__).resolve().parent

KAGIT_UST = (246, 241, 231)
KAGIT_ALT = (236, 227, 210)
KEKIK = (47, 94, 58)
GOVDE = (30, 28, 24, 255)

GENIS_EKRANLAR = ("panel-masalar", "panel-masa", "panel-kurallar", "panel-raporlar", "panel-sistem", "mutfak")
TELEFON_EKRANLARI = (
    "musteri-menu",
    "musteri-urun",
    "musteri-sepet",
    "musteri-gonderildi",
    "musteri-takip",
    "musteri-hesap",
)
GENIS_EN, TELEFON_EN = 1600, 780


def yuvarla(im: Image.Image, r: int) -> Image.Image:
    maske = Image.new("L", im.size, 0)
    ImageDraw.Draw(maske).rounded_rectangle((0, 0, im.width - 1, im.height - 1), r, fill=255)
    sonuc = im.convert("RGBA")
    sonuc.putalpha(maske)
    return sonuc


def cerceve(ekran: Image.Image, en: int, kenar: int, kose: int) -> Image.Image:
    """Ekranı cihaz gövdesine (koyu, yuvarlak köşeli çerçeve) yerleştirir."""
    boy = round(ekran.height * en / ekran.width)
    kucuk = ekran.resize((en, boy), Image.LANCZOS)
    kutu = Image.new("RGBA", (en + 2 * kenar, boy + 2 * kenar), (0, 0, 0, 0))
    ImageDraw.Draw(kutu).rounded_rectangle((0, 0, kutu.width - 1, kutu.height - 1), kose, fill=GOVDE)
    kutu.alpha_composite(yuvarla(kucuk, max(kose - kenar, 6)), (kenar, kenar))
    return kutu


def golgeli_yapistir(
    tuval: Image.Image, kutu: Image.Image, xy: tuple[int, int], bulanik: int = 36, kayma: int = 28
) -> None:
    golge = Image.new("RGBA", tuval.size, (0, 0, 0, 0))
    golge.paste(Image.new("RGBA", kutu.size, (40, 32, 18, 92)), (xy[0], xy[1] + kayma), kutu.getchannel("A"))
    tuval.alpha_composite(golge.filter(ImageFilter.GaussianBlur(bulanik)))
    tuval.alpha_composite(kutu, xy)


def arka_plan(en: int, boy: int) -> Image.Image:
    """Kâğıt rengi dikey geçiş, üzerinde kekik yeşili ve amber iki yumuşak ışık."""
    tuval = Image.new("RGBA", (en, boy))
    ciz = ImageDraw.Draw(tuval)
    for y in range(boy):
        t = y / (boy - 1)
        ciz.line(
            [(0, y), (en, y)],
            fill=tuple(round(a + (b - a) * t) for a, b in zip(KAGIT_UST, KAGIT_ALT, strict=True)) + (255,),
        )
    isik = Image.new("RGBA", (en, boy), (0, 0, 0, 0))
    ImageDraw.Draw(isik).ellipse((en * 0.55, -boy * 0.35, en * 1.15, boy * 0.55), fill=KEKIK + (46,))
    ImageDraw.Draw(isik).ellipse((-en * 0.15, boy * 0.55, en * 0.35, boy * 1.25), fill=(201, 133, 27, 30))
    tuval.alpha_composite(isik.filter(ImageFilter.GaussianBlur(160)))
    return tuval


def vitrin(ham: Path, hedef: Path) -> None:
    """Laptopta personel paneli (arkada), tablette mutfak (solda), telefonda müşteri menüsü (sağda)."""
    tuval = arka_plan(2400, 1400)
    laptop = cerceve(ac(ham, "panel-masalar"), 1560, 24, 30)
    lx, ly = 300, 60
    taban = Image.new("RGBA", (laptop.width + 200, 36), (0, 0, 0, 0))
    ImageDraw.Draw(taban).rounded_rectangle((0, 0, taban.width - 1, 35), 18, fill=(214, 204, 186, 255))
    ImageDraw.Draw(taban).rounded_rectangle(
        (taban.width // 2 - 110, 0, taban.width // 2 + 110, 12), 6, fill=(190, 178, 156, 255)
    )
    golgeli_yapistir(tuval, laptop, (lx, ly))
    golgeli_yapistir(tuval, taban, (lx - 100, ly + laptop.height - 6), bulanik=18, kayma=12)
    tablet = cerceve(ac(ham, "mutfak"), 780, 26, 44)
    golgeli_yapistir(tuval, tablet, (60, 1400 - tablet.height - 50))
    telefon = cerceve(ac(ham, "musteri-menu"), 380, 16, 62)
    golgeli_yapistir(tuval, telefon, (1840, 1400 - telefon.height - 60))
    tuval.convert("RGB").resize((1800, 1050), Image.LANCZOS).save(hedef / "vitrin.png", optimize=True)


def ac(ham: Path, ad: str) -> Image.Image:
    return Image.open(ham / f"{ad}.png").convert("RGB")


def kucult(ham: Path, hedef: Path, ad: str, en: int) -> None:
    im = ac(ham, ad)
    if im.width > en:
        im = im.resize((en, round(im.height * en / im.width)), Image.LANCZOS)
    im.save(hedef / f"{ad}.png", optimize=True)


def main() -> None:
    ayristirici = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ayristirici.add_argument("--ham", type=Path, default=BURASI / "ham", help="ekran.py'nin çıktı klasörü")
    ayristirici.add_argument("--hedef", type=Path, default=BURASI.parent, help="README görsellerinin klasörü")
    arg = ayristirici.parse_args()
    arg.hedef.mkdir(parents=True, exist_ok=True)
    vitrin(arg.ham, arg.hedef)
    for ad in GENIS_EKRANLAR:
        kucult(arg.ham, arg.hedef, ad, GENIS_EN)
    for ad in TELEFON_EKRANLARI:
        kucult(arg.ham, arg.hedef, ad, TELEFON_EN)
    for ad in ("vitrin", *GENIS_EKRANLAR, *TELEFON_EKRANLARI):
        dosya = arg.hedef / f"{ad}.png"
        print(f"{dosya.name:26} {Image.open(dosya).size}  {dosya.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
