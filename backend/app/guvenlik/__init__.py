"""Kimlik doğrulama ve yetkilendirme."""

YONETICI = "yonetici"
GARSON = "garson"
MUTFAK = "mutfak"
MUSTERI = "musteri"

PERSONEL_ROLLERI: tuple[str, ...] = (YONETICI, GARSON, MUTFAK)

ROL_ETIKETLERI: dict[str, str] = {
    YONETICI: "yönetici",
    GARSON: "garson",
    MUTFAK: "mutfak",
    MUSTERI: "müşteri",
}
