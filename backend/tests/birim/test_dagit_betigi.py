"""dagit.sh: yeni sürüm sağlıklı açılmazsa sağlıklı olduğu doğrulanmış son ortama ve sürüme dönülür.

Gerçek docker ve curl yerine sahte komutlar kullanılır. Sahte `docker compose up`, .env'deki
sürümü "çalışan sürüm" olarak kaydeder; veritabanı parolası yanlışsa gerçek sunucudaki gibi web
sağlıksız kalır ve `up` hata verir. Sahte `curl`, /saglik yanıtında çalışan sürümü döndürür.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

DEPO_KOKU = Path(__file__).resolve().parents[3]
BASH = shutil.which("bash")
if BASH and "system32" in BASH.lower():  # Windows'taki WSL başlatıcısı değil, Git Bash gerekir
    BASH = None

pytestmark = pytest.mark.skipif(BASH is None, reason="dagit.sh'ı çalıştırmak için bash gerekir")

DB_PAROLASI = "dogru-parola"
YANLIS_PAROLA = "yanlis-parola"

SAHTE_DOCKER = """#!/usr/bin/env bash
# `docker compose ... pull|up|ps` taklidi; çalışan sürüm $CALISAN_DOSYASI'nda tutulur.
deger() { sed -n "s/^$1=//p" .env | tail -n 1; }
for arg in "$@"; do
  case "$arg" in
    pull) exit 0 ;;
    ps) echo "sahte docker compose ps"; exit 0 ;;
    up)
      etiket=$(deger IMAJ_ETIKETI)
      if [ "$(deger POSTGRES_PASSWORD)" != "$GERCEK_DB_PAROLASI" ]; then
        rm -f "$CALISAN_DOSYASI"
        echo "dependency failed to start: container restoran-qr-web-1 is unhealthy" >&2
        exit 1
      fi
      case " $SAGLIKSIZ_ETIKETLER " in
        *" $etiket "*) rm -f "$CALISAN_DOSYASI" ;; # konteynerler açılır ama /saglik yanıt vermez
        *) echo "$etiket" > "$CALISAN_DOSYASI" ;;
      esac
      exit 0 ;;
  esac
done
exit 0
"""

SAHTE_CURL = """#!/usr/bin/env bash
[ -f "$CALISAN_DOSYASI" ] || exit 7
printf '{"durum":"ok","veritabani":"ok","redis":"ok","surum":"%s"}' "$(cat "$CALISAN_DOSYASI")"
"""

SAHTE_SLEEP = "#!/usr/bin/env bash\nexit 0\n"


def ortam_metni(**degerler: str) -> str:
    return "".join(f"{anahtar}={deger}\n" for anahtar, deger in degerler.items())


class Sunucu:
    """Geçici sunucu klasörü: dagit.sh, .env dosyaları ve PATH'in önüne konan sahte komutlar."""

    def __init__(self, kok: Path) -> None:
        self.klasor = kok / "restoran-qr"
        self.klasor.mkdir()
        shutil.copy(DEPO_KOKU / "dagit.sh", self.klasor / "dagit.sh")
        sahte = kok / "sahte-bin"
        sahte.mkdir()
        for ad, icerik in {"docker": SAHTE_DOCKER, "curl": SAHTE_CURL, "sleep": SAHTE_SLEEP}.items():
            yol = sahte / ad
            yol.write_text(icerik, encoding="utf-8", newline="\n")
            yol.chmod(0o755)
        self.calisan_dosyasi = kok / "calisan-surum"
        self.ortam = {
            **os.environ,
            "PATH": f"{sahte}{os.pathsep}{os.environ['PATH']}",
            "CALISAN_DOSYASI": self.calisan_dosyasi.as_posix(),
            "GERCEK_DB_PAROLASI": DB_PAROLASI,
            "SAGLIK_DENEME": "2",
        }

    def env_yaz(self, ad: str, **degerler: str) -> None:
        (self.klasor / ad).write_text(ortam_metni(**degerler), encoding="utf-8", newline="\n")

    def env_oku(self, ad: str = ".env") -> dict[str, str]:
        satirlar = (self.klasor / ad).read_text(encoding="utf-8").splitlines()
        return dict(satir.split("=", 1) for satir in satirlar if "=" in satir)

    def var_mi(self, ad: str) -> bool:
        return (self.klasor / ad).exists()

    def calisiyor(self, etiket: str) -> None:
        self.calisan_dosyasi.write_text(etiket, encoding="utf-8")

    @property
    def calisan_surum(self) -> str | None:
        if not self.calisan_dosyasi.exists():
            return None
        return self.calisan_dosyasi.read_text(encoding="utf-8").strip()

    def surum_kaydi(self) -> list[str]:
        kayit = self.klasor / "surumler.log"
        return kayit.read_text(encoding="utf-8").splitlines() if kayit.exists() else []

    def dagit(
        self, *argumanlar: str, sagliksiz: str = "", cwd: Path | None = None
    ) -> subprocess.CompletedProcess[str]:
        # CI gibi betiğin klasöründen çağrılır: cd ~/restoran-qr && ./dagit.sh <sha> .env.yeni
        return subprocess.run(
            [BASH, (self.klasor / "dagit.sh").as_posix(), *argumanlar],
            cwd=cwd or self.klasor,
            env={**self.ortam, "SAGLIKSIZ_ETIKETLER": sagliksiz},
            capture_output=True,
            encoding="utf-8",
            timeout=60,
            check=False,
        )


@pytest.fixture
def sunucu(tmp_path: Path) -> Sunucu:
    return Sunucu(tmp_path)


@pytest.fixture
def eski_surum_calisan(sunucu: Sunucu) -> Sunucu:
    """Sunucuda 'eski' sürüm doğru veritabanı parolasıyla sağlıklı çalışıyor."""
    sunucu.env_yaz(".env", IMAJ_ETIKETI="eski", POSTGRES_PASSWORD=DB_PAROLASI)
    sunucu.calisiyor("eski")
    return sunucu


ESKI_ORTAM = {"IMAJ_ETIKETI": "eski", "POSTGRES_PASSWORD": DB_PAROLASI}


def test_saglikli_surum_yayina_girer_ve_saglam_ortam_olarak_saklanir(eski_surum_calisan: Sunucu) -> None:
    sonuc = eski_surum_calisan.dagit("yeni")

    assert sonuc.returncode == 0, sonuc.stderr
    assert eski_surum_calisan.calisan_surum == "yeni"
    assert eski_surum_calisan.env_oku()["IMAJ_ETIKETI"] == "yeni"
    assert eski_surum_calisan.env_oku(".env.saglam") == eski_surum_calisan.env_oku()
    assert eski_surum_calisan.surum_kaydi()[-1].endswith(" yeni")


def test_ci_nin_urettigi_yeni_ortam_dosyasi_etkinlesir(eski_surum_calisan: Sunucu) -> None:
    eski_surum_calisan.env_yaz(".env.yeni", POSTGRES_PASSWORD=DB_PAROLASI, DEMO_MODU="true")

    sonuc = eski_surum_calisan.dagit("yeni", ".env.yeni")

    assert sonuc.returncode == 0, sonuc.stderr
    assert eski_surum_calisan.env_oku() == {
        "POSTGRES_PASSWORD": DB_PAROLASI,
        "DEMO_MODU": "true",
        "IMAJ_ETIKETI": "yeni",
    }
    assert not eski_surum_calisan.var_mi(".env.yeni")
    if sys.platform != "win32":  # NTFS'te Unix dosya izinleri yok
        for ad in (".env", ".env.saglam"):
            assert (eski_surum_calisan.klasor / ad).stat().st_mode & 0o777 == 0o600


def test_yeni_ortam_dosyasi_cagrilan_klasore_gore_bulunur(eski_surum_calisan: Sunucu, tmp_path: Path) -> None:
    (tmp_path / "ci.env").write_text(
        ortam_metni(POSTGRES_PASSWORD=DB_PAROLASI), encoding="utf-8", newline="\n"
    )

    sonuc = eski_surum_calisan.dagit("yeni", "ci.env", cwd=tmp_path)

    assert sonuc.returncode == 0, sonuc.stderr
    assert eski_surum_calisan.calisan_surum == "yeni"
    assert not (tmp_path / "ci.env").exists()


def test_yanlis_secretli_ortam_acilmazsa_saglam_ortama_ve_surume_donulur(eski_surum_calisan: Sunucu) -> None:
    # 4 Aralık 2026'daki durum: GitHub'daki POSTGRES_PASSWORD yanlıştı, web veritabanına bağlanamadı
    eski_surum_calisan.env_yaz(".env.yeni", POSTGRES_PASSWORD=YANLIS_PAROLA)

    sonuc = eski_surum_calisan.dagit("yeni", ".env.yeni")

    assert sonuc.returncode == 2, sonuc.stderr
    assert eski_surum_calisan.calisan_surum == "eski"
    assert eski_surum_calisan.env_oku() == ESKI_ORTAM
    son_kayit = eski_surum_calisan.surum_kaydi()[-1]
    assert son_kayit.split()[1] == "eski"
    assert "otomatik geri dönüş" in son_kayit
    for gizli in (DB_PAROLASI, YANLIS_PAROLA):
        assert gizli not in sonuc.stdout + sonuc.stderr


def test_ayni_surum_yeni_ortamla_acilmazsa_eski_ortama_donulur(eski_surum_calisan: Sunucu) -> None:
    eski_surum_calisan.env_yaz(".env.yeni", POSTGRES_PASSWORD=YANLIS_PAROLA)

    sonuc = eski_surum_calisan.dagit("eski", ".env.yeni")

    assert sonuc.returncode == 2, sonuc.stderr
    assert eski_surum_calisan.calisan_surum == "eski"
    assert eski_surum_calisan.env_oku() == ESKI_ORTAM


def test_saglik_kontrolunden_gecmeyen_surumden_onceki_surume_donulur(eski_surum_calisan: Sunucu) -> None:
    sonuc = eski_surum_calisan.dagit("bozuk", sagliksiz="bozuk")

    assert sonuc.returncode == 2, sonuc.stderr
    assert eski_surum_calisan.calisan_surum == "eski"
    assert eski_surum_calisan.env_oku()["IMAJ_ETIKETI"] == "eski"
    assert "bozuk" in sonuc.stderr


def test_yarida_kesilen_dagitimin_biraktigi_ortama_degil_saglam_ortama_donulur(sunucu: Sunucu) -> None:
    # Önceki çalıştırma .env'i değiştirdikten sonra kesildi; site kapalı, son sağlam ortam duruyor
    sunucu.env_yaz(".env.saglam", **ESKI_ORTAM)
    sunucu.env_yaz(".env", IMAJ_ETIKETI="yarim", POSTGRES_PASSWORD=YANLIS_PAROLA)

    sonuc = sunucu.dagit("yeni", sagliksiz="yeni")

    assert sonuc.returncode == 2, sonuc.stderr
    assert sunucu.calisan_surum == "eski"
    assert sunucu.env_oku() == ESKI_ORTAM


def test_saglikli_olmamis_ortama_geri_donulmez(sunucu: Sunucu) -> None:
    # Başarısız ilk dağıtımın bıraktığı .env hiç sağlıklı açılmadı; geri dönüş hedefi olamaz
    sunucu.env_yaz(".env", IMAJ_ETIKETI="ilk", POSTGRES_PASSWORD=YANLIS_PAROLA)

    sonuc = sunucu.dagit("ikinci")

    assert sonuc.returncode == 1
    assert "önceki sürüm yok" in sonuc.stderr
    assert not sunucu.var_mi(".env.saglam")
    assert sunucu.surum_kaydi() == []


def test_ilk_dagitim_acilmazsa_donulecek_surum_olmadigi_soylenir(sunucu: Sunucu) -> None:
    sunucu.env_yaz(".env.yeni", POSTGRES_PASSWORD=YANLIS_PAROLA)

    sonuc = sunucu.dagit("ilk", ".env.yeni")

    assert sonuc.returncode == 1
    assert sunucu.calisan_surum is None
    assert "önceki sürüm yok" in sonuc.stderr
    assert sunucu.surum_kaydi() == []


def test_geri_donus_de_basarisizsa_elle_bakilmasi_istenir(eski_surum_calisan: Sunucu) -> None:
    sonuc = eski_surum_calisan.dagit("bozuk", sagliksiz="bozuk eski")

    assert sonuc.returncode == 1
    assert eski_surum_calisan.calisan_surum is None
    assert "geri dönüş de başarısız" in sonuc.stderr


def test_yeni_ortam_dosyasi_bulunamazsa_hicbir_sey_degismez(eski_surum_calisan: Sunucu) -> None:
    sonuc = eski_surum_calisan.dagit("yeni", ".env.yok")

    assert sonuc.returncode == 1
    assert eski_surum_calisan.calisan_surum == "eski"
    assert eski_surum_calisan.env_oku() == ESKI_ORTAM
    assert not eski_surum_calisan.var_mi(".env.saglam")


def test_env_yoksa_ve_yeni_ortam_verilmezse_hicbir_sey_baslatilmaz(sunucu: Sunucu) -> None:
    sonuc = sunucu.dagit("yeni")

    assert sonuc.returncode == 1
    assert ".env yok" in sonuc.stderr
    assert sunucu.calisan_surum is None
