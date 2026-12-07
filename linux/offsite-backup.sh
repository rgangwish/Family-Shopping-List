#!/bin/bash
# Copies /opt/einkaufsliste/shopping/backups/ (nightly zips, last 14 days) somewhere OFF the netbook.
# Target comes from BACKUP_TARGET in /etc/einkaufsliste.env:
#   user@host:/path     rsync over ssh (root needs a key:  sudo ssh-keygen; sudo ssh-copy-id user@host)
#   /mounted/path       local folder (USB stick, second disk, NFS/SMB mount)
#   taildrop:<device>   Tailscale Taildrop – sends today's zip to another device on your tailnet
#   rclone:<remote:path> rclone (cloud storage of your choice, after `rclone config`)
# Empty BACKUP_TARGET = do nothing (quietly).  Run by einkaufsliste-backup.timer daily at 04:00.
set -u
SRC=/opt/einkaufsliste/shopping/backups
T="${BACKUP_TARGET:-}"
[ -n "$T" ] || exit 0
[ -d "$SRC" ] || { echo "no backups folder yet"; exit 0; }
TODAY="$SRC/$(date +%F).zip"
case "$T" in
  taildrop:*)
    DEV="${T#taildrop:}"; [ -f "$TODAY" ] || TODAY="$(ls -t "$SRC"/*.zip 2>/dev/null | head -1)"
    [ -n "$TODAY" ] && tailscale file cp "$TODAY" "$DEV:" ;;
  rclone:*)
    rclone sync "$SRC" "${T#rclone:}" --include '*.zip' ;;
  *:*)
    rsync -a --include '*.zip' --exclude '*' "$SRC/" "$T/" ;;
  /*)
    mkdir -p "$T" && rsync -a --include '*.zip' --exclude '*' "$SRC/" "$T/" ;;
  *)
    echo "BACKUP_TARGET not understood: $T"; exit 1 ;;
esac
rc=$?
if [ $rc -eq 0 ]; then echo "off-device backup ok -> $T"; else echo "off-device backup FAILED (rc=$rc) -> $T"; fi
exit $rc
