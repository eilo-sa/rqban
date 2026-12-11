#!/usr/bin/env bash
# RQBAN server installer (Ubuntu 24.04). Run as root on the server:
#   bash <(curl -fsSL https://raw.githubusercontent.com/eilo-sa/rqban/main/server/install.sh)
# Installs: swap, Caddy (local web server on 127.0.0.1:8080), the feed runner (systemd),
# and cloudflared (Cloudflare Tunnel: no open ports, server IP stays hidden).
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
REPO=https://github.com/eilo-sa/rqban.git
echo
echo "=== RQBAN server setup ==="
echo "Secrets are typed here only (hidden). Press Enter to skip an optional one."
echo
read -rsp "1) Cloudflare Tunnel token (required): " CF_TOKEN; echo
[ -n "$CF_TOKEN" ] || { echo "Tunnel token is required"; exit 1; }
read -rsp "2) Flightradar24 API key (FR24_API_KEY): " FR24; echo
read -rp  "3) Flightradar24 monthly credits [60000]: " FR24M; FR24M=${FR24M:-60000}
read -rsp "4) NASA FIRMS key (FIRMS_KEY): " FIRMS; echo
read -rsp "5) MyShipTracking key (MST_API_KEY): " MST; echo
echo
echo "--> swap (2 GB)"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile && chmod 600 /swapfile && mkswap -q /swapfile && swapon /swapfile
  grep -q '^/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
echo "--> packages"
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq
apt-get install -y -qq git curl python3 caddy unattended-upgrades >/dev/null
echo "--> cloudflared"
mkdir -p --mode=0755 /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg -o /usr/share/keyrings/cloudflare-main.gpg
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' > /etc/apt/sources.list.d/cloudflared.list
apt-get update -qq && apt-get install -y -qq cloudflared >/dev/null
echo "--> app user and code"
id rqban >/dev/null 2>&1 || useradd --system --home /srv/rqban --shell /usr/sbin/nologin rqban
mkdir -p /srv/rqban/www /srv/rqban/work
if [ -d /opt/rqban/.git ]; then git -C /opt/rqban pull -q --ff-only; else git clone -q --depth 20 "$REPO" /opt/rqban; fi
for f in /opt/rqban/*.json; do b=$(basename "$f"); [ -f "/srv/rqban/work/$b" ] || cp "$f" /srv/rqban/work/; done
chown -R rqban:rqban /opt/rqban /srv/rqban
echo "--> secrets (/etc/rqban.env, root only)"
umask 077
cat > /etc/rqban.env <<ENV
FR24_API_KEY=$FR24
FR24_MONTHLY_CREDITS=$FR24M
FIRMS_KEY=$FIRMS
MST_API_KEY=$MST
CIVIL_CHANNEL=SaudiDCD
PYTHONDONTWRITEBYTECODE=1
ENV
umask 022
echo "--> web server (local only)"
cp /opt/rqban/server/Caddyfile /etc/caddy/Caddyfile
systemctl restart caddy
echo "--> feed runner service"
cat > /etc/systemd/system/rqban.service <<'UNIT'
[Unit]
Description=RQBAN feed runner
After=network-online.target
Wants=network-online.target
[Service]
User=rqban
WorkingDirectory=/srv/rqban/work
EnvironmentFile=/etc/rqban.env
ExecStart=/usr/bin/python3 -u /opt/rqban/server/runner.py
Restart=always
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/srv/rqban /opt/rqban
PrivateTmp=true
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable -q --now rqban
echo "--> Cloudflare Tunnel"
cloudflared service uninstall >/dev/null 2>&1 || true
cloudflared service install "$CF_TOKEN" >/dev/null 2>&1
unset CF_TOKEN FR24 FIRMS MST
sleep 8
echo
echo "=== checks ==="
systemctl is-active caddy rqban cloudflared | paste -sd' ' | sed 's/^/services: /'
curl -s -o /dev/null -w "local site: HTTP %{http_code}\n" http://127.0.0.1:8080/
ls /srv/rqban/www | head -3 | paste -sd' ' | sed 's/^/published: /'
echo
echo "DONE. Tell Claude: install finished."
