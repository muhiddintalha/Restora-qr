"""Arka plan işi: gün sonu raporu (toplam ciro ve sipariş sayısı)."""

from __future__ import annotations

from datetime import date
from typing import Any

from rq import get_current_job

from app.alan.para import tl_metni
from app.modeller import Bildirim
from app.olaylar import olay_yayinla
from app.servisler.donusum import bildirim_yaniti
from app.servisler.rapor_servisi import gun_sonu_hesapla
from app.veritabani import vt_oturumu


def gun_sonu_raporu_uret(tarih_iso: str) -> dict[str, Any]:
    tarih = date.fromisoformat(tarih_iso)
    with vt_oturumu() as db:
        rapor = gun_sonu_hesapla(db, tarih)
        is_ = get_current_job()
        bildirim = Bildirim(
            tur="gun_sonu_raporu",
            baslik=(
                f"Gün sonu raporu · {tarih:%d.%m.%Y} · {rapor['siparis_sayisi']} sipariş, "
                f"{tl_metni(rapor['toplam_ciro_kurus'])} TL ciro"
            ),
            icerik=rapor,
            is_id=is_.id if is_ else None,
        )
        db.add(bildirim)
        db.commit()
        yanit = bildirim_yaniti(bildirim)
    olay_yayinla("bildirim", {"bildirim": yanit.model_dump(mode="json")})
    return rapor
