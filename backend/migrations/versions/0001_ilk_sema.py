"""İlk şema: kullanıcılar, masalar, menü, siparişler, hesap ve bildirimler

Revision ID: 0001
Revises:
Create Date: 2026-12-03
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _zaman(ad: str, *, varsayilan: bool = True) -> sa.Column:
    if varsayilan:
        return sa.Column(ad, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
    return sa.Column(ad, sa.DateTime(timezone=True), nullable=True)


def upgrade() -> None:
    op.create_table(
        "kullanicilar",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kullanici_adi", sa.String(30), nullable=False, unique=True),
        sa.Column("parola_hash", sa.String(100), nullable=False),
        sa.Column("rol", sa.String(20), nullable=False),
        sa.Column("ad", sa.String(60), nullable=True),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        _zaman("olusturma"),
        sa.CheckConstraint("rol IN ('yonetici', 'garson', 'mutfak')", name="ck_kullanicilar_rol"),
    )

    op.create_table(
        "masalar",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ad", sa.String(40), nullable=False, unique=True),
        sa.Column("bolge", sa.String(30), nullable=False, server_default="Salon"),
        sa.Column("kapasite", sa.Integer(), nullable=False, server_default="4"),
        sa.Column("sira", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        _zaman("olusturma"),
    )

    op.create_table(
        "masa_oturumlari",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("masa_id", sa.Integer(), sa.ForeignKey("masalar.id"), nullable=False),
        sa.Column("durum", sa.String(10), nullable=False, server_default="acik"),
        sa.Column("kisi_sayisi", sa.Integer(), nullable=True),
        sa.Column("acan_kullanici_id", sa.Integer(), sa.ForeignKey("kullanicilar.id")),
        sa.Column("kapatan_kullanici_id", sa.Integer(), sa.ForeignKey("kullanicilar.id")),
        _zaman("acilis"),
        _zaman("kapanis", varsayilan=False),
        sa.CheckConstraint("durum IN ('acik', 'kapali')", name="ck_masa_oturumlari_durum"),
    )
    op.create_index("ix_masa_oturumlari_masa_id", "masa_oturumlari", ["masa_id"])
    op.create_index(
        "uq_masa_oturumlari_tek_acik",
        "masa_oturumlari",
        ["masa_id"],
        unique=True,
        postgresql_where=sa.text("durum = 'acik'"),
    )

    op.create_table(
        "kategoriler",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("ad", sa.String(50), nullable=False, unique=True),
        sa.Column("sira", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
    )

    op.create_table(
        "urunler",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("kategori_id", sa.Integer(), sa.ForeignKey("kategoriler.id"), nullable=False),
        sa.Column("ad", sa.String(80), nullable=False),
        sa.Column("aciklama", sa.String(300), nullable=True),
        sa.Column("fiyat_kurus", sa.Integer(), nullable=False),
        sa.Column("hazirlik_dk", sa.Integer(), nullable=False, server_default="10"),
        sa.Column("tukendi", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("gorsel", sa.String(255), nullable=True),
        sa.Column("sira", sa.Integer(), nullable=False, server_default="0"),
        _zaman("olusturma"),
        _zaman("guncelleme"),
        sa.CheckConstraint("fiyat_kurus >= 0", name="ck_urunler_fiyat"),
        sa.CheckConstraint("hazirlik_dk > 0", name="ck_urunler_hazirlik"),
    )
    op.create_index("ix_urunler_kategori_id", "urunler", ["kategori_id"])

    op.create_table(
        "urun_secenekleri",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "urun_id", sa.Integer(), sa.ForeignKey("urunler.id", ondelete="CASCADE"), nullable=False
        ),
        sa.Column("grup", sa.String(40), nullable=False, server_default="Seçenekler"),
        sa.Column("ad", sa.String(60), nullable=False),
        sa.Column("ek_fiyat_kurus", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("tek_secim", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("sira", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.CheckConstraint("ek_fiyat_kurus >= 0", name="ck_urun_secenekleri_ek_fiyat"),
    )
    op.create_index("ix_urun_secenekleri_urun_id", "urun_secenekleri", ["urun_id"])

    op.create_table(
        "siparisler",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "oturum_id", sa.Integer(), sa.ForeignKey("masa_oturumlari.id"), nullable=False
        ),
        sa.Column("masa_id", sa.Integer(), sa.ForeignKey("masalar.id"), nullable=False),
        sa.Column("kaynak", sa.String(10), nullable=False),
        sa.Column("olusturan_kullanici_id", sa.Integer(), sa.ForeignKey("kullanicilar.id")),
        sa.Column("notu", sa.String(200), nullable=True),
        sa.Column("toplam_kurus", sa.Integer(), nullable=False),
        sa.Column("tahmini_hazirlik_dk", sa.Double(), nullable=True),
        sa.Column("kuyruktaki_kalem", sa.Integer(), nullable=True),
        _zaman("olusturma"),
        sa.CheckConstraint(
            "kaynak IN ('musteri', 'garson', 'yonetici')", name="ck_siparisler_kaynak"
        ),
    )
    op.create_index("ix_siparisler_oturum_id", "siparisler", ["oturum_id"])
    op.create_index("ix_siparisler_masa_id", "siparisler", ["masa_id"])
    op.create_index("ix_siparisler_olusturma", "siparisler", ["olusturma"])

    op.create_table(
        "siparis_kalemleri",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "siparis_id",
            sa.Integer(),
            sa.ForeignKey("siparisler.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "oturum_id", sa.Integer(), sa.ForeignKey("masa_oturumlari.id"), nullable=False
        ),
        sa.Column("masa_id", sa.Integer(), sa.ForeignKey("masalar.id"), nullable=False),
        sa.Column("urun_id", sa.Integer(), sa.ForeignKey("urunler.id"), nullable=False),
        sa.Column("urun_adi", sa.String(80), nullable=False),
        sa.Column("birim_fiyat_kurus", sa.Integer(), nullable=False),
        sa.Column("adet", sa.Integer(), nullable=False),
        sa.Column("secenekler", JSONB(), nullable=False, server_default=sa.text("'[]'::jsonb")),
        sa.Column("notu", sa.String(200), nullable=True),
        sa.Column("tutar_kurus", sa.Integer(), nullable=False),
        sa.Column("durum", sa.String(20), nullable=False, server_default="alindi"),
        _zaman("durum_zamani"),
        _zaman("hazirlaniyor_zamani", varsayilan=False),
        _zaman("hazir_zamani", varsayilan=False),
        _zaman("servis_zamani", varsayilan=False),
        _zaman("olusturma"),
        sa.CheckConstraint("adet > 0", name="ck_siparis_kalemleri_adet"),
        sa.CheckConstraint(
            "durum IN ('alindi', 'hazirlaniyor', 'hazir', 'servis_edildi')",
            name="ck_siparis_kalemleri_durum",
        ),
    )
    op.create_index("ix_siparis_kalemleri_siparis_id", "siparis_kalemleri", ["siparis_id"])
    op.create_index("ix_siparis_kalemleri_oturum_id", "siparis_kalemleri", ["oturum_id"])
    op.create_index("ix_siparis_kalemleri_urun_id", "siparis_kalemleri", ["urun_id"])
    op.create_index("ix_siparis_kalemleri_durum", "siparis_kalemleri", ["durum"])

    op.create_table(
        "hesap_bolmeleri",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "oturum_id", sa.Integer(), sa.ForeignKey("masa_oturumlari.id"), nullable=False
        ),
        sa.Column("yontem", sa.String(10), nullable=False),
        sa.Column("tutar_kurus", sa.Integer(), nullable=False),
        sa.Column("kisi_sayisi", sa.Integer(), nullable=False),
        sa.Column("aktif", sa.Boolean(), nullable=False, server_default=sa.true()),
        _zaman("olusturma"),
        sa.CheckConstraint("yontem IN ('esit', 'kalem')", name="ck_hesap_bolmeleri_yontem"),
    )
    op.create_index("ix_hesap_bolmeleri_oturum_id", "hesap_bolmeleri", ["oturum_id"])
    op.create_index(
        "uq_hesap_bolmeleri_tek_aktif",
        "hesap_bolmeleri",
        ["oturum_id"],
        unique=True,
        postgresql_where=sa.text("aktif"),
    )

    op.create_table(
        "hesap_parcalari",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "bolme_id",
            sa.Integer(),
            sa.ForeignKey("hesap_bolmeleri.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("sira", sa.Integer(), nullable=False),
        sa.Column("tutar_kurus", sa.Integer(), nullable=False),
        sa.Column("kalemler", JSONB(), nullable=True),
    )
    op.create_index("ix_hesap_parcalari_bolme_id", "hesap_parcalari", ["bolme_id"])

    op.create_table(
        "odemeler",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "oturum_id", sa.Integer(), sa.ForeignKey("masa_oturumlari.id"), nullable=False
        ),
        sa.Column("parca_id", sa.Integer(), sa.ForeignKey("hesap_parcalari.id"), nullable=True),
        sa.Column("tutar_kurus", sa.Integer(), nullable=False),
        sa.Column("yontem", sa.String(10), nullable=False),
        sa.Column("alan_kullanici_id", sa.Integer(), sa.ForeignKey("kullanicilar.id")),
        _zaman("olusturma"),
        sa.CheckConstraint("tutar_kurus > 0", name="ck_odemeler_tutar"),
        sa.CheckConstraint("yontem IN ('nakit', 'kart')", name="ck_odemeler_yontem"),
    )
    op.create_index("ix_odemeler_oturum_id", "odemeler", ["oturum_id"])
    op.create_index("ix_odemeler_olusturma", "odemeler", ["olusturma"])
    op.create_index(
        "uq_odemeler_parca",
        "odemeler",
        ["parca_id"],
        unique=True,
        postgresql_where=sa.text("parca_id IS NOT NULL"),
    )

    op.create_table(
        "bildirimler",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("tur", sa.String(40), nullable=False),
        sa.Column("baslik", sa.String(160), nullable=False),
        sa.Column("icerik", JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("masa_id", sa.Integer(), sa.ForeignKey("masalar.id"), nullable=True),
        sa.Column("siparis_id", sa.Integer(), sa.ForeignKey("siparisler.id"), nullable=True),
        sa.Column("is_id", sa.String(64), nullable=True),
        _zaman("olusturma"),
    )
    op.create_index("ix_bildirimler_tur", "bildirimler", ["tur"])
    op.create_index("ix_bildirimler_olusturma", "bildirimler", ["olusturma"])


def downgrade() -> None:
    for tablo in (
        "bildirimler",
        "odemeler",
        "hesap_parcalari",
        "hesap_bolmeleri",
        "siparis_kalemleri",
        "siparisler",
        "urun_secenekleri",
        "urunler",
        "kategoriler",
        "masa_oturumlari",
        "masalar",
        "kullanicilar",
    ):
        op.drop_table(tablo)
