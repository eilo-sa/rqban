#!/usr/bin/env bash
# One-time dashboard setup (run as root on the server):
#   bash /opt/rqban/server/admin_setup.sh
# Stores the admin e-mail + Google Client ID in /etc/rqban.env (server only, never in the repo),
# installs the updated Caddyfile (validated first, rolled back on error) and restarts the runner.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Run as root"; exit 1; }
git -C /opt/rqban pull -q --ff-only || true
read -rp "Admin Google e-mail (the ONLY account allowed in): " EMAIL
read -rp "Google OAuth Client ID (xxxx.apps.googleusercontent.com): " CID
[[ "$EMAIL" == *@* && "$CID" == *.apps.googleusercontent.com ]] || { echo "Invalid input"; exit 1; }
touch /etc/rqban.env; chmod 600 /etc/rqban.env
sed -i '/^ADMIN_EMAIL=/d;/^GOOGLE_CLIENT_ID=/d' /etc/rqban.env
printf 'ADMIN_EMAIL=%s\nGOOGLE_CLIENT_ID=%s\n' "$EMAIL" "$CID" >> /etc/rqban.env
cp /etc/caddy/Caddyfile /etc/caddy/Caddyfile.bak
cp /opt/rqban/server/Caddyfile /etc/caddy/Caddyfile
if caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; then
  systemctl reload caddy || systemctl restart caddy
  echo "Caddy updated."
else
  cp /etc/caddy/Caddyfile.bak /etc/caddy/Caddyfile; echo "Caddyfile invalid - kept the old one."; exit 1
fi
systemctl restart rqban
sleep 4
curl -fsS http://127.0.0.1:8080/api/admin/config && echo && echo "Dashboard ready: https://rqban.app/admin"
