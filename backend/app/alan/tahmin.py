"""Hazırlık süresi tahmini.

tahmin (dk) = taban + kuyruktaki kalem adedi × kalem başı süre / mutfak kapasitesi

"Kuyruktaki kalem adedi", siparişin önündeki ve kendisindeki henüz hazır
olmamış kalemlerin toplam adedidir; kuyruk uzadıkça tahmin artar.
"""

from __future__ import annotations


def hazirlik_tahmini_dk(
    kuyruktaki_kalem: int, *, taban_dk: float, kalem_basi_dk: float, kapasite: int
) -> float:
    if kuyruktaki_kalem < 0:
        raise ValueError("Kuyruktaki kalem sayısı negatif olamaz")
    if kapasite < 1:
        raise ValueError("Mutfak kapasitesi en az 1 olmalı")
    if kalem_basi_dk <= 0:
        raise ValueError("Kalem başı süre pozitif olmalı")
    if taban_dk < 0:
        raise ValueError("Taban süre negatif olamaz")
    return taban_dk + kuyruktaki_kalem * kalem_basi_dk / kapasite
