#!/bin/bash
# SasaAPI VPS Bootstrap
# Run once on a fresh Ubuntu 22.04 Oracle Cloud VM as root or sudo user.
set -e

echo "==> Updating system..."
apt-get update -qq && apt-get upgrade -y -qq

echo "==> Installing dependencies..."
apt-get install -y -qq \
  git curl ca-certificates gnupg lsb-release \
  certbot ufw fail2ban

echo "==> Installing Docker..."
install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg \
  | gpg --dearmor -o /etc/apt/keyrings/docker.gpg
chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] \
  https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" \
  > /etc/apt/sources.list.d/docker.list

apt-get update -qq
apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin

systemctl enable docker
systemctl start docker

# Add current user to docker group (so sudo isn't needed)
usermod -aG docker "${SUDO_USER:-$USER}"

echo "==> Configuring firewall..."
ufw default deny incoming
ufw default allow outgoing
ufw allow ssh
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable

echo "==> Cloning SasaAPI..."
cd /opt
git clone https://github.com/Xensfromtheeast/SasaAPI.git sasaapi
cd sasaapi
cp .env.example .env

echo ""
echo "============================================================"
echo "  Bootstrap complete!"
echo "============================================================"
echo ""
echo "Next steps:"
echo "  1. Edit /opt/sasaapi/.env with your credentials"
echo "  2. Run: certbot certonly --standalone -d YOUR_DOMAIN"
echo "  3. Update nginx/nginx.conf with your domain"
echo "  4. Run: docker compose up -d --build"
echo ""
echo "Project directory: /opt/sasaapi"
