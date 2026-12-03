"""Masaya özel, imzalı QR kodları."""

import pytest

from app.alan.qr_imza import (
    QrBicimHatasi,
    QrImzaHatasi,
    masa_kodu_olustur,
    masa_kodunu_coz,
)

ANAHTAR = "test-icin-yeterince-uzun-bir-anahtar"


def test_kod_masa_kimligiyle_baslar():
    assert masa_kodu_olustur(7, ANAHTAR).startswith("7.")


def test_ayni_masa_icin_kod_hep_aynidir():
    assert masa_kodu_olustur(3, ANAHTAR) == masa_kodu_olustur(3, ANAHTAR)


def test_gecerli_kod_masa_kimligine_cozulur():
    assert masa_kodunu_coz(masa_kodu_olustur(12, ANAHTAR), ANAHTAR) == 12


def test_imzasi_degistirilmis_kod_reddedilir():
    kod = masa_kodu_olustur(5, ANAHTAR)
    son = "A" if kod[-1] != "A" else "B"
    with pytest.raises(QrImzaHatasi):
        masa_kodunu_coz(kod[:-1] + son, ANAHTAR)


def test_baska_masanin_imzasi_kullanilamaz():
    imza = masa_kodu_olustur(7, ANAHTAR).split(".")[1]
    with pytest.raises(QrImzaHatasi):
        masa_kodunu_coz(f"8.{imza}", ANAHTAR)


def test_farkli_anahtarla_uretilen_kod_reddedilir():
    kod = masa_kodu_olustur(4, "baska-bir-gizli-anahtar-degeri")
    with pytest.raises(QrImzaHatasi):
        masa_kodunu_coz(kod, ANAHTAR)


@pytest.mark.parametrize(
    "kod", ["", "abc", "7", "7.", ".abcdefghijklmnop", "x.abcdefghijklmnop", "7.kisa", "0.abcdefghijklmnop"]
)
def test_bicimi_bozuk_kod_reddedilir(kod):
    with pytest.raises(QrBicimHatasi):
        masa_kodunu_coz(kod, ANAHTAR)


def test_gecersiz_masa_kimligiyle_kod_uretilemez():
    with pytest.raises(ValueError):
        masa_kodu_olustur(0, ANAHTAR)
