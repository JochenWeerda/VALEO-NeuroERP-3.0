---
name: run-valeo-abnahme
description: Abnahme/Sichtpruefung von VALEO NeuroERP am laufenden System - Backend und Oberflaeche aus einem Arbeitsbaum starten, gegen den Pruefstand valeo_probe, mit fester Testanmeldung (kein Keycloak) und Rollen je Aufruf; Belege per API anlegen, Masken im Browser oeffnen, Register anklicken, Bildschirmfotos. Verwenden bei "Abnahme", "Sichtpruefung", "run the app", "starte Backend und Frontend", "Screenshot der Maske", "pruefe im Browser", "mit Rolle X ansehen".
---

# VALEO-Abnahme am laufenden System

Startet `app.main` (Port 8019) und Vite (Port 3011) aus **dem Arbeitsbaum, der geprueft werden soll**, gegen
`valeo_probe`. Die Anmeldung ist im Abnahme-Server ersetzt (kein Keycloak, keine echten Zugangsdaten); der Mandant ist
fest, die Rollen stehen im Token. Treiber:

- `server.py` - Backend mit ersetzter Identitaet, laeuft nur gegen `valeo_probe` auf diesem Rechner.
- `seed.py` - Grundbestand eines Abnahme-Mandanten (Kunde, Lieferant, EH-Saatgut mit Partie), wiederholbar.
- `seed_psm.py` - synthetischer Pflanzenschutzstand (SYN...) mit drei Artikeln; der Server zeigt ihn in den PSM-Masken.
- `seed_kasse.py` - Kasse mit simulierter TSE, Lager, Steuerschluesseln und Tresenartikeln (nach `seed_psm.py`).
- `browser.mjs` - Masken aufrufen, Register anklicken, Bildschirmfoto; meldet je Schritt die `/api`-Fehler.

Alle Pfade gelten ab der Wurzel des Arbeitsbaums. Windows, Git Bash.

## Voraussetzungen

- Pruefstand `valeo_probe` auf dem Migrationsstand des Arbeitsbaums (sonst `python scripts/pruefstand_db.py`, siehe
  CLAUDE.md). Pruefen:
  `python -c "import sqlalchemy as sa;print(sa.create_engine('postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe').connect().execute(sa.text('select version_num from alembic_version')).scalar())"`
- `packages/frontend-web/node_modules` vorhanden (bringt `@playwright/test` und Chromium mit).
- Redis auf 6379 (Docker-Stack).

## Ablauf (Agent)

```bash
export DATABASE_URL=postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe
python .claude/skills/run-valeo-abnahme/seed.py
# {"mandant": "abnahme", "kunde": "<uuid>", "artikel": "HY-ABNAHME", "partie": "P-42", "neu": true}
```

Backend und Vite je im Hintergrund (Bash `run_in_background`):

```bash
MASK_ACTION_BASE_URL=http://127.0.0.1:8019 DATABASE_URL=postgresql://valeo_dev:valeo_dev_2024@127.0.0.1:5432/valeo_probe REDIS_URL=redis://127.0.0.1:6379/0 python .claude/skills/run-valeo-abnahme/server.py
```

```bash
cd packages/frontend-web && VITE_BACKEND_PROXY=http://127.0.0.1:8019 npx vite --port 3011 --strictPort --host 127.0.0.1
```

Warten, bis beide antworten (Backend braucht ~30-60 s):

```bash
for i in $(seq 1 60); do a=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8019/openapi.json); b=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:3011/); [ "$a" = "200" ] && [ "$b" = "200" ] && break; sleep 3; done; echo "server=$a ui=$b"
```

### Belege per API (curl braucht weder Token noch Mandantenkopf)

```bash
B=http://127.0.0.1:8019/api/v1; K=<kunde aus seed.py>
curl -s -X POST $B/belege/sales_delivery/nummer-reservieren
ID=$(curl -s -X POST $B/docflow/ -H "Content-Type: application/json" -d "{\"doc_type\":\"sales_delivery\",\"customer_id\":\"$K\",\"items\":[{\"article_number\":\"HY-ABNAHME\",\"quantity\":10,\"unit\":\"EH\",\"charge\":\"P-42\"}]}" | python -c "import json,sys;print(json.load(sys.stdin)['id'])")
curl -s -X POST $B/docflow/$ID/release -H "Content-Type: application/json" -d "{\"idempotency_key\":\"abnahme-$ID\"}"
curl -s $B/belege/sales_delivery/$ID/tabs/positionen
curl -s "$B/saatgutberatung/HY-ABNAHME?flaeche_ha=12.5"
curl -s -H "X-Abnahme-Rollen: SALES_BEARBEITEN" "$B/margenkontrolle/belege/<angebot-id>/marge/zeilen"
```

Rollen fuer curl: Kopf `X-Abnahme-Rollen: a,b` (ohne Kopf: `admin`). Angebot: `doc_type` `sales_offer`, Position mit
`unit_price`.

### Masken im Browser

```bash
node .claude/skills/run-valeo-abnahme/browser.mjs --aus <ordner> \
  "1-neu=verkauf/lieferschein-erfassung/neu" \
  "2-lieferschein=verkauf/lieferschein-erfassung/$ID|Positionen" \
  "3-angebot-marge=sales/angebot/<angebot-id>|Marge"
node .claude/skills/run-valeo-abnahme/browser.mjs --aus <ordner> --rollen SALES_BEARBEITEN "4-ohne-margenrecht=sales/angebot/<angebot-id>|Marge"
```

- Schritt = `name=pfad[|Klicktext]`; Klicktext ist ein Register (ARIA-Tab) oder ein sichtbarer Text.
- Ausgabe: `<ordner>/<name>.png`, darunter je Schritt die `/api`-Antworten mit Status >= 400. Exit 1, wenn ein Klicktext
  fehlt. **Bilder ansehen** (Read auf die PNG) - ein "Wird geladen..." ist kein Ergebnis.
- `--rollen a,b` (Standard `admin`), `--warte ms` (Ruhezeit nach dem Laden, Standard 3000).
- `--aus` in den Scratchpad legen, nie ins Repo.

### Beenden

TaskStop auf beide Hintergrundaufgaben, dann pruefen, dass nichts mehr lauscht:

```bash
netstat -ano | grep -E ":3011 |:8019 " | grep -i "abh\|listen"
```

Steht noch ein Prozess da (PowerShell): `Get-CimInstance Win32_Process -Filter "ProcessId=<pid>" | Select CommandLine`
- nur beenden, wenn er `run-valeo-abnahme` oder `--port 3011` enthaelt.

## Ablauf (Mensch)

Dieselben zwei Starts; im Browser `http://127.0.0.1:3011` und in der Konsole
`localStorage.setItem('access_token', '<jwt>')` - einfacher ist `browser.mjs`.

## Gotchas

- **Rollen gehoeren ins Token, nicht in einen Kopf.** Masken holen Daten ueber `/api/v1/masks/.../data`; der Server
  delegiert das per HTTP an sich selbst (`MASK_ACTION_BASE_URL`) und reicht nur `Authorization` weiter. Ein
  Rollen-Kopf ginge dort verloren, die Delegation liefe als `admin` - das Register "Marge" zeigte so ohne Margenrecht
  Einstand und Spanne. Der Server liest die Rollen deshalb aus dem unsignierten JWT des Browsers.
- **`MASK_ACTION_BASE_URL` muss auf den Abnahme-Server zeigen.** Sonst delegiert er an :8000 und die Register melden 401.
- **Fachwege mit Pflichtkopf `X-Tenant-ID`** (`app.core.dependencies.get_tenant_id`, rund 425 Endpunktdateien) antworten
  in der Maskendelegation 422 "Datenabruf vom Fach-Endpunkt abgelehnt": die Delegation reicht nur `Authorization` weiter,
  und `app.main` hat die Mandantenbindung von `main:app` nicht. `server.py` ueberschreibt deshalb beide `get_tenant_id`.
- **Aktionen mit `auditReasonRequired` laufen dreistufig:** Bestaetigen -> Vorschau (Trockenlauf, 200 ohne Wirkung) ->
  Begruendung, Knopf "Bestaetigen & Ausfuehren". Erst der zweite POST wirkt; das Begruendungsfeld per
  `getByRole('textbox')` fuellen (kein `type`-Attribut).
- **Port 8010 gehoert Docker** (com.docker.backend), daher 8019/3011.
- **Git Bash schreibt ein Argument `/verkauf/...` in `C:/Program Files/Git/verkauf/...` um.** Pfade ohne fuehrenden `/`
  angeben; der Treiber repariert die umgeschriebene Form zusaetzlich.
- **Erster Aufruf einer Route:** Vite uebersetzt sie erst dann - "Wird geladen..." bis zu 30 s. Der Treiber wartet darauf.
- **Rollennamen:** Verkauf ist `SALES_BEARBEITEN` (nicht `VERKAUF_BEARBEITEN`); Margenrecht `MARGE_LESEN`
  (`app/auth/bereich_roles.py`). Eine unbekannte Rolle hat einfach keine Rechte - das sieht aus wie ein gelungener Test.
- **`agrar_saatgut.artikelnummer` ist systemweit eindeutig**, nicht je Mandant; der Seed setzt den Mandanten in die
  Artikelnummer (`HY-<MANDANT>`). Weitere Mandanten: `ABNAHME_MANDANT=abnahme-2` fuer Seed, Server und Browser.
- **Freigabe braucht `idempotency_key`** im Rumpf; `-d '{}'` gibt 422.
- **Portalmasken (`portal/...`) brauchen ein Kundenkonto der Anmeldung `abnahme`:** sonst antwortet das Portal 400
  "Kundenkonto im Kopf angeben" bzw. 403. Einmalig auf valeo_probe `INSERT INTO domain_portal.kundenzugaenge (id,
  tenant_id, subject, customer_id, rolle, angelegt_von) VALUES (gen_random_uuid(), 'abnahme', 'abnahme', '<kunde>',
  'inhaber', 'abnahme')` (Zugaenge lassen sich nicht loeschen, nur widerrufen). Danach zeigt `browser.mjs` die
  Portalsicht dieses Kunden; die internen Masken laufen weiter als `admin`.
- **Zeilenaktionen pruefen, nicht nur ansehen:** ein 201 im Netz heisst nicht, dass die Maske Erfolg meldet. Toast und
  Neuladen der Tabelle nach der Aktion im Bild nachsehen (Kundenakte meldete bis 27.12.2026 trotz 201 "fehlgeschlagen").
- **Server laedt Code nicht nach.** Nach Code- oder Branchwechsel neu starten; Vite laedt Frontend-Aenderungen selbst.
- **Gebuchte Belege sind unveraenderbar** (Trigger). Daten des Abnahme-Mandanten bleiben auf dem Pruefstand liegen; fuer
  einen sauberen Stand einen neuen Mandanten nehmen, nie Trigger abschalten.
- **Port 3011 belegt?** Anderen Port nehmen und `ABNAHME_UI=http://127.0.0.1:<port>` fuer `browser.mjs` setzen.
- Rueckfragen vor dem Ausfuehren sind `role="alertdialog"`, Eingabedialoge `role="dialog"` - eigene Skripte brauchen beide.

## Fehlerbilder

| Symptom | Ursache / Abhilfe |
|---|---|
| `Abnahme-Server laeuft nur gegen valeo_probe ...` | `DATABASE_URL` zeigt auf eine andere DB - gewollt. |
| `X-Tenant-ID header is required` | Nicht ueber `server.py` gestartet (dort faellt die Middleware auf den Abnahme-Mandanten zurueck). |
| Register im Browser 401 | `MASK_ACTION_BASE_URL` fehlt beim Serverstart. |
| `Port 3011 is already in use` | Alte Vite-Instanz - siehe Beenden. |
| `UniqueViolation agrar_saatgut_artikelnummer_key` | Altstand des Seeds; aktuelle `seed.py` nehmen. |
| `403 POST /api/v1/recent-documents/touch` (auch als admin) | Zuletzt-geoeffnet-Liste nimmt die ersetzte Anmeldung nicht an; fuer die Abnahme ohne Belang. |
| Neue Felder fehlen in der API | Arbeitsbaum steht nicht auf dem erwarteten Stand (`git fetch`, Branch pruefen), Server neu starten. |
