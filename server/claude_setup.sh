#!/usr/bin/env bash
# One-time setup of the second reader (Claude Haiku), run as root on the server:
#   bash /opt/rqban/server/claude_setup.sh
# Asks for the Anthropic API key (hidden), checks it with one tiny request FIRST, and only if it works stores it in
# /etc/rqban.env (root only, never in the repo), installs the Anthropic SDK into /opt/rqban-pylib and restarts the runner.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "شغّله كـ root (اكتب sudo -i أولاً)"; exit 1; }
echo
echo "=== ربط القارئ الثاني (Claude Haiku) ==="
read -rsp "مفتاح Anthropic API (يبدأ بـ sk-ant- ولن يظهر وأنت تلصقه) ثم Enter: " KEY; echo
KEY=$(printf '%s' "$KEY" | tr -d '[:space:]')
[[ "$KEY" =~ ^sk-ant-[A-Za-z0-9_-]{20,}$ ]] || { echo "✗ المفتاح غير صحيح الشكل (يبدأ بـ sk-ant-). لم يتغير شيء."; exit 1; }
echo "--> تجربة المفتاح بطلب صغير..."
# the key goes through stdin (never on the command line, so it is not visible in the process list)
R=$(printf 'header = "x-api-key: %s"\n' "$KEY" | curl -s -K - https://api.anthropic.com/v1/messages \
    -H "anthropic-version: 2026-10-21" -H "content-type: application/json" \
    -d '{"model":"claude-haiku-5-5","max_tokens":16,"messages":[{"role":"user","content":"قل: جاهز"}]}' || true)
case "$R" in *'"type":"message"'*) echo "✓ المفتاح يعمل";; *) echo "✗ المفتاح لم يعمل: $(printf '%s' "$R" | head -c 200). لم يتغير شيء."; exit 1;; esac
echo "--> تثبيت مكتبة Anthropic..."
python3 -m pip install -q --target /opt/rqban-pylib --break-system-packages anthropic
chmod -R a+rX /opt/rqban-pylib
touch /etc/rqban.env; chmod 600 /etc/rqban.env
sed -i '/^ANTHROPIC_API_KEY=/d;/^RQ_PYLIB=/d' /etc/rqban.env
printf 'ANTHROPIC_API_KEY=%s\nRQ_PYLIB=/opt/rqban-pylib\n' "$KEY" >> /etc/rqban.env
unset KEY
echo "--> إعادة تشغيل الخدمة..."
systemctl restart rqban
sleep 8
if systemctl is-active --quiet rqban; then echo "✓ الخدمة تعمل"; else echo "✗ الخدمة لا تعمل: journalctl -u rqban -n 50"; exit 1; fi
echo "تم. القارئ الثاني يبدأ العمل خلال دقيقة (وضع تجريبي: يسجّل قراراته فقط حتى نعتمده)."
