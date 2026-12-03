"""Mutfak akışı: ekrandaki kalemler ve kalem durumu geçişleri."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.alan.kalem_durumu import EKRAN_DURUMLARI, GecersizDurumGecisi, gecisi_dogrula
from app.hatalar import bulunamadi, cakisma
from app.modeller import Siparis, SiparisKalemi
from app.olaylar import olay_yayinla
from app.sayfalama import SayfaIstegi, sayfala, sayfali_yanit
from app.semalar.siparis import KalemYaniti
from app.servisler.donusum import kalem_yaniti
from app.servisler.ortak import masa_adlari
from app.veritabani import simdi

_ZAMAN_ALANLARI = {
    "hazirlaniyor": "hazirlaniyor_zamani",
    "hazir": "hazir_zamani",
    "servis_edildi": "servis_zamani",
}


def _siparis_notlari(db: Session, siparis_idleri: set[int]) -> dict[int, str | None]:
    if not siparis_idleri:
        return {}
    return dict(
        db.execute(select(Siparis.id, Siparis.notu).where(Siparis.id.in_(siparis_idleri)))
        .tuples()
        .all()
    )


def aktif_kalemler(db: Session, sayfa: SayfaIstegi) -> dict[str, Any]:
    """Mutfak ekranındaki kalemler (servis edilenler ekranda görünmez), eskiden yeniye."""
    sorgu = (
        select(SiparisKalemi)
        .where(SiparisKalemi.durum.in_(EKRAN_DURUMLARI))
        .order_by(SiparisKalemi.id)
    )
    kalemler, toplam = sayfala(db, sorgu, sayfa)
    adlar = masa_adlari(db, (k.masa_id for k in kalemler))
    notlar = _siparis_notlari(db, {k.siparis_id for k in kalemler})
    return sayfali_yanit(
        [kalem_yaniti(k, adlar.get(k.masa_id, ""), notlar.get(k.siparis_id)) for k in kalemler],
        toplam,
        sayfa,
    )


def kalem_durumunu_degistir(db: Session, kalem_id: int, yeni_durum: str) -> KalemYaniti:
    kalem = db.get(SiparisKalemi, kalem_id)
    if kalem is None:
        raise bulunamadi("Sipariş kalemi bulunamadı")
    try:
        gecisi_dogrula(kalem.durum, yeni_durum)
    except GecersizDurumGecisi as hata:
        raise cakisma(str(hata)) from hata

    an = simdi()
    # Koşullu güncelleme: iki ekran aynı anda dokunursa yalnızca biri başarılı olur.
    sonuc = db.execute(
        update(SiparisKalemi)
        .where(SiparisKalemi.id == kalem_id, SiparisKalemi.durum == kalem.durum)
        .values(durum=yeni_durum, durum_zamani=an, **{_ZAMAN_ALANLARI[yeni_durum]: an})
        .execution_options(synchronize_session=False)
    )
    if sonuc.rowcount != 1:
        db.rollback()
        raise cakisma("Kalem bu sırada başka bir ekrandan güncellendi; ekran yenileniyor")
    db.commit()
    db.refresh(kalem)

    masa_ad = masa_adlari(db, [kalem.masa_id]).get(kalem.masa_id, "")
    notu = _siparis_notlari(db, {kalem.siparis_id}).get(kalem.siparis_id)
    yanit = kalem_yaniti(kalem, masa_ad, notu)
    olay_yayinla("kalem_guncellendi", {"kalem": yanit.model_dump(mode="json")}, masa_id=kalem.masa_id)
    return yanit
