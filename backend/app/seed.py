"""Örnek veri komutu.

Kullanım (konteyner içinde):
  python -m app.seed               # menü, masalar ve demo hesaplarını ekler
  python -m app.seed --bossa       # yalnızca veritabanı boşsa ekler (açılışta otomatik)
  python -m app.seed --demo        # rapor için bugüne dağılmış geçmiş siparişler de ekler
  python -m app.seed --sifirla --demo   # sunum öncesi: her şeyi silip temiz demo kurar

Örnek:  docker compose exec web python -m app.seed --sifirla --demo
"""

from __future__ import annotations

import argparse
import logging
import random
import shutil
from datetime import datetime, timedelta
from pathlib import Path

from redis.exceptions import RedisError
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.ayarlar import ayarlar
from app.guvenlik.parola import parola_hashle
from app.loglama import loglari_ayarla
from app.modeller import (
    Kategori,
    Kullanici,
    Masa,
    MasaOturumu,
    Odeme,
    Siparis,
    SiparisKalemi,
    Urun,
    UrunSecenegi,
)
from app.redis_baglanti import redis_istemci
from app.seed_verisi import KULLANICILAR, MASALAR, MENU, SAAT_AGIRLIKLARI
from app.veritabani import vt_oturumu

log = logging.getLogger("seed")

TABLOLAR = (
    "odemeler",
    "hesap_parcalari",
    "hesap_bolmeleri",
    "bildirimler",
    "siparis_kalemleri",
    "siparisler",
    "masa_oturumlari",
    "urun_secenekleri",
    "urunler",
    "kategoriler",
    "masalar",
    "kullanicilar",
)


def bos_mu(db: Session) -> bool:
    return not db.scalar(select(func.count(Kullanici.id))) and not db.scalar(
        select(func.count(Masa.id))
    )


def sifirla(db: Session) -> None:
    db.execute(text(f"TRUNCATE {', '.join(TABLOLAR)} RESTART IDENTITY CASCADE"))
    db.commit()
    shutil.rmtree(Path(ayarlar().yukleme_klasoru) / "urunler", ignore_errors=True)
    try:
        istemci = redis_istemci()
        for desen in ("rapor:*", "giris:deneme:*"):
            for anahtar in istemci.scan_iter(desen):
                istemci.delete(anahtar)
    except RedisError as hata:
        log.warning("Redis önbelleği temizlenemedi: %s", hata)
    log.info("Bütün tablolar boşaltıldı")


def temel_veriyi_yukle(db: Session) -> None:
    parola_ozeti = parola_hashle(ayarlar().seed_parola)
    for kullanici_adi, rol, ad in KULLANICILAR:
        if db.scalar(select(Kullanici.id).where(Kullanici.kullanici_adi == kullanici_adi)):
            continue
        db.add(Kullanici(kullanici_adi=kullanici_adi, rol=rol, ad=ad, parola_hash=parola_ozeti))

    for sira, (ad, bolge, kapasite) in enumerate(MASALAR, start=1):
        if not db.scalar(select(Masa.id).where(Masa.ad == ad)):
            db.add(Masa(ad=ad, bolge=bolge, kapasite=kapasite, sira=sira))

    for kategori_sira, (kategori_adi, urunler) in enumerate(MENU, start=1):
        kategori = db.scalar(select(Kategori).where(Kategori.ad == kategori_adi))
        if kategori is None:
            kategori = Kategori(ad=kategori_adi, sira=kategori_sira)
            db.add(kategori)
            db.flush()
        for urun_sira, u in enumerate(urunler, start=1):
            if db.scalar(select(Urun.id).where(Urun.ad == u.ad)):
                continue
            urun = Urun(
                kategori_id=kategori.id,
                ad=u.ad,
                aciklama=u.aciklama,
                fiyat_kurus=u.fiyat_kurus,
                hazirlik_dk=u.hazirlik_dk,
                sira=urun_sira,
            )
            db.add(urun)
            db.flush()
            for secenek_sira, s in enumerate(u.secenekler, start=1):
                db.add(
                    UrunSecenegi(
                        urun_id=urun.id,
                        grup=s.grup,
                        ad=s.ad,
                        ek_fiyat_kurus=s.ek_fiyat_kurus,
                        tek_secim=s.tek_secim,
                        sira=secenek_sira,
                    )
                )
    db.commit()
    log.info("Demo hesapları, %d masa ve menü yüklendi", len(MASALAR))


def _populerlik_haritasi() -> dict[str, int]:
    return {u.ad: u.populerlik for _, urunler in MENU for u in urunler}


def _secenekleri_sec(urun: Urun, rastgele: random.Random) -> list[UrunSecenegi]:
    gruplar: dict[str, list[UrunSecenegi]] = {}
    for secenek in urun.secenekler:
        gruplar.setdefault(secenek.grup, []).append(secenek)
    secilenler: list[UrunSecenegi] = []
    for secenekler in gruplar.values():
        # tek seçimli gruplardan hep bir seçim yapılır, ekstralar ara sıra eklenir
        if secenekler[0].tek_secim or rastgele.random() < 0.25:
            secilenler.append(rastgele.choice(secenekler))
    return secilenler


def _gecmis_siparis(
    db: Session, oturum: MasaOturumu, zaman: datetime, urunler: list[Urun],
    agirliklar: list[int], rastgele: random.Random,
) -> int:
    kalemler: list[SiparisKalemi] = []
    for urun in rastgele.choices(urunler, weights=agirliklar, k=rastgele.randint(1, 4)):
        secilenler = _secenekleri_sec(urun, rastgele)
        birim = urun.fiyat_kurus + sum(s.ek_fiyat_kurus for s in secilenler)
        adet = 1 if rastgele.random() < 0.8 else 2
        hazir = zaman + timedelta(minutes=urun.hazirlik_dk)
        kalemler.append(
            SiparisKalemi(
                oturum_id=oturum.id, masa_id=oturum.masa_id, urun_id=urun.id, urun_adi=urun.ad,
                birim_fiyat_kurus=birim, adet=adet, tutar_kurus=birim * adet,
                secenekler=[{"id": s.id, "grup": s.grup, "ad": s.ad,
                             "ek_fiyat_kurus": s.ek_fiyat_kurus} for s in secilenler],
                durum="servis_edildi", olusturma=zaman, durum_zamani=hazir + timedelta(minutes=2),
                hazirlaniyor_zamani=zaman + timedelta(minutes=2), hazir_zamani=hazir,
                servis_zamani=hazir + timedelta(minutes=2),
            )
        )
    toplam = sum(k.tutar_kurus for k in kalemler)
    db.add(Siparis(oturum_id=oturum.id, masa_id=oturum.masa_id, kaynak="musteri",
                   toplam_kurus=toplam, olusturma=zaman, kalemler=kalemler))
    return toplam


def demo_gecmisi_yukle(db: Session, ziyaret_sayisi: int = 42, tohum: int = 42) -> int:
    """Bugünün geçmiş saatlerine dağılmış, ödenmiş ve kapanmış uydurma ziyaretler ekler."""
    rastgele = random.Random(tohum)
    simdi_yerel = datetime.now(ayarlar().bolge)
    gun_basi = simdi_yerel.replace(hour=0, minute=0, second=0, microsecond=0)
    bitis = simdi_yerel - timedelta(minutes=75)
    adaylar = [
        gun_basi + timedelta(minutes=dakika)
        for dakika in range(9 * 60, 24 * 60, 5)
        if gun_basi + timedelta(minutes=dakika) < bitis
    ]
    if not adaylar:
        log.info("Bugün için geçmiş saat yok; demo geçmişi eklenmedi")
        return 0

    urunler = list(db.scalars(select(Urun).where(Urun.aktif)).all())
    populerlik = _populerlik_haritasi()
    agirliklar = [populerlik.get(u.ad, 2) for u in urunler]
    masalar = list(db.scalars(select(Masa).where(Masa.aktif)).all())
    garson = db.scalar(select(Kullanici).where(Kullanici.rol == "garson"))
    zaman_agirliklari = [SAAT_AGIRLIKLARI.get(t.hour, 1) for t in adaylar]

    for baslangic in sorted(rastgele.choices(adaylar, weights=zaman_agirliklari, k=ziyaret_sayisi)):
        oturum = MasaOturumu(
            masa_id=rastgele.choice(masalar).id, durum="kapali", kisi_sayisi=rastgele.randint(1, 5),
            acan_kullanici_id=garson.id if garson else None, acilis=baslangic,
            kapanis=baslangic + timedelta(minutes=58),
            kapatan_kullanici_id=garson.id if garson else None,
        )
        db.add(oturum)
        db.flush()
        toplam = _gecmis_siparis(db, oturum, baslangic + timedelta(minutes=3), urunler,
                                 agirliklar, rastgele)
        if rastgele.random() < 0.45:
            toplam += _gecmis_siparis(db, oturum, baslangic + timedelta(minutes=24), urunler,
                                      agirliklar, rastgele)
        db.add(Odeme(oturum_id=oturum.id, tutar_kurus=toplam,
                     yontem=rastgele.choice(("kart", "kart", "nakit")),
                     olusturma=baslangic + timedelta(minutes=55)))
    db.commit()
    log.info("Demo geçmişi: %d ziyaret eklendi", ziyaret_sayisi)
    return ziyaret_sayisi


def main(argumanlar: list[str] | None = None) -> None:
    loglari_ayarla(ayarlar().log_seviyesi)
    ayristirici = argparse.ArgumentParser(description="Örnek veri yükler")
    ayristirici.add_argument("--bossa", action="store_true", help="Yalnızca veritabanı boşsa yükle")
    ayristirici.add_argument("--sifirla", action="store_true", help="Bütün verileri silip baştan yükle")
    ayristirici.add_argument("--demo", action="store_true", help="Bugüne dağılmış geçmiş siparişler ekle")
    secenekler = ayristirici.parse_args(argumanlar)

    with vt_oturumu() as db:
        if secenekler.bossa and not bos_mu(db):
            log.info("Veritabanında veri var; örnek veri yüklenmedi")
            return
        if secenekler.sifirla:
            sifirla(db)
        temel_veriyi_yukle(db)
        if secenekler.demo:
            demo_gecmisi_yukle(db)


if __name__ == "__main__":
    main()
