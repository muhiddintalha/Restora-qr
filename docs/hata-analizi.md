# Hata analizi ve risk değerlendirmesi

**Kekik Lokanta · Restoran QR sipariş ve mutfak ekranı** için olası arıza noktaları, etkileri
ve alınan önlemler. Kapsam: uygulama kodu, değerlendirme günündeki temiz kurulum, 17 Aralık'taki
üç cihazlı gösterim, Azure'daki canlı sunucu ve dağıtım hattı.

| | |
|---|---|
| Son gözden geçirme | 6 Aralık 2026 |
| İncelenen risk | 37 |
| Doğrulama | 113 birim testi (`app/alan` %100 satır kapsamı) · 26 kabul testi, x64 ve arm64'te temiz kurulumla · telefon, tablet ve laptop boyutunda 3 tarayıcı testi (Playwright, CI'da her push'ta) · Kural Laboratuvarı 17/17 · canlı sunucuda iki arıza provası |

## Özet

| Durum | Sayı | Anlamı |
|---|---|---|
| ✅ Giderildi | 7 | Bu incelemede kodda düzeltildi ve doğrulandı |
| 🛡️ Tasarımla önlenmiş | 16 | Mimari zaten karşılıyor; testle ya da canlı provayla doğrulandı |
| 📋 Belgelendi | 14 | Bir kullanıcı adımıyla önlenir; adım README'de ya da sunum senaryosunda |
| ⚠️ Kabul edildi | 0 | Önlemsiz bırakılan bilinen risk kalmadı |

**En kritik beş risk ve durumları:**

1. **Mutfak tableti uykuya geçer (G1)**. Uyanınca liste eski kalıyor, ses kapalı kalabiliyordu.
   Düzeltildi: ekran görünür olunca liste, ses ve ekran kilidi kendiliğinden toparlanıyor.
2. **Okul ağı cihazları birbirinden yalıtır (D1)**. Üç kademeli ağ planı hazır: canlı sunucu ve
   mobil veri; laptop ve hotspot; önceden çekilmiş ekran kaydı.
3. **Temiz kurulumda ortam farkları (K1–K3)**. Windows'ta CRLF satır sonları, dolu 80 portu ve
   `localhost`'ta kalan QR adresi. CRLF için Dockerfile'lara güvence eklendi, QR adresi için panelde
   uyarı var, port için adım belgelendi.
4. **Bozuk sürüm yayına girer (C1)**. Sağlıklı son sürüme otomatik dönülüyor; canlı sunucuda iki
   senaryoyla prova edildi.
5. **Eşzamanlı işlem ve kuruş hatası (S3, S5)**. Satır kilidi, tekillik kısıtları ve kuruş cinsinden
   tam sayı hesapla önleniyor. Para bölme, özellik tabanlı testlerde (Hypothesis) rastgele üretilen
   tutar ve kişi sayılarıyla deneniyor.

## Önlem öncesi risk matrisi

Her risk, önlem alınmadan önceki olasılığı ve etkisine göre yerleştirildi. Kalın yazılan
hücrelerdeki (etkisi yüksek, olasılığı orta ya da yüksek) her madde ya giderildi, ya tasarımla
önlendi ya da hazır bir planı var.

| Olasılık ↓ · Etki → | Düşük | Orta | Yüksek |
|---|---|---|---|
| **Yüksek** | S8 | G4, K3 | **G1, D1** |
| **Orta** | G6 | G3, S6, D2 | **G2, S3, S5, K1, K2, K6, D3, C1, C9** |
| **Düşük** | S2, K7, D5 | G5, S4, S7, S9, S10, K5, D4, C2, C3, C5, C7 | S1, K4, C4, C6, C8 |

## 1. Canlı akış ve mutfak ekranı

| # | Risk | Ne olur? | Olasılık | Etki | Durum | Önlem ve çözüm |
|---|---|---|---|---|---|---|
| G1 | Tablet uykuya geçer ya da sekme arka plana düşer | Uyanınca liste eski kalır; Safari ses bağlamını askıya aldığı için yeni fiş sessiz düşer | Yüksek | Yüksek | ✅ | Ekran yeniden görünür olunca liste baştan çekilir, ekran kilidi (Wake Lock) yeniden istenir, ses bağlamı uyandırılır; her zilden önce de uyandırma denenir (`frontend/mutfak/mutfak.js`, `frontend/ortak/ses.js`). Playwright ile doğrulandı: görünürlük olayından sonra liste isteği 2'den 3'e çıktı. |
| G2 | Ağ kısa süre kopar, telefon hücresel ağ değiştirir | Canlı akış (SSE) bağlantısı düşer | Orta | Yüksek | 🛡️ | Sunucu 15 sn'de bir `: ping` gönderir; nginx'te `proxy_buffering off` ve 1 saatlik zaman aşımı vardır. İstemci 1–15 sn artan aralıkla yeniden bağlanır, her denemede **yeni bilet** alır ve listeyi baştan yükler. Sunucu önce Redis kanalına abone olur, sonra “bağlandı” der; arada olay kaçmaz. |
| G3 | Ekran kilidi (Wake Lock) yalnızca HTTPS'te ya da `localhost`'ta çalışır | Yerel ağda `http://192.168…` ile açılan tablet birkaç dakikada kararır | Orta | Orta | 📋 | Canlı sunucu HTTPS kullanır. B planında (laptop + hotspot) tabletin ekran zaman aşımını en uzun değere alın. |
| G4 | Tarayıcı sesi ancak bir dokunuştan sonra açar | Fiş sessiz düşer | Yüksek | Orta | 🛡️ | “Mutfak ekranını başlat” düğmesi tek dokunuşla sesi açar ve ekranı uyanık tutar; gösterim öncesi kontrol listesinde var. |
| G5 | Aynı tarayıcıda çok sayıda canlı sekme (yalnız yerelde) | HTTP/1.1'de tarayıcı bir adrese en fazla 6 bağlantı açar; her canlı ekran birini sürekli tutar, sınır dolunca yeni istekler bekler | Düşük | Orta | 📋 | Canlı sunucu HTTP/2 kullanır (tek bağlantıda çoklama), bu sınır orada yoktur. Yerelde aynı tarayıcıda 4–5'ten fazla canlı sekme açmayın. |
| G6 | Demo verisi sıfırlanırken ekranlar açık | Açık ekranlar sıfırlamadan önceki durumu göstermeye devam eder | Orta | Düşük | 📋 | Sıfırlama komutu olay yayınlamaz. Sıfırladıktan sonra açık ekranları yenileyin (F5). Sunum senaryosunda sıfırlama ilk adımdır, ekranlar ondan sonra açılır. |

## 2. Sunucu tarafı ve veri bütünlüğü

| # | Risk | Ne olur? | Olasılık | Etki | Durum | Önlem ve çözüm |
|---|---|---|---|---|---|---|
| S1 | Redis durur | Canlı akış, önbellek ve iş kuyruğu çalışmaz | Düşük | Yüksek | 🛡️ | Sipariş, menü ve hesap PostgreSQL ile çalışmayı sürdürür. Olay yayınlanamazsa asıl işlem bozulmaz (`app/olaylar.py`). Giriş ve sipariş sınırları süreç içi yedek sayaçla sürer, rapor önbelleksiz hesaplanır. Siparişin tahmin işi kuyruğa eklenemezse sipariş yine kaydedilir; elle başlatılan gün sonu raporu ise açık bir `503` döner. `/saglik` `503` gösterir. Redis geri gelince ekranlar kendiliğinden bağlanıp listeyi yeniden yükler. |
| S2 | Worker durur | Hazırlık tahmini ve gün sonu raporu gecikir | Düşük | Düşük | 🛡️ | İşler Redis kuyruğunda bekler (AOF açık, yeniden başlatmada kaybolmaz); worker açılınca tamamlanır. Başarısız iş 5 ve 15 sn sonra iki kez yeniden denenir. Sunumda canlı gösterilir. |
| S3 | Eşzamanlı işlem: iki garson aynı masayı açar, iki ekran aynı kaleme dokunur, aynı hesap parçası iki kez ödenir | Çift kayıt, tutarsız durum, fazla tahsilat | Orta | Yüksek | 🛡️ | Masa satırı kilitlenir ve veritabanında “masa başına tek açık oturum” kısıtı vardır. Durum değişikliği koşullu güncellemedir (`WHERE durum = beklenen`). Hesap parçası başına tek ödeme kısıtı ve oturum kilidi vardır. Her durumda kaybeden istek `409` alır. |
| S4 | Ekranlar geri alınmış bir değişikliği görür | Mutfakta hayalet fiş | Düşük | Orta | 🛡️ | Olaylar yalnızca veritabanı işlemi (commit) tamamlandıktan sonra yayınlanır. |
| S5 | Kuruş yuvarlama hatası | Parçaların toplamı hesaba eşit olmaz | Orta | Yüksek | 🛡️ | Bütün hesaplar kuruş cinsinden tam sayıyla yapılır, fark son kişiye eklenir (100,00 TL / 3 = 33,33 + 33,33 + 33,34). Özellik tabanlı testler (Hypothesis) 1 milyar kuruşa kadar tutarlarla ve 500 kişiye kadar bölmelerle toplamın her zaman hesaba eşit olduğunu dener. |
| S6 | Token gösterimin ortasında dolar | Garson ya da mutfak oturumdan düşer | Orta | Orta | 🛡️ | Personel token'ı 8 saat (`JWT_SURE_DK=480`), müşteri token'ı 4 saat geçerlidir. Canlı akış bileti 5 dakikalıktır ama yalnızca bağlanırken kullanılır ve her yeniden bağlanmada yenilenir. |
| S7 | Giriş kilidi (`429`) | Parolayı arka arkaya yanlış yazan kullanıcı 60 sn giriş yapamaz | Düşük | Orta | 📋 | Kasıtlı: sayaç kullanıcı adı başına tutulur ve parola kontrolünden önce artar, aynı anda gelen 6 istekten biri kesinlikle `429` alır. Kilitlenen kullanıcı 60 sn bekler. Kural Laboratuvarı'nın `429` senaryosu `lab-<zaman>` biçiminde ayrı bir kullanıcı adı kullanır; gerçek hesapları kilitlemez. |
| S8 | Konteynerler UTC saatiyle çalışır | Raporlarda saatler 3 saat kayar | Yüksek | Düşük | 🛡️ | Raporlar `SAAT_DILIMI=Europe/Istanbul` ile gruplanır. |
| S9 | Veritabanı bağlantı havuzu tükenir | İstekler yavaşlar ya da zaman aşımına düşer | Düşük | Orta | 🛡️ | Canlı akış bağlantıları veritabanı bağlantısı tutmaz: yalnızca bileti doğrular ve Redis kanalını dinler. |
| S10 | Aynı masadan sipariş seli: takılan bir telefonun yeniden denemesi, şaka ya da betik | Mutfak ekranı sahte fişlerle dolar; veritabanı ve Redis gereksiz yük altında kalır | Düşük | Orta | ✅ | Müşteri siparişleri masa oturumu başına sayılır: 60 sn'de en fazla 10 (`SIPARIS_SIKLIK_LIMITI`, `SIPARIS_SIKLIK_PENCERESI_SN`); fazlası `429` ve `Retry-After` alır. IP'ye bakılmaz: sunumda aynı NAT arkasındaki telefonlar birbirini engellemez, yeni açılan oturum sıfırdan başlar. Personel siparişleri sayılmaz. Sayaç Redis'te atomik tutulur; Redis yoksa süreç içi yedek sayaçla sürer (`app/guvenlik/istek_siniri.py`). Reddedilen istek de sayılır (ör. tükenen ürün). Bedeli: QR bağlantısını bilen biri 10 istekle masanın müşteri siparişini pencere sonuna kadar durdurabilir; sınır olmasa aynı kişi mutfağı sınırsız fişle doldurabilirdi. Bu sürede garson panelden sipariş girer. Kural Laboratuvarı'nın tam turu laboratuvar masasına 4 sipariş verip masayı kapattığı için sınıra takılmaz. |

## 3. Temiz kurulum (değerlendirme günü)

Değerlendirme `cp .env.example .env && docker compose up -d --build` ile yapılır. CI bu iki komutu
her push'ta iki temiz makinede çalıştırıp 26 kabul testini koşar: x64 ve arm64. arm64, Apple Silicon
Mac'teki Docker Desktop'a en yakın ortamdır. x64'te aynı sisteme karşı 3 tarayıcı testi de koşar.

| # | Risk | Ne olur? | Olasılık | Etki | Durum | Önlem ve çözüm |
|---|---|---|---|---|---|---|
| K1 | Depo Windows'ta CRLF satır sonlarıyla iner | Açılış betiği “bad interpreter” verir, web ya da nginx açılmaz | Orta | Yüksek | ✅ | `.gitattributes` LF zorlar. Ayrıca iki Dockerfile da betiklerdeki `\r` karakterini derleme sırasında temizler; ZIP indirip açmak gibi yollara karşı ikinci güvence (`backend/Dockerfile`, `nginx/Dockerfile`). |
| K2 | 80 numaralı port dolu (IIS ya da başka bir sunucu) | nginx başlayamaz | Orta | Yüksek | 📋 | `.env`'de `HTTP_PORTU=8080` **ve** `GENEL_ADRES=http://localhost:8080`. QR bağlantıları portu da içermeli. |
| K3 | `GENEL_ADRES` `localhost` olarak kalır | Telefon QR'ı okutunca sayfa açılmaz | Yüksek | Orta | ✅ | Panelin QR çekmecesi, adres yalnızca o bilgisayarda açılıyorsa (`localhost`, `127.0.0.1`, `[::1]`) uyarı ve çözüm adımını gösterir (`frontend/panel/masalar.js`). Çözüm: `GENEL_ADRES=http://<bilgisayarın-ağ-adresi>` ve `docker compose up -d`. |
| K4 | Daha önce farklı parolayla kurulmuş veritabanı volume'ü | Postgres eski parolayla başlatılmış veriyi açar, yeni `.env` ile bağlanılamaz, web `unhealthy` olur | Düşük | Yüksek | 📋 | Temiz başlangıç: `docker compose down -v` (veritabanını siler), ardından yeniden `up`. |
| K5 | İlk derleme internet ister | Yavaş ağda birkaç dakika sürer; ağ yoksa derleme başarısız olur | Düşük | Orta | 📋 | Taban imajlar ve Python paketleri bir kez indirilir; sonraki açılışlar önbellekten gelir. |
| K6 | Açılış sırası yarışı | Migration bitmeden worker veritabanına erişir | Orta | Yüksek | 🛡️ | Migration ve örnek veri yalnızca web'de çalışır; worker, web `healthy` olunca başlar. Her serviste healthcheck (web için `start_period` 40 sn) ve `restart: unless-stopped` vardır. |
| K7 | `.env` kopyalanmadan başlatılır | Compose `.env` bulunamadı hatası verir | Düşük | Düşük | 📋 | Kurulumun ilk komutu `cp .env.example .env`. |

## 4. Gösterim günü (17 Aralık)

| # | Risk | Ne olur? | Olasılık | Etki | Durum | Önlem ve çözüm |
|---|---|---|---|---|---|---|
| D1 | Okul Wi-Fi'ı cihazları birbirinden yalıtır ya da giriş sayfası ister | Telefon sunucuya ulaşamaz | Yüksek | Yüksek | 📋 | **A:** canlı sunucu (HTTPS) ve cihazlar mobil veriyle; okul ağına bağımlılık yok. **B:** laptop'ta `docker compose up`, telefondan hotspot, `GENEL_ADRES=http://<laptop-ip>`. **C:** akışın önceden çekilmiş ekran kaydı. Ayrıntılar [sunum.md](sunum.md)'de. |
| D2 | Sürüm geçişi gösterimin ortasına denk gelir | Site 10–20 sn kesilir | Orta | Orta | 📋 | Dağıtım commit'i sunumun başında gönderilir; Actions'taki dağıtım yeşil olmadan QR ve sipariş gösterimine geçilmez. |
| D3 | Sunucu kapalı kalmış | Adres açılmaz | Orta | Yüksek | 📋 | Makine krediyi korumak için durdurulur. Gösterimden en az 15 dk önce `az vm start` çalıştırılır; konteynerler kendiliğinden açılır. Ardından `/saglik` kontrol edilir. |
| D4 | Kural Laboratuvarı çalışmaz | Senaryolar rol token'ı alamaz | Düşük | Orta | 📋 | Sunucuda `DEMO_MODU=true` (GitHub Variable) olmalı. |
| D5 | Yazı tipleri yüklenmez | Arayüz sistem yazı tiplerine düşer; işlev değişmez | Düşük | Düşük | ✅ | Fraunces, Manrope ve JetBrains Mono depoda (`frontend/ortak/yazitipi/`, SIL OFL 1.1 lisans metinleriyle) ve sunucunun kendisinden gelir. Google Fonts'a istek gitmez; CSP yazı tipi ve stil için yalnızca sitenin kendi adresine izin verir. B planı internetsiz de aynı görünür. Playwright ile doğrulandı: beş ekranda istekler yalnızca yerel adrese gitti, yüklenen yazı tipleri öncekiyle aynı, masaüstü ekranlar piksel piksel aynı. |

## 5. Canlı sunucu ve dağıtım hattı

| # | Risk | Ne olur? | Olasılık | Etki | Durum | Önlem ve çözüm |
|---|---|---|---|---|---|---|
| C1 | Bozuk sürüm yayına girer (açılmayan imaj, yanlış gizli değer) | Site açılmaz | Orta | Yüksek | 🛡️ | `dagit.sh` sağlıklı açıldığı doğrulanmış son ortama (`.env.saglam`) ve sürüme kendiliğinden döner. İş akışı kırmızı görünür (çıkış kodu 2), `surumler.log`'a geri dönüş satırı düşer. Canlıda prova edildi (aşağıda “Ölçümler”); davranış `backend/tests/birim/test_dagit_betigi.py` ile de test edilir. |
| C2 | Testleri kırık ama açılabilen bir sürüm | Mantık hatası yayına girer | Düşük | Orta | ✅ | Dağıtım CI'ı bekler (`workflow_run`): yalnızca `main`'e yapılan push'lardan CI'ı yeşil biten commit'ler dağıtılır. Birim testlerinden, iki mimarideki kabul testlerinden ya da tarayıcı testlerinden biri kırmızıysa o commit yayına girmez. Dağıtılan commit yeşil olanların en yenisidir; yayındaki sürüm onu zaten içeriyorsa dağıtım atlanır, böylece sırasız biten CI'lar siteyi geriye götürmez. Bedeli: push'tan yayına süre yaklaşık 1,5 dk'dan 3,5 dk'ya çıktı (aşağıda “Ölçümler”). Actions'tan elle tetiklenen dağıtım CI'ı beklemez. |
| C3 | GHCR'ye erişilemez | İmaj çekilemez | Düşük | Orta | 🛡️ | `dagit.sh` sunucuda duran imajla devam eder; imaj sunucuda da yoksa önceki sürüme döner. |
| C4 | TLS sertifikasının süresi dolar | Tarayıcı güvenlik uyarısı verir | Düşük | Yüksek | 🛡️ | Sertifika 3 Mart 2027'ye kadar geçerli. certbot zamanlayıcısı açık; yenilemeden sonra `--deploy-hook` nginx'i yeniden başlatır. |
| C5 | Disk dolar | Yeni dağıtım başarısız olur | Düşük | Orta | 📋 | Her dağıtım SHA etiketli yeni imaj bırakır. 4 Aralık'ta 12 imaj, 1,29 GB yer kaplıyordu (435 MB'ı kullanılmıyor), disk %14 doluydu. Gerektiğinde: `docker image prune -a --filter "until=168h"`. Silinen bir sürüme dönülürse `dagit.sh` imajı yeniden çekmeyi dener. |
| C6 | Öğrenci kredisi biter | Sunucu durur | Düşük | Yüksek | 📋 | Makine açıkken günde yaklaşık 1,25 $ harcar; kullanılmadığında `az vm deallocate` ile durdurulur. |
| C7 | Veri kaybı | Siparişler ve raporlar kaybolur | Düşük | Orta | 🛡️ | Veriler `pgveri` volume'ündedir; `./yedekle.sh` `pg_dump` alır, `./geri_yukle.sh` tek işlemde geri yükler. Redis'te AOF açıktır. |
| C8 | Gizli değerler sızar | Sunucuya ya da veritabanına yetkisiz erişim | Düşük | Yüksek | 🛡️ | Gizli değerler yalnızca GitHub Secrets'tadır; `.env` depoya girmez, sunucuda üretilir. Ağ güvenlik grubunda yalnızca 22, 80 ve 443 açıktır; uygulama portu 8000 dışarıya kapalıdır. Parolalar bcrypt özetiyle saklanır, QR kodları HMAC-SHA256 ile imzalanır. |
| C9 | Canlı adreste açık kayıt: adres README'de, GitHub'da ve projeksiyonda görünür, kayıt ucu ortak testlerden bilinir | Yabancı biri `/api/docs` üzerinden garson ya da mutfak hesabı açıp gösterim sırasında masaları, siparişleri ve fişleri değiştirir | Orta | Yüksek | ✅ | Dağıtım, sunucunun `.env`'ine `KAYIT_ACIK=false` yazar (GitHub Variable `KAYIT_ACIK` tanımlı değilse); kayıt ucu `403` “Kayıt kapalı” döner. Yeni personel hesabını yönetici, kendi token'ıyla aynı uçtan açar. Temiz kurulum etkilenmez: `.env.example`'da `true` kalır, kabul testleri geçer. Kabul testleri canlıya karşı koşacaksa Variable `true` yapılıp dağıtım yeniden çalıştırılır. |

## Ölçümler

| Ölçüm | Sonuç | Kaynak |
|---|---|---|
| Sipariş → mutfak ekranı | Genelde 1 saniyenin altında; ekranda rozetle gösterilir | Kabul testi: 3 saniye kuralı |
| `main`'e push → yayında | 3 dk 21 sn: önce CI (86 sn), ardından dağıtım (115 sn). Dağıtım CI'a bağlanmadan önce ≈ 1,5 dk idi (C2) | Canlı sunucu, 5 Aralık 2026 |
| CI süresi | 80–85 sn; işler paralel koşar: birim testleri 19–27 sn · x64'te kurulum, kabul ve tarayıcı testleri 76–82 sn (tarayıcı testleri ≈ 14 sn) · arm64'te kurulum ve kabul testleri 60–69 sn | GitHub Actions, üç çalışma, 5 Aralık 2026 |
| Sürüm geçişinde kesinti | ≈ 10–20 sn: 4 Aralık'ta ≈ 10 sn, 5 Aralık'ta ≈ 18 sn | Canlı sunucu, 4 ve 5 Aralık 2026 |
| Arıza provası: yanlış veritabanı parolası | web açılmadı; ≈ 25 sn kesintiden sonra eski ortamla kendiliğinden geri geldi | Canlı sunucu, 4 Aralık 2026 |
| Arıza provası: var olmayan imaj etiketi | Konteynerlere dokunulmadan geri dönüldü, kesinti olmadı | Canlı sunucu, 4 Aralık 2026 |
| Sunucu kaynakları | Disk %14 · bellek 881 MB / 3,9 GB | Canlı sunucu, 4 Aralık 2026 |
| Testler | 113 birim (`app/alan` %100 satır) · 26 kabul (x64 ve arm64) · 3 tarayıcı · Kural Laboratuvarı 17/17 | 5 Aralık 2026 |

## Bu incelemede yapılan düzeltmeler

| Düzeltme | Dosyalar | Nasıl doğrulandı |
|---|---|---|
| Mutfak tableti uykudan ya da arka plandan dönünce listeyi baştan çeker, ses bağlamını uyandırır, ekran kilidini yeniden ister | `frontend/mutfak/mutfak.js`, `frontend/ortak/ses.js` | Playwright: görünürlük olayından sonra liste isteği 2 → 3 |
| QR adresi yalnızca bu bilgisayarda açılıyorsa panel uyarı ve çözüm adımı gösterir | `frontend/panel/masalar.js`, `frontend/panel/panel.css` | Playwright: `localhost` kurulumunda uyarı görünür |
| Açılış betiklerindeki CRLF satır sonları derlemede temizlenir | `backend/Dockerfile`, `nginx/Dockerfile` | Temiz derleme: beş servis `healthy`, 25 kabul testi geçti |
| Yazı tipleri depoya alındı; Google Fonts bağlantıları ve CSP izinleri kaldırıldı, yazı tipleri bir hafta önbellekte tutulur (D5) | `frontend/ortak/yazitipi/`, dört `index.html`, `nginx/site-ortak.conf`, `nginx/nginx.conf` | Playwright, önce/sonra: Google'a istek yok, yüklenen yazı tipleri aynı; vitrin ve panel girişi piksel piksel aynı, diğer farklar yalnızca saat ve canlı göstergeler. Telefon görünümünde Google'ın mobil yazı tipi derlemesinden kalan kenar yumuşatma farkı (en çok 33/255) var; harf şekli ve yerleşim aynı |
| Müşteri siparişine masa oturumu başına istek sınırı (`429`, `Retry-After`); giriş sınırıyla aynı sayaç sınıfı (`PencereSayaci`, ayrı anahtar), Redis yoksa bellek yedeği (S10) | `backend/app/guvenlik/istek_siniri.py`, `backend/app/servisler/siparis_servisi.py` | 21 birim testi; kabul testi: 10 sipariş `201`, 11. `429`, aynı masaya garson siparişi `201` |
| Dağıtım CI'ın başarısını bekler; dağıtılan commit yeşil CI'ların en yenisidir, yayındaki sürüm onu içeriyorsa atlanır (C2) | `.github/workflows/dagit.yml` | Karar adımı 17 senaryoda yerelde sınandı (sahte git geçmişi, `gh` ve `curl` taklidi): kırmızı CI, sırasız biten CI, kuyrukta iptal edilen dağıtım, API gecikmesi, kapalı site, elle tetikleme |
| CI'a telefon, tablet ve laptop boyutunda tarayıcı testleri ve arm64 temiz kurulum eklendi | `backend/tests/e2e/`, `.github/workflows/ci.yml` | Yerelde kabul ve tarayıcı testleri üç tur arka arkaya geçti; tarayıcı testleri arayüze bilerek sokulan dört hatayı (mutasyon) yakaladı |
| Canlı sunucuda açık kayıt kapatıldı (C9) | `.github/workflows/dagit.yml` | Canlıda, var olan bir kullanıcı adıyla gönderilen kayıt isteği `403` “Kayıt kapalı” döner (kayıt açık olsaydı `409` dönerdi, iki durumda da hesap açılmaz); sunucu `.env`'inde `KAYIT_ACIK=false` |

## Arıza anında hızlı rehber

Sunucuda komutlara `-f compose.yaml -f compose.prod.yaml` ekleyin (`cd ~/restoran-qr`).

| Belirti | İlk bakılacak yer | Çözüm |
|---|---|---|
| Bir servis `unhealthy` | `docker compose ps`, `docker compose logs web --tail 100` (ya da `worker`, `nginx`) | Logdaki hataya göre düzeltip `docker compose up -d` |
| web açılmıyor, logda parola hatası | Eski bir kurulumdan kalan volume (K4) | Veri silinebilirse `docker compose down -v && docker compose up -d` |
| Ekranlarda “bağlantı sorunlu” | `/saglik`: `redis` alanı | `docker compose restart redis`; ekranlar kendiliğinden bağlanır |
| Telefon QR'ı açmıyor | Panelin QR çekmecesindeki uyarı, `.env`'deki `GENEL_ADRES` | `GENEL_ADRES`'i ağ adresine çevirip `docker compose up -d` |
| Girişte `429` | Aynı kullanıcı adıyla son 60 sn'deki denemeler | 60 sn bekleyin |
| Siparişte `429` | Aynı masa oturumunun son 60 sn'deki müşteri siparişleri (S10) | Mesajdaki süre kadar bekleyin; garson panelden sipariş girebilir |
| Canlıda kayıt `403` “Kayıt kapalı” | Bilerek kapalı (C9) | Hesabı yönetici token'ıyla açın; kabul testleri canlıya karşı koşacaksa Variable `KAYIT_ACIK=true` yapıp dağıtımı yeniden çalıştırın |
| Mutfakta ses yok | Tabletin sessiz modu, “Mutfak ekranını başlat” | Düğmeye dokunun, sesi açın |
| Push yayına çıkmadı | Actions'ta CI kırmızı mı; Dağıtım'ın “Dağıtılacak sürümü belirle” adımındaki not | CI'ı düzeltip yeniden push edin; acilse Actions → Dağıtım → *Run workflow* (CI beklenmez) |
| Yeni sürüm açılmadı | Actions günlüğü, sunucuda `tail surumler.log` | Otomatik geri dönüş çalışır; gerekirse `./rollback.sh <önceki-sha>` |
| Yerelde sayfalar takılıyor | Aynı tarayıcıdaki canlı sekme sayısı (G5) | Fazla sekmeleri kapatın |
