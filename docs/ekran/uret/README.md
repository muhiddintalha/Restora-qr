# README görsellerini yeniden üretmek

`docs/ekran/` altındaki görseller iki betikle üretilir:

1. **`ekran.py`** yerel kurulumda gerçekçi bir servis anı kurar (dört masada farklı aşamalarda
   siparişler, müşteri için açılmış bir masa) ve ekranları laptop, tablet ve telefon boyutunda çeker.
   Ham PNG'ler `docs/ekran/uret/ham/` klasörüne yazılır; bu klasör depoya girmez.
2. **`vitrin.py`** ham çekimlerden üç cihazlı vitrin görselini ve README'deki boyutlarda ekranları
   `docs/ekran/` altına yazar.

`ekran.py` masa açıp sipariş verdiği için yalnızca bu bilgisayardaki kurulumda (`localhost`) çalışır;
canlı sunucuya karşı çalıştırılamaz.

## Gerekenler

- Ayakta bir yerel kurulum (`docker compose up -d`) ve temiz demo verisi (aşağıdaki ilk komut).
- `backend/requirements-dev.txt` paketleri (Playwright, httpx) ve vitrin için Pillow: `pip install pillow`
- Google Chrome. Kurulu değilse bir kez `playwright install chromium` çalıştırıp `ekran.py`'ye
  `--kanal ""` verin.
- İnternet bağlantısı: arayüz yazı tiplerini Google Fonts'tan alır. Tarayıcı testlerinin aksine bu
  istekler kesilmez, görsellerde gerçek yazı tipleri görünür.

Parola `SEED_PAROLA` ortam değişkeninden, yoksa `.env`'den, o da yoksa `.env.example`'dan okunur.

## Çalıştırma (depo kökünde)

```bash
docker compose exec web python -m app.seed --sifirla --demo   # yerel veritabanını temiz demoya döndürür
python docs/ekran/uret/ekran.py
python docs/ekran/uret/vitrin.py
```

`--sifirla` yerel veritabanındaki her şeyi siler. Çalışan kurulumun verisine dokunmamak için betikleri
ayrı bir Compose projesinde (kendi veritabanı ve portuyla) çalıştırabilirsiniz:

```bash
HTTP_PORTU=8088 docker compose -p restoran-qr-ekran up -d --build --wait
docker compose -p restoran-qr-ekran exec web python -m app.seed --sifirla --demo
python docs/ekran/uret/ekran.py --adres http://localhost:8088
python docs/ekran/uret/vitrin.py
docker compose -p restoran-qr-ekran down -v
```
