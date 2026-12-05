# Sunum senaryosu (yaklaşık 15 dakika)

Puanlama: projeyi anlatma 6 · canlı gösterim 6 · sorulara cevap 5 · sunum düzeni 3.

## Cihaz düzeni

| Cihaz | Ekran | Rolü |
|---|---|---|
| Laptop (projeksiyona bağlı) | `/panel/` — 1. sekme **garson**, 2. sekme **yönetici** | Seyircinin gördüğü ekran: masa planı, QR, hesap, Kural Laboratuvarı, raporlar |
| Tablet (yatay) | `/mutfak/` — **mutfak** hesabı, “Mutfak ekranını başlat” | Canlı mutfak ekranı (sesli) |
| Telefon | Masadaki ya da perdedeki QR kod | Müşteri: menü, sepet, takip, hesap |

Panel token'ı sekme başına tutulur; aynı tarayıcıda bir sekme garson, diğeri yönetici kalabilir.

**Ağ planı:** A) Sunucu (HTTPS) + cihazlar mobil veriyle; okul Wi-Fi'ına bağımlılık yok.
B) Sunucu yoksa laptop'ta `docker compose up`, telefondan hotspot; `.env`: `GENEL_ADRES=http://<laptop-ip>`.
C) Bütün akışın önceden çekilmiş ekran kaydı.

## Sunumdan önce (10 dakika)

1. `docker compose exec web python -m app.seed --sifirla --demo` (sunucuda `cd ~/restoran-qr` içinde) — temiz masalar, rapor için geçmiş siparişler.
2. `/saglik` → hepsi `ok`, `surum` son commit.
3. Laptop: 1. sekme garson, 2. sekme yönetici (Kural Laboratuvarı açık, `DEMO_MODU=true`).
4. Tablet: mutfak girişi → “Mutfak ekranını başlat” (ses açılır, ekran uyumaz). Sesi ve parlaklığı aç.
5. Telefon: kamera hazır, ekran kaydı (plan C) telefonda.
6. Otomatik dağıtımı göstermek için küçük bir commit'i sunumun başında `main`'e gönder (mesajında
   `[skip ci]` olmasın). Önce CI (~1,5 dk), yeşilse dağıtım (~2 dk) çalışır: push'tan ~3,5 dakika sonra
   yayına girer, geçişte site 10–20 sn kesilir. Actions'taki dağıtım yeşil olmadan QR/sipariş gösterimine geçme.

## Akış

| Süre | Ne gösterilir | Ne söylenir |
|---|---|---|
| 0:00–2:00 | Giriş sayfası, README'deki mimari şema | Problem; dört rol (müşteri, garson, mutfak, yönetici); beş servis ve aralarındaki ilişki. |
| 2:00–3:00 | Yönetici › Sistem: dört servis `ok`, çalışan SHA | `/saglik` ve sürüm; healthcheck ve restart politikası. |
| 3:00–4:00 | Garson › Masalar › Masa 3 › **Masayı aç** › **QR kodunu göster** (perdede) | Masa oturumunu yalnızca garson açar; QR masaya özel ve imzalıdır. |
| 4:00–6:30 | Telefonla QR'ı okut → ürün seç (seçenekli) → sepet → **Siparişi gönder** | Tablette fiş sesle düşer, “Ekrana 0,3 sn” rozetini göster: SSE + Redis pub/sub, 3 saniye kuralı. Telefonda “≈ 9 dk” tahmini worker'dan gelir. |
| 6:30–8:00 | Tablette **Başla → Hazır**; laptopta “hazır” uyarısı ve yeşil nabızlı masa; garson **Servis et** | Kalem durumları yalnızca ileri gider; servis edilen kalem mutfak ekranından kalkar. |
| 8:00–9:00 | Tablette **Stok** → bir ürünü tükendi yap; telefonda kart anında “TÜKENDİ” | Tükenen ürün siparişi 409 döner. |
| 9:00–10:30 | Telefonda Hesap → **Eşit böl, 3 kişi** → bir parçayı öde; laptopta **Masayı kapat** → 409 tostu → kalanı tahsil et → kapat | Kuruş hesapları tam sayıyla; kuruş farkı son kişiye. Ödenmemiş masa kapanmaz. |
| 10:30–12:30 | Yönetici › **Kural Laboratuvarı › Tümünü sırayla çalıştır** | 17 senaryo canlı: T1/T2/T3, 401/403/429, 400/413/415/422, önbellek. Biri bozulunca doğru kod döner. |
| 12:30–13:30 | Raporlar: saatlik grafik, en çok satanlar, `X-Cache` MISS→HIT ve geri sayım; **Gün sonu raporu** | Rapor Redis'te `ONBELLEK_SN` saniye tutulur; gün sonu worker'da üretilir. |
| 13:30–15:00 | Sistem: başta gönderilen commit'in SHA'sı; varsa terminalden `docker compose stop worker` → gün sonu “kuyrukta” → `start worker` → tamamlanır | Otomatik dağıtım; açılmayan sürümde önceki sürüme otomatik dönüş ve elle `rollback.sh`; worker kapalıyken iş kaybolmaz (AOF açık Redis). |

İsteğe bağlı: perdedeki QR'ı hocaya okutun; hocanın siparişi de saniyeler içinde tablete düşer ve
kuyruk uzadıkça tahmin süresi artar.

## Olası sorular

- **Redis çökerse?** `/saglik` 503 döner. Sipariş, menü ve hesap veritabanıyla çalışmaya devam eder;
  hiçbir uç nokta 500 vermez. Rapor önbelleksiz hesaplanır, giriş sınırı bellekteki yedek sayaçla
  sürer, kuyruğa iş eklenemezse açık bir 503 döner. Canlı ekranlar “bağlantı sorunlu” gösterir;
  Redis gelince kendiliğinden bağlanıp listeyi yeniden yükler.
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
  olarak bunu yapıp kabul testlerini çalıştırıyor.
