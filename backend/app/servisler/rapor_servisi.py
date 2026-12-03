"""Raporlar: saatlik sipariş yoğunluğu, en çok satanlar ve gün sonu özeti.

Saatler restoranın yerel saatine (SAAT_DILIMI) göre gruplanır.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.alan.para import tl
from app.ayarlar import ayarlar
from app.modeller import MasaOturumu, Odeme, Siparis, SiparisKalemi, Urun


def bugun() -> date:
    return datetime.now(ayarlar().bolge).date()


def gun_araligi(tarih: date) -> tuple[datetime, datetime]:
    baslangic = datetime.combine(tarih, time.min, tzinfo=ayarlar().bolge)
    return baslangic, baslangic + timedelta(days=1)


def _en_cok_satanlar(db: Session, baslangic: datetime, bitis: datetime, adet: int) -> list[dict]:
    toplam_adet = func.sum(SiparisKalemi.adet)
    satirlar = db.execute(
        select(SiparisKalemi.urun_id, Urun.ad, toplam_adet, func.sum(SiparisKalemi.tutar_kurus))
        .join(Siparis, Siparis.id == SiparisKalemi.siparis_id)
        .join(Urun, Urun.id == SiparisKalemi.urun_id)
        .where(Siparis.olusturma >= baslangic, Siparis.olusturma < bitis)
        .group_by(SiparisKalemi.urun_id, Urun.ad)
        .order_by(toplam_adet.desc(), Urun.ad)
        .limit(adet)
    ).all()
    return [
        {"urun_id": u, "ad": ad, "adet": int(a), "ciro": tl(int(c)), "ciro_kurus": int(c)}
        for u, ad, a, c in satirlar
    ]


def satis_raporu_hesapla(db: Session, tarih: date) -> dict[str, Any]:
    a = ayarlar()
    baslangic, bitis = gun_araligi(tarih)
    ic = (
        select(
            func.extract("hour", func.timezone(a.saat_dilimi, Siparis.olusturma)).label("saat"),
            Siparis.toplam_kurus,
        )
        .where(Siparis.olusturma >= baslangic, Siparis.olusturma < bitis)
        .subquery()
    )
    satirlar = db.execute(
        select(ic.c.saat, func.count(), func.coalesce(func.sum(ic.c.toplam_kurus), 0)).group_by(
            ic.c.saat
        )
    ).all()
    saatler = {int(saat): (int(sayi), int(ciro)) for saat, sayi, ciro in satirlar}
    saatlik = [
        {
            "saat": saat,
            "etiket": f"{saat:02d}:00",
            "siparis_sayisi": saatler.get(saat, (0, 0))[0],
            "ciro": tl(saatler.get(saat, (0, 0))[1]),
            "ciro_kurus": saatler.get(saat, (0, 0))[1],
        }
        for saat in range(24)
    ]
    toplam_siparis = sum(s["siparis_sayisi"] for s in saatlik)
    toplam_ciro = sum(s["ciro_kurus"] for s in saatlik)
    return {
        "tarih": tarih.isoformat(),
        "saat_dilimi": a.saat_dilimi,
        "hesaplanma": datetime.now(UTC).isoformat(),
        "saatlik": saatlik,
        "en_cok_satanlar": _en_cok_satanlar(db, baslangic, bitis, 5),
        "ozet": {
            "siparis_sayisi": toplam_siparis,
            "ciro": tl(toplam_ciro),
            "ciro_kurus": toplam_ciro,
        },
    }


def gun_sonu_hesapla(db: Session, tarih: date) -> dict[str, Any]:
    baslangic, bitis = gun_araligi(tarih)
    siparis_sayisi, ciro = db.execute(
        select(func.count(Siparis.id), func.coalesce(func.sum(Siparis.toplam_kurus), 0)).where(
            Siparis.olusturma >= baslangic, Siparis.olusturma < bitis
        )
    ).one()
    tahsilat = db.scalar(
        select(func.coalesce(func.sum(Odeme.tutar_kurus), 0)).where(
            Odeme.olusturma >= baslangic, Odeme.olusturma < bitis
        )
    )
    satilan_kalem = db.scalar(
        select(func.coalesce(func.sum(SiparisKalemi.adet), 0))
        .join(Siparis, Siparis.id == SiparisKalemi.siparis_id)
        .where(Siparis.olusturma >= baslangic, Siparis.olusturma < bitis)
    )
    masa_oturumu = db.scalar(
        select(func.count(MasaOturumu.id)).where(
            MasaOturumu.acilis >= baslangic, MasaOturumu.acilis < bitis
        )
    )
    ortalama_hazirlik_sn = db.scalar(
        select(
            func.avg(func.extract("epoch", SiparisKalemi.hazir_zamani - SiparisKalemi.olusturma))
        ).where(
            SiparisKalemi.hazir_zamani.is_not(None),
            SiparisKalemi.olusturma >= baslangic,
            SiparisKalemi.olusturma < bitis,
        )
    )
    en_cok = _en_cok_satanlar(db, baslangic, bitis, 1)
    siparis_sayisi, ciro = int(siparis_sayisi), int(ciro)
    ortalama_sepet = ciro // siparis_sayisi if siparis_sayisi else 0
    return {
        "tarih": tarih.isoformat(),
        "siparis_sayisi": siparis_sayisi,
        "toplam_ciro": tl(ciro),
        "toplam_ciro_kurus": ciro,
        "tahsilat": tl(int(tahsilat or 0)),
        "tahsilat_kurus": int(tahsilat or 0),
        "satilan_kalem": int(satilan_kalem or 0),
        "masa_oturumu": int(masa_oturumu or 0),
        "ortalama_sepet": tl(ortalama_sepet),
        "ortalama_sepet_kurus": ortalama_sepet,
        "ortalama_hazirlik_dk": round(float(ortalama_hazirlik_sn) / 60, 1)
        if ortalama_hazirlik_sn
        else None,
        "en_cok_satan": en_cok[0] if en_cok else None,
        "hesaplanma": datetime.now(UTC).isoformat(),
    }
