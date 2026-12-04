#!/usr/bin/env bash
# Ubuntu sunucuyu bir kez hazırlar: Docker, güvenlik duvarı (yalnızca 22/80/443), certbot.
# Kullanım (sunucuda):  sudo bash sunucu-hazirla.sh <dağıtım kullanıcısı>
set -euo pipefail

KULLANICI="${1:-${SUDO_USER:-ubuntu}}"

# Yeni açılan VM'de cloud-init ve otomatik güncellemeler apt kilidini tutabilir: önce bekle
cloud-init status --wait > /dev/null 2>&1 || true
APT=(apt-get -o DPkg::Lock::Timeout=300)
"${APT[@]}" update
"${APT[@]}" install -y ca-certificates curl ufw certbot

if ! command -v docker > /dev/null; then
  curl -fsSL https://get.docker.com | sh # Docker'ın resmi kurulum betiği
fi
usermod -aG docker "$KULLANICI"

# Dışarıya yalnızca SSH ve nginx (80/443) açık; 8000 gibi iç portlara erişilemez
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

mkdir -p /var/www/certbot "/home/$KULLANICI/restoran-qr"
chown "$KULLANICI:$KULLANICI" "/home/$KULLANICI/restoran-qr"

cat << 'SON'
Sunucu hazır. Sıradaki adımlar (README > "Sunucuya dağıtım"):
 1. GitHub'da Secrets ve Variables tanımlayın, main'e bir değişiklik gönderin.
    İlk dağıtımda nginx sertifika olmadığı için yalnızca HTTP ile açılır.
 2. Sertifikayı alın:
      sudo certbot certonly --webroot -w /var/www/certbot -d <alan-adı> --agree-tos -m <e-posta> \
        --deploy-hook "docker restart restoran-qr-nginx-1"
 3. nginx'i yeniden başlatın; HTTPS kendiliğinden etkinleşir:
      cd ~/restoran-qr && docker compose -f compose.yaml -f compose.prod.yaml restart nginx
SON
