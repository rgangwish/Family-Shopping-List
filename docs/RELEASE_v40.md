# v40 — per-device sign-in, receipt totals, learned aisle order, demo mode

First public release on GitHub. The app has been running for one family since 2025; v40 is the version that was cleaned up to be usable by others.

## Highlights

- **Per-device sign-in.** Every phone gets its own key when it enters the family PIN. *Settings → Signed-in devices* lists them: rename, sign out a single phone, or "sign out all other devices". Existing phones are upgraded transparently.
- **Receipt total.** When you finish a trip you can type in what you actually paid. History shows *paid vs. planned*; monthly totals use the real number.
- **Learned aisle order.** The order you tick items off is remembered per store — next time the list is sorted the way you walk that shop.
- **Pantry staples.** Mark items as staples; when one is missing from the list it shows up as a "🧺 Out of stock?" chip, one tap puts it back.
- **Source health.** A banner (and a journal entry) when the offer catalog is older than a week — i.e. the weekly fetch didn't run. One-tap retry.
- **Demo mode.** `DEMO=1 python3 app.py` — sample household, fake catalog, no PIN, nothing written outside `demo_data/`. Try it in 30 seconds.
- **Docker & DATA_DIR.** `docker run -p 8000:8000 -e APP_PIN=1234 -v data:/data …`; all mutable state lives in one folder.
- **Off-device backups.** Daily timer copies `backups/` to an rsync/ssh target, USB folder, Tailscale Taildrop or rclone remote (`BACKUP_TARGET` in `/etc/einkaufsliste.env`).
- **Unattended maintenance** on the Linux install: security updates, auto-reboot if needed, weekly reboot.
- **CI.** Test suites run on every push (Python 3.10 and 3.12), fully offline.

## Smaller things
- Haptic tick on deal swipes; "Share list" link under the list (share sheet → clipboard → WhatsApp fallback).
- Better contrast for active chips/buttons in dark mode.
- Friendlier "server not reachable" message with automatic retry.
- README rewritten in English with screenshots; CONTRIBUTING, SECURITY and issue templates.

## Install / upgrade
- **Try:** `git clone https://github.com/rgangwish/Family-Shopping-List.git && cd Family-Shopping-List && DEMO=1 python3 app.py`
- **Run for real:** `APP_PIN=1234 python3 app.py` — then Settings → Location → your postcode.
- **Linux service:** `sudo bash linux/install.sh` (idempotent; re-run to upgrade, data is never touched).
- **Upgrading from ≤ v39:** nothing to do. Phones keep working with the old shared key until you press "Sign out all other devices" once.

Requirements: Python 3.10+, no pip packages. German supermarkets for the deal data; everything else works anywhere.

Full German changelog: `docs/CHANGELOG_de.md`.
