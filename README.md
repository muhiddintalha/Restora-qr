<div align="center">

# Kekik Lokanta

**Restoran QR sipariş ve canlı mutfak ekranı**

Masadaki imzalı QR ile hesap açmadan sipariş · saniyeler içinde mutfağa düşen canlı fişler · kuruşu kuruşuna bölünen hesap

[![CI](https://github.com/muhiddintalha/Restora-qr/actions/workflows/ci.yml/badge.svg)](https://github.com/muhiddintalha/Restora-qr/actions/workflows/ci.yml)
[![Dağıtım](https://github.com/muhiddintalha/Restora-qr/actions/workflows/dagit.yml/badge.svg)](https://github.com/muhiddintalha/Restora-qr/actions/workflows/dagit.yml)
![Python 3.13](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![PostgreSQL 17](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)
![Redis 7.4](https://img.shields.io/badge/Redis-7.4-DC382D?logo=redis&logoColor=white)
![nginx](https://img.shields.io/badge/nginx-HTTP%2F2-009639?logo=nginx&logoColor=white)
![Docker Compose](https://img.shields.io/badge/Docker_Compose-5_servis-2496ED?logo=docker&logoColor=white)

[**Canlı sürüm**](https://kekiklokanta.swedencentral.cloudapp.azure.com) · [Hızlı kurulum](#hızlı-kurulum) · [Ekranlar](#ekranlar) · [Mimari](#mimari) · [Testler](#testler) · [Dağıtım](#dağıtım-cicd-ve-geri-dönüş) · [Hata analizi](docs/hata-analizi.md) · [Sunum senaryosu](docs/sunum.md)

<br>

<img src="docs/ekran/vitrin.png" alt="Laptopta personel panelinin masa planı, tablette canlı mutfak ekranı, telefonda müşteri menüsü" width="100%">

<sub>Laptopta personel paneli, tablette mutfak ekranı, telefonda müşteri menüsü. Hepsi aynı kurulumdan alınmış gerçek ekran görüntüleri.</sub>

</div>

<br>

Müşteri masadaki **imzalı QR kodu** okutup hesap açmadan sipariş verir. Sipariş **sayfa
yenilenmeden** (Server-Sent Events) mutfaktaki tablete düşer. Garson masayı ve hesabı laptoptan
yönetir; hesap **kişi sayısına eşit** ya da **kalem bazında** bölünür. Hazırlık süresi tahmini ve
gün sonu raporu Redis kuyruğu üzerinden ayrı bir **worker** serviste çalışır. Bütün sistem tek
komutla, beş Docker servisi olarak ayağa kalkar.

## Öne çıkanlar

- **Hesapsız sipariş, imzalı QR.** Masa oturumunu garson açar. Masadaki QR, HMAC-SHA256 ile
  imzalanmış bir bağlantıdır: tek karakteri değişen kod `403`, kapalı masanın koduyla sipariş `409` alır.
- **Canlı mutfak ekranı.** Sipariş, veritabanı işlemi biter bitmez Redis pub/sub ve SSE ile tablete
  düşer; ölçülen süre genelde 1 saniyenin altındadır. Sesli uyarı ve ekranı uyanık tutma vardır.
  Bağlantı koparsa ya da tablet uyursa liste kendiliğinden toparlanır.
- **Yalnızca ileri giden durumlar.** alındı → hazırlanıyor → hazır → servis edildi. Geri dönüş,
  atlama ya da aynı duruma geçiş `409` alır; iki ekran aynı kaleme aynı anda dokunursa yalnızca biri geçer.
- **Kuruşu kuruşuna hesap.** Eşit ya da kalem bazında bölme, kuruş cinsinden tam sayıyla yapılır.
  Parçaların toplamı her zaman hesaba eşittir; bu, özellik tabanlı testlerle denenir.
- **Arka plan işleri.** RQ worker hazırlık süresini mutfak kuyruğuna göre tahmin eder ve gün sonu
  raporunu üretir. Worker kapalıyken iş kaybolmaz.
- **Kural Laboratuvarı.** 17 kabul senaryosunu panelden gerçek isteklerle çalıştırır ve dönen durum
  kodunu gösterir.
- **Tek komutla kurulum, kendini koruyan dağıtım.** Her serviste healthcheck vardır. `main`'e
  gönderilen değişiklik testlerden geçince yaklaşık 3,5 dakikada yayına girer; testleri kırık sürüm
  yayına girmez, açılmayan sürümde sağlıklı son sürüme kendiliğinden dönülür.

## Ekranlar

| Ekran | Adres | Kim kullanır |
|---|---|---|
| Giriş sayfası | `/` | Herkes |
| Müşteri menüsü | `/m/<qr-kodu>` (masadaki QR açar) | Müşteri · telefon |
| Mutfak ekranı | `/mutfak/` | Mutfak · tablet |
| Personel paneli | `/panel/` | Garson ve yönetici · laptop |
| API belgesi (OpenAPI) | `/api/docs` | Geliştirici |
| Sağlık | `/saglik` | İzleme |

### Müşteri · telefon

QR'ı okutan müşteri uygulama indirmeden, hesap açmadan menüyü görür. Siparişin her adımı telefonda
canlı izlenir; hesap telefondan bölünüp ödenir.

<table>
  <tr>
    <td align="center" width="33%"><img src="docs/ekran/musteri-menu.png" width="230" alt="Masa 1 karşılama kartı, kategori sekmeleri ve fiyatlı ürün kartlarıyla müşteri menüsü"><br><b>1 · Menü</b><br><sub>Masaya özel karşılama, kategoriler</sub></td>
    <td align="center" width="33%"><img src="docs/ekran/musteri-urun.png" width="230" alt="Izgara köfte için porsiyon ve yan ürün seçimi, adet ve Sepete ekle düğmesi"><br><b>2 · Seçenekler</b><br><sub>Porsiyon ve yan ürün, fiyat farkıyla</sub></td>
    <td align="center" width="33%"><img src="docs/ekran/musteri-sepet.png" width="230" alt="Sepette iki ürün, sipariş notu alanı, toplam ve Siparişi mutfağa gönder düğmesi"><br><b>3 · Sepet</b><br><sub>Adet, sipariş notu, toplam</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/ekran/musteri-gonderildi.png" width="230" alt="Siparişiniz mutfakta onayı, sipariş numarası ve Siparişimi izle düğmesi"><br><b>4 · Mutfağa gitti</b><br><sub>Sipariş numarası ve onay</sub></td>
    <td align="center"><img src="docs/ekran/musteri-takip.png" width="230" alt="Siparişlerim ekranında yaklaşık 12 dakikalık tahmin ve kalemlerin durum çubukları"><br><b>5 · Canlı takip</b><br><sub>Worker'dan gelen hazırlık tahmini</sub></td>
    <td align="center"><img src="docs/ekran/musteri-hesap.png" width="230" alt="Kalan tutar; tamamı, eşit böl ve kalem bazında ödeme seçenekleri; adisyon"><br><b>6 · Hesap</b><br><sub>Tamamı, eşit ya da kalem bazında</sub></td>
  </tr>
</table>

### Mutfak · tablet

<img src="docs/ekran/mutfak.png" alt="Koyu temalı mutfak ekranı: Yeni, Hazırlanıyor ve Hazır sütunlarında masa fişleri, bekleme sayaçları ve durum düğmeleri" width="100%">

Fişler üç sütunda akar: **Yeni → Hazırlanıyor → Hazır**. Her fişte masanın bekleme süresi sayar,
yeni sipariş zil sesiyle düşer. Stok ekranında tükendi olarak işaretlenen ürün, müşterinin
menüsünde anında “TÜKENDİ” görünür.

### Personel paneli · laptop

<table>
  <tr>
    <td width="50%"><img src="docs/ekran/panel-masalar.png" width="380" alt="Salon, bahçe ve teras bölümlerinde masa planı; açık masalarda tutar ve mutfak durumu"></td>
    <td width="50%"><img src="docs/ekran/panel-masa.png" width="380" alt="Masa 3 çekmecesi: kalemlerin durumu, Servis et düğmesi, kalan hesap ve tahsilat düğmeleri"></td>
  </tr>
  <tr>
    <td><b>Masalar.</b> Salon planı; açık masada tutar, mutfaktaki ve hazır bekleyen kalem sayısı. Hazır kalemi olan masa yeşil nabızla öne çıkar.</td>
    <td><b>Masa ayrıntısı.</b> Masayı açma, QR kodunu gösterme, hazır kalemi servis etme, nakit ya da kartla tahsilat ve masayı kapatma.</td>
  </tr>
  <tr>
    <td><img src="docs/ekran/panel-raporlar.png" width="380" alt="Raporlar: saatlik sipariş yoğunluğu grafiği, ciro, en çok satanlar ve gün sonu raporu"></td>
    <td><img src="docs/ekran/panel-sistem.png" width="380" alt="Sistem: dört servisin durumu, çalışan sürümün commit SHA'sı ve kuyruk istatistikleri"></td>
  </tr>
  <tr>
    <td><b>Raporlar</b> (yönetici). Saatlik yoğunluk, ciro ve en çok satanlar; sonuç Redis'te önbelleklenir (<code>X-Cache</code>). Gün sonu raporu worker'da üretilir.</td>
    <td><b>Sistem</b> (yönetici). Servislerin sağlığı, çalışan imajın commit SHA'sı, kuyruktaki ve başarısız işler, worker sayısı.</td>
  </tr>
</table>

### Kural Laboratuvarı

<img src="docs/ekran/panel-kurallar.png" alt="Kural Laboratuvarı: 17 senaryonun 17'si beklenen kodu döndürdü; her kartta istek, yanıt ve beklenen durum kodu" width="100%">

Yönetici panelindeki laboratuvar iş kurallarını ve durum kodlarını gerçek isteklerle canlı dener:
T1/T2/T3, `401`/`403`/`429`, `400`/`413`/`415`/`422` ve önbellek. Her kart gönderilen isteği, dönen
yanıtı ve beklenen kodu gösterir (`DEMO_MODU=true` gerekir).

## Hızlı kurulum

Gereken tek şey Docker (Compose ile). Depoyu boş bir klasöre klonlayıp:

```bash
cp .env.example .env
docker compose up -d --build
```

İlk derleme birkaç dakika sürer (taban imajlar ve Python paketleri indirilir). Ardından
`docker compose ps` beş servisi de `healthy` gösterir ve uygulama **http://localhost** adresinde
açılır. Veritabanı boşsa açılışta menü, 12 masa ve demo hesapları kendiliğinden yüklenir.

| Hesap | Kullanıcı adı | Parola |
|---|---|---|
| Yönetici | `yonetici` | `.env` içindeki `SEED_PAROLA` (varsayılan `demo12345`) |
| Garson | `garson` (ve `garson2`) | aynı |
| Mutfak | `mutfak` | aynı |

> [!TIP]
> **Telefonla denemek için** `.env`'de `GENEL_ADRES`'i bilgisayarın yerel ağ adresine çevirin
> (ör. `GENEL_ADRES=http://192.168.1.20`) ve `docker compose up -d` çalıştırın. QR bağlantıları bu
> adresle üretilir; adres `localhost` kalırsa panel, QR kodunun altında uyarı gösterir.

> [!NOTE]
> **80 numaralı port doluysa** `.env`'de `HTTP_PORTU=8080` **ve** `GENEL_ADRES=http://localhost:8080`
> yapın (QR bağlantıları portu da içermeli), sonra `http://localhost:8080` adresini açın.

Sunumdan önce temiz demo verisi (bugüne dağılmış geçmiş siparişlerle) kurmak için:

```bash
docker compose exec web python -m app.seed --sifirla --demo
```

Sıfırlama açık ekranlara haber vermez; ardından açık sayfaları yenileyin.

## Mimari

```mermaid
flowchart LR
    subgraph cihazlar["Cihazlar"]
        direction TB
        tel["Telefon<br/>müşteri"]
        tab["Tablet<br/>mutfak"]
        lap["Laptop<br/>panel"]
    end

    subgraph servisler["Docker Compose"]
        nginx["nginx<br/>ters vekil<br/>SSE · HTTPS"]
        web["web<br/>FastAPI<br/>Gunicorn"]
        worker["worker<br/>RQ işleri"]
        pg[("PostgreSQL 17")]
        redis[("Redis 7.4<br/>olay kanalı<br/>iş kuyruğu")]
    end

    tel & tab & lap -->|"REST + SSE"| nginx
    nginx -->|"/api · /saglik"| web
    web --> pg
    web --> redis
    worker --> redis
    worker --> pg

    classDef cihaz fill:#f6f1e7,stroke:#c9851b,color:#1e1c18
    classDef servis fill:#2f5e3a,stroke:#1f4329,color:#ffffff
    classDef veri fill:#fbefd5,stroke:#c9851b,color:#1e1c18
    class tel,tab,lap cihaz
    class nginx,web,worker servis
    class pg,redis veri
```

| Servis | Görevi |
|---|---|
| `nginx` | Arayüzü sunar, `/api` ve `/saglik`'i web'e iletir; canlı akışta tamponlamayı kapatır. Dışarıya açılan tek servistir; sunucuda HTTPS ve HTTP/2. |
| `web` | FastAPI uygulaması (Gunicorn + Uvicorn worker). Açılışta migration uygular. |
| `worker` | RQ worker: hazırlık süresi tahmini ve gün sonu raporu. |
| `postgres` | Veriler (`pgveri` volume'ü). |
| `redis` | Rapor önbelleği, giriş ve sipariş sınırı sayaçları, iş kuyruğu (AOF açık, `redisveri` volume'ü) ve canlı olay kanalı. |

Her serviste healthcheck ve `restart: unless-stopped` vardır. Yeni sipariş verildiğinde web,
veritabanı işlemini bitirdikten sonra olayı Redis kanalına yayınlar; SSE bağlantısı olayı mutfak
ekranına iletir (ölçülen süre genelde 1 saniyenin altında). Ekran her bağlantıda listeyi baştan
yüklediği için bağlantı kopsa bile sipariş kaçmaz.

### Bir siparişin yolculuğu

```mermaid
sequenceDiagram
    autonumber
    participant M as Telefon (müşteri)
    participant W as web
    participant P as PostgreSQL
    participant R as Redis
    participant K as worker
    participant E as Tablet (mutfak)

    E->>W: Bilet al, GET /api/akis ile bağlan (SSE)
    W->>R: Olay kanalına abone ol
    W-->>E: bağlandı
    E->>W: Listeyi baştan yükle
    M->>W: POST /api/qr/{kod}/siparisler
    Note over W: QR imzası, masa oturumu açık mı, ürün tükendi mi
    W->>P: Sipariş ve kalemler (tek işlem)
    W->>R: Commit sonrası olayı yayınla, tahmin işini kuyruğa ekle
    W-->>M: 201 ve sipariş numarası
    R-->>W: siparis_olustu
    W-->>E: SSE olayı: fiş ekrana düşer, zil çalar
    K->>R: İşi al
    K->>P: Önündeki hazır olmayan kalemleri say, bildirimi kaydet
    K->>R: hazirlik_tahmini olayını yayınla
    R-->>W: Olay
    W-->>M: SSE olayı: "≈ 12 dk"
```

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
| Aynı masa oturumundan dakikada 10'dan fazla müşteri siparişi (QR bağlantısı ya da müşteri token'ı; IP'ye bakılmaz, personel siparişi sayılmaz) | `429` |

Bütün hatalar `{"hata": "açıklama"}` biçimindedir. Para alanları hem TL (`tutar`) hem kuruş
(`tutar_kurus`, tam sayı) olarak döner; hesaplar kuruş cinsinden tam sayıyla yapılır.

**Hesap bölme:** Eşit bölmede herkes aşağı yuvarlanmış payı öder, kuruş farkı son kişiye eklenir
(100,00 TL / 3 = 33,33 + 33,33 + 33,34). Kalem bazında bölmede atanmayan kalemler son kişiye
eklenir; kalem bazında bölme ödeme başlamadan yapılır. Parçaların toplamı her zaman hesaba eşittir.
Hesap bölündükten sonra yeni sipariş gelirse bölme geçersiz olur, kalan tutar yeniden bölünür.

**Hazırlık tahmini (worker):** `TAHMIN_TABAN_DK + kuyruktaki kalem adedi × TAHMIN_KALEM_BASI_DK /
MUTFAK_KAPASITESI`. Kuyruktaki kalem adedi, siparişin önündeki ve kendisindeki henüz hazır olmamış
kalemlerdir; kuyruk uzadıkça tahmin artar. Sonuç `/api/bildirimler`'e yazılır.

## Testler

| Katman | Ne doğrular | Nerede çalışır |
|---|---|---|
| **113 birim testi** | Para bölme (özellik tabanlı testlerle), kalem durum makinesi, QR imzası, hazırlık tahmini, istek sınırı (Redis ve bellek yedeği), `dagit.sh`'ın geri dönüş davranışı. Saf iş mantığı (`app/alan`) %100 satır kapsamında. | CI, her push'ta (`ruff` ile birlikte) |
| **26 kabul testi** | T1–T3, ortak kurallar (`401`, `403`, `409`, `413`, `415`, `422`, `429`), sipariş sıklığı sınırı, 3 saniye kuralı | CI, her push'ta, x64 ve arm64'te (Apple Silicon Mac'e en yakın ortam): `cp .env.example .env && docker compose up` ile kurulan temiz sistemde |
| **3 tarayıcı testi** (Playwright) | Laptop, tablet ve telefon boyutunda üç ayrı oturumla tam akış: garson masayı açıp QR'ı gösterir, müşteri seçenekli ürünü ısmarlar, fiş mutfağa sayfa yenilenmeden düşer, Başla → Hazır → servis, hesap eşit 3'e bölünüp bir parça ödenir, ödenmemiş masa kapatılamaz (`409`). Ayrıca uykudan dönen mutfak ekranının listeyi yeniden çekmesi ve `localhost` QR uyarısı. | CI, her push'ta: kabul testleriyle aynı ayaktaki sisteme karşı, kurulu Chrome ile |
| **Kural Laboratuvarı** | Aynı kuralların 17 senaryosu, panelden gerçek isteklerle | Tarayıcıda, canlı (`DEMO_MODU=true`) |

**Otomatik:** sistem ayaktayken (Python 3.12+ gerekir):

```bash
pip install -r backend/requirements-dev.txt
cd backend
KABUL_ADRESI=http://localhost pytest tests/kabul -v   # T1–T3, ortak testler, 3 sn kuralı
KABUL_ADRESI=http://localhost pytest tests/e2e -v --browser-channel chrome   # tarayıcı testleri
pytest tests/birim                                    # iş mantığı birim testleri
```

Tarayıcı testleri makinede kurulu Google Chrome'u kullanır. Chrome yoksa bir kez
`playwright install chromium` çalıştırıp `--browser-channel chrome` seçeneğini kaldırın. Testler kendi
masasını ve ürününü oluşturup bitince gizler; demo verisi bozulmaz.

**Panelden:** yönetici olarak `/panel/` → **Kural Laboratuvarı** → *Tümünü sırayla çalıştır*. Her
senaryo gerçek istek gönderir ve dönen kodu gösterir (`DEMO_MODU=true` gerekir).

<details>
<summary><b>Elle (curl) deneme</b></summary>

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

</details>

## Dağıtım (CI/CD) ve geri dönüş

```mermaid
flowchart LR
    gonder(["git push<br/>main"]) --> ci["CI<br/>testler<br/>x64 · arm64"]
    ci -->|kırmızı| dur(["Dağıtılmaz"])
    ci -->|yeşil| imaj["Dağıtım<br/>imaj → GHCR<br/>.env → sunucu"]
    imaj --> betik["dagit.sh<br/>imajı çek<br/>compose up"]
    betik --> kontrol{"/saglik<br/>yeni SHA?"}
    kontrol -->|evet| yayin(["Yayında"])
    kontrol -->|"3 dk içinde hayır"| geri(["Önceki<br/>sürüme dön"])

    classDef adim fill:#f6f1e7,stroke:#c9851b,color:#1e1c18
    classDef iyi fill:#2f5e3a,stroke:#1f4329,color:#ffffff
    classDef kotu fill:#b0302a,stroke:#8a1f1a,color:#ffffff
    class gonder,ci,imaj,betik,kontrol adim
    class yayin iyi
    class geri,dur kotu
```

`main` dalına her push'ta önce **CI** çalışır (her dalda ve PR'da da çalışır): birim testleri,
x64 ve arm64'te temiz kurulum (`cp .env.example .env && docker compose up`) ile kabul testleri, x64'te
aynı sisteme karşı tarayıcı testleri. **Dağıtım** ancak CI `main`'de yeşil bitince başlar
(`workflow_run`). `main`'e yapılan push'lardan CI'ı yeşil biten en yeni commit'i seçer; yayındaki
sürüm onu zaten içeriyorsa durur. Böylece kırmızı CI hiçbir şey dağıtmaz, CI'ları sırasız biten
commit'ler de siteyi geriye götürmez. Ardından imajları commit SHA'sıyla etiketleyip GHCR'ye gönderir,
sunucunun `.env` dosyasını GitHub Secrets'tan üretir, `dagit.sh` ile sunucuyu günceller ve `/saglik`
yeni SHA'yı gösterene kadar bekler; yeni sürüm açılmazsa önceki sürüme kendiliğinden döner.

Commit mesajında `[skip ci]` olan push'lar (yalnız belge değişiklikleri) ne test edilir ne dağıtılır;
bir sonraki yeşil push'la birlikte yayına çıkar. Actions → Dağıtım → *Run workflow* ile elle tetiklenen
dağıtım CI'ı beklemez ve seçilen dalın ucunu dağıtır (ör. bir secret değiştikten sonra).

| Senaryo | Ölçülen |
|---|---|
| Normal dağıtım | Push'tan 3 dk 21 sn sonra yayında: önce CI (86 sn), ardından dağıtım (115 sn). Geçişte yaklaşık 18 sn kesinti |
| Var olmayan imaj etiketi | Konteynerlere dokunulmadan geri dönüldü, kesinti olmadı |
| Yanlış veritabanı parolası | web açılmadı; yaklaşık 25 sn kesintiden sonra eski ortamla kendiliğinden geri gelindi |

Normal dağıtım 5 Aralık 2026'da (`42eea1a`), arıza provaları 4 Aralık 2026'da canlı sunucuda
ölçüldü. Dağıtım CI'a bağlanmadan önce push'tan yayına yaklaşık 1,5 dk sürüyordu; aradaki farkın
çoğu CI'ın süresidir.

<details>
<summary><b>Bir kez yapılacaklar: sunucu, GitHub Secrets ve HTTPS sertifikası</b></summary>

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
   | Variable | `KAYIT_ACIK` | İsteğe bağlı. Tanımlı değilse canlıda açık kayıt kapalıdır; kabul testleri canlıya karşı koşacaksa `true` |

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

</details>

**Otomatik geri dönüş:** CI yeni `.env`'i çalışanın üstüne yazmaz, `.env.yeni` olarak gönderir.
Geri dönüş hedefi `.env.saglam`'dır: sağlıklı açıldığı doğrulanmış son ortam. `dagit.sh` başlarken
site `.env`'deki sürümle sağlıklı yanıt veriyorsa o `.env`'i `.env.saglam` olarak saklar; yarıda
kalmış ya da başarısız bir dağıtımın bıraktığı `.env` hiç doğrulanmadığı için hedef olamaz. Yeni
sürüm açılamazsa (`docker compose up` hata verirse ya da `/saglik` 3 dakika içinde yeni SHA'yı
göstermezse) `.env.saglam`'a ve onun sürümüne kendiliğinden döner; iş akışı yine başarısız görünür
(çıkış kodu 2) ve `surumler.log`'a geri dönüş satırı düşer. Doğrulanmış bir önceki sürüm yoksa (ör.
ilk dağıtım) dönülmez, çıkış kodu 1 olur. Davranış `backend/tests/birim/test_dagit_betigi.py` ile
de test edilir; testte docker ve curl taklit edilir.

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

## Hata analizi

Sistemin nerede bozulabileceği 37 madde hâlinde incelendi; her birinin olasılığı, etkisi, durumu
ve çözümü **[docs/hata-analizi.md](docs/hata-analizi.md)** belgesinde. Öne çıkanlar:

| Risk | Ne olur? | Çözüm | Durum |
|---|---|---|---|
| Mutfak tableti uykuya geçer | Uyanınca liste eski, ses kapalı kalabilir | Ekran görünür olunca liste baştan çekilir, ses ve ekran kilidi yeniden açılır | ✅ Giderildi |
| Okul Wi-Fi'ı cihazları birbirinden yalıtır | Telefon sunucuya ulaşamaz | A: canlı sunucu + mobil veri · B: laptop + hotspot · C: ekran kaydı | 📋 Plan hazır |
| Depo Windows'ta CRLF satır sonlarıyla iner | Açılış betikleri çalışmaz | `.gitattributes` ve Dockerfile'larda `\r` temizliği | ✅ Giderildi |
| QR adresi `localhost` kalır | Telefon QR'ı açamaz | Panel uyarı gösterir; `GENEL_ADRES` ağ adresine çevrilir | ✅ Giderildi |
| Bozuk sürüm yayına girer | Site açılmaz | Sağlıklı son sürüme otomatik dönüş, canlıda prova edildi | 🛡️ Önlendi |
| Testleri kırık sürüm yayına girer | Mantık hatası canlıya çıkar | Dağıtım CI'ın tamamı yeşil olunca başlar | ✅ Giderildi |
| Canlı adreste herkes kayıt olur | Yabancı biri personel hesabı açıp gösterimi bozar | Canlıda açık kayıt kapalı; hesapları yönetici açar | ✅ Giderildi |
| Redis ya da worker durur | Canlı akış ya da tahmin durur | Sipariş ve hesap veritabanıyla sürer; iş kuyrukta bekler | 🛡️ Önlendi |
| Eşzamanlı işlem, kuruş farkı | Çift kayıt, tutmayan hesap | Satır kilidi, tekillik kısıtları, kuruş cinsinden tam sayı hesap | 🛡️ Önlendi |

## Ortam değişkenleri

Bütün ayarlar ve süreler `.env` ile değiştirilebilir; testlerde süreler kısaltılabilir. Depoda
yalnızca `.env.example` bulunur. En sık değişenler: `GENEL_ADRES` (QR bağlantılarının adresi),
`HTTP_PORTU`, `SEED_PAROLA` ve `DEMO_MODU`.

<details>
<summary><b>Bütün değişkenler</b></summary>

| Değişken | Varsayılan | Açıklama |
|---|---|---|
| `RESTORAN_ADI` | Kekik Lokanta | Ekranlarda görünen ad |
| `GENEL_ADRES` | http://localhost | QR bağlantılarının adresi (telefonun erişebileceği adres; port 80 değilse portu da içerir) |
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
| `KAYIT_ACIK` | true | Açık kayıt (yalnızca garson/mutfak rolü). Canlı sunucuda dağıtım `false` yazar; hesapları yönetici açar |
| `GIRIS_DENEME_LIMITI` / `GIRIS_DENEME_PENCERESI_SN` | 5 / 60 | Giriş sınırı (429) |
| `SAYFA_VARSAYILAN_BOYUT` / `SAYFA_MAKS_BOYUT` | 20 / 100 | Sayfalama |
| `ISTEK_MAKS_BAYT` / `YUKLEME_MAKS_BAYT` | 1 MB / 2 MB | Gövde ve görsel sınırı (413) |
| `ONBELLEK_SN` | 60 | Rapor önbelleği süresi (`X-Cache`) |
| `SIPARIS_MAKS_ADET` / `SIPARIS_MAKS_KALEM` / `HESAP_MAKS_KISI` | 50 / 30 / 50 | İş kuralı sınırları |
| `SIPARIS_SIKLIK_LIMITI` / `SIPARIS_SIKLIK_PENCERESI_SN` | 10 / 60 | Masa oturumu başına müşteri siparişi sınırı (429); IP'ye bakılmaz, personel siparişi sayılmaz |
| `TAHMIN_TABAN_DK` / `TAHMIN_KALEM_BASI_DK` / `MUTFAK_KAPASITESI` | 5 / 2 / 3 | Hazırlık tahmini |
| `KUYRUK_ADI` / `IS_ZAMAN_ASIMI_SN` / `IS_SONUC_SAKLAMA_SN` | varsayilan / 120 / 86400 | RQ |
| `WEB_WORKER_SAYISI` / `WEB_ZAMAN_ASIMI_SN` | 2 / 60 | Gunicorn |
| `SEED_OTOMATIK` / `SEED_PAROLA` | true / demo12345 | Boş veritabanında örnek veri ve demo parolası |
| `GIT_SHA`, `IMAJ_ONEKI`, `IMAJ_ETIKETI` | boş / restoran-qr / yerel | Sürüm ve imaj adları (CI doldurur) |

</details>

`/saglik` yanıtındaki `surum`, çalışan imajın commit SHA'sıdır: CI'da derleme argümanıyla, yerelde
temiz bir klonda `.git` klasöründen okunur.

## Yedekleme ve geri yükleme

```bash
./yedekle.sh                                  # yedekler/restoran-<tarih>.dump
./geri_yukle.sh                               # en yeni yedeği geri yükler
./geri_yukle.sh yedekler/restoran-....dump    # belirli bir yedek
```

`pg_dump`/`pg_restore` postgres konteynerinin içinde çalışır; geri yükleme tek işlemdir.

## Canlı sunucu (Azure for Students)

| | |
|---|---|
| Adres | https://kekiklokanta.swedencentral.cloudapp.azure.com |
| Sanal makine | `restoran-sunucu` · Standard_B2ls_v2 (2 vCPU, 4 GB) · Ubuntu 24.04 · swedencentral |
| Kaynak grubu | `restoran-qr` |
| Ağ | Statik genel IP, DNS etiketi `kekiklokanta`; ağ güvenlik grubunda yalnızca 22/80/443 açık |

Azure for Students aboneliği yalnızca birkaç bölgeye izin verir (izin listesi
`az policy assignment list` ile görülür). germanywestcentral'da B2ls_v2 kapasitesi olmadığı için
swedencentral seçildi. Krediyi korumak için makine kullanılmadığında durdurulur; bu sırada canlı
adres açılmaz. Disk, IP ve alan adı korunur, konteynerler açılışta kendiliğinden başlar:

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
  tests/e2e/                      tarayıcı uçtan uca testleri (Playwright, üç cihaz boyutu)
frontend/                         derleme adımı olmayan arayüz: m/ (müşteri), mutfak/, panel/, ortak/
frontend/ortak/yazitipi/          yazı tipleri (woff2) ve OFL lisansları; dışarıdan yazı tipi yüklenmez
nginx/                            nginx yapılandırması ve HTTP/HTTPS şablonları
deploy/sunucu-hazirla.sh          sunucunun ilk kurulumu
docs/sunum.md                     canlı gösterim senaryosu
docs/hata-analizi.md              risk değerlendirmesi, ölçümler ve arıza rehberi
docs/ekran/                       README'deki ekran görüntüleri
docs/ekran/uret/                  bu görselleri yeniden üreten betikler
```

## Sorun giderme

- **Servis `unhealthy`:** `docker compose logs web --tail 100` (ya da `worker`, `nginx`).
- **web açılmıyor, logda veritabanı parola hatası:** Önceki bir kurulumdan kalan veritabanı
  volume'ü başka bir parolayla oluşturulmuş olabilir. Veriler silinebilirse:
  `docker compose down -v` ve ardından `docker compose up -d`.
- **Telefon QR'ı açamıyor:** `GENEL_ADRES` telefonun erişebileceği adres olmalı (yerel ağda
  laptop IP'si, ör. `http://192.168.43.20`). Değiştirince: `docker compose up -d`. Adres yalnızca
  bu bilgisayarda açılıyorsa panel, QR kodunun altında uyarı gösterir.
- **80 numaralı port dolu:** `.env`'de `HTTP_PORTU=8080` ve `GENEL_ADRES=http://localhost:8080`.
- **Girişte `429`:** Aynı kullanıcı adıyla 60 saniyede 5'ten fazla deneme yapıldı; 60 saniye bekleyin.
- **Siparişte `429`:** Aynı masa oturumundan 60 saniyede 10'dan fazla müşteri siparişi geldi. Hata
  mesajındaki süre kadar bekleyin; garson o masaya panelden sipariş girebilir (personel siparişi
  sayılmaz). Sınırı `.env`'deki `SIPARIS_SIKLIK_LIMITI` ve `SIPARIS_SIKLIK_PENCERESI_SN` ile değiştirip
  `docker compose up -d` çalıştırın.
- **Mutfak ekranında ses yok:** tarayıcılar sesi ancak bir dokunuştan sonra açar; “Mutfak ekranını
  başlat” düğmesi bunun içindir. Tabletin sessiz modunu da kapatın.
- **Tablet ekranı kararıyor:** Ekranı uyanık tutma (Wake Lock) yalnızca HTTPS'te ya da
  `localhost`'ta çalışır. Yerel ağda `http://` ile kullanırken tabletin ekran zaman aşımını uzatın.
- **Yerelde sayfalar takılıyor:** HTTP/1.1'de tarayıcı bir adrese en fazla 6 bağlantı açar ve her
  canlı ekran birini sürekli tutar. Aynı tarayıcıdaki fazla panel ve mutfak sekmelerini kapatın;
  sunucu HTTP/2 kullandığı için orada bu sınır yoktur.
- **Demo verisini sıfırladım, ekranlar eski:** Sıfırlama açık ekranlara haber vermez; sayfaları yenileyin.
