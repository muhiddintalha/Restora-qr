"""İstek sınırı: giriş denemesi ve masa oturumu başına sipariş sayacı (Redis ve bellek yedeği)."""

import threading

import pytest
from redis.exceptions import ConnectionError as RedisBaglantiHatasi
from redis.exceptions import TimeoutError as RedisZamanAsimi

from app.ayarlar import ayarlar
from app.guvenlik import istek_siniri
from app.guvenlik.istek_siniri import (
    PencereSayaci,
    giris_sinirlayici,
    siparis_sinirini_uygula,
    siparis_sinirlayici,
)
from app.hatalar import ApiHatasi


class SahteSaat:
    def __init__(self, baslangic: float = 1_000.0) -> None:
        self.simdi = baslangic

    def __call__(self) -> float:
        return self.simdi

    def ilerle(self, sn: float) -> None:
        self.simdi += sn


class KapaliRedis:
    """Bağlantı kurulamayan Redis: komutlar sıraya girer, gönderilince hata verir."""

    def __init__(self, hata: Exception) -> None:
        self.hata = hata

    def pipeline(self) -> "KapaliRedis":
        return self

    def incr(self, _anahtar: str) -> None: ...

    def expire(self, _anahtar: str, _sn: int, nx: bool = False) -> None: ...

    def ttl(self, _anahtar: str) -> None: ...

    def execute(self) -> list:
        raise self.hata

    def delete(self, _anahtar: str) -> None:
        raise self.hata


class SahteRedis:
    """Redis'in vereceği (sayaç, expire, ttl) yanıtını taklit eder, gönderilen komutları kaydeder."""

    def __init__(self, sayi: int, ttl: int) -> None:
        self.yanit = [sayi, True, ttl]
        self.komutlar: list[tuple] = []

    def pipeline(self) -> "SahteRedis":
        return self

    def incr(self, anahtar: str) -> None:
        self.komutlar.append(("incr", anahtar))

    def expire(self, anahtar: str, sn: int, nx: bool = False) -> None:
        self.komutlar.append(("expire", anahtar, sn, nx))

    def ttl(self, anahtar: str) -> None:
        self.komutlar.append(("ttl", anahtar))

    def execute(self) -> list:
        return list(self.yanit)

    def delete(self, anahtar: str) -> None:
        self.komutlar.append(("delete", anahtar))


def bellekli_sayac(limit: int = 3, pencere_sn: int = 60, saat: SahteSaat | None = None) -> PencereSayaci:
    """Redis'e ulaşılamayan, yedek sayaçla çalışan sınırlayıcı."""
    kapali = KapaliRedis(RedisBaglantiHatasi("Redis kapalı"))
    return PencereSayaci("test", limit, pencere_sn, redis_saglayici=lambda: kapali, saat=saat or SahteSaat())


def test_sinira_kadar_izin_verir_asan_istek_pencerenin_kalanini_bekler():
    sayac = bellekli_sayac(limit=3, pencere_sn=60)

    sonuclar = [sayac.kaydet("oturum-1") for _ in range(4)]

    assert sonuclar == [None, None, None, 60]


def test_bekleme_suresi_kalan_pencereyi_yukari_yuvarlar():
    saat = SahteSaat()
    sayac = bellekli_sayac(limit=1, pencere_sn=60, saat=saat)
    sayac.kaydet("oturum-1")

    saat.ilerle(12.5)

    assert sayac.kaydet("oturum-1") == 48


def test_pencere_dolunca_sayac_sifirlanir():
    saat = SahteSaat()
    sayac = bellekli_sayac(limit=2, pencere_sn=60, saat=saat)
    for _ in range(3):
        sayac.kaydet("oturum-1")

    saat.ilerle(60)

    assert sayac.kaydet("oturum-1") is None


def test_sinir_anahtar_basinadir_baska_oturum_etkilenmez():
    sayac = bellekli_sayac(limit=2)
    for _ in range(3):
        sayac.kaydet("oturum-1")

    assert sayac.kaydet("oturum-2") is None
    assert sayac.kaydet("oturum-1") is not None


def test_sifirla_sayaci_temizler():
    sayac = bellekli_sayac(limit=1)
    sayac.kaydet("garson")
    assert sayac.kaydet("garson") is not None

    sayac.sifirla("garson")

    assert sayac.kaydet("garson") is None


@pytest.mark.parametrize(
    "hata", [RedisBaglantiHatasi("bağlantı yok"), RedisZamanAsimi("zaman aşımı"), OSError("ağ yok")]
)
def test_redis_hatasinda_bellek_yedegi_korumayi_surdurur(hata):
    sayac = PencereSayaci("test", 1, 60, redis_saglayici=lambda: KapaliRedis(hata), saat=SahteSaat())

    assert [sayac.kaydet("oturum-1") for _ in range(2)] == [None, 60]


def test_eszamanli_isteklerde_sinirdan_fazlasi_gecemez():
    sayac = bellekli_sayac(limit=10)
    sonuclar: list[int | None] = []
    baslat = threading.Barrier(50)

    def istek() -> None:
        baslat.wait()
        sonuclar.append(sayac.kaydet("oturum-1"))

    iplikler = [threading.Thread(target=istek) for _ in range(50)]
    for iplik in iplikler:
        iplik.start()
    for iplik in iplikler:
        iplik.join()

    assert sonuclar.count(None) == 10


def test_bellek_yedegi_suresi_dolan_anahtarlari_atar(monkeypatch):
    monkeypatch.setattr(istek_siniri, "BELLEK_TEMIZLEME_ESIGI", 3)
    saat = SahteSaat()
    sayac = bellekli_sayac(saat=saat)
    for oturum in ("1", "2", "3"):
        sayac.kaydet(oturum)

    saat.ilerle(61)
    sayac.kaydet("4")

    assert sayac.kaydet("1") is None  # süresi dolmuştu, sıfırdan sayılır
    assert len(sayac._bellek) == 2


def test_bellek_yedegi_temizligi_pencere_basina_bir_kez_yapar(monkeypatch):
    monkeypatch.setattr(istek_siniri, "BELLEK_TEMIZLEME_ESIGI", 3)
    saat = SahteSaat()
    sayac = bellekli_sayac(saat=saat)
    for oturum in ("1", "2"):
        sayac.kaydet(oturum)
    saat.ilerle(30)
    sayac.kaydet("3")
    sayac.kaydet("4")  # eşiğe ulaşıldı: temizlik yapılır, süresi dolan anahtar yok

    saat.ilerle(31)  # 1 ve 2'nin süresi doldu, ama son temizlikten bu yana bir pencere geçmedi
    sayac.kaydet("5")
    assert len(sayac._bellek) == 5  # her istek bütün sözlüğü yeniden taramaz

    saat.ilerle(30)  # son temizlikten bu yana 61 sn
    sayac.kaydet("6")
    assert sorted(sayac._bellek) == ["test:5", "test:6"]


def test_redis_sayaci_atomik_komutlarla_tutulur():
    redis = SahteRedis(sayi=1, ttl=60)
    sayac = PencereSayaci("siparis:oturum", 10, 60, redis_saglayici=lambda: redis)

    assert sayac.kaydet("42") is None
    assert redis.komutlar == [
        ("incr", "siparis:oturum:42"),
        ("expire", "siparis:oturum:42", 60, True),  # pencere ilk istekte başlar, uzamaz
        ("ttl", "siparis:oturum:42"),
    ]


@pytest.mark.parametrize(
    ("sayi", "ttl", "beklenen"),
    [
        (10, 35, None),
        (11, 35, 35),
        (11, 0, 1),  # TTL saniyeye yuvarlanır: pencerenin son yarım saniyesinde 0 döner
        (11, -1, 60),  # süresiz anahtar: tam pencere beklenir
    ],
)
def test_redis_yaniti_bekleme_suresine_cevrilir(sayi, ttl, beklenen):
    sayac = PencereSayaci("test", 10, 60, redis_saglayici=lambda: SahteRedis(sayi, ttl))

    assert sayac.kaydet("oturum-1") == beklenen


def test_sifirla_redisteki_anahtari_siler():
    redis = SahteRedis(sayi=1, ttl=60)
    sayac = PencereSayaci("giris:deneme", 5, 60, redis_saglayici=lambda: redis)

    sayac.sifirla("garson")

    assert redis.komutlar == [("delete", "giris:deneme:garson")]


def test_siparis_siniri_asilinca_429_ve_retry_after_doner():
    sayac = bellekli_sayac(limit=2, pencere_sn=60)
    siparis_sinirini_uygula(7, sayac)
    siparis_sinirini_uygula(7, sayac)

    with pytest.raises(ApiHatasi) as hata:
        siparis_sinirini_uygula(7, sayac)

    assert hata.value.durum_kodu == 429
    assert hata.value.basliklar == {"Retry-After": "60"}
    assert "60 sn içinde en fazla 2 sipariş" in hata.value.mesaj


@pytest.fixture
def temiz_ayarlar(monkeypatch):
    monkeypatch.setenv("JWT_GIZLI_ANAHTAR", "test-icin-yeterince-uzun-jwt")
    monkeypatch.setenv("QR_GIZLI_ANAHTAR", "test-icin-yeterince-uzun-qr")
    for onbellekli in (ayarlar, giris_sinirlayici, siparis_sinirlayici):
        onbellekli.cache_clear()
    yield monkeypatch
    for onbellekli in (ayarlar, giris_sinirlayici, siparis_sinirlayici):
        onbellekli.cache_clear()


def test_giris_siniri_kullanici_adi_basina_dakikada_5(temiz_ayarlar):
    temiz_ayarlar.delenv("GIRIS_DENEME_LIMITI", raising=False)
    temiz_ayarlar.delenv("GIRIS_DENEME_PENCERESI_SN", raising=False)

    sayac = giris_sinirlayici()

    assert (sayac.onek, sayac.limit, sayac.pencere_sn) == ("giris:deneme", 5, 60)


def test_siparis_siniri_varsayilan_dakikada_10(temiz_ayarlar):
    temiz_ayarlar.delenv("SIPARIS_SIKLIK_LIMITI", raising=False)
    temiz_ayarlar.delenv("SIPARIS_SIKLIK_PENCERESI_SN", raising=False)

    sayac = siparis_sinirlayici()

    assert (sayac.onek, sayac.limit, sayac.pencere_sn) == ("siparis:oturum", 10, 60)


def test_siparis_siniri_ortam_degiskeniyle_ayarlanir(temiz_ayarlar):
    temiz_ayarlar.setenv("SIPARIS_SIKLIK_LIMITI", "3")
    temiz_ayarlar.setenv("SIPARIS_SIKLIK_PENCERESI_SN", "30")

    sayac = siparis_sinirlayici()

    assert (sayac.limit, sayac.pencere_sn) == (3, 30)
