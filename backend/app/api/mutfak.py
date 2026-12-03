"""Mutfak akışı: ekrandaki kalemler ve durum geçişleri."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.guvenlik import GARSON, MUTFAK, YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri
from app.semalar.ortak import hata_yanitlari
from app.semalar.siparis import DurumIstegi, KalemYaniti
from app.servisler import mutfak_servisi
from app.veritabani import vt

router = APIRouter(prefix="/api", tags=["Mutfak"], route_class=JsonRota)


@router.get(
    "/mutfak/kalemler",
    response_model=Sayfali[KalemYaniti],
    responses=hata_yanitlari(401, 403, 422),
    summary="Mutfak ekranındaki kalemler",
    description="alındı, hazırlanıyor ve hazır durumdaki kalemler; servis edilenler listelenmez.",
)
def mutfak_kalemleri(
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(MUTFAK, GARSON, YONETICI)),
) -> dict[str, Any]:
    return mutfak_servisi.aktif_kalemler(db, sayfa)


@router.patch(
    "/kalemler/{kalem_id}/durum",
    response_model=KalemYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422),
    summary="Kalem durumunu ilerlet",
    description=(
        "Sıra: alindi → hazirlaniyor → hazir → servis_edildi. Yalnızca bir sonraki duruma "
        "geçilebilir; geriye dönüş (ör. hazır → hazırlanıyor, T3), atlama ya da aynı duruma "
        "geçiş 409 döner."
    ),
)
def kalem_durumu(
    kalem_id: int,
    govde: DurumIstegi,
    db: Session = Depends(vt),
    _: Kimlik = Depends(rol_gerekli(MUTFAK, GARSON, YONETICI)),
) -> KalemYaniti:
    return mutfak_servisi.kalem_durumunu_degistir(db, kalem_id, govde.durum)
