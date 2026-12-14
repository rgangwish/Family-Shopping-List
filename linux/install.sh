#!/bin/bash
# Einkaufsliste – Linux installer (Debian/Ubuntu, 32- or 64-bit)
# Usage:  sudo bash install.sh            (run from inside the unpacked folder, next to app.py's parent "shopping/")
# Idempotent: re-running it = update without data loss (profiles/, backups/, .secret are never touched).
set -euo pipefail

DEST=/opt/einkaufsliste
SRC="$(cd "$(dirname "$0")/.." && pwd)"          # .../shopping
[ -f "$SRC/app.py" ] || { echo "app.py not found next to this script's folder"; exit 1; }
[ "$(id -u)" = 0 ] || { echo "please run with sudo"; exit 1; }

echo "== packages"
apt-get install -y -q python3 rsync unattended-upgrades >/dev/null
# v42: receipt scanning – local OCR (German + English models) and Pillow for the image clean-up. ~60 MB, no cloud.
apt-get install -y -q tesseract-ocr tesseract-ocr-deu tesseract-ocr-eng python3-pil >/dev/null || echo "WARN: tesseract/python3-pil not installed – receipt scanning will be unavailable"

echo "== user + folders"
id einkauf >/dev/null 2>&1 || useradd --system --home "$DEST" --shell /usr/sbin/nologin einkauf
mkdir -p "$DEST/shopping"

echo "== copy app (data folders excluded)"
rsync -a --delete \
  --exclude 'profiles/' --exclude 'profiles.json' --exclude 'backups/' --exclude '.secret' --exclude 'access.json' \
  --exclude 'catalog/' --exclude '__pycache__/' --exclude 'access.log*' --exclude '*.bat' --exclude '*.vbs' \
  --exclude 'sessions.json' --exclude 'demo_data/' \
  "$SRC/" "$DEST/shopping/"
mkdir -p "$DEST/shopping/profiles" "$DEST/shopping/backups" "$DEST/shopping/catalog"
chown -R einkauf:einkauf "$DEST"
# v43: household data is owner-only (other local accounts must not read lists, sessions, logs, backups)
chmod 750 "$DEST" "$DEST/shopping"
for d in profiles backups catalog; do chmod -R go-rwx "$DEST/shopping/$d"; done
for f in profiles.json sessions.json access.json access.log access.log.1 .secret; do [ -e "$DEST/shopping/$f" ] && chmod go-rwx "$DEST/shopping/$f"; done

echo "== PIN"
if [ ! -f /etc/einkaufsliste.env ]; then
  while :; do
    read -rp "Family PIN or passphrase (4-32 characters, no spaces): " PIN
    case "$PIN" in
      *[[:space:]]*|*"'"*|*'"'*) echo "   no spaces or quotes, please";;
      ????|?????*) [ ${#PIN} -le 32 ] && break; echo "   at most 32 characters";;
      *) echo "   at least 4 characters";;
    esac
  done
  printf 'APP_PIN=%s\nPORT=8000\n# Guests from the internet (tailscale funnel) only get in via an invite link from /invite:\nSL_INVITE_ONLY=1\n' "$PIN" > /etc/einkaufsliste.env
  chmod 600 /etc/einkaufsliste.env
else
  echo "   keeping existing /etc/einkaufsliste.env"
fi

echo "== service"
install -m 644 "$SRC/linux/einkaufsliste.service" /etc/systemd/system/einkaufsliste.service
install -m 644 "$SRC/linux/einkaufsliste-backup.service" /etc/systemd/system/einkaufsliste-backup.service
install -m 644 "$SRC/linux/einkaufsliste-backup.timer" /etc/systemd/system/einkaufsliste-backup.timer
install -m 755 "$SRC/linux/offsite-backup.sh" /usr/local/bin/einkaufsliste-offsite-backup
systemctl daemon-reload
systemctl enable --now einkaufsliste
systemctl restart einkaufsliste            # v42: an update must actually load the new code
systemctl enable --now einkaufsliste-backup.timer >/dev/null 2>&1 || true
grep -q '^BACKUP_TARGET=' /etc/einkaufsliste.env || printf '\n# Off-device copy of backups/ (daily 04:00). Examples:\n#   BACKUP_TARGET=user@nas:/volume1/backups/einkaufsliste   (rsync over ssh, set up a key for root)\n#   BACKUP_TARGET=/media/usbstick/einkaufsliste            (mounted USB stick / second disk)\n#   BACKUP_TARGET=taildrop:my-laptop                        (Tailscale Taildrop to another device)\n#   BACKUP_TARGET=rclone:gdrive:einkaufsliste               (any cloud via rclone, after "rclone config")\nBACKUP_TARGET=\n' >> /etc/einkaufsliste.env

echo "== automatic security updates + weekly reboot (Sunday 04:30)"
cat > /etc/apt/apt.conf.d/20auto-upgrades <<'EOF2'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
APT::Periodic::AutocleanInterval "7";
EOF2
cat > /etc/apt/apt.conf.d/52einkaufsliste <<'EOF2'
Unattended-Upgrade::Automatic-Reboot "true";
Unattended-Upgrade::Automatic-Reboot-Time "04:30";
Unattended-Upgrade::Remove-Unused-Dependencies "true";
EOF2
cat > /etc/cron.d/einkaufsliste-reboot <<'EOF2'
# weekly reboot keeps the netbook fresh (memory, kernel updates); the service comes back by itself
30 4 * * 0 root /sbin/shutdown -r +1 "weekly maintenance reboot" >/dev/null 2>&1
EOF2
chmod 644 /etc/cron.d/einkaufsliste-reboot
sleep 2
systemctl --no-pager --lines=5 status einkaufsliste || true

echo "== lid / sleep"
sed -i 's/^#\?HandleLidSwitch=.*/HandleLidSwitch=ignore/; s/^#\?HandleLidSwitchExternalPower=.*/HandleLidSwitchExternalPower=ignore/' /etc/systemd/logind.conf
grep -q '^HandleLidSwitch=' /etc/systemd/logind.conf || echo 'HandleLidSwitch=ignore' >> /etc/systemd/logind.conf
systemctl restart systemd-logind 2>/dev/null || true
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null 2>&1 || true

echo "== tailscale"
if command -v tailscale >/dev/null; then
  # (re)apply the HTTPS proxy – Tailscale updates/restarts have been seen to drop it silently
  if ! tailscale serve status 2>/dev/null | grep -q '127.0.0.1:8000\|:8000'; then
    tailscale serve --bg 8000 >/dev/null 2>&1 || tailscale serve --bg http://127.0.0.1:8000 >/dev/null 2>&1 || tailscale serve https / http://127.0.0.1:8000 >/dev/null 2>&1 || true
  fi
  URL="$(tailscale status --json 2>/dev/null | python3 -c 'import sys,json;d=json.load(sys.stdin);print("https://"+d["Self"]["DNSName"].rstrip("."))' 2>/dev/null)"
  if tailscale serve status 2>/dev/null | grep -q ':8000'; then
    echo "   serve OK -> $URL"
    code=$(curl -s -o /dev/null -m 10 -w '%{http_code}' "$URL/" 2>/dev/null || echo "?")
    echo "   reachable over HTTPS: $code  (200 = good; anything else: check 'tailscale serve status' / 'tailscale status')"
  else
    echo "   WARNING: 'tailscale serve' is NOT configured. Run:  sudo tailscale serve --bg 8000   and check with: tailscale serve status"
  fi
else
  echo "   Tailscale not installed. Do:  curl -fsSL https://tailscale.com/install.sh | sh && sudo tailscale up && sudo tailscale serve --bg 8000"
fi

echo
echo "Done. Local check:  curl -s -o /dev/null -w '%{http_code}\n' http://localhost:8000/   (expect 200)"
echo "Logs:               journalctl -u einkaufsliste -f"
echo "Invite guests:      sudo tailscale funnel --bg 8000   (once)  -> then open /invite in the app's address"
