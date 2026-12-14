#!/usr/bin/env bash
# One-time Telegram alerts setup (run as root on the server):
#   bash /opt/rqban/server/telegram_setup.sh
# Asks for the bot token (hidden) and the chat id, sends a test message FIRST, and only if it arrives
# stores them in /etc/rqban.env (root only, never in the repo) and restarts the runner.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "شغّله كـ root (اكتب sudo -i أولاً)"; exit 1; }
echo
echo "=== ربط تنبيهات رقبان بتيليجرام ==="
read -rsp "1) توكن البوت (لن يظهر وأنت تلصقه) ثم Enter: " TOK; echo
read -rp  "2) رقم المحادثة (Chat ID) ثم Enter: " CHAT
TOK=$(printf '%s' "$TOK" | tr -d '[:space:]'); CHAT=$(printf '%s' "$CHAT" | tr -d '[:space:]')
[[ "$TOK" =~ ^[0-9]+:[A-Za-z0-9_-]{30,}$ ]] || { echo "✗ التوكن غير صحيح الشكل (مثل 123456:ABC...). لم يتغير شيء."; exit 1; }
[[ "$CHAT" =~ ^-?[0-9]+$ ]] || { echo "✗ رقم المحادثة يجب أن يكون أرقاما فقط. لم يتغير شيء."; exit 1; }
echo "--> إرسال رسالة تجريبية..."
# the token goes through stdin (never on the command line, so it is not visible in the process list)
R=$(printf 'url = "https://api.telegram.org/bot%s/sendMessage"\n' "$TOK" | curl -s -K - --data-urlencode "chat_id=$CHAT" --data-urlencode "text=✅ تم ربط سيرفر رقبان بتيليجرام: ستصلك هنا تنبيهات الأعطال والتقارير اليومية والأسبوعية" || true)
case "$R" in *'"ok":true'*) echo "✓ وصلت الرسالة التجريبية";; *) echo "✗ لم تصل الرسالة (تأكد من التوكن ورقم المحادثة وأنك ضغطت Start في البوت). لم يتغير شيء."; exit 1;; esac
touch /etc/rqban.env; chmod 600 /etc/rqban.env
sed -i '/^TG_BOT_TOKEN=/d;/^TG_CHAT_ID=/d' /etc/rqban.env
printf 'TG_BOT_TOKEN=%s\nTG_CHAT_ID=%s\n' "$TOK" "$CHAT" >> /etc/rqban.env
unset TOK
echo "--> إعادة تشغيل الخدمة..."
systemctl restart rqban
sleep 8
if systemctl is-active --quiet rqban; then echo "✓ الخدمة تعمل"; else echo "✗ الخدمة لا تعمل: journalctl -u rqban -n 50"; exit 1; fi
journalctl -u rqban --since "-1 min" --no-pager | grep -E "watchdog started|deploy gate|daily quality" | sed 's/^/   /' || true
echo "تم. ستصلك التنبيهات على تيليجرام."
