#!/bin/bash
# =============================================================================
# suite-nachtlauf.sh — volle Backend-Suite an einem Schnappschuss von HEAD, schreibt den Suite-Beleg
# (Test-Index Stufe 2, Teil D1; umgebaut Stufe 3, Teil E, 1.12.2026)
#
# Verwendung:  ./scripts/suite-nachtlauf.sh
#   1. Sperre: läuft schon eine Suite (Sperrdatei ~/.cache/eedc/suite.lock, auch vom Commit-Gate genommen, oder ein pytest
#      mit -n im Prozessbaum), startet nichts (Exit 6).
#   2. Schnappschuss: `git archive HEAD` in ein Verzeichnis unter ~/.cache/eedc/nachtlauf/ (venv des Arbeitsbaums verlinkt) —
#      eine nächtliche Bau-Sitzung im Arbeitsbaum verhindert den Lauf nicht, und der Beleg spricht für HEAD.
#   3. `SMOKE_VOLL=1 scripts/smoke.sh` im Schnappschuss (venv, App-Boot, Prod-Parität, volle Suite, Beleg). Gedächtnis der
#      Welt-Vorgeschichte: «an», sonntags «pruefen» (rechnet jede Vorgeschichte und vergleicht sie mit der Ablage — teurer als
#      ohne Gedächtnis, deshalb einmal je Woche); vorgebbar mit EEDC_WELT_GEDAECHTNIS.
#   4. Ergebnis zusätzlich in ~/.cache/eedc/nachtlauf/letzter.txt: Datum, HEAD, Summenzeile, bei Rot die roten nodeids.
#   Log: ~/.cache/eedc/nachtlauf/<Datum>_<Uhrzeit>.log (Verzeichnis umlenkbar mit EEDC_NACHTLAUF_LOGS); Beleg wie smoke.sh
#   (~/.cache/eedc/suite-beleg.json bzw. EEDC_SUITE_BELEG). Der Schnappschuss wird danach gelöscht.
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
LOG="$LOGS/$(date '+%F_%H%M').log"
LETZTER="$LOGS/letzter.txt"
HEAD_ID=$(git -C "$REPO_DIR" rev-parse HEAD)
HEAD_KURZ=$(git -C "$REPO_DIR" rev-parse --short HEAD)

letzter() {   # $1 Summenzeile/Grund, $2 Datei mit roten nodeids (optional)
    {
        echo "Datum: $(date '+%F %T')"
        echo "HEAD: $HEAD_KURZ ($HEAD_ID)"
        echo "Summenzeile: $1"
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
    # suite_beleg.py zählt die Dateien über `git ls-files` — der Schnappschuss bekommt einen Index (ohne Commit).
    git -C "$SNAP" init -q && git -C "$SNAP" add -A -- . ':!eedc/backend/venv'
    GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-$([ "$(date +%u)" = 7 ] && echo pruefen || echo an)}"
    echo "Gedächtnis der Welt-Vorgeschichte: $GEDAECHTNIS"
    EEDC_WELT_GEDAECHTNIS="$GEDAECHTNIS" EEDC_SUITE_HEAD="$HEAD_ID" SMOKE_VOLL=1 "$SNAP/scripts/smoke.sh"
    rc=$?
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
