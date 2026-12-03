"""Kalem durum makinesi: alındı → hazırlanıyor → hazır → servis edildi."""

import pytest

from app.alan.kalem_durumu import (
    DURUMLAR,
    GecersizDurumGecisi,
    gecisi_dogrula,
    sonraki_durum,
)


def test_durum_sirasi_yonergedeki_gibidir():
    assert DURUMLAR == ("alindi", "hazirlaniyor", "hazir", "servis_edildi")


@pytest.mark.parametrize(
    ("mevcut", "yeni"),
    [("alindi", "hazirlaniyor"), ("hazirlaniyor", "hazir"), ("hazir", "servis_edildi")],
)
def test_bir_sonraki_duruma_gecilebilir(mevcut, yeni):
    gecisi_dogrula(mevcut, yeni)  # hata fırlatmamalı


@pytest.mark.parametrize(
    ("mevcut", "yeni"),
    [
        ("hazir", "hazirlaniyor"),  # açık test T3
        ("hazirlaniyor", "alindi"),
        ("servis_edildi", "hazir"),
        ("servis_edildi", "alindi"),
    ],
)
def test_geriye_donus_reddedilir(mevcut, yeni):
    with pytest.raises(GecersizDurumGecisi, match="geri"):
        gecisi_dogrula(mevcut, yeni)


@pytest.mark.parametrize(
    ("mevcut", "yeni"),
    [("alindi", "hazir"), ("alindi", "servis_edildi"), ("hazirlaniyor", "servis_edildi")],
)
def test_durum_atlanamaz(mevcut, yeni):
    with pytest.raises(GecersizDurumGecisi, match="atlanamaz"):
        gecisi_dogrula(mevcut, yeni)


@pytest.mark.parametrize("durum", DURUMLAR)
def test_ayni_duruma_gecis_reddedilir(durum):
    with pytest.raises(GecersizDurumGecisi, match="zaten"):
        gecisi_dogrula(durum, durum)


def test_sonraki_durum():
    assert sonraki_durum("alindi") == "hazirlaniyor"
    assert sonraki_durum("hazir") == "servis_edildi"
    assert sonraki_durum("servis_edildi") is None


def test_bilinmeyen_durum_reddedilir():
    with pytest.raises(ValueError):
        gecisi_dogrula("pisiyor", "hazir")
