#!/bin/bash
# =============================================================================
# commit-gate.sh — Gate je Commit: ruff + Commit-Satz (Test-Index Stufe 3, Teil E, 1.12.2026)
#
# Verwendung:  ./scripts/commit-gate.sh
#   1. ruff check backend (Lint-Gate wie CI)
#   2. pytest mit EEDC_COMMIT_SATZ=1 -n 6 --dist worksteal: alle Tests außer der Nacht-Liste (eedc/backend/tests/nacht_tests.txt, erzeugt von
#      scripts/commit_satz.py); immer dabei: geänderte/neue Testdateien gegen HEAD, die Testdateien, die eine geänderte
#      Hilfsdatei direkt einbinden (je Hilfsdatei eine Zeile), und die Wächter-Liste
#      (Regel und Ausgabe: eedc/backend/tests/commit_satz_auswahl.py). Ziel: höchstens 30 min.
#   Die volle Suite fährt der Nachtlauf (scripts/suite-nachtlauf.sh), CI und der Release (smoke.sh).
#
# Ausgabe gekürzt; Log in ~/.cache/eedc/commit-gate.log (umlenkbar mit EEDC_COMMIT_GATE_LOG). Letzte Zeile:
#   «Commit-Satz: N passed in … — M Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: Gegenproben G · Matrix M · Übergang U»
#   Der Wochen-Lauf (eedc/backend/tests/gegenproben_auswahl.py) läuft nur in geänderten/neuen Testdateien.
# Exit-Codes: 0 grün · 1 ruff rot · 3 pytest rot oder Summenzeile nicht «N passed» allein · 6 eine Suite läuft schon (Sperre).
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
EEDC_DIR="$REPO_DIR/eedc"
VENV="$EEDC_DIR/backend/venv"
LOG="${EEDC_COMMIT_GATE_LOG:-$HOME/.cache/eedc/commit-gate.log}"
SPERRE="${EEDC_SUITE_SPERRE:-$HOME/.cache/eedc/suite.lock}"
mkdir -p "$(dirname "$LOG")" "$(dirname "$SPERRE")"

# Eine Suite zur Zeit (Nachtlauf, Commit-Gate): 8-Kern-Box, -n 6.
exec 9>"$SPERRE"
if ! flock -n 9; then
    echo "Commit-Gate: eine Suite läuft schon (Sperre $SPERRE) — später erneut."
    exit 6
fi

cd "$EEDC_DIR" || exit 1
echo "[1/2] ruff check backend"
if ! "$VENV/bin/ruff" check backend; then
    echo "Commit-Gate: ruff rot."
    exit 1
fi

echo "[2/2] Commit-Satz (EEDC_COMMIT_SATZ=1, -n 6) — Log $LOG"
find . -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
START=$(date +%s)
# --dist worksteal: wenige lange Welt-Tests (bis 250 s) machen die Lastverteilung «load» ungleich — gemessen 1.12.2026
# 45,3 min mit «load», 30,9 min mit «worksteal» bei gleichem Satz.
# Gedächtnis der Welt-Vorgeschichte (backend/tests/welt_gedaechtnis.py) an — ausdrücklich, auch wenn die Vorgabe schon «an» ist.
EEDC_WELT_GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-an}" EEDC_COMMIT_SATZ=1 \
    "$VENV/bin/python" -m pytest -q --no-header -n 6 --dist worksteal -p no:cacheprovider > "$LOG" 2>&1
RC=$?
WAND=$(( $(date +%s) - START ))
grep -E '^(Hilfsdatei geändert|Test-Infrastruktur geändert): ' "$LOG" || true
grep -v '^\s*$' "$LOG" | tail -4
SUMME=$(grep -v '^\s*$' "$LOG" | tail -1 | sed 's/^=* *//; s/ *=*$//')
AUSGELASSEN=$(grep -o 'Commit-Satz: [0-9]* Nacht-Tests ausgelassen' "$LOG" | tail -1 | grep -o '[0-9]*' | head -1)
WOCHE=$(grep -o 'Wochen-Lauf: Gegenproben [0-9]* · Matrix [0-9]* · Übergang [0-9]*' "$LOG" | tail -1 | sed 's/^Wochen-Lauf: //')
echo "Commit-Satz: $SUMME — ${AUSGELASSEN:-?} Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: ${WOCHE:-0} (Wand ${WAND} s)"
if [ $RC -ne 0 ]; then
    exit 3
fi
if ! echo "$SUMME" | grep -Eq '^[0-9]+ passed in [0-9.]+s( \([0-9:]+\))?$'; then
    echo "Commit-Gate: Summenzeile ist nicht «N passed» allein."
    exit 3
fi
exit 0
