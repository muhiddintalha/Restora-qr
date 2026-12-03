#!/usr/bin/env bash
# Sunucuda çalışır: uygulamayı verilen etiketli (commit SHA) imajlarla günceller.
# CI, main dalına her birleştirmeden sonra bunu çağırır; rollback.sh de bunu kullanır.
# Kullanım:  ./dagit.sh <etiket>
set -euo pipefail
cd "$(dirname "$0")"

ETIKET="${1:?Kullanım: ./dagit.sh <etiket (commit SHA)>}"
COMPOSE=(docker compose -f compose.yaml -f compose.prod.yaml)

ortami_guncelle() { # .env içindeki bir değişkeni değiştirir ya da ekler
  if grep -q "^$1=" .env; then
    sed -i "s|^$1=.*|$1=$2|" .env
  else
    echo "$1=$2" >> .env
  fi
}

ortami_guncelle IMAJ_ETIKETI "$ETIKET"
echo "[dagit] $ETIKET etiketli imajlar çekiliyor..."
# Çekme hatası (ör. süresi dolmuş GHCR girişiyle elle rollback) yerelde duran imajla devam etmeyi
# engellemez; imaj yerelde de yoksa aşağıdaki `up --no-build` zaten hata verir.
"${COMPOSE[@]}" pull --ignore-pull-failures web worker nginx
"${COMPOSE[@]}" up -d --no-build --remove-orphans
echo "$(date -Iseconds) $ETIKET" >> surumler.log

# Sertifika varsa nginx HTTPS sunar; ilk dağıtımda sertifika henüz yoksa yalnızca HTTP.
# Önce HTTPS denenir, olmazsa HTTP (yerel adres için sertifika doğrulanmaz).
saglik() { curl -fsSk https://localhost/saglik 2>/dev/null || curl -fsS http://localhost/saglik 2>/dev/null; }

echo "[dagit] /saglik yeni sürümü gösterene kadar bekleniyor..."
SURUM=""
for _ in $(seq 1 60); do
  SURUM=$(saglik | sed -n 's/.*"surum":"\([^"]*\)".*/\1/p' || true)
  if [ "$SURUM" = "$ETIKET" ]; then
    echo "[dagit] Tamam: /saglik surum=$SURUM"
    exit 0
  fi
  sleep 3
done
echo "[dagit] HATA: yeni sürüm 3 dakika içinde sağlıklı yanıt vermedi (son görülen: ${SURUM:-yok})" >&2
"${COMPOSE[@]}" ps >&2
exit 1
