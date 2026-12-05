"""Sipariş verme ve listeleme."""

from __future__ import annotations

from collections import Counter
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ayarlar import ayarlar
from app.guvenlik import MUSTERI
from app.guvenlik.istek_siniri import siparis_sinirini_uygula
from app.guvenlik.yetki import Kimlik
from app.hatalar import bulunamadi, cakisma, islenemez
from app.kuyruk import is_ekle
from app.modeller import MasaOturumu, Siparis, SiparisKalemi, Urun
from app.olaylar import olay_yayinla
from app.sayfalama import SayfaIstegi, sayfala, sayfali_yanit
from app.semalar.siparis import KalemIstegi, SiparisIstegi, SiparisYaniti
from app.servisler.donusum import siparis_yaniti
from app.servisler.ortak import acik_oturum, aktif_bolmeyi_kapat, masa_adlari, masa_bul


def _sinirlari_dogrula(istek: SiparisIstegi) -> None:
    a = ayarlar()
    if len(istek.kalemler) > a.siparis_maks_kalem:
        raise islenemez(f"Geçersiz istek — kalemler: en fazla {a.siparis_maks_kalem} kalem olabilir")
    for sira, kalem in enumerate(istek.kalemler):
        if kalem.adet > a.siparis_maks_adet:
            raise islenemez(
                f"Geçersiz istek — kalemler.{sira}.adet: en fazla {a.siparis_maks_adet} olmalı"
            )
        if len(set(kalem.secenek_idleri)) != len(kalem.secenek_idleri):
            raise islenemez(
                f"Geçersiz istek — kalemler.{sira}.secenek_idleri: aynı seçenek iki kez seçilemez"
            )


def _kalem_olustur(
    urun: Urun, istek: KalemIstegi, sira: int, oturum: MasaOturumu
) -> SiparisKalemi:
    secenekler = {s.id: s for s in urun.secenekler if s.aktif}
    secilenler = []
    for secenek_id in istek.secenek_idleri:
        secenek = secenekler.get(secenek_id)
        if secenek is None:
            raise islenemez(
                f"Geçersiz istek — kalemler.{sira}.secenek_idleri: {secenek_id} numaralı "
                f"seçenek '{urun.ad}' ürününe ait değil"
            )
        secilenler.append(secenek)
    for grup, sayi in Counter(s.grup for s in secilenler if s.tek_secim).items():
        if sayi > 1:
            raise islenemez(
                f"Geçersiz istek — kalemler.{sira}: '{grup}' grubundan yalnızca bir seçim yapılabilir"
            )
    birim = urun.fiyat_kurus + sum(s.ek_fiyat_kurus for s in secilenler)
    return SiparisKalemi(
        oturum_id=oturum.id,
        masa_id=oturum.masa_id,
        urun_id=urun.id,
        urun_adi=urun.ad,
        birim_fiyat_kurus=birim,
        adet=istek.adet,
        tutar_kurus=birim * istek.adet,
        secenekler=[
            {"id": s.id, "grup": s.grup, "ad": s.ad, "ek_fiyat_kurus": s.ek_fiyat_kurus}
            for s in secilenler
        ],
        notu=istek.notu,
    )


def siparis_olustur(
    db: Session, *, masa_id: int, istek: SiparisIstegi, kaynak: str, kullanici_id: int | None
) -> SiparisYaniti:
    _sinirlari_dogrula(istek)
    masa = masa_bul(db, masa_id)
    # Oturum satırı kilitlenir: masa kapatılırken gelen sipariş ile kapatma sırayla işlenir.
    oturum = acik_oturum(db, masa_id, kilitle=True)
    if oturum is None:
        raise cakisma(
            f"{masa.ad} için açık oturum yok; garson masayı açmadan sipariş verilemez"
        )
    if kaynak == MUSTERI:  # personel siparişi sayılmaz: müşterinin sık isteği garsonu engellemez
        siparis_sinirini_uygula(oturum.id)

    urun_idleri = {k.urun_id for k in istek.kalemler}
    # FOR SHARE: siparişle aynı anda "tükendi" işaretlenirse ikisi sırayla işlenir.
    urunler = {
        u.id: u
        for u in db.scalars(
            select(Urun).where(Urun.id.in_(urun_idleri)).with_for_update(read=True)
        )
    }
    eksikler = sorted(i for i in urun_idleri if i not in urunler or not urunler[i].aktif)
    if eksikler:
        raise bulunamadi(f"Ürün bulunamadı: {', '.join(map(str, eksikler))}")
    tukenenler = sorted({u.ad for u in urunler.values() if u.tukendi})
    if tukenenler:
        raise cakisma(f"Tükenen ürün sipariş edilemez: {', '.join(tukenenler)}")

    kalemler = [
        _kalem_olustur(urunler[k.urun_id], k, sira, oturum)
        for sira, k in enumerate(istek.kalemler)
    ]
    siparis = Siparis(
        oturum_id=oturum.id,
        masa_id=masa_id,
        kaynak=kaynak,
        olusturan_kullanici_id=kullanici_id,
        notu=istek.notu,
        toplam_kurus=sum(k.tutar_kurus for k in kalemler),
        kalemler=kalemler,
    )
    db.add(siparis)
    bolme_iptal = aktif_bolmeyi_kapat(db, oturum.id)  # hesap değişti, eski bölme geçersiz
    db.commit()

    yanit = siparis_yaniti(siparis, masa.ad)
    olay_yayinla("siparis_olustu", {"siparis": yanit.model_dump(mode="json")}, masa_id=masa_id)
    olay_yayinla(
        "hesap_guncellendi", {"oturum_id": oturum.id, "bolme_iptal": bolme_iptal}, masa_id=masa_id
    )
    is_ekle(
        "app.isler.tahmin.hazirlik_tahmini_uret",
        siparis.id,
        aciklama=f"Hazırlık tahmini · sipariş #{siparis.id}",
    )
    return yanit


def siparisleri_listele(
    db: Session, sayfa: SayfaIstegi, *, masa_id: int | None = None, oturum_id: int | None = None
) -> dict[str, Any]:
    sorgu = select(Siparis).order_by(Siparis.id.desc())
    if masa_id is not None:
        sorgu = sorgu.where(Siparis.masa_id == masa_id)
    if oturum_id is not None:
        sorgu = sorgu.where(Siparis.oturum_id == oturum_id)
    siparisler, toplam = sayfala(db, sorgu, sayfa)
    adlar = masa_adlari(db, (s.masa_id for s in siparisler))
    return sayfali_yanit(
        [siparis_yaniti(s, adlar.get(s.masa_id, "")) for s in siparisler], toplam, sayfa
    )


def musteri_siparisleri(db: Session, sayfa: SayfaIstegi, kimlik: Kimlik) -> dict[str, Any]:
    """Müşteri yalnızca masasının açık oturumundaki siparişleri görür."""
    oturum = acik_oturum(db, kimlik.masa_id or 0)
    if oturum is None:
        return sayfali_yanit([], 0, sayfa)
    return siparisleri_listele(db, sayfa, oturum_id=oturum.id)


def siparis_getir(db: Session, siparis_id: int, kimlik: Kimlik) -> SiparisYaniti:
    siparis = db.get(Siparis, siparis_id)
    if siparis is None or (kimlik.musteri_mi and siparis.masa_id != kimlik.masa_id):
        raise bulunamadi("Sipariş bulunamadı")
    return siparis_yaniti(siparis, masa_adlari(db, [siparis.masa_id]).get(siparis.masa_id, ""))
