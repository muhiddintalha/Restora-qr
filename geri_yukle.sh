#!/usr/bin/env bash
# yedekle.sh ile alınan yedeği geri yükler. Tablolar yedekteki haline döner.
# Kullanım:  ./geri_yukle.sh [yedek_dosyası]   (boşsa yedekler/ içindeki en yeni yedek)
set -euo pipefail
cd "$(dirname "$0")"

DOSYA="${1:-$(ls -1t yedekler/*.dump 2>/dev/null | head -n 1 || true)}"
if [ -z "$DOSYA" ] || [ ! -f "$DOSYA" ]; then
  echo "HATA: yedek dosyası bulunamadı. Kullanım: ./geri_yukle.sh yedekler/restoran-....dump" >&2
  exit 1
fi

echo "Geri yükleniyor: $DOSYA"
# Tek işlem (single-transaction): bir hata olursa veritabanı yarım kalmaz.
docker compose exec -T postgres sh -c \
  'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists --no-owner --single-transaction' < "$DOSYA"

# Rapor önbelleği eski veriyi göstermesin
docker compose exec -T redis sh -c 'redis-cli --scan --pattern "rapor:*" | xargs -r redis-cli del' > /dev/null || true
echo "Geri yükleme tamamlandı."
