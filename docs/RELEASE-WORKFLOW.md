# Release-Workflow

## Übersicht

```
eedc-homeassistant (Source of Truth)
├── eedc/backend/          ─── release.sh ───→  eedc (Standalone-Spiegel)
├── eedc/frontend/         ─── release.sh ───→  eedc (Standalone-Spiegel)
├── website/
├── docs/
└── CHANGELOG.md

eedc-community (unabhängig)
```

**Eine Regel:** Alle Änderungen in `eedc-homeassistant` machen. Nie direkt in `eedc`.

## Alltag: Code ändern

1. Änderung in `eedc-homeassistant` machen (backend, frontend, docs, HA-Config)
2. Committen
3. Wenn die Änderung beim User ankommen soll → Release erstellen (siehe unten)

## Release erstellen

### Schritt 0 (Pflicht seit 2026-09-09): den Kandidaten im HAOS-Test-Lab durchklicken

**Bevor `release.sh` läuft.** Das Lab (`192.168.50.20`) baut das Add-on lokal und lässt es von
einem echten Supervisor einlesen — das fängt Fehler, die im Repo unsichtbar sind, weil weder
`pytest` noch ein `check:*`-Skript einen Supervisor hat. Ablauf, Gate und Prüfpunkte stehen in
[DEVELOPMENT.md → Home Assistant Add-on Test, Weg B](DEVELOPMENT.md#b-release-kandidat-prüfen-bevor-er-veröffentlicht-wird-haos-test-lab).

⛔ **Das Gate in einem Satz:** In der Lab-Kopie der `config.yaml` muss die `image:`-Zeile fehlen —
sonst zieht der Supervisor das bereits veröffentlichte Image, und man klickt das alte Release durch.

### Danach: ein Befehl macht alles

```bash
cd /home/gernot/claude/eedc-homeassistant
./scripts/release.sh 3.2.0
```

Das Script:

1. Prüft ob beide Repos clean sind und auf `main` — **clean heißt inklusive untracked
   Dateien**. Eine neue, noch nie hinzugefügte Datei (Scratch-Skript, Notiz, Datei einer
   Parallel-Session) bricht das Release ab und wird namentlich genannt; gitignorierte
   Arbeitsstände (`venv/`, `node_modules/`, `docs/drafts/`, `data/*.db`) nicht.
2. Bumpt Version in allen 5 Dateien (`config.py`, `version.ts`, `config.yaml`, `run.sh`, `Dockerfile`)
3. Kopiert CHANGELOG nach `eedc/`
4. Committed + taggt + pusht `eedc-homeassistant`
5. Synchronisiert `backend/` + `frontend/` + shared Files nach `eedc`-Standalone
6. Committed + taggt + pusht `eedc`

Ergebnis: Beide Repos auf gleicher Version, getaggt, gepusht.

> **Die Commits kehren benannte Pfade ein, kein `git add -A`.** Die Listen stehen als
> `RELEASE_PFADE` (Schritt 4) und `MIRROR_PFADE` (Schritt 6) in `scripts/release.sh`, jeweils mit
> der Erhebung, welcher Schritt sie schreibt. Damit eine unvollständige Liste nicht still eine
> Datei aus dem Release fallen lässt, prüft das Script nach dem Stagen, dass **nichts** offen
> geblieben ist, und bricht sonst ab. Wer eine neue Schreibstelle ins Script baut, trägt sie in
> die Liste ein — der Abbruch sagt genau, welche Datei fehlt.

## Externe PRs

Wenn jemand einen PR gegen `eedc-homeassistant` stellt:

- PR reviewen
- Wenn er Code im `eedc/`-Verzeichnis ändert: Änderung selbst in `eedc-homeassistant` übernehmen
- PR mit Danke-Kommentar schließen
- Beim nächsten Release wird `eedc` automatisch synchronisiert

Wenn jemand einen PR gegen `eedc` stellt:

- Änderung in `eedc-homeassistant/eedc/` übernehmen (nicht direkt mergen!)
- PR schließen mit Hinweis dass `eedc` ein Spiegel ist

## Was wo geändert werden darf

| Bereich | Wo ändern |
| --- | --- |
| Backend-Code (`backend/`) | `eedc-homeassistant/eedc/backend/` |
| Frontend-Code (`frontend/`) | `eedc-homeassistant/eedc/frontend/` |
| HA-Config (`config.yaml`, `run.sh`, `Dockerfile`) | `eedc-homeassistant/eedc/` |
| CHANGELOG | `eedc-homeassistant/CHANGELOG.md` (Root) |
| Dokumentation | `eedc-homeassistant/docs/` |
| Website | `eedc-homeassistant/website/` |
| Standalone-Dockerfile | `eedc/Dockerfile` (einzige Ausnahme, lebt nur dort) |

## Dokumentation → Website synchronisieren

Die Website-Seiten in `website/src/content/docs/` sind **keine automatisch generierten Kopien** von `docs/` — sie müssen manuell aktuell gehalten werden. Jede Datei hat einen Astro-Frontmatter-Header (4 Zeilen), danach folgt der Inhalt aus `docs/`.

Beim Ändern einer Doku-Datei immer auch die korrespondierende Website-Datei aktualisieren:

| `docs/` | `website/src/content/docs/` |
| --- | --- |
| `BENUTZERHANDBUCH.md` | `benutzerhandbuch.md` |
| `HANDBUCH_INSTALLATION.md` | `handbuch-installation.md` |
| `HANDBUCH_BEDIENUNG.md` | `handbuch-bedienung.md` |
| `HANDBUCH_EINSTELLUNGEN.md` | `handbuch-einstellungen.md` |
| `HANDBUCH_INFOTHEK.md` | `handbuch-infothek.md` |
| `GLOSSAR.md` | `glossar.md` |
| `ARCHITEKTUR.md` | `architektur.md` |
| `BERECHNUNGEN.md` | `berechnungen.md` |
| `DEVELOPMENT.md` | `entwicklung.md` |
| `SETUP_DEVMACHINE.md` | `setup-devmachine.md` |

Neue Seiten auch in `website/astro.config.mjs` in die Sidebar eintragen.

## Verboten

- Direkt im `eedc`-Repo Code ändern
- `git subtree pull/push` (wird nicht mehr verwendet)
- `git pull --rebase` in eedc-homeassistant
- CHANGELOG in `eedc/CHANGELOG.md` direkt editieren
