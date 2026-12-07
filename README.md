# Klinikküche Dienstplan – Demo

Dienstplan und Mitarbeiter-Speiseplan als Web-App fürs Handy. Diese Demo enthält **Beispieldaten**.
Demo-Passwort: `demo`

- `index.html` – die komplette App (HTML, CSS, JavaScript, ohne Zusatzsoftware)
- `sw.js` – Offline-Betrieb und automatische Updates
- `team.enc.json` – Dienstplan, verschlüsselt (AES-GCM, Schlüssel aus dem Passwort per PBKDF2)
- `menu.json` – Speiseplan, wird jede Woche automatisch aktualisiert (`.github/workflows/speiseplan.yml`)
- `tools/make_data.py` – erzeugt die Beispieldaten (realistische Besetzung, ohne echte Personendaten)
- `tools/import_excel.py` – Dienstplan aus einer Excel-Datei übernehmen (läuft im Hintergrund am PC/Server)
- `tools/update_menu.py`, `tools/parse_menu.py` – Speiseplan aus dem öffentlichen PDF auslesen
