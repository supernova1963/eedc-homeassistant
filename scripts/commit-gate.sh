#!/bin/bash
# =============================================================================
# commit-gate.sh — Gate je Commit: ruff + Wächter-Weg oder Commit-Satz
# (Test-Index Stufe 3, Teil E, 1.12.2026; Wächter-Weg D2, Entscheid Gernot 4.12.2026)
#
# Verwendung:  ./scripts/commit-gate.sh
#   1. ruff check backend (Lint-Gate wie CI)
#   2. Weg (scripts/commit_gate_weg.py, Regel dort im Kopf), eine Zeile «welcher Weg, warum»:
#      - Wächter-Weg: kein Backend-Produktcode und keine Test-Infrastruktur geändert (nur Frontend, Doku, Skripte, einzelne
#        test_*.py) — die geänderten/neuen test_*.py und die Wächter-Liste;
#      - sonst der ganze Commit-Satz: pytest mit EEDC_COMMIT_SATZ=1 -n 6 --dist worksteal: alle Tests außer der Nacht-Liste
#        (eedc/backend/tests/nacht_tests.txt, erzeugt von scripts/commit_satz.py: jeder Test über der Dauer-Schwelle und die
#        Funktionen einer geteilten Welt, außer Wächter-Liste und Gegenproben — Projekt-Hygiene Stufe 1, 20.12.2026); immer dabei: geänderte/neue Testdateien
#        gegen HEAD, die Testdateien, die eine geänderte Hilfsdatei direkt einbinden (je Hilfsdatei eine Zeile), und die
#        Wächter-Liste (Regel und Ausgabe: eedc/backend/tests/commit_satz_auswahl.py). Eine Zeile «Nacht-Liste: …» nennt das
#        Alter der Liste und ihrer Messung und die Zahl der laufenden Tests ohne Messung. Ziel: höchstens 5 min Wand.
#   Die volle Suite fährt der Nachtlauf (scripts/suite-nachtlauf.sh), CI und der Release (smoke.sh).
#   Derselbe Befehl gilt für die Bau-Sitzung vor der Übergabe (dieselbe Auswahl wie der Master; ihre geänderten Testdateien
#   laufen darin ganz). Eigenes Log mit EEDC_COMMIT_GATE_LOG, sonst überschreibt sie das Log des Masters; die Sperre hält
#   zwei Läufe auseinander (Exit 6: später erneut).
#
# Schalter:
#   EEDC_AUSWAHL=0          ganzer Commit-Satz, auch ohne Backend-Änderung
#   EEDC_AUSWAHL_TROCKEN=1  nur ansagen, welcher Weg liefe (kein ruff, kein pytest, keine Sperre)
#
# Ausgabe gekürzt; Log in ~/.cache/eedc/commit-gate.log (umlenkbar mit EEDC_COMMIT_GATE_LOG). Letzte Zeile:
#   «Wächter-Weg: N passed in … — <Grund> (Wand s)» bzw.
#   «Commit-Satz: N passed in … — <Grund> · M Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: Gegenproben G · Matrix M · Übergang U (Wand s)»
#   Der Wochen-Lauf (eedc/backend/tests/gegenproben_auswahl.py) läuft nur in geänderten/neuen Testdateien.
# Exit-Codes: 0 grün · 1 ruff rot · 3 pytest rot oder Summenzeile nicht «N passed» allein · 5 Weg nicht bestimmbar ·
#             6 eine Suite läuft schon (Sperre).
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
EEDC_DIR="$REPO_DIR/eedc"
VENV="$EEDC_DIR/backend/venv"
LOG="${EEDC_COMMIT_GATE_LOG:-$HOME/.cache/eedc/commit-gate.log}"
SPERRE="${EEDC_SUITE_SPERRE:-$HOME/.cache/eedc/suite.lock}"
mkdir -p "$(dirname "$LOG")" "$(dirname "$SPERRE")"
LISTE=$(mktemp "${TMPDIR:-/tmp}/eedc-waechter-weg.XXXXXX")
WEG_AUS=$(mktemp "${TMPDIR:-/tmp}/eedc-weg.XXXXXX")
trap 'rm -f "$LISTE" "$WEG_AUS"' EXIT

weg_bestimmen() {
    if ! (cd "$EEDC_DIR" && "$VENV/bin/python" "$SCRIPT_DIR/commit_gate_weg.py" entscheiden --liste "$LISTE") > "$WEG_AUS"; then
        echo "Commit-Gate: Weg nicht bestimmbar (scripts/commit_gate_weg.py)."
        exit 5
    fi
    WEG=$(sed -n 1p "$WEG_AUS")
    GRUND=$(sed -n 2p "$WEG_AUS")
}

if [ "${EEDC_AUSWAHL_TROCKEN:-0}" = "1" ]; then
    weg_bestimmen
    if [ "$WEG" = "waechter" ]; then echo "Wächter-Weg: $GRUND"; else echo "Ganzer Commit-Satz: $GRUND"; fi
    sed -n '3,$p' "$WEG_AUS"
    exit 0
fi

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

weg_bestimmen
find . -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
START=$(date +%s)
# --dist worksteal: wenige lange Welt-Tests (bis 250 s) machen die Lastverteilung «load» ungleich — gemessen 1.12.2026
# 45,3 min mit «load», 30,9 min mit «worksteal» bei gleichem Satz.
# Gedächtnis der Welt-Vorgeschichte (backend/tests/welt_gedaechtnis.py) an — ausdrücklich, auch wenn die Vorgabe schon «an» ist.
if [ "$WEG" = "waechter" ]; then
    echo "[2/2] Wächter-Weg — $GRUND (-n 6) — Log $LOG"
    sed -n '3,$p' "$WEG_AUS"
    EEDC_WELT_GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-an}" EEDC_WAECHTER_WEG_LISTE="$LISTE" PYTEST_PLUGINS=commit_gate_weg \
        PYTHONPATH="$SCRIPT_DIR${PYTHONPATH:+:$PYTHONPATH}" \
        "$VENV/bin/python" -m pytest -q --no-header -n 6 --dist worksteal -p no:cacheprovider backend/tests > "$LOG" 2>&1
else
    echo "[2/2] Ganzer Commit-Satz — $GRUND (EEDC_COMMIT_SATZ=1, -n 6) — Log $LOG"
    EEDC_WELT_GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-an}" EEDC_COMMIT_SATZ=1 \
        "$VENV/bin/python" -m pytest -q --no-header -n 6 --dist worksteal -p no:cacheprovider > "$LOG" 2>&1
fi
RC=$?
WAND=$(( $(date +%s) - START ))
grep -E '^(Hilfsdatei geändert|Test-Infrastruktur geändert): ' "$LOG" || true
# Zeile «Nacht-Liste» mit dem Alter in Tagen (aus dem Kopf der Liste); das Plugin liest die Uhr nicht
# (Wächter test_konformitaet_echte_uhr_in_tests), deshalb rechnet das Gate das Alter.
tage_seit() {
    local t
    t=$(date -d "${1:0:10}" +%s 2>/dev/null) || { echo "?"; return; }
    echo $(( ($(date -d "$(date +%F)" +%s) - t) / 86400 ))
}
NACHT_LISTE="$EEDC_DIR/backend/tests/nacht_tests.txt"
ERZEUGT=$(sed -n 's/^# Erzeugt: //p' "$NACHT_LISTE" | head -1)
GEMESSEN=$(sed -n 's/^# Gemessen: //p' "$NACHT_LISTE" | head -1)
grep -m1 '^Nacht-Liste: ' "$LOG" | sed "s/\$/ · Alter: Liste $(tage_seit "$ERZEUGT") Tage, Messung $(tage_seit "$GEMESSEN") Tage/" || true
grep -v '^\s*$' "$LOG" | grep -v '^Nacht-Liste: ' | tail -4
SUMME=$(grep -v '^\s*$' "$LOG" | tail -1 | sed 's/^=* *//; s/ *=*$//')
if [ "$WEG" = "waechter" ]; then
    echo "Wächter-Weg: $SUMME — $GRUND (Wand ${WAND} s)"
else
    AUSGELASSEN=$(grep -o 'Commit-Satz: [0-9]* Nacht-Tests ausgelassen' "$LOG" | tail -1 | grep -o '[0-9]*' | head -1)
    WOCHE=$(grep -o 'Wochen-Lauf: Gegenproben [0-9]* · Matrix [0-9]* · Übergang [0-9]*' "$LOG" | tail -1 | sed 's/^Wochen-Lauf: //')
    echo "Commit-Satz: $SUMME — $GRUND · ${AUSGELASSEN:-?} Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: ${WOCHE:-0} (Wand ${WAND} s)"
fi
if [ $RC -ne 0 ]; then
    exit 3
fi
if ! echo "$SUMME" | grep -Eq '^[0-9]+ passed in [0-9.]+s( \([0-9:]+\))?$'; then
    echo "Commit-Gate: Summenzeile ist nicht «N passed» allein."
    exit 3
fi
exit 0
