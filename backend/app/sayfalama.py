"""Liste uç noktalarında sayfalama: ?sayfa=1&boyut=20 (boyut en fazla 100)."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Annotated, Any, Generic, TypeVar

from fastapi import Query
from pydantic import BaseModel, Field
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.ayarlar import ayarlar
from app.hatalar import islenemez

T = TypeVar("T")


class Sayfali(BaseModel, Generic[T]):
    ogeler: list[T]
    sayfa: int = Field(examples=[1])
    boyut: int = Field(examples=[20])
    toplam: int = Field(examples=[57])
    toplam_sayfa: int = Field(examples=[3])


@dataclass(frozen=True)
class SayfaIstegi:
    sayfa: int
    boyut: int

    @property
    def ofset(self) -> int:
        return (self.sayfa - 1) * self.boyut


def sayfa_parametreleri(
    sayfa: Annotated[int, Query(ge=1, le=1_000_000, description="Sayfa numarası (1'den başlar)")] = 1,
    boyut: Annotated[
        int | None, Query(ge=1, le=100, description="Sayfa başına kayıt sayısı (en fazla 100)")
    ] = None,
) -> SayfaIstegi:
    a = ayarlar()
    secilen = boyut if boyut is not None else a.sayfa_varsayilan_boyut
    if secilen > a.sayfa_maks_boyut:
        raise islenemez(f"Geçersiz istek — boyut: en fazla {a.sayfa_maks_boyut} olmalı")
    return SayfaIstegi(sayfa=sayfa, boyut=secilen)


def sayfala(db: Session, sorgu: Select[Any], istek: SayfaIstegi) -> tuple[list[Any], int]:
    toplam = db.scalar(select(func.count()).select_from(sorgu.order_by(None).subquery())) or 0
    ogeler = db.scalars(sorgu.limit(istek.boyut).offset(istek.ofset)).all()
    return list(ogeler), int(toplam)


def sayfali_yanit(ogeler: list[Any], toplam: int, istek: SayfaIstegi) -> dict[str, Any]:
    return {
        "ogeler": ogeler,
        "sayfa": istek.sayfa,
        "boyut": istek.boyut,
        "toplam": toplam,
        "toplam_sayfa": math.ceil(toplam / istek.boyut) if toplam else 0,
    }
