"""Hazırlık süresi tahmini: kuyruktaki kalem adedi arttıkça tahmin artar."""

import pytest

from app.alan.tahmin import hazirlik_tahmini_dk

VARSAYILAN = {"taban_dk": 5, "kalem_basi_dk": 2, "kapasite": 3}


def test_bos_kuyrukta_taban_sure_doner():
    assert hazirlik_tahmini_dk(0, **VARSAYILAN) == 5


def test_kuyruk_uzadikca_tahmin_artar():
    tahminler = [round(hazirlik_tahmini_dk(n, **VARSAYILAN), 1) for n in range(0, 60)]
    assert all(sonraki > onceki for onceki, sonraki in zip(tahminler, tahminler[1:], strict=False))


def test_kapasite_arttikca_tahmin_kisalir():
    az = hazirlik_tahmini_dk(12, taban_dk=5, kalem_basi_dk=2, kapasite=2)
    cok = hazirlik_tahmini_dk(12, taban_dk=5, kalem_basi_dk=2, kapasite=4)
    assert cok < az


@pytest.mark.parametrize(
    "parametreler",
    [
        {"kuyruktaki_kalem": -1, **VARSAYILAN},
        {"kuyruktaki_kalem": 3, "taban_dk": 5, "kalem_basi_dk": 2, "kapasite": 0},
        {"kuyruktaki_kalem": 3, "taban_dk": 5, "kalem_basi_dk": 0, "kapasite": 3},
        {"kuyruktaki_kalem": 3, "taban_dk": -1, "kalem_basi_dk": 2, "kapasite": 3},
    ],
)
def test_gecersiz_parametreler_reddedilir(parametreler):
    with pytest.raises(ValueError):
        hazirlik_tahmini_dk(**parametreler)
