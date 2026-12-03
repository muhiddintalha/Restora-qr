"""Arka plan işi: siparişin kuyruktaki konumuna göre hazırlık süresi tahmini."""

from __future__ import annotations

import math
from typing import Any

from rq import get_current_job
from sqlalchemy import func, select

from app.alan.kalem_durumu import KUYRUK_DURUMLARI
from app.alan.tahmin import hazirlik_tahmini_dk
from app.ayarlar import ayarlar
from app.modeller import Bildirim, Siparis, SiparisKalemi
from app.olaylar import olay_yayinla
from app.servisler.donusum import bildirim_yaniti
from app.servisler.ortak import masa_adlari
from app.veritabani import vt_oturumu


def hazirlik_tahmini_uret(siparis_id: int) -> dict[str, Any]:
    a = ayarlar()
    with vt_oturumu() as db:
        siparis = db.get(Siparis, siparis_id)
        if siparis is None:
            return {"siparis_id": siparis_id, "durum": "siparis_bulunamadi"}
        # Bu siparişin önündeki ve kendisindeki, henüz hazır olmamış kalem adedi
        kuyruktaki = int(
            db.scalar(
                select(func.coalesce(func.sum(SiparisKalemi.adet), 0)).where(
                    SiparisKalemi.durum.in_(KUYRUK_DURUMLARI),
                    SiparisKalemi.siparis_id <= siparis_id,
                )
            )
            or 0
        )
        dakika = round(
            hazirlik_tahmini_dk(
                kuyruktaki,
                taban_dk=a.tahmin_taban_dk,
                kalem_basi_dk=a.tahmin_kalem_basi_dk,
                kapasite=a.mutfak_kapasitesi,
            ),
            1,
        )
        siparis.tahmini_hazirlik_dk = dakika
        siparis.kuyruktaki_kalem = kuyruktaki
        masa_ad = masa_adlari(db, [siparis.masa_id]).get(siparis.masa_id, "")
        is_ = get_current_job()
        bildirim = Bildirim(
            tur="hazirlik_tahmini",
            baslik=f"{masa_ad} · sipariş #{siparis_id} için tahmini hazırlık {math.ceil(dakika)} dk",
            icerik={
                "siparis_id": siparis_id,
                "masa_ad": masa_ad,
                "tahmini_dk": dakika,
                "kuyruktaki_kalem": kuyruktaki,
            },
            masa_id=siparis.masa_id,
            siparis_id=siparis_id,
            is_id=is_.id if is_ else None,
        )
        db.add(bildirim)
        db.commit()
        yanit = bildirim_yaniti(bildirim)

    sonuc = {"siparis_id": siparis_id, "tahmini_dk": dakika, "kuyruktaki_kalem": kuyruktaki}
    olay_yayinla("hazirlik_tahmini", sonuc, masa_id=yanit.masa_id)
    olay_yayinla("bildirim", {"bildirim": yanit.model_dump(mode="json")}, masa_id=yanit.masa_id)
    return sonuc
