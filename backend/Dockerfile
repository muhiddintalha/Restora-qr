# syntax=docker/dockerfile:1
# Derleme bağlamı deponun köküdür (compose.yaml: context: .)

# ── 1. aşama: çalışan imajın commit SHA'sını bul ─────────────────────
# CI GIT_SHA'yı derleme argümanı olarak verir; yerelde (temiz klonda)
# SHA .git klasöründen okunur. .git son imaja kopyalanmaz.
FROM python:3.13-slim AS surum
ARG GIT_SHA=""
WORKDIR /kaynak
COPY . .
RUN python backend/scripts/surum_bul.py "$GIT_SHA" /kaynak > /surum.txt

# ── 2. aşama: uygulama imajı ─────────────────────────────────────────
FROM python:3.13-slim
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
RUN groupadd --system uygulama \
    && useradd --system --gid uygulama --home-dir /app uygulama \
    && mkdir -p /srv/yuklemeler \
    && chown uygulama:uygulama /srv/yuklemeler

COPY backend/requirements.txt .
RUN pip install -r requirements.txt

COPY backend/ .
COPY --from=surum /surum.txt /app/SURUM
# Depo Windows'ta CRLF ile paketlenmiş olsa bile betik "bad interpreter" vermesin.
RUN sed -i 's/\r$//' /app/scripts/giris.sh && chmod +x /app/scripts/giris.sh

USER uygulama
EXPOSE 8000
ENTRYPOINT ["/app/scripts/giris.sh"]
CMD ["web"]
