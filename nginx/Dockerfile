# Derleme bağlamı deponun köküdür (compose.yaml: context: .)
FROM nginx:stable-alpine

RUN rm -f /etc/nginx/conf.d/default.conf
COPY nginx/nginx.conf /etc/nginx/nginx.conf
COPY nginx/site-ortak.conf nginx/guvenlik.conf nginx/vekil.conf /etc/nginx/
COPY nginx/sablonlar/ /etc/nginx/sablonlar/
COPY --chmod=755 nginx/tls-sec.sh /docker-entrypoint.d/40-tls-sec.sh

# Arayüz (derleme adımı yok: düz HTML/CSS/JS)
COPY frontend/ /usr/share/nginx/html/
