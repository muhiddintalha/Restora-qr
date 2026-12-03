"""Hesap, hesabı bölme ve ödeme. Müşteri yalnızca kendi masasının hesabına erişir."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.rota import JsonRota
from app.guvenlik import GARSON, MUSTERI, YONETICI
from app.guvenlik.yetki import Kimlik, rol_gerekli
from app.sayfalama import SayfaIstegi, Sayfali, sayfa_parametreleri
from app.semalar.hesap import HesapBolIstegi, HesapYaniti, OdemeIstegi, OdemeYaniti
from app.semalar.ortak import hata_yanitlari
from app.servisler import hesap_servisi
from app.veritabani import vt

router = APIRouter(prefix="/api/oturumlar", tags=["Hesap ve ödeme"], route_class=JsonRota)

_HESAP_ROLLERI = (GARSON, YONETICI, MUSTERI)


@router.get(
    "/{oturum_id}/hesap",
    response_model=HesapYaniti,
    responses=hata_yanitlari(401, 403, 404),
    summary="Masa hesabı (toplam, ödenen, kalan, aktif bölme)",
)
def hesap(
    oturum_id: int, db: Session = Depends(vt), kimlik: Kimlik = Depends(rol_gerekli(*_HESAP_ROLLERI))
) -> HesapYaniti:
    return hesap_servisi.hesap_ozeti(db, oturum_id, kimlik)


@router.post(
    "/{oturum_id}/hesap/bol",
    response_model=HesapYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422),
    summary="Hesabı böl (eşit ya da kalem bazında)",
    description=(
        "Eşit: {\"yontem\": \"esit\", \"kisi_sayisi\": 3} → 100,00 TL = 33,33 + 33,33 + 33,34 "
        "(kuruş farkı son kişiye). Kalem bazında: {\"yontem\": \"kalem\", \"parcalar\": "
        "[{\"kalemler\": [{\"kalem_id\": 5}]}, {\"kalemler\": []}]} — atanmayan kalemler son "
        "kişiye eklenir. Parçaların toplamı her zaman hesaba eşittir."
    ),
)
def hesabi_bol(
    oturum_id: int,
    govde: HesapBolIstegi,
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(rol_gerekli(*_HESAP_ROLLERI)),
) -> HesapYaniti:
    return hesap_servisi.hesabi_bol(db, oturum_id, govde, kimlik)


@router.delete(
    "/{oturum_id}/hesap/bolme",
    response_model=HesapYaniti,
    responses=hata_yanitlari(401, 403, 404),
    summary="Aktif bölmeyi iptal et",
)
def bolmeyi_iptal_et(
    oturum_id: int, db: Session = Depends(vt), kimlik: Kimlik = Depends(rol_gerekli(*_HESAP_ROLLERI))
) -> HesapYaniti:
    return hesap_servisi.bolmeyi_iptal_et(db, oturum_id, kimlik)


@router.post(
    "/{oturum_id}/odemeler",
    status_code=201,
    response_model=OdemeYaniti,
    responses=hata_yanitlari(400, 401, 403, 404, 409, 422),
    summary="Ödeme al (simülasyon; kart bilgisi alınmaz)",
    description="Bölünmüş hesapta parca_id ile; bölme yoksa tutar ile ya da kalanın tamamı. "
    "Aynı parça ikinci kez ödenemez (409); kalandan fazla ödeme 409 döner.",
)
def odeme_al(
    oturum_id: int,
    govde: OdemeIstegi,
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(rol_gerekli(*_HESAP_ROLLERI)),
) -> OdemeYaniti:
    return hesap_servisi.odeme_al(db, oturum_id, govde, kimlik)


@router.get(
    "/{oturum_id}/odemeler",
    response_model=Sayfali[OdemeYaniti],
    responses=hata_yanitlari(401, 403, 404, 422),
    summary="Ödemeleri listele",
)
def odemeleri_listele(
    oturum_id: int,
    sayfa: SayfaIstegi = Depends(sayfa_parametreleri),
    db: Session = Depends(vt),
    kimlik: Kimlik = Depends(rol_gerekli(*_HESAP_ROLLERI)),
) -> dict[str, Any]:
    return hesap_servisi.odemeleri_listele(db, oturum_id, sayfa, kimlik)
