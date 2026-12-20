#!/bin/bash
# =============================================================================
# commit-gate.sh — Gate je Commit: ruff + Backend-Weg (Beleg-Buch, Wächter-Weg oder Commit-Satz) + Frontend- und Doku-Schritt
# (Test-Index Stufe 3, Teil E, 1.12.2026; Wächter-Weg D2, Entscheid Gernot 4.12.2026; Beleg-Buch Projekt-Hygiene Stufe 2,
# 20.12.2026)
#
# Verwendung:  ./scripts/commit-gate.sh
#   1. ruff check backend (Lint-Gate wie CI)
#   2. Backend. Zuerst das Beleg-Buch (scripts/beleg_buch.py, Regel dort im Kopf; nur Einträge von heute), eine Zeile «Buch: Fall …»:
#      Fall 1 — der Stand (Inhalt jeder Datei, nicht HEAD) ist gleich einem grünen Eintrag gleicher oder größerer Art ⇒ kein
#               pytest, Zeile «belegt: wer, wann, Summenzeile»;
#      Fall 2 — Produkt und Test-Infrastruktur gleich einem grünen Eintrag Commit-Satz oder volle Suite ⇒ nur die seit dem
#               Eintrag geänderten/neuen Testdateien und die Wächter-Liste, dazu die Leser jedes Bereichs außerhalb des
#               Backends, der seit dem Eintrag anders ist;
#      Fall 3 — sonst der Weg gegen HEAD (scripts/commit_gate_weg.py, Regel dort im Kopf), eine Zeile «welcher Weg, warum»:
#      - Wächter-Weg: kein Backend-Produktcode und keine Test-Infrastruktur geändert (nur Frontend, Doku, Skripte, einzelne
#        test_*.py) — die geänderten/neuen test_*.py und die Wächter-Liste, dazu die Leser jedes berührten Bereichs außerhalb
#        des Backends (Frontend, Hilfe, Doku, Skripte, Sonstiges: die Test-Funktionen, deren Quelltext ihn nennt —
#        scripts/leser_bereiche.py, zur Laufzeit gerechnet); die Zeile des Wegs bzw. Falls nennt Zahl und Bereich;
#      - sonst der ganze Commit-Satz: pytest mit EEDC_COMMIT_SATZ=1 -n 6 --dist worksteal: alle Tests außer der Nacht-Liste
#        (eedc/backend/tests/nacht_tests.txt, erzeugt von scripts/commit_satz.py: jeder Test über der Dauer-Schwelle und die
#        Funktionen einer geteilten Welt, außer Wächter-Liste und Gegenproben — Projekt-Hygiene Stufe 1, 20.12.2026); immer dabei: geänderte/neue Testdateien
#        gegen HEAD, die Testdateien, die eine geänderte Hilfsdatei direkt einbinden (je Hilfsdatei eine Zeile), und die
#        Wächter-Liste (Regel und Ausgabe: eedc/backend/tests/commit_satz_auswahl.py). Eine Zeile «Nacht-Liste: …» nennt das
#        Alter der Liste und ihrer Messung und die Zahl der laufenden Tests ohne Messung. Ziel: höchstens 5 min Wand.
#      Ein grüner Lauf (Summenzeile «N passed» allein) bei unverändertem Stand vor und nach dem Lauf schreibt einen Eintrag ins
#      Buch (Wächter-Weg; Commit-Satz; Fall 2 als Commit-Satz mit Grundlage).
#   3. Frontend — nur wenn eedc/frontend/ (ohne public/help/) oder backend/tests/fixtures/ gegen HEAD berührt ist und kein
#      Eintrag von heute denselben Stand belegt: npm run lint · npx tsc --noEmit · npm run check:design · check:rechenstellen ·
#      check:dateilaenge · npm run test (CI=1: vitest schreibt keine neuen Snapshots). Eintrag ins Buch bei Exit 0 aller Befehle.
#   4. Doku — nur wenn docs/, website/, *.md der Wurzel, scripts/sync-help.sh oder eedc/frontend/public/help/ berührt ist und
#      kein Eintrag belegt: Spiegel-Prüfung von sync-help.sh (das Skript läuft als Kopie in einem Wegwerf-Verzeichnis, docs/ als
#      Verweis; jede erzeugte Datei muss gleich der im Repo sein) und Website-Build (npm run build in website/: schreibt nur
#      ignorierte Ausgaben). Eintrag ins Buch bei Exit 0.
#   Eine Zeile «Schritte: Backend … · Frontend … · Doku …» nennt je Schritt gelaufen (Dauer) · belegt · nicht berührt.
#   Die volle Suite fährt der Nachtlauf (scripts/suite-nachtlauf.sh), CI und der Release (smoke.sh) — beide schreiben ins Buch.
#   Derselbe Befehl gilt für die Bau-Sitzung vor der Übergabe (EEDC_BELEG_WER=bau; ihre geänderten Testdateien laufen darin
#   ganz). Eigenes Log mit EEDC_COMMIT_GATE_LOG, sonst überschreibt sie das Log des Masters; die Sperre hält zwei Läufe
#   auseinander (Exit 6: später erneut).
#
# Schalter:
#   EEDC_AUSWAHL=0          ganzer Commit-Satz, auch ohne Backend-Änderung (mit EEDC_BUCH=0: ohne Buch)
#   EEDC_BUCH=0             das Buch nicht fragen (Fall 3); ein grüner Lauf wird trotzdem eingetragen
#   EEDC_SCHRITTE=0         Frontend- und Doku-Schritt weglassen
#   EEDC_AUSWAHL_TROCKEN=1  nur ansagen, was liefe: Weg, Buch-Fall, Schritte (kein ruff, kein pytest, keine Sperre, kein Eintrag)
#   EEDC_BELEG_BUCH         Pfad des Buchs (Vorgabe ~/.cache/eedc/beleg-buch.jsonl)
#   EEDC_BELEG_WER          wer einträgt (Vorgabe master; Bau-Sitzung: bau)
#
# Ausgabe gekürzt; Log in ~/.cache/eedc/commit-gate.log (umlenkbar mit EEDC_COMMIT_GATE_LOG; Frontend und Doku daneben mit
# -frontend.log / -doku.log). Letzte Zeile:
#   «Wächter-Weg: N passed in … — <Grund> (Wand s)» bzw.
#   «Commit-Satz: N passed in … — <Grund> · M Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: Gegenproben G · Matrix M · Übergang U (Wand s)» bzw.
#   «Commit-Satz gegen den Eintrag: N passed in … — <Grund> (Wand s)» (Fall 2) bzw. «<Weg>: belegt — wer, wann, Summenzeile (Fall 1)»
#   Der Wochen-Lauf (eedc/backend/tests/gegenproben_auswahl.py) läuft nur in geänderten/neuen Testdateien.
# Exit-Codes: 0 grün · 1 ruff rot · 3 pytest rot oder Summenzeile nicht «N passed» allein · 5 Weg nicht bestimmbar ·
#             6 eine Suite läuft schon (Sperre) · 7 Frontend-Schritt rot · 8 Doku-Schritt rot.
# Proben: eedc/backend/tests/test_beleg_buch.py (Buch), test_gate_weg_entscheid.py (Weg).
# =============================================================================
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
EEDC_DIR="$REPO_DIR/eedc"
VENV="$EEDC_DIR/backend/venv"
LOG="${EEDC_COMMIT_GATE_LOG:-$HOME/.cache/eedc/commit-gate.log}"
LOG_FE="${LOG%.log}-frontend.log"
LOG_DOKU="${LOG%.log}-doku.log"
SPERRE="${EEDC_SUITE_SPERRE:-$HOME/.cache/eedc/suite.lock}"
BUCH="${EEDC_BELEG_BUCH:-$HOME/.cache/eedc/beleg-buch.jsonl}"
export EEDC_BELEG_WER="${EEDC_BELEG_WER:-master}"
BB="$SCRIPT_DIR/beleg_buch.py"
mkdir -p "$(dirname "$LOG")" "$(dirname "$SPERRE")"
TMP=$(mktemp -d "${TMPDIR:-/tmp}/eedc-commit-gate.XXXXXX")
LISTE="$TMP/liste"; WEG_AUS="$TMP/weg"; STAND_VOR="$TMP/stand-vor.json"; STAND_NACH="$TMP/stand-nach.json"; BUCH_AUS="$TMP/buch"
trap 'rm -rf "$TMP"' EXIT
OHNE_BUCH=$([ "${EEDC_BUCH:-1}" = "0" ] && echo --ohne-buch)

weg_bestimmen() {
    if ! (cd "$EEDC_DIR" && "$VENV/bin/python" "$SCRIPT_DIR/commit_gate_weg.py" entscheiden --liste "$LISTE") > "$WEG_AUS"; then
        echo "Commit-Gate: Weg nicht bestimmbar (scripts/commit_gate_weg.py)."
        exit 5
    fi
    WEG=$(sed -n 1p "$WEG_AUS")
    GRUND=$(sed -n 2p "$WEG_AUS")
    WEG_NAME=$([ "$WEG" = "waechter" ] && echo "Wächter-Weg" || echo "Commit-Satz")
}

buch_fragen() {   # nach weg_bestimmen und STAND_VOR
    if ! python3 "$BB" gate "$STAND_VOR" "$BUCH" "$WEG" $OHNE_BUCH --leser "$REPO_DIR" > "$BUCH_AUS"; then
        echo "Commit-Gate: Beleg-Buch nicht lesbar (scripts/beleg_buch.py)."
        exit 5
    fi
    FALL=$(sed -n 1p "$BUCH_AUS")
    FALL_TEXT=$(sed -n 2p "$BUCH_AUS")
    GRUNDLAGE=$(sed -n 3p "$BUCH_AUS")
}

schritt_fragen() {   # $1 frontend|doku ⇒ S_ART (unberuehrt|belegt|laufen|aus), S_TEXT
    if [ "${EEDC_SCHRITTE:-1}" = "0" ]; then S_ART=aus; S_TEXT="weggelassen (EEDC_SCHRITTE=0)"; return; fi
    local aus
    aus=$(python3 "$BB" schritt "$STAND_VOR" "$BUCH" "$1" $OHNE_BUCH) || { S_ART=laufen; S_TEXT="Buch nicht lesbar"; }
    S_ART=$(sed -n 1p <<< "$aus"); S_TEXT=$(sed -n 2p <<< "$aus")
}

eintragen() {   # $1 Art, dann Argumente für «schreiben» (--summe …, --grundlage …)
    local art="$1"; shift
    python3 "$BB" stand "$REPO_DIR" "$STAND_NACH"
    python3 "$BB" schreiben "$STAND_VOR" "$BUCH" "$art" "$STAND_NACH" "$@"
    case $? in
        0) echo "Buch: Eintrag «$art» geschrieben ($EEDC_BELEG_WER) — $BUCH" ;;
        4) echo "Buch: kein Eintrag «$art» — der Stand hat sich während des Laufs geändert." ;;
        *) echo "Buch: kein Eintrag «$art» — nicht grün." ;;
    esac
}

python3 "$BB" stand "$REPO_DIR" "$STAND_VOR" || { echo "Commit-Gate: Stand nicht bestimmbar (scripts/beleg_buch.py)."; exit 5; }

if [ "${EEDC_AUSWAHL_TROCKEN:-0}" = "1" ]; then
    weg_bestimmen
    if [ "$WEG" = "waechter" ]; then echo "Wächter-Weg: $GRUND"; else echo "Ganzer Commit-Satz: $GRUND"; fi
    sed -n '3,$p' "$WEG_AUS"
    buch_fragen
    echo "Buch: Fall $FALL — $FALL_TEXT"
    sed -n '4,$p' "$BUCH_AUS" | grep -v '^leser:' | sed 's/^/  Testdatei: /'
    for s in frontend doku; do schritt_fragen "$s"; echo "Schritt $s: $S_ART — $S_TEXT"; done
    exit 0
fi

# Eine Suite zur Zeit (Nachtlauf, Commit-Gate): 8-Kern-Box, -n 6.
exec 9>"$SPERRE"
if ! flock -n 9; then
    echo "Commit-Gate: eine Suite läuft schon (Sperre $SPERRE) — später erneut."
    exit 6
fi

cd "$EEDC_DIR" || exit 1
echo "[1/4] ruff check backend"
if ! "$VENV/bin/ruff" check backend; then
    echo "Commit-Gate: ruff rot."
    exit 1
fi

weg_bestimmen
buch_fragen
echo "Buch: Fall $FALL — $FALL_TEXT"
START=$(date +%s)
# --dist worksteal: wenige lange Welt-Tests (bis 250 s) machen die Lastverteilung «load» ungleich — gemessen 1.12.2026
# 45,3 min mit «load», 30,9 min mit «worksteal» bei gleichem Satz.
# Gedächtnis der Welt-Vorgeschichte (backend/tests/welt_gedaechtnis.py) an — ausdrücklich, auch wenn die Vorgabe schon «an» ist.
waechter_weg_pytest() {
    EEDC_WELT_GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-an}" EEDC_WAECHTER_WEG_LISTE="$LISTE" PYTEST_PLUGINS=commit_gate_weg \
        PYTHONPATH="$SCRIPT_DIR${PYTHONPATH:+:$PYTHONPATH}" \
        "$VENV/bin/python" -m pytest -q --no-header -n 6 --dist worksteal -p no:cacheprovider backend/tests > "$LOG" 2>&1
}
RC=0
if [ "$FALL" = "1" ]; then
    echo "[2/4] Backend belegt — kein pytest (EEDC_BUCH=0 erzwingt den Lauf)"
    BACKEND_STATUS="belegt"
    ENDZEILE="$WEG_NAME: $FALL_TEXT (Fall 1)"
else
    find . -name __pycache__ -prune -exec rm -rf {} + 2>/dev/null
    if [ "$FALL" = "2" ]; then
        sed -n '4,$p' "$BUCH_AUS" > "$LISTE"
        echo "[2/4] Commit-Satz gegen den Eintrag — $FALL_TEXT (-n 6) — Log $LOG"
        grep -v '^leser:' "$LISTE" | sed 's/^/  Testdatei: /'
        waechter_weg_pytest
    elif [ "$WEG" = "waechter" ]; then
        echo "[2/4] Wächter-Weg — $GRUND (-n 6) — Log $LOG"
        sed -n '3,$p' "$WEG_AUS"
        waechter_weg_pytest
    else
        echo "[2/4] Ganzer Commit-Satz — $GRUND (EEDC_COMMIT_SATZ=1, -n 6) — Log $LOG"
        EEDC_WELT_GEDAECHTNIS="${EEDC_WELT_GEDAECHTNIS:-an}" EEDC_COMMIT_SATZ=1 \
            "$VENV/bin/python" -m pytest -q --no-header -n 6 --dist worksteal -p no:cacheprovider > "$LOG" 2>&1
    fi
    RC=$?
    WAND=$(( $(date +%s) - START ))
    BACKEND_STATUS="gelaufen (${WAND} s)"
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
    if [ "$FALL" = "2" ]; then
        ENDZEILE="Commit-Satz gegen den Eintrag: $SUMME — $FALL_TEXT (Wand ${WAND} s)"
    elif [ "$WEG" = "waechter" ]; then
        ENDZEILE="Wächter-Weg: $SUMME — $GRUND (Wand ${WAND} s)"
    else
        AUSGELASSEN=$(grep -o 'Commit-Satz: [0-9]* Nacht-Tests ausgelassen' "$LOG" | tail -1 | grep -o '[0-9]*' | head -1)
        WOCHE=$(grep -o 'Wochen-Lauf: Gegenproben [0-9]* · Matrix [0-9]* · Übergang [0-9]*' "$LOG" | tail -1 | sed 's/^Wochen-Lauf: //')
        ENDZEILE="Commit-Satz: $SUMME — $GRUND · ${AUSGELASSEN:-?} Nacht-Tests ausgelassen · Wochen-Lauf ausgelassen: ${WOCHE:-0} (Wand ${WAND} s)"
    fi
    if [ $RC -ne 0 ]; then
        echo "Schritte: Backend rot · Frontend und Doku nicht gelaufen"
        echo "$ENDZEILE"
        exit 3
    fi
    if ! echo "$SUMME" | grep -Eq '^[0-9]+ passed in [0-9.]+s( \([0-9:]+\))?$'; then
        echo "Schritte: Backend rot (Summenzeile) · Frontend und Doku nicht gelaufen"
        echo "$ENDZEILE"
        echo "Commit-Gate: Summenzeile ist nicht «N passed» allein."
        exit 3
    fi
    if [ "$FALL" = "2" ]; then
        eintragen commit-satz --summe "$SUMME" --grundlage "$GRUNDLAGE"
    elif [ "$WEG" = "waechter" ]; then
        eintragen waechter --summe "$SUMME"
    else
        eintragen commit-satz --summe "$SUMME"
    fi
fi

# ── Frontend- und Doku-Schritt ───────────────────────────────────────────────────────────────────────────────────────────
frontend_laufen() {
    local befehl
    : > "$LOG_FE"
    for befehl in "npm run lint" "npx tsc --noEmit" "npm run check:design" "npm run check:rechenstellen" \
                  "npm run check:dateilaenge" "npm run test"; do
        echo "── $befehl" >> "$LOG_FE"
        if ! (cd "$EEDC_DIR/frontend" && CI=1 $befehl) >> "$LOG_FE" 2>&1; then
            S_ROT="$befehl"
            return 1
        fi
    done
    S_SUMME="lint · tsc · check:design · check:rechenstellen · check:dateilaenge · vitest $(sed 's/\x1b\[[0-9;]*m//g' "$LOG_FE" \
        | grep -E '^\s*Tests\s+[0-9]+ passed' | tail -1 | sed 's/^\s*Tests\s*//') — Exit 0"
}

doku_laufen() {
    local t n f veraltet=0
    : > "$LOG_DOKU"
    t=$(mktemp -d "$TMP/hilfe.XXXXXX")
    mkdir -p "$t/scripts"
    cp "$SCRIPT_DIR/sync-help.sh" "$t/scripts/"
    ln -s "$REPO_DIR/docs" "$t/docs"
    echo "── sync-help.sh (Kopie in $t, Spiegel-Prüfung)" >> "$LOG_DOKU"
    if ! bash "$t/scripts/sync-help.sh" >> "$LOG_DOKU" 2>&1; then S_ROT="sync-help.sh (Kopie)"; return 1; fi
    for f in "$t/eedc/frontend/public/help/"*; do
        n=$(basename "$f")
        if ! cmp -s "$f" "$EEDC_DIR/frontend/public/help/$n"; then
            echo "Spiegel veraltet: eedc/frontend/public/help/$n — ./scripts/sync-help.sh" | tee -a "$LOG_DOKU"
            veraltet=1
        fi
    done
    if [ $veraltet -ne 0 ]; then S_ROT="Spiegel von sync-help.sh nicht aktuell"; return 1; fi
    echo "── website: npm run build" >> "$LOG_DOKU"
    if ! (cd "$REPO_DIR/website" && npm run build) >> "$LOG_DOKU" 2>&1; then S_ROT="Website-Build"; return 1; fi
    S_SUMME="Spiegel sync-help.sh aktuell · Website-Build — Exit 0"
}

SCHRITTE="Backend $BACKEND_STATUS"
EXIT=0
for s in frontend doku; do
    NAME=$([ "$s" = "frontend" ] && echo Frontend || echo Doku)
    schritt_fragen "$s"
    case "$S_ART" in
        unberuehrt) SCHRITTE="$SCHRITTE · $NAME nicht berührt" ;;
        aus) SCHRITTE="$SCHRITTE · $NAME weggelassen (EEDC_SCHRITTE=0)" ;;
        belegt) echo "$NAME: $S_TEXT"; SCHRITTE="$SCHRITTE · $NAME belegt" ;;
        *)
            echo "[$([ "$s" = "frontend" ] && echo 3 || echo 4)/4] $NAME — $S_TEXT — Log $([ "$s" = "frontend" ] && echo "$LOG_FE" || echo "$LOG_DOKU")"
            S_START=$(date +%s); S_ROT=""; S_SUMME=""
            if "${s}_laufen"; then
                SCHRITTE="$SCHRITTE · $NAME gelaufen ($(( $(date +%s) - S_START )) s)"
                eintragen "$s" --summe "$S_SUMME"
            else
                echo "$NAME rot: $S_ROT"
                SCHRITTE="$SCHRITTE · $NAME rot ($S_ROT, $(( $(date +%s) - S_START )) s)"
                if [ $EXIT -eq 0 ]; then EXIT=$([ "$s" = "frontend" ] && echo 7 || echo 8); fi
            fi
            ;;
    esac
done
echo "Schritte: $SCHRITTE"
echo "$ENDZEILE"
exit $EXIT
