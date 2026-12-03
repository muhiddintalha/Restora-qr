#!/bin/sh
# Konteyner giriş noktası: "web" ya da "worker" rolüyle başlar.
set -eu

case "${1:-web}" in
  web)
    echo "[giris] Veritabanı migration'ları uygulanıyor..."
    alembic upgrade head
    if [ "${SEED_OTOMATIK:-true}" = "true" ]; then
      echo "[giris] Veritabanı boşsa örnek veri yükleniyor..."
      python -m app.seed --bossa
    fi
    echo "[giris] Gunicorn başlatılıyor..."
    exec gunicorn app.main:app \
      --worker-class uvicorn_worker.UvicornWorker \
      --bind 0.0.0.0:8000 \
      --workers "${WEB_WORKER_SAYISI:-2}" \
      --timeout "${WEB_ZAMAN_ASIMI_SN:-60}" \
      --graceful-timeout 10 \
      --access-logfile - \
      --error-logfile - \
      --forwarded-allow-ips "*"
    ;;
  worker)
    exec python -m app.worker
    ;;
  *)
    exec "$@"
    ;;
esac
