#!/usr/bin/env bash
# Sunucuda çalışır: uygulamayı verilen etiketli (commit SHA) imajlarla günceller.
# CI, main dalına her birleştirmeden sonra bunu çağırır; rollback.sh de bunu kullanır.
# Yeni sürüm sağlıklı açılmazsa sağlıklı olduğu doğrulanmış son ortama (.env.saglam) ve sürüme
# kendiliğinden döner: site eski sürümle yeniden açılır (konteynerler yeniden yaratıldıysa kısa bir
# kesintiden sonra), dağıtım yine de başarısız sayılır (çıkış kodu 2).
# Kullanım:  ./dagit.sh <etiket> [yeni .env dosyası]
#   Yeni .env'i CI GitHub Secrets'tan üretir; verilmezse sunucudaki .env kullanılır.
set -euo pipefail

ETIKET="${1:?Kullanım: ./dagit.sh <etiket (commit SHA)> [yeni .env dosyası]}"
YENI_ORTAM=""
if [ -n "${2:-}" ]; then
  if [ ! -f "$2" ]; then
    echo "[dagit] HATA: yeni ortam dosyası bulunamadı: $2" >&2
    exit 1
  fi
  YENI_ORTAM="$(cd "$(dirname "$2")" && pwd)/$(basename "$2")" # cd'den önce tam yola çevrilir
fi
cd "$(dirname "$0")"
if [ -z "$YENI_ORTAM" ] && [ ! -f .env ]; then
  echo "[dagit] HATA: .env yok; ilk dağıtımda yeni ortam dosyası verilmeli." >&2
  exit 1
fi

COMPOSE=(docker compose -f compose.yaml -f compose.prod.yaml)
SAGLIK_DENEME="${SAGLIK_DENEME:-60}" # 3 sn arayla; 60 deneme = 3 dakika

ortamdan_oku() { sed -n "s/^$1=//p" "$2" | tail -n 1; } # ortamdan_oku <değişken> <dosya>

ortami_guncelle() { # .env içindeki bir değişkeni değiştirir ya da ekler
  if grep -q "^$1=" .env; then
    sed -i "s|^$1=.*|$1=$2|" .env
  else
    echo "$1=$2" >> .env
  fi
}

# Sertifika varsa nginx HTTPS sunar; ilk dağıtımda sertifika henüz yoksa yalnızca HTTP.
# Önce HTTPS denenir, olmazsa HTTP (yerel adres için sertifika doğrulanmaz).
saglik() {
  curl -fsSk --max-time 5 https://localhost/saglik 2>/dev/null ||
    curl -fsS --max-time 5 http://localhost/saglik 2>/dev/null
}
calisan_surum() { saglik | sed -n 's/.*"surum":"\([^"]*\)".*/\1/p' || true; }

surumu_bekle() { # /saglik verilen sürümü gösterene kadar bekler
  local surum=""
  for _ in $(seq 1 "$SAGLIK_DENEME"); do
    surum=$(calisan_surum)
    if [ "$surum" = "$1" ]; then return 0; fi
    sleep 3
  done
  echo "[dagit] /saglik $1 sürümünü göstermedi (son görülen: ${surum:-yok})" >&2
  return 1
}

baslat() { # .env'deki ayarlarla verilen sürümü ayağa kaldırır ve sağlıklı açılmasını bekler
  echo "[dagit] $1 etiketli imajlar çekiliyor..."
  # Çekme hatası (ör. süresi dolmuş GHCR girişiyle elle rollback) yerelde duran imajla devam etmeyi
  # engellemez; imaj yerelde de yoksa `up --no-build` hata verir.
  "${COMPOSE[@]}" pull --ignore-pull-failures web worker nginx &&
    "${COMPOSE[@]}" up -d --no-build --remove-orphans &&
    echo "[dagit] /saglik $1 sürümünü gösterene kadar bekleniyor..." &&
    surumu_bekle "$1"
}

# Geri dönüş hedefi .env.saglam: sağlıklı açıldığı doğrulanmış son ortam. Site şu an .env'deki
# sürümle sağlıklı yanıt veriyorsa o .env de doğrulanmış sayılır. Yarıda kesilmiş ya da başarısız
# bir dağıtımın bıraktığı .env doğrulanmadığı için geri dönüş hedefi olamaz.
if [ -f .env ]; then
  CALISAN=$(calisan_surum)
  if [ -n "$CALISAN" ] && [ "$CALISAN" = "$(ortamdan_oku IMAJ_ETIKETI .env)" ]; then
    cp -p .env .env.saglam
  fi
fi
ONCEKI_ETIKET=""
if [ -f .env.saglam ]; then
  ONCEKI_ETIKET=$(ortamdan_oku IMAJ_ETIKETI .env.saglam)
fi

if [ -n "$YENI_ORTAM" ]; then
  mv "$YENI_ORTAM" .env
fi
chmod 600 .env
ortami_guncelle IMAJ_ETIKETI "$ETIKET"

if baslat "$ETIKET"; then
  cp -p .env .env.saglam
  echo "$(date -Iseconds) $ETIKET" >> surumler.log
  echo "[dagit] Tamam: /saglik surum=$ETIKET"
  exit 0
fi

echo "[dagit] HATA: $ETIKET sağlıklı açılmadı." >&2
"${COMPOSE[@]}" ps >&2 || true
if [ -z "$ONCEKI_ETIKET" ]; then
  echo "[dagit] Sağlıklı olduğu doğrulanmış, dönülecek önceki sürüm yok." >&2
  exit 1
fi

echo "[dagit] Sağlam son ortama ve $ONCEKI_ETIKET sürümüne dönülüyor..." >&2
cp -p .env.saglam .env
if baslat "$ONCEKI_ETIKET"; then
  echo "$(date -Iseconds) $ONCEKI_ETIKET (otomatik geri dönüş: $ETIKET açılmadı)" >> surumler.log
  echo "[dagit] Geri dönüldü: site $ONCEKI_ETIKET ile çalışıyor; $ETIKET dağıtılamadı." >&2
  exit 2
fi
echo "[dagit] HATA: geri dönüş de başarısız; elle bakılmalı (docker compose ps / logs)." >&2
exit 1
