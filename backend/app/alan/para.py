"""Para hesapları.

Bütün tutarlar kuruş cinsinden tam sayı olarak tutulur. Böylece kayan noktalı
sayıların yuvarlama hataları (0,1 + 0,2 ≠ 0,3) hesaba hiç karışmaz.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation


class ParaHatasi(ValueError):
    """Tutar geçersiz (negatif, sayı değil ya da ikiden fazla ondalık basamak)."""


class BolmeHatasi(ValueError):
    """Hesap istenen şekilde bölünemiyor."""


@dataclass(frozen=True)
class HesapKalemi:
    birim_fiyat_kurus: int
    adet: int


@dataclass(frozen=True)
class ParcaSonucu:
    tutar_kurus: int
    kalemler: tuple[tuple[int, int], ...]  # (kalem_id, adet) çiftleri


def kurus_cevir(deger: int | float | str | Decimal) -> int:
    """TL tutarını kuruşa çevirir: 12.5 → 1250. En fazla iki ondalık basamak kabul edilir."""
    if isinstance(deger, bool):
        raise ParaHatasi("Tutar sayı olmalı")
    try:
        ondalik = Decimal(str(deger))
    except (InvalidOperation, ValueError) as hata:
        raise ParaHatasi("Tutar sayı olmalı") from hata
    if not ondalik.is_finite():
        raise ParaHatasi("Tutar sonlu bir sayı olmalı")
    if ondalik < 0:
        raise ParaHatasi("Tutar negatif olamaz")
    kurus = ondalik * 100
    if kurus != kurus.to_integral_value():
        raise ParaHatasi("Tutar en fazla iki ondalık basamak içerebilir")
    return int(kurus)


def tl(kurus: int) -> float:
    """Kuruşu JSON'da gösterilecek TL sayısına çevirir: 3334 → 33.34."""
    return kurus / 100


def tl_metni(kurus: int) -> str:
    """Kuruşu Türkçe biçimli metne çevirir: 123456 → '1.234,56'."""
    lira, kurus_kismi = divmod(abs(kurus), 100)
    isaret = "-" if kurus < 0 else ""
    return f"{isaret}{lira:,}".replace(",", ".") + f",{kurus_kismi:02d}"


def esit_bol(toplam_kurus: int, kisi_sayisi: int) -> list[int]:
    """Hesabı kişi sayısına eşit böler.

    Herkes aşağı yuvarlanmış payı öder; bölmeden artan kuruş farkı son kişiye
    eklenir. Böylece parçaların toplamı her zaman hesaba tam olarak eşittir.
    Örnek: 100,00 TL / 3 → 33,33 + 33,33 + 33,34
    """
    if kisi_sayisi < 1:
        raise BolmeHatasi("Kişi sayısı en az 1 olmalı")
    if toplam_kurus < 0:
        raise BolmeHatasi("Toplam tutar negatif olamaz")
    taban, artan = divmod(toplam_kurus, kisi_sayisi)
    return [taban] * (kisi_sayisi - 1) + [taban + artan]


def kalem_bazinda_bol(
    kalemler: Mapping[int, HesapKalemi],
    parcalar: Sequence[Sequence[tuple[int, int | None]]],
) -> list[ParcaSonucu]:
    """Hesabı kalemlere göre böler; her parça kendi kalemlerinin tutarını öder.

    parcalar: her kişi için (kalem_id, adet) listesi. adet None ise o kalemin
    kalan bütün adetleri atanır. Hiçbir parçaya atanmamış adetler son parçaya
    eklenir; böylece parçaların toplamı her zaman hesaba eşittir.
    """
    if not parcalar:
        raise BolmeHatasi("En az bir parça gerekli")

    kalan = {kalem_id: kalem.adet for kalem_id, kalem in kalemler.items()}
    atamalar: list[dict[int, int]] = []
    for sira, istenenler in enumerate(parcalar, start=1):
        parca: dict[int, int] = {}
        for kalem_id, adet in istenenler:
            if kalem_id not in kalemler:
                raise BolmeHatasi(f"{sira}. parçadaki {kalem_id} numaralı kalem bu hesapta yok")
            if adet is not None and adet < 1:
                raise BolmeHatasi(f"{sira}. parçada adet en az 1 olmalı")
            atanacak = kalan[kalem_id] if adet is None else adet
            if atanacak < 1 or atanacak > kalan[kalem_id]:
                raise BolmeHatasi(
                    f"{kalem_id} numaralı kalemden en fazla {kalan[kalem_id]} adet atanabilir"
                )
            kalan[kalem_id] -= atanacak
            parca[kalem_id] = parca.get(kalem_id, 0) + atanacak
        atamalar.append(parca)

    son_parca = dict(atamalar[-1])
    for kalem_id, adet in kalan.items():
        if adet > 0:
            son_parca[kalem_id] = son_parca.get(kalem_id, 0) + adet
    atamalar[-1] = son_parca

    return [
        ParcaSonucu(
            tutar_kurus=sum(kalemler[k].birim_fiyat_kurus * a for k, a in parca.items()),
            kalemler=tuple(sorted(parca.items())),
        )
        for parca in atamalar
    ]
