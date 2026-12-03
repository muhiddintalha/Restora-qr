#!/usr/bin/env bash
# PostgreSQL veritabanının yedeğini alır (pg_dump, özel biçim).
# Kullanım:  ./yedekle.sh [hedef_klasör]     (varsayılan: yedekler/)
set -euo pipefail
cd "$(dirname "$0")"

KLASOR="${1:-yedekler}"
mkdir -p "$KLASOR"
DOSYA="$KLASOR/restoran-$(date +%Y%m%d-%H%M%S).dump"

# Kullanıcı ve veritabanı adı postgres konteynerinin kendi ortam değişkenlerinden alınır.
docker compose exec -T postgres sh -c \
  'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" --format=custom --no-owner' > "$DOSYA"

if [ ! -s "$DOSYA" ]; then
  echo "HATA: yedek dosyası boş; postgres servisi çalışıyor mu?" >&2
  rm -f "$DOSYA"
  exit 1
fi
echo "Yedek alındı: $DOSYA ($(du -h "$DOSYA" | cut -f1))"
