"""Servislerin ortak sorguları: masa/oturum bulma, kilitleme ve hesap toplamları."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.guvenlik.yetki import Kimlik
from app.hatalar import bulunamadi, yetki_yok
from app.modeller import HesapBolme, Masa, MasaOturumu, Odeme, SiparisKalemi


def masa_bul(db: Session, masa_id: int, *, kilitle: bool = False) -> Masa:
    sorgu = select(Masa).where(Masa.id == masa_id)
    if kilitle:
        sorgu = sorgu.with_for_update()
    masa = db.scalar(sorgu)
    if masa is None or not masa.aktif:
        raise bulunamadi("Masa bulunamadı")
    return masa


def acik_oturum(db: Session, masa_id: int, *, kilitle: bool = False) -> MasaOturumu | None:
    sorgu = select(MasaOturumu).where(
        MasaOturumu.masa_id == masa_id, MasaOturumu.durum == "acik"
    )
    if kilitle:
        sorgu = sorgu.with_for_update()
    return db.scalar(sorgu)


def oturum_bul(db: Session, oturum_id: int, *, kilitle: bool = False) -> MasaOturumu:
    """Oturumu bulur. kilitle=True ise satırı kilitler: aynı oturumdaki sipariş, bölme,
    ödeme ve kapatma işlemleri sırayla çalışır, eşzamanlı istekler birbirini ezmez."""
    sorgu = select(MasaOturumu).where(MasaOturumu.id == oturum_id)
    if kilitle:
        sorgu = sorgu.with_for_update()
    oturum = db.scalar(sorgu)
    if oturum is None:
        raise bulunamadi("Masa oturumu bulunamadı")
    return oturum


def oturum_erisimi(oturum: MasaOturumu, kimlik: Kimlik) -> None:
    """Müşteri yalnızca kendi masasının oturumuna erişebilir."""
    if kimlik.musteri_mi and oturum.masa_id != kimlik.masa_id:
        raise yetki_yok("Bu masanın hesabına erişemezsiniz")


def masa_adlari(db: Session, masa_idleri: Iterable[int]) -> dict[int, str]:
    idler = set(masa_idleri)
    if not idler:
        return {}
    return dict(db.execute(select(Masa.id, Masa.ad).where(Masa.id.in_(idler))).tuples().all())


def hesap_toplamlari(db: Session, oturum_id: int) -> tuple[int, int]:
    """(toplam, ödenen) kuruş."""
    toplam = db.scalar(
        select(func.coalesce(func.sum(SiparisKalemi.tutar_kurus), 0)).where(
            SiparisKalemi.oturum_id == oturum_id
        )
    )
    odenen = db.scalar(
        select(func.coalesce(func.sum(Odeme.tutar_kurus), 0)).where(Odeme.oturum_id == oturum_id)
    )
    return int(toplam or 0), int(odenen or 0)


def toplu_hesap_toplamlari(db: Session, oturum_idleri: list[int]) -> dict[int, tuple[int, int]]:
    if not oturum_idleri:
        return {}
    toplamlar = dict(
        db.execute(
            select(SiparisKalemi.oturum_id, func.sum(SiparisKalemi.tutar_kurus))
            .where(SiparisKalemi.oturum_id.in_(oturum_idleri))
            .group_by(SiparisKalemi.oturum_id)
        ).tuples().all()
    )
    odenenler = dict(
        db.execute(
            select(Odeme.oturum_id, func.sum(Odeme.tutar_kurus))
            .where(Odeme.oturum_id.in_(oturum_idleri))
            .group_by(Odeme.oturum_id)
        ).tuples().all()
    )
    return {i: (int(toplamlar.get(i, 0)), int(odenenler.get(i, 0))) for i in oturum_idleri}


def kalem_durum_sayilari(db: Session, oturum_idleri: list[int]) -> dict[int, dict[str, int]]:
    sonuc: dict[int, dict[str, int]] = {i: {} for i in oturum_idleri}
    if not oturum_idleri:
        return sonuc
    satirlar = db.execute(
        select(SiparisKalemi.oturum_id, SiparisKalemi.durum, func.sum(SiparisKalemi.adet))
        .where(SiparisKalemi.oturum_id.in_(oturum_idleri))
        .group_by(SiparisKalemi.oturum_id, SiparisKalemi.durum)
    ).tuples()
    for oturum_id, durum, adet in satirlar:
        sonuc[oturum_id][durum] = int(adet)
    return sonuc


def aktif_bolmeyi_kapat(db: Session, oturum_id: int) -> bool:
    """Hesap değiştiğinde (yeni sipariş, kapanış) eski bölme geçersiz olur."""
    sonuc = db.execute(
        update(HesapBolme)
        .where(HesapBolme.oturum_id == oturum_id, HesapBolme.aktif.is_(True))
        .values(aktif=False)
    )
    return bool(sonuc.rowcount)
