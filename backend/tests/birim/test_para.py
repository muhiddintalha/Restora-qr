"""Para hesapları: kuruş dönüşümü, eşit bölme ve kalem bazında bölme."""

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from app.alan.para import (
    BolmeHatasi,
    HesapKalemi,
    ParaHatasi,
    esit_bol,
    kalem_bazinda_bol,
    kurus_cevir,
    tl,
    tl_metni,
)


class TestKurusCevir:
    @pytest.mark.parametrize(
        ("deger", "beklenen"),
        [(12, 1200), ("12.5", 1250), (12.34, 1234), (Decimal("0.01"), 1), ("100", 10000), (0, 0)],
    )
    def test_gecerli_tutarlar_kurusa_cevrilir(self, deger, beklenen):
        assert kurus_cevir(deger) == beklenen

    @pytest.mark.parametrize("deger", ["12.345", 0.001, "-1", -5, "abc", "NaN", "Infinity", True])
    def test_gecersiz_tutarlar_reddedilir(self, deger):
        with pytest.raises(ParaHatasi):
            kurus_cevir(deger)

    def test_kurustan_tl_cevrimi_iki_basamakli_sayi_verir(self):
        assert tl(3334) == 33.34
        assert tl(0) == 0

    @pytest.mark.parametrize(
        ("kurus", "metin"), [(123456, "1.234,56"), (5, "0,05"), (-150, "-1,50"), (0, "0,00")]
    )
    def test_tl_metni_turkce_bicimlendirir(self, kurus, metin):
        assert tl_metni(kurus) == metin


class TestEsitBol:
    def test_tam_bolunen_tutar_esit_parcalara_ayrilir(self):
        assert esit_bol(9000, 3) == [3000, 3000, 3000]

    def test_kurus_farki_son_kisiye_eklenir(self):
        # 100,00 TL / 3 = 33,33 + 33,33 + 33,34
        assert esit_bol(10000, 3) == [3333, 3333, 3334]

    def test_iki_kurusluk_fark_da_son_kisiye_eklenir(self):
        # 200,00 TL / 3 = 66,66 + 66,66 + 66,68
        assert esit_bol(20000, 3) == [6666, 6666, 6668]

    def test_tek_kisi_hesabin_tamamini_oder(self):
        assert esit_bol(12345, 1) == [12345]

    def test_kisi_sayisi_kurustan_fazlaysa_kalan_son_kisiye_gider(self):
        assert esit_bol(2, 3) == [0, 0, 2]

    def test_sifir_tutar_sifir_parcalara_bolunur(self):
        assert esit_bol(0, 4) == [0, 0, 0, 0]

    @pytest.mark.parametrize("kisi", [0, -1])
    def test_gecersiz_kisi_sayisi_reddedilir(self, kisi):
        with pytest.raises(BolmeHatasi):
            esit_bol(10000, kisi)

    def test_negatif_tutar_reddedilir(self):
        with pytest.raises(BolmeHatasi):
            esit_bol(-1, 2)

    @given(toplam=st.integers(0, 10**9), kisi=st.integers(1, 500))
    def test_parcalarin_toplami_her_zaman_hesaba_esittir(self, toplam, kisi):
        parcalar = esit_bol(toplam, kisi)
        assert sum(parcalar) == toplam
        assert len(parcalar) == kisi
        # Son kişi dışındakiler aynı payı öder; son kişinin fazlası kişi sayısından azdır.
        assert len(set(parcalar[:-1])) <= 1
        assert 0 <= parcalar[-1] - parcalar[0] < kisi


@pytest.fixture
def hesap():
    # 1: Adana 450,00 TL x1 · 2: Ayran 50,00 TL x2 · 3: Künefe 260,00 TL x1  → toplam 810,00 TL
    return {
        1: HesapKalemi(birim_fiyat_kurus=45000, adet=1),
        2: HesapKalemi(birim_fiyat_kurus=5000, adet=2),
        3: HesapKalemi(birim_fiyat_kurus=26000, adet=1),
    }


class TestKalemBazindaBol:
    def test_her_parca_kendi_kalemlerini_oder(self, hesap):
        sonuc = kalem_bazinda_bol(hesap, [[(1, None)], [(2, None), (3, None)]])
        assert [p.tutar_kurus for p in sonuc] == [45000, 36000]
        assert sonuc[1].kalemler == ((2, 2), (3, 1))

    def test_atanmamis_kalemler_son_parcaya_eklenir(self, hesap):
        sonuc = kalem_bazinda_bol(hesap, [[(3, None)], []])
        assert [p.tutar_kurus for p in sonuc] == [26000, 55000]
        assert sonuc[1].kalemler == ((1, 1), (2, 2))

    def test_adetli_kalem_birim_birim_paylastirilabilir(self, hesap):
        sonuc = kalem_bazinda_bol(hesap, [[(2, 1)], [(2, 1)], [(1, None), (3, None)]])
        assert [p.tutar_kurus for p in sonuc] == [5000, 5000, 71000]

    def test_parcalarin_toplami_hesaba_esittir(self, hesap):
        sonuc = kalem_bazinda_bol(hesap, [[(1, None)], [(2, 1)]])
        assert sum(p.tutar_kurus for p in sonuc) == 81000

    def test_kalan_adetten_fazlasi_atanamaz(self, hesap):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [[(2, 3)]])

    def test_ayni_kalem_iki_parcada_toplam_adedi_asamaz(self, hesap):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [[(2, 2)], [(2, 1)]])

    def test_tamami_atanmis_kalem_yeniden_atanamaz(self, hesap):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [[(1, None)], [(1, None)]])

    def test_hesapta_olmayan_kalem_reddedilir(self, hesap):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [[(99, None)]])

    @pytest.mark.parametrize("adet", [0, -2])
    def test_sifir_ya_da_negatif_adet_reddedilir(self, hesap, adet):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [[(2, adet)]])

    def test_en_az_bir_parca_gerekir(self, hesap):
        with pytest.raises(BolmeHatasi):
            kalem_bazinda_bol(hesap, [])

    @given(
        fiyatlar=st.lists(
            st.tuples(st.integers(1, 100_000), st.integers(1, 6)), min_size=1, max_size=12
        ),
        data=st.data(),
    )
    def test_rastgele_atamalarda_toplam_korunur(self, fiyatlar, data):
        kalemler = {i + 1: HesapKalemi(f, a) for i, (f, a) in enumerate(fiyatlar)}
        parca_sayisi = data.draw(st.integers(1, 5))
        kalan = {k: v.adet for k, v in kalemler.items()}
        parcalar = []
        for _ in range(parca_sayisi):
            atamalar = []
            for kalem_id in kalemler:
                if kalan[kalem_id] and data.draw(st.booleans()):
                    adet = data.draw(st.integers(1, kalan[kalem_id]))
                    kalan[kalem_id] -= adet
                    atamalar.append((kalem_id, adet))
            parcalar.append(atamalar)
        sonuc = kalem_bazinda_bol(kalemler, parcalar)
        toplam = sum(k.birim_fiyat_kurus * k.adet for k in kalemler.values())
        assert sum(p.tutar_kurus for p in sonuc) == toplam
        assert len(sonuc) == parca_sayisi
