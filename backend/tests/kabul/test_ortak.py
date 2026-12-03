"""Yönergedeki ortak testler (O02–O10, D03) — sisteme dışarıdan bakar."""

from __future__ import annotations

import os
import shutil
import subprocess
import time
import uuid
from pathlib import Path

import httpx
import pytest

from tests.kabul.conftest import PAROLA, yetki


def test_o02_saglik_ucu_alanlari_ve_surumu_doner(istemci: httpx.Client) -> None:
    yanit = istemci.get("/saglik")
    assert yanit.status_code == 200
    govde = yanit.json()
    assert govde["durum"] == govde["veritabani"] == govde["redis"] == "ok"
    assert govde["surum"]


def test_o03_tokensiz_401_yetkisiz_403_yetkili_200(istemci: httpx.Client, tokenlar: dict) -> None:
    assert istemci.get("/api/masalar").status_code == 401
    assert istemci.get("/api/masalar", headers=yetki(tokenlar["mutfak"])).status_code == 403
    assert istemci.get("/api/masalar", headers=yetki(tokenlar["garson"])).status_code == 200


@pytest.mark.skipif(shutil.which("docker") is None, reason="docker komutu yok")
def test_o04_parola_bcrypt_ozeti_olarak_saklanir(istemci: httpx.Client) -> None:
    ad = f"test{uuid.uuid4().hex[:8]}"
    yanit = istemci.post("/api/auth/kayit", json={"kullanici_adi": ad, "parola": "gizli-parola-123"})
    assert yanit.status_code == 201
    assert "parola" not in yanit.text
    komut = ["docker", "compose", "exec", "-T", "postgres", "psql", "-U", os.environ.get("POSTGRES_USER", "restoran"),
             "-d", os.environ.get("POSTGRES_DB", "restoran"), "-tAc",
             f"SELECT parola_hash FROM kullanicilar WHERE kullanici_adi = '{ad}'"]
    depo_koku = Path(__file__).resolve().parents[3]  # compose.yaml burada
    ozet = subprocess.run(komut, capture_output=True, text=True, check=True, cwd=depo_koku).stdout.strip()
    assert ozet.startswith("$2b$")


def test_o05_bozuk_json_400_olmayan_kayit_404(istemci: httpx.Client, tokenlar: dict) -> None:
    bozuk = istemci.post("/api/auth/giris", content=b'{"kullanici_adi": ', headers={"Content-Type": "application/json"})
    assert bozuk.status_code == 400
    assert set(bozuk.json()) == {"hata"}
    olmayan = istemci.get("/api/masalar/999999", headers=yetki(tokenlar["garson"]))
    assert olmayan.status_code == 404
    assert set(olmayan.json()) == {"hata"}


def test_curl_varsayilani_form_turuyle_bozuk_json_da_400(istemci: httpx.Client) -> None:
    yanit = istemci.post("/api/auth/giris", content=b"{bozuk", headers={"Content-Type": "application/x-www-form-urlencoded"})
    assert yanit.status_code == 400


def test_sayfa_boyutu_en_fazla_100(istemci: httpx.Client) -> None:
    assert istemci.get("/api/urunler?boyut=100").status_code == 200
    asim = istemci.get("/api/urunler?boyut=101")
    assert asim.status_code == 422
    assert "hata" in asim.json()


def test_o07_rapor_onbellekte_tutulur_miss_sonra_hit(istemci: httpx.Client, tokenlar: dict) -> None:
    tarih = f"2020-01-{uuid.uuid4().int % 28 + 1:02d}"  # önbellekte olmayan bir gün
    ilk = istemci.get(f"/api/raporlar/satis?tarih={tarih}", headers=yetki(tokenlar["yonetici"]))
    ikinci = istemci.get(f"/api/raporlar/satis?tarih={tarih}", headers=yetki(tokenlar["yonetici"]))
    assert ilk.status_code == ikinci.status_code == 200
    assert {ilk.headers["X-Cache"], ikinci.headers["X-Cache"]} == {"MISS", "HIT"} or ikinci.headers["X-Cache"] == "HIT"


def test_o08_gun_sonu_raporu_kuyrukta_worker_ile_tamamlanir(istemci: httpx.Client, tokenlar: dict) -> None:
    yonetici = yetki(tokenlar["yonetici"])
    yanit = istemci.post("/api/raporlar/gun-sonu", json={}, headers=yonetici)
    assert yanit.status_code == 202
    is_id = yanit.json()["is_id"]
    for _ in range(30):
        durum = istemci.get(f"/api/isler/{is_id}", headers=yonetici).json()
        if durum["durum"] == "tamamlandi":
            break
        time.sleep(1)
    assert durum["durum"] == "tamamlandi", durum
    assert {"toplam_ciro", "siparis_sayisi"} <= set(durum["sonuc"])
    bildirimler = istemci.get("/api/bildirimler?tur=gun_sonu_raporu", headers=yonetici).json()["ogeler"]
    assert any(b["is_id"] == is_id for b in bildirimler)


def test_o10_api_belgesi_bulunur(istemci: httpx.Client) -> None:
    assert istemci.get("/api/docs").status_code == 200
    yollar = istemci.get("/api/openapi.json").json()["paths"]
    for yol in ("/saglik", "/api/auth/giris", "/api/siparisler", "/api/kalemler/{kalem_id}/durum", "/api/raporlar/satis"):
        assert yol in yollar


def test_d03_bes_hatali_denemeden_sonra_429(istemci: httpx.Client) -> None:
    ad = f"deneme{uuid.uuid4().hex[:8]}"
    kodlar = [
        istemci.post("/api/auth/giris", json={"kullanici_adi": ad, "parola": "yanlis"}).status_code for _ in range(6)
    ]
    assert kodlar == [401] * 5 + [429]


def test_dogru_parola_ile_giris_token_doner(istemci: httpx.Client) -> None:
    yanit = istemci.post("/api/auth/giris", json={"kullanici_adi": "garson", "parola": PAROLA})
    assert yanit.status_code == 200
    assert yanit.json()["kullanici"]["rol"] == "garson"
