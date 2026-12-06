# Sunum senaryosu (yaklaşık 15 dakika)

Puanlama: projeyi anlatma 6 · canlı gösterim 6 · sorulara cevap 5 · sunum düzeni 3.

## Ekranlar ve roller

Hangi cihazda hangi ekranın açılacağı sunumdan hemen önce kararlaştırılacak; slaytlarda ve konuşma
notlarında bilerek geçmiyor.

| Ekran | Rol | Gösterimde |
|---|---|---|
| `/panel/` — 1. sekme **garson**, 2. sekme **yönetici** | Garson, yönetici | Masa planı, QR, hesap, Kural Laboratuvarı, raporlar |
| `/mutfak/` — **mutfak** hesabı, “Mutfak ekranını başlat” | Mutfak | Canlı mutfak ekranı (sesli) |
| Masadaki ya da panelde gösterilen QR kod | Müşteri | Menü, sepet, takip, hesap |

Panel token'ı sekme başına tutulur; aynı tarayıcıda bir sekme garson, diğeri yönetici kalabilir.

**Ağ planı:** A) Sunucu (HTTPS) + cihazlar mobil veriyle; okul Wi-Fi'ına bağımlılık yok.
B) Sunucu yoksa laptop'ta `docker compose up`, telefondan hotspot; `.env`: `GENEL_ADRES=http://<laptop-ip>`.
C) Bütün akışın önceden çekilmiş ekran kaydı.

## Sunumdan önce (10 dakika)

1. `docker compose exec web python -m app.seed --sifirla --demo` (sunucuda `cd ~/restoran-qr` içinde) — temiz masalar, rapor için geçmiş siparişler.
2. `/saglik` → hepsi `ok`, `surum` son commit.
3. Slaytlar: `docs/sunum/kekik-lokanta.pptx` PowerPoint'te açık, 1. slayt hazır (konuşma notları
   sunucu görünümünde).
4. Panel: 1. sekme garson, 2. sekme yönetici (Kural Laboratuvarı açık, `DEMO_MODU=true`).
5. Mutfak ekranı: mutfak girişi → “Mutfak ekranını başlat” (ses açılır, ekran uyumaz). Sesi ve parlaklığı aç.
6. Müşteri: QR'ı okutacak cihazda kamera hazır; ekran kaydı (plan C) el altında.
7. Otomatik dağıtımı göstermek için küçük bir commit'i sunumun başında `main`'e gönder (mesajında
   `[skip ci]` olmasın). Önce CI (~1,5 dk), yeşilse dağıtım (~2 dk) çalışır: push'tan ~3,5 dakika sonra
   yayına girer, geçişte site 10–20 sn kesilir. Actions'taki dağıtım yeşil olmadan QR/sipariş gösterimine geçme.

## Akış

| Süre | Ne gösterilir | Ne söylenir |
|---|---|---|
| 0:00–2:00 | Slayt 1–3: kapak, problem ve roller, mimari | Problem; dört rol (müşteri, garson, mutfak, yönetici); beş servis ve aralarındaki ilişki. |
| 2:00–3:00 | Slayt 4 (bir siparişin yolculuğu) → tarayıcı: Yönetici › Sistem, dört servis `ok`, çalışan SHA | Gösterimin yol haritası; `/saglik` ve sürüm; healthcheck ve restart politikası. |
| 3:00–4:00 | Garson › Masalar › Masa 3 › **Masayı aç** › **QR kodunu göster** | Masa oturumunu yalnızca garson açar; QR masaya özel ve imzalıdır. |
| 4:00–6:30 | Müşteri: QR'ı okut → ürün seç (seçenekli) → sepet → **Siparişi gönder** | Mutfak ekranında fiş sesle düşer, “Ekrana 0,3 sn” rozetini göster: SSE + Redis pub/sub, 3 saniye kuralı. Müşteri ekranındaki “≈ 9 dk” tahmini worker'dan gelir. |
| 6:30–8:00 | Mutfak: **Başla → Hazır**; panelde “hazır” uyarısı ve yeşil nabızlı masa; garson **Servis et** | Kalem durumları yalnızca ileri gider; servis edilen kalem mutfak ekranından kalkar. |
| 8:00–9:00 | Mutfak: **Stok** → bir ürünü tükendi yap; müşteri menüsünde kart anında “TÜKENDİ” | Tükenen ürün siparişi 409 döner. |
| 9:00–10:30 | Müşteri: Hesap → **Eşit böl, 3 kişi** → bir parçayı öde; garson: **Masayı kapat** → 409 tostu → kalanı tahsil et → kapat | Kuruş hesapları tam sayıyla; kuruş farkı son kişiye. Ödenmemiş masa kapanmaz. |
| 10:30–12:30 | Yönetici › **Kural Laboratuvarı › Tümünü sırayla çalıştır** | 17 senaryo canlı: T1/T2/T3, 401/403/429, 400/413/415/422, önbellek. Biri bozulunca doğru kod döner. |
| 12:30–13:30 | Raporlar: saatlik grafik, en çok satanlar, `X-Cache` MISS→HIT ve geri sayım; **Gün sonu raporu** | Rapor Redis'te `ONBELLEK_SN` saniye tutulur; gün sonu worker'da üretilir. |
| 13:30–14:00 | Sistem: başta gönderilen commit'in SHA'sı; zaman varsa terminalden `docker compose stop worker` → gün sonu “kuyrukta” → `start worker` → tamamlanır | Otomatik dağıtım; worker kapalıyken iş kaybolmaz (AOF açık Redis). |
| 14:00–15:00 | Slayt 5–7: iş kuralları, dayanıklılık, testler → Slayt 8: Sorular | Görülen kuralların özeti; dağıtımın CI'ı beklemesi, açılmayan sürümde önceki sürüme otomatik dönüş ve ölçümleri, elle `rollback.sh`; 113 birim, 26 kabul ve 3 tarayıcı testi, CI'da her push'ta x64 ve arm64'te temiz kurulum. |

İsteğe bağlı: QR'ı hocaya da okutun; hocanın siparişi de saniyeler içinde mutfak ekranına düşer ve
kuyruk uzadıkça tahmin süresi artar.

## Olası sorular

### İşleyiş ve arızalar

- **Redis çökerse?** `/saglik` 503 döner. Sipariş, menü ve hesap veritabanıyla çalışmaya devam eder;
  hiçbir uç nokta 500 vermez. Rapor önbelleksiz hesaplanır, giriş ve sipariş sınırları bellekteki
  yedek sayaçla sürer, kuyruğa iş eklenemezse açık bir 503 döner. Canlı ekranlar “bağlantı sorunlu”
  gösterir; Redis gelince kendiliğinden bağlanıp listeyi yeniden yükler.
- **Yeni sürüm bozuk çıkarsa?** `dagit.sh` sağlıklı açıldığı doğrulanmış son ortama ve sürüme
  kendiliğinden döner, iş akışı kırmızı görünür. Canlıda denendi: yanlış veritabanı parolasıyla
  site yaklaşık 25 saniye kesilip eski sürümle geri geldi; var olmayan imajda hiç kesilmedi.
- **Worker kapalıyken sipariş gelirse?** Sipariş kaydedilir; tahmin işi Redis kuyruğunda bekler,
  worker açılınca tamamlanır.
- **İki garson aynı masayı aynı anda açarsa?** Masa satırı kilitlenir ve veritabanında “masa başına
  tek açık oturum” kısıtı vardır; biri 201, diğeri 409 alır.
- **İki mutfak ekranı aynı kaleme aynı anda dokunursa?** Koşullu güncelleme (`WHERE durum = beklenen`)
  yapılır; biri başarılı olur, diğeri 409 alır ve ekranı tazelenir.
- **Aynı hesap parçası iki kez ödenebilir mi?** Hayır: parça başına tek ödeme kısıtı ve oturum
  kilidi; ikinci istek 409.
- **Müşteri başka bir masanın QR'ını uydurabilir mi?** Kod HMAC-SHA256 ile imzalıdır; gizli anahtar
  olmadan geçerli kod üretilemez, tek karakter değişse 403 döner.
- **Bağlantı koparsa mutfak siparişi kaçırır mı?** Hayır: ekran her bağlandığında listeyi baştan
  yükler; sunucu önce abone olur, sonra “bağlandı” der.
- **Parolalar nasıl saklanıyor?** bcrypt özeti (`$2b$…`); veritabanında düz parola yok.
- **Final günü kurulum?** `cp .env.example .env && docker compose up -d --build`; CI her push'ta tam
  olarak bunu x64 ve arm64'te (Apple Silicon Mac'e en yakın ortam) yapıp kabul testlerini, x64'te
  ayrıca tarayıcı testlerini çalıştırıyor.

### Tasarım kararları

- **Neden WebSocket değil, SSE?** Veri tek yönde akıyor: sunucu ekranlara olay gönderiyor. Ekranların
  yaptığı her iş (sipariş, durum değişikliği, ödeme) zaten sıradan bir REST isteği ve aynı yetki,
  doğrulama, `409` kurallarından geçiyor. SSE düz HTTP olduğu için nginx'te tamponlamayı kapatmak
  (`proxy_buffering off`) ve okuma süresini uzatmak yetti; bağlantı yükseltmeye (Upgrade) gerek yok.
  `EventSource` başlık gönderemediği için ekran önce 5 dakikalık bir bilet alıyor
  (`POST /api/akis/bilet`); bu bilet API çağrılarında geçmiyor. Bağlantı koparsa istemci yeni biletle,
  1 sn'den 15 sn'ye kadar artan aralıklarla yeniden bağlanıp listeyi baştan yüklüyor. WebSocket ancak
  ekranlar arasında çift yönlü ve sık veri gerekseydi (ör. ortak düzenleme) gerekirdi.
- **Neden RQ, Celery değil?** Redis zaten sistemde; RQ ayrı bir aracı (broker) ya da ayar dosyası
  istemeden aynı Redis'i kuyruk yapıyor. İki iş var (hazırlık tahmini, gün sonu raporu), ikisi de düz
  Python fonksiyonu ve kuyruğa adıyla ekleniyor: `is_ekle("app.isler.tahmin.hazirlik_tahmini_uret", ...)`.
  Gereken her şey RQ'da hazır: zaman aşımı, 5 ve 15 sn arayla 2 yeniden deneme, iş kimliğiyle durum
  sorgulama (panelde “kuyrukta → tamamlandı”) ve worker'ın Redis'teki kaydı (healthcheck buna bakıyor).
  Zamanlanmış görev ya da iş zinciri gerekmediği için Celery'nin ek parçalarına ihtiyaç yoktu.
- **Neden derleme adımı olmayan arayüz?** Üç ekran düz HTML, CSS ve tarayıcının kendi ES modülleriyle
  (`<script type="module">`) yazıldı; nginx imajı `frontend/` klasörünü olduğu gibi kopyalıyor.
  Arayüz için Node, npm ya da derleme adımı yok, yani temiz kurulumda bozulabilecek bir derleme zinciri
  de yok. Bütün betikler ayrı dosyada olduğu için CSP satır içi betiğe hiç izin vermiyor
  (`script-src 'self'`). Arayüz `innerHTML` kullanmıyor, metinler DOM'a düğüm olarak ekleniyor
  (`ortak/dom.js`). HTML, CSS ve JS her açılışta ETag ile doğrulandığı için yeni sürüm dağıtılınca
  cihazlarda eski kod kalmıyor.
- **Neden PostgreSQL ve Redis birlikte?** Görevleri farklı. PostgreSQL asıl kayıt: sipariş, hesap ve
  ödeme işlem (transaction) içinde yazılıyor; eşzamanlılığı satır kilitleri (`FOR UPDATE`, siparişte
  ürünlere `FOR SHARE`) ve kısmi tekil indeksler (masa başına tek açık oturum, parça başına tek ödeme)
  veritabanında güvenceye alıyor. Redis geçici ve hızlı işler için: canlı olay kanalı (pub/sub), RQ
  kuyruğu, rapor önbelleği (`X-Cache`), giriş ve sipariş sınırı sayaçları. Pub/sub ayrıca şart,
  çünkü web iki Gunicorn sürecinde çalışıyor: sipariş hangi süreçte kaydedilirse kaydedilsin olay her
  süreçteki SSE bağlantısına ulaşıyor. Redis düşerse asıl iş durmuyor (bkz. “Redis çökerse?”).
- **100 masaya ya da birden çok şubeye çıkınca ne değişir?** Bugün her SSE bağlantısı tek bir kanala
  (`restoran:olaylar`) kendi Redis aboneliğiyle bağlanıyor ve olayları web süzüyor; SSE uçları
  veritabanı bağlantısı tutmuyor. 100 masa için önce ayar yetiyor: `WEB_WORKER_SAYISI` ve veritabanı
  havuzu (`VT_HAVUZ_BOYUTU`, varsayılan 5) büyütülür; sunucu zaten HTTP/2 kullanıyor. Ekran sayısı çok
  artarsa süreç başına tek abonelik açılıp olaylar bellekte dağıtılır. Çok şube için veri modeline şube
  eklenmeli (bugün yok): masa, menü, kullanıcı ve raporlar `sube_id` alır; olay kanalı, kuyruk ve
  `MUTFAK_KAPASITESI` gibi ayarlar şube başına ayrılır. Web süreçleri kalıcı durum tutmadığı için
  (JWT; veri PostgreSQL ve Redis'te) nginx arkasında birden çok kopya çalışabilir; yüklenen görseller de
  ortak volume yerine paylaşılan bir depoya taşınmalı.
- **Güvenlik nasıl sağlanıyor?**
  - *Parola:* bcrypt (maliyet 12, `$2b$…`). Kullanıcı yoksa da sahte bir özetle aynı sürede yanıt
    verilir; yanıt süresinden kullanıcı adının var olup olmadığı anlaşılmaz.
  - *QR:* kod `masa_id.imza` biçiminde; imza, HMAC-SHA256 değerinin base64url ilk 16 karakteri ve sabit
    sürede karşılaştırılıyor. Biçim bozuksa `400`, imza tutmazsa `403`. QR masayı yalnızca tanıtır;
    oturumu garson açmadıysa sipariş `409`.
  - *Tarayıcı:* CSP `default-src 'self'; script-src 'self'` satır içi ve başka kaynaktan betiği
    engeller; `frame-ancestors 'none'` ve `X-Frame-Options: DENY` sayfanın başka bir sitede
    çerçevelenmesini önler.
  - *Giriş sınırı:* aynı kullanıcı adıyla 60 sn'de 5'ten fazla deneme `429`. Deneme parola kontrolünden
    önce Redis'te atomik sayılır (aynı anda gelen 6 istekten biri kesin `429` alır); Redis yoksa
    bellekteki yedek sayaç devreye girer.
  - *Sipariş sınırı:* müşteri siparişleri masa oturumu başına sayılır; 60 sn'de 10'dan fazlası `429`
    ve `Retry-After` alır. IP'ye bakılmaz (aynı ağdaki müşteriler birbirini engellemez), personel
    siparişleri sayılmaz. Sayaç giriş sınırıyla aynı yapıda: Redis'te, Redis yoksa bellekte.
  - *Ayrıca:* token türleri birbirinin yerine geçmez (personel, müşteri, akış bileti), büyük gövde
    `413` alır, uygulama konteyneri root olmayan kullanıcıyla çalışır, dışarıya yalnızca nginx açılır.
- **Testler nasıl yazıldı?**
  - *Birim (113, pytest):* saf iş mantığı `app/alan`'da, veritabanından ve Redis'ten ayrı; CI satır
    kapsamını burada ölçüyor (%100). Para bölmede Hypothesis 0–10⁹ kuruş arası tutar ve 1–500 kişi
    üretip parçaların toplamının hep hesaba eşit olduğunu deniyor; kalem bazında bölmede rastgele
    atamalarla aynısı. Durum makinesinin bütün geçişleri parametreli test ediliyor. İstek sınırı
    Redis'le ve bellek yedeğiyle 21 testte deneniyor. `dagit.sh` gerçek betik olarak, sahte `docker`,
    `curl` ve `sleep` komutlarıyla 12 senaryoda çalıştırılıyor (sağlıklı sürüm, yanlış parola, yarıda
    kalmış dağıtım…).
  - *Kabul (26):* çalışan sisteme dışarıdan, HTTP üzerinden bakıyor (httpx). Her test kendi masasını
    ve ürününü açıp sonunda gizliyor, demo verisi bozulmuyor. 3 saniye kuralı testi SSE akışını
    dinlerken sipariş verip süreyi ölçüyor; sipariş sınırı testinde 10 sipariş `201`, 11.'si `429`
    alıyor. CI bu testleri `cp .env.example .env && docker compose up` ile kurulan iki temiz sistemde,
    x64 ve arm64'te çalıştırıyor; değerlendirme günündeki kurulumun aynısı.
  - *Tarayıcı (3, Playwright):* garson, müşteri ve mutfak ayrı tarayıcı oturumlarıyla tam akışı
    yürütüyor: masa açma, sipariş, fişin sayfa yenilenmeden düşmesi, Başla → Hazır → servis, hesabı
    eşit bölüp bir parça ödeme, ödenmemiş masanın kapanmaması (`409`). Diğer ikisi uykudan dönen
    mutfak ekranının listeyi yeniden çekmesini ve `localhost` QR uyarısını deniyor. CI'da her push'ta
    x64'te, kabul testleriyle aynı sisteme karşı kurulu Chrome ile koşuyor.
  - *Kural Laboratuvarı (17/17):* aynı kurallar panelden, gerçek isteklerle, canlı.
