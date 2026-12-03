"""Örnek (uydurma) veri: demo hesapları, masalar ve menü. Gerçek kişisel veri içermez."""

from __future__ import annotations

from typing import NamedTuple


class S(NamedTuple):
    """Ürün seçeneği: grup, ad, ek fiyat (kuruş), tek seçim mi."""

    grup: str
    ad: str
    ek_fiyat_kurus: int = 0
    tek_secim: bool = False


class U(NamedTuple):
    """Ürün: ad, fiyat (kuruş), hazırlık süresi (dk), açıklama, seçenekler, popülerlik ağırlığı."""

    ad: str
    fiyat_kurus: int
    hazirlik_dk: int
    aciklama: str
    secenekler: tuple[S, ...] = ()
    populerlik: int = 2


# (kullanıcı adı, rol, görünen ad)
KULLANICILAR: tuple[tuple[str, str, str], ...] = (
    ("yonetici", "yonetici", "Deniz Aksoy"),
    ("garson", "garson", "Elif Yıldız"),
    ("garson2", "garson", "Mert Kaya"),
    ("mutfak", "mutfak", "Kemal Usta"),
)

# (ad, bölge, kapasite)
MASALAR: tuple[tuple[str, str, int], ...] = (
    ("Masa 1", "Salon", 2),
    ("Masa 2", "Salon", 2),
    ("Masa 3", "Salon", 4),
    ("Masa 4", "Salon", 4),
    ("Masa 5", "Salon", 6),
    ("Masa 6", "Salon", 4),
    ("Bahçe 1", "Bahçe", 4),
    ("Bahçe 2", "Bahçe", 4),
    ("Bahçe 3", "Bahçe", 6),
    ("Bahçe 4", "Bahçe", 2),
    ("Teras 1", "Teras", 4),
    ("Teras 2", "Teras", 8),
)

_ACI = (S("Acı", "Acısız", 0, True), S("Acı", "Az acılı", 0, True), S("Acı", "Acılı", 0, True))

MENU: tuple[tuple[str, tuple[U, ...]], ...] = (
    (
        "Çorbalar",
        (
            U("Mercimek çorbası", 12000, 5, "Süzme kırmızı mercimek, tereyağında pul biber", (), 4),
            U("Ezogelin çorbası", 12000, 5, "Bulgur, kırmızı mercimek ve kuru nane"),
            U("Yayla çorbası", 13000, 5, "Yoğurt, pirinç ve taze nane", (), 1),
        ),
    ),
    (
        "Mezeler",
        (
            U("Humus", 16000, 6, "Nohut ezmesi, tahin, zeytinyağı ve pul biber", (), 3),
            U("Haydari", 14000, 4, "Süzme yoğurt, dereotu ve sarımsak"),
            U("Sigara böreği", 17000, 8, "Beyaz peynirli, dört adet", (), 3),
            U("Patlıcan ezmesi", 15000, 5, "Közlenmiş patlıcan, yoğurt ve ceviz", (), 1),
        ),
    ),
    (
        "Izgaralar",
        (
            U(
                "Izgara köfte",
                39000,
                15,
                "Kasap köfte, közlenmiş biber ve domates",
                (
                    S("Porsiyon", "1 porsiyon", 0, True),
                    S("Porsiyon", "1,5 porsiyon", 15000, True),
                    S("Yanında", "Pirinç pilavı", 0, True),
                    S("Yanında", "Patates kızartması", 0, True),
                    S("Yanında", "Bulgur pilavı", 0, True),
                ),
                5,
            ),
            U(
                "Adana kebap",
                45000,
                18,
                "Zırh kıyması, lavaş, sumaklı soğan",
                (*_ACI, S("Ekstra", "Közlenmiş biber", 2500), S("Ekstra", "Yoğurt", 3000)),
                5,
            ),
            U(
                "Tavuk şiş",
                36000,
                15,
                "Yoğurtlu marine tavuk göğsü",
                (S("Yanında", "Bulgur pilavı", 0, True), S("Yanında", "Patates kızartması", 0, True)),
                3,
            ),
            U("Kuzu şiş", 52000, 18, "Kuzu but, közlenmiş domates ve biber", (), 2),
        ),
    ),
    (
        "Fırından",
        (
            U("Lahmacun", 15000, 8, "İnce hamur, bol maydanoz ve limon", (), 4),
            U("Kıymalı pide", 29000, 12, "Taş fırında, tereyağlı", (), 3),
            U(
                "Kaşarlı pide",
                27000,
                12,
                "Taze kaşar peyniri",
                (S("Ekstra", "Yumurta", 2000), S("Ekstra", "Sucuk", 6000)),
            ),
            U(
                "Kekik burger",
                38000,
                12,
                "Dana köfte, karamelize soğan, ev yapımı ekmek",
                (
                    S("Pişme", "Orta", 0, True),
                    S("Pişme", "İyi pişmiş", 0, True),
                    S("Ekstralar", "Cheddar", 3500),
                    S("Ekstralar", "Jalapeño", 2000),
                    S("Ekstralar", "Füme et", 5000),
                ),
                3,
            ),
        ),
    ),
    (
        "Tatlılar",
        (
            U(
                "Künefe",
                26000,
                12,
                "Hatay usulü, Antep fıstıklı",
                (S("Yanında", "Kaymak", 4000), S("Yanında", "Dondurma", 4000)),
                4,
            ),
            U("Fırın sütlaç", 15000, 3, "Fırında üstü kızarmış", (), 2),
            U("Baklava", 28000, 3, "Fıstıklı, dört dilim", (), 2),
            U("Kazandibi", 17000, 3, "Karamelize tavuk göğsü tatlısı", (), 1),
        ),
    ),
    (
        "İçecekler",
        (
            U("Ayran", 5000, 1, "Köpüklü, yayık ayranı", (), 6),
            U("Şalgam", 6000, 1, "Adana usulü", (S("Acı", "Acısız", 0, True), S("Acı", "Acılı", 0, True))),
            U("Ev yapımı limonata", 11000, 3, "Taze sıkım, naneli", (), 3),
            U(
                "Türk kahvesi",
                9000,
                4,
                "Közde pişmiş, lokumla",
                (
                    S("Şeker", "Sade", 0, True),
                    S("Şeker", "Az şekerli", 0, True),
                    S("Şeker", "Orta", 0, True),
                    S("Şeker", "Şekerli", 0, True),
                ),
                3,
            ),
            U(
                "Çay",
                3000,
                1,
                "İnce belli bardakta",
                (S("Boy", "Normal", 0, True), S("Boy", "Duble", 1500, True)),
                5,
            ),
            U("Maden suyu", 4500, 1, "Sade", (), 2),
        ),
    ),
)

# Demo geçmişinde saat başına ziyaret yoğunluğu (öğle ve akşam yemeği tepeleri)
SAAT_AGIRLIKLARI: dict[int, int] = {
    9: 1, 10: 1, 11: 2, 12: 6, 13: 7, 14: 4, 15: 2, 16: 2,
    17: 3, 18: 5, 19: 8, 20: 8, 21: 5, 22: 3, 23: 1,
}
