#!/bin/bash
# =============================================================================
# smoke.sh — Pre-Release-Smoke-Test ohne HA-Anbindung
#
# Verwendung:
#   cd /home/gernot/claude/eedc-homeassistant
#   ./scripts/smoke.sh
#
# Was wird geprüft:
#   1. Dev-venv vorhanden + pytest installiert (auto-install via
#      requirements-dev.txt, falls fehlt)
#   2. App-Boot in Standalone-Modus (Dev-venv) → erwartete Routen-Anzahl
#   3. Prod-Paritäts-Check: App-Boot + Routen auf FRISCHEM Python 3.11 mit
#      frischem `pip install -r requirements.lock` (spiegelt das Add-on-Image;
#      fängt prod-only-Dependency-Skew VOR dem Tag — Lehre v3.45.1)
#   4. pytest: volle Suite, oder — mit grünem Eintrag «volle Suite» von heute im Beleg-Buch bei gleichem
#      Produkt und gleicher Test-Infrastruktur — nur geänderte/neue test_*.py + Wächter-Liste
#      (scripts/beleg_buch.py, Projekt-Hygiene Stufe 2; vorher Teil D1 Test-Index, suite_beleg.py)
#
# Nutzung:
#   - Manuell zwischen Sessions als Sanity-Check
#   - Eingehängt als Pre-Check in scripts/release.sh (vor Version-Bump)
#   - Prod-Paritäts-Check braucht `uv`; bewusst überspringbar mit
#     SMOKE_SKIP_PROD_PARITY=1 (nur, wenn uv nicht verfügbar ist)
#
# Exit-Codes:
#   0 — alle Checks grün
#   1 — venv fehlt oder pip-Install fehlgeschlagen
#   2 — App-Boot fehlgeschlagen (Import-Fehler / Routen-Zahl falsch)
#   3 — pytest fehlgeschlagen (mindestens ein Test rot)
#   4 — Prod-Paritäts-Check fehlgeschlagen (uv fehlt / 3.11-Boot / Routen-Drop)
# =============================================================================

set -euo pipefail

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
CYAN='\033[0;36m'
BOLD='\033[1m'
NC='\033[0m'

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
REPO_DIR="$(dirname "$SCRIPT_DIR")"
EEDC_DIR="$REPO_DIR/eedc"
VENV="$EEDC_DIR/backend/venv"

# Erwartete Mindest-Routen-Zahl. Wenn die App-Refactors hinzukommen, wird
# die Zahl steigen — Wert wird hier hochgezogen, damit ein versehentliches
# Routen-Drop (z. B. fehlerhafter Router-Mount im Refactor) sichtbar ist.
EXPECTED_ROUTES=217

# Aufräumen (Boot-Log + temporäres Prod-Paritäts-venv) zentral via EXIT-Trap.
APP_BOOT_LOG=""
PARITY_DIR=""
cleanup() {
    [ -n "$APP_BOOT_LOG" ] && rm -f "$APP_BOOT_LOG"
    [ -n "$PARITY_DIR" ] && rm -rf "$PARITY_DIR"
    return 0
}
trap cleanup EXIT

echo -e "${BOLD}=== EEDC Smoke ===${NC}"
echo ""

# ── 1. venv + pytest sicherstellen ───────────────────────────────────────────
if [ ! -d "$VENV" ]; then
    echo -e "${RED}[1/4] Dev-venv fehlt: $VENV${NC}"
    echo "  Bitte einmalig: cd eedc && python3 -m venv backend/venv && backend/venv/bin/pip install -r backend/requirements-dev.txt"
    exit 1
fi

PYTEST="$VENV/bin/pytest"
if [ ! -x "$PYTEST" ]; then
    echo -e "${YELLOW}[1/4] pytest nicht installiert — installiere requirements-dev.txt...${NC}"
    "$VENV/bin/pip" install -q -r "$EEDC_DIR/backend/requirements-dev.txt"
    if [ ! -x "$PYTEST" ]; then
        echo -e "${RED}  pytest-Install fehlgeschlagen.${NC}"
        exit 1
    fi
fi
echo -e "${GREEN}[1/4] Dev-venv + pytest verfügbar.${NC}"

# ── 2. App-Boot + Routen-Check ───────────────────────────────────────────────
echo -e "${CYAN}[2/4] App-Boot prüfen (Dev-venv, Standalone-Modus, kein HA-Token nötig)...${NC}"

cd "$EEDC_DIR"
APP_BOOT_LOG=$(mktemp)

if ! "$VENV/bin/python" -c "
import sys
from backend.main import app
n = len(app.routes)
print(f'Routes: {n}')
if n < $EXPECTED_ROUTES:
    print(f'FEHLER: erwartet >= $EXPECTED_ROUTES, gefunden {n}', file=sys.stderr)
    sys.exit(1)
" >"$APP_BOOT_LOG" 2>&1; then
    echo -e "${RED}  App-Boot fehlgeschlagen:${NC}"
    sed 's/^/    /' "$APP_BOOT_LOG"
    exit 2
fi
ROUTES_LINE=$(grep "^Routes:" "$APP_BOOT_LOG" || echo "Routes: ?")
echo -e "${GREEN}  $ROUTES_LINE (>=$EXPECTED_ROUTES erwartet)${NC}"

# ── 3. Prod-Paritäts-Routen-Check (frisches 3.11 + frisches pip install) ──────
# Das Add-on läuft auf python:3.11-slim mit `pip install -r requirements.lock`
# (seit 14.10.2026 gepinnt; davor requirements.txt ohne Lock — die Brüche fastapi 0.137,
# sqlalchemy 2.1, pymodbus 3.16.0 kamen alle so herein). Dieser Schritt installiert
# dasselbe Lock und fängt damit, was das Lock selbst trägt — etwa ein neu erzeugtes Lock
# mit einer brechenden Version. Der Dev-venv-Check (Schritt 2) kann eine prod-only-Regression
# maskieren — andere Python-Minor + gecachte Dependency-Versionen. Beispiel
# v3.45.1: frisch erschienenes fastapi 0.137.0 brach die Routen NUR auf frischem
# 3.11; Dev (3.12 + gecachtes 0.136.3) blieb grün → Release ging rot raus.
# Dieser Schritt spiegelt das Image und gatet das Release VOR dem Tag.
echo -e "${CYAN}[3/4] Prod-Paritäts-Check: Routen auf frischem Python 3.11...${NC}"

if ! command -v uv >/dev/null 2>&1; then
    if [ "${SMOKE_SKIP_PROD_PARITY:-0}" = "1" ]; then
        echo -e "${YELLOW}  ⚠ uv fehlt — Prod-Paritäts-Check ÜBERSPRUNGEN (SMOKE_SKIP_PROD_PARITY=1).${NC}"
        echo -e "${YELLOW}    Release ohne prod-nahe Routen-Prüfung — nur bewusst nutzen.${NC}"
    else
        echo -e "${RED}  uv nicht gefunden — Prod-Paritäts-Check nicht durchführbar.${NC}"
        echo -e "    Installieren: ${BOLD}curl -LsSf https://astral.sh/uv/install.sh | sh${NC}"
        echo -e "    Oder bewusst überspringen: ${BOLD}SMOKE_SKIP_PROD_PARITY=1 $0${NC}"
        exit 4
    fi
else
    PARITY_DIR=$(mktemp -d)
    if ! uv venv --python 3.11 "$PARITY_DIR/venv" >"$PARITY_DIR/setup.log" 2>&1; then
        echo -e "${RED}  Konnte kein 3.11-venv anlegen:${NC}"
        sed 's/^/    /' "$PARITY_DIR/setup.log"
        exit 4
    fi
    echo -e "  frisches 3.11-venv + requirements.lock installieren (~30–60 s)..."
    if ! uv pip install --python "$PARITY_DIR/venv/bin/python" -q -r "$EEDC_DIR/backend/requirements.lock" >"$PARITY_DIR/pip.log" 2>&1; then
        echo -e "${RED}  pip install (requirements.lock) auf 3.11 fehlgeschlagen:${NC}"
        tail -8 "$PARITY_DIR/pip.log" | sed 's/^/    /'
        exit 4
    fi
    if ! "$PARITY_DIR/venv/bin/python" -c "
import sys
import fastapi
from backend.main import app
n = len(app.routes)
print(f'Routes: {n} (fastapi {fastapi.__version__})')
if n < $EXPECTED_ROUTES:
    print(f'FEHLER: erwartet >= $EXPECTED_ROUTES, gefunden {n}', file=sys.stderr)
    sys.exit(1)
" >"$PARITY_DIR/boot.log" 2>&1; then
        echo -e "${RED}  Prod-Paritäts-Boot fehlgeschlagen (prod-nahe Deps!):${NC}"
        sed 's/^/    /' "$PARITY_DIR/boot.log"
        echo -e "${RED}  → Genau diese Klasse hat v3.45.1 gebrochen — Dependency-Versionen prüfen/deckeln.${NC}"
        exit 4
    fi
    PARITY_ROUTES=$(grep "^Routes:" "$PARITY_DIR/boot.log" || echo "Routes: ?")
    echo -e "${GREEN}  $PARITY_ROUTES (>=$EXPECTED_ROUTES erwartet)${NC}"
fi

# ── 4. pytest ────────────────────────────────────────────────────────────────
# Beleg-Buch (Projekt-Hygiene Stufe 2, 20.12.2026; Logik in scripts/beleg_buch.py, löst den Suite-Beleg von Teil D1 ab): jeder
# grüne Lauf (Summenzeile «N passed» und sonst nichts) bei unverändertem Stand vor und nach dem Lauf schreibt einen Eintrag
# außerhalb des Repos — die volle Suite als «voll», der Auswahl-Lauf als «commit-satz» mit Grundlage. Beim nächsten Lauf:
# Eintrag «volle Suite» von heute mit gleichem Produkt-Stand und gleicher Test-Infrastruktur ⇒ nur geänderte/neue test_*.py
# + Wächter-Liste (CLAUDE.md Nr. 3); sonst voll. Nur Einträge «voll» zählen hier, nicht die des Commit-Gates.
#   SMOKE_VOLL=1     volle Suite erzwingen
#   SMOKE_TROCKEN=1  nur ansagen, was liefe (kein pytest, kein Eintrag) — für die Abnahme
#   EEDC_BELEG_BUCH  Pfad des Buchs (Vorgabe ~/.cache/eedc/beleg-buch.jsonl)
#   EEDC_BELEG_WER   wer einträgt (Vorgabe release; der Nachtlauf setzt nacht)
#   SMOKE_PYTEST     anderer pytest-Befehl — nur für die Abnahme (Fall «roter Lauf schreibt keinen Eintrag»)
#   SMOKE_JUNIT      Pfad: die volle Suite legt dort die Dauern je Test ab (JUnit, xunit1) — setzt nur der Nachtlauf
#                    (Projekt-Hygiene Stufe 1, 20.12.2026; Leser: scripts/commit_satz.py). Ändert die Testmenge nicht.
echo -e "${CYAN}[4/4] Akzeptanz-Tests via pytest...${NC}"

BUCH="${EEDC_BELEG_BUCH:-$HOME/.cache/eedc/beleg-buch.jsonl}"
export EEDC_BELEG_WER="${EEDC_BELEG_WER:-release}"
WAECHTER_K="konformitaet or waechter or wurzelmuster or rechenstellen or komplexitaet or dateilaenge or layer or budget or uebersicht or schwester"
PYTEST_LOG=/tmp/eedc-smoke-pytest.log
STAND_JSON=$(mktemp)
STAND_NACH=$(mktemp)
ENTSCHEID=$(mktemp)
trap 'cleanup; rm -f "$STAND_JSON" "$STAND_NACH" "$ENTSCHEID"' EXIT
read -r -a PYTEST_BEFEHL <<< "${SMOKE_PYTEST:-$PYTEST}"

python3 "$SCRIPT_DIR/beleg_buch.py" stand "$REPO_DIR" "$STAND_JSON"
python3 "$SCRIPT_DIR/beleg_buch.py" release "$STAND_JSON" "$BUCH" \
    $([ "${SMOKE_VOLL:-0}" = "1" ] && echo voll) > "$ENTSCHEID"
ART=$(sed -n 1p "$ENTSCHEID")
GRUND=$(sed -n 2p "$ENTSCHEID")
mapfile -t AUSWAHL < <(sed -n '3,$p' "$ENTSCHEID")

eintragen() {   # $1 Art, dann Argumente für «schreiben»
    local art="$1"; shift
    python3 "$SCRIPT_DIR/beleg_buch.py" stand "$REPO_DIR" "$STAND_NACH"
    set +e
    python3 "$SCRIPT_DIR/beleg_buch.py" schreiben "$STAND_JSON" "$BUCH" "$art" "$STAND_NACH" "$@"
    local rc=$?
    set -e
    case $rc in
        0) echo -e "${GREEN}  Eintrag «$art» im Beleg-Buch ($EEDC_BELEG_WER): $BUCH${NC}" ;;
        4) echo -e "${YELLOW}  Kein Eintrag: der Stand hat sich während des Laufs geändert.${NC}" ;;
        *) echo -e "${YELLOW}  Kein Eintrag: Summenzeile ist nicht «N passed» allein.${NC}" ;;
    esac
}

# Arbeiterzahl SMOKE_N (Vorgabe 6; der Nachtlauf setzt 8 — Parallel-Messung Phase B 2.12.2026: auf der 8-vCPU-Box ist die
# Gast-CPU bei -n 6 nur zu 49 % belegt, der Durchsatz steigt von 2,84 (n=6) auf 3,85 Einzelprozesse (n=8)).
SMOKE_N="${SMOKE_N:-6}"
# --dist worksteal (Test-Index Stufe 3, Phase B, 2.12.2026): mit dem Gedächtnis der Welt-Vorgeschichte verteilte «load» die
# Tests einer Datei auf alle Prozesse (Lesart der Gegenprüfung); worksteal gibt jedem Prozess zusammenhängende Blöcke und
# nimmt sich erst am Ende Arbeit von den anderen — im Commit-Satz gemessen 45,3 → 30,9 min (1.12.2026).
JUNIT_ARGS=()
if [ -n "${SMOKE_JUNIT:-}" ]; then
    mkdir -p "$(dirname "$SMOKE_JUNIT")"
    JUNIT_ARGS=(--junitxml="$SMOKE_JUNIT" -o junit_family=xunit1)
fi
if [ "$ART" = "voll" ]; then
    echo -e "  Suite: ${BOLD}voll${NC} — $GRUND."
    if [ "${SMOKE_TROCKEN:-0}" = "1" ]; then
        echo "  Trockenlauf: ${PYTEST_BEFEHL[*]} -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider ${JUNIT_ARGS[*]}"
    else
        if ! "${PYTEST_BEFEHL[@]}" -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider "${JUNIT_ARGS[@]}" 2>&1 \
                | tee "$PYTEST_LOG" | tail -3; then
            echo -e "${RED}  pytest fehlgeschlagen — Detail in $PYTEST_LOG (kein Eintrag im Beleg-Buch)${NC}"
            exit 3
        fi
        SUMME=$(grep -v '^\s*$' "$PYTEST_LOG" | tail -1)
        eintragen voll --summe "$SUMME"
        # Wochen-Lauf (eedc/backend/tests/gegenproben_auswahl.py: Gegenproben, N9-Matrix-Zellen, Übergang): ohne
        # EEDC_GEGENPROBEN=1 nicht in der vollen Suite.
        grep -h '^Wochen-Lauf: ' "$PYTEST_LOG" | tail -1 | sed 's/^/  /' || true
    fi
else
    echo -e "  Suite: ${BOLD}Auswahl${NC} — $GRUND (SMOKE_VOLL=1 erzwingt die volle Suite)."
    for f in "${AUSWAHL[@]}"; do echo "    $f"; done
    if [ "${SMOKE_TROCKEN:-0}" = "1" ]; then
        [ ${#AUSWAHL[@]} -gt 0 ] && echo "  Trockenlauf: ${PYTEST_BEFEHL[*]} -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider ${AUSWAHL[*]}"
        echo "  Trockenlauf: ${PYTEST_BEFEHL[*]} -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider backend/tests -k \"$WAECHTER_K\""
    else
        : > "$PYTEST_LOG"
        SUMMEN=()
        if [ ${#AUSWAHL[@]} -gt 0 ]; then
            if ! "${PYTEST_BEFEHL[@]}" -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider "${AUSWAHL[@]}" 2>&1 \
                    | tee "$PYTEST_LOG.teil" | tail -3; then
                cat "$PYTEST_LOG.teil" >> "$PYTEST_LOG"; rm -f "$PYTEST_LOG.teil"
                echo -e "${RED}  pytest (geänderte Testdateien) fehlgeschlagen — Detail in $PYTEST_LOG${NC}"
                exit 3
            fi
            SUMMEN+=(--summe "$(grep -v '^\s*$' "$PYTEST_LOG.teil" | tail -1)")
            cat "$PYTEST_LOG.teil" >> "$PYTEST_LOG"; rm -f "$PYTEST_LOG.teil"
        fi
        if ! "${PYTEST_BEFEHL[@]}" -q --no-header -n "$SMOKE_N" --dist worksteal -p no:cacheprovider backend/tests -k "$WAECHTER_K" 2>&1 \
                | tee "$PYTEST_LOG.teil" | tail -3; then
            cat "$PYTEST_LOG.teil" >> "$PYTEST_LOG"; rm -f "$PYTEST_LOG.teil"
            echo -e "${RED}  pytest (Wächter-Liste) fehlgeschlagen — Detail in $PYTEST_LOG${NC}"
            exit 3
        fi
        SUMMEN+=(--summe "$(grep -v '^\s*$' "$PYTEST_LOG.teil" | tail -1)")
        cat "$PYTEST_LOG.teil" >> "$PYTEST_LOG"; rm -f "$PYTEST_LOG.teil"
        # Der Auswahl-Lauf deckt den Stand zusammen mit dem Eintrag «voll» — eingetragen als «commit-satz» mit Grundlage, damit
        # das Commit-Gate ihn findet; der Release-Entscheid liest weiter nur Einträge «voll».
        eintragen commit-satz "${SUMMEN[@]}" --grundlage "smoke-auswahl: $GRUND"
    fi
fi

echo ""
echo -e "${BOLD}${GREEN}Smoke OK.${NC}"
