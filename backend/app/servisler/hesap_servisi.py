"""Hesap, bölme ve ödeme.

Kurallar:
- Hesap toplamı = oturumdaki bütün kalemler; kalan = toplam - ödenen.
- Eşit bölme kalan tutarı böler; kuruş farkı son kişiye eklenir.
- Kalem bazında bölme, ödeme başlamadan yapılır; atanmayan kalemler son kişiye eklenir.
- Parçaların toplamı her zaman bölünen tutara eşittir.
- Ödemesi tamamlanmamış masa kapatılamaz (masa_servisi.masa_kapat).
Aynı oturumdaki bütün para işlemleri oturum satırı kilitlenerek sırayla yapılır.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.alan.para import BolmeHatasi, esit_bol, kalem_bazinda_bol, kurus_cevir, tl, tl_metni
from app.alan.para import HesapKalemi as BolmeKalemi
from app.ayarlar import ayarlar
from app.guvenlik.yetki import Kimlik
from app.hatalar import bulunamadi, cakisma, islenemez
from app.modeller import HesapBolme, HesapParcasi, MasaOturumu, Odeme, SiparisKalemi
from app.olaylar import olay_yayinla
from app.sayfalama import SayfaIstegi, sayfala, sayfali_yanit
from app.semalar.hesap import (
    HesapBolIstegi,
    HesapKalemi,
    HesapOturumu,
    HesapYaniti,
    OdemeIstegi,
    OdemeYaniti,
)
from app.servisler.donusum import bolme_yaniti, odeme_yaniti
from app.servisler.ortak import (
    aktif_bolmeyi_kapat,
    hesap_toplamlari,
    masa_adlari,
    oturum_bul,
    oturum_erisimi,
)


def _aktif_bolme(db: Session, oturum_id: int) -> HesapBolme | None:
    return db.scalar(
        select(HesapBolme).where(HesapBolme.oturum_id == oturum_id, HesapBolme.aktif.is_(True))
    )


def _hesap_yaniti(db: Session, oturum: MasaOturumu) -> HesapYaniti:
    kalemler = db.scalars(
        select(SiparisKalemi).where(SiparisKalemi.oturum_id == oturum.id).order_by(SiparisKalemi.id)
    ).all()
    odemeler = db.scalars(
        select(Odeme).where(Odeme.oturum_id == oturum.id).order_by(Odeme.id)
    ).all()
    toplam = sum(k.tutar_kurus for k in kalemler)
    odenen = sum(o.tutar_kurus for o in odemeler)
    bolme = _aktif_bolme(db, oturum.id)
    odenen_parcalar = {o.parca_id for o in odemeler if o.parca_id is not None}
    return HesapYaniti(
        oturum=HesapOturumu(
            id=oturum.id,
            masa_id=oturum.masa_id,
            masa_ad=masa_adlari(db, [oturum.masa_id]).get(oturum.masa_id, ""),
            durum=oturum.durum,
            kisi_sayisi=oturum.kisi_sayisi,
            acilis=oturum.acilis,
            kapanis=oturum.kapanis,
        ),
        toplam=tl(toplam),
        toplam_kurus=toplam,
        odenen=tl(odenen),
        odenen_kurus=odenen,
        kalan=tl(toplam - odenen),
        kalan_kurus=toplam - odenen,
        kalemler=[
            HesapKalemi(
                id=k.id,
                urun_adi=k.urun_adi,
                adet=k.adet,
                birim_fiyat=tl(k.birim_fiyat_kurus),
                birim_fiyat_kurus=k.birim_fiyat_kurus,
                tutar=tl(k.tutar_kurus),
                tutar_kurus=k.tutar_kurus,
                durum=k.durum,
                secenekler=k.secenekler or [],
            )
            for k in kalemler
        ],
        aktif_bolme=bolme_yaniti(bolme, odenen_parcalar) if bolme else None,
        odemeler=[odeme_yaniti(o) for o in odemeler],
    )


def _hesap_olayi(oturum: MasaOturumu) -> None:
    olay_yayinla("hesap_guncellendi", {"oturum_id": oturum.id}, masa_id=oturum.masa_id)


def hesap_ozeti(db: Session, oturum_id: int, kimlik: Kimlik) -> HesapYaniti:
    oturum = oturum_bul(db, oturum_id)
    oturum_erisimi(oturum, kimlik)
    return _hesap_yaniti(db, oturum)


def _kalem_parcalari(
    db: Session, oturum_id: int, istek: HesapBolIstegi
) -> list[tuple[int, list[dict[str, int]] | None]]:
    kalemler = {
        k.id: BolmeKalemi(birim_fiyat_kurus=k.birim_fiyat_kurus, adet=k.adet)
        for k in db.scalars(select(SiparisKalemi).where(SiparisKalemi.oturum_id == oturum_id))
    }
    atamalar = [[(a.kalem_id, a.adet) for a in parca.kalemler] for parca in istek.parcalar or []]
    try:
        sonuc = kalem_bazinda_bol(kalemler, atamalar)
    except BolmeHatasi as hata:
        raise islenemez(f"Geçersiz istek — {hata}") from hata
    return [
        (p.tutar_kurus, [{"kalem_id": k, "adet": a} for k, a in p.kalemler]) for p in sonuc
    ]


def hesabi_bol(db: Session, oturum_id: int, istek: HesapBolIstegi, kimlik: Kimlik) -> HesapYaniti:
    oturum = oturum_bul(db, oturum_id, kilitle=True)
    oturum_erisimi(oturum, kimlik)
    if oturum.durum != "acik":
        raise cakisma("Kapalı masanın hesabı bölünemez")
    azami_kisi = ayarlar().hesap_maks_kisi
    parca_sayisi = istek.kisi_sayisi if istek.yontem == "esit" else len(istek.parcalar or [])
    if (parca_sayisi or 0) > azami_kisi:
        raise islenemez(f"Geçersiz istek — hesap en fazla {azami_kisi} kişiye bölünebilir")

    toplam, odenen = hesap_toplamlari(db, oturum.id)
    kalan = toplam - odenen
    if kalan <= 0:
        raise cakisma("Bölünecek tutar yok; hesap tamamen ödendi")

    if istek.yontem == "esit":
        parcalar: list[tuple[int, list[dict[str, int]] | None]] = [
            (tutar, None) for tutar in esit_bol(kalan, istek.kisi_sayisi or 1)
        ]
    else:
        if odenen > 0:
            raise cakisma(
                "Ödeme başladıktan sonra hesap kalem bazında bölünemez; kalan tutarı eşit bölebilirsiniz"
            )
        parcalar = _kalem_parcalari(db, oturum.id, istek)

    aktif_bolmeyi_kapat(db, oturum.id)
    db.add(
        HesapBolme(
            oturum_id=oturum.id,
            yontem=istek.yontem,
            tutar_kurus=kalan,
            kisi_sayisi=len(parcalar),
            parcalar=[
                HesapParcasi(sira=sira, tutar_kurus=tutar, kalemler=kalemler)
                for sira, (tutar, kalemler) in enumerate(parcalar, start=1)
            ],
        )
    )
    db.commit()
    _hesap_olayi(oturum)
    return _hesap_yaniti(db, oturum)


def bolmeyi_iptal_et(db: Session, oturum_id: int, kimlik: Kimlik) -> HesapYaniti:
    oturum = oturum_bul(db, oturum_id, kilitle=True)
    oturum_erisimi(oturum, kimlik)
    if not aktif_bolmeyi_kapat(db, oturum.id):
        raise bulunamadi("Bu masada aktif bir hesap bölmesi yok")
    db.commit()
    _hesap_olayi(oturum)
    return _hesap_yaniti(db, oturum)


def _parca_tutari(db: Session, oturum: MasaOturumu, istek: OdemeIstegi, istenen: int | None) -> int:
    parca = db.get(HesapParcasi, istek.parca_id)
    bolme = db.get(HesapBolme, parca.bolme_id) if parca else None
    if parca is None or bolme is None or bolme.oturum_id != oturum.id:
        raise bulunamadi("Hesap parçası bulunamadı")
    if not bolme.aktif:
        raise cakisma("Bu bölme artık geçerli değil (hesap değişti); hesabı yeniden bölün")
    if db.scalar(select(Odeme.id).where(Odeme.parca_id == parca.id)):
        raise cakisma(f"{parca.sira}. parça zaten ödendi")
    if parca.tutar_kurus == 0:
        raise cakisma(f"{parca.sira}. parçanın ödenecek tutarı yok")
    if istenen is not None and istenen != parca.tutar_kurus:
        raise islenemez(
            f"Geçersiz istek — tutar: bu parçanın tutarı {tl_metni(parca.tutar_kurus)} TL"
        )
    return parca.tutar_kurus


def odeme_al(db: Session, oturum_id: int, istek: OdemeIstegi, kimlik: Kimlik) -> OdemeYaniti:
    oturum = oturum_bul(db, oturum_id, kilitle=True)
    oturum_erisimi(oturum, kimlik)
    if oturum.durum != "acik":
        raise cakisma("Kapalı masaya ödeme alınamaz")
    toplam, odenen = hesap_toplamlari(db, oturum.id)
    kalan = toplam - odenen
    if kalan <= 0:
        raise cakisma("Ödenecek tutar yok; hesap tamamen ödendi")

    istenen = kurus_cevir(istek.tutar) if istek.tutar is not None else None
    if istek.parca_id is not None:
        tutar = _parca_tutari(db, oturum, istek, istenen)
    else:
        if _aktif_bolme(db, oturum.id) is not None:
            raise cakisma(
                "Hesap bölünmüş; ödemeyi bir parça seçerek yapın ya da bölmeyi iptal edin"
            )
        tutar = kalan if istenen is None else istenen
        if tutar <= 0:
            raise islenemez("Geçersiz istek — tutar: 0'dan büyük olmalı")
    if tutar > kalan:
        raise cakisma(f"Ödeme kalan tutarı aşıyor; kalan {tl_metni(kalan)} TL")

    odeme = Odeme(
        oturum_id=oturum.id,
        parca_id=istek.parca_id,
        tutar_kurus=tutar,
        yontem=istek.yontem,
        alan_kullanici_id=kimlik.kullanici_id,
    )
    db.add(odeme)
    try:
        db.commit()
    except IntegrityError as hata:  # aynı parçaya eşzamanlı ikinci ödeme
        db.rollback()
        raise cakisma("Bu parça zaten ödendi") from hata

    yanit = odeme_yaniti(odeme)
    olay_yayinla(
        "odeme_alindi",
        {
            "odeme": yanit.model_dump(mode="json"),
            "masa_ad": masa_adlari(db, [oturum.masa_id]).get(oturum.masa_id, ""),
            "kalan_kurus": kalan - tutar,
        },
        masa_id=oturum.masa_id,
    )
    _hesap_olayi(oturum)
    return yanit


def odemeleri_listele(
    db: Session, oturum_id: int, sayfa: SayfaIstegi, kimlik: Kimlik
) -> dict[str, Any]:
    oturum = oturum_bul(db, oturum_id)
    oturum_erisimi(oturum, kimlik)
    odemeler, toplam = sayfala(
        db, select(Odeme).where(Odeme.oturum_id == oturum.id).order_by(Odeme.id), sayfa
    )
    return sayfali_yanit([odeme_yaniti(o) for o in odemeler], toplam, sayfa)
