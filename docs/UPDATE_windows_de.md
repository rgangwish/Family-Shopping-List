# Update einspielen (ohne Datenverlust)

Das Update-Zip enthält **nur Programmdateien** – keine `profiles.json`, keinen Ordner `profiles/`, keine `backups/`,
kein `.secret`, keinen `catalog/`. Deine Listen, Einstellungen, Historie und Rezepte bleiben beim Entpacken unberührt.

1. `windows\server_beenden.bat`
2. Zip über `C:\Einkaufsliste\` entpacken (Dateien ersetzen: Ja)
3. `windows\run_hidden.vbs`
4. Optional: `shopping\windows\tests.bat` ausführen – muss „ALL SUITES GOOD“ melden.

Erststart auf einem neuen PC: die App legt `profiles.json`, `profiles/home/` und `.secret` automatisch an.

Sicherung vor dem Update (empfohlen): Einstellungen → „Backup (.zip)“ – oder einfach den Ordner `profiles\` kopieren.


> **v33:** `access.json` (eingeladene Geräte / offene Einladungen) liegt ebenfalls neben `app.py` und wird – wie `profiles\` und `.secret` – nie vom Update-Zip überschrieben.
