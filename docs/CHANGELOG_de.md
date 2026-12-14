# Einkaufsliste Großlittgen – how to run

## v43.1 – Nachtrag zum Audit (Dezember 2026)

Umsetzung der offenen Punkte aus `docs/SECURITY_AUDIT_2026-12.md` (außer CSP, das ein eigener Schritt bleibt).

- **Browser-Tests laufen jetzt in CI** (Job Python 3.12: Playwright + Chromium werden installiert; `SL_REQUIRE_UI=1`
  bzw. `--require-ui` macht einen fehlenden Browser zum Fehler statt zum Skip). 171 Checks statt 152; +≈45 s pro Lauf.
  Der 3.10-Job bleibt API-only.
- **Threat Model** steht jetzt in `SECURITY.md`: Assets, Vertrauenszonen, was der Code garantiert und was der Betrieb
  liefern muss, was ausdrücklich außerhalb liegt.
- **Dependabot:** Docker bleibt auf der `python:3.12-slim`-Linie (nur Digest-Updates; Major/Minor ignoriert), Action-Bumps
  kommen gebündelt in einer PR.
- **Start-Skripte (`windows/`) geprüft:**
  - `start_mac_linux.command` enthielt eine **fest eingetragene PIN** (`355049`) im öffentlichen Repo → fragt jetzt
    wie die Windows-Variante (oder liest `windows/pin.txt`, das git-ignoriert ist). *Wer diese PIN produktiv nutzt:
    bitte ändern.*
  - `server_beenden.bat` beendete **alle** `pythonw.exe` → nur noch Prozesse, deren Kommandozeile `app.py` enthält.
  - `start_windows.bat` liest optional `windows/pin.txt`; Prompt-Texte: 4–32 Zeichen, leer = nur dieser PC (v43-Verhalten).
  - `run_hidden.vbs`, `autostart_einrichten.bat`: kein Befund (PIN nur in Prozess-Umgebung, Arbeitsverzeichnis korrekt,
    keine Ausgabe der PIN). Bekannte Einschränkung: `pythonw` ohne Log – Fehler sind unsichtbar; bei Problemen
    `start_windows.bat` im Vordergrund nutzen.
  - Beispiel-PIN in einem alten Changelog-Snippet durch Platzhalter ersetzt.
- Statischer Test `SEC-30`: keine numerische `APP_PIN=` in Skripten/Doku, `pin.txt` ignoriert, `server_beenden` gezielt.

## v43 – Härtung nach externem Quellcode-Review (Dezember 2026)

Befunde eines externen Reviews des öffentlichen Repos (Stand 5bb296c). Keiner betrifft ein konkret ausgenutztes Problem, alle
betreffen Standardwerte, die *andere* Installationen unsicher machen könnten.

- **Ohne `APP_PIN` nur noch localhost.** Ein Server ohne PIN lauschte bisher auf allen Schnittstellen – jeder im WLAN
  konnte lesen und ändern. Jetzt: ohne PIN `127.0.0.1`, mit PIN (oder `DEMO=1`) wie gewohnt `0.0.0.0`; `BIND=` überschreibt
  explizit. Startmeldung sagt klar, was gilt.
- **PIN-Regel im Installer:** 4–32 Zeichen, keine Leerzeichen; leer wird nicht mehr akzeptiert. Längere Passphrasen sind
  erlaubt; der Vergleich läuft jetzt über UTF-8-Bytes, damit auch Umlaute in einer Passphrase funktionieren (vorher hätte
  `hmac.compare_digest` bei Nicht-ASCII einen Fehler geworfen).
- **BIND mit IPv6-Adresse** (z. B. `::` oder die Tailscale-v6-Adresse) wird erkannt.
- **Einladungs-Codes nicht mehr im access.log:** `/join/<code>` wird als `/join/[redacted]` protokolliert (auch mit Query).
  Wer vor v43 Einladungen verschickt hat und das Log mit anderen Konten geteilt hat: offene Einladungen neu erzeugen.
- **Dateirechte:** `UMask=0077` im systemd-Dienst, `os.umask(0o077)` beim Start (POSIX), Installer setzt bestehende
  Datenordner auf owner-only. Windows unverändert.
- **Lieferkette:** `.git`, Tests, Doku nicht mehr im Docker-Image; Basis-Image per Digest gepinnt + Dependabot (Docker und
  Actions, wöchentlich); CI mit `permissions: contents: read`; auf `main` zusätzlich SBOM (SPDX) und Trivy-Scan
  (informativ). Docker-Beispiele: zufällige PIN, Port nur auf `127.0.0.1` veröffentlicht.
- **Doku:** Vertrauensgrenze (HTTP im LAN, Tailscale Serve schützt den LAN-Port nicht), Backup-Ziel absichern.
- CSP ohne `unsafe-inline` bleibt eigener Schritt (Plan in `docs/RELEASE_v41.md`).

Tests: `bind_address`, `redact_log_line`, Installer-PIN-Schleife (echte bash), e2e: Einladungs-Code taucht nicht im Log auf,
Dateirechte owner-only.

## In Arena (now)
Use the live preview panel named "Shopping list" (port 8000). Use its "open in new tab"
button to get it as a normal browser tab. Do NOT open index.html from the file list –
that is just the static file without the server.

## At home (recommended – runs every day, auto-refreshes Mondays 07:00)
1. Download the whole `shopping` folder.
2. Install Python 3 if needed (https://www.python.org/downloads/ – on Windows tick "Add python.exe to PATH").
3. Start it:
   - Windows: double-click `windows/start_windows.bat`
   - Mac/Linux: double-click `start_mac_linux.command` (or run `python3 app.py`)
   Your browser opens http://localhost:8000 automatically.
4. Leave the black window open; close it to stop the app.

## From your phone / other devices in the house
Open http://<IP-of-the-PC>:8000 (find the IP with `ipconfig` on Windows or `ip a` on Linux).

## Files
- items.json        your list (names, search terms, quantities, usual prices, checkmarks)
- offers_cache.json last offer search
- access.log        request log (safe to delete)
Settings via environment variables: ZIP (default 54534), PORT (8000), REFRESH_DAY (0=Mon), REFRESH_HOUR (7)

## Recipes of the week
"Rezepte vorschlagen" scores the built-in catalog (recipes.py, ~30 kid-friendly family dinners) against the current
flyer deals. Check the ones you'll cook, "Mehr Vorschläge" swaps unchecked ones for the next best,
"Zutaten in Einkaufsliste übernehmen" adds/updates the ingredients as checked trip items.
Add your own recipes to recipes.py (same format). Ingredient deals are cached 20 h in ingredient_cache.json.

## Security notes
- No database, no SQL: data lives in JSON files → SQL injection is not possible. All user text is stored as plain
  text and HTML-escaped when rendered; dynamic handlers use data-attributes (no string-built JavaScript).
- Every API field is whitelisted and validated (type, range, length); request bodies are capped (64 KB / 8 KB on GET);
  errors never leak stack traces. Security headers: CSP, nosniff, no-referrer, no-store.
- Optional PIN: start with `APP_PIN=1234 python3 app.py` (Windows: `set APP_PIN=1234` before `python app.py`).
  Required whenever the app is reachable from the internet (tunnel). Sessions are HttpOnly + SameSite=Strict cookies,
  which also blocks cross-site request forgery. Wrong PINs are delayed 1 s.
- Run `python3 tests/run_all.py` to re-check all of the above.
- Still single-user-trust by design: anyone who knows the PIN can edit everything. Don't expose it without a PIN.

## Dauerhaft erreichbar machen (statt trycloudflare-Testlink)

Die installierte Home-Screen-App ist an ihre Adresse gebunden. Für den Dauerbetrieb:

**Option A – Rechner zu Hause (alter Laptop, Raspberry Pi, NAS)**
1. Ordner `shopping` kopieren, `python3 app.py` per Autostart (Windows: `windows/start_windows.bat` in den Autostart-Ordner; Linux: `systemd`-Service, Beispiel unten).
2. Im Heimnetz erreichbar unter `http://<ip-des-rechners>:8000` – reicht fürs WLAN zu Hause, aber **nicht** unterwegs und Service-Worker/Install nur über HTTPS oder localhost.
3. Für unterwegs + HTTPS: kostenlosen **Cloudflare Tunnel mit festem Namen** (braucht eine eigene Domain, ~10 €/Jahr):
   `cloudflared tunnel login` → `cloudflared tunnel create einkauf` → `cloudflared tunnel route dns einkauf einkauf.deine-domain.de` →
   `cloudflared tunnel run --url http://localhost:8000 einkauf` (als Dienst: `cloudflared service install`).
   Ergebnis: `https://einkauf.deine-domain.de`, immer gleich, PIN-geschützt wie bisher.

**Option B – Tailscale (kein Domain-Kauf, nur eigene Geräte)**
Tailscale auf Server + Handys installieren, `tailscale serve --bg 8000` → feste HTTPS-Adresse `https://<rechner>.<tailnet>.ts.net`, nur für eure Geräte sichtbar.

**systemd-Beispiel** (`/etc/systemd/system/einkauf.service`):
```
[Unit]
Description=Einkaufsliste
After=network-online.target
[Service]
WorkingDirectory=/home/pi/shopping
Environment=APP_PIN=<eure-PIN>
ExecStart=/usr/bin/python3 app.py
Restart=always
User=pi
[Install]
WantedBy=multi-user.target
```
`sudo systemctl enable --now einkauf`

Datendateien zum Sichern: `items.json`, `settings.json`, `meal_plan.json`, `custom_recipes.json`, `history.json`.

## Profile (mehrere Haushalte)
Oben links auf den Profil-Button tippen → Profil wählen oder neues anlegen (Name, PLZ, Symbol).
Jedes Profil hat eigene Liste, Postleitzahl/Filialen, Auto & Kraftstoff, Rezepte (Standardkatalog
kann pro Profil ausgeblendet werden, importierte Rezepte sind privat), Wochenplan und Ausgaben-Historie.
Daten liegen in `profiles/<id>/`. Die Profilwahl wird pro Gerät gemerkt (gleiche PIN für alle).

## Barcode-Scanner
Artikel hinzufügen → „Scannen“: Kamera auf den Strichcode halten (Chrome/Android nativ, iPhone über
eingebauten Scanner), Produktname/Größe kommen aus Open Food Facts; unbekannte Codes können manuell
eingetippt oder als „EAN …“ übernommen werden.

## v41 (Dez 2026) – Sicherheits-Update nach externem Code-Review
- Mitglieds-PIN wird auch bei POST geprüft; unbekannte Profil-ID → 404 statt stillem Rückfall.
- Alle Änderungen als echte POST-Requests; GET-Tunnel und GET-Login-Formular entfernt – PIN steht nie in einer URL.
- Keine Daten mehr in `onclick`-Handlern (XSS-Härtung), statischer Test verhindert Rückfall.
- „Abmelden“ widerruft die Geräte-Session serverseitig (Header + Cookie); offline wird es vor dem App-Start nachgeholt.
- Schreibzugriffe seriell – zwei Handys gleichzeitig verlieren keinen Artikel.
- Service Worker: Allowlist, Cache pro Server-Session-ID, Manifest/Einladungsseiten `no-store`.
- Details und v42-Backlog: `docs/RELEASE_v41.md`.

## Neu (Nov 2026)
- **Wieder drauf?** – Leiste über der Liste schlägt regelmäßig gekaufte Artikel vor, die wieder fällig sind (aus der Historie).
- **Preisgedächtnis** – `profiles/<id>/prices.json`; Liste zeigt „▼ Tiefstpreis seit N Wochen“, geschätzte Normalpreise werden nach 3 Käufen durch den Median der echten Preise ersetzt.
- **Profil-PIN** – ⚙ → „Profil-PIN“ sperrt das aktuelle Profil zusätzlich zur App-PIN (🔒 im Profilmenü).
- **Rezept-Tags** – übernommene Zutaten tragen den Rezeptnamen (Liste + Einkaufsmodus); Reste-Check beim Übernehmen („vor 2 Tagen erst gekauft“).
- **Sprache** – 🎙 im Hinzufügen-Dialog: „Milch, Butter und 2 Paprika“.
- **Liste teilen** (WhatsApp/Clipboard) und **Backup (.zip)** in den Einstellungen.

## Struktur (seit dem Modul-Split)
- `app.py` – HTTP-Server, Routen, Scheduler (startet alles)
- `core.py` – Konfiguration, Validierung, Profile, Settings, Items/Angebots-Cache, Health-Status
- `offers.py` – marktguru-Suche, Spritpreis, Reiseprofile (OSM)
- `meals.py` – Rezeptkatalog, Link-Import, Zutaten-Deals, Wochenplan
- `insights.py` – Historie, Preisgedächtnis, „Wieder drauf?“, Barcode, Backups, Dubletten
- `static/` – `app.js`, `app.css` (versioniert per Hash), Service Worker, Icons
- `tests/test_parsers.py` – Offline-Regressionstests (Rezeptparser, Zutaten-Mapping, Dubletten, Payload)
- `backups/` – nächtliches Zip (03:30, 14 Tage) – diesen Ordner bei einem Umzug mitnehmen

## Route (Plan → „Route planen“)
Ordnet die Filialen des besten Plans zur kürzesten Rundfahrt ab Zuhause (bzw. Reise-PLZ), holt Straßenkilometer/Minuten von OSRM
und öffnet alle Halte in dieser Reihenfolge in Google Maps (iPhone zusätzlich Apple Karten, 1. Halt). Koordinaten kommen aus dem
Reise-Profil (`settings.travel[plz].coords`, OpenStreetMap/Nominatim); beim ersten Aufruf wird das Heimat-Profil einmalig gebaut (~20 s).
Filialen außerhalb des Nahbereichs werden per „Kette + Ort“ nachgeortet und gemerkt. API: `GET /api/route?stores=Lidl,REWE`.

## Öffnungszeiten, Laden-Auswahl, Liste nach Laden
- Öffnungszeiten kommen aus OpenStreetMap (`opening_hours`-Tag, im Reise-Profil unter `hours`); `offers.hours_today()` liest die
  gängigen Muster („Mo-Sa 07:00-21:00; Su,PH off“). Angezeigt in Plan, Route, Einkaufsmodus und Listen-Gruppen („bis 20:00“ / „heute geschlossen“).
- Plan → „Ich fahre zu“: Chips für alle Filialen mit Angeboten. Auswahl erzwingt diese Filialen (pro Profil im Gerät gemerkt),
  der automatische Bestplan wird darunter als Vergleich gezeigt. „Automatisch“ setzt zurück. Einkaufsmodus und Liste folgen der Auswahl.
- Liste: abgehakte Artikel werden nach Laden gruppiert (Plan-Filialen zuerst, dann günstigstes Angebot, dann „Ohne Angebot“), innerhalb
  der Gruppe höchste Ersparnis oben; Kopfzeile mit Summe/Ersparnis/Öffnungszeit. Umschalten unten: „A–Z“ ↔ „Nach Laden“.
- Angebote > 4× des üblichen Preises werden als Fehltreffer ignoriert (z. B. Toaster für „Toastbrot“).

## Audit 2026-11-21 (Robustheit & Sicherheit)
- Alle JSON-Dateien werden atomar geschrieben (`core.write_json`: tmp + fsync + `os.replace`, bis zu 8 Wiederholungen bei Windows-`PermissionError`)
  und unter demselben RLock gelesen (`core.read_json`); eine kaputte Datei wird nach `*.corrupt` verschoben, die App läuft weiter.
- Rezept-Import: `_safe_url` erlaubt nur öffentliche Adressen (blockt privat, loopback, link-local, 100.64/10 = Tailscale, nicht-globale),
  prüft jeden Redirect erneut (`_SafeRedirect`, max. 5), nur Ports 80/443/8080, 3 MB Limit.
- Angebote: abgelaufene (`to` < heute) fallen beim Lesen raus (`offer_valid`), nicht erst beim Refresh; Kaltstart-Ausreißer > 4× Median
  werden verworfen (`drop_outliers`).
- Zutaten: „2 Dosen Tomaten (400 g)“ → 0,8 kg (Anzahl × Klammergewicht).
- Öffnungszeiten: Mittagspausen („öffnet 14:00“), Datumsregeln (`Dec 24 …`) nur am jeweiligen Tag. Plan: ab 12 Uhr werden Läden,
  die zu sind oder vor Ankunft + 30 min schließen, automatisch ausgelassen (Hinweiszeile; Chip-Auswahl erzwingt). OSRM-Ausfall → ≈ Luftlinie × 1,3.
- PWA: Shell `no-store` + network-first, Assets inhaltsgehasht; offene Tabs laden sich bei neuem Build selbst neu (Vordergrund-Check, max. alle 30 min).
- Nachtrag: `drop_outliers` vergleicht Einheitenpreise (€/kg, €/l) innerhalb derselben Einheit; Stück-Angebote nur gegen die Mehrheitsgruppe
  (Vorratspackungen bleiben, Toaster fliegt). Plan: Pill „Jetzt einkaufen / Vorausplanen“ (Standard: jetzt Mo–Sa 07–21 Uhr, sonst voraus;
  Wahl gilt für den Tag) ersetzt den 12-Uhr-Schnitt. Restrisiko bewusst offen: DNS-Rebinding beim Rezept-Import (zwei Auflösungen), Tailnet-only.

## Angebote-Tab & Umkreis (neu)
- **Angebote**: alle aktuellen Prospekt-Angebote für die eigene PLZ (Supermärkte, Discounter, Drogerien, Getränkemärkte, Biomärkte – je nachdem, was es vor Ort gibt). Suche, Laden-Filter, Kategorie, Sortierung, „+“ setzt den Artikel direkt auf die Liste.
- **Umkreis** (Einstellungen → Ort): 0/15/25/40 km. Die App probiert Nachbar-PLZ durch und behält nur die, die *neue* Ketten bringen (max. 5). Erster Aufbau dauert einige Minuten und läuft im Hintergrund; Ergebnis wird gespeichert.
- **Gruppen**: 21 grobe Warengruppen (Obst & Gemüse … Spielzeug, Möbel, Elektronik, Baumarkt, Tier …) in `groups.py`; marktguru-Kategorien per `data/mg_categories.json` (parentId-Cluster) zugeordnet, NORMA & Rest per Schlagwort-Heuristik. Feinkategorie-Dropdown zeigt nur Kategorien der gewählten Gruppe.
- **NORMA** (nicht auf marktguru): eigener Parser `norma.py` für norma-online.de, bundesweite Wochen-Angebote (Mo/Mi/Fr-Starts, Coupons als „App“ markiert; regionale Zusatzangebote fehlen). Schalter in Einstellungen → Ort. Fließt in Angebote-Tab *und* Listen-Preisvergleich ein.
- **Action** (nicht auf marktguru): `action.py` liest die Wochenangebote (Mi–Di, ~20–30 Artikel) aus action.com. Schalter in Einstellungen → Ort.
- **Globus Baumarkt** (`retail.py`): „Aus unserer Werbung“ inkl. Black Week, ~340 Artikel, 6 Seiten à 4 MB einmal täglich. **expert Wittlich** (`retail.py`): filialspezifische „Aktuelle Angebote“ aus dem dataLayer, ~60–80 Artikel. Beide ohne explizites Enddatum → Gültigkeit = 7 Tage ab Abruf.
- **Zusätzliche PLZ** (Einstellungen → Ort): feste Extra-Postleitzahlen (max. 4), z. B. 54516 Wittlich → Woolworth, KiK, Thomas Philipps, Futterhaus. Katalog-Branchen jetzt auch Kaufhaus, Mode & Schuh, Spielzeug & Baby, Zoo & Garten.
- Nicht machbar (Stand 11/2026): **Würth** (B2B, Preise nur mit Kundenlogin), **BUNGERT** (kein Online-Prospekt), **GLOBUS Markthalle Wittlich** (Prospekt nur als Blätterkatalog auf mein-handzettel.de, keine Artikeldaten; nicht auf marktguru), **C&A / Ernsting's family / Takko / Mister*Lady** (Online-Sale-Kataloge mit hunderten Artikeln, keine lokalen Wochenangebote – auf Wunsch anbindbar), **Müller** (Bot-Schutz, 403 für Nicht-Browser), **CENTERSHOP** (Website im Wartungsmodus, kein Online-Prospekt). **dm** kommt über marktguru (national gleiche Angebote, PLZ Gillenfeld im Umkreis-Set).
- Katalog-Aufbau: Start → pro Profil Heim-PLZ zuerst, dann Extra-/Umkreis-PLZ, dann Norma/Action/Globus/expert; Teilergebnisse werden nach jeder Branche gespeichert (Header zeigt Fortschritt, Fehler mit „erneut“). `POST /api/catalog/refresh` stößt einen Neuaufbau an; fehlende Kataloge werden beim Öffnen des Tabs automatisch nachgeladen. marktguru-Aufrufe mit Retry/Backoff (429/5xx).
- Preisvergleich der Liste: marktguru-Suche nur für die Heim-PLZ (max. 3) + lokale Katalogsuche über alle PLZ/Quellen; pro Artikel bleibt das günstigste Angebot *jedes* Ladens erhalten (vorher Top-8 → Läden fehlten im Plan).
- Daten liegen in `catalog/<plz>.json` bzw. `catalog/norma.json`, `catalog/action.json`, werden wöchentlich und bei PLZ-Wechsel erneuert. `data/plz.csv` = GeoNames (CC BY 4.0).

## Weiteres Handy einrichten (/setup)
Öffne `https://<dein-server>/setup` (Link auch in Einstellungen → Installieren). Die Seite zeigt einen QR-Code
mit der Server-Adresse, Links zur Tailscale-App (iOS/Android) und die Schritte „Zum Startbildschirm hinzufügen“.
Die PIN wird dort nie angezeigt. `?lang=en` für Englisch; `PUBLIC_URL=https://…` erzwingt die angezeigte Adresse.
QR-Code: `vendor/qrcode` (reine Python-Bibliothek, keine Installation nötig).

## Familien & Profile
Profile sind in **Familien** organisiert: ein Hauptprofil (verwaltet Mitglieder und die Familien-PIN) plus beliebige
Mitglieder mit jeweils eigener Liste, Rezepten und Historie (Postleitzahl/Auto werden beim Anlegen vom Hauptprofil übernommen).
- **Familien-PIN** (Einstellungen → Familien-PIN im Hauptprofil): sobald gesetzt, ist die ganze Familie – Namen eingeschlossen –
  auf anderen Geräten unsichtbar, bis dort „Andere Familie freischalten (PIN)“ mit dieser PIN eingegeben wurde. PINs müssen
  zwischen Familien eindeutig sein.
- **Mitglieds-PIN** (optional, Einstellungen → Profil-PIN im Mitgliedsprofil): schützt nur dieses Mitglied zusätzlich.
- Nur das Hauptprofil kann Mitglieder anlegen, umbenennen, löschen oder deren PIN zurücksetzen; Mitglieder verwalten nur sich selbst.
  Das Löschen eines Hauptprofils löscht die ganze Familie.
- `profiles.json`: Mitglieder tragen `"family": "<id des Hauptprofils>"`; Profile ohne dieses Feld sind Hauptprofile.

## Sicherheit (Stand v30)
- `.secret` (wird beim ersten Start erzeugt, 0600): Server-Schlüssel für Sitzungs-Token und PIN-Hashes. Datei löschen →
  alle Geräte müssen sich neu anmelden. Nicht weitergeben, nicht ins Backup-Zip.
- Profil-/Familien-PINs: PBKDF2-SHA256 (200 000 Runden, mit Server-Schlüssel gepfeffert); alte Hashes werden beim nächsten
  Entsperren automatisch umgestellt.
- Brute-Force-Schutz: pro Client-Adresse 5 freie Versuche je 15 min (App-PIN, Familien-PIN, Mitglieds-PIN), danach 30 s
  verdoppelnd bis 1 h (HTTP 429 + Retry-After). Hinter dem Tailscale-Proxy zählt `X-Forwarded-For`.
- `/api/backup` enthält nur die auf dem Gerät freigeschalteten Familien, ohne PIN-Hashes (nächtliches Server-Backup bleibt vollständig).
- Access-Log ohne Query-Strings (keine PINs/Daten im Log); `Permissions-Policy`-Header; Host-Header auf `/setup` wird validiert.
- Performance: Katalog im Arbeitsspeicher (invalidiert bei Dateiänderung) → Angebote-Suche ~5 ms statt ~250 ms;
  gzip für HTML/JS/CSS/JSON (app.js 94 → 31 KB, Boot 30 → 6 KB); `profiles.json` mtime-gecacht.

## Tests
`windows\tests.bat` (Windows) bzw. `python3 tests/run_all.py` führt alles aus – dauert ca. 20 s:
- `tests/test_static.py` – Syntax (Python/JS), doppelte JS-Funktionsnamen, verwaiste onclick-Handler, fehlende i18n-Schlüssel.
- `tests/test_parsers.py` – Parser für Preise/Mengen/Prospektdaten.
- `tests/test_invites.py` – Einladungs-Modus (`SL_INVITE_ONLY=1`): Außen = 404, Einladung → Gerätecookie, Manifest-Start-URL, Widerruf.
- `tests/test_e2e.py` – startet eine **Kopie** der App in einem Temp-Ordner (eigene Daten bleiben unberührt, keine
  Netz-Jobs dank `SL_NO_BACKGROUND=1`) und prüft API, Familien/PINs, Backup-Abgrenzung, Brute-Force-Sperre, Log-Maskierung
  und – falls Playwright installiert ist – alle Tabs im Handy-Browser (Plan-Ladenwahl, Angebote-Sheet, Rezepte, Profile).
  `--no-ui` nur API, `--keep` behält den Temp-Ordner.
  UI-Tests: `pip install playwright && python -m playwright install chromium`.
Vor jedem Update ausführen; Exit-Code 1 = etwas ist kaputt.

### v34
- **Eigene Rezepte** (Rezepte-Tab → „✚ Eigenes Rezept“): Titel, Portionen, Minuten, Zutaten (eine pro Zeile, mit Menge),
  Zubereitung, Schlagworte, Foto (clientseitig auf ≤ 640 px verkleinert, als data-URL ≤ ~160 KB in `custom_recipes.json`).
  Zutaten laufen durch dieselbe Erkennung wie der Link-Import (`build_custom_recipe`), werden auf 4 Portionen skaliert und
  gegen die Wochenangebote bewertet. Bearbeiten/Entfernen in der Karte. Endpoint `POST /api/recipes/custom` (JSON-Body,
  `MAX_BODY` 256 KB). Rezepte erscheinen jetzt auch ohne geladene Angebote (Normalpreise).
- **Läden ein/aus** (Einstellungen → Läden): jeder Laden aus den Katalogdateien mit Angebotszahl, Quelle und PLZ;
  Schalter aus → `settings.hidden_stores`, wirkt auf Angebote, Plan, Rezepte, Suche (`_load_catalog` filtert).
  `/api/meta.storeList`, `/api/settings {store, enabled}` bzw. `{hidden_stores:[…]}`.
- Einladungs-Willkommensseite erkennt iPhone/Android und zeigt die passenden Installationsschritte; Teilen-Knopf mit
  WhatsApp-Fallback.

### Einladungs-Modus (v33, `SL_INVITE_ONLY=1`)
Für Gäste ohne Tailscale: Server per `tailscale funnel` öffentlich machen, aber die App beantwortet Anfragen von
außerhalb (öffentliche Adresse im `X-Forwarded-For` des Loopback-Proxys oder `Tailscale-Funnel-Request`-Header) mit
einem leeren 404 – es sei denn, der Browser hat ein signiertes `sl_device`-Cookie. Das gibt es nur über `/join/<code>`;
Codes erzeugt `/invite` (Tür-PIN nötig), 72 Bit Zufall, 48 h / 3 Nutzungen, Fehlversuche zählen ins PIN-Budget.
Geräte stehen in `access.json`, sind dort widerrufbar; das Manifest trägt für eingeladene Geräte den Token einmal
in `start_url`, damit die Home-Bildschirm-App (eigene Cookies auf iOS) ihn beim ersten Start wieder bekommt.
LAN/Tailscale (100.64/10, fd7a:…) bleiben ungegated. Anleitung: `linux/README_NETBOOK.md` §10.

### Red-Team-Protokoll (v32)
Geprüft gegen eine Sandbox-Kopie: Auth-Bypass über Pfadtricks/gefälschte Cookies & Header, Rate-Limit-Umgehung,
Profil-ID-Injection, XSS über Artikel-/Profilnamen/Emoji, Settings-Verschmutzung, JSON-Bomben, Slowloris,
Header-Floods, Scrape-Verstärkung, Informationslecks. Behoben: X-Forwarded-For-Rotation (nur letzter Hop eines
Loopback-Proxys zählt + serverweites Fehlbudget), Profil-Enumeration über `unlock`, Markup im Emoji-Feld,
Scrape-Spam über `/api/catalog/refresh` (Cooldown 10 min erzwungen / 1 min normal), Idle-Socket-Timeout 30 s
(`SL_SOCKET_TIMEOUT`), leise Behandlung abgebrochener Verbindungen. Alle Punkte sind als Tests in `tests/test_e2e.py`.
Bewusst akzeptiert: DNS-Rebinding beim Rezept-Import (braucht Tür-PIN + eigene DNS-Zone; Ziel wäre nur das Heimnetz,
3 MB Limit, Ergebnis wird nur als Rezept geparst).


## Änderungen

### v40
- **Geräte-Anmeldung:** jedes Handy bekommt beim PIN-Eingeben einen eigenen Schlüssel. Einstellungen › „Angemeldete Geräte“: umbenennen, einzeln abmelden oder „Alle anderen Geräte abmelden“ (schaltet auch den alten gemeinsamen Schlüssel ab). Bestehende Handys werden beim nächsten Öffnen automatisch umgestellt.
- **Kassenbon-Summe:** beim Abschließen des Einkaufs kann der echte Betrag eingegeben werden; Historie zeigt bezahlt vs. geplant, Monatssummen rechnen mit dem echten Betrag.
- **Gelernte Laufreihenfolge:** die Reihenfolge, in der Artikel im Laden abgehakt werden, wird je Geschäft gemerkt – beim nächsten Einkauf steht die Liste so, wie man durch den Laden geht.
- **Vorrat:** Artikel als „Vorrat“ markieren (Detail-Schublade). Ist ein Vorratsartikel nicht auf der Liste, erscheint er oben als „🧺 Vorrat leer?“-Chip – einmal tippen setzt ihn drauf.
- **Quellen-Warnung:** sind die Angebote älter als 4 Tage (STALE_DAYS), erscheint ein Hinweisbanner; der Server schreibt das auch ins Journal.
- **Backups außer Haus:** täglicher Timer (04:00) kopiert `backups/` per rsync/ssh, USB-Ordner, Taildrop oder rclone – `BACKUP_TARGET` in /etc/einkaufsliste.env (Beispiele stehen drin).
- **Wartung:** install.sh richtet unattended-upgrades (Sicherheitsupdates, Neustart 04:30 falls nötig) und einen wöchentlichen Neustart (So 04:30) ein.
- **DEMO=1:** `DEMO=1 python3 app.py` startet ohne PIN mit Beispiel-Haushalt und Fake-Katalog in `demo_data/` (löschen = zurücksetzen).
- **DATA_DIR** für alle veränderlichen Daten; Dockerfile (`-v daten:/data`) und GitHub-Actions-Workflow (Tests auf Python 3.10 und 3.12).
- README mit Screenshots (docs/screen_*.png).
- Kleinigkeiten: Vibration beim Wischen über Angebote, „Liste teilen“ auch als Link unter der Liste, bessere Lesbarkeit der grünen Chips im Dunkelmodus.

## v42 (Dez 2026) – Kassenbon scannen
- **Kassenbon fotografieren** beim Abschluss eines Einkaufs (oder im Plan-Tab unter „Ausgaben“ ohne Einkaufsmodus).
  Der Bon wird **auf dem eigenen Rechner** gelesen (tesseract, keine Cloud); das Foto wird sofort danach gelöscht,
  nur die erkannten Zeilen bleiben.
- Erkannt werden Artikelzeilen mit Preis, Mengenzeilen („3,29 € x 2“, „0,79 x 3“, „2 St. x 2,45 €/St.“), Rabatte
  (Rabatt, Preisvorteil, Lidl Plus, „50 % versch. Artikel“ → werden dem Artikel darüber abgezogen), Pfandrückgabe,
  Summe (SUMME / Zu zahlen / TOTAL / Kaufsumme) und Kartenbetrag als Gegenprobe, Laden und Datum.
  Getestet mit EDEKA-, Lidl-, Bäckerei-, ROFU- und Kinderschutzbund-Bons.
- **Prüfbildschirm:** jede Bon-Zeile wird einem Listen-Artikel zugeordnet (automatisch, auch Abkürzungen wie
  „BIO MESSM.TEE“ → „Meßmer Tee“), als „neu“ übernommen oder ignoriert. Unsichere Preise sind markiert und editierbar;
  „Summe der Zeilen“ gegen „Summe laut Bon“ zeigt sofort, ob alles stimmt. Lange Bons: zweites Foto anhängen.
- Zuordnungen werden **gelernt** (der nächste Bon derselben Kette ordnet sofort richtig zu).
- Bezahlte Preise landen in der Preis-Historie („Tiefstpreis seit …“), die Bon-Summe als „bezahlt“ beim Einkauf (🧾).
- Installation: `linux/install.sh` installiert `tesseract-ocr tesseract-ocr-deu python3-pil` mit und startet den Dienst
  nach einem Update jetzt automatisch neu. Ohne tesseract fehlt einfach der Foto-Knopf (Summe eingeben geht weiter).
- Technik: `receipt.py` (Vorverarbeitung mit Pillow: Bon freistellen, Beleuchtung glätten, binarisieren; tesseract
  psm 4, bei Summenabweichung zweiter Lauf mit psm 6), `POST /api/receipt` (Foto ≤ 1,2 MB, das Handy verkleinert auf
  2200 px grau), `/api/receipt/status` (Polling), `/api/receipt/learn`. Neue Tests: `tests/test_receipts.py` mit
  echten OCR-Texten als Fixtures (`tests/receipts/`).
- Fix: Content-Security-Policy erlaubte keine `blob:`-Bilder – betraf auch die Fotovorschau im Rezept-Editor.

### v42 – Sicherheits-Backlog aus dem v41-Review (Punkte 1–3)
- **Sitzungen laufen ab:** absolut nach 365 Tagen, bei Nichtbenutzung nach 90 Tagen (`SESSION_DAYS`, `SESSION_IDLE_DAYS`).
  Ein vergessenes altes Handy ist damit von selbst abgemeldet; aktive Geräte merken nichts.
- **Rezept-Import gegen DNS-Rebinding:** die Adresse wird einmal aufgelöst, jede IP geprüft, und genau diese IP bekommt
  die Verbindung (eigene Connection-Klassen, TLS weiterhin mit dem Hostnamen). Ein zweiter DNS-Lookup findet nicht statt.
- **Dekompressions-Limit:** gzip/deflate-Antworten werden auf 3 MB *entpackt* begrenzt (19-KB-„Bombe“ → Fehler statt 20 MB RAM);
  `Accept-Encoding: identity` wird mitgeschickt.
- **Begrenzter Worker-Pool:** maximal 24 gleichzeitige Verbindungen (`SL_MAX_WORKERS`), danach nach 10 s ein schnelles
  `503 Retry-After: 5` statt unbegrenzt neuer Threads. Tests decken alle vier Punkte ab.
- Wöchentlicher Abruf: schlägt er fehl (Netz weg, Quelle down), wird stündlich bis zu 6× wiederholt statt eine Woche zu warten.
- Journal: pro Postleitzahl eine Zeile mit Angebotszahl **je Laden** („catalog 54534 refreshed: 812 offers – ALDI SÜD 95, Lidl 120, …“).
- Offen (eigener PR, viel Fleißarbeit): CSP ohne `unsafe-inline` – ~155 Inline-Handler und ~80 Inline-Styles müssen dafür umgezogen werden.
