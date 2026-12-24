[![tests](https://github.com/rgangwish/Family-Shopping-List/actions/workflows/ci.yml/badge.svg)](https://github.com/rgangwish/Family-Shopping-List/actions)
[![licence](https://img.shields.io/badge/licence-MIT-green.svg)](LICENSE)
[![python](https://img.shields.io/badge/python-3.10%2B-blue.svg)](#quick-start)
[![no dependencies](https://img.shields.io/badge/pip%20dependencies-0-brightgreen.svg)](#quick-start)
[![Ko-fi](https://img.shields.io/badge/Ko--fi-support%20the%20project-ff5e5b?logo=ko-fi&logoColor=white)](https://ko-fi.com/rgangwish)

# Family Shopping List — self-hosted, reads the weekly flyers for you

**The problem:** five supermarkets, five flyers, one family, one car. Nobody knows where the butter is on offer this
week, whether the second stop is worth the fuel, or what to cook with what's actually cheap.

**What this does:** one shared list for the whole household — on every phone, instantly — that

- **reads this week's offers** from the supermarkets around *your* postcode (Lidl, ALDI, REWE, EDEKA, Netto, PENNY,
  Kaufland, NORMA, ROSSMANN, dm, Action, hardware and drinks markets, …) and **sorts your list by the store where
  each item is cheapest**, with the total per store;
- **plans the trip, not just the list** — it knows the distance to each store and today's diesel price, so it tells
  you whether an extra stop actually pays off or just costs you 80 cents of fuel to save 50;
- **suggests recipes for the week** from what's on offer (or takes your own), puts the ingredients on the list and
  scales the quantities;
- **learns your habits** — the order you walk through each store, what you buy every week ("pantry staples" that
  nudge you when they're missing), and keeps a price history with planned-vs-paid per trip;
- works **offline in the shop** (PWA), with barcode scanning, swipe gestures, dark mode, German and English;
- is **yours**: runs on anything with Python 3.10+ — a Raspberry Pi, an old netbook, a NAS, a Windows PC.
  No database, no cloud, no accounts, no tracking. One PIN for the family, per-device sign-in, optional invite
  links for guests (e.g. via Tailscale). Nightly backups, optional off-device copies.

Built for German supermarkets (that's where the flyer data comes from), but the structure is generic — see
[Data sources](#data-sources-and-fair-use--please-read) if you want to point it at your own country.

> **Status: private project, shared as-is.** It works for one family in the Eifel since 2025. Expect rough edges
> outside Germany (postcodes, retailers and price sources are German).

## Screenshots

| List | Plan | Deals | Settings |
|---|---|---|---|
| ![List](docs/screen_list.png) | ![Plan](docs/screen_plan.png) | ![Deals](docs/screen_deals.png) | ![Settings](docs/screen_settings.png) |

Try it without any setup:

Linux / macOS:
```
git clone https://github.com/rgangwish/Family-Shopping-List.git && cd Family-Shopping-List && DEMO=1 python3 app.py
```
Windows (PowerShell):
```
git clone https://github.com/rgangwish/Family-Shopping-List.git; cd Family-Shopping-List; $env:DEMO="1"; python app.py
```
then open http://localhost:8000 (sample household, fake catalog, no PIN, nothing written outside `demo_data/`).

## Features

- **List** – add items by name, voice or barcode; usual price memory; swipe to check off / delete; re-add suggestions
  for things you buy regularly; separate section for US commissary items (optional).
- **Deals** – this week's offers from marktguru (all major chains) plus Norma, Action, Globus Baumarkt and an expert
  branch of your choice; per-store switches; "lowest in N weeks" markers.
- **Plan** – best single store or best pair for your checked items, with goods + fuel cost, opening hours, a shortest
  loop route (OSRM) with Google/Apple Maps links, and an in-store shopping mode. Items you found cheaper online
  (Idealo/Geizhals deep links + a manual price field) are weighed against the local price.
- **More shops** – your own shoe shop, butcher, electronics store … without a leaflet feed: hours, link, notes, route stop.
- **Recipes** – weekly suggestions scored by current deals, import from any recipe URL, your own recipes with photos.
- **Households** – several profiles (e.g. grandparents in another town) each with their own postcode, list and recipes;
  per-profile PIN; travel mode when you enter another postcode.
- **Guests** – `/invite` creates 48-hour QR invite links; `/setup` is a phone onboarding page with QR codes.
- **Receipts** – photograph the till receipt at the end of a trip: local OCR (tesseract, no cloud) reads the lines,
  they are matched to your list, you confirm on a review screen, and the *paid* prices and the real total go into the
  price history. The photo is deleted right after reading.
- **Privacy** – everything stays on your machine. Offline-capable PWA, works over Tailscale (HTTPS, no port forwarding).

## Quick start

```bash
git clone https://github.com/rgangwish/Family-Shopping-List.git && cd Family-Shopping-List
python3 app.py                       # http://localhost:8000 – without a PIN the app listens on localhost only
APP_PIN=choose-your-own python3 app.py   # with a PIN (4–32 characters) it also answers phones on your network
```

Open it, enter the PIN, go to **Settings → Location** and type your postcode (several comma-separated postcodes
are merged, e.g. village + the town you shop in). The first lookup of stores/distances takes 1–2 minutes.

No dependencies beyond the Python standard library. Tested on Python 3.10–3.13, Debian 12 (i386 and amd64), Windows 11.

### Run it permanently

- **Linux (systemd + Tailscale):** `sudo bash linux/install.sh` – see [linux/README_NETBOOK.md](linux/README_NETBOOK.md)
  for a step-by-step guide on an old netbook.
- **Windows:** `windows\start_windows.bat` (foreground) or `windows\autostart_einrichten.bat` (hidden, on login;
  put your PIN into `windows\pin.txt`).
- **Phones:** open the address, enter the PIN, "Add to Home Screen". `/setup` shows this with QR codes.

Environment variables: `APP_PIN` (4–32 characters; without it the server binds to `127.0.0.1` only), `BIND`
(listen address, default `0.0.0.0` with a PIN / `127.0.0.1` without – set it explicitly if you know what you are doing),
`PORT` (8000), `HOME_ZIPS` (seed postcode for new profiles), `SL_INVITE_ONLY=1` (guests from the internet only via
invite link), `PUBLIC_URL`, `DONATE_URL`.

**Trust boundary.** The app speaks plain HTTP. On a home LAN that means anyone on the same Wi-Fi can read the traffic;
the PIN stops them from *using* the app, not from sniffing it. Tailscale Serve adds HTTPS for the tailnet address only –
it does **not** shield port 8000 on the LAN. If the box also sits on a LAN you do not fully trust, set
`BIND=<tailscale-ip>` (or `BIND=127.0.0.1` and let `tailscale serve` proxy to it) and/or firewall the port.

### Update

Copy the new files over the old ones (or unzip the release zip) and restart. Profiles (`profiles/`, `profiles.json`),
`.secret`, `access.json` and `backups/` are never part of a release and are preserved by `linux/install.sh`.

## Data sources and fair use — please read

This app has **no official API access to any retailer**. It reads publicly visible pages/endpoints the way a browser
would, at low volume (one catalogue refresh per postcode per ~20 hours):

| Source | Used for | Notes |
|---|---|---|
| marktguru.de | weekly offers by postcode | unofficial, may stop working at any time |
| norma-online.de, action.com, globus-baumarkt.de, expert.de | offers not on marktguru | HTML scraping, each can be switched off |
| OpenStreetMap / Nominatim | geocoding, nearest branches, opening hours | © OpenStreetMap contributors (ODbL). Nominatim usage policy respected: ≤ 1 request/s, identifying User-Agent, results cached |
| OSRM demo server | road distances / routes | public demo instance, light use only |
| Open Food Facts | barcode → product name | ODbL |
| clever-tanken.de | fuel price near you | one request per day |
| Idealo / Geizhals / Google Shopping | online price comparison | **deep links only** – nothing is fetched |
| PriceInfo (Germany) | pack lookup for a valid EAN-13, including scans saved as "EAN …" | **deep link only** – sends the digits when clicked |
| GeoNames postcode table (`data/plz.csv`) | postcode → place/coordinates | CC BY 4.0 |

Prices shown are **without guarantee** – the shelf price always wins. If you run this for more than a household,
respect the sources' terms and keep the request volume low. Do not put it on the public internet unprotected.

## Security model

- One shared family PIN → per-device session token (cookie + header), revocable in *Settings → Signed-in devices*; *Sign out* revokes it server-side. Per-profile PINs for other households, enforced on every HTTP method.
- All mutations are real `POST`s with a JSON body and require a custom header (CSRF); bodies are size-capped, every field is validated server-side. PINs never travel in a URL.
- Mutations are serialised (one read-modify-write at a time), so two phones adding items in the same instant never lose one.
- Untrusted strings are never interpolated into inline JavaScript; the static test suite enforces this.
- Brute-force lock-out after 5 failed PINs (per client and global); no PINs or payloads in logs.
- CSP, `nosniff`, `frame-ancestors 'self'`, no third-party scripts; static files are served from an allow-list.
- Recipe importer refuses loopback/link-local/private targets and non-http(s) schemes.
- Designed for a private network (LAN / Tailscale). Internet exposure only via Tailscale Funnel + `SL_INVITE_ONLY=1`.

- Trust model: whoever holds the **family PIN is the household administrator** (can back up all its profiles, manage members and devices). Member PINs give privacy between members, not from the administrator.
- Offline cache (service worker) holds only an allowlist of read-only endpoints, keyed per session identity; sign-out purges it.

v41 is a hardening release after an external code review (`docs/RELEASE_v41.md`, which also lists the v42 backlog). Found something? See `SECURITY.md` — reports get priority.

## Docker

```
docker build -t einkaufsliste .
PIN=$(openssl rand -hex 6); echo "PIN: $PIN"      # keep it – it is not stored anywhere else
docker run -d -p 127.0.0.1:8000:8000 -e APP_PIN="$PIN" -v einkaufsliste-data:/data einkaufsliste
```
This publishes the port on the host's loopback only – the usual setup behind a reverse proxy, Tailscale or a VPN.
Use `-p 8000:8000` to serve the LAN directly; then the PIN is the only barrier, so do it only on a network you trust and
keep the host firewalled from the internet. Without `APP_PIN` the container binds to its own loopback and is unreachable
on purpose (`DEMO=1` is the exception). All mutable data (profiles, backups, catalog, secrets) lives in `/data`
(`DATA_DIR`), created owner-only (umask 077) by the unprivileged `einkauf` user inside the image – if you bind-mount a
host directory instead of a volume, `chown` it to that uid (`docker run --rm einkaufsliste id -u einkauf`) and keep it
`chmod 700`. Off-host backups (`BACKUP_TARGET`) contain the whole household: restrict who can read the target, or point
it at an encrypted location (e.g. `rclone` crypt remote).

Supply chain: no pip dependencies; the base image is pinned by digest and Dependabot (`.github/dependabot.yml`) opens a
PR when a newer `python:3.12-slim` or action version appears. CI (`.github/workflows/ci.yml`) runs the test suites on
every push and, on `main`, builds the image, writes an SPDX SBOM (artifact `sbom`) and runs a Trivy scan for
HIGH/CRITICAL OS/Python CVEs (informational, visible in the job log). Vendored code: `vendor/qrcode` (python-qrcode,
BSD) – the only third-party Python in the tree.

## Operations on a small Linux box
`linux/install.sh` is idempotent, installs `tesseract-ocr tesseract-ocr-deu python3-pil` for receipt scanning (optional – the button simply disappears without them), restarts the service, and also sets up: unattended security updates (reboot 04:30 if needed), a weekly reboot (Sun 04:30), and a daily off-device backup timer — put a target in `/etc/einkaufsliste.env`, e.g. `BACKUP_TARGET=user@nas:/backups/einkaufsliste`, `/media/usb/einkaufsliste`, `taildrop:my-laptop` or `rclone:gdrive:einkaufsliste`.

## Tests

```bash
python3 tests/run_all.py          # API end-to-end, invite flow, parsers, static checks (~30 s)
pip install playwright && python3 -m playwright install chromium-headless-shell   # optional UI tests
```

## Project layout

`app.py` HTTP server & routes · `core.py` config/validation/storage/profiles · `offers.py` deal catalogues, fuel,
routes · `shops.py` own shops · `meals.py` recipes · `insights.py` history, prices, barcodes · `invites.py`
guest links · `static/` PWA front-end · `linux/`, `windows/` run scripts · `docs/` German changelog and notes.

## Support the project

This is a one-person hobby project, built evenings and weekends for my own family and shared for free under the MIT
licence. There is no company behind it, no paid tier, and there never will be ads or tracking.

If it saves you money at the checkout or a Saturday morning of flyer-reading, you can buy me a coffee:

<a href="https://ko-fi.com/rgangwish"><img src="https://storage.ko-fi.com/cdn/kofi3.png?v=3" height="40" alt="Buy me a coffee at ko-fi.com"></a>

**https://ko-fi.com/rgangwish**

Donations go towards the things that keep the project alive: electricity for the netbook under the stairs, a
Raspberry Pi to test the install script on, and the occasional bar of chocolate while fixing a parser that a
retailer broke overnight. Stars ⭐, bug reports and pull requests are just as welcome.

If you self-host the app, the "Support ♥" link in *Settings → About* points at `DONATE_URL` from your environment —
leave it as is, point it at your own page, or set it empty to remove it.

## Licence

MIT — see [LICENSE](LICENSE). Not affiliated with marktguru, any retailer, OpenStreetMap or Open Food Facts.
