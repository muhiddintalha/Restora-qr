"""Veritabanı nesnelerini API yanıtlarına çevirir (para alanları hem TL hem kuruş)."""

from __future__ import annotations

from app.alan.kalem_durumu import ETIKETLER
from app.alan.para import tl
from app.modeller import (
    Bildirim,
    HesapBolme,
    MasaOturumu,
    Odeme,
    Siparis,
    SiparisKalemi,
    Urun,
    UrunSecenegi,
)
from app.semalar.hesap import BolmeYaniti, OdemeYaniti, ParcaYaniti
from app.semalar.masa import OturumYaniti
from app.semalar.menu import SecenekYaniti, UrunYaniti
from app.semalar.rapor import BildirimYaniti
from app.semalar.siparis import KalemYaniti, SecimYaniti, SiparisYaniti


def secenek_yaniti(secenek: UrunSecenegi) -> SecenekYaniti:
    return SecenekYaniti(
        id=secenek.id,
        urun_id=secenek.urun_id,
        grup=secenek.grup,
        ad=secenek.ad,
        ek_fiyat=tl(secenek.ek_fiyat_kurus),
        ek_fiyat_kurus=secenek.ek_fiyat_kurus,
        tek_secim=secenek.tek_secim,
        sira=secenek.sira,
        aktif=secenek.aktif,
    )


def urun_yaniti(urun: Urun) -> UrunYaniti:
    return UrunYaniti(
        id=urun.id,
        kategori_id=urun.kategori_id,
        ad=urun.ad,
        aciklama=urun.aciklama,
        fiyat=tl(urun.fiyat_kurus),
        fiyat_kurus=urun.fiyat_kurus,
        hazirlik_dk=urun.hazirlik_dk,
        tukendi=urun.tukendi,
        aktif=urun.aktif,
        gorsel=urun.gorsel,
        sira=urun.sira,
        secenekler=[secenek_yaniti(s) for s in urun.secenekler if s.aktif],
    )


def kalem_yaniti(
    kalem: SiparisKalemi, masa_ad: str, siparis_notu: str | None = None
) -> KalemYaniti:
    return KalemYaniti(
        id=kalem.id,
        siparis_id=kalem.siparis_id,
        masa_id=kalem.masa_id,
        masa_ad=masa_ad,
        urun_id=kalem.urun_id,
        urun_adi=kalem.urun_adi,
        adet=kalem.adet,
        birim_fiyat=tl(kalem.birim_fiyat_kurus),
        birim_fiyat_kurus=kalem.birim_fiyat_kurus,
        tutar=tl(kalem.tutar_kurus),
        tutar_kurus=kalem.tutar_kurus,
        secenekler=[
            SecimYaniti(
                id=s["id"],
                grup=s["grup"],
                ad=s["ad"],
                ek_fiyat=tl(s["ek_fiyat_kurus"]),
                ek_fiyat_kurus=s["ek_fiyat_kurus"],
            )
            for s in (kalem.secenekler or [])
        ],
        notu=kalem.notu,
        siparis_notu=siparis_notu,
        durum=kalem.durum,
        durum_etiketi=ETIKETLER[kalem.durum],
        durum_zamani=kalem.durum_zamani,
        olusturma=kalem.olusturma,
    )


def siparis_yaniti(siparis: Siparis, masa_ad: str) -> SiparisYaniti:
    return SiparisYaniti(
        id=siparis.id,
        oturum_id=siparis.oturum_id,
        masa_id=siparis.masa_id,
        masa_ad=masa_ad,
        kaynak=siparis.kaynak,
        notu=siparis.notu,
        toplam=tl(siparis.toplam_kurus),
        toplam_kurus=siparis.toplam_kurus,
        tahmini_hazirlik_dk=siparis.tahmini_hazirlik_dk,
        kuyruktaki_kalem=siparis.kuyruktaki_kalem,
        olusturma=siparis.olusturma,
        kalemler=[kalem_yaniti(k, masa_ad, siparis.notu) for k in siparis.kalemler],
    )


def oturum_yaniti(oturum: MasaOturumu) -> OturumYaniti:
    return OturumYaniti.model_validate(oturum)


def bolme_yaniti(bolme: HesapBolme, odenen_parcalar: set[int]) -> BolmeYaniti:
    return BolmeYaniti(
        id=bolme.id,
        yontem=bolme.yontem,
        kisi_sayisi=bolme.kisi_sayisi,
        tutar=tl(bolme.tutar_kurus),
        tutar_kurus=bolme.tutar_kurus,
        olusturma=bolme.olusturma,
        parcalar=[
            ParcaYaniti(
                id=p.id,
                sira=p.sira,
                tutar=tl(p.tutar_kurus),
                tutar_kurus=p.tutar_kurus,
                odendi=p.id in odenen_parcalar or p.tutar_kurus == 0,
                kalemler=p.kalemler,
            )
            for p in bolme.parcalar
        ],
    )


def odeme_yaniti(odeme: Odeme) -> OdemeYaniti:
    return OdemeYaniti(
        id=odeme.id,
        oturum_id=odeme.oturum_id,
        parca_id=odeme.parca_id,
        tutar=tl(odeme.tutar_kurus),
        tutar_kurus=odeme.tutar_kurus,
        yontem=odeme.yontem,
        olusturma=odeme.olusturma,
    )


def bildirim_yaniti(bildirim: Bildirim) -> BildirimYaniti:
    return BildirimYaniti(
        id=bildirim.id,
        tur=bildirim.tur,
        baslik=bildirim.baslik,
        icerik=bildirim.icerik or {},
        masa_id=bildirim.masa_id,
        siparis_id=bildirim.siparis_id,
        is_id=bildirim.is_id,
        olusturma=bildirim.olusturma,
    )
