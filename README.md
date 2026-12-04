# Kekik Lokanta · Restoran QR sipariş ve canlı mutfak ekranı

Müşteriler masadaki **imzalı QR kodla** hesap açmadan sipariş verir, mutfak siparişleri
**sayfa yenilenmeden** (Server-Sent Events) canlı bir ekranda izler, hesap **kişi sayısına eşit**
ya da **kalem bazında** bölünerek ödenir. Arka plan işleri (hazırlık süresi tahmini, gün sonu
raporu) Redis kuyruğu üzerinden ayrı bir worker servisinde çalışır.

| Ekran | Adres | Kim kullanır |
|---|---|---|
| Giriş sayfası | `/` | Herkes |
| Müşteri menüsü | `/m/<qr-kodu>` (masadaki QR açar) | Müşteri (telefon) |
| Mutfak ekranı | `/mutfak/` | Mutfak (tablet) |
| Personel paneli | `/panel/` | Garson ve yönetici (laptop) |
| API belgesi (OpenAPI) | `/api/docs` | Geliştirici |
| Sağlık | `/saglik` | İzleme |

## Hızlı kurulum

Gereken tek şey Docker (Compose ile). Depoyu boş bir klasöre klonlayıp:

```bash
cp .env.example .env
docker compose up -d --build
```

İlk derleme birkaç dakika sürer. Ardından `docker compose ps` beş servisi de `healthy` gösterir
ve uygulama **http://localhost** adresinde açılır. Veritabanı boşsa açılışta menü, 12 masa ve
demo hesapları kendiliğinden yüklenir.

| Hesap | Kullanıcı adı | Parola |
|---|---|---|
| Yönetici | `yonetici` | `.env` içindeki `SEED_PAROLA` (varsayılan `demo12345`) |
| Garson | `garson` (ve `garson2`) | aynı |
| Mutfak | `mutfak` | aynı |

> 80 numaralı port doluysa `.env` içinde `HTTP_PORTU=8080` yapıp `http://localhost:8080` kullanın.

Sunumdan önce temiz demo verisi (bugüne dağılmış geçmiş siparişlerle) kurmak için:

```bash
docker compose exec web python -m app.seed --sifirla --demo
```

## Mimari

```
 Telefon (müşteri)   Tablet (mutfak)   Laptop (panel)
          \                |                /
           └──── HTTPS / REST + SSE ───────┘
                           │
                 ┌─────────▼─────────┐
                 │ nginx             │  arayüz dosyaları, /api → web, SSE tamponsuz
                 └─────────┬─────────┘  (dışarıya açılan tek servis)
                 ┌─────────▼─────────┐        ┌────────────┐
                 │ web               │◄──────►│ postgres   │ kalıcı veri
                 │ Gunicorn+FastAPI  │        └────────────┘
                 └─────────┬─────────┘        ┌────────────┐
                           └─────────────────►│ redis      │ önbellek, giriş sınırı,
                 ┌───────────────────┐        │            │ RQ kuyruğu, olay yayını
                 │ worker (RQ)       │◄──────►└────────────┘
                 └───────────────────┘
```

| Servis | Görevi |
|---|---|
| `nginx` | Arayüzü sunar, `/api` ve `/saglik`'i web'e iletir; canlı akışta tamponlamayı kapatır. Sunucuda HTTPS. |
| `web` | FastAPI uygulaması (Gunicorn + Uvicorn worker). Açılışta migration uygular. |
| `worker` | RQ worker: hazırlık süresi tahmini ve gün sonu raporu. |
| `postgres` | Veriler (`pgveri` volume'ü). |
| `redis` | Rapor önbelleği, giriş denemesi sayacı, iş kuyruğu (AOF açık, `redisveri` volume'ü) ve canlı olay kanalı. |

Her serviste healthcheck ve `restart: unless-stopped` vardır. Yeni sipariş verildiğinde web,
veritabanı işlemini bitirdikten sonra olayı Redis kanalına yayınlar; SSE bağlantısı olayı mutfak
ekranına iletir (ölçülen süre genelde 1 saniyenin altında). Ekran her bağlantıda listeyi baştan
yüklediği için bağlantı kopsa bile sipariş kaçmaz.

## İş kuralları ve durum kodları

| Kural | Sonuç |
|---|---|
| Oturumu kapalı masanın bağlantısıyla sipariş (T1) | `409` |
| “Tükendi” işaretli ürünün siparişi (T2) | `409` |
| Kalem durumu yalnızca ileri gider: alındı → hazırlanıyor → hazır → servis edildi; geri dönüş (T3), atlama, aynı duruma geçiş | `409` |
| İmzası bozuk QR bağlantısı | `403` (biçimi bozuksa `400`) |
| Masa oturumunu garson dışında biri (ör. müşteri) açmaya çalışırsa | `403` |
| Mutfak menüye ürün eklemeye ya da masa kapatmaya çalışırsa | `403` |
| Ödemesi tamamlanmamış masayı kapatma | `409` |
| Aynı hesap parçasını ikinci kez ödeme, kalandan fazla ödeme | `409` |
| Token yok / geçersiz | `401` · rol yetmiyor: `403` |
| Bozuk JSON | `400` · alan hataları (ör. adet 0, `boyut` > 100): `422` |
| Gövde ya da görsel çok büyük | `413` · görsel türü JPEG/PNG/WEBP değil: `415` |
| Aynı kullanıcı adıyla dakikada 5 hatalı girişten sonra | `429` |

Bütün hatalar `{"hata": "açıklama"}` biçimindedir. Para alanları hem TL (`tutar`) hem kuruş
(`tutar_kurus`, tam sayı) olarak döner; hesaplar kuruş cinsinden tam sayıyla yapılır.

**Hesap bölme:** Eşit bölmede herkes aşağı yuvarlanmış payı öder, kuruş farkı son kişiye eklenir
(100,00 TL / 3 = 33,33 + 33,33 + 33,34). Kalem bazında bölmede atanmayan kalemler son kişiye
eklenir; kalem bazında bölme ödeme başlamadan yapılır. Parçaların toplamı her zaman hesaba eşittir.
Hesap bölündükten sonra yeni sipariş gelirse bölme geçersiz olur, kalan tutar yeniden bölünür.

**Hazırlık tahmini (worker):** `TAHMIN_TABAN_DK + kuyruktaki kalem adedi × TAHMIN_KALEM_BASI_DK /
MUTFAK_KAPASITESI`. Kuyruktaki kalem adedi, siparişin önündeki ve kendisindeki henüz hazır olmamış
kalemlerdir; kuyruk uzadıkça tahmin artar. Sonuç `/api/bildirimler`'e yazılır.

## Kabul testlerini deneme

**Otomatik:** sistem ayaktayken (Python 3.12+ gerekir):

```bash
pip install -r backend/requirements-dev.txt
cd backend
KABUL_ADRESI=http://localhost pytest tests/kabul -v   # T1–T3, ortak testler, 3 sn kuralı
pytest tests/birim                                    # iş mantığı birim testleri
```

**Panelden:** yönetici olarak `/panel/` → **Kural Laboratuvarı** → *Tümünü sırayla çalıştır*. Her
senaryo gerçek istek gönderir ve dönen kodu gösterir (`DEMO_MODU=true` gerekir).

**Elle (curl):**

```bash
# Yönetici token'ı ve kapalı bir masanın QR kodu
TOKEN=$(curl -s -X POST localhost/api/auth/giris -H 'Content-Type: application/json' \
  -d '{"kullanici_adi":"yonetici","parola":"demo12345"}' | python -c "import sys,json;print(json.load(sys.stdin)['token'])")
KOD=$(curl -s localhost/api/masalar/1/qr -H "Authorization: Bearer $TOKEN" | python -c "import sys,json;print(json.load(sys.stdin)['kod'])")

# T1: kapalı masanın bağlantısıyla sipariş → 409
curl -i -X POST localhost/api/qr/$KOD/siparisler -H 'Content-Type: application/json' \
  -d '{"kalemler":[{"urun_id":1,"adet":1}]}'

# T2: ürünü tükendi yap (mutfak ya da yönetici), sonra açık bir masadan sipariş ver → 409
curl -X PATCH localhost/api/urunler/1/tukendi -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"tukendi":true}'

# T3: hazır bir kalemi hazırlanıyor yap → 409
curl -i -X PATCH localhost/api/kalemler/<kalem_id>/durum -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"durum":"hazirlaniyor"}'
```

Müşteri iki yoldan sipariş verebilir: QR kodunu `POST /api/qr/giris` ile müşteri token'ına çevirip
`POST /api/siparisler`, ya da token'sız `POST /api/qr/<kod>/siparisler`. Masa oturumunu garson
açar: `POST /api/masalar/<id>/oturum` (garson token'ı).

## Ortam değişkenleri

Bütün ayarlar ve süreler `.env` ile değiştirilebilir; testlerde süreler kısaltılabilir.
Depoda yalnızca `.env.example` bulunur.

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `RESTORAN_ADI` | Kekik Lokanta | Ekranlarda görünen ad |
| `GENEL_ADRES` | http://localhost | QR bağlantılarının adresi (telefonun erişebileceği adres) |
| `SAAT_DILIMI` | Europe/Istanbul | Rapor saatleri bu saate göre gruplanır |
| `LOG_SEVIYESI` | INFO | Uygulama logları stdout'a yazılır |
| `DEMO_MODU` | true | Kural Laboratuvarı'nın rol token'ı alabilmesi (yalnız yönetici) |
| `HTTP_PORTU` | 80 | nginx'in dışarı açılan portu |
| `POSTGRES_DB` / `POSTGRES_USER` / `POSTGRES_PASSWORD` | restoran / restoran / … | Veritabanı |
| `REDIS_URL` | redis://redis:6379/0 | Redis |
| `JWT_GIZLI_ANAHTAR`, `QR_GIZLI_ANAHTAR` | (geliştirme değeri) | En az 16 karakter; üretimde rastgele |
| `JWT_SURE_DK` | 480 | Personel token süresi |
| `MUSTERI_TOKEN_SURE_DK` | 240 | Müşteri (QR) token süresi |
| `AKIS_BILET_SURE_SN` | 300 | Canlı akış bileti süresi |
| `BCRYPT_TUR` | 12 | bcrypt maliyeti |
| `KAYIT_ACIK` | true | Açık kayıt (yalnızca garson/mutfak rolü) |
| `GIRIS_DENEME_LIMITI` / `GIRIS_DENEME_PENCERESI_SN` | 5 / 60 | Giriş sınırı (429) |
| `SAYFA_VARSAYILAN_BOYUT` / `SAYFA_MAKS_BOYUT` | 20 / 100 | Sayfalama |
| `ISTEK_MAKS_BAYT` / `YUKLEME_MAKS_BAYT` | 1 MB / 2 MB | Gövde ve görsel sınırı (413) |
| `ONBELLEK_SN` | 60 | Rapor önbelleği süresi (`X-Cache`) |
| `SIPARIS_MAKS_ADET` / `SIPARIS_MAKS_KALEM` / `HESAP_MAKS_KISI` | 50 / 30 / 50 | İş kuralı sınırları |
| `TAHMIN_TABAN_DK` / `TAHMIN_KALEM_BASI_DK` / `MUTFAK_KAPASITESI` | 5 / 2 / 3 | Hazırlık tahmini |
| `KUYRUK_ADI` / `IS_ZAMAN_ASIMI_SN` / `IS_SONUC_SAKLAMA_SN` | varsayilan / 120 / 86400 | RQ |
| `WEB_WORKER_SAYISI` / `WEB_ZAMAN_ASIMI_SN` | 2 / 60 | Gunicorn |
| `SEED_OTOMATIK` / `SEED_PAROLA` | true / demo12345 | Boş veritabanında örnek veri ve demo parolası |
| `GIT_SHA`, `IMAJ_ONEKI`, `IMAJ_ETIKETI` | boş / restoran-qr / yerel | Sürüm ve imaj adları (CI doldurur) |

`/saglik` yanıtındaki `surum`, çalışan imajın commit SHA'sıdır: CI'da derleme argümanıyla, yerelde
temiz bir klonda `.git` klasöründen okunur.

## Yedekleme ve geri yükleme

```bash
./yedekle.sh                                  # yedekler/restoran-<tarih>.dump
./geri_yukle.sh                               # en yeni yedeği geri yükler
./geri_yukle.sh yedekler/restoran-....dump    # belirli bir yedek
```

`pg_dump`/`pg_restore` postgres konteynerinin içinde çalışır; geri yükleme tek işlemdir.

## Sunucuya dağıtım (CI/CD) ve geri dönüş

`main` dalına her birleştirmede **Dağıtım** iş akışı imajları commit SHA'sıyla etiketleyip
GHCR'ye gönderir, sunucunun `.env` dosyasını GitHub Secrets'tan üretir, `dagit.sh` ile sunucuyu
günceller ve `/saglik` yeni SHA'yı gösterene kadar bekler; yeni sürüm açılmazsa önceki sürüme
kendiliğinden döner (aşağıda "Otomatik geri dönüş"). **CI** iş akışı her push'ta birim
testlerini, temiz kurulumu (`cp .env.example .env && docker compose up`) ve kabul testlerini çalıştırır.

**Bir kez yapılacaklar:**

1. Ubuntu sunucuda: `sudo bash deploy/sunucu-hazirla.sh <kullanıcı>` (Docker, güvenlik duvarı:
   yalnızca 22/80/443, certbot). Alan adı sunucunun IP adresine yönlenmeli; Azure'da genel IP'nin
   DNS etiketi yeterlidir (aşağıdaki "Canlı sunucu" bölümü).
2. GitHub → Settings → Secrets and variables → Actions:

   | Tür | Ad | Değer |
   |---|---|---|
   | Secret | `SUNUCU_ADRESI` | Sunucu IP'si ya da alan adı |
   | Secret | `SUNUCU_KULLANICI` | SSH kullanıcısı |
   | Secret | `SUNUCU_SSH_ANAHTARI` | Bu kullanıcıya erişen özel SSH anahtarı |
   | Secret | `POSTGRES_PASSWORD`, `JWT_GIZLI_ANAHTAR`, `QR_GIZLI_ANAHTAR` | Rastgele değerler (`openssl rand -hex 32`) |
   | Secret | `SEED_PAROLA` | Demo hesaplarının sunucudaki parolası |
   | Variable | `ALAN_ADI` | ör. `kekiklokanta.swedencentral.cloudapp.azure.com` |
   | Variable | `DEMO_MODU` | Sunumda Kural Laboratuvarı için `true` |

3. `main`'e bir değişiklik gönderin. İlk dağıtım sertifika olmadığı için yalnızca HTTP ile açılır
   (`dagit.sh` sağlık kontrolünü HTTPS olmazsa HTTP ile yapar). Sonra sertifikayı alın:
   ```bash
   sudo certbot certonly --webroot -w /var/www/certbot -d <alan-adı> --agree-tos -m <e-posta> \
     --deploy-hook "docker restart restoran-qr-nginx-1"
   cd ~/restoran-qr && docker compose -f compose.yaml -f compose.prod.yaml restart nginx
   ```
   nginx sertifikayı bulunca HTTPS'e geçer, HTTP isteklerini HTTPS'e yönlendirir. certbot'un
   zamanlayıcısı sertifikayı kendiliğinden yeniler, `--deploy-hook` ardından nginx'i yeniden başlatır.
   8000 portu dışarıya kapalıdır; yalnızca nginx yayın yapar.

**Otomatik geri dönüş:** CI yeni `.env`'i çalışanın üstüne yazmaz, `.env.yeni` olarak gönderir.
Geri dönüş hedefi `.env.saglam`'dır: sağlıklı açıldığı doğrulanmış son ortam. `dagit.sh` başlarken
site `.env`'deki sürümle sağlıklı yanıt veriyorsa o `.env`'i `.env.saglam` olarak saklar; yarıda
kalmış ya da başarısız bir dağıtımın bıraktığı `.env` hiç doğrulanmadığı için hedef olamaz. Yeni
sürüm açılamazsa (`docker compose up` hata verirse ya da `/saglik` 3 dakika içinde yeni SHA'yı
göstermezse) `.env.saglam`'a ve onun sürümüne kendiliğinden döner; iş akışı yine başarısız görünür
(çıkış kodu 2) ve `surumler.log`'a geri dönüş satırı düşer. Doğrulanmış bir önceki sürüm yoksa (ör.
ilk dağıtım) dönülmez, çıkış kodu 1 olur. Canlı sunucuda denendi (2026-12-04): var olmayan imaj
etiketinde konteynerlere dokunulmadan ve kesintisiz döndü; yanlış veritabanı parolasında web açılmadı,
site yaklaşık 25 saniye kesildi ve eski ortamla kendiliğinden geri geldi. Davranış
`backend/tests/birim/test_dagit_betigi.py` ile de test edilir; testte docker ve curl taklit edilir.

**Elle önceki sürüme dönüş (sunucuda):**

```bash
cd ~/restoran-qr
./rollback.sh                 # yayına girmiş son sürümleri listeler
./rollback.sh <önceki-sha>    # o sürüme döner; /saglik eski SHA'yı gösterince biter
```

Hedef sürüm açılmazsa yukarıdaki gibi sağlıklı son sürüme geri dönülür. `surumler.log` yalnızca
gerçekten yayına giren sürümleri ve geri dönüşleri tutar. `dagit.sh` imajı çekemezse (ör. GHCR
girişi yoksa) sunucuda duran imajla devam eder; imaj sunucuda da yoksa yeni sürüm açılamaz ve
önceki sürüme dönülür.

### Canlı sunucu (Azure for Students)

| | |
|---|---|
| Adres | https://kekiklokanta.swedencentral.cloudapp.azure.com |
| Sanal makine | `restoran-sunucu` · Standard_B2ls_v2 (2 vCPU, 4 GB) · Ubuntu 24.04 · swedencentral |
| Kaynak grubu | `restoran-qr` |
| Ağ | Statik genel IP, DNS etiketi `kekiklokanta`; ağ güvenlik grubunda yalnızca 22/80/443 açık |

Azure for Students aboneliği yalnızca birkaç bölgeye izin verir (izin listesi
`az policy assignment list` ile görülür). germanywestcentral'da B2ls_v2 kapasitesi olmadığı için
swedencentral seçildi. Krediyi korumak için makine kullanılmadığında durdurulur; disk, IP ve alan
adı korunur, konteynerler açılışta kendiliğinden başlar:

```bash
az vm deallocate -g restoran-qr -n restoran-sunucu   # durdur (işlem ücreti durur)
az vm start      -g restoran-qr -n restoran-sunucu   # yeniden başlat
```

## Proje yapısı

```
compose.yaml, compose.prod.yaml   beş servis; sunucu için HTTPS ve GHCR imajları
.env.example                      bütün ayarlar (gerçek .env depoya girmez)
yedekle.sh, geri_yukle.sh         veritabanı yedeği
dagit.sh, rollback.sh             sunucuda sürüm güncelleme; otomatik ve elle geri dönüş
backend/
  app/alan/                       saf iş mantığı: para bölme, durum makinesi, QR imzası, tahmin
  app/api/                        uç noktalar (ince)
  app/servisler/                  iş kuralları ve veritabanı işlemleri
  app/isler/                      worker işleri (RQ)
  app/modeller/, migrations/      SQLAlchemy modelleri, Alembic migration'ları
  tests/birim/, tests/kabul/      birim testleri, uçtan uca kabul testleri
frontend/                         derleme adımı olmayan arayüz: m/ (müşteri), mutfak/, panel/, ortak/
nginx/                            nginx yapılandırması ve HTTP/HTTPS şablonları
deploy/sunucu-hazirla.sh          sunucunun ilk kurulumu
docs/sunum.md                     canlı gösterim senaryosu
```

## Sorun giderme

- **Servis `unhealthy`:** `docker compose logs web --tail 100` (ya da `worker`, `nginx`).
- **Telefon QR'ı açamıyor:** `GENEL_ADRES` telefonun erişebileceği adres olmalı (yerel ağda
  laptop IP'si, ör. `http://192.168.43.20`). Değiştirince: `docker compose up -d web`.
- **Mutfak ekranında ses yok:** tarayıcılar sesi ancak bir dokunuştan sonra açar; “Mutfak ekranını
  başlat” düğmesi bunun içindir.
