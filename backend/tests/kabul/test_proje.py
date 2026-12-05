"""Projeye özgü kabul testleri: T1–T3 ve yönergedeki modül kontrolleri."""

from __future__ import annotations

import json
import os
import threading
import time

import httpx

from tests.kabul.conftest import ADRES, siparis_ver, yetki


def test_t1_kapali_masaya_siparis_409(istemci: httpx.Client, bos_masa: dict, urun: dict) -> None:
    yanit = siparis_ver(istemci, bos_masa["kod"], urun["id"])
    assert yanit.status_code == 409
    assert "hata" in yanit.json()


def test_t2_tukenen_urun_siparis_edilemez_409(istemci, tokenlar, acik_masa, urun) -> None:
    isaret = istemci.patch(f"/api/urunler/{urun['id']}/tukendi", json={"tukendi": True}, headers=yetki(tokenlar["mutfak"]))
    assert isaret.status_code == 200
    assert siparis_ver(istemci, acik_masa["kod"], urun["id"]).status_code == 409


def test_t3_hazir_kalem_hazirlaniyora_donemez_409(istemci, tokenlar, acik_masa, urun) -> None:
    kalem_id = siparis_ver(istemci, acik_masa["kod"], urun["id"]).json()["kalemler"][0]["id"]
    mutfak = yetki(tokenlar["mutfak"])
    for durum in ("hazirlaniyor", "hazir"):
        assert istemci.patch(f"/api/kalemler/{kalem_id}/durum", json={"durum": durum}, headers=mutfak).status_code == 200
    geri = istemci.patch(f"/api/kalemler/{kalem_id}/durum", json={"durum": "hazirlaniyor"}, headers=mutfak)
    assert geri.status_code == 409


def test_bozuk_imzali_baglantiyla_siparis_verilemez(istemci, acik_masa, urun) -> None:
    kod = acik_masa["kod"]
    bozuk = kod[:-1] + ("A" if kod[-1] != "A" else "B")
    assert siparis_ver(istemci, bozuk, urun["id"]).status_code in (400, 403)


def test_masa_oturumunu_musteri_acamaz_403(istemci, bos_masa) -> None:
    musteri = istemci.post("/api/qr/giris", json={"kod": bos_masa["kod"]}).json()["token"]
    yanit = istemci.post(f"/api/masalar/{bos_masa['id']}/oturum", json={}, headers=yetki(musteri))
    assert yanit.status_code == 403


def test_mutfak_urun_ekleyemez_masa_kapatamaz_403(istemci, tokenlar, acik_masa) -> None:
    mutfak = yetki(tokenlar["mutfak"])
    assert istemci.post("/api/urunler", json={"kategori_id": 1, "ad": "X", "fiyat": 1}, headers=mutfak).status_code == 403
    assert istemci.post(f"/api/masalar/{acik_masa['id']}/kapat", headers=mutfak).status_code == 403


def test_masa_menu_secenek_ve_siparis_eklenir_listelenir(istemci, tokenlar, acik_masa, urun) -> None:
    yonetici = yetki(tokenlar["yonetici"])
    secenek = istemci.post(
        f"/api/urunler/{urun['id']}/secenekler", json={"grup": "Boyut", "ad": "Büyük", "ek_fiyat": 20, "tek_secim": True}, headers=yonetici
    )
    assert secenek.status_code == 201
    siparis = istemci.post(
        f"/api/qr/{acik_masa['kod']}/siparisler",
        json={"kalemler": [{"urun_id": urun["id"], "adet": 2, "secenek_idleri": [secenek.json()["id"]]}]},
    )
    assert siparis.status_code == 201
    assert siparis.json()["toplam_kurus"] == 2 * (10000 + 2000)
    assert any(m["id"] == acik_masa["id"] for m in istemci.get("/api/masalar?boyut=100", headers=yonetici).json()["ogeler"])
    assert istemci.get(f"/api/urunler/{urun['id']}/secenekler").json()["toplam"] == 1
    listelenen = istemci.get(f"/api/siparisler?oturum_id={acik_masa['oturum_id']}", headers=yonetici).json()
    assert listelenen["toplam"] == 1


def test_esit_bolmede_kurus_farki_son_kisiye_eklenir(istemci, tokenlar, acik_masa, urun) -> None:
    siparis_ver(istemci, acik_masa["kod"], urun["id"])  # 100,00 TL
    yanit = istemci.post(
        f"/api/oturumlar/{acik_masa['oturum_id']}/hesap/bol", json={"yontem": "esit", "kisi_sayisi": 3}, headers=yetki(tokenlar["garson"])
    )
    assert yanit.status_code == 200
    parcalar = [p["tutar_kurus"] for p in yanit.json()["aktif_bolme"]["parcalar"]]
    assert parcalar == [3333, 3333, 3334]


def test_kalem_bazinda_bolmede_parcalar_toplami_hesaba_esit(istemci, tokenlar, acik_masa, urun) -> None:
    kalemler = siparis_ver(istemci, acik_masa["kod"], urun["id"], adet=3).json()["kalemler"]
    siparis_ver(istemci, acik_masa["kod"], urun["id"])
    yanit = istemci.post(
        f"/api/oturumlar/{acik_masa['oturum_id']}/hesap/bol",
        json={"yontem": "kalem", "parcalar": [{"kalemler": [{"kalem_id": kalemler[0]["id"], "adet": 1}]}, {"kalemler": []}]},
        headers=yetki(tokenlar["garson"]),
    )
    assert yanit.status_code == 200
    govde = yanit.json()
    assert sum(p["tutar_kurus"] for p in govde["aktif_bolme"]["parcalar"]) == govde["toplam_kurus"] == 40000


def test_odenmemis_masa_kapatilamaz_odeyince_kapanir(istemci, tokenlar, acik_masa, urun) -> None:
    garson = yetki(tokenlar["garson"])
    siparis_ver(istemci, acik_masa["kod"], urun["id"])
    assert istemci.post(f"/api/masalar/{acik_masa['id']}/kapat", headers=garson).status_code == 409
    odeme = istemci.post(f"/api/oturumlar/{acik_masa['oturum_id']}/odemeler", json={"yontem": "nakit"}, headers=garson)
    assert odeme.status_code == 201
    assert istemci.post(f"/api/masalar/{acik_masa['id']}/kapat", headers=garson).status_code == 200
    assert siparis_ver(istemci, acik_masa["kod"], urun["id"]).status_code == 409


def test_ayni_parca_iki_kez_odenemez(istemci, tokenlar, acik_masa, urun) -> None:
    garson = yetki(tokenlar["garson"])
    siparis_ver(istemci, acik_masa["kod"], urun["id"])
    bolme = istemci.post(f"/api/oturumlar/{acik_masa['oturum_id']}/hesap/bol", json={"yontem": "esit", "kisi_sayisi": 2}, headers=garson).json()
    parca_id = bolme["aktif_bolme"]["parcalar"][0]["id"]
    yol = f"/api/oturumlar/{acik_masa['oturum_id']}/odemeler"
    assert istemci.post(yol, json={"parca_id": parca_id}, headers=garson).status_code == 201
    assert istemci.post(yol, json={"parca_id": parca_id}, headers=garson).status_code == 409


def test_ayni_masa_oturumundan_cok_sik_siparis_429_personel_sayilmaz(istemci, tokenlar, acik_masa, urun) -> None:
    limit = int(os.environ.get("SIPARIS_SIKLIK_LIMITI", "10"))
    kodlar = [siparis_ver(istemci, acik_masa["kod"], urun["id"]).status_code for _ in range(limit + 1)]
    assert kodlar == [201] * limit + [429]

    musteri_token = istemci.post("/api/qr/giris", json={"kod": acik_masa["kod"]}).json()["token"]
    kalemler = {"kalemler": [{"urun_id": urun["id"], "adet": 1}]}
    asim = istemci.post("/api/siparisler", json=kalemler, headers=yetki(musteri_token))  # aynı sayaç
    assert asim.status_code == 429
    assert set(asim.json()) == {"hata"}
    assert int(asim.headers["Retry-After"]) > 0

    garson = istemci.post("/api/siparisler", json={"masa_id": acik_masa["id"], **kalemler}, headers=yetki(tokenlar["garson"]))
    assert garson.status_code == 201


def _tahmin_bekle(istemci, token: str, siparis_id: int) -> float:
    for _ in range(30):
        tahmin = istemci.get(f"/api/siparisler/{siparis_id}", headers=yetki(token)).json()["tahmini_hazirlik_dk"]
        if tahmin is not None:
            return tahmin
        time.sleep(0.5)
    raise AssertionError("Worker hazırlık tahmini üretmedi")


def test_kuyruk_uzadikca_hazirlik_tahmini_artar(istemci, tokenlar, acik_masa, urun) -> None:
    ilk = siparis_ver(istemci, acik_masa["kod"], urun["id"]).json()["id"]
    ikinci = siparis_ver(istemci, acik_masa["kod"], urun["id"], adet=2).json()["id"]
    assert _tahmin_bekle(istemci, tokenlar["garson"], ikinci) > _tahmin_bekle(istemci, tokenlar["garson"], ilk)


def test_yeni_siparis_mutfak_akisina_3_sn_icinde_duser(istemci, tokenlar, acik_masa, urun) -> None:
    bilet = istemci.post("/api/akis/bilet", headers=yetki(tokenlar["mutfak"])).json()["bilet"]
    baglandi = threading.Event()
    gelen: dict[str, float] = {}

    def dinle() -> None:
        with httpx.stream("GET", f"{ADRES}/api/akis", params={"bilet": bilet}, timeout=10) as akis:
            for satir in akis.iter_lines():
                if not satir.startswith("data: "):
                    continue
                olay = json.loads(satir[6:])
                if olay["tur"] == "baglandi":
                    baglandi.set()
                elif olay["tur"] == "siparis_olustu" and olay["veri"]["siparis"]["masa_id"] == acik_masa["id"]:
                    gelen["zaman"] = time.monotonic()
                    return

    dinleyici = threading.Thread(target=dinle, daemon=True)
    dinleyici.start()
    assert baglandi.wait(5), "Canlı akışa bağlanılamadı"
    baslangic = time.monotonic()
    assert siparis_ver(istemci, acik_masa["kod"], urun["id"]).status_code == 201
    dinleyici.join(5)
    assert "zaman" in gelen, "Sipariş mutfak akışına düşmedi"
    assert gelen["zaman"] - baslangic < 3


def test_servis_edilen_kalem_mutfak_listesinden_kalkar(istemci, tokenlar, acik_masa, urun) -> None:
    kalem_id = siparis_ver(istemci, acik_masa["kod"], urun["id"]).json()["kalemler"][0]["id"]
    mutfak = yetki(tokenlar["mutfak"])
    for durum in ("hazirlaniyor", "hazir", "servis_edildi"):
        istemci.patch(f"/api/kalemler/{kalem_id}/durum", json={"durum": durum}, headers=mutfak)
    ekrandakiler = istemci.get("/api/mutfak/kalemler?boyut=100", headers=mutfak).json()["ogeler"]
    assert all(k["id"] != kalem_id for k in ekrandakiler)
