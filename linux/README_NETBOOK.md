# Einkaufsliste on the Toshiba NB205 (Debian 12, 32-bit)

Hardware: Intel Atom N280 (**32-bit only**), 1 GB RAM, 160 GB HDD, about 8–10 W while running.
More than enough – the app needs ~30 MB of RAM.

## 0. What you need

- USB stick ≥ 1 GB (it will be wiped)
- A laptop to write the stick with
- Network cable to the router for the install (Wi-Fi works too, cable is just one variable less)
- Phone with the Tailscale app installed, to approve the netbook

## 1. Make the USB stick (laptop, 10 min)

1. Download the image (Debian 13 no longer ships 32-bit images, so Debian 12 lives in the archive):
   https://cdimage.debian.org/cdimage/archive/12.15.0/i386/iso-cd/debian-12.15.0-i386-netinst.iso
   NOT amd64 – the N280 cannot run 64-bit. Ignore the `debian-edu-` and `debian-mac-` files next to it.
   SHA256: `71506f6fa501d4ad50d0835666f5102e9c9b090123ca2668b995a911009c0a69`
   (Windows PowerShell check: `Get-FileHash .\debian-12.15.0-i386-netinst.iso`)
2. Download balenaEtcher (etcher.balena.io) or Rufus (rufus.ie, Windows only).
3. Etcher: *Flash from file* → the ISO → *Select target* → the stick → *Flash*.
   Rufus: select stick + ISO, leave defaults, Start; if asked "ISO mode or DD mode", choose **DD**.

## 2. Install Debian (netbook, 30 min)

1. Plug in power, network cable and the USB stick. Power on and tap **F12** repeatedly → boot menu → pick the USB device.
   (No menu? F2 → BIOS → Boot order → USB first.)
2. Choose **Install** (text mode – the graphical installer is sluggish with 1 GB).
3. Answer the prompts:
   - Language / location / keyboard: your choice (Germany, German keyboard).
   - Hostname: **einkauf**. Domain: leave empty.
   - Root password: **leave empty** (Enter twice) → your user gets `sudo` automatically.
   - Full name / username e.g. `tom`, choose a password.
   - Partitioning: **Guided – use entire disk** → the 160 GB disk → **All files in one partition** → Finish → **Yes**.
   - Mirror: Germany → `deb.debian.org` → proxy empty. Popularity contest: No.
   - **Software selection – the important screen.** Space toggles:
     - ☐ Debian desktop environment – **OFF**
     - ☐ GNOME and every other desktop – **OFF**
     - ☑ **SSH server** – ON
     - ☑ **standard system utilities** – ON
   - GRUB: **Yes**, install to `/dev/sda`.
4. Reboot, remove the stick. A black text login is correct. Log in with your user.

## 3. First login (netbook, 10 min)

Type on the netbook – or find its IP with `ip a` and continue from the laptop via `ssh tom@<ip>` (copy-paste is easier there):

```bash
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y unzip curl unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades      # answer Yes → automatic security updates
```

Tailscale (has a 32-bit package):
```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up          # open the printed login link on your phone and approve
```
Recommended: in the Tailscale admin console (login.tailscale.com → Machines → einkauf → ⋯) tick **Disable key expiry**, otherwise you must re-approve every 180 days.
If HTTPS is not yet enabled for your tailnet: admin console → DNS → **Enable HTTPS certificates**.

## 4. Install the app (5 min)

Get `einkaufsliste.zip` onto the netbook – from the laptop, now that Tailscale is up:
```bash
scp einkaufsliste.zip tom@einkauf:
```
(or via USB stick). Then on the netbook:
```bash
cd ~ && unzip -o einkaufsliste.zip
sudo bash shopping/linux/install.sh      # asks for the family PIN once
```
The script creates `/opt/einkaufsliste`, starts the service, disables lid-sleep and runs `tailscale serve`.
Afterwards the app is reachable at **https://<hostname>.<your-tailnet>.ts.net/** – enter that address on every phone
(re-add the PWA to the home screen, because the hostname differs from the old PC).

## 5. Update later (without data loss)

```bash
cd ~ && unzip -o einkaufsliste.zip && sudo bash shopping/linux/install.sh
```
`profiles/`, `backups/`, `.secret` and the PIN are never overwritten. Optionally run `python3 /opt/einkaufsliste/shopping/tests/run_all.py`.

## 6. Move your real data over from the Windows PC

On the PC copy the folder `C:\Einkaufsliste\shopping\profiles\` and the two files `profiles.json` and `.secret`
from the same folder to the netbook (`scp -r profiles profiles.json .secret tom@einkauf:`), then on the netbook:
```bash
sudo systemctl stop einkaufsliste
sudo cp -r ~/profiles/* /opt/einkaufsliste/shopping/profiles/
sudo cp ~/profiles.json /opt/einkaufsliste/shopping/profiles.json
sudo cp ~/.secret /opt/einkaufsliste/shopping/.secret
sudo chown -R einkauf:einkauf /opt/einkaufsliste
sudo systemctl start einkaufsliste
```
`profiles.json` holds the household list + PIN hashes, `.secret` is the pepper for those hashes – without it the old PINs no longer verify, so don't skip it.
Afterwards stop the Windows copy (`windows\server_beenden.bat`, remove the autostart) so two servers don't drift apart.

## 7. Useful commands

| What | Command |
|---|---|
| Is it running? | `systemctl status einkaufsliste` |
| Live log | `journalctl -u einkaufsliste -f` |
| Restart | `sudo systemctl restart einkaufsliste` |
| Change PIN | `sudo nano /etc/einkaufsliste.env` → restart |
| Backups | `/opt/einkaufsliste/shopping/backups/` (nightly 03:30, 14 kept) |
| Pull a backup to the laptop | backups are owner-only (v43), so export via sudo: `ssh tom@einkauf 'sudo cp /opt/einkaufsliste/shopping/backups/*.zip ~ && sudo chown tom ~/*.zip && chmod 600 ~/*.zip'` then `scp tom@einkauf:'*.zip' .` |
| Invite someone outside the family | see section 10 – `sudo tailscale funnel --bg 8000` once, then use the **/invite** page |

## 8. Troubleshooting

| Symptom | Fix |
|---|---|
| Won't boot from the stick | BIOS (F2) → Advanced → enable "USB Legacy" / "Boot from USB"; re-flash the stick in DD mode |
| Installer finds no network | Use a cable; or enter SSID/password when asked (the AR9285 Wi-Fi chip needs no extra firmware) |
| `tailscale serve` complains about HTTPS | Admin console → DNS → Enable HTTPS certificates, then `sudo tailscale serve --bg 8000` again |
| App not running | `journalctl -u einkaufsliste -n 50` and send the output |

## 9. Maintenance tips

- **HDD → SSD**: the original 160 GB disk is 15 years old. A 2.5" SATA SSD (120 GB, ~€15) is silent, faster and far less likely to die. Swap: bottom hatch, two screws, then reinstall from step 2.
- **Leave the battery in** = built-in UPS. If it is swollen, remove it.
- **Dust**: blow out the fan once a year.
- **Wi-Fi vs. cable**: cable is more stable. On Wi-Fi disable power saving: `sudo iw dev wlan0 set power_save off`.
- **Power**: `sudo apt install powertop && sudo powertop --auto-tune` saves another 1–2 W.

## 10. Inviting people outside the family (no Tailscale, no account for them)

Guests get in with a **QR code / link** you create in the app. Nobody else on the internet sees anything but "Not found".

One-time, on the netbook:
```bash
grep -q SL_INVITE_ONLY /etc/einkaufsliste.env || echo 'SL_INVITE_ONLY=1' | sudo tee -a /etc/einkaufsliste.env
sudo systemctl restart einkaufsliste
sudo tailscale funnel --bg 8000      # first run prints a link to enable Funnel in the admin console – open it, then run again
tailscale funnel status              # should show "Funnel on"
```

Every time you want to invite someone (on your own phone, Tailscale on):
1. Open **https://<hostname>.<your-tailnet>.ts.net/invite** (also linked from `/setup`).
2. Optionally type a name ("neighbours"), tap **Create new invite link**. A QR code appears – valid 48 h, for 3 devices.
3. The guest scans it with their camera (or you send the link via WhatsApp), taps the link → "Welcome" page → **Open the shopping list** → family PIN → pick/create their household → **Add to Home Screen**.

That's it. Their phone is now permanently authorised (even after the invite expires). The page lists all invited devices
with last-seen time; **Remove** cuts a device off instantly. Family phones on Tailscale are never affected by any of this.

How it works: Funnel traffic carries the visitor's public address, so the app answers it with an empty 404 unless the
browser holds a signed device cookie that only `/join/<code>` hands out. Invite codes are 72-bit random, single-purpose,
rate-limited like PIN attempts, and expire. Home-screen apps on iPhone have their own cookie jar – the app's manifest
therefore carries the device token once in its start URL so the installed app re-acquires its cookie on first launch.
To go back to Tailscale-only: `sudo tailscale funnel off`.
