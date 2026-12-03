#!/bin/sh
# TLS_ALAN_ADI tanımlı ve sertifikası varsa HTTPS, yoksa yalnızca HTTP yapılandırması kurulur.
set -eu

HEDEF=/etc/nginx/conf.d/site.conf
ALAN="${TLS_ALAN_ADI:-}"

if [ -n "$ALAN" ] && [ -f "/etc/letsencrypt/live/$ALAN/fullchain.pem" ]; then
  envsubst '${TLS_ALAN_ADI}' < /etc/nginx/sablonlar/https.conf.sablon > "$HEDEF"
  echo "[nginx] HTTPS etkin: $ALAN"
else
  cp /etc/nginx/sablonlar/http.conf.sablon "$HEDEF"
  if [ -n "$ALAN" ]; then
    echo "[nginx] $ALAN için sertifika bulunamadı; yalnızca HTTP"
  else
    echo "[nginx] Yalnızca HTTP"
  fi
fi
