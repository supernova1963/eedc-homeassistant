#!/bin/bash
# =============================================================================
# suite-nachtlauf.sh — volle Backend-Suite an einem Schnappschuss von HEAD, schreibt den Eintrag ins Beleg-Buch
# (Test-Index Stufe 2, Teil D1; umgebaut Stufe 3, Teil E, 1.12.2026; Beleg-Buch Projekt-Hygiene Stufe 2, 20.12.2026)
#
# Verwendung:  ./scripts/suite-nachtlauf.sh
#   1. Sperre: läuft schon eine Suite (Sperrdatei ~/.cache/eedc/suite.lock, auch vom Commit-Gate genommen, oder ein pytest
#      mit -n im Prozessbaum), startet nichts (Exit 6).
#   2. Schnappschuss: `git archive HEAD` in ein Verzeichnis unter ~/.cache/eedc/nachtlauf/ (venv des Arbeitsbaums verlinkt) —
#      eine nächtliche Bau-Sitzung im Arbeitsbaum verhindert den Lauf nicht, und der Eintrag spricht für den Inhalt von HEAD.
#   3. `SMOKE_VOLL=1 scripts/smoke.sh` im Schnappschuss (venv, App-Boot, Prod-Parität, volle Suite, Eintrag «voll» mit
#      wer = nacht). Gedächtnis der
#      Welt-Vorgeschichte: «an», sonntags «pruefen» (rechnet jede Vorgeschichte und vergleicht sie mit der Ablage — teurer als
#      ohne Gedächtnis, deshalb einmal je Woche); vorgebbar mit EEDC_WELT_GEDAECHTNIS.
#   4. Ergebnis zusätzlich in ~/.cache/eedc/nachtlauf/letzter.txt: Datum, HEAD, Summenzeile, Gegenproben, bei Rot die roten nodeids.
#   Wochen-Lauf (Gegenproben, N9-Matrix-Zellen, Übergang; eedc/backend/tests/gegenproben_auswahl.py; Entscheid Gernot 2.12.2026): Mo–Sa ohne;
#   sonntags mit — außer der Workflow «Tests» lief in den letzten 7 Tagen bei einem Release (Ereignis push) auf GitHub grün
#   (`gh run list`); ist gh nicht erreichbar oder das Ergebnis unklar, laufen sie. Vorgebbar mit EEDC_GEGENPROBEN=0|1.
#   Log: ~/.cache/eedc/nachtlauf/<Datum>_<Uhrzeit>.log (Verzeichnis umlenkbar mit EEDC_NACHTLAUF_LOGS); Buch wie smoke.sh
#   (~/.cache/eedc/beleg-buch.jsonl bzw. EEDC_BELEG_BUCH; scripts/beleg_buch.py). Der Schnappschuss wird danach gelöscht.
#   Dauern je Test (Projekt-Hygiene Stufe 1, 20.12.2026): die volle Suite legt ihre JUnit ab unter
#   ~/.cache/eedc/nachtlauf/dauern/<Datum>_<Uhrzeit>_<Gedächtnis>.xml (EEDC_DAUERN_ABLAGE; die 14 jüngsten bleiben) — außerhalb des
#   Repos; daraus erzeugt der Master von Hand die Nacht-Liste des Commit-Satzes (scripts/commit_satz.py erzeugen). Der Lauf
#   schreibt keine Repo-Datei.
#
# Eingehängt wird er vom Master (crontab des Benutzers), nicht von diesem Skript.
#
# Exit-Codes: die von smoke.sh; 6 — eine Suite läuft schon; 7 — Schnappschuss gescheitert.
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
LOGS="${EEDC_NACHTLAUF_LOGS:-$HOME/.cache/eedc/nachtlauf}"
SPERRE="${EEDC_SUITE_SPERRE:-$HOME/.cache/eedc/suite.lock}"
mkdir -p "$LOGS" "$(dirname "$SPERRE")"
STEMPEL=$(date '+%F_%H%M')
LOG="$LOGS/$STEMPEL.log"
DAUERN="${EEDC_DAUERN_ABLAGE:-$LOGS/dauern}"
LETZTER="$LOGS/letzter.txt"
HEAD_ID=$(git -C "$REPO_DIR" rev-parse HEAD)
HEAD_KURZ=$(git -C "$REPO_DIR" rev-parse --short HEAD)

# Gegenproben: Mo–Sa ohne; sonntags mit, außer GitHub hat den Workflow «Tests» bei einem Release in den letzten 7 Tagen grün gefahren.
gegenproben_entscheiden() {
    if [ -n "${EEDC_GEGENPROBEN:-}" ]; then
        GEGENPROBEN="$EEDC_GEGENPROBEN"; GP_GRUND="vorgegeben (EEDC_GEGENPROBEN=$EEDC_GEGENPROBEN)"; return
    fi
    if [ "$(date +%u)" != 7 ]; then
        GEGENPROBEN=0; GP_GRUND="Mo–Sa ohne Gegenproben"; return
    fi
    local zuletzt t alter
    zuletzt=$(cd "$REPO_DIR" && timeout 60 gh run list --workflow Tests --event push --status success --limit 1 \
        --json createdAt --jq '.[0].createdAt' 2>/dev/null)
    t=$(date -d "$zuletzt" +%s 2>/dev/null)
    if [ -z "$zuletzt" ] || [ -z "$t" ]; then
        GEGENPROBEN=1; GP_GRUND="sonntags; GitHub nicht lesbar — Gegenproben laufen"; return
    fi
    alter=$(( ( $(date +%s) - t ) / 86400 ))
    if [ "$alter" -lt 7 ]; then
        GEGENPROBEN=0; GP_GRUND="sonntags, aber GitHub «Tests» grün bei Release am $zuletzt (vor $alter Tagen)"
    else
        GEGENPROBEN=1; GP_GRUND="sonntags; letzter grüner GitHub-Lauf bei Release am $zuletzt (vor $alter Tagen)"
    fi
}
gegenproben_entscheiden

letzter() {   # $1 Summenzeile/Grund, $2 Datei mit roten nodeids (optional)
    {
        echo "Datum: $(date '+%F %T')"
        echo "HEAD: $HEAD_KURZ ($HEAD_ID)"
        echo "Summenzeile: $1"
        echo "Gegenproben: $([ "$GEGENPROBEN" = 1 ] && echo mit || echo ohne) — $GP_GRUND"
        WOCHE=$(grep -h '^Wochen-Lauf: ' "${PYTEST_LOG:-/dev/null}" 2>/dev/null | tail -1)
        [ -n "$WOCHE" ] && echo "$WOCHE"
        echo "Log: $LOG"
        if [ -n "${2:-}" ] && [ -s "$2" ]; then
            echo "Rot:"
            sed 's/^/  /' "$2"
        fi
    } > "$LETZTER"
}

exec 9>"$SPERRE"
if ! flock -n 9 || pgrep -u "$(id -u)" -f -- "pytest.* -n [0-9]" >/dev/null; then
    echo "Nachtlauf $(date '+%F %T') — HEAD $HEAD_KURZ: eine Suite läuft schon — kein Lauf." > "$LOG"
    letzter "kein Lauf — eine Suite lief schon"
    echo "Nachtlauf: Exit 6 — Log $LOG"
    exit 6
fi

PYTEST_LOG=/tmp/eedc-smoke-pytest.log      # schreibt smoke.sh; alter Stand weg, damit letzter.txt nur diesen Lauf liest
rm -f "$PYTEST_LOG"
SNAP=$(mktemp -d "$LOGS/snap.XXXXXX")
trap 'rm -rf "$SNAP"' EXIT
(
    echo "Nachtlauf $(date '+%F %T') — HEAD $HEAD_KURZ, Schnappschuss $SNAP"
    if ! git -C "$REPO_DIR" archive HEAD | tar -x -C "$SNAP"; then
        echo "Schnappschuss gescheitert."
        exit 7
    fi
    ln -s "$REPO_DIR/eedc/backend/venv" "$SNAP/eedc/backend/venv"
    # beleg_buch.py zählt die Dateien über `git ls-files` — der Schnappschuss bekommt einen Index (ohne Commit); sein Stand
    # ist der Inhalt von HEAD (der verlinkte venv-Ordner zählt nicht).
    git -C "$SNAP" init -q && git -C "$SNAP" add -A -- . ':!eedc/backend/venv'
    GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-$([ "$(date +%u)" = 7 ] && echo pruefen || echo an)}"
    echo "Gedächtnis der Welt-Vorgeschichte: $GEDAECHTNIS"
    echo "Gegenproben: $([ "$GEGENPROBEN" = 1 ] && echo mit || echo ohne) — $GP_GRUND"
    # -n 8 nachts (Parallel-Messung Phase B, 2.12.2026: Durchsatz 3,85 statt 2,84 Einzelprozesse; tagsüber bleibt -n 6).
    SMOKE_N="${SMOKE_N:-8}" EEDC_GEGENPROBEN="$GEGENPROBEN" EEDC_WELT_GEDAECHTNIS="$GEDAECHTNIS" EEDC_SUITE_HEAD="$HEAD_ID" \
        EEDC_BELEG_WER="${EEDC_BELEG_WER:-nacht}" \
        SMOKE_JUNIT="$DAUERN/${STEMPEL}_${GEDAECHTNIS}.xml" SMOKE_VOLL=1 "$SNAP/scripts/smoke.sh"
    rc=$?
    # Dauern: die 14 jüngsten Messungen bleiben.
    ls -1t "$DAUERN"/*.xml 2>/dev/null | tail -n +15 | xargs -r rm -f
    echo "Dauern je Test: $DAUERN/${STEMPEL}_${GEDAECHTNIS}.xml"
    echo "Ende $(date '+%F %T') — Exit $rc"
    exit $rc
) > "$LOG" 2>&1
rc=$?

ROT=$(mktemp)
if [ $rc -eq 7 ]; then
    letzter "kein Lauf — Schnappschuss gescheitert"
else
    SUMME=$(grep -v '^\s*$' "$PYTEST_LOG" 2>/dev/null | tail -1 | sed 's/^=* *//; s/ *=*$//')
    grep -E '^(FAILED|ERROR) ' "$PYTEST_LOG" 2>/dev/null | sed 's/ - .*//' > "$ROT"
    letzter "${SUMME:-keine (Exit $rc vor pytest)} — Exit $rc" "$ROT"
fi
rm -f "$ROT"
echo "Nachtlauf: Exit $rc — Log $LOG — $LETZTER"
exit $rc
