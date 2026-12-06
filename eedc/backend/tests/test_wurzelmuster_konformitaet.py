"""Konformitäts-Wächter gegen sechs der sieben Wurzelmuster (A14/A17/A24/A25/A27/R8-4).

Hintergrund: Befund-Sweep `docs/drafts/archive/BEFUND-SWEEP-WURZELMUSTER.md`. Elf
Commits der v4.0.1-Runde haben Fundstellen einzeln geheilt, jeder Fix erzeugte
den nächsten Fund. Diese Datei macht sechs der Muster maschinell prüfbar, damit
sie nicht neu entstehen. Sie prüft **Struktur, keine Werte** — deshalb kein
`db`-Fixture, kein I/O, kein Netz.

Bewusst hier und nicht als `check:*`-Skript: alle 23 `check:*` sind
Frontend-Node-Skripte (`eedc/frontend/scripts/check-*.mjs`, in CI unter
`.github/workflows/tests.yml`). Ein Backend-Grep-Skript daneben wäre eine zweite
Mechanik für dieselbe Aufgabe; als pytest läuft der Wächter im bestehenden
Backend-Gate mit, und die Baseline steht als Konstante im Code statt in einer
separaten Allowlist-Datei.

**Analyse per AST, nicht per Regex.** Ein Regex übersieht mehrzeilige Aufrufe
und `.get(KONSTANTE)`; beides kommt im Bestand vor.

Gewächterte Muster:

  P6 — stille Null bei JSON-Key-Zugriff. Ein falscher Schlüssel auf einem
       JSON-Feld liefert still `0`, und `0` sieht aus wie „keine Daten". So
       lebte der PVGIS-Bug (N38, `e_month_kwh` statt `e_m`) jahrelang, und so
       las `api/routes/data_import.py` lange `parameter["leistung_kwp"]` — ein
       Schlüssel, den es in keinem Regime gibt (N59, Abfluss A17). **Diese
       Stelle ist seit A20 korrigiert** und trägt heute den Gegenkommentar;
       hier stand bis 2026-08-22 „bis heute" samt Zeilennummer `:174`, wo
       inzwischen etwas ganz anderes steht (N-177, Inventur Runde B). Der
       *Befund* bleibt gültig, nur sein Zeiger war tot — ein Wächter-Docstring,
       der eine geheilte Stelle als lebend führt, kostet die nächste Erhebung
       eine Suche ins Leere.
       Hier gewächtert: `InvestitionMonatsdaten.verbrauch_daten` /
       `Monatsdaten.verbrauch_daten` gegen die Feld-SoT `core/field_definitions`
       — seit A25 in allen drei Zugriffsformen (`.get()`, Subscript **lesend
       wie schreibend**, Dict-Literal bei Zuweisung). Die Schreibseite ist der
       schärfere Fall: ein Tippfehler dort legt einen Schlüssel an, den kein
       Leser liest, und der korrekte Leser bekommt still `0`.

  P3 — SoT-Helper umgangen. `_distribute_by_param` verteilt einen Gesamtwert
       nach kWp/Kapazität und ignoriert dabei eine explizite
       Feld→Investition-Zuordnung. Genau das war #352: der Monatsabschluss rief
       ihn direkt auf und übersprang die Zuordnung (`0a08cca6`). Zuordnungs-SoT
       ist `_mapped_or_distribute`.

  P5 — Auswahlregel der aktiven PVGIS-Prognose. Die vier Zeilen
       (`ist_aktiv == True` · `ORDER BY abgerufen_am DESC` · `LIMIT 1`) standen
       23-mal als Kopie im Repo; 6 Kopien wichen ab, auf drei verschiedene Arten
       (2× HTTP 500, 1× verdoppelte Summe, 3× älteste statt aktiver). Seit A17
       liegt die Regel in `services/prognose_auswahl.py`; dieser Wächter hält die
       Lesestellen darauf, damit keine 24. Kopie entsteht.

  P3-b — Literal-Schlüssel im `parameter`-JSON gegen den Kanon
       `core/investition_parameter.py` (A27). Dieselbe stille Null wie bei P6,
       nur auf dem anderen JSON-Feld: `inv.parameter.get("ladeleistung_kw")`
       liefert nach der v3.25.0-Migration `None`, und der Aufrufer rechnet mit
       0 weiter. Genau so waren die 7 Drift-Bugs entstanden, die v3.25.0
       aufgeräumt hat. Dazu N115: der Kanon und die ausgeführte Migration
       hingen bis A27 an nichts und wichen bereits voneinander ab.

  P3-a — Investitions-Kennwerte nur über den SoT-Helper (A24-3, die
       **#229-Klasse**). Die Nennleistung liegt je nach Herkunft in der Spalte
       `Investition.leistung_kwp` **oder** im `parameter`-JSON; wer nur die
       Spalte liest, sieht bei param-gepflegten Modulen still 0. Daraus sind N52
       (14,0 statt 10,0 kWp in der Live-Gesamtleistung), N66 (Falschmeldung des
       Daten-Checkers) und ein HTTP 400 in der PVGIS-Prognose entstanden — jedes
       einzeln geheilt, jedes Mal ohne Wächter, jedes Mal entstand die nächste
       Kopie. SoT ist `core/investition_kennwerte.py`.

  P7 — Das PV-Anlagen-Aggregat `Monatsdaten.pv_erzeugung_kwh` ist **Eingang**
       der Auflösung, kein Wert (R8-4, 2026-07-29). Drei Sichten rechneten
       daran vorbei: Cockpit und HA-Export bildeten eine rohe IMD-Summe und
       schalteten über ein globales Flag um (`19ae5f73`), die Daten-Checker-
       Karte tat dasselbe mit Aggregat-Fallback. Bei teilweise gemessenen
       Strings ging so eine **Teilsumme** in Finanzen, spezifischen Ertrag,
       Performance-Ratio und SOLL/IST-Abweichung. SoT ist
       `core/berechnungen/pv_verteilung.py`, Ladepfad `services/pv_monatswerte.py`.
"""

from __future__ import annotations

import ast
from pathlib import Path
from typing import Iterator, Optional

from backend.core import field_definitions as fd
from backend.core import investition_parameter as ip
from backend.tests.quellbaum import produktivbaum

# Repo-relativer Wurzelpfad des Backends (`conftest.py` legt `eedc/` in sys.path).
_BACKEND = Path(__file__).resolve().parents[1]


def _quelldateien() -> Iterator[tuple[Path, ast.Module]]:
    """Alle Produktiv-Python-Dateien des Backends als geparste AST-Bäume.

    Quelle ist `quellbaum.produktivbaum()` — dort **einmal** geparst und
    gecacht. Diese Datei ruft `_quelldateien()` sechzehnmal auf; mit einer
    eigenen Parse-Schleife kostete das 27,36 s, über die geteilte Quelle
    8,78 s bei unveränderten 31 Fällen. Welche Dateien zum Produktivbaum
    gehören, steht dort **einmal** statt hier zum neunten Mal.
    """
    for datei in produktivbaum():
        yield datei.pfad, datei.baum


def _ort(pfad: Path, knoten: ast.AST) -> str:
    return f"backend/{pfad.relative_to(_BACKEND).as_posix()}:{knoten.lineno}"


# ============================================================================
# P6 — verbrauch_daten-Schlüssel gegen die Feld-SoT
# ============================================================================


def _kanonische_feldnamen() -> set[str]:
    """Alle gültigen Schlüssel in einem `verbrauch_daten`-JSON.

    Drei Quellen, alle aus `core/field_definitions` (der Feld-SoT):
      - `ALLE_MONATSDATEN_FELDNAMEN` — Anlage-weite Zählerfelder
      - `INVESTITION_FELDER` — Felder je Investitionstyp (rekursiv, weil
        `sonstiges` nach Kategorie verschachtelt ist)
      - `LEGACY_FELDNAMEN` — alte Schreibweisen; sie zu LESEN ist legitim
        (Rückwärtskompatibilität, vgl. `resolve_legacy_key`)
    """
    aus_investitionen: set[str] = set()

    def sammle(knoten) -> None:
        if isinstance(knoten, list):
            for eintrag in knoten:
                if isinstance(eintrag, dict) and "feld" in eintrag:
                    aus_investitionen.add(eintrag["feld"])
        elif isinstance(knoten, dict):
            for wert in knoten.values():
                sammle(wert)

    sammle(fd.INVESTITION_FELDER)
    return (
        set(fd.ALLE_MONATSDATEN_FELDNAMEN)
        | aus_investitionen
        | set(fd.LEGACY_FELDNAMEN)
    )


# Klassifizierte Baseline (A14, Reichweite erweitert A25/2026-07-27): Schlüssel,
# die bewusst NICHT in `field_definitions` stehen, weil sie keine Messfelder
# sind. Beide sind geprüft und dokumentiert — kein Bug, keine Nachziehschuld.
# Die A25-Erweiterung auf Subscript- und Dict-Literal-Form hat **keine dritte
# Ausnahme** nötig gemacht: alle 18 Schreib- und 8 Lese-Subscripts sowie alle 6
# Dict-Literal-Schlüssel im Baum stehen im Kanon, bis auf `sonstige_positionen`.
#
#   sonstige_positionen  — LISTE von Sonderposten-Dicts, kein Skalar-Feld.
#                          `field_definitions` beschreibt Eingabefelder mit
#                          Einheit/Label; eine Positionsliste hat beides nicht.
#                          Gelesen in
#                          api/routes/monatsabschluss/views.py::baue_investition_status
#                          und utils/sonstige_positionen.py:72, geschrieben in
#                          api/routes/import_export/demo_data.py:445/449/454.
#   sonderkosten_notiz   — FREITEXT zur Sonderkosten-Zeile, kein Messwert.
#                          Gelesen in utils/sonstige_positionen.py:76.
#
# Wer hier etwas hinzufügt, dokumentiert im Klartext WARUM der Schlüssel kein
# Feld ist. Ein neues Messfeld gehört nach `field_definitions`, nicht hierher
# (dort hängen Wizard, CSV-Template, Import-Mapping und Hilfetexte dran).
P6_BASELINE_AUSNAHMEN: frozenset[str] = frozenset(
    {"sonstige_positionen", "sonderkosten_notiz"}
)


def _p6_entpacke_or_leer(knoten: ast.AST) -> ast.AST:
    """`(x or {})` → `x`; alles andere unverändert.

    Die Form `(imd.verbrauch_daten or {}).get(…)` ist im Bestand häufig; ohne
    dieses Entpacken sähe der Wächter einen Großteil der Stellen nicht.
    """
    if isinstance(knoten, ast.BoolOp) and isinstance(knoten.op, ast.Or):
        if len(knoten.values) == 2:
            rechts = knoten.values[1]
            if isinstance(rechts, ast.Dict) and not rechts.keys:
                return knoten.values[0]
    return knoten


def _ist_verbrauch_daten(knoten: ast.AST) -> bool:
    """Hält dieser Ausdruck DIREKT ein `verbrauch_daten`-JSON?

    Erfasst die im Bestand vorkommenden Formen — `imd.verbrauch_daten`,
    `(imd.verbrauch_daten or {})`, die lokale Variable `verbrauch_daten` und
    die **präfigierte** lokale Variable `eauto_verbrauch_daten` (Suffix-Regel).
    Das Suffix ist nicht kosmetisch: 5 der 18 Schreibstellen des Bestands
    (`api/routes/import_export/demo_data.py:441-454`) hängen ausschließlich
    daran, das Dict wandert dort unverändert in `_add_demo_imd`.

    **Bewusst DIREKT statt Teilbaum-Suche (A25):** die Vorgänger-Fassung lief
    mit `ast.walk` über den ganzen Ausdruck vor dem `.get` und hätte damit auch
    `berechne_sonstige_summen(verbrauch_daten)["netto_euro"]`
    (`utils/sonstige_positionen.py:113`) getroffen — ein ABGELEITETES Dict mit
    eigenen Schlüsseln, kein `verbrauch_daten`. Beim `.get()`-Zweig war das
    folgenlos (beide Fassungen erfassen dort dieselben 32 Stellen, gemessen);
    mit dem neuen Subscript-Zweig wäre daraus eine Falschmeldung geworden, die
    nur eine unberechtigte dritte Baseline-Ausnahme (`netto_euro`) hätte
    stillstellen können. Dieselbe enge Empfänger-Form wie bei P3-b (E11).
    """
    entpackt = _p6_entpacke_or_leer(knoten)
    if isinstance(entpackt, ast.Attribute):
        name = entpackt.attr
    elif isinstance(entpackt, ast.Name):
        name = entpackt.id
    else:
        return False
    return name == "verbrauch_daten" or name.endswith("_verbrauch_daten")


def _verbrauch_daten_zugriffe() -> list[tuple[str, str]]:
    """Alle Literal-Schlüssel auf einem `verbrauch_daten`-JSON als `(ort, schlüssel)`.

    Drei Formen, seit A25 alle drei (vorher nur die erste):

      - `…verbrauch_daten.get("literal")` — der Lesepfad, 32 Stellen.
      - `…verbrauch_daten["literal"]` — Subscript, **Lesen und Schreiben**
        (Entscheidung E13: eine Regel statt einer Fallunterscheidung). Der alte
        ADR-Satz „beim Lesen wirft ein fehlender Schlüssel `KeyError`, also laut
        statt still `0`" trägt nur, solange die Stelle nicht in einem
        `try/except` sitzt — und das prüft niemand nach. Bestand: 18 schreibend
        (`import_export/helpers.py`, `import_export/demo_data.py`), 8 lesend
        (`custom_import/apply.py`, `monatsabschluss/views.py`,
        `utils/sonstige_positionen.py`).
      - `…verbrauch_daten = {"literal": …}` — Dict-Literal bei Zuweisung
        (Entscheidung E14). Es ist die naheliegendste Umgehung der
        Subscript-Regel; bei P3-a war genau die nicht abgedeckte Form
        (`getattr`) die Stelle, an der ein Defekt durchfiel. Bestand: 6
        Schlüssel an 2 Zuweisungen, alle im Kanon.

    Die Schreibseite ist der schärfere Fall: ein Tippfehler in
    `verbrauch_daten["typo_kwh"] = …` wirft nichts, sondern legt einen Schlüssel
    an, den kein Leser liest — der korrekt lesende Aufrufer bekommt still `0`.
    """
    treffer: list[tuple[str, str]] = []

    def nimm(pfad: Path, ort_knoten: ast.AST, schluessel_knoten: ast.AST) -> None:
        if isinstance(schluessel_knoten, ast.Constant) and isinstance(
            schluessel_knoten.value, str
        ):
            treffer.append((_ort(pfad, ort_knoten), schluessel_knoten.value))
        # `.get(KONSTANTE)` bzw. ein berechneter Schlüssel ist die gewünschte
        # Form — dort kann kein Tippfehler still durchrutschen.

    for pfad, baum in _quelldateien():
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Call):
                funktion = knoten.func
                if not (isinstance(funktion, ast.Attribute) and funktion.attr == "get"):
                    continue
                if not knoten.args:
                    continue
                if not _ist_verbrauch_daten(funktion.value):
                    continue
                nimm(pfad, knoten, knoten.args[0])

            elif isinstance(knoten, ast.Subscript):
                # Beide `ctx` — Load wie Store (E13).
                if not _ist_verbrauch_daten(knoten.value):
                    continue
                nimm(pfad, knoten, knoten.slice)

            elif isinstance(knoten, (ast.Assign, ast.AnnAssign)):
                ziele = (
                    knoten.targets if isinstance(knoten, ast.Assign) else [knoten.target]
                )
                if not any(_ist_verbrauch_daten(ziel) for ziel in ziele):
                    continue
                wert = getattr(knoten, "value", None)
                if not isinstance(wert, ast.Dict):
                    continue
                for schluessel_knoten in wert.keys:
                    # Ort = die Schlüsselzeile, nicht die Zuweisung: mehrzeilige
                    # Dict-Literale sind der Normalfall.
                    if schluessel_knoten is not None:
                        nimm(pfad, schluessel_knoten, schluessel_knoten)

    return treffer


def test_p6_verbrauch_daten_schluessel_stehen_in_der_feld_sot():
    """Jeder Literal-Schlüssel auf `verbrauch_daten` muss ein bekanntes Feld sein.

    Verhindert den N38-/N59-Mechanismus: falscher Schlüssel → still `0` → `0`
    liest sich als „keine Daten" → der Fehler fällt jahrelang nicht auf. Seit
    A25 auf der **Schreibseite** genauso wie beim Lesen — dort ist die stille
    Null sogar zwangsläufig, weil der falsch geschriebene Schlüssel nie gelesen
    und der richtig gelesene nie geschrieben wird.
    """
    kanon = _kanonische_feldnamen()
    unbekannt = [
        (ort, schluessel)
        for ort, schluessel in _verbrauch_daten_zugriffe()
        if schluessel not in kanon and schluessel not in P6_BASELINE_AUSNAHMEN
    ]

    assert not unbekannt, (
        "Unbekannte verbrauch_daten-Schlüssel — ein Tippfehler liefert hier still 0, "
        "und 0 sieht aus wie „keine Daten“ (N38-Mechanismus):\n"
        + "\n".join(f"  {ort} → {schluessel!r}" for ort, schluessel in unbekannt)
        + "\n\nEntweder das Feld nach core/field_definitions aufnehmen (dort hängen "
        "Wizard, CSV-Template, Import-Mapping und Hilfetexte dran) — oder, wenn es "
        "kein Messfeld ist, mit Klartext-Begründung in P6_BASELINE_AUSNAHMEN."
    )


def test_p6_baseline_ausnahmen_sind_noch_belegt():
    """Die Baseline darf nicht über ihre Fundstellen hinaus wachsen.

    Wird eine Ausnahme im Produktivcode entfernt, muss sie auch hier raus —
    sonst deckt sie irgendwann einen echten neuen Treffer mit demselben Namen.
    """
    gelesen = {schluessel for _, schluessel in _verbrauch_daten_zugriffe()}
    verwaist = P6_BASELINE_AUSNAHMEN - gelesen

    assert not verwaist, (
        f"Baseline-Ausnahmen ohne Fundstelle: {sorted(verwaist)}. "
        "Der Zugriff ist weg — den Eintrag aus P6_BASELINE_AUSNAHMEN entfernen."
    )


# ============================================================================
# P3 — Zuordnungs-SoT: keine Direktaufrufe von _distribute_by_param (N48)
# ============================================================================

# `_distribute_by_param` verteilt blind nach Parameter. `_mapped_or_distribute`
# prüft davor die explizite Feld→Investition-Zuordnung und verteilt nur, wenn
# keine existiert. Beide leben in derselben Datei; ein Aufruf von außen greift
# also immer an der Zuordnung vorbei. Genau das war #352 (`0a08cca6`).
N48_DEFINITIONS_MODUL = "backend/api/routes/connector.py"

# Klassifizierte Baseline (A14, Stand 2026-07-26): **leer**. Seit `0a08cca6`
# gibt es außerhalb des Definitions-Moduls keinen Aufrufer mehr — der Wächter
# hält diesen Zustand, er dokumentiert keine Altlast.
N48_BASELINE_AUSNAHMEN: frozenset[str] = frozenset()


def test_p3_distribute_by_param_nur_ueber_die_zuordnungs_sot():
    """`_distribute_by_param` darf nur aus seinem eigenen Modul aufgerufen werden.

    Erfasst auch den Import (`from … import _distribute_by_param`), weil ein
    Aufruf über einen lokalen Alias sonst durchrutschte.
    """
    verstoesse: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul == N48_DEFINITIONS_MODUL or modul in N48_BASELINE_AUSNAHMEN:
            continue
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Call):
                funktion = knoten.func
                name = (
                    funktion.id
                    if isinstance(funktion, ast.Name)
                    else funktion.attr
                    if isinstance(funktion, ast.Attribute)
                    else None
                )
                if name == "_distribute_by_param":
                    verstoesse.append(f"  {_ort(pfad, knoten)} — Direktaufruf")
            elif isinstance(knoten, ast.ImportFrom):
                for alias in knoten.names:
                    if alias.name == "_distribute_by_param":
                        verstoesse.append(f"  {_ort(pfad, knoten)} — Import")

    assert not verstoesse, (
        "Direktaufruf/Import von _distribute_by_param außerhalb von "
        f"{N48_DEFINITIONS_MODUL}:\n" + "\n".join(verstoesse) + "\n\n"
        "Das übergeht die explizite Feld→Investition-Zuordnung und verteilt "
        "stattdessen nach kWp/Kapazität (#352). Stattdessen "
        "_mapped_or_distribute(field_inv_map, kategorie, kandidaten, total, param_key) "
        "verwenden — die verteilt nur, wenn keine Zuordnung existiert."
    )


def test_p3_zuordnungs_sot_existiert_noch():
    """Gegenprobe: der Wächter oben wäre wertlos, wenn die SoT umbenannt würde.

    Ohne diese Prüfung wird das Gate still grün, sobald `_distribute_by_param`
    oder `_mapped_or_distribute` heißt wie etwas anderes.
    """
    quelle = (_BACKEND / "api/routes/connector.py").read_text()
    baum = ast.parse(quelle)
    definiert = {
        knoten.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    for erwartet in ("_distribute_by_param", "_mapped_or_distribute"):
        assert erwartet in definiert, (
            f"{erwartet} existiert nicht mehr in {N48_DEFINITIONS_MODUL}. "
            "Wurde umbenannt oder verschoben? Dann diesen Wächter mitziehen — "
            "sonst prüft er ab jetzt nichts mehr."
        )


# ============================================================================
# P5 — Auswahl der aktiven PVGIS-Prognose nur über den Auswahl-SoT
# ============================================================================

# Der SoT: `services/prognose_auswahl.py`. Alles andere liest die aktive Prognose
# über `lade_aktive_prognose` / `lade_aktive_prognose_sync` /
# `lade_aktive_monatsprognosen` — nie über eine eigene Query.
P5_SOT_MODUL = "backend/services/prognose_auswahl.py"

# Klassifizierte Baseline (A17): die einzigen Module, die `ist_aktiv` legitim
# selbst anfassen. Beide SETZEN das Flag oder listen es, sie WÄHLEN keinen Wert
# damit aus — das ist die Grenze, die dieser Wächter zieht.
#
#   api/routes/pvgis.py
#       Verwaltungs-/Schreibpfad: beim Neu-Abrufen die alten deaktivieren, beim
#       Aktivieren umschalten, alle Prognosen listen. Hier ENTSTEHT der
#       Nutzerwille, den der SoT anschließend liest.
#   api/routes/import_export/json_operations.py
#       Export (alle Prognosen inkl. Flag) und Import (normalisiert die Datei auf
#       genau eine aktive, s. `tests/test_wurzelmuster_p5_invariante.py`).
#   api/routes/import_export/demo_data.py
#       Legt Demo-Prognosen an — Schreibpfad.
#
# Wer hier etwas hinzufügt, begründet im Klartext, warum die Stelle das Flag
# SETZT statt einen Wert damit AUSZUWÄHLEN. Ein Lesepfad gehört nicht hierher,
# sondern auf den Helper.
P5_BASELINE_AUSNAHMEN: frozenset[str] = frozenset({
    "backend/api/routes/pvgis.py",
    "backend/api/routes/import_export/json_operations.py",
    "backend/api/routes/import_export/demo_data.py",
})

# Der Modellname und seine im Bestand vorkommenden Import-Aliase.
_PVGIS_MODELL_NAMEN = ("PVGISPrognose", "PVGISPrognoseModel")


def _pvgis_ist_aktiv_zugriffe() -> list[str]:
    """Alle `<PVGISPrognose|Alias>.ist_aktiv`-Zugriffe außerhalb von SoT/Baseline."""
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul == P5_SOT_MODUL or modul in P5_BASELINE_AUSNAHMEN:
            continue
        for knoten in ast.walk(baum):
            if not (isinstance(knoten, ast.Attribute) and knoten.attr == "ist_aktiv"):
                continue
            ziel = knoten.value
            name = ziel.id if isinstance(ziel, ast.Name) else None
            if name in _PVGIS_MODELL_NAMEN:
                treffer.append(_ort(pfad, knoten))
    return treffer


def test_p5_aktive_prognose_nur_ueber_den_auswahl_sot():
    """Kein Lesepfad darf die Auswahlregel selbst formulieren.

    Baseline 0 seit A17. Der Wächter verhindert nicht „irgendeine Query", sondern
    genau die Wiederholung der REGEL: sobald ein Modul `PVGISPrognose.ist_aktiv`
    in ein eigenes `select`/`filter` schreibt, entscheidet es selbst über
    Tiebreak und `limit` — und dort entstanden alle 6 Abweichungen.
    """
    verstoesse = _pvgis_ist_aktiv_zugriffe()

    assert not verstoesse, (
        "Eigene Auswahl der aktiven PVGIS-Prognose außerhalb von "
        f"{P5_SOT_MODUL}:\n" + "\n".join(f"  {ort}" for ort in verstoesse) + "\n\n"
        "Stattdessen `lade_aktive_prognose(db, anlage_id)` (async), "
        "`lade_aktive_prognose_sync(db, anlage_id)` oder — für die normalisierten "
        "Monatszeilen — `lade_aktive_monatsprognosen(db, anlage_id, monat=…)` aus "
        "backend/services/prognose_auswahl.py verwenden. Wer das Flag SETZT statt "
        "damit auszuwählen, gehört mit Begründung in P5_BASELINE_AUSNAHMEN."
    )


def test_p5_auswahl_sot_traegt_die_regel_noch():
    """Gegenprobe: der Wächter wäre wertlos, wenn der SoT die Regel verliert.

    Ohne diese Prüfung wird das Gate still grün, sobald jemand im Helper das
    `limit(1)` oder das `order_by(abgerufen_am.desc())` entfernt — dann gilt
    zwar noch „nur eine Stelle", aber nicht mehr „die richtige Regel".
    """
    quelle = (_BACKEND / "services/prognose_auswahl.py").read_text()
    baum = ast.parse(quelle)

    definiert = {
        knoten.name
        for knoten in ast.walk(baum)
        if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    for erwartet in (
        "aktive_prognose_query",
        "lade_aktive_prognose",
        "lade_aktive_prognose_sync",
        "lade_aktive_monatsprognosen",
    ):
        assert erwartet in definiert, (
            f"{erwartet} existiert nicht mehr in {P5_SOT_MODUL} — umbenannt oder "
            "verschoben? Dann diesen Wächter mitziehen, sonst prüft er nichts mehr."
        )

    for bestandteil, bedeutung in (
        ("ist_aktiv.is_(True)", "der Aktiv-Filter (Nutzerwille)"),
        ("abgerufen_am.desc()", "der Tiebreak „zuletzt abgerufene“"),
        (".limit(1)", "die Absicherung gegen verletzte Invarianten"),
    ):
        assert bestandteil in quelle, (
            f"{bestandteil} fehlt im Auswahl-SoT — {bedeutung} ist damit weg. "
            "Genau diese drei Bestandteile sind die Regel P5; ohne sie ist der "
            "Wächter oben ein grünes Gate über einem offenen Bug."
        )


# ============================================================================
# P3-a — Investitions-Kennwerte nur über den SoT-Helper (die #229-Klasse)
# ============================================================================

# Der SoT: `core/investition_kennwerte.py` mit `get_pv_kwp` / `get_bkw_kwp` /
# `get_erzeuger_kwp`. Jeder liest erst die Spalte, dann das `parameter`-JSON.
P3A_SOT_MODUL = "backend/core/investition_kennwerte.py"

# Die bewachten Attributnamen als Konstante, nicht als Literal im Prüfcode:
# eine Erweiterung auf `neigung_grad` / `ausrichtung` ist damit ein
# Listeneintrag plus Allowlist, kein Neubau. Bewusst **nicht** in A24 gemacht —
# `get_pv_neigung` defaultet auf 35°, `get_pv_azimut` auf Süd, und beide können
# „fehlt" nicht von „gepflegt" unterscheiden. Eine blanke Migration der
# Anzeige-Stellen machte aus einem heute korrekt leeren Feld eine erfundene
# Zahl (Befund-Sweep §5.5); das braucht eine eigene Erhebung mit eigener
# Vorfrage (default-freie Helper-Variante?).
P3A_KENNWERT_ATTRIBUTE: frozenset[str] = frozenset({"leistung_kwp"})

# Dieselben Kennwerte als SCHLÜSSEL im `parameter`-JSON. Zwei Namen, weil die
# #229-Datenlage historisch zwei Konventionen kennt und der SoT-Helper deshalb
# BEIDE liest (`core/investition_kennwerte.py::KWP_PARAM_KEYS`): `kwp` ist der
# Legacy-Schlüssel der Bestandsdaten, `leistung_kwp` der kanonische (namensgleich
# mit der Spalte). Wer nur einen von beiden selbst liest, baut genau den halben
# Lesepfad nach, an dem N59 entstanden ist.
#
# ⚠ Die Liste ist die SCHLÜSSEL-Seite, `P3A_KENNWERT_ATTRIBUTE` die Spalten-Seite.
# Sie sind bewusst getrennt: eine Erweiterung auf `neigung_grad` beträfe nur die
# JSON-Seite (es gibt keine Spalte dafür).
P3A_KENNWERT_JSON_SCHLUESSEL: frozenset[str] = frozenset({"kwp", "leistung_kwp"})

# Empfänger-Namen, die außerhalb der Regel stehen. Keine Typinferenz — dieselbe
# bewusste Grenze, die der P5-Wächter mit seiner Modellnamen-Liste zieht.
#
#   anlage       Die ANLAGE hat kein `parameter`-JSON. Es gibt dort keinen
#                „effektiven Wert", von dem die Spalte abwiche — `anlage.leistung_kwp`
#                IST der Wert (und der Vergleichsmaßstab, gegen den die Summe der
#                Investitionen geprüft wird). 40 Zugriffe, alle außerhalb von P3-a.
#   Investition  Der Spaltenausdruck in `select()/where()/order_by()` liest keinen
#                Wert, sondern benennt eine Spalte. Heute gibt es **null** solcher
#                Stellen; der Eintrag hält die leere Kategorie offen, damit ein
#                künftiges `.where(Investition.leistung_kwp > 0)` nicht falsch
#                anschlägt.
P3A_ERLAUBTE_EMPFAENGER: frozenset[str] = frozenset({"anlage", "Investition"})

# Klassifizierte Baseline (A24-3, Stand 2026-07-27): 6 Einträge, jeder eine
# Stelle, die das Muster SETZT statt es zu verletzen (ADR-002 Pflicht Nr. 2).
# Form: `Modul::Empfängername` — feiner als die Modul-Granularität des
# P5-Wächters, weil `pvgis.py` beide Sorten enthält (10 migrierte Investitions-
# Zugriffe **und** die Response-Objekte der gespeicherten Prognose). `Modul`
# allein stellt das ganze Modul frei und ist nur für den SoT selbst zulässig.
#
# Ein Lesepfad, der den effektiven Wert braucht, gehört NIE hierher, sondern auf
# `get_pv_kwp` / `get_bkw_kwp` / `get_erzeuger_kwp`.
P3A_BASELINE_AUSNAHMEN: frozenset[str] = frozenset({
    # Spaltendefinition und `__repr__` des Anlage-Modells selbst.
    "backend/models/anlage.py::self",
    # `m` ist ein Feld der PvModul-DATACLASS (`module: list[PvModul]`), kein
    # ORM-Objekt; der Aufrufer füllt es — und zwar bereits über den Helper.
    "backend/core/berechnungen/pv_verteilung.py::m",
    # `prog_modul` läuft über `prognose.module`, also über PVModulPrognose-
    # Pydantic-Objekte einer gespeicherten Prognose, nicht über Investitionen.
    # Die Schleifenvariable heißt seit A24-2 bewusst anders als die 9
    # Investitions-Schleifen derselben Datei, damit die zwei Bedeutungen
    # auseinandergehalten werden.
    "backend/api/routes/pvgis.py::prog_modul",
    # Der Export spiegelt die ROHSPALTE: `InvestitionExport` schreibt Feld für
    # Feld, und der Import liest Feld für Feld in dieselbe Spalte zurück
    # (Z. 377 ↔ Z. 640). Der effektive Wert würde beim Re-Import in eine bis
    # dahin NULL-Spalte wandern — der Export VERÄNDERTE die Daten, statt sie zu
    # spiegeln.
    "backend/api/routes/import_export/json_operations.py::inv",
    # Typgeschützter Rohspalten-Zweig: `Investition.leistung_kwp` trägt für
    # `speicher` kWh und für `wechselrichter` kW (AC) — dort ist die PV-Semantik
    # der Helper schlicht die falsche Größe (Befund-Sweep N-G). Der Erzeuger-
    # Zweig derselben Stelle läuft über `get_erzeuger_kwp`; A24-2 hat beide
    # Builder auf je EINEN kommentierten Rohzugriff gebündelt.
    "backend/services/pdf/builders/anlagendokumentation.py::inv",
    "backend/services/pdf/builders/jahresbericht.py::i",
    # A26/N106: `self` ist hier das **Pydantic-Response-Schema**
    # `InvestitionResponse`, nicht das ORM-Objekt — genau der falsch-positive
    # Fall, den die Grenze (a) der P3-a-Zeile vorhergesagt hat („jedes neue
    # Response-Schema mit einem `leistung_kwp`-Feld"). Die Stelle IST der
    # Erzeuger dieses Kennwerts: `leistung_kwp_effektiv` liest den Rohwert, um
    # ihn bei Erzeugern über `get_erzeuger_kwp` zu heilen und bei allen anderen
    # Typen (Mehrzweckfeld N-G: Speicher = kWh, WR = kW AC) unverändert
    # durchzureichen. Ein Helper-Aufruf statt des Rohzugriffs wäre hier zirkulär.
    # Vorlage 5 (18.09.2026): die Response-Klasse zog aus crud.py nach schemas.py.
    "backend/api/routes/investitionen/schemas.py::self",
    # Der SoT selbst — er IST der Spalten-Fallback und liest sie per `getattr`.
    # Als einziger Eintrag ganzes Modul statt `Modul::Empfänger`.
    P3A_SOT_MODUL,
})


def _p3a_empfaengername(knoten: ast.AST) -> str:
    """Empfänger-Name eines Zugriffs — oder eine Typmarke, wenn es keiner ist.

    `anlagen[0].leistung_kwp`, `self.anlage.leistung_kwp` und
    `lade_inv().leistung_kwp` liefern `<Subscript>` / `<Attribute>` / `<Call>`;
    diese Marken matchen keinen Allowlist-Eintrag und gelten damit als Verstoß.
    Das ist Absicht: genau diese Formen hebelten die Namensheuristik aus. Heute
    existiert keine einzige davon (gemessen) — fail-loud kostet also nichts und
    erzwingt eine Entscheidung, statt sie stillschweigend durchzulassen.
    """
    return knoten.id if isinstance(knoten, ast.Name) else f"<{type(knoten).__name__}>"


def _p3a_liest_parameter(knoten: ast.AST) -> bool:
    """Greift dieser Ausdruck irgendwo auf `…parameter` zu?

    Beide Schreibweisen, weil der Bestand beide kennt: `inv.parameter` als
    Attribut und `getattr(inv, "parameter", None)` als Aufruf — genau die
    Doppelform, die den Attribut-Wächter oben schon einmal unterlaufen hat
    (`co2_amortisation.py`, s. `test_p3a_..._nicht_per_getattr_umgehen`).
    """
    for k in ast.walk(knoten):
        if isinstance(k, ast.Attribute) and k.attr == "parameter":
            return True
        if (
            isinstance(k, ast.Call)
            and isinstance(k.func, ast.Name)
            and k.func.id == "getattr"
            and len(k.args) >= 2
            and isinstance(k.args[1], ast.Constant)
            and k.args[1].value == "parameter"
        ):
            return True
    return False


def _p3a_parameter_namen(baum: ast.Module) -> set[str]:
    """Namen, die im Modul aus einem `parameter`-Zugriff belegt werden.

    `params = inv.parameter or {}` und danach `params.get("kwp")` ist die Form,
    die der SoT-Helper selbst benutzt — und damit die naheliegendste Art, einen
    Wächter zu unterlaufen, der nur `inv.parameter.get(...)` in EINEM Ausdruck
    sucht. Modulweit statt funktionsweit: gröber, aber es gibt keine zweite
    Bedeutung von `params` im Baum, und die Gegenrichtung (ein Treffer zu viel)
    ist hier die harmlose.
    """
    namen: set[str] = set()
    for k in ast.walk(baum):
        if isinstance(k, ast.Assign) and _p3a_liest_parameter(k.value):
            namen.update(z.id for z in k.targets if isinstance(z, ast.Name))
        elif (
            isinstance(k, ast.AnnAssign)
            and k.value is not None
            and isinstance(k.target, ast.Name)
            and _p3a_liest_parameter(k.value)
        ):
            namen.add(k.target.id)
    return namen


def _p3a_wurzelname(knoten: ast.AST) -> str:
    """Der Name ganz links im Zugriffsausdruck — `inv` aus `inv.parameter`.

    Für die Allowlist ist der Empfänger des JSON-Zugriffs (`inv.parameter`)
    nutzlos, weil er immer `<Attribute>` hieße; gebraucht wird das Objekt, dem
    das JSON gehört. Fällt kein Name an (`lade_inv().parameter`), bleibt die
    Typmarke aus `_p3a_empfaengername` — fail-loud, wie bei der Attributform.
    """
    while isinstance(knoten, (ast.Attribute, ast.Subscript)):
        knoten = knoten.value
    if isinstance(knoten, ast.Call):
        if (
            isinstance(knoten.func, ast.Name)
            and knoten.func.id == "getattr"
            and knoten.args
        ):
            return _p3a_wurzelname(knoten.args[0])
        return _p3a_empfaengername(knoten)
    if isinstance(knoten, ast.BoolOp) and knoten.values:
        return _p3a_wurzelname(knoten.values[0])
    return _p3a_empfaengername(knoten)


def _p3a_fundstellen() -> list[tuple[str, str, str, str]]:
    """Alle Kennwert-Lesezugriffe als `(ort, form, modul, empfänger)`.

    Drei Formen, weil jede einzelne allein den Wächter still grün ließe:
      - `inv.leistung_kwp`               → `ast.Attribute` mit `ast.Load`
      - `getattr(inv, "leistung_kwp")`   → `ast.Call`; der Attributname steht als
        STRING da, ein Attribut-Wächter sieht ihn gar nicht.
      - `inv.parameter.get("leistung_kwp")` → `ast.Call` auf dem Attribut **`get`**;
        auch hier steht der Kennwert als String da. Das war N-177: der Wächter
        prüfte `knoten.attr` gegen `{"leistung_kwp"}`, und dieser Knoten heißt
        `get`. Die #229-Klasse hat aber genau ZWEI Hälften — Spalte und JSON —,
        und nur die eine war bewacht. Die Subscript-Form (`inv.parameter["kwp"]`)
        zählt mit, sonst wäre die Lücke nur verschoben.
    """
    treffer: list[tuple[str, str, str, str]] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        param_namen = _p3a_parameter_namen(baum)

        def _ist_parameter_quelle(knoten: ast.AST) -> bool:
            return _p3a_liest_parameter(knoten) or (
                isinstance(knoten, ast.Name) and knoten.id in param_namen
            )

        for knoten in ast.walk(baum):
            json_ziel: ast.AST | None = None
            if (
                isinstance(knoten, ast.Call)
                and isinstance(knoten.func, ast.Attribute)
                and knoten.func.attr == "get"
                and knoten.args
                and isinstance(knoten.args[0], ast.Constant)
                and knoten.args[0].value in P3A_KENNWERT_JSON_SCHLUESSEL
            ):
                json_ziel = knoten.func.value
            elif (
                isinstance(knoten, ast.Subscript)
                and isinstance(knoten.slice, ast.Constant)
                and knoten.slice.value in P3A_KENNWERT_JSON_SCHLUESSEL
            ):
                json_ziel = knoten.value
            if json_ziel is not None and _ist_parameter_quelle(json_ziel):
                treffer.append(
                    (
                        _ort(pfad, knoten),
                        "parameter-JSON",
                        modul,
                        _p3a_wurzelname(json_ziel),
                    )
                )
                continue
            if isinstance(knoten, ast.Attribute):
                # Schreibzugriffe (`ast.Store`) sind legitim — der Schreibpfad
                # läuft über `model_dump`/`setattr` in `crud.py`. Heute existiert
                # ohnehin kein einziger (gemessen).
                if knoten.attr in P3A_KENNWERT_ATTRIBUTE and isinstance(
                    knoten.ctx, ast.Load
                ):
                    treffer.append(
                        (
                            _ort(pfad, knoten),
                            "Attributzugriff",
                            modul,
                            _p3a_empfaengername(knoten.value),
                        )
                    )
            elif isinstance(knoten, ast.Call):
                funktion = knoten.func
                if not (isinstance(funktion, ast.Name) and funktion.id == "getattr"):
                    continue
                if len(knoten.args) < 2:
                    continue
                attribut = knoten.args[1]
                if not (
                    isinstance(attribut, ast.Constant)
                    and attribut.value in P3A_KENNWERT_ATTRIBUTE
                ):
                    continue
                treffer.append(
                    (
                        _ort(pfad, knoten),
                        "getattr",
                        modul,
                        _p3a_empfaengername(knoten.args[0]),
                    )
                )
    return treffer


def _p3a_verstoesse(form: str) -> list[str]:
    """Fundstellen einer Form, die weder Allowlist noch Empfänger-Regel deckt.

    Die Meldung nennt den Allowlist-Schlüssel `modul::empfaenger` mit, damit ein
    bewusst freigestellter Fall ohne Nachschlagen eingetragen werden kann.
    """
    return [
        f"  {ort} — {form} auf {empfaenger!r}  (Allowlist-Schlüssel: {modul}::{empfaenger})"
        for ort, gefundene_form, modul, empfaenger in _p3a_fundstellen()
        if gefundene_form == form
        and modul not in P3A_BASELINE_AUSNAHMEN
        and f"{modul}::{empfaenger}" not in P3A_BASELINE_AUSNAHMEN
        and empfaenger not in P3A_ERLAUBTE_EMPFAENGER
    ]


_P3A_HINWEIS = (
    "\n\nStattdessen aus backend/core/investition_kennwerte.py lesen: "
    "`get_pv_kwp(inv)` (PV-Modul), `get_bkw_kwp(inv)` (Balkonkraftwerk) oder "
    "`get_erzeuger_kwp(inv)` (Typ-Dispatcher für Σ über beide). Die Spalte allein "
    "liefert bei einer nur im `parameter`-JSON gepflegten Nennleistung still 0 — "
    "das ist die #229-Klasse (N52, N66).\n"
    "Wer bewusst die ROHSPALTE will (Export-Spiegelung) oder gar keine Investition "
    "liest (Anlage, Dataclass, Pydantic-Response), trägt sich mit Klartext-"
    "Begründung in P3A_BASELINE_AUSNAHMEN ein — Form `modul.py::empfaenger`."
)


def test_p3a_investitions_kwp_nur_ueber_den_sot_helper():
    """Kein direkter Attributzugriff auf einen Investitions-Kennwert.

    Baseline 0 seit A24-2 (47 Zugriffe im Baum: 40 auf `anlage`, 7 in der
    Allowlist — der siebte kam mit A26 dazu, dem Response-Schema, das den
    effektiven Kennwert erzeugt). Der Wächter prüft **Form, nicht Wert** und
    kann den Empfänger nicht typisieren — ein Empfänger, der `anlage` heißt,
    aber eine Investition hält, ist per Konstruktion falsch-negativ.

    Er endet an der **API-Grenze**: was der Client mit der Antwort macht, sieht
    er nicht. Diese Hälfte deckt seit A26 `frontend/scripts/check-kennwert-roh.mjs`.
    """
    verstoesse = _p3a_verstoesse("Attributzugriff")

    assert not verstoesse, (
        "Direkter Attributzugriff auf einen Investitions-Kennwert (P3-a):\n"
        + "\n".join(verstoesse)
        + _P3A_HINWEIS
    )


def test_p3a_investitions_kwp_nicht_per_getattr_umgehen():
    """Dieselbe Regel für die `getattr`-Form — sonst ist der Wächter trivial zu
    unterlaufen.

    Kein optionaler Zweig: `core/berechnungen/co2_amortisation.py:79` las
    `getattr(inv, "leistung_kwp", None) or 0` und tauchte deshalb in **keiner**
    Erhebungszahl auf — weder im Grep noch im Attribut-AST. Ohne diesen Test
    bliebe der Wächter grün, während eine Stelle unmigriert ist; genau den
    stillen Zustand schließt ADR-002 Pflicht Nr. 3 aus. Erschwerend: `getattr`
    ist die Form, die der SoT-Helper **selbst** benutzt — wer ihn kopiert, hätte
    den Wächter lautlos umgangen.

    Baseline: 3 Fundstellen, alle gedeckt — 2× Empfänger `anlage`
    (`services/snapshot/*aggregator.py`), 1× der Helper selbst.
    """
    verstoesse = _p3a_verstoesse("getattr")

    assert not verstoesse, (
        "Investitions-Kennwert per getattr gelesen — das umgeht den "
        "Attribut-Wächter (P3-a):\n" + "\n".join(verstoesse) + _P3A_HINWEIS
    )


def test_p3a_investitions_kwp_nicht_aus_dem_parameter_json_lesen():
    """Die zweite Hälfte der #229-Klasse: der Kennwert als JSON-Schlüssel.

    **N-177.** Der Attribut-Wächter oben prüft `knoten.attr` gegen
    `P3A_KENNWERT_ATTRIBUTE` — bei `inv.parameter.get("leistung_kwp")` heißt
    dieser Knoten aber `get`, der Kennwert steht als String im Argument. Der
    Wächter meldete also grün für genau die Form, die der SoT-Helper
    kapselt: die Nennleistung liegt je nach Herkunft in der **Spalte** ODER im
    **`parameter`-JSON**, und wer eine der beiden Seiten selbst liest, sieht bei
    der anderen still 0. Die Spalten-Seite war bewacht, die JSON-Seite nicht.

    Baseline **0** (gemessen 2026-08-23, ganzer Backend-Baum ohne `tests/`).
    Der SoT-Helper selbst fällt nicht darunter, weil er über
    `KWP_PARAM_KEYS` iteriert statt einen Schlüssel zu literalisieren — er
    bräuchte also nicht einmal seinen Allowlist-Eintrag (er hat ihn wegen der
    Spalten-Form).

    ⚠ **Grenze, wie bei den zwei Formen darüber:** ein Schlüssel, der als
    Variable oder Konstante hereinkommt (`params.get(schluessel)`), ist
    strukturell nicht von jedem anderen Dict-Zugriff zu unterscheiden. Der
    Wächter sieht Literale — dieselbe bewusste Grenze, die der Empfängername
    zieht.
    """
    verstoesse = _p3a_verstoesse("parameter-JSON")

    assert not verstoesse, (
        "Investitions-Kennwert direkt aus dem `parameter`-JSON gelesen — das ist "
        "die JSON-Hälfte der #229-Klasse (P3-a):\n"
        + "\n".join(verstoesse)
        + _P3A_HINWEIS
    )


def test_p3a_baseline_ausnahmen_sind_noch_belegt():
    """Die Baseline darf nicht über ihre Fundstellen hinaus wachsen.

    Verschwindet ein freigestellter Zugriff, muss der Eintrag mit — sonst deckt
    er später einen echten neuen Treffer mit demselben Empfängernamen (dieselbe
    Absicherung wie `test_p6_baseline_ausnahmen_sind_noch_belegt`).
    """
    belegt = set()
    for _, _, modul, empfaenger in _p3a_fundstellen():
        belegt.add(modul)
        belegt.add(f"{modul}::{empfaenger}")
    verwaist = P3A_BASELINE_AUSNAHMEN - belegt

    assert not verwaist, (
        f"Baseline-Ausnahmen ohne Fundstelle: {sorted(verwaist)}. "
        "Der Zugriff ist weg — den Eintrag aus P3A_BASELINE_AUSNAHMEN entfernen."
    )


def test_p3a_kennwert_sot_traegt_die_regel_noch():
    """Gegenprobe: der Wächter wäre wertlos, wenn der SoT entkernt würde.

    Ohne diese Prüfung wird das Gate still grün, sobald jemand aus `get_pv_kwp`
    den `parameter`-Fallback entfernt oder den Dispatcher auf `get_pv_kwp`
    verkürzt — dann gilt zwar noch „nur eine Stelle", aber nicht mehr „die
    richtige Regel", und der Wächter bewachte eine leere Regel.
    """
    quelle = (_BACKEND / "core/investition_kennwerte.py").read_text()
    baum = ast.parse(quelle)
    funktionen = {
        knoten.name: ast.unparse(knoten)
        for knoten in ast.walk(baum)
        if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef))
    }

    for name in ("get_pv_kwp", "get_bkw_kwp", "get_erzeuger_kwp"):
        assert name in funktionen, (
            f"{name} existiert nicht mehr in {P3A_SOT_MODUL} — umbenannt oder "
            "verschoben? Dann diesen Wächter mitziehen, sonst prüft er nichts mehr."
        )

    # Stufe 1+2: Spalte, dann die `parameter`-Keys aus dem Kanon.
    for bestandteil, bedeutung in (
        ("'leistung_kwp'", "die Spalten-Stufe"),
        ("KWP_PARAM_KEYS", "der `parameter`-JSON-Fallback (die #229-Datenlage)"),
    ):
        assert bestandteil in funktionen["get_pv_kwp"], (
            f"{bestandteil} fehlt in get_pv_kwp — {bedeutung} ist damit weg. "
            "Ohne beide Stufen liest der SoT dieselbe halbe Wahrheit wie die "
            "Stellen, die er ersetzt hat."
        )
    kwp_keys = ast.unparse(baum)
    for kanon_bestandteil in ("LEGACY_KWP_KEY", "PARAM_PV_MODULE['LEISTUNG_KWP']"):
        assert kanon_bestandteil in kwp_keys, (
            f"KWP_PARAM_KEYS bezieht {kanon_bestandteil} nicht mehr aus dem Kanon "
            "core/investition_parameter.py — ein Literal-Schlüssel daneben wäre "
            "genau der P3-b-Verstoß, den A24-1 aufgelöst hat."
        )

    # Stufe 3: die BKW-Formel — und zwar NACH den kWp-Stufen, sonst fällt ein
    # wie ein PV-Modul gepflegtes BKW auf 0.
    for bestandteil, bedeutung in (
        ("get_pv_kwp(", "die vorgelagerten kWp-Stufen (get_bkw_kwp ⊇ get_pv_kwp)"),
        ("PARAM_BALKONKRAFTWERK['LEISTUNG_WP']", "der Wp-Zweig"),
        ("PARAM_BALKONKRAFTWERK['ANZAHL']", "die Modul-Anzahl"),
        ("ANZAHL_LESE_DEFAULT", "der Lese-Default 1 (nicht die Formular-Vorbelegung 2)"),
    ):
        assert bestandteil in funktionen["get_bkw_kwp"], (
            f"{bestandteil} fehlt in get_bkw_kwp — {bedeutung} ist damit weg. "
            "Die acht erhobenen BKW-Varianten sind genau so entstanden."
        )

    for bestandteil in ("get_bkw_kwp(", "get_pv_kwp(", "BALKONKRAFTWERK"):
        assert bestandteil in funktionen["get_erzeuger_kwp"], (
            f"{bestandteil} fehlt in get_erzeuger_kwp — der Typ-Dispatcher "
            "unterscheidet BKW und PV-Modul nicht mehr. Dann schreibt jede "
            "Read-Site ihre eigene Fallunterscheidung, und die neunte Variante "
            "der BKW-Formel entsteht."
        )


# ============================================================================
# P3-b — Literal-Schlüssel im `parameter`-JSON gegen den Kanon (A27)
# ============================================================================

# Der Kanon: `core/investition_parameter.py`. Er wird **introspektiv** gelesen,
# nicht als Liste nachgebaut — ein neuer Schlüssel in einer `PARAM_<TYP>`-Map
# und sogar eine ganz neue `PARAM_<TYP>`-Map sind damit automatisch gültig, ohne
# dass jemand diesen Wächter anfassen muss (dasselbe Prinzip wie bei P6, der
# `field_definitions` liest statt eine Feldliste zu kopieren).
P3B_KANON_MODUL = "backend/core/investition_parameter.py"


def _p3b_kanon_maps() -> dict[str, dict[str, str]]:
    """Alle `PARAM_<TYP>`-Schlüsselmaps des Kanons (ohne die `_DEFAULTS`-Maps).

    Die `_DEFAULTS`-Maps bleiben bewusst draußen: dort stehen WERTE unter den
    kanonischen Schlüsseln, nicht Schlüsselnamen. Sie mit hineinzuziehen machte
    jeden Default-Wert zu einem gültigen Schlüssel.
    """
    return {
        name: getattr(ip, name)
        for name in dir(ip)
        if name.startswith("PARAM_")
        and not name.endswith("_DEFAULTS")
        and isinstance(getattr(ip, name), dict)
    }


def _p3b_kanon() -> set[str]:
    """Alle Schlüssel, die in einem `parameter`-JSON gelesen werden dürfen.

    Zwei Quellen:
      - die Werte aller `PARAM_<TYP>`-Maps — der gültige Kanon von heute
      - die **Schlüssel** von `LEGACY_PARAM_KEYS` — dokumentierte Altnamen.
        Sie zu LESEN ist legitim (Bestandsdaten, die die v3.25.0-Migration nicht
        erwischt hat; `kwp` wird sogar aktiv gelesen). Zu SCHREIBEN sind sie
        nicht — diese Grenze zieht dieser Wächter nicht, sie steht als Prosa im
        Kanon-Modul.
    """
    schluessel: set[str] = set()
    for karte in _p3b_kanon_maps().values():
        schluessel |= set(karte.values())
    return schluessel | set(ip.LEGACY_PARAM_KEYS)


# Klassifizierte Baseline (A27, Stand 2026-07-27): **leer**. 66 Literal-Zugriffe
# im Baum, alle 66 im Kanon — daneben 75 Zugriffe in der gewünschten
# Konstanten-Form (`.get(PARAM_SPEICHER["KAPAZITAET_KWH"])`), der Sollzustand ist
# also bereits die Mehrheit. Der Wächter hält diesen Zustand, er dokumentiert
# keine Altlast.
#
# **Vorentscheidung E12, hier bewusst NICHT als Eintrag:** `services/
# infothek_migration.py` liest `stamm_*`-Schlüssel (`stamm_notizen` u. a.), die
# nicht in den Investitions-Kanon gehören — die Map dort (Z. 22-58) bildet sie
# auf (Infothek-Kategorie, Feld) ab, es sind also MIGRATIONS-QUELLSCHLÜSSEL auf
# dem Weg ins Infothek-Modell, keine lebenden Investitions-Parameter. Sie in den
# Investitions-Kanon zu ziehen vermischte zwei Domänen in einer SoT; das Modul
# ist als benannte Zweit-SoT freigestellt. Ein Eintrag ist heute trotzdem falsch:
# die Stelle liest über `params = dict(inv.parameter)`, und die **enge**
# Alias-Form unten erfasst das nicht — der Eintrag wäre von Geburt an verwaist
# und `::test_p3b_baseline_ausnahmen_sind_noch_belegt` schlüge an. Wandert die
# Stelle je in Reichweite (z. B. `params = inv.parameter or {}`), ist
# `"backend/services/infothek_migration.py"` mit genau dieser Begründung die
# dokumentierte Antwort — als MODUL-Eintrag, nicht als ein Eintrag je Schlüssel.
#
# Wer hier etwas hinzufügt, begründet im Klartext, warum der Schlüssel kein
# Investitions-Parameter ist. Ein echter Parameter gehört in den Kanon, nicht
# hierher (dort hängen Frontend-Pendant, Defaults und die Migration dran).
P3B_BASELINE_AUSNAHMEN: frozenset[str] = frozenset()


def _p3b_entpacke_or_leer(knoten: ast.AST) -> ast.AST:
    """`(x or {})` → `x`; alles andere unverändert.

    Die Form `(inv.parameter or {}).get(…)` ist im Bestand häufiger als der
    blanke Zugriff; ohne dieses Entpacken sähe der Wächter zwei Drittel der
    Stellen nicht.
    """
    if isinstance(knoten, ast.BoolOp) and isinstance(knoten.op, ast.Or):
        if len(knoten.values) == 2:
            rechts = knoten.values[1]
            if isinstance(rechts, ast.Dict) and not rechts.keys:
                return knoten.values[0]
    return knoten


def _p3b_aliase(baum: ast.Module) -> set[str]:
    """Lokale Namen, die ein `parameter`-JSON UNVERÄNDERT halten.

    **Bewusst eng (Entscheidung E11):** nur `x = inv.parameter` und
    `x = inv.parameter or {}`. Die naheliegende weite Fassung — „irgendwo
    `.parameter` im Zuweisungsausdruck" — macht auch
    `wp_agg = _wp_aggregate(wp.parameter)` zum Alias, obwohl dort ein
    ABGELEITETES Dict mit eigenen Schlüsseln entsteht. Gemessen sind das 3 von 4
    Treffern in `core/berechnungen/alternativkosten.py`: ein Wächter, der beim
    ersten Lauf zu 75 % danebenliegt, wird abgeschaltet.

    Preis der Enge, am Code gemessen und keine Fußnote: **4 identitätswahrende
    Alias-Formen bleiben unerkannt** — `params = dict(inv.parameter)`
    (`services/infothek_migration.py:195`) und dreimal
    `x = invs[0].parameter if invs else None` (`api/routes/aktueller_monat.py`,
    `api/routes/cockpit/komponenten.py`, `api/routes/cockpit/uebersicht.py`).
    Dazu kommt die Klasse „JSON als Funktionsargument" (`get_wp_strom_kwh(daten,
    wp.parameter)`, `get_felder_fuer_investition(inv.typ, inv.parameter)`), die
    ein AST-Formwächter grundsätzlich nicht verfolgt. Dieselbe bewusste Grenze
    wie die Empfänger-Namensheuristik bei P3-a und die Modellnamen-Liste bei P5.
    """
    aliase: set[str] = set()
    for knoten in ast.walk(baum):
        if not isinstance(knoten, (ast.Assign, ast.AnnAssign, ast.NamedExpr)):
            continue
        wert = getattr(knoten, "value", None)
        if wert is None:  # `x: dict` ohne Zuweisung
            continue
        entpackt = _p3b_entpacke_or_leer(wert)
        if not (isinstance(entpackt, ast.Attribute) and entpackt.attr == "parameter"):
            continue
        ziele = knoten.targets if isinstance(knoten, ast.Assign) else [knoten.target]
        for ziel in ziele:
            if isinstance(ziel, ast.Name):
                aliase.add(ziel.id)
    return aliase


def _p3b_ist_parameter_json(knoten: ast.AST, aliase: set[str]) -> bool:
    """Hält dieser Ausdruck ein `parameter`-JSON — direkt oder über einen Alias?"""
    entpackt = _p3b_entpacke_or_leer(knoten)
    if isinstance(entpackt, ast.Attribute) and entpackt.attr == "parameter":
        return True
    return isinstance(entpackt, ast.Name) and entpackt.id in aliase


def _p3b_zugriffe() -> list[tuple[str, str, str]]:
    """Alle Literal-Zugriffe auf ein `parameter`-JSON als `(ort, modul, schlüssel)`.

    Zwei Formen:
      - `…parameter.get("literal")`  — der Bestand, 66 Stellen
      - `…parameter["literal"]`      — Subscript, Lesen **und** Schreiben. Heute
        existiert keine einzige (gemessen); der Zweig ist trotzdem drin, weil er
        sonst der lautlose Ausweg wäre, sobald der Wächter jemandem im Weg steht.
    """
    treffer: list[tuple[str, str, str]] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        aliase = _p3b_aliase(baum)
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Subscript):
                if not _p3b_ist_parameter_json(knoten.value, aliase):
                    continue
                schluessel_knoten = knoten.slice
            elif isinstance(knoten, ast.Call):
                funktion = knoten.func
                if not (isinstance(funktion, ast.Attribute) and funktion.attr == "get"):
                    continue
                if not knoten.args:
                    continue
                if not _p3b_ist_parameter_json(funktion.value, aliase):
                    continue
                schluessel_knoten = knoten.args[0]
            else:
                continue

            if isinstance(schluessel_knoten, ast.Constant) and isinstance(
                schluessel_knoten.value, str
            ):
                treffer.append((_ort(pfad, knoten), modul, schluessel_knoten.value))
            # `.get(PARAM_SPEICHER["KAPAZITAET_KWH"])` ist die gewünschte Form —
            # dort kann kein Tippfehler still durchrutschen, der Kanon-Zugriff
            # wirft selbst. Nichts zu prüfen.
    return treffer


def test_p3b_parameter_schluessel_stehen_im_kanon():
    """Jeder Literal-Schlüssel auf einem `parameter`-JSON muss im Kanon stehen.

    Verhindert dieselbe stille Null wie P6, nur auf dem anderen JSON-Feld:
    ein Schlüssel, den kein Schreibpfad erzeugt, liefert `None`/Default, und der
    Aufrufer rechnet mit 0 weiter. Genau das waren die 7 Drift-Bugs, die
    v3.25.0 aufgeräumt hat (E-Auto V2H, Fahrleistung, Speicher-Arbitrage,
    Wallbox-Leistung … — alle „effektiv tot", keiner laut).

    Baseline 0 (A27): 66 Literal-Zugriffe in 21 Dateien, alle im Kanon.
    """
    kanon = _p3b_kanon()
    unbekannt = [
        (ort, schluessel)
        for ort, modul, schluessel in _p3b_zugriffe()
        if schluessel not in kanon
        and modul not in P3B_BASELINE_AUSNAHMEN
    ]

    assert not unbekannt, (
        "Literal-Schlüssel auf einem parameter-JSON, die nicht im Kanon "
        f"{P3B_KANON_MODUL} stehen — ein Tippfehler liefert hier still None/0 "
        "(dieselbe Klasse wie P6/N38):\n"
        + "\n".join(f"  {ort} → {schluessel!r}" for ort, schluessel in unbekannt)
        + "\n\nEntweder den Schlüssel in die passende PARAM_<TYP>-Map in "
        f"{P3B_KANON_MODUL} aufnehmen (und im Frontend-Pendant "
        "frontend/src/lib/investitionParameter.ts mitziehen) und hier die "
        "Konstante statt des Literals lesen — oder, wenn es gar kein "
        "Investitions-Parameter ist, das Modul mit Klartext-Begründung in "
        "P3B_BASELINE_AUSNAHMEN eintragen."
    )


def test_p3b_baseline_ausnahmen_sind_noch_belegt():
    """Die Baseline darf nicht über ihre Fundstellen hinaus wachsen.

    Heute leer — der Test ist damit trivial grün und trotzdem nicht überflüssig:
    er ist die Absicherung, die einen künftigen Eintrag (etwa den in
    P3B_BASELINE_AUSNAHMEN vorbereiteten E12-Fall) wieder herausdrängt, sobald
    seine Fundstelle verschwindet. Ohne ihn deckte eine verwaiste Ausnahme
    später einen echten Treffer im selben Modul.
    """
    module_mit_treffern = {modul for _, modul, _ in _p3b_zugriffe()}
    verwaist = P3B_BASELINE_AUSNAHMEN - module_mit_treffern

    assert not verwaist, (
        f"Baseline-Ausnahmen ohne Fundstelle: {sorted(verwaist)}. "
        "Der Zugriff ist weg — den Eintrag aus P3B_BASELINE_AUSNAHMEN entfernen."
    )


def test_p3b_kanon_traegt_die_regel_noch():
    """Gegenprobe: der Wächter wäre wertlos, wenn der Kanon entkernt würde.

    Die introspektive Kanon-Bildung ist bequem und genau deshalb gefährlich —
    wird eine `PARAM_<TYP>`-Map umbenannt oder verschoben, schrumpft die
    Kanon-Menge stillschweigend, und der Wächter oben schlägt plötzlich an
    Stellen an, die korrekt sind (oder, nach einer bequemen Allowlist-Runde,
    an gar nichts mehr). Deshalb hier die Anker festgenagelt.
    """
    maps = _p3b_kanon_maps()
    for erwartet in (
        "PARAM_E_AUTO",
        "PARAM_SPEICHER",
        "PARAM_WAERMEPUMPE",
        "PARAM_WALLBOX",
        "PARAM_WECHSELRICHTER",
        "PARAM_PV_MODULE",
        "PARAM_BALKONKRAFTWERK",
        "PARAM_SONSTIGES",
    ):
        assert erwartet in maps, (
            f"{erwartet} existiert nicht mehr in {P3B_KANON_MODUL} — umbenannt "
            "oder verschoben? Dann diesen Wächter mitziehen; die introspektive "
            "Kanon-Bildung merkt den Verlust sonst nicht."
        )

    kanon = _p3b_kanon()
    for schluessel, herkunft in (
        # Die A24-1-Ergänzung: ohne sie wäre P3-b gar nicht baubar gewesen.
        ("leistung_kwp", "PARAM_PV_MODULE['LEISTUNG_KWP'] (A24-1, die #229-Datenlage)"),
        # Der einzige Legacy-Key, der aktiv gelesen wird.
        (ip.LEGACY_KWP_KEY, "LEGACY_PARAM_KEYS (aktiv gelesen, s. get_pv_kwp)"),
    ):
        assert schluessel in kanon, (
            f"{schluessel!r} fehlt im Kanon — Herkunft war {herkunft}. Ohne ihn "
            "meldet der Wächter oben eine korrekte Lesestelle als Verstoß."
        )


# ============================================================================
# N115 — der Kanon und die ausgeführte v3.25.0-Migration hängen aneinander
# ============================================================================

# `LEGACY_PARAM_KEYS` ist reine Dokumentation, `KEY_MAPPING_BY_TYP` in
# `core/database.py::_migrate_investitionen_parameter_keys_v325` ist der Umbau,
# der auf jeder Bestands-DB tatsächlich gelaufen ist. Bis A27 hingen die zwei an
# nichts — und wichen bereits ab: die Migration schrieb `ladeleistung_kw →
# max_ladeleistung_kw` (Wallbox, „community_service-Drift"), was in
# `LEGACY_PARAM_KEYS` schlicht fehlte. Eine Doku-Liste, die den ausgeführten
# Umbau unvollständig wiedergibt, ist genau die Sorte Behauptung, gegen die die
# Spalte „gesichert durch" in ADR-002 gebaut wurde.
N115_MIGRATIONS_MODUL = "backend/core/database.py"
N115_MIGRATIONS_FUNKTION = "_migrate_investitionen_parameter_keys_v325"
N115_MIGRATIONS_MAP = "KEY_MAPPING_BY_TYP"

# Die Gegenrichtung ist erlaubt — der Kanon darf mehr Altnamen kennen als die
# Migration angefasst hat —, aber jeder solche Eintrag ist BENANNT, sonst wächst
# die Doku-Liste unbemerkt in eine zweite Wahrheit.
#
#   kwp  Bewusst nie migriert: die Nennleistung liegt primär in der SPALTE
#        `Investition.leistung_kwp`; ein Umschreiben des JSON-Schlüssels hätte
#        nichts geheilt und Bestandsdaten angefasst, die noch gelesen werden.
#        Stattdessen liest `core/investition_kennwerte.py::get_pv_kwp` ihn
#        aktiv weiter (#229/N66) — der einzige Legacy-Key mit Lesepfad.
N115_KANON_OHNE_MIGRATION: frozenset[str] = frozenset({ip.LEGACY_KWP_KEY})


def _n115_migrations_paare() -> dict[str, str]:
    """`{alter_key: neuer_key}` aus der v3.25.0-Migration, per AST gelesen.

    `KEY_MAPPING_BY_TYP` ist eine LOKALE Variable in der Migrationsfunktion —
    importierbar ist sie nicht. Der AST-Weg ist zugleich die Gegenprobe: wird
    die Funktion oder die Map umbenannt, schlägt dieser Helper fehl, statt eine
    leere Menge zu liefern und das Gate still grün zu färben.
    """
    quelle = (_BACKEND / "core/database.py").read_text()
    baum = ast.parse(quelle)

    funktion = next(
        (
            knoten
            for knoten in ast.walk(baum)
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef))
            and knoten.name == N115_MIGRATIONS_FUNKTION
        ),
        None,
    )
    assert funktion is not None, (
        f"{N115_MIGRATIONS_FUNKTION} existiert nicht mehr in "
        f"{N115_MIGRATIONS_MODUL} — umbenannt oder verschoben? Dann diesen Test "
        "mitziehen, sonst prüft er ab jetzt nichts mehr (ADR-002 Pflicht Nr. 3)."
    )

    roh = next(
        (
            knoten.value
            for knoten in ast.walk(funktion)
            if isinstance(knoten, ast.Assign)
            and any(
                isinstance(ziel, ast.Name) and ziel.id == N115_MIGRATIONS_MAP
                for ziel in knoten.targets
            )
        ),
        None,
    )
    assert roh is not None, (
        f"{N115_MIGRATIONS_MAP} existiert nicht mehr in "
        f"{N115_MIGRATIONS_FUNKTION} — umbenannt oder in eine andere Struktur "
        "überführt? Dann diesen Test mitziehen."
    )

    paare: dict[str, str] = {}
    for karte in ast.literal_eval(roh).values():
        paare.update(karte)
    return paare


def test_p3b_kanon_deckt_die_v325_migration_ab():
    """Jeder Quellschlüssel der Migration steht mit demselben Ziel im Kanon.

    Gerichtet geprüft: die Doku-Liste `LEGACY_PARAM_KEYS` darf nicht hinter dem
    zurückbleiben, was auf den DBs der Nutzer tatsächlich gelaufen ist. Die
    Gegenrichtung (Kanon kennt mehr als die Migration) ist erlaubt und in
    `N115_KANON_OHNE_MIGRATION` benannt.

    Gefunden hat diese Prüfung bei ihrer Einführung genau eine Lücke:
    `ladeleistung_kw` (Wallbox) — im selben Commit geschlossen.
    """
    fehlend: list[str] = []
    abweichend: list[str] = []
    for alt_key, neu_key in sorted(_n115_migrations_paare().items()):
        if alt_key not in ip.LEGACY_PARAM_KEYS:
            fehlend.append(f"  {alt_key!r} → {neu_key!r}")
        elif ip.LEGACY_PARAM_KEYS[alt_key] != neu_key:
            abweichend.append(
                f"  {alt_key!r}: Migration → {neu_key!r}, "
                f"Kanon → {ip.LEGACY_PARAM_KEYS[alt_key]!r}"
            )

    assert not fehlend and not abweichend, (
        "LEGACY_PARAM_KEYS gibt die ausgeführte v3.25.0-Migration nicht "
        f"vollständig wieder ({N115_MIGRATIONS_MODUL}::{N115_MIGRATIONS_FUNKTION}):\n"
        + ("Fehlt im Kanon:\n" + "\n".join(fehlend) + "\n" if fehlend else "")
        + ("Anderes Ziel:\n" + "\n".join(abweichend) + "\n" if abweichend else "")
        + "\nDie Migration ist auf den DBs der Nutzer bereits gelaufen — der "
        "alte Schlüssel kann dort also noch in unmigrierten Beständen liegen. "
        "Ein Lese-Fallback ohne Kanon-Eintrag ist ein Literal ohne SoT (P3-b); "
        "ein Kanon ohne den Eintrag ist eine Doku, die den Umbau verschweigt."
    )


def test_p3b_kanon_eintraege_ohne_migration_sind_benannt():
    """Umgekehrt: jeder Legacy-Key ohne Migrations-Paar ist begründet.

    Ohne diese Richtung könnte `LEGACY_PARAM_KEYS` beliebig um Altnamen wachsen,
    die nie jemand umgeschrieben hat — die Liste sähe nach Migrations-Protokoll
    aus und wäre eine Sammlung. Der Test erzwingt die Entscheidung: entweder das
    Paar steht in der Migration, oder es steht mit Grund in
    N115_KANON_OHNE_MIGRATION.
    """
    migriert = set(_n115_migrations_paare())
    unbegruendet = set(ip.LEGACY_PARAM_KEYS) - migriert - N115_KANON_OHNE_MIGRATION
    verwaist = N115_KANON_OHNE_MIGRATION - set(ip.LEGACY_PARAM_KEYS)

    assert not unbegruendet, (
        f"Legacy-Keys ohne Migrations-Paar und ohne Begründung: "
        f"{sorted(unbegruendet)}. Entweder gehören sie in "
        f"{N115_MIGRATIONS_MAP} (dann läuft die Migration sie um) — oder mit "
        "Klartext-Begründung in N115_KANON_OHNE_MIGRATION, so wie `kwp`."
    )
    assert not verwaist, (
        f"Benannte Ausnahmen ohne Kanon-Eintrag: {sorted(verwaist)}. Der "
        "Legacy-Key ist aus LEGACY_PARAM_KEYS verschwunden — die Ausnahme aus "
        "N115_KANON_OHNE_MIGRATION mit entfernen, sonst deckt sie später einen "
        "gleichnamigen neuen Eintrag."
    )


# ══════════════════════════════════════════════════════════════════════════
# P7 — Das PV-Anlagen-Aggregat ist Eingang der Auflösung, kein Wert
# ══════════════════════════════════════════════════════════════════════════
#
# `Monatsdaten.pv_erzeugung_kwh` ist der manuell erfasste bzw. importierte
# Gesamtwert eines Monats. Er darf NUR als `aggregat_kwh` in
# `core/berechnungen/pv_verteilung.resolve_pv_je_modul` gehen (Ladepfad:
# `services/pv_monatswerte.py`) — jede PV-Zahl kommt aus der Pro-Modul-Schicht
# bzw. deren Summe (Gernot 2026-07-29).
#
# **Warum eine eigene Regel und nicht P2.** P2 sichert den kWp-Schlüssel als
# Prognose-, nicht Ertragsschlüssel; P7 sichert die Herkunft des Werts. Der
# Unterschied ist nicht akademisch: die drei Fundstellen, die diese Regel
# provoziert haben, verletzten P2 gar nicht — sie verteilten nichts, sie
# rechneten am Aggregat vorbei. `19ae5f73` (Cockpit, HA-Export) und die
# Daten-Checker-Karte lasen eine ROHE IMD-Summe und fielen bei fehlender Summe
# auf das Aggregat zurück; bei teilweise gemessenen Strings ging damit eine
# Teilsumme in Finanzen, spezifischen Ertrag, Performance-Ratio und
# SOLL/IST-Abweichung.
#
# Der Wächter prüft die **Attributform** `x.pv_erzeugung_kwh` (Lesen). Er kann
# den Empfänger nicht typisieren — und der Feldname ist mehrfach belegt
# (Connector-DTO, Import-DTO, Finanz-Dataclass, das Ergebnis-Objekt
# `PvModulWert` der Auflösung selbst). Deshalb dieselbe Mechanik wie P3-a:
# jede Fundstelle ist ein Verstoß, bis sie als `modul.py::empfänger` mit
# Klartext-Begründung klassifiziert ist. Neue Stellen fallen laut auf, statt
# still durchzulaufen.
P7_SOT_MODULE: frozenset[str] = frozenset({
    # Die Formel selbst (ADR-001) …
    "backend/core/berechnungen/pv_verteilung.py",
    # … und der EINE Ladepfad davor.
    "backend/services/pv_monatswerte.py",
})

P7_BASELINE_AUSNAHMEN: frozenset[str] = frozenset({
    # ─── Kein Monatsdaten-Empfänger: gleichnamiges Feld auf einem DTO ───
    # `PvModulWert` — das ERGEBNIS der Auflösung. Genau der Weg, den die Regel
    # vorschreibt; die Summe daraus ist die Anlagen-PV.
    "backend/api/routes/cockpit/pv_strings.py::w",
    # (Hier stand bis HA-Bauform E4b `ha_statistics.py::modulwert` — das `PvModulWert` des Verteil-Schreibwegs
    # `_verteile_anlagen_pv` (N-533). Der Weg ist mit E4b entfallen, die Fundstelle mit ihm.)
    # Dito auf der TAGESEBENE (#406): `loese_pv_tageswerte_auf` ruft denselben
    # SoT `resolve_pv_je_modul` mit Tageswerten statt Monatswerten und liest sein
    # Ergebnis (`PvModulWert`). Es gibt dort keine `Monatsdaten`-Zeile — das
    # Aggregat ist der TAGES-Zählerstand `basis:pv_gesamt`, nicht
    # `Monatsdaten.pv_erzeugung_kwh`. Die Regel wird also nicht umgangen,
    # sondern auf einer zweiten Zeitachse angewandt.
    "backend/services/snapshot/komponenten_beitraege.py::wert",
    # Dito, die Träger-Auflösung des Aggregat-Tags (N-623, 04.10.2026):
    # `loese_aggregat_tag_auf` ruft `resolve_pv_je_modul` mit dem TAGES-Zählerstand
    # `basis:pv_gesamt` und den gemessenen Tageswerten und liest dessen Ergebnis
    # (`PvModulWert`). Keine `Monatsdaten`-Zeile, dieselbe Regel auf der Tagesachse.
    "backend/core/berechnungen/pv_tages_praezedenz.py::w",
    # Dito, aus den Monats-Fakten (`erzeugung.pv_je_modul`) statt aus
    # `lade_pv_je_monat` direkt — dieselbe Auflösung, eine Schicht weiter oben
    # (ADR-002/P10). Trägt den String-Vergleich SOLL/IST im Jahresbericht.
    "backend/services/pdf/builders/jahresbericht.py::w",
    # Der Monatsbericht (#395 Punkt 4) liest die fertige `AktuellerMonatResponse`
    # — das ERGEBNIS der Auflösung, nicht die Monatszeile. Die Route setzt
    # `pv_erzeugung_kwh = fakt.erzeugung.pv_kwh` (`aktueller_monat.py:623/2493`),
    # also aus `lade_monats_fakten`; der Bericht faltet nichts selbst
    # (ADR-002/P10) und hat gar keinen Zugriff auf eine `Monatsdaten`-Zeile.
    # Dieselbe Lage wie `pv_strings.py::w` — gleichnamiges Feld auf einem DTO.
    "backend/services/pdf/builders/monatsbericht.py::d",
    # Dito — Monatstext und Monatskarte zum Teilen (Gernot 6.12.2026): der Baustein
    # liest die fertige `AktuellerMonatResponse`, dieselbe Zahl wie die Kachel in
    # *Cockpit → Monat*; er formatiert nur, faltet nichts selbst (ADR-002/P10) und
    # hat keinen Zugriff auf eine `Monatsdaten`-Zeile.
    "backend/services/monat_teilen/inhalt.py::antwort",
    # Dito — die Erzeugungs-Gewichte der Ertrags-Zerlegung (§8/5): der
    # Einspeise-Erlös wird nach GEMESSENER Erzeugung je ROI-Zeile verteilt,
    # und genau dafür ist `pv_je_modul` die vorgeschriebene Quelle.
    "backend/api/routes/aussichten/finanz_zerlegung.py::_wert",   # Vorlage 7b (18.09.2026): finanzen.py → finanz_zerlegung.py (Fortschritt je Investition)
    # Import-/Connector-/Parser-DTOs auf dem Weg IN die Datenbank. Sie tragen
    # den Wert, bevor es eine Monatsdaten-Zeile gibt — eine Auflösung wäre dort
    # gegenstandslos.
    "backend/api/routes/custom_import/preview.py::month",
    "backend/api/routes/data_import.py::monat_input",
    "backend/services/connector_mqtt_bridge.py::meters",
    "backend/services/import_parsers/base.py::self",
    # Finanz-Schicht: `FinanzZeileEingabe` (Dataclass) bzw. `FinanzMonatsZeile`.
    # Wer die Zeile FÜLLT, ist der Aufrufer — und der steht mit seinem eigenen
    # Empfänger in dieser Erhebung. `cockpit/uebersicht.py` und `ha_export.py`
    # lasen seit `19ae5f73` über `pv_monatswerte`, seit S4 (2026-07-31) über
    # `lade_monats_fakten`/`finanz_zeile_eingabe` (ADR-002/P10) — beide Wege
    # führen durch dieselbe Auflösung, nur eine Schicht weiter oben.
    "backend/services/finanz_zeilen.py::eingabe",
    "backend/core/berechnungen/finanz_aggregat.py::z",
    #
    # ─── Echte Monatsdaten-Leser, bewusst freigestellt ───
    # Der Klassifikator `klassifiziere_pv_monat` gehört zur Auflösungs-SoT und
    # NIMMT das Aggregat als Argument (`aggregat_kwh`) — dieselbe Rolle wie
    # `resolve_pv_je_modul`, nur auf der Diagnose-Seite.
    "backend/services/daten_checker/energieprofil.py::md",
    # Das Backup spiegelt die ROHSPALTE Feld für Feld; der Import schreibt sie
    # zurück. Ein aufgelöster Wert würde beim Re-Import in eine bis dahin leere
    # Spalte wandern — der Export VERÄNDERTE die Daten (dieselbe Begründung wie
    # P3A_BASELINE_AUSNAHMEN für `json_operations.py::inv`).
    "backend/api/routes/import_export/json_operations.py::md",
    # HA-Bauform E4b Teil A (06.10.2026): der Sammelimport SCHREIBT den Anlagen-PV-Zähler in die Zählerzeile und
    # fragt vorher, ob dort schon ein Wert steht (Vorbestand bleibt ohne „überschreiben", wie Einspeisung und
    # Netzbezug). Die Frage handelt VOM gespeicherten Feld — Diagnose über das Feld, keine Anlagen-PV; ein
    # aufgelöster Wert beantwortete sie nicht. Eigener Empfängername (`_hat_anlagenwert(vorbestand)`), damit die
    # Freistellung nicht jedes `md` der Datei (Vorschau!) mitnimmt. RF-5 (Serie „Funktion vor Datei"): der Schreibweg
    # des Sammelimports steht seitdem im Schwestermodul `ha_statistics_import.py`.
    "backend/api/routes/ha_statistics_import.py::vorbestand",
    # N-651 (10.10.2026): die BKW-Prüfung des Daten-Checkers fragt je Monat, OB ein Anlagenwert gespeichert ist — mit
    # ihm trägt ein Balkonkraftwerk ohne eigenen Zähler seinen kWp-Anteil (N-621), „PV-Erzeugung fehlt" wäre ein
    # Fehlalarm. Diagnose über das Feld (Vorhandensein, keine Menge), dieselbe Rolle wie `vorbestand`; eigener
    # Empfängername, damit die Freistellung kein anderes `md` der Datei mitnimmt. RF-19: die BKW-Prüfung steht seitdem
    # im Schwestermodul `stammdaten_investitionen.py` (Phase `_check_typ_balkonkraftwerk`).
    "backend/services/daten_checker/stammdaten_investitionen.py::anlagenzeile",
    # Päckchen «Kleineres» 16.11.2026 (N1 b, W-14): das Sprungziel «PV-Erzeugung» eines Monats fragt, OB ein Anlagenwert
    # gespeichert ist — ohne ihn zeigt das Monatsformular bei PV-Modulen nur «PV-Erzeugung (berechnet)» ohne Eingabefeld
    # (`gespeicherterPvGesamt`), der Knopf springt dann in die Modulzeile. Diagnose über das Feld (Vorhandensein, keine
    # Menge), dieselbe Rolle wie `anlagenzeile` oben; eigener Empfängername (`pv_erzeugung_ziel(…, anlagenzeile, …)`).
    "backend/services/daten_checker/monatsdaten_plausibilitaet.py::anlagenzeile",
    # Drei Rollen in einer Datei, alle drei gedeckt (Granularität ist
    # `modul::empfänger`, feiner geht die Allowlist nicht). **Zeilennummern
    # bewusst weggelassen** — sie standen hier und waren schon vor dem
    # C1a-Umbau um rund zwanzig Zeilen daneben:
    #   • Legacy-Erkennung in `list_monatsdaten_aggregiert`: die Meldung handelt
    #     VOM Feld („Aggregat gepflegt, aber keine Pro-Modul-Werte") — ein
    #     aufgelöster Wert beantwortete die Frage nicht mehr.
    #   • zweimal das Legacy-Trio (`direktverbrauch_kwh`/`eigenverbrauch_kwh`),
    #     fortgeschrieben aus dem MANUELL eingetragenen Aggregat. Die Felder
    #     sind deprecated (CLAUDE.md Prinzip 3); sie hier auf die Auflösung
    #     umzustellen hieße, ein totes Feld neu zu beleben.
    # Die vierte Rolle (Eingang von `resolve_pv_je_modul`) ist mit **C1a**
    # entfallen: die Route liest ihre PV jetzt über `lade_monats_fakten`, die
    # Auflösung passiert eine Schicht tiefer. Der Empfänger `::w` derselben
    # Datei ist damit gestrichen.
    "backend/api/routes/monatsdaten.py::md",
    #
    # Gestrichen mit dem S3-Umbau (2026-07-31): `cockpit/social.py::md` war als
    # N110 freigestellt, weil der Endpoint keinen Konsumenten hat — mit der
    # Auflage „wird der Text angeschlossen, MUSS die Stelle auf den SoT". Die
    # Sicht liest die Monatszeile jetzt über `lade_monats_fakten` (ADR-002/P10);
    # der Rohzugriff existiert nicht mehr, die Zeile ist damit gegenstandslos.
})


def _p7_fundstellen() -> list[tuple[str, str, str]]:
    """Alle Lesezugriffe `x.pv_erzeugung_kwh` als `(ort, modul, empfänger)`."""
    treffer: list[tuple[str, str, str]] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.Attribute):
                continue
            if knoten.attr != "pv_erzeugung_kwh" or not isinstance(knoten.ctx, ast.Load):
                continue
            treffer.append((_ort(pfad, knoten), modul, _p3a_empfaengername(knoten.value)))
    return treffer


def _p7_verstoesse() -> list[str]:
    return [
        f"  {ort} — Lesezugriff auf {empfaenger!r}  (Allowlist-Schlüssel: {modul}::{empfaenger})"
        for ort, modul, empfaenger in _p7_fundstellen()
        if modul not in P7_SOT_MODULE
        and f"{modul}::{empfaenger}" not in P7_BASELINE_AUSNAHMEN
    ]


def test_p7_pv_aggregat_nur_als_eingang_der_aufloesung():
    """Das PV-Anlagen-Aggregat wird nirgends direkt verrechnet.

    Baseline 0 (26 Zugriffe im Baum, 3 in den SoT-Modulen, 12 klassifizierte
    Allowlist-Schlüssel — nachgezählt beim S3-Umbau 2026-07-31, die Zahlen
    standen auf einem älteren Stand).
    **Grenzen, beide gemessen und keine Fußnote:** (a) kein Typwissen — ein
    Empfänger, der wie ein DTO heißt, aber eine Monatsdaten-Zeile hält, ist
    falsch-negativ per Konstruktion (dieselbe Grenze wie P3-a); (b) nur die
    Attributform — ein `row["pv_erzeugung_kwh"]` auf einem Dict wäre
    P6-Territorium und ist heute nirgends im Baum.
    """
    verstoesse = _p7_verstoesse()

    assert not verstoesse, (
        "Direkter Lesezugriff auf das PV-Anlagen-Aggregat (P7):\n"
        + "\n".join(verstoesse)
        + "\n\nStattdessen über `backend/services/pv_monatswerte.py` laden: "
        "`lade_pv_je_monat` (Pro-Modul-Sicht) bzw. `pv_summe_je_monat` "
        "(Anlagensumme, `None` bei Unvollständigkeit). Das Aggregat füllt nur "
        "die Lücken der Module OHNE eigenen Wert — direkt gelesen ist es "
        "entweder eine Teilsumme oder es überschreibt Messungen.\n"
        "Wer bewusst die Rohspalte braucht (Export-Spiegelung, Diagnose ÜBER "
        "das Feld) oder gar keine Monatsdaten-Zeile liest (Import-DTO, "
        "Connector-DTO, `PvModulWert`), trägt sich mit Klartext-Begründung in "
        "P7_BASELINE_AUSNAHMEN ein — Form `modul.py::empfaenger`."
    )


def test_p7_baseline_ausnahmen_sind_noch_belegt():
    """Keine verwaiste Ausnahme — sonst deckt sie später einen echten Treffer.

    Dieselbe Pflicht wie bei P3-a/P5/P6 (ADR-002 Pflicht Nr. 2): eine Allowlist,
    die nicht mitschrumpft, wird zur Sammlung und der Wächter zur Fassade.
    """
    vorhanden = {f"{modul}::{empfaenger}" for _, modul, empfaenger in _p7_fundstellen()}
    verwaist = P7_BASELINE_AUSNAHMEN - vorhanden
    verwaiste_module = P7_SOT_MODULE - {modul for _, modul, _ in _p7_fundstellen()}

    assert not verwaist, (
        f"P7-Ausnahmen ohne Fundstelle: {sorted(verwaist)} — die Stelle ist weg "
        "oder migriert; Eintrag streichen."
    )
    assert not verwaiste_module, (
        f"P7-SoT-Module ohne Fundstelle: {sorted(verwaiste_module)} — liest der "
        "Ladepfad das Aggregat nicht mehr, ist die Regel gegenstandslos "
        "geworden oder der SoT ist umgezogen."
    )


# ============================================================================
# P8 — Tarif-Werte tragen den Stichtag ihres Monats
# ============================================================================
#
# `lade_tarife_fuer_anlage(db, anlage_id)` ohne `target_date` liefert den HEUTE
# gültigen Tarif. Für die Sicht nach vorn (ROI, Prognose, „aktueller Tarif",
# Feld-/Spaltenstruktur nach Vertragsart) ist das richtig — für jeden Wert, der
# einen vergangenen Monat beschreibt, ist es falsch: eine Preiserhöhung schreibt
# dann die gesamte Historie um.
#
# Die Klasse ist teuer geworden. Sie kostete den Jahresbericht-Drift (#326,
# ~174 € bei vier Tibber-Jahrestarifen), danach dieselbe Form in `aussichten`,
# `ha_export`, `cockpit/uebersicht`, `aktueller_monat`, `social`, allen vier
# Komponenten-Dashboards und als Handquery in `monatsdaten.py`. Jeder Fund wurde
# einzeln geheilt, jeder Fix erzeugte den nächsten (Forum simon42 #89667/60).
#
# Zweite Form derselben Sache: `FinanzZeileEingabe` ohne `monatsdaten`. Der
# Builder setzt den abgerechneten Flex-Ø des Monats VOR den Stammdaten-Tarif
# (`resolve_netzbezug_preis_cent`) — wer die Zeile nicht durchreicht, verliert
# den Override STILL. So rechnete Cockpit/Tag mit dem Referenzpreis, während
# Monat und Jahr den Ø nahmen: Σ Tage ≠ Monat.

# Aufrufe, die bewusst den HEUTIGEN Tarif brauchen. Wer hier etwas hinzufügt,
# begründet im Klartext, warum die Stelle NICHTS über einen vergangenen Monat
# aussagt. Ein Wert, der in einer Monats- oder Historien-Summe landet, gehört
# nicht hierher, sondern auf den Stichtag.
#
# ⭐ **Seit N-116 `modul.py::funktion` statt `modul.py`** — dieselbe Granularität,
# die P10 seit S5 fährt, und aus demselben Grund. Eine Datei-Ausnahme stellt
# alles frei, was in dieser Datei je dazukommt: `ha_export.py` ist 2200 Zeilen
# lang und hatte drei berechtigte Stellen — eine vierte, die den Stichtag
# gebraucht hätte, wäre stillschweigend durchgelaufen. Genau das ist an
# `dashboards.py` schon einmal passiert und steht unten in der Begründung
# („Diese Datei-Ausnahme hat das gedeckt, weil sie den LADER zählt und nicht,
# was mit dem geladenen Tarif geschieht"). Die Funktions-Granularität nimmt der
# Ausnahme ihre Reichweite, ohne ihr die Berechtigung zu nehmen.
#
# ⚠ **Was sie NICHT leistet, und das gehört dazu:** Der Wächter zählt Aufrufe
# von `lade_tarife_fuer_anlage`. Eine von Hand gebaute `select(Strompreis)`
# sieht er nicht — so standen die beiden N-200-Stellen jahrelang IN dieser
# Datei und wären auch ohne Datei-Ausnahme unsichtbar geblieben. Sie sind mit
# N-116 auf den SoT umgestellt und tauchen deshalb jetzt hier auf; der blinde
# Fleck des Wächters bleibt aber bestehen.
#
#   strompreise.py            — Endpoint `/aktuell/{anlage_id}`: „aktuell" IST
#                               die Frage; ein Stichtag wäre sinnlos.
#   datenquellen.py           — entscheidet, ob die Preis-Felder angeboten
#                               werden (Vertragsart heute). Konfigurations-
#                               Sicht, kein Messwert.
#   import_export/csv_operations.py
#                             — Spaltenstruktur von Vorlage und Export nach
#                               heutiger Vertragsart. Der Zahlenwert je Zeile
#                               kommt aus den Monatsdaten, nicht von hier.
#   investitionen/roi.py      — ROI-/Wirtschaftlichkeits-Prognose NACH VORN (bis 18.09.2026 crud.py):
#                               die Route liefert einen Ø-JAHRESWERT für die
#                               Amortisationsrechnung, und `AuswertungenRoiV4`
#                               übergibt kein `jahr` (nachgemessen 03.08.).
#                               ⚠ Wer den `jahr`-Filter erstmals aus einer
#                               Sicht heraus setzt, bewertet damit ein
#                               EINZELNES Altjahr mit dem heutigen Tarif —
#                               dann gehört die Stelle auf den Stichtag und
#                               nicht mehr hierher.
#   investitionen/dashboards.py (seit Vorlage 6, 18.09.2026: dashboard_<typ>.py je Dashboard)
#                             — Query-Param-Default + Fallback der
#                               `_gewichtete_monatspreise`-Mittelung; die
#                               historischen Beträge laufen über den Helper.
#                               Seit v4.0.7 gilt das für BEIDE Preisseiten:
#                               bis dahin zog der Helper nur den Bezugspreis
#                               auf den Monats-Stichtag, während die
#                               Einspeisevergütung daneben der HEUTIGE Wert
#                               blieb — in jedem Spread (`bezug − einspeise`
#                               bei V2H, Speicher, Sonstiges/Speicher) standen
#                               damit zwei Summanden aus verschiedenen
#                               Zeitpunkten. Diese Datei-Ausnahme hat das
#                               gedeckt, weil sie den LADER zählt und nicht,
#                               was mit dem geladenen Tarif geschieht.
#   ha_export.py              — heutiger WP-Tarif als Fallback des
#                               Perioden-Mappings und für die nach vorn
#                               gerichteten Sensor-Werte.
#   cockpit/uebersicht.py     — Anzeige des aktuellen Tarifs + Komponenten-
#                               Kennwerte; alle Monats-Summen laufen seit S4
#                               über `fakt.tarif` bzw. `baue_finanz_zeile`,
#                               beide mit dem Monats-Stichtag (ADR-002/P10).
#   aussichten/finanzen.py    — Hochrechnung + ausgewiesener Tarif der
#                               Response; die Historie läuft über
#                               `_tarife_fuer_stichtag`.
#   speicher_sizing_service.py — Der Sizing-Simulator (#358 Phase 3) bewertet
#                               keinen vergangenen Monat, sondern einen
#                               **Zukauf**: „lohnt sich mehr Kapazität?" Bezahlt
#                               wird er zum künftigen Preis, nicht zu dem des
#                               ausgewerteten Zeitraums — mit dem Monats-Stichtag
#                               stünde in der Kaufberatung der Tarif von vor
#                               einem Jahr. Die Antwort weist `bezug_preis_cent`
#                               und `einspeise_verg_cent` aus, damit die Annahme
#                               sichtbar bleibt. Die **historische** Speicher-
#                               Bewertung („was hat er gebracht?") liegt
#                               unverändert in Cockpit → Jahr und läuft dort
#                               über den Monats-Stichtag.
P8_BASELINE_AUSNAHMEN: frozenset[str] = frozenset({
    # Endpoint `/aktuell/{anlage_id}` — „aktuell" IST die Frage.
    "backend/api/routes/strompreise.py::get_aktueller_strompreis_fuer",
    # Entscheidet, ob die Preis-Felder angeboten werden (Vertragsart heute). Seit E1 (10.11.2026) im Service der /felder-Phasen.
    "backend/services/datenquellen_felder.py::_basis_preis_eintraege",
    # N-770/N-771 (F1): ob «Netzbezug zum WP-/Wallbox-Tarif» in der ersten Reihe steht — eigener Tarif heute (Feld-
    # struktur der Zuordnungsfläche, wie die Preis-Felder darüber); der Monatsabschluss fragt mit Stichtag.
    "backend/services/datenquellen_felder.py::_nach_eigenem_tarif",
    # Spaltenstruktur von Vorlage und Export nach heutiger Vertragsart.
    "backend/api/routes/import_export/csv_operations.py::get_csv_template_info",
    # RF-60 (5.11.2026): der Export lädt den Tarif in seiner Kopf-Phase (bis dahin `::export_csv`) — dieselbe Ladung, die
    # nur die Spalten Durchschnittspreis/Einspeisevergütung entscheidet; die Zahl je Zeile kommt aus den Monatsdaten.
    "backend/api/routes/import_export/csv_operations.py::_export_spalten",
    # ROI-/Wirtschaftlichkeits-Prognose NACH VORN (Ø-Jahreswert). Vorlage 5 (18.09.2026): crud.py → roi.py;
    # Vorlage 5b (18.09.2026): die Tarif-Ladung zog mit dem Kopf des Endpunkts nach roi_eingaenge.py.
    "backend/api/routes/investitionen/roi_eingaenge.py::lade_roi_eingaenge",
    # Query-Param-Default + Fallback der `_gewichtete_monatspreise`-Mittelung.
    "backend/api/routes/investitionen/dashboard_eauto.py::get_eauto_dashboard",
    "backend/api/routes/investitionen/dashboard_sonstiges.py::get_sonstiges_dashboard",
    "backend/api/routes/investitionen/dashboard_speicher.py::_effektive_preise",
    # N-712/N-713 (12.10.2026): `dashboard_waermepumpe.py::get_waermepumpe_dashboard` lädt keinen Tarif mehr ohne
    # Stichtag — der WP-Preis je Monat kommt aus den Monats-Fakten (`tarife_der_monate`); Eintrag gestrichen.
    "backend/api/routes/investitionen/dashboard_wallbox.py::get_wallbox_dashboard",
    # Heutiger Tarif als Fallback des Perioden-Mappings und für die nach vorn
    # gerichteten Sensor-Werte. Die Historien-Summen daneben lösen je Monat auf
    # (`wp_preis_by_periode` / `wallbox_preis_by_periode` aus `tarife_der_monate`, seit N-712/N-713;
    # bis dahin je Monat mit Stichtag).
    # ⛔ `calculate_investition_sensors` stand bis 05.09.2026 (B5/X-1) mit
    # derselben Begründung hier — sie war für die Wärmepumpe falsch: der
    # Ersparnis-Sensor je Gerät bewertete ALLE Monate mit dem heutigen WP-Tarif
    # (gemessen: Juli mit dem Septemberpreis). Die Ausnahme zählte den Lader,
    # nicht, was mit dem Tarif geschah — dieselbe Lücke wie bei P8/S4 oben.
    # Seit X-1 lädt die Funktion je Monat mit Stichtag; der Eintrag ist weg.
    # Vorlage 8 (18.09.2026): ha_export.py → Paket ha_export/. RF-75 (5.11.2026): der Anlagen-Rechner lädt den heutigen
    # Tarif in seiner Kopf-Phase (bis dahin `::calculate_anlage_sensors`) — dieselbe Ladung (N-200, SoT
    # `lade_tarife_fuer_anlage`), die Fallback und die nach vorn gerichteten Sensor-Werte trägt; die Historien-Summen
    # lösen weiter je Monat auf (`historische_komponenten`: `wp_preis_by_periode` / `wallbox_preis_by_periode` aus
    # `tarife_der_monate`).
    "backend/api/routes/ha_export/anlage_sensoren.py::_anlage_eingaenge",
    # N-200: seit dem SoT-Umbau sichtbar. Die Route reicht den Tarif nur an
    # `calculate_investition_sensors` durch — dieselbe Rolle wie die Zeile
    # darüber, eine Ebene höher.
    "backend/api/routes/ha_export/sensoren.py::get_all_sensors",   # Vorlage 8 (18.09.2026): ha_export.py → Paket ha_export/
    # N-693 (12.10.2026): der MQTT-Publisher reicht DIESELBE Tarifzeile wie die REST-Route an
    # `calculate_investition_sensors` durch — dieselbe Rolle wie die Zeile darüber. Hier stand eine Handquery
    # „jüngster Eintrag" ohne Verwendung und Stichtag, die dieser Wächter nicht sah (sein blinder Fleck, s. oben).
    "backend/services/ha_mqtt_sync.py::publish_anlage_sensors",
    # N-693 (12.10.2026): Infothek-Vorbelegung „Stromvertrag"/„Einspeisevertrag" — sie beschreibt den LAUFENDEN
    # Vertrag, kein vergangener Monat. Vorher zwei Handqueries „jüngster Eintrag" (einmal ohne Gültigkeitsfenster,
    # einmal ohne Verwendung), die dieser Wächter nicht sah.
    "backend/api/routes/infothek.py::get_vorbelegung",
    # Anzeige des aktuellen Tarifs + Komponenten-Kennwerte.
    "backend/api/routes/cockpit/uebersicht.py::get_cockpit_uebersicht",
    # Hochrechnung + ausgewiesener Tarif der Response.
    "backend/api/routes/aussichten/finanzen.py::get_finanz_prognose",   # Vorlage 7 (18.09.2026): aussichten.py → aussichten/finanzen.py
    # Sizing-Simulator (#358 Phase 3): bewertet einen ZUKAUF, keinen Altmonat.
    "backend/services/speicher_sizing_service.py::lade_sizing_auswertung",
})

_P8_TARIF_LADER = "lade_tarife_fuer_anlage"
_P8_EINGABE = "FinanzZeileEingabe"


def _p8_lader_stellen() -> list[tuple[str, str, int]]:
    """Alle `lade_tarife_fuer_anlage`-Aufrufe als `(schluessel, ort, zeile)`.

    `schluessel` ist `backend/…/modul.py::funktion` — dieselbe Form wie bei
    P3-a/P7/P10, damit eine Ausnahme genau eine Funktion freistellt und nicht
    die ganze Datei (N-116). Die Funktions-Auflösung läuft wie in
    `_p10_imd_lader` über einen Namensstapel: `ast.walk` allein kennt den
    umgebenden Knoten nicht.

    Der dritte Wert ist `1`, wenn der Aufruf einen Stichtag trägt. Der Stichtag
    darf als Keyword (`target_date=`) oder als dritte Position stehen —
    `speicher_wirtschaftlichkeit.py` nutzt die positionale Form.
    """
    stellen: list[tuple[str, str, int]] = []

    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        stapel: list[str] = []

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            if isinstance(knoten, ast.Call) and (
                getattr(knoten.func, "id", None)
                or getattr(knoten.func, "attr", None)
            ) == _P8_TARIF_LADER:
                mit_stichtag = any(
                    kw.arg == "target_date" for kw in knoten.keywords
                ) or len(knoten.args) >= 3
                stellen.append((
                    f"{modul}::{stapel[-1] if stapel else '<modul>'}",
                    _ort(pfad, knoten),
                    1 if mit_stichtag else 0,
                ))
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)

    return stellen


def _p8_lader_ohne_stichtag() -> list[str]:
    """Die Aufrufe ohne Stichtag, die keine Funktions-Ausnahme deckt."""
    return sorted(
        f"{ort}  (Allowlist-Schlüssel: {schluessel})"
        for schluessel, ort, mit_stichtag in _p8_lader_stellen()
        if not mit_stichtag and schluessel not in P8_BASELINE_AUSNAHMEN
    )


def _p8_eingaben_ohne_monatsdaten() -> list[str]:
    """Alle `FinanzZeileEingabe(...)` ohne `monatsdaten=`."""
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.Call):
                continue
            name = getattr(knoten.func, "id", None) or getattr(knoten.func, "attr", None)
            if name != _P8_EINGABE:
                continue
            if not any(kw.arg == "monatsdaten" for kw in knoten.keywords):
                treffer.append(_ort(pfad, knoten))
    return treffer


def test_p8_tarif_wird_mit_dem_stichtag_des_monats_geladen():
    offen = _p8_lader_ohne_stichtag()

    assert offen == [], (
        f"{len(offen)} Tarif-Ladevorgang/-vorgänge ohne Stichtag: {offen}\n"
        "`lade_tarife_fuer_anlage(db, anlage_id)` liefert den HEUTE gültigen "
        "Tarif. Jeder Wert, der einen vergangenen Monat beschreibt, braucht "
        "`target_date=date(jahr, monat, 1)` — sonst rechnet eine Preiserhöhung "
        "die Historie um (#326: ~174 € im Jahresbericht).\n"
        "Wer bewusst den heutigen Tarif braucht (Prognose, „aktueller Tarif“, "
        "Feld-/Spaltenstruktur), trägt sich mit Klartext-Begründung in "
        "P8_BASELINE_AUSNAHMEN ein."
    )


#: F-18: die E-Mob-Preisachse hat einen EIGENEN Wächter, weil der P8-Lader-Test
#: sie nicht sehen kann — alle vier beteiligten Dateien stehen in
#: `P8_BASELINE_AUSNAHMEN` und brauchen den heutigen Tarif legitimerweise auch
#: (Prognose nach vorn). Eine Wächter-Baseline ist eine Aussage über sein
#: **Sichtfeld**, nicht über den Baum; „P8 Baseline 0" galt für diese Fläche nie.
#:
#: Geprüft wird stattdessen die Schnittstelle: wer die Perioden-Ersparnis ruft,
#: muss ihr die Monatspreise geben. Das fängt auch eine sechste Sicht, die es
#: heute noch nicht gibt.
_P9_ERSPARNIS_PERIODE = "berechne_eauto_ersparnis_periode"

P9_PREISACHSE_AUSNAHMEN: frozenset[str] = frozenset({
    # Der Layer-SoT selbst ruft sich nicht auf; hier stünde eine Ausnahme nur,
    # wenn ein Aufrufer nachweislich keine Monatsauflösung hat. Bewusst leer —
    # jede Sicht, die über Monate summiert, kann eine bauen.
})


def _p9_ersparnis_ohne_monatspreise() -> list[str]:
    """Produktionsaufrufe von `berechne_eauto_ersparnis_periode` ohne Lookup."""
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul in P9_PREISACHSE_AUSNAHMEN:
            continue
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.Call):
                continue
            name = getattr(knoten.func, "id", None) or getattr(knoten.func, "attr", None)
            if name != _P9_ERSPARNIS_PERIODE:
                continue
            if not any(kw.arg == "monats_strompreis_lookup" for kw in knoten.keywords):
                treffer.append(_ort(pfad, knoten))
    return treffer


def test_p8_emob_ersparnis_bekommt_die_monatspreise():
    offen = _p9_ersparnis_ohne_monatspreise()

    assert offen == [], (
        f"{len(offen)} Aufruf(e) von `{_P9_ERSPARNIS_PERIODE}` ohne "
        f"`monats_strompreis_lookup=`: {offen}\n"
        "Ohne den Lookup bewertet die Funktion die Netzladung der ganzen "
        "Periode mit EINEM Skalar — bei einem Tarifwechsel schreibt das die "
        "Historie um (F-18: 41,10 € Drift zwischen Cockpit und Komponenten-Hub "
        "an einer laufenden Box, bei identischer kWh-Basis).\n"
        "Der Lookup kommt aus den Monats-Fakten (`f.tarif.wallbox_preis_effektiv_cent` "
        "bzw. `tarife_der_monate(...)`, inklusive Flex-Ø; die zweite Kaskade "
        "`strompreise.monats_strompreis_lookup` ist seit N-717 entfernt). "
        "`monats_strompreis_lookup=None` ist erlaubt, aber "
        "explizit hinzuschreiben — genau wie `monatsdaten=None` bei P8."
    )


def test_p8_finanz_zeile_bekommt_die_monatsdaten_zeile():
    offen = _p8_eingaben_ohne_monatsdaten()

    assert offen == [], (
        f"{len(offen)} `FinanzZeileEingabe` ohne `monatsdaten=`: {offen}\n"
        "Der Builder setzt den abgerechneten Monats-Ø eines dynamischen Tarifs "
        "VOR den Stammdaten-Arbeitspreis. Ohne die Zeile fällt dieser Override "
        "STILL weg — so nannten Cockpit/Tag und Cockpit/Monat verschiedene "
        "Preise für denselben Zeitraum. `monatsdaten=None` ist erlaubt, aber "
        "explizit hinzuschreiben."
    )


def test_p8_baseline_ausnahmen_sind_noch_belegt():
    """Keine verwaiste Ausnahme — dieselbe Pflicht wie bei P3-a/P5/P6/P7.

    Seit N-116 auf `modul::funktion` genau: eine Ausnahme verfällt jetzt auch
    dann, wenn die **Funktion** umbenannt wird oder ihren Lader verliert,
    während die Datei weiterhin irgendwo einen hat. Auf Datei-Granularität war
    das unsichtbar.
    """
    belegt = {
        schluessel
        for schluessel, _ort, mit_stichtag in _p8_lader_stellen()
        if not mit_stichtag
    }
    verwaist = P8_BASELINE_AUSNAHMEN - belegt

    assert not verwaist, (
        f"P8-Ausnahmen ohne Fundstelle: {sorted(verwaist)} — die Funktion lädt "
        "keine Tarife mehr ohne Stichtag (umbenannt, umgestellt oder entfernt); "
        "Eintrag streichen."
    )


# ============================================================================
# P9 — ein Energiefluss trägt genau einmal zum Finanz-Netto bei
# ============================================================================
#
# Die Finanz-Zeile hat zwei BKW-Eingänge, die sich BEDINGT überlappen:
# `pv_erzeugung_kwh` (Erzeugung hinter dem Hauszähler — Module UND BKW) und
# `bkw_eigenverbrauch_kwh`. Wessen BKW die Erzeugung mitschreibt, dessen
# Eigenverbrauch steckt bereits in der Ableitung aus dem ersten Eingang; der
# zweite darf dann nur noch 0 tragen. Wer die Entscheidung selbst trifft,
# trifft sie irgendwann anders als die Nachbar-Sicht — genau so standen vier
# Read-Sites mit vier verschiedenen Kombinationen im Baum (#326-Inventur:
# Aussichten zählten doppelt, Cockpit und PDF verloren die Datenlücken-Zeile,
# der HA-Export trug sie nur im ROI-Pfad und dort mit statischem Preis).
#
# Der Wächter greift auf der SCHREIB-Seite: jeder Wert, der als
# `bkw_eigenverbrauch_kwh=` in eine Finanz-Zeile geht, muss sichtbar aus
# `bkw_finanz_beitrag` stammen. Er fängt damit auch eine fünfte Sicht, die es
# heute noch nicht gibt.
_P9_ZEILEN_KONSTRUKTOREN = ("FinanzZeileEingabe", "FinanzMonatsZeile")
_P9_FELD = "bkw_eigenverbrauch_kwh"
# Belege im Wert-Ausdruck, die den Helper nachweisen. `rest_ev` ist die
# Namenskonvention der vier Faltungen (`bkw_rest_ev_by_ym` & Co.),
# `bkw_finanz_beitrag` der direkte Aufruf.
_P9_HELFER_BELEGE = ("bkw_finanz_beitrag", "rest_ev", "rest_eigenverbrauch")
# Der Builder selbst reicht den bereits entschiedenen Wert nur durch.
P9_DURCHREICHER: frozenset[str] = frozenset({
    "backend/services/finanz_zeilen.py",
})


def _p9_roh_uebergebene_bkw_werte() -> list[str]:
    """Alle `bkw_eigenverbrauch_kwh=`-Argumente ohne Helper-Beleg im Ausdruck."""
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul in P9_DURCHREICHER:
            continue
        quelltext = pfad.read_text(errors="ignore")
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.Call):
                continue
            name = getattr(knoten.func, "id", None) or getattr(knoten.func, "attr", None)
            if name not in _P9_ZEILEN_KONSTRUKTOREN:
                continue
            for kw in knoten.keywords:
                if kw.arg != _P9_FELD:
                    continue
                ausdruck = ast.get_source_segment(quelltext, kw.value) or ""
                if not any(beleg in ausdruck for beleg in _P9_HELFER_BELEGE):
                    treffer.append(f"{_ort(pfad, kw.value)} → {ausdruck}")
    return treffer


def test_p9_bkw_eigenverbrauch_kommt_aus_dem_helper():
    offen = _p9_roh_uebergebene_bkw_werte()

    assert offen == [], (
        f"{len(offen)} roh übergebene BKW-Eigenverbrauchswerte: {offen}\n"
        "`bkw_eigenverbrauch_kwh` der Finanz-Zeile ist KEIN Zusatzposten, "
        "sondern der Ersatzträger für BKW-Monate OHNE erfasste Erzeugung. "
        "Wer den gemessenen Eigenverbrauch roh übergibt, zählt ihn bei jedem "
        "BKW mit Erzeugung doppelt — er steckt dann schon in der Ableitung aus "
        "`pv_erzeugung_kwh`. Die Aufteilung entscheidet `bkw_finanz_beitrag` "
        "je (BKW, Monat)."
    )


def test_p9_durchreicher_sind_noch_belegt():
    """Keine verwaiste Ausnahme — dieselbe Pflicht wie bei P3-a/P5/P6/P7/P8."""
    module_mit_feld: set[str] = set()
    for pfad, baum in _quelldateien():
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Call) and any(
                kw.arg == _P9_FELD for kw in knoten.keywords
            ):
                module_mit_feld.add(f"backend/{pfad.relative_to(_BACKEND).as_posix()}")

    verwaist = P9_DURCHREICHER - module_mit_feld

    assert not verwaist, (
        f"P9-Durchreicher ohne Fundstelle: {sorted(verwaist)} — die Stelle "
        "baut keine Finanz-Zeile mehr; Eintrag streichen."
    )


# ============================================================================
# P15 — Geld, USt und CO₂ bewerten den Eigenverbrauch ohne Wandlungsverluste
# ============================================================================
#
# N-588 (Vorlage Fassung 2, 10.10.2026): Die Differenz Σ String-Zähler − Anlagenzähler ist ein Wechselrichterverlust,
# wenn der Messpunkt-Vertrag hält (`pv_verteilung.wandlungsverluste_grund`); eine dort verlorene kWh hätte niemand
# gekauft. Die Bilanz trägt sie (F2), die Bewertung nicht — und zwar an JEDER Konstruktions-Stelle: hätte eine
# Sicht den rohen Eigenverbrauch, nannte sie für dieselbe Anlage eine zweite Zahl (DI-2: eine Eingabe).
#
# Der Wächter greift an den zwei Stellen, an denen die Bewertung KONSTRUIERT wird:
#   * jedes `eigenverbrauch_kwh=` an `berechne_co2_bilanz(` (baumweit, auch eine Stelle, die es heute nicht gibt);
#   * jede Fortschreibung des `ev`-Postens in `finanz_aggregat.berechne_finanz_aggregat`.
# Beleg ist der Name `eigenverbrauch_ohne_verluste` im Ausdruck — der Aufruf der Primitive oder eine Größe, die so
# heißt (Namenskonvention wie P9 `rest_ev`). ⚠ Grenze wie P9: **Form, nicht Herkunft** — eine Variable mit dem Namen,
# die den Rohwert trägt, käme durch; die Wert-Ebene sichern die Matrix-Zellen `geld:*` (F13a/F13b/F15/W2-V/W2-D/W2-B/
# W2-B7) und die Proben in `test_n588_wandlungsverluste_bewertung.py`.
_P15_BELEG = "eigenverbrauch_ohne_verluste"
_P15_FINANZ = "core/berechnungen/finanz_aggregat.py"


def _p15_co2_aufrufe_ohne_beleg(baeume) -> list[str]:
    treffer: list[str] = []
    for ort, quelltext, baum in baeume:
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.Call):
                continue
            name = getattr(knoten.func, "id", None) or getattr(knoten.func, "attr", None)
            if name != "berechne_co2_bilanz":
                continue
            for kw in knoten.keywords:
                if kw.arg == "eigenverbrauch_kwh":
                    ausdruck = ast.get_source_segment(quelltext, kw.value) or ""
                    if _P15_BELEG not in ausdruck:
                        treffer.append(f"{ort}:{kw.value.lineno} → {ausdruck}")
    return treffer


def _p15_ev_posten_ohne_beleg(quelltext: str, baum: ast.Module, ort: str) -> list[str]:
    """Jede Fortschreibung `ev += …` / `ev = …` in `berechne_finanz_aggregat` braucht den Beleg im Ausdruck — direkt
    oder über einen lokalen Namen, der aus `eigenverbrauch_ohne_verluste_kwh(` zugewiesen wurde."""
    treffer: list[str] = []
    for fn in ast.walk(baum):
        if not (isinstance(fn, ast.FunctionDef) and fn.name == "berechne_finanz_aggregat"):
            continue
        belegte = set()
        for k in ast.walk(fn):
            if isinstance(k, ast.Assign) and _P15_BELEG in (ast.get_source_segment(quelltext, k.value) or ""):
                belegte |= {t.id for t in k.targets if isinstance(t, ast.Name)}
        for k in ast.walk(fn):
            if isinstance(k, ast.AugAssign) and isinstance(k.target, ast.Name) and k.target.id == "ev":
                ausdruck = ast.get_source_segment(quelltext, k.value) or ""
                namen = {n.id for n in ast.walk(k.value) if isinstance(n, ast.Name)}
                if _P15_BELEG not in ausdruck and not (namen & belegte):
                    treffer.append(f"{ort}:{k.lineno} → ev += {ausdruck}")
    return treffer


def _p15_baeume():
    for pfad, baum in _quelldateien():
        yield f"backend/{pfad.relative_to(_BACKEND).as_posix()}", pfad.read_text(errors="ignore"), baum


def test_p15_co2_bewertet_den_eigenverbrauch_ohne_wandlungsverluste():
    offen = _p15_co2_aufrufe_ohne_beleg(_p15_baeume())
    assert offen == [], (
        f"{len(offen)} CO₂-Konstruktion(en) mit rohem Eigenverbrauch: {offen}\n"
        "`berechne_co2_bilanz(eigenverbrauch_kwh=…)` bekommt den Eigenverbrauch OHNE die bewertbaren "
        "Wandlungsverluste (`eigenverbrauch_ohne_verluste_kwh`, ADR-002/P15) — dieselbe Menge wie die Ersparnis."
    )


def test_p15_finanz_aggregat_bewertet_den_eigenverbrauch_ohne_wandlungsverluste():
    pfad = _BACKEND / _P15_FINANZ
    quelltext = pfad.read_text()
    offen = _p15_ev_posten_ohne_beleg(quelltext, ast.parse(quelltext), f"backend/{_P15_FINANZ}")
    assert offen == [], (
        f"Der `ev`-Posten des Finanz-Aggregats rechnet ohne Beleg: {offen} — er bewertet "
        "`eigenverbrauch_ohne_verluste_kwh(...)`, nicht `kz.eigenverbrauch_kwh` (ADR-002/P15)."
    )


def test_p15_findet_die_stellen_ueberhaupt():
    """Positivkontrolle: der Wächter sieht die fünf Aufrufe `berechne_co2_bilanz(eigenverbrauch_kwh=…)` (Stand 10.10.2026) — sonst prüfte er nichts."""
    aufrufe = 0
    for _ort, _q, baum in _p15_baeume():
        for k in ast.walk(baum):
            if isinstance(k, ast.Call) and (getattr(k.func, "id", None) or getattr(k.func, "attr", None)) \
                    == "berechne_co2_bilanz" and any(kw.arg == "eigenverbrauch_kwh" for kw in k.keywords):
                aufrufe += 1
    assert aufrufe >= 5, aufrufe


# N-647 (B7, 10.10.2026): die zweite Form derselben Klasse — `<Menge> × CO2_FAKTOR_STROM_KG_KWH` außerhalb des Layers.
# `roi_pv.py` (ROI-Seite) und `core/calculations.py::berechne_monatskennzahlen` rechneten damit `Erzeugung × 0,38`.
# Baumweit über `api/` und `services/` (der Layer `core/` trägt die Komponenten-Formeln DI-1 und den Kanon selbst):
# jede solche Multiplikation trägt den Beleg im Ausdruck — oder steht, funktions-granular, in der Klassifikation.
P15_CO2_FAKTOR_KLASSIFIZIERT: dict[str, str] = {
    "backend/api/routes/investitionen/roi.py::_bkw_pauschal_beitrag":
        "synthetische BKW-Pauschale ohne Messung (0,9 kWh/Wp, 80 % EV) — Vorlage N-588 §1 „nicht betroffen“",
    "backend/api/routes/investitionen/dashboard_sonstiges.py::get_sonstiges_dashboard":
        "eigene Gerätemessung eines sonstigen Erzeugers (DI-1, Komponenten-Bilanz)",
    # RF-16: die CO₂-Zeile steht in der Kopfzahlen-Phase des Orchestrators `get_eauto_dashboard`.
    "backend/api/routes/investitionen/dashboard_eauto.py::_zusammenfassung":
        "Netzstrom-CO₂ des E-Autos (Verbraucher-Bilanz, DI-1) — keine Eigenverbrauchs-Bewertung",
}


def _p15_co2_faktor_stellen(baeume) -> list[tuple[str, str, int, str]]:
    """``(modul, funktion, zeile, ausdruck)`` je `… * CO2_FAKTOR_STROM_KG_KWH` in `api/` und `services/`."""
    out = []
    for ort, quelltext, baum in baeume:
        if not ort.startswith(("backend/api/", "backend/services/", "probe")):
            continue

        def besuche(knoten, funktion):
            for kind in ast.iter_child_nodes(knoten):
                f = kind.name if isinstance(kind, (ast.FunctionDef, ast.AsyncFunctionDef)) else funktion
                if isinstance(kind, ast.BinOp) and isinstance(kind.op, ast.Mult) and any(
                        isinstance(s, ast.Name) and s.id == "CO2_FAKTOR_STROM_KG_KWH" for s in (kind.left, kind.right)):
                    out.append((ort, f, kind.lineno, ast.get_source_segment(quelltext, kind) or ""))
                besuche(kind, f)

        besuche(baum, "<modul>")
    return out


def _p15_co2_faktor_ohne_beleg(baeume) -> list[str]:
    return [f"{o}:{z} ({f}) → {a}" for o, f, z, a in _p15_co2_faktor_stellen(baeume)
            if _P15_BELEG not in a and f"{o}::{f}" not in P15_CO2_FAKTOR_KLASSIFIZIERT]


# Päckchen Y (9.11.2026): die dritte Form — eine CO₂-Größe mit einem Zahl-Literal in einer Route (`co2_gesamt / 20`
# für «Bäume»). Äquivalente bildet `core/berechnungen/co2_aequivalente.py`; `× | ÷ 1000` (kg ↔ g/t) bleibt erlaubt.
def _p15_co2_zahl_literal_in_routen(baeume) -> list[str]:
    def name(k):
        return k.id if isinstance(k, ast.Name) else k.attr if isinstance(k, ast.Attribute) else ""
    out = []
    for ort, quelltext, baum in baeume:
        if ort.startswith(("backend/api/routes/", "probe")):
            out += [f"{ort}:{k.lineno} → {ast.get_source_segment(quelltext, k)}" for k in ast.walk(baum)
                    if isinstance(k, ast.BinOp) and isinstance(k.op, (ast.Mult, ast.Div)) and any(
                        "co2" in name(a).lower() and isinstance(b, ast.Constant)
                        and type(b.value) in (int, float) and b.value != 1000
                        for a, b in ((k.left, k.right), (k.right, k.left)))]
    return out


def test_p15_co2_faktor_in_routen_und_services_nur_mit_beleg():
    baeume = list(_p15_baeume())
    offen = _p15_co2_faktor_ohne_beleg(baeume) + _p15_co2_zahl_literal_in_routen(baeume)
    assert offen == [], (
        f"{len(offen)} `× CO2_FAKTOR_STROM_KG_KWH` ohne Beleg oder CO₂-Größe × | ÷ Zahl in einer Route: {offen}\n"
        "Die CO₂-Einsparung der Anlage entsteht in `berechne_co2_bilanz` auf dem Eigenverbrauch ohne Wandlungsverluste "
        "(ADR-001/DI-2, ADR-002/P15) — eine Route rechnet sie nicht selbst (N-647: `Erzeugung × 0,38`). "
        "Komponenten-Bilanzen mit eigener Regel (DI-1) gehören klassifiziert in `P15_CO2_FAKTOR_KLASSIFIZIERT`. "
        "Äquivalente (Bäume, Auto-km, Flüge) bildet `core/berechnungen/co2_aequivalente.py` (Päckchen Y)."
    )


def test_p15_co2_faktor_klassifikation_ist_noch_belegt():
    belegt = {f"{o}::{f}" for o, f, _z, _a in _p15_co2_faktor_stellen(_p15_baeume())}
    verwaist = set(P15_CO2_FAKTOR_KLASSIFIZIERT) - belegt
    assert not verwaist, f"Klassifizierte Stellen ohne Fundstelle: {sorted(verwaist)} — Eintrag streichen."


def test_p15_co2_faktor_gegenprobe():
    roh = "def get_x():\n    co2 = erzeugung_jahr * CO2_FAKTOR_STROM_KG_KWH\n"
    assert _p15_co2_faktor_ohne_beleg([("probe.py", roh, ast.parse(roh))]) == [
        "probe.py:2 (get_x) → erzeugung_jahr * CO2_FAKTOR_STROM_KG_KWH"]
    gut = "def get_x():\n    co2 = eigenverbrauch_ohne_verluste_bkw_kwh * CO2_FAKTOR_STROM_KG_KWH\n"
    assert _p15_co2_faktor_ohne_beleg([("probe.py", gut, ast.parse(gut))]) == []
    roh_aeq = "baeume = int(co2_gesamt / 20)\nt = co2.gesamt_kg / 1000\n"
    assert _p15_co2_zahl_literal_in_routen([("probe.py", roh_aeq, ast.parse(roh_aeq))]) == ["probe.py:1 → co2_gesamt / 20"]


def test_p15_gegenprobe_ein_roher_aufruf_wird_rot():
    roh_co2 = "berechne_co2_bilanz(eigenverbrauch_kwh=fakt.kennzahlen.eigenverbrauch_kwh)\n"
    assert _p15_co2_aufrufe_ohne_beleg([("probe.py", roh_co2, ast.parse(roh_co2))]) == [
        "probe.py:1 → fakt.kennzahlen.eigenverbrauch_kwh"]
    gut = "berechne_co2_bilanz(eigenverbrauch_kwh=eigenverbrauch_ohne_verluste_kwh(e, v, g))\n"
    assert _p15_co2_aufrufe_ohne_beleg([("probe.py", gut, ast.parse(gut))]) == []
    roh_ev = ("def berechne_finanz_aggregat(zeilen):\n    ev = 0.0\n    for z in zeilen:\n"
              "        ev += kz.eigenverbrauch_kwh * ev_preis / 100\n")
    assert len(_p15_ev_posten_ohne_beleg(roh_ev, ast.parse(roh_ev), "probe.py")) == 1
    gut_ev = ("def berechne_finanz_aggregat(zeilen):\n    ev = 0.0\n    for z in zeilen:\n"
              "        b = eigenverbrauch_ohne_verluste_kwh(e, v, g)\n        ev += b * ev_preis / 100\n")
    assert _p15_ev_posten_ohne_beleg(gut_ev, ast.parse(gut_ev), "probe.py") == []


# ============================================================================
# P10 — eine Monatszeile wird genau einmal aufbereitet
# ============================================================================
#
# Die Drift-Inventur vom 2026-07-31 fand KEINEN Rechenfehler im
# Berechnungs-Layer und sechsmal dieselbe Struktur: jede Sicht faltet die
# Rohdaten selbst zu Monatswerten, und dabei fällt jedes Mal etwas anderes weg
# — mal V2H, mal der Erzeuger hinter dem Zähler, mal der Aggregat-Fallback, mal
# der Monatstarif, mal der Dienstwagen-Filter. SoT ist seit S1
# `services/monats_fakten/` (`docs/KONZEPT-MONATS-FAKTEN.md`; seit 19.09.2026 ein Paket).
#
# **Der Wächter ist funktions-granular, nicht modul-granular**, und das ist der
# Kern seiner Schärfe: `dashboards.py` darf für seine per-Investition-Sicht
# `InvestitionMonatsdaten` laden — aber eine NEUE Funktion in derselben Datei
# ist ein Treffer. Ein Wächter, dessen Ausnahme eine ganze Datei freistellt,
# hätte genau die Stellen gedeckt, die der Auftrag ohnehin anfasst, und nichts
# darüber hinaus (Lehre A24-1/2/3, A31-1/2/3).
#
# **Drei Kategorien, bewusst getrennt statt einer Sammelliste** — die mittlere
# und die untere sind Schuld, nicht Freispruch, und sie sind zählbar:
#
#   SCHREIBEN_IMPORT_CHECKER  legitim auf Dauer. Diese Pfade schreiben, prüfen
#                             oder reichen Zeilen durch; sie leiten nichts ab.
#   PER_INVESTITION           die Schicht hat heute KEINE per-Investition-Sicht
#                             (Register N-2). Fällt, sobald sie eine bekommt.
#   NOCH_NICHT_MIGRIERT       faltet eine ANLAGEN-weite Monatszeile selbst —
#                             also genau die Klasse, die P10 schließen soll.
#                             Jeder Eintrag trägt eine Register-ID.
#
# **Was der Wächter NICHT sieht** (gehört in die „gesichert durch"-Spalte, nicht
# in eine Fußnote): eine neue anlagenweite Faltung INNERHALB einer bereits
# gelisteten Funktion. Dagegen stehen die Wert-Tests — die Vier-Wege-Symmetrie,
# `test_co2_autarkie_sichten_symmetrie` und `test_monats_fakten_schicht` —, und
# die Lücke schrumpft mit jedem Migrationsschritt, weil sie an die Liste unten
# gebunden ist.
#
# **Zweite dokumentierte Blindstelle (Prüfbericht Daten-Checker 2026-08-22/B8):**
# `services/daten_checker/` faltet `InvestitionMonatsdaten` an ≥9 Stellen über
# die eager geladene Relationship `Investition.monatsdaten` — der Lader unten
# erkennt nur `select(...)`, Relationship-Zugriff ist für ihn unsichtbar. Das
# ist KEIN Verstoß: Checker-Pfade sind per Definition der ersten Kategorie
# (SCHREIBEN_IMPORT_CHECKER) legitim — sie prüfen Zeilen, sie leiten keine
# Auswertungsgröße ab. Die Einordnung steht hier statt als vorsorglicher
# Allowlist-Eintrag, weil ein Eintrag ohne heutigen Treffer eine Allowlist-
# Leiche wäre (Sitzung-36-Lehre: sie stellt eine künftige Stelle still frei).
# Stellt jemand eine Checker-Funktion auf `select(InvestitionMonatsdaten)` um,
# SOLL der Wächter anschlagen — der Eintrag wird dann bewusst und mit dieser
# Begründung in P10_SCHREIBEN_IMPORT_CHECKER aufgenommen.

_P10_SCHICHT = "backend/services/monats_fakten/"   # seit Vorlage 10 (19.09.2026) ein Paket — Praefix

#: Schreib-, Import-, Migrations- und Checker-Pfade + reine Durchreicher.
P10_SCHREIBEN_IMPORT_CHECKER: frozenset[str] = frozenset({
    # Die P7-Auflösung selbst — die Schicht ruft sie, sie ist ihr Unterbau.
    "backend/services/pv_monatswerte.py::lade_pv_je_monat",
    # N-771 F11 (E4, 31.10.2026): der Checker vergleicht in den ROHEN Wallbox-Zeilen den gepflegten evcc-Anteil mit dem
    # gemessenen Netzbezug zum Wallbox-Tarif — die Schicht gibt nur das Ergebnis (der Zähler gewinnt), nicht den
    # überstimmten evcc-Wert; dieselbe Begründung wie `daten_checker/emob.py::_check_emob_pv_ueber_gesamt` (N-201).
    "backend/services/daten_checker/wp_tarif.py::_evcc_weicht_ab",
    # F12 (N-770/N-771 E6, 31.10.2026): der Checker sucht in den ROHEN Wallbox-Zeilen ein Feld «Netzbezug zum
    # Wallbox-Tarif», das unter dem gemeinsamen Tarif nicht zählt — die Schicht trägt es dann nicht in die Stromrechnung
    # (`wallbox_eigener_tarif` ist falsch), sie kann es also nicht melden; dieselbe Begründung wie die Zeile darüber.
    "backend/services/daten_checker/wp_tarif.py::_feld_an_wallbox_unter_gemeinsam",
    # Sensorwechsel U3 a (Rechenweg G2, neuer Befund `monatswert_ueberholt`, 20.11.2026): der Checker liest je vom Wechsel
    # berührtem Monat den GESPEICHERTEN Wert eines Geräte-Felds (eine Zeile, ein Schlüssel) und vergleicht ihn mit dem Kanal;
    # keine Monatsgröße wird gebildet — die Schicht gäbe das Ergebnis ihrer Regeln, nicht den gespeicherten Rohwert.
    "backend/services/daten_checker/datenquelle/monatswert.py::_gespeichert",
    # Stufe 2 derselben Auflösung (N-266): die Monatswerte der Balkonkraftwerke,
    # unter denen `pv-module` hängen. Sie werden hier ausdrücklich **nicht**
    # summiert, sondern je Elternteil vorgehalten, damit `lade_pv_je_monat`
    # damit die Lücken der Kinder füllen kann (das nähere Aggregat gewinnt).
    # Derselbe Unterbau, dieselbe Begründung wie die Zeile darüber — durch die
    # Schicht geführt wäre es zirkulär: `monats_fakten` ruft `lade_pv_je_monat`.
    "backend/services/pv_monatswerte.py::_lade_bkw_aggregate",
    # #263 K-2 (S3): schreibt die Modus-Aufteilung in die IMD-Zeile. Ein
    # reiner **Schreib**pfad — er lädt genau die eine Zeile, in die er danach
    # schreibt, und braucht dafür ihren Gesamtwert als Bezugsgröße der
    # Teilmengen-Invariante. Durch die Schicht geführt käme er an das Objekt
    # gar nicht heran, in das er schreiben muss: `MonatsFakt` trägt Mengen,
    # keine Zeilen.
    "backend/services/energie_profil/modus_split_schreiben.py::_lade_imd",
    # Monatsabschluss: Formular füllen und speichern.
    # (`aktueller_monat.py::_collect_saved_data` stand hier bis C1c — als
    # „Formular füllen" eingeordnet, obwohl es ein reiner Lesepfad mit
    # anlagenweiter Faltung war (N-98). Es bezieht seine Mengen jetzt aus der
    # Schicht und lädt nichts mehr selbst.)
    # Der Eintrag hieß bis RF-1 (19.09.2026) `::get_monatsabschluss`; der
    # Schnitt hat den Lader in die eine Funktion gelegt, die ihn braucht —
    # die Ausnahme bezeichnet jetzt 44 Zeilen statt 415.
    "backend/api/routes/monatsabschluss/views.py::baue_investition_status",
    # A2 Punkt 1 (Entscheid Gernot 5.12.2026): Monatsabschluss und CSV-Template fragen, ob ein E-Auto bzw. eine private
    # Wallbox in IRGENDEINEM Monat einen Heimlade-Wert trägt (`is not None`) — eine Feld-Frage wie die des Formulars
    # darüber, keine Monatsgröße; die Schicht trägt Mengen, nicht «welches Feld ist belegt».
    "backend/services/emob_heim_felder_angebot.py::lade_eautos_ohne_heim_felder",
    "backend/api/routes/monatsabschluss/wizard.py::save_monatsabschluss",
    "backend/api/routes/monatsdaten.py::_save_investitionen_monatsdaten",
    # N-393 (05.09.2026): LÖSCHPFAD. Entfernt einen Sub-Key aus `verbrauch_daten`
    # in Monaten, in denen das Gerät die Größe nicht führt — liest die Zeilen nur,
    # um zu wissen, WO der Schlüssel steht; keine Monatsgröße wird gebildet.
    # E3 (10.11.2026): wörtlich aus der Route `delete_feldwert_nicht_gefuehrt` in den Service geschnitten (Route und
    # Reparatur-Operation FELDWERT_ENTFERNEN rufen ihn); `feldwert_lage` ist dieselbe Lesung ohne Schreiben (Plan).
    "backend/services/monatsdaten_pflege.py::feldwert_entfernen",
    "backend/services/monatsdaten_pflege.py::feldwert_lage",
    "backend/services/import_writer.py::upsert_investition_monatsdaten_with_provenance",
    # Zählt, wie viele Werte der Überschreiben-Haken ersetzen würde (12.08.,
    # #349). Der Gegenstand ist die **Provenance** der Zeilen, nicht ihr
    # Inhalt: die Funktion liest ausschließlich `source_provenance` und gibt
    # eine Anzahl aus. Sie leitet keine Monatsgröße ab — durch die Schicht
    # geführt käme sie an die Herkunft gar nicht heran, weil `MonatsFakt`
    # bewusst nur Mengen trägt.
    "backend/services/import_writer.py::zaehle_manuelle_werte",
    # Import / Export / Migration.
    "backend/api/routes/ha_statistics.py::get_import_vorschau",
    # RF-5: der Sammelimport lädt die Gerätezeile in der Phase, die sie anlegt bzw. einbucht (Schreibweg).
    "backend/api/routes/ha_statistics_import.py::_schreibe_geraetewerte",
    # HA-Bauform E4b Teil A (06.10.2026, Entscheid H-A2): LÖSCHPFAD. Entfernt die Modulwerte eines Monats, die der
    # Sammelimport früher als Zerlegung des Anlagen-PV-Zählers geschrieben hat (Schreiber `ha_statistics_import` UND
    # Marke `kwp_anteil`) — seit E4b steht der Zähler als Anlagenwert in der Zählerzeile. Liest die Gerätezeilen nur,
    # um ihre PROVENIENZ zu prüfen und den Sub-Key zu entfernen; keine Monatsgröße entsteht. Ersetzt den Eintrag
    # `::_verteile_anlagen_pv` (N-533, der Verteil-Schreibweg ist mit E4b entfallen).
    "backend/api/routes/ha_statistics_import.py::_entferne_eigene_zerlegung",   # RF-5: Schwestermodul
    # RF-60 (5.11.2026): der CSV-Export lädt die Gerätezeilen in seiner Lade-Phase (bis dahin `::export_csv`) als Map
    # `(investition_id, jahr, monat) → verbrauch_daten`; die Zeilen-Phase `_export_zeilen` schreibt daraus je Gerät und
    # Spalte den gespeicherten Wert (Fallback-Key, Dezimal-Komma, Sonderkosten-Netto der EINEN Zeile) — ein Backup der
    # Rohzeilen, keine Monatsgröße über Geräte. Sie trägt keinen Marker und braucht keinen Phasen-Eintrag.
    "backend/api/routes/import_export/csv_operations.py::_export_laden",
    "backend/api/routes/import_export/json_operations.py::_export_anlage_full_impl",
    "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
    # N-555 (25.09.2026): einmalige Rückbenennung der Startroutine-Umbuchungen —
    # SCHREIBT E-Auto-Zeilen (Schlüssel zurück in `verbrauch_kwh`), leitet nichts ab.
    "backend/services/migrations/migrate_eauto_fahrverbrauch_rueckbenennung.py::migrate_eauto_fahrverbrauch_rueckbenennung",
    # Reparatur-Werkbank: prüft und schreibt Provenance, leitet nichts ab.
    "backend/services/repair_orchestrator.py::_scan_cloud_provenance",
    "backend/services/repair_orchestrator.py::_execute_reset_cloud_import",
    # #349: lädt die Gerätezeilen eines Monats, um sie zu LÖSCHEN bzw. zu
    # benennen (Lösch-Dialog, Werkbank-Vorschau, Daten-Checker-Aufräumweg).
    # Es entsteht keine Monatsgröße — die Zeilen sind hier der Gegenstand,
    # nicht die Quelle einer Zahl. Ein Weg über die Schicht wäre hier sogar
    # falsch: sie filtert (aktiv · Anschaffung · Stilllegung · Dienstwagen),
    # und genau die herausgefilterten Zeilen sind die, die stehen bleiben und
    # den Re-Import abweisen.
    "backend/services/monat_loeschen.py::_geraetewerte_des_monats",
    # Daten-Checker / Vorschläge: lesen EINEN Feldwert, um ihn zu prüfen.
    "backend/services/vorschlag_service.py::_get_feld_wert",
    # B1 (05.09.2026): derselbe Erfassungspfad, dieselbe Zeile — liest die
    # `verbrauch_daten` EINES Geräts für EINEN Monat, um die Strom-Basis des
    # Wärme-Vorschlags zu bestimmen (welche Ströme sind belegt?). Bildet keine
    # Monatsgröße; die Regel dazu sitzt im Layer (`waerme_vorschlag.py`).
    "backend/services/vorschlag_service.py::_get_imd_daten",
    # F-60: fragt, OB überhaupt irgendeine Zeile der Klimaanlagen einen
    # gemessenen Betriebsart-Strom mitbringt — eine Ja/Nein-Auskunft über die
    # Datenlage, keine Monatsgröße. Es wird nichts summiert, nichts über die
    # Zeit gefaltet und nichts angezeigt; das Ergebnis entscheidet allein, ob
    # ein Hinweis erscheint. Ein Weg über die Schicht wäre hier sogar falsch:
    # sie filtert (aktiv · Anschaffung · Stilllegung) und rechnet die Zeile in
    # `MonatsFakt`-Mengen um — die Frage lautet aber „hat jemand je einen
    # solchen Zähler gepflegt?", und dafür zählt auch ein Monat vor der
    # Anschaffung oder nach der Stilllegung. Gelesen wird über den SoT-Helfer
    # `hat_gemessene_betriebsart`, nicht über eine eigene Feldliste.
    "backend/services/daten_checker/datenquelle/klima.py::_check_klima_modus_sensor",   # Vorlage 9 (18.09.2026): datenquelle.py → Unterpaket datenquelle/
    # Zählt Zeilen für die DB-Statistik.
    "backend/main.py::get_database_stats",
    # Reicht die Zeilen EINES Monats unverändert an das Frontend durch.
    "backend/api/routes/investitionen/dashboards.py::get_investition_monatsdaten_by_month",
})

#: Aggregate JE INVESTITION — für sie hat die Schicht heute keine Sicht (N-2).
#: Diese Funktionen beziehen ihre ANLAGEN-Größen bereits aus `lade_monats_fakten`
#: (bzw. brauchen keine); selbst gefaltet wird nur, was an einem einzelnen Gerät
#: hängt. Der Eintrag fällt, sobald `MonatsFakt` eine per-Investition-Gruppe hat.
P10_PER_INVESTITION: frozenset[str] = frozenset({
    # (Bis 03.10.2026 stand hier `aktueller_monat/vergleich.py::_load_vorjahr` — N-610: das Vorjahr ruft die
    # Monatsfunktion und lädt selbst keine `InvestitionMonatsdaten` mehr; der Eintrag ist gefallen.)
    # C1d (2026-08-04): der Komponenten-Detailblock ist umgehängt — Speicher,
    # WP, E-Mob, BKW und die sechs Sonstiges-Mengen kommen aus
    # `lade_monats_fakten`. Selbst geladen wird nur noch die Zuordnung
    # `inv → verbrauch_daten` für die Financial-Zeile JE Investition.
    # Vorlage 2 (18.09.2026): die IMD-Ladung des T-Kontos zog aus dem Endpunkt nach finanzen.py.
    "backend/api/routes/aktueller_monat/finanzen.py::t_konto_je_investition",
    "backend/api/routes/aussichten/finanz_eingaenge.py::lade_finanz_eingaenge",   # Vorlage 7b (18.09.2026): finanzen.py::get_finanz_prognose → finanz_eingaenge.py
    "backend/api/routes/ha_export/emob.py::_load_emob_pool_ctx",   # Vorlage 8 (18.09.2026): ha_export.py → Paket ha_export/
    "backend/api/routes/ha_export/anlage_komponenten.py::historische_komponenten",   # Vorlage 8b (18.09.2026): Phase des Anlagen-Rechners (IMD-Lader)
    # S3b (22.09.2026): der Wirkungsgrad JE SPEICHER — ein Geraeteaggregat aus den Lade-/
    # Entlademengen ueber die Lebensdauer EINES Geraets, keine Monatszeilen-Faltung. Aus einem
    # aufbereiteten Anlagenmonat laesst sich eta eines einzelnen Speichers nicht zurueckrechnen;
    # dieselbe Bauform und derselbe Grund wie `roi_pv.py::pv_einsparung_und_speicher_ist`.
    "backend/api/routes/ha_export/anlage_preise_speicher.py::lade_speicher_wirkungsgrade",
    "backend/api/routes/ha_export/investition_sensoren.py::calculate_investition_sensors",   # Vorlage 8 (18.09.2026): ha_export.py → Paket ha_export/
    # Vorlage 5b (18.09.2026): die IMD-Ladungen des ROI-Dashboards zogen aus dem Endpunkt in zwei Phasen —
    # sonstige Positionen je Investition (Kopf) und Speicher-IST-Aggregate (PV-Seite).
    "backend/api/routes/investitionen/roi_eingaenge.py::lade_roi_eingaenge",
    "backend/api/routes/investitionen/roi_pv.py::pv_einsparung_und_speicher_ist",
    "backend/api/routes/investitionen/dashboard_eauto.py::get_eauto_dashboard",
    "backend/api/routes/investitionen/dashboard_waermepumpe.py::get_waermepumpe_dashboard",
    "backend/api/routes/investitionen/dashboard_speicher.py::_monatsdaten_je_speicher",
    "backend/api/routes/investitionen/dashboard_wallbox.py::get_wallbox_dashboard",
    "backend/api/routes/investitionen/dashboard_balkonkraftwerk.py::get_balkonkraftwerk_dashboard",
    "backend/api/routes/investitionen/dashboard_sonstiges.py::get_sonstiges_dashboard",
    # N-247 (2026-08-14): der Leer-Grund des Komponenten-Hubs. Diese Funktion
    # bildet **keine Monatsgröße** — sie beantwortet „hat dieses eine Gerät
    # überhaupt eine Zeile?" und zählt dafür die Rohzeilen **einer** Investition
    # mit demselben Aktiv-Filter wie die Dashboards darüber. Über die Schicht zu
    # gehen wäre hier sogar falsch: `lade_monats_fakten` liefert aufbereitete
    # Anlagen-Monate, und aus einem aufbereiteten Monat lässt sich nicht ablesen,
    # ob **dieses Gerät** eine eigene Zeile hat — genau das ist die Frage.
    "backend/api/routes/investitionen/dashboards.py::get_hub_leer_grund",
    # #377 (2026-08-21): der gepflegte ZÄHLERSTAND eines Gas-/Wasser-/Ölzählers.
    # Dieselbe Begründung wie `get_hub_leer_grund` eine Zeile höher, und aus
    # demselben Grund **dauerhaft** statt vorläufig: Ein Zählerstand ist keine
    # abgeleitete Monatsgröße, sondern ein Bestandswert EINES Geräts — und die
    # Schicht kann ihn strukturell nicht liefern, weil er in einer aufbereiteten
    # Energie-Monatszeile gar nichts zu suchen hat. Genau das ist der Kern von
    # #377: der Wert geht in keine Bilanz, keine Autarkie, kein CO₂ ein. Ihn
    # durch `lade_monats_fakten` zu führen, hieße ihn zur Energiegröße zu
    # machen — die Bewegung, gegen die das ganze Vorhaben gebaut ist.
    "backend/services/zaehlerstaende.py::_gepflegte_monatsstaende",
    # WK-16a (2026-09-14): die Kennzahl JE GERÄT für Cockpit Monat/Jahr.
    # **Dieselbe Begründung wie `get_waermepumpe_dashboard` weiter oben**, und
    # zwar wörtlich: Die Schicht liefert die **anlagenweite** Monatszeile; eine
    # Arbeitszahl je Gerät lässt sich daraus strukturell nicht ablesen — genau
    # dafür gibt es diese Kategorie.
    #
    # ⭐ **Der Eintrag ersetzt keinen zweiten, er verhindert ihn.** Bis hierher
    # stand die Faltung IN `get_waermepumpe_dashboard`; der Cockpit-Block hätte
    # sie ein zweites Mal gebraucht. Jetzt lädt **eine** Funktion, und Hub,
    # Monat und Jahr lesen dasselbe Ergebnis.
    "backend/services/waermepumpe_kennzahlen_je_geraet.py::lade_kennzahlen_je_geraet",
    # WK-16c (2026-09-14): die Strom-Verteilung JE GERÄT und Funktion für den
    # Blockteil *Verteilung & Verlauf*. **Dieselbe Begründung wie die Zeile
    # darüber**, an derselben Fläche: `WpFakten` trägt die Wärmepumpen-Größen
    # der **Anlage** und führt die Geräte nur als ID-Mengen
    # (`geraete_mit_strom`/`geraete_mit_waerme`) — keine kWh je Gerät. Ein
    # Segment „Wärmepumpe Heizen" neben „Klimaanlage Heizen" ist daraus
    # strukturell nicht ablesbar.
    #
    # ⚠ **Was die Schicht trotzdem liefert, kommt aus ihr:** der Monatstarif
    # (P8) für die Kosten je Funktion — `_wp_preise_je_monat` liest
    # `TarifFakten.wp_preis_cent` und löst keinen Preis selbst auf.
    "backend/services/waerme_verteilung.py::_monatszeilen",
})

#: **Offene Schuld.** Diese Funktionen falten eine ANLAGEN-weite Monatszeile
#: selbst — die Klasse, gegen die P10 gebaut ist. Jeder Eintrag trägt seine
#: Fund-ID **im Kommentar direkt darüber**; die Liste darf nur schrumpfen. Wer
#: hier etwas hinzufügt, trifft eine Entscheidung und dokumentiert sie — genau
#: dafür steht der Eintrag im Code und nicht in einer Allowlist-Datei daneben.
#:
#: **Diese Liste IST die Buchung** (Entscheid R-1, 2026-08-02): sie ist die
#: einzige Fassung der Restschuld, die ein Test deckelt. Eine zweite Buchung in
#: einer Register-Datei wäre unbewacht und liefe auseinander — bis 2026-08-04
#: verwies dieser Kommentar auf genau so eine (`uebergabe-monats-fakten.md`,
#: mit dem Abschluss des Strangs S1–S6 geschlossen).
P10_NOCH_NICHT_MIGRIERT: frozenset[str] = frozenset({
    # N-15 ist mit C1a (2026-08-03) getilgt: `list_monatsdaten_aggregiert`
    # bezieht seine Monatsgrößen aus `lade_monats_fakten` und lädt keine
    # `InvestitionMonatsdaten` mehr selbst.
    # N-16 — Monatsbericht. Der **Energiekern** ist mit C1c (2026-08-03) auf der
    # Schicht: der `saved`-Zweig der Quellen-Kaskade (`_collect_saved_data`) und
    # die Sonstige-Positionen kommen aus `lade_monats_fakten`. Der
    # Vorjahresvergleich (`_load_vorjahr`) ist ganz umgezogen.
    #
    # N-107 ist mit **C1d** (2026-08-04) getilgt — und damit ist diese Liste
    # LEER. Der Komponenten-Detailblock von `get_aktueller_monat` war die
    # letzte anlagenweite Faltung des Baums; die vier Sonstiges-Mengen, die der
    # Schicht dafür fehlten, sind additiv nachgezogen (`SonstigesFakten`), und
    # die beiden Größen, die dabei ihre Bedeutung ändern mussten, haben sie
    # geändert: der eMob-Netzanteil kommt aus dem kanonischen Pool statt aus
    # einer Roh-Summe über E-Auto UND Wallbox (die denselben Fluss doppelt
    # zählte), und der Laufzeit-Filter der Schicht greift jetzt auch hier.
    #
    # N-17 ist mit C1b (2026-08-03) getilgt: `get_komponenten_zeitreihe`
    # bezieht seine Monatszeile aus `lade_monats_fakten` und lädt keine
    # `InvestitionMonatsdaten` mehr selbst.
})

P10_BASELINE_AUSNAHMEN: frozenset[str] = (
    P10_SCHREIBEN_IMPORT_CHECKER | P10_PER_INVESTITION | P10_NOCH_NICHT_MIGRIERT
)


# ── Zweiter Suchlauf: die Faltung über einen PARAMETER (N-542) ──────────────
#
# **Warum ein zweiter Sammler.** `_p10_imd_lader()` erkennt eine Faltung an
# ihrem `select(InvestitionMonatsdaten)`. Seit den Orchestrator-Schnitten
# (Vorlagen 5b/8b, RF-1…RF-3, S3) **lädt** die eine Funktion und **faltet** die
# Phase daneben, die die Zeilen als Parameter bekommt. Für diese Bauform war
# der Wächter blind: gemessen am 2026-09-22 stehen **26 Funktionen** in `api/`
# und `services/`, die eine übergebene Zeile auswerten, **keine einzige** mit
# eigenem `select`. Heute ist keine davon falsch — jede hängt an einem
# gelisteten Lader. Aber ADR-002 verspricht für P10 einen **baumweiten**
# Wächter, und ein Versprechen, das eine ganze Bauform nicht sieht, ist keines.
# Bis hierher stand die Blindstelle als Docstring in
# `ha_export/investition_sensoren.py::_wp_steuerung_und_plan` — und ein
# Docstring ist keine Messung: er beschreibt eine Stelle, er fängt keine neue.
#
# **Sichtfeld: `backend/api/` und `backend/services/` — nicht `backend/core/`.**
# `core/berechnungen/` ist der Berechnungs-Layer, und ADR-001 regelt dort das
# **Wo** einer Aggregat-Formel: eine Formel wertet die Zeile aus, die eine
# Read-Site ihr übergibt. Sie faltet nichts an der Schicht vorbei, weil sie
# gar nicht lädt; sie ist der Ort, an dem die Auswertung stehen SOLL. Sechs
# Funktionen liegen dort (darunter `imd_monatsaggregat.py::imd_typ_beitrag`
# selbst, also einer der Marker) — sie einzutragen hieße, den Layer als Schuld
# zu führen. `services/monats_fakten/` ist die Schicht und aus demselben Grund
# ausgenommen wie beim Lader (dort zwei weitere Fundstellen).
#
# **Die drei Marker** sind die Formen, in denen eine übergebene Zeile
# ausgewertet wird: das JSON-Feld — die Spalte `verbrauch_daten` gibt es
# ausschließlich an `InvestitionMonatsdaten` (`models/investition.py`) —
# und die beiden Lesetüren, die eine Zeile in Mengen übersetzen. Als Konstante,
# damit ein vierter Marker EINE Zeile ist.
_P10_FALT_MARKER_ATTRIBUT = "verbrauch_daten"

_P10_FALT_MARKER_AUFRUFE: frozenset[str] = frozenset({
    "imd_typ_beitrag",     # core/berechnungen/imd_monatsaggregat.py
    "modus_strom_zeile",   # core/berechnungen/betriebsart_gemessen.py
})

#: Präfixe, auf die der Falter-Suchlauf sieht. Begründung im Block darüber.
_P10_FALT_SICHTFELD: tuple[str, ...] = ("backend/api/", "backend/services/")

#: **Phase → ihr Lader.** Diese Funktionen falten eine Monatszeile, die sie als
#: Parameter bekommen; die Zeilen stammen aus der danebenstehenden Funktion,
#: und **die** ist ein gelisteter `select`-Lader. Damit ist die Phase genauso
#: klassifiziert wie ihr Lader — `test_p10_phase_haengt_an_gelistetem_lader`
#: prüft, dass der GENANNTE Lader gelistet ist. ⚠ Dass er die Phase auch
#: beliefert, prüft kein Test (gemessen 22.09.2026, Sprengsatz: eine Phase, die
#: ihre Zeilen aus `Investition.monatsdaten` statt vom Lader nimmt, bleibt
#: grün) — die Zuordnung ist am Aufrufer belegt, nicht gewächtert.
#:
#: ⚠ **Der Name sagt `PER_INVESTITION`, die Kategorie ist weiter.** Ein Lader
#: darf auch aus `P10_SCHREIBEN_IMPORT_CHECKER` kommen oder in der Schicht
#: liegen — mehrere Einträge unten sind genau das (Schreib- und Löschpfade; gezählt 3.11.2026: 13 von 26). Die
#: gemeinsame Aussage ist nicht „per Investition", sondern: **diese Funktion
#: lädt nicht, sie bekommt.** Wer den Lader verschiebt, verschiebt die Phase mit.
#:
#: ⛔ **Keine vorsorglichen Einträge** (Sitzung-36-Lehre, wie beim Lader): jeder
#: Schlüssel unten hat heute einen Treffer, jeder Wert heute einen Lader. Ein
#: Eintrag ohne Treffer wäre eine Allowlist-Leiche, die eine künftige Stelle
#: still freistellt — `test_p10_phasen_ausnahmen_sind_noch_belegt` hält die
#: Liste leer von so etwas.
P10_PER_INVESTITION_PHASE: dict[str, str] = {
    # T-Konto je Investition: die Financial-Zeile EINES Geräts aus der
    # übergebenen `verbrauch_daten`. Einziger Lader ist der Haupt-Pfad (Cockpit → Monat);
    # bis 03.10.2026 rief auch `aktueller_monat/vergleich.py::_load_vorjahr` die Funktion
    # mit eigener IMD-Ladung — seit N-610 rechnet das Vorjahr über die Monatsfunktion.
    # RF-47 (5.11.2026): `_baue_investition_financial` ist ein Orchestrator (Kopf, Kontext `_ZeilenKontext`, Typ-Weiche,
    # Abschluss) und lädt nichts. Gefaltet wird die übergebene Zeile `ctx.data` des Lader-Aufrufs — dieselbe Zeile wie
    # bisher — in zwei Phasen: `_wp_zeile` (Marker `modus_strom_zeile`, `imd_typ_beitrag`) und `_bkw_zeile`
    # (Marker `imd_typ_beitrag`; bis 5.11. unter dem Alias `_imd_typ_beitrag` importiert, den dieser Suchlauf nicht
    # sieht — der Alias ist entfernt, damit der Wächter die Phase sieht).
    "backend/api/routes/aktueller_monat/tkonto.py::_wp_zeile":
        "backend/api/routes/aktueller_monat/finanzen.py::t_konto_je_investition",
    "backend/api/routes/aktueller_monat/tkonto.py::_bkw_zeile":
        "backend/api/routes/aktueller_monat/finanzen.py::t_konto_je_investition",
    # Vorlage 8b: Phase des Anlagen-Rechners. Faltet `historische_inv_daten`,
    # das die Lade-Phase eine Zeile vorher gebaut hat (WP-Ersparnis, CO₂).
    "backend/api/routes/ha_export/anlage_komponenten.py::alternativkosten_und_co2":
        "backend/api/routes/ha_export/anlage_komponenten.py::historische_komponenten",
    # Die eMob-Mengen EINER Zeile für die Geräte-Sensoren.
    "backend/api/routes/ha_export/investition_sensoren.py::_emob_daten":
        "backend/api/routes/ha_export/investition_sensoren.py::calculate_investition_sensors",
    # E2/P4/P7/P8 einer Wärmepumpe. Der Docstring von `_wp_steuerung_und_plan` benannte die
    # Blindstelle, gegen die dieser Suchlauf gebaut ist.
    # RF-76 (5.11.2026): `_wp_steuerung_und_plan` ist ein Orchestrator (Kontext `_WpSteuerKontext`, Phasen E2/P4/P7/P8)
    # und faltet nichts mehr selbst. Den Marker trägt allein die P4-Phase `_warmwasser_fenster` (Ø-Warmwasserstrom
    # der letzten drei Monate über `imd_typ_beitrag`/`modus_strom_zeile` aus `.verbrauch_daten` der übergebenen
    # Zeilen — dieselben Zeilen wie bisher); E2 `_warmwasser_betrieb`, P7 `_heizfenster` und P8 `_kuehlfenster`
    # tragen keinen (P8 reicht die Zeilen an `hat_kuehl_zaehler` weiter, s. unten).
    "backend/api/routes/ha_export/investition_sensoren.py::_warmwasser_fenster":
        "backend/api/routes/ha_export/investition_sensoren.py::calculate_investition_sensors",
    # RF-8 (Serie „Funktion vor Datei"): Phasen des Geraete-Rechners — Faltung der WP-Monatszeilen (Strom, Waerme,
    # Modus-Teilmengen) und die WP-Ersparnis je Monat. Die Zeilen laedt der Orchestrator selbst.
    "backend/api/routes/ha_export/investition_sensoren.py::_wp_monatsfaltung":
        "backend/api/routes/ha_export/investition_sensoren.py::calculate_investition_sensors",
    "backend/api/routes/ha_export/investition_sensoren.py::_wp_ersparnis_sensor":
        "backend/api/routes/ha_export/investition_sensoren.py::calculate_investition_sensors",
    # Verschachtelte Phase im E-Auto-Dashboard (E-Auto- und Wallbox-Zeile).
    "backend/api/routes/investitionen/dashboard_eauto.py::_emob_daten_von":
        "backend/api/routes/investitionen/dashboard_eauto.py::get_eauto_dashboard",
    # N-555 Stufe 2: der E-Mob-Kontext der Sichten, die `InvestitionMonatsdaten` selbst
    # laden — er bekommt deren Zeilen übergeben (Herkunft, Anreicherung, Entscheid je
    # Monat über die EINE Funktion) und bildet keine eigene Monatsgröße. Aufrufer sind
    # ausschließlich gelistete Lader: E-Auto-/Wallbox-Hub, T-Konto, Vorjahr, Aussichten,
    # HA-Export (zweimal); genannt ist der Lader des E-Auto-Hubs.
    "backend/services/emob_kontext.py::lade_emob_kontext":
        "backend/api/routes/investitionen/dashboard_eauto.py::get_eauto_dashboard",
    # CHECKER-Phase: beantwortet „führt dieses Gerät einen Kühl-Zähler?" über
    # übergebene Zeilen. Der Lader ist der Datenquellen-Check daneben; zweiter
    # Aufrufer ist `_kuehlfenster`, die P8-Phase von `_wp_steuerung_und_plan` (RF-76; s. o.).
    "backend/services/daten_checker/kuehl_zaehler.py::hat_kuehl_zaehler":
        "backend/services/daten_checker/datenquelle/klima.py::_check_klima_modus_sensor",
    # RF-26 (Serie „Funktion vor Datei"): Phase des Klima-Checks — WK-06 „Kühlanteil wird geschätzt" befragt die
    # Zeilen (`modus_strom_zeile`), die der Orchestrator `_check_klima_modus_sensor` lädt; sie bildet keine Monatsgröße.
    "backend/services/daten_checker/datenquelle/klima.py::_geschaetzter_kuehlanteil":
        "backend/services/daten_checker/datenquelle/klima.py::_check_klima_modus_sensor",
    # SCHREIBpfad #263/K-2: liest den Gesamtwert der Zeile, in die er schreibt,
    # als Bezugsgröße der Teilmengen-Invariante. Lader ist `_lade_imd` daneben.
    "backend/services/energie_profil/modus_split_schreiben.py::schreibe_modus_split_monat":
        "backend/services/energie_profil/modus_split_schreiben.py::_lade_imd",
    "backend/services/energie_profil/modus_split_schreiben.py::_entferne_split":
        "backend/services/energie_profil/modus_split_schreiben.py::_lade_imd",
    # LÖSCHpfad #349: benennt die Gerätewerte eines Monats für den Dialog. Die
    # Zeilen sind der Gegenstand, nicht die Quelle einer Zahl.
    "backend/services/monat_loeschen.py::beschreibe_geraetewerte_des_monats":
        "backend/services/monat_loeschen.py::_geraetewerte_des_monats",
    # WK-16c: die Strom-Verteilung JE GERÄT aus der übergebenen Monatszeile.
    "backend/services/waerme_verteilung.py::_eingabe_aus_monatszeile":
        "backend/services/waerme_verteilung.py::_monatszeilen",
    # RF-17 (Serie „Funktion vor Datei"): Phase des WP-Hubs — Kosten, Ersparnis und CO₂ je Monat aus den Zeilen,
    # die der Orchestrator `get_waermepumpe_dashboard` lädt (gelistet in `P10_PER_INVESTITION`).
    "backend/api/routes/investitionen/dashboard_waermepumpe.py::_bewertung":
        "backend/api/routes/investitionen/dashboard_waermepumpe.py::get_waermepumpe_dashboard",
    # RF-30: Phasen des Speicher-Dashboards — Summen/Arbitrage je Speicher und η-IST falten die Zeilen, die
    # `_monatsdaten_je_speicher` lädt (gelistet in `P10_PER_INVESTITION`).
    "backend/api/routes/investitionen/dashboard_speicher.py::_speicher_summen":
        "backend/api/routes/investitionen/dashboard_speicher.py::_monatsdaten_je_speicher",
    "backend/api/routes/investitionen/dashboard_speicher.py::_eta_ist":
        "backend/api/routes/investitionen/dashboard_speicher.py::_monatsdaten_je_speicher",
    # WK-16a: die Mengen JE GERÄT. Zweiter Aufrufer über
    # `kennzahlen_aus_monatszeilen` ist `dashboard_waermepumpe.py::_dashboard_einer_wp` (RF-17: Phase des
    # gelisteten Laders `get_waermepumpe_dashboard`).
    "backend/services/waermepumpe_kennzahlen_je_geraet.py::mengen_aus_monatszeilen":
        "backend/services/waermepumpe_kennzahlen_je_geraet.py::lade_kennzahlen_je_geraet",
    # RF-5 (Serie „Funktion vor Datei"): Phasen der HA-Import-Vorschau. Sie vergleichen die vorhandenen
    # Gerätewerte mit HA (Import-Pfad, `P10_SCHREIBEN_IMPORT_CHECKER`); die Zeilen lädt die Route selbst.
    "backend/api/routes/ha_statistics.py::_lokale_pv_summen":
        "backend/api/routes/ha_statistics.py::get_import_vorschau",
    "backend/api/routes/ha_statistics.py::_vergleiche_investitionen":
        "backend/api/routes/ha_statistics.py::get_import_vorschau",
    "backend/api/routes/ha_statistics.py::_bkw_eigene_werte_kwh":
        "backend/api/routes/ha_statistics.py::get_import_vorschau",
    # RF-42 (3.11.2026): Phasen der Einmal-Migration Phase 2a (Heimladung E-Auto → Wallbox; Boot über
    # `_apply_once("phase_2a_emob_canonical_source")`, seit v3.36.0). Lader ist der Orchestrator
    # `migrate_emob_canonical_source` (`P10_SCHREIBEN_IMPORT_CHECKER`, «Import / Export / Migration»), die beiden
    # `select` sind dort geblieben. SCHREIBPFAD wie `modus_split_schreiben`: `_eauto_seite` summiert die E-Auto-
    # Heimladung EINES Monats über die Gerätezeilen — dieselbe Summe, die die Schicht als `EmobFakten.eauto_summe`
    # bildet (`summiere_emob_quelle`, gleicher Leser `get_emob_pv_netz_kwh`) — aber nur als Entscheidungsgröße
    # («höherer Wert gewinnt»), die in die Wallbox-Zeile GESCHRIEBEN und nirgends ausgeliefert wird. Durch die Schicht
    # geführt käme die Migration an die Zeilen nicht heran, in die sie schreibt und aus denen sie räumt (`MonatsFakt`
    # trägt Mengen, keine Zeilen). Nicht gelistet und damit gewächtert: `_eautos_und_wallboxen`, `_protokolliere`.
    # (Gegenprüfung Fable 3.11.2026: Eintragung richtig, Kommentar faktentreu gemacht.)
    # Sammelt die Monate, in denen ein aktives E-Auto Heimladung trägt (liest je Zeile, summiert nicht).
    "backend/services/migrations/migrate_emob_canonical_source.py::_monate_mit_eauto_heimladung":
        "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
    # Summiert die E-Auto-Seite EINES Monats über die übergebenen Zeilen — die Entscheidungsgröße des Schreibpfads.
    "backend/services/migrations/migrate_emob_canonical_source.py::_eauto_seite":
        "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
    # Schreibt die E-Auto-Trias in die Wallbox-Zeile (legt sie ggf. an).
    "backend/services/migrations/migrate_emob_canonical_source.py::_schreibe_eauto_trias_in_wallbox":
        "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
    # Räumt die Heim-Keys der E-Auto-Zeilen (Löschpfad).
    "backend/services/migrations/migrate_emob_canonical_source.py::_raeume_eauto_heim_keys":
        "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
    # Entscheidet einen Monat: liest die Wallbox-Zeile, vergleicht mit der E-Auto-Summe, ruft Schreiben und Räumen.
    "backend/services/migrations/migrate_emob_canonical_source.py::_konsolidiere_monat":
        "backend/services/migrations/migrate_emob_canonical_source.py::migrate_emob_canonical_source",
}

#: **Checker-Pfade ohne Lader** — die Blindstelle aus dem Prüfbericht
#: Daten-Checker 2026-08-22/B8, jetzt zählbar statt nur beschrieben. Diese
#: sechzehn Funktionen bekommen ihre Zeilen weder aus einem `select` noch von
#: einer Phase, sondern über die eager geladene Relationship
#: `Investition.monatsdaten` (bei `_check_phev_anteil_unbestimmt` als
#: `getattr(inv, "monatsdaten", [])` — dieselbe Relationship). Sie **prüfen**
#: Zeilen und leiten keine Auswertungsgröße ab; das ist auf Dauer legitim,
#: genau wie in `P10_SCHREIBEN_IMPORT_CHECKER`.
#:
#: ⚠ **Warum eine EIGENE Liste und nicht `P10_SCHREIBEN_IMPORT_CHECKER`.**
#: Gemessen (22.09.): ein Eintrag dieser Art in der Lader-Liste macht
#: `test_p10_baseline_ausnahmen_sind_noch_belegt` **rot** — der Test verlangt
#: für jeden seiner Einträge eine `select`-Fundstelle, und die gibt es hier
#: nicht. Beide Listen getrennt zu führen ist aber nicht nur der Weg um die
#: Kollision herum, sondern der schärfere: so bleibt jeder Belegt-Test exakt.
#: Eine gemischte Liste würde eine Funktion, die ihr `select` verliert und nur
#: noch faltet, nicht mehr als verwaist melden.
P10_FALT_SCHREIBEN_IMPORT_CHECKER: frozenset[str] = frozenset({
    # E-Mobilität: Pool-Pflege, PV-über-Gesamt, PHEV-Anteil unbestimmt.
    "backend/services/daten_checker/emob.py::_check_emob_pool_pflege",
    "backend/services/daten_checker/emob.py::_check_emob_pv_ueber_gesamt",
    "backend/services/daten_checker/emob.py::_check_phev_anteil_unbestimmt",
    # Energieprofil: PV-Erzeugung der Module gegen das Anlagen-Aggregat (P7).
    "backend/services/daten_checker/energieprofil.py::_check_pv_erzeugung",
    # Monatsdaten: Erfassungsort, Waisen-Gerätewerte, Plausibilität, Werte in
    # nicht geführten Feldern, WP-Monatswerte.
    "backend/services/daten_checker/monatsdaten.py::_check_erfassungsort_positionen",
    "backend/services/daten_checker/monatsdaten.py::_check_geraetewerte_ohne_monatszeile",
    "backend/services/daten_checker/monatsdaten.py::_check_investition_monatsdaten",
    # RF-13: die Plausibilität faltet die Speicher-Gerätezeilen in ihrer Phase `_speicher_index`.
    "backend/services/daten_checker/monatsdaten_plausibilitaet.py::_speicher_index",
    "backend/services/daten_checker/monatsdaten.py::_check_werte_in_nicht_gefuehrten_feldern",
    "backend/services/daten_checker/monatsdaten.py::_check_wp_monatsdaten",
    # N-597: hält die Live-Faltung des Modus-Splits gegen den gepflegten
    # Monatsstrom der Zeile — prüft, leitet keine Sicht-Größe ab.
    "backend/services/daten_checker/monatsdaten.py::_check_modus_split_nicht_gespeichert",
    # Stammdaten: Abgabe-Kandidat, BKW-Akku-Erfassungsweg, Speicher-Netzladung
    # kumulativ, Wechselrichter-Altbestand (#229).
    "backend/services/daten_checker/stammdaten.py::_check_abgabe_kandidat",
    "backend/services/daten_checker/stammdaten.py::_check_bkw_akku_erfassungsweg",
    # RF-19: die kumulative Speicher-Faltung steht in der Speicher-Phase von `_check_investitionen`.
    "backend/services/daten_checker/stammdaten_investitionen.py::_check_typ_speicher",
    "backend/services/daten_checker/stammdaten.py::_check_wechselrichter_pv_altbestand",
    # Wärmepumpe: unplausible Arbeitszahl — prüft dieselben Eingänge wie die
    # Anzeige (Konzept Wärme/Klima 11.5), bildet aber keine Sicht-Größe.
    "backend/services/daten_checker/waermepumpe.py::_check_wp_arbeitszahl_unplausibel",
    # Neben den sechzehn Prüfungen ein Schreibpfad (N8, Freigabe Gernot 28.11.2026): zieht nach dem Speichern von
    # «Ladung»/«Ladung PV» einer Wallbox-Zeile deren Netz-Zahl als Rest nach — bekommt die eben geschriebene Zeile
    # von seinem Schreiber, liest nur sie und leitet keine Sicht-Größe ab.
    "backend/services/emob_netz_rest.py::ziehe_wallbox_netz_nach",
})

#: Alles, was der Falter-Suchlauf hinnimmt.
P10_FALT_AUSNAHMEN: frozenset[str] = (
    frozenset(P10_PER_INVESTITION_PHASE) | P10_FALT_SCHREIBEN_IMPORT_CHECKER
)

#: Wo eine `FinanzZeileEingabe` außerhalb der Schicht entstehen darf.
#: Der **Tages-Pfad** ist Nicht-Ziel der Schicht (`KONZEPT-MONATS-FAKTEN.md` §4):
#: seine Mengen kommen aus `bilanz_aus_stundenrows` über die Snapshots — eine
#: eigene, korrekte Quelle auf einer anderen Zeitachse. `jahr`/`monat` trägt er
#: nur, damit der Tarif-Stichtag (P8) und §51 aufgelöst werden können; er faltet
#: keine Monatszeile. Ihn auf die Schicht zu ziehen hieße, eine Tagesbilanz
#: durch eine Monatsaufbereitung zu ersetzen — das wäre kein Fix, sondern eine
#: andere Zahl.
_P10_ZEILE_ERLAUBT: frozenset[str] = frozenset({
    _P10_SCHICHT,
    # Der Builder selbst nimmt die Eingabe entgegen.
    "backend/services/finanz_zeilen.py",
    # Tages-Pfad (§4). Vorlage 4 (18.09.2026): die Zeile entsteht in `get_tag_detail`, heute `tag.py`;
    # RF-71 (5.11.2026): in dessen Phase `_tag_preis`.
    "backend/api/routes/energie_profil/tag.py",
    "backend/services/energie_profil/tage_werte.py",
})


def _p10_imd_lader() -> dict[str, list[int]]:
    """`modul.py::funktion` → Zeilen, an denen `InvestitionMonatsdaten` geladen wird.

    Erfasst wird jedes `select(...)`, in dessen Ausdruck das Modell vorkommt —
    also auch `select(InvestitionMonatsdaten, Investition).join(...)` und
    mehrzeilige Aufrufe, an denen ein Regex vorbeiliefe.
    """
    treffer: dict[str, list[int]] = {}

    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        stapel: list[str] = []

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            if (
                isinstance(knoten, ast.Call)
                and isinstance(knoten.func, ast.Name)
                and knoten.func.id == "select"
                and any(
                    isinstance(teil, ast.Name)
                    and teil.id == "InvestitionMonatsdaten"
                    for teil in ast.walk(knoten)
                )
            ):
                schluessel = f"{modul}::{stapel[-1] if stapel else '<modul>'}"
                treffer.setdefault(schluessel, []).append(knoten.lineno)
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)

    return treffer


def test_p10_monatszeile_nur_aus_der_schicht():
    """Baumweit: keine neue Sicht faltet `InvestitionMonatsdaten` selbst."""
    offen = sorted(
        f"{schluessel} (Z. {zeilen[0]})"
        for schluessel, zeilen in _p10_imd_lader().items()
        if not schluessel.startswith(_P10_SCHICHT)
        and schluessel not in P10_BASELINE_AUSNAHMEN
    )

    assert offen == [], (
        f"{len(offen)} Funktionen laden `InvestitionMonatsdaten` selbst: {offen}\n"
        "Eine abgeleitete Monatsgröße einer Anlage kommt aus "
        "`services/monats_fakten/laden.py::lade_monats_fakten` — dort gelten die "
        "Zeitfilter (aktiv · Anschaffung · Stilllegung), der Dienstwagen-Filter, "
        "die P7-Auflösung der PV und der Monatstarif (P8) genau einmal. Wer "
        "selbst faltet, verliert erfahrungsgemäß eine davon, und niemand merkt "
        "es, weil die Zahl plausibel bleibt (Drift-Inventur 2026-07-31, sechs "
        "Befunde, kein einziger Rechenfehler).\n"
        "Schreib-, Import- und Checker-Pfade gehören mit Begründung in "
        "P10_SCHREIBEN_IMPORT_CHECKER. Ein per-Investition-Aggregat gehört in "
        "P10_PER_INVESTITION. Alles andere ist offene Schuld und braucht einen "
        "Kommentar mit Fund-ID über dem Eintrag, bevor es in "
        "P10_NOCH_NICHT_MIGRIERT darf."
    )


def test_p10_baseline_ausnahmen_sind_noch_belegt():
    """Keine verwaiste Ausnahme — dieselbe Pflicht wie bei P3-a/P5/P6/P7/P8/P9.

    Ohne diesen Test bliebe eine Ausnahme stehen, nachdem ihre Sicht migriert
    wurde, und die nächste Fassung derselben Funktion liefe still an P10 vorbei.
    """
    vorhanden = set(_p10_imd_lader())
    verwaist = P10_BASELINE_AUSNAHMEN - vorhanden

    assert not verwaist, (
        f"P10-Ausnahmen ohne Fundstelle: {sorted(verwaist)} — die Funktion lädt "
        "keine `InvestitionMonatsdaten` mehr (oder heißt anders). Eintrag "
        "streichen; bei P10_NOCH_NICHT_MIGRIERT den Kommentar darüber stehen "
        "lassen und als getilgt vermerken — mit Paket und Datum, so wie es "
        "C1a–C1c für N-15, N-16 und N-17 getan haben."
    )


def test_p10_offene_schuld_waechst_nicht():
    """Die anlagenweite Restschuld ist eine ZAHL, und sie darf nur fallen.

    P10_NOCH_NICHT_MIGRIERT ist die einzige Kategorie, die dieselbe Klasse
    enthält, gegen die der Wächter gebaut ist. Sie ohne Gegenzahl zu führen
    hieße, sie unsichtbar wachsen zu lassen — dann wäre der Wächter genau das
    Aufräum-Paket mit einem grünen Test obendrauf, das ADR-002 §80 ablehnt.
    """
    assert len(P10_NOCH_NICHT_MIGRIERT) == 0, (
        f"{len(P10_NOCH_NICHT_MIGRIERT)} Sichten falten eine anlagenweite "
        "Monatszeile selbst — nach S5 waren es 5, nach S6 vier, nach **C1a** "
        "drei, nach **C1b** zwei, nach **C1c** eine, nach **C1d** ist es "
        "**keine** (`community_service` fiel mit S6, "
        "`list_monatsdaten_aggregiert` mit C1a, `get_komponenten_zeitreihe` "
        "mit C1b, `_load_vorjahr` mit C1c, der Komponenten-Detailblock von "
        "`get_aktueller_monat` mit C1d). **Die Restschuld ist getilgt** — "
        "diese Liste bleibt leer. Wer eine Sicht hinzufügen will, migriert "
        "sie stattdessen; ein neuer Eintrag hier eröffnet die Schuld neu."
    )


def test_p10_finanz_zeile_eingabe_nur_aus_einem_monats_fakt():
    """`FinanzZeileEingabe` entsteht nur noch in der Schicht.

    Der benannte Nachbar von `test_finanz_monatszeile_nur_im_builder`
    (`KONZEPT-MONATS-FAKTEN.md` §6). Die vier Finanz-Sichten haben ihre Zeile
    bis S2 aus zwölf site-eigenen Dicts zusammengesetzt — und genau dort saßen
    P8 (Tarif-Stichtag) und P9 (BKW-Doppelzählung). Wer die Eingabe woanders
    baut, baut die Auflösungsentscheidungen mit.
    """
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul in _P10_ZEILE_ERLAUBT or modul.startswith(_P10_SCHICHT):
            continue
        for knoten in ast.walk(baum):
            if (
                isinstance(knoten, ast.Call)
                and getattr(knoten.func, "id", None) == "FinanzZeileEingabe"
            ):
                treffer.append(_ort(pfad, knoten))

    assert treffer == [], (
        f"`FinanzZeileEingabe` außerhalb der Schicht gebaut: {treffer}\n"
        "Die Eingabe der Finanz-Zeile entsteht in "
        "`services/monats_fakten/ableitungen.py::finanz_zeile_eingabe` aus einem "
        "`MonatsFakt` — nur so tragen alle Sichten denselben Tarif-Stichtag (P8) "
        "und dieselbe BKW-Aufteilung (P9)."
    )


def _p10_imd_falter() -> dict[str, list[int]]:
    """`modul.py::funktion` → Zeilen, an denen eine ÜBERGEBENE Monatszeile gefaltet wird.

    Der zweite Suchlauf neben `_p10_imd_lader()` (N-542): erfasst jede Funktion
    im Sichtfeld, die einen der drei Marker trägt (`_P10_FALT_MARKER_ATTRIBUT`,
    `_P10_FALT_MARKER_AUFRUFE`) und **kein eigenes** `select(InvestitionMonatsdaten)`
    hat — also die Bauform „ich lade nicht, ich bekomme die Zeilen".

    Dieselbe Bauform wie der Lader: Funktions-Stapel, verschachtelte Funktionen
    zählen zur innersten Funktion (`get_eauto_dashboard::_emob_daten_von` wird
    als `_emob_daten_von` gemeldet, damit die Ausnahme so eng ist wie möglich).
    """
    lader = _p10_imd_lader()
    treffer: dict[str, list[int]] = {}

    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if not modul.startswith(_P10_FALT_SICHTFELD) or modul.startswith(_P10_SCHICHT):
            continue
        stapel: list[str] = []

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            ist_marker = (
                isinstance(knoten, ast.Attribute)
                and knoten.attr == _P10_FALT_MARKER_ATTRIBUT
            ) or (
                isinstance(knoten, ast.Call)
                and isinstance(knoten.func, ast.Name)
                and knoten.func.id in _P10_FALT_MARKER_AUFRUFE
            )
            if ist_marker:
                schluessel = f"{modul}::{stapel[-1] if stapel else '<modul>'}"
                if schluessel not in lader:
                    treffer.setdefault(schluessel, []).append(knoten.lineno)
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)

    return treffer


def test_p10_faltung_ueber_parameter_nur_in_gelisteten_phasen():
    """Baumweit: keine neue Phase faltet eine übergebene Monatszeile unklassifiziert.

    Der Zwilling von `test_p10_monatszeile_nur_aus_der_schicht` für die Bauform
    seit den Orchestrator-Schnitten. Wer eine Phase hinzufügt, ordnet sie ihrem
    Lader zu — oder migriert sie auf die Schicht.
    """
    offen = sorted(
        f"{schluessel} (Z. {zeilen[0]})"
        for schluessel, zeilen in _p10_imd_falter().items()
        if schluessel not in P10_FALT_AUSNAHMEN
    )

    assert offen == [], (
        f"{len(offen)} Funktionen falten eine ÜBERGEBENE `InvestitionMonatsdaten`-"
        f"Zeile: {offen}\n"
        "Eine abgeleitete Monatsgröße einer Anlage kommt aus "
        "`services/monats_fakten/laden.py::lade_monats_fakten` — dort gelten die "
        "Zeitfilter (aktiv · Anschaffung · Stilllegung), der Dienstwagen-Filter, "
        "die P7-Auflösung der PV und der Monatstarif (P8) genau einmal. Wer "
        "selbst faltet, verliert erfahrungsgemäß eine davon, und niemand merkt "
        "es, weil die Zahl plausibel bleibt (Drift-Inventur 2026-07-31, sechs "
        "Befunde, kein einziger Rechenfehler). Dass die Zeilen hier als "
        "**Parameter** ankommen statt aus einem eigenen `select`, ändert daran "
        "nichts — es macht die Faltung nur unsichtbarer.\n"
        "Eine Phase, deren Zeilen von einem gelisteten Lader kommen, gehört mit "
        "diesem Lader nach P10_PER_INVESTITION_PHASE. Ein Checker-/Schreibpfad "
        "ohne Lader (Relationship `Investition.monatsdaten`) gehört mit "
        "Begründung nach P10_FALT_SCHREIBEN_IMPORT_CHECKER. Alles andere "
        "migriert auf die Schicht."
    )


def test_p10_phase_haengt_an_gelistetem_lader():
    """Jede Phase nennt einen Lader, und der ist selbst klassifiziert.

    Ohne diesen Test wäre `P10_PER_INVESTITION_PHASE` eine Behauptung: „die
    Zeilen kommen von woanders her" — ohne dass jemand prüft, ob dieses
    Woanders überhaupt bekannt ist. Zeigt eine Phase auf einen Lader, der in
    keiner Liste steht, dann ist entweder der Lader offene Schuld (dann meldet
    ihn `test_p10_monatszeile_nur_aus_der_schicht`) oder der Eintrag ist
    veraltet — beides will gesehen werden.
    """
    erlaubt = P10_BASELINE_AUSNAHMEN
    unbekannt = sorted(
        f"{phase} → {lader}"
        for phase, lader in P10_PER_INVESTITION_PHASE.items()
        if lader not in erlaubt and not lader.startswith(_P10_SCHICHT)
    )

    assert unbekannt == [], (
        f"{len(unbekannt)} Phasen hängen an einem Lader, der nirgends gelistet "
        f"ist: {unbekannt}\n"
        "Der Lader einer Phase muss in P10_SCHREIBEN_IMPORT_CHECKER, in "
        "P10_PER_INVESTITION oder in P10_NOCH_NICHT_MIGRIERT stehen — oder in "
        "`services/monats_fakten/` liegen. Sonst ist die Phase nicht "
        "klassifiziert, sondern nur weitergereicht."
    )


def test_p10_phasen_ausnahmen_sind_noch_belegt():
    """Keine verwaiste Phase — dieselbe Pflicht wie bei allen anderen Listen.

    Ohne diesen Test bliebe ein Eintrag stehen, nachdem die Funktion umbenannt
    oder migriert wurde, und die nächste Fassung derselben Stelle liefe still
    an P10 vorbei. Genau das ist die Sitzung-36-Lehre, die im Kommentar über
    `P10_PER_INVESTITION_PHASE` steht.
    """
    vorhanden = set(_p10_imd_falter())
    verwaist = sorted(P10_FALT_AUSNAHMEN - vorhanden)

    assert verwaist == [], (
        f"P10-Falter-Ausnahmen ohne Fundstelle: {verwaist} — die Funktion "
        "faltet keine übergebene `InvestitionMonatsdaten`-Zeile mehr (oder "
        "heißt anders, oder hat inzwischen ein eigenes `select` und gehört "
        "damit in die Lader-Listen). Eintrag streichen bzw. umhängen."
    )


# ============================================================================
# P11 — Wer die PV-Erzeuger-Menge summiert, geht durch den Selektor (N-266)
# ============================================================================
#
# **Der Anlass.** Seit N-266 darf ein `balkonkraftwerk` Parent von `pv-module`
# sein — der Weg, auf dem ein BKW mit zwei Modulen über Eck zwei Ausrichtungen
# tragen kann. Damit liegen zum ersten Mal **Eltern und Kind in derselben
# Typ-Menge**: `PV_ERZEUGER_TYPEN = ("pv-module", "balkonkraftwerk")` wird
# baumweit gebildet und flach summiert. Bisher zählte dort nichts doppelt, WEIL
# PV-Module unter einem `wechselrichter` hängen und der kein PV-Erzeuger-Typ ist.
#
# **Die Invariante.** Ein Balkonkraftwerk mit `pv-module`-Kindern hat seine
# Erzeugungsgrößen (kWp · Erzeugung · Ausrichtung) an die Kinder abgetreten. Wer
# über die Menge summiert, filtert sie vorher durch
# `core/berechnungen/erzeuger_traeger.py` — sonst zählt jede Größe zweimal.
#
# **Warum ein Wächter und keine Regression.** Der Dispatcher-Kommentar in
# `investition_kennwerte.py` benennt die Klasse: „Ohne Dispatcher schreibt jede
# Read-Site wieder ihre eigene `if typ == balkonkraftwerk`-Fallunterscheidung —
# genau daraus sind die acht erhobenen Varianten der BKW-Formel entstanden."
# Zwanzig namentlich aufgerufene Stellen fangen die einundzwanzigste nicht.
#
# **Was der Wächter NICHT sieht** (gehört in die „gesichert durch"-Spalte): eine
# Stelle, die die Menge über einen Alias bildet, den er nicht kennt, und eine
# zweite Summe INNERHALB einer bereits durch den Selektor laufenden Funktion.
# Dagegen stehen die Wert-Tests in `test_bkw_parent_pv_module_n266.py`.
#
# ⛔ **Und die dritte, am 2026-09-04 eingetreten (N-386): er sichert gegen
# DOPPELZÄHLUNG, nicht gegen AUSLASSUNG.** Er erkennt eine Σ-Stelle daran, dass
# sie die Menge bildet. Wer stattdessen `typ == "pv-module"` schreibt, bildet
# sie nie — er kann nichts doppelt zählen, er lässt das Balkonkraftwerk weg.
# Genau so lagen zwei Stellen: `daten_checker/_helpers.py::_get_pv_erzeugung_map`
# und `api/routes/monatsdaten.py::get_monatsdaten`. Beide sind seither durch
# `erzeuger_traeger` gezogen und damit auch für diesen Wächter sichtbar; die
# Werte hält `test_bkw_ohne_module_zaehlt_ueberall_mit_n386.py`.
# ⚠ Eine mechanische Erweiterung („melde jede Funktion, die auf `pv-module`
# filtert") ist bewusst NICHT gebaut: von 25 solchen Filtern im Baum sind 23
# richtig — Typ-Dispatcher, Kinder-Selektionen, Abdeckungsprüfungen. Ein
# Wächter mit 23 Ausnahmen prüft die Ausnahmenliste, nicht den Code.

_P11_SELEKTOR = "backend/core/berechnungen/erzeuger_traeger.py"

#: Die Namen, an denen der Wächter „hier wird die PV-Erzeuger-Menge gebildet"
#: erkennt. Als Konstante und nicht als Literal im Prüfcode: eine neue
#: Schreibweise ist ein Listeneintrag, kein Neubau.
#: Zusätzlich zählt JEDER Name, der auf `ERZEUGER_TYPEN` endet — davon gibt es
#: heute vier (`PV_ERZEUGER_TYPEN`, `PVGIS_ERZEUGER_TYPEN`, `_ERZEUGER_TYPEN`,
#: `ERZEUGER_TYPEN`), und der fünfte soll nicht erst auffallen, wenn jemand ihn
#: hier einträgt. Der erste Entwurf listete nur die zwei öffentlichen und war
#: für `monats_fakten/roh.py::_erzeuger_aktiv` blind.
_P11_MENGEN_NAMEN: frozenset[str] = frozenset({
    "PV_ERZEUGER_TYPEN",
    "PVGIS_ERZEUGER_TYPEN",
})
_P11_MENGEN_SUFFIX = "ERZEUGER_TYPEN"

#: Die Selektor-Aufrufe, die eine Funktion freikaufen.
_P11_SELEKTOR_AUFRUFE: frozenset[str] = frozenset({
    "erzeuger_traeger",
    "abgetretene_bkw_ids",
    "traegt_erzeugungsgroessen_selbst",
    "bkw_kwp_aus_kindern",
    "modul_kinder",
    # N-536: die Kürzungs-Seite derselben Abtretung. `erzeuger_traeger` nimmt
    # ein abtretendes BKW aus der Menge — diese vier lassen es drin und
    # kürzen seinen WERT auf den Rest (Wert − Σ gemessene Kinder). Für den
    # Live- und den Stundenpfad ist das die einzig richtige Form: dort ist das
    # Balkonkraftwerk bei den meisten Anlagen die einzige Quelle, und eine
    # Menge ohne es wäre leer.
    "bkw_restwerte",
    "kuerze_bkw_in_werte_map",
    "ergaenze_kinder_deckung",
    "bkw_kinder_decken_vollstaendig",
})

#: Klassifizierte Ausnahmen. Form `modul.py::funktion` — funktions-granular,
#: damit eine ausgenommene Datei nicht als Ganzes freigestellt ist (dieselbe
#: Granularität wie der P10-Wächter, aus demselben Grund).
P11_AUSNAHMEN: frozenset[str] = frozenset({
    # ── 1. Definition der Menge selbst ─────────────────────────────────────
    "backend/core/berechnungen/spez_ertrag.py::<modul>",   # PV_ERZEUGER_TYPEN
    "backend/api/routes/pvgis.py::<modul>",                # PVGIS_ERZEUGER_TYPEN
    "backend/services/monats_fakten/roh.py::<modul>",      # _ERZEUGER_TYPEN (bis 19.09.2026 `monats_fakten/`)
    "backend/services/live_sensor_config.py::<modul>",     # ERZEUGER_TYPEN
    "backend/services/datenquellen_validierung.py::<modul>",  # _PV_KOMPONENTEN_TYPEN
    "backend/api/routes/connector.py::<modul>",            # _KATEGORIE_TYPEN
    # Kein Mengen-Bildner, sondern die ANZEIGE-REIHENFOLGE aller Typen — die
    # Literal-Heuristik sieht nur, dass beide Strings in einer Liste stehen.
    # Der Eintrag hält den falsch-positiven Fall benannt statt ihn wegzufiltern:
    # eine Heuristik, die man schweigend entschärft, entschärft irgendwann auch
    # den echten Fall.
    "backend/utils/investition_filter.py::<modul>",

    # ── 2. Reine Typ-FILTER und Zählungen ohne Σ einer Größe ───────────────
    # „Ist das ein PV-Erzeuger?" zählt nichts und kann nichts doppeln. Der
    # Selektor davor würde die Frage nicht beantworten, sondern verschieben.
    "backend/main.py::get_database_stats",                 # zählt GERÄTE
    "backend/services/monats_fakten/roh.py::_erzeuger_aktiv",  # „war einer aktiv?"
    "backend/api/routes/monatsabschluss/views.py::get_naechster_monat",
    "backend/api/routes/monatsdaten.py::_legacy_hinweis",  # `pv_ziel_aktiv`
    # N-662 (10.10.2026): keine Σ einer Erzeugung über die Erzeuger-Menge, sondern zwei getrennte ROLLEN je Typ —
    # die String-Zähler als Gegengröße des Anlagenzählers (nur Module OHNE Balkonkraftwerk-Parent) und der Abzug von der Einspeisung (je
    # Balkonkraftwerk sein Kanal ODER, abgetreten ohne eigenen, die Kanäle seiner Kinder — nie beide). Eltern und Kind
    # können sich so nicht doppeln; der Selektor beantwortete die Frage „wer ist ein String?" nicht.
    "backend/services/daten_checker/datenquelle/zaehler_steht.py::_check_pv_zaehler_steht",
    # RF-53 (5.11.2026): bis dahin stand hier `_helpers.py::_get_tagespeaks_aus_ha_lts`; die Typ-Menge
    # `pv_typ = {"pv-module", "balkonkraftwerk"}` steht seitdem in seiner Auswahl-Phase. Sie WÄHLT nur die
    # Leistungs-Entities (`leistung_w` je Investition, sonst `pv_gesamt_w`) und summiert nichts; die Σ max je
    # Stunde bildet die Phase `_peak_pv_aus_lts` über genau diese Auswahl.
    # N-775 (5.11.2026): die Auswahl läuft seitdem durch `bkw_kinder_decken_vollstaendig` (die Entity eines BKW,
    # dessen Kinder alle messen, entfällt) und ist damit auch über `_P11_SELEKTOR_AUFRUFE` gedeckt; die Teil-Deckung
    # kürzt `_bkw_rest_der_stunde` über `bkw_restwerte`. Bis dahin zählten BKW und messende Kinder beide (die
    # Abfrage lud keine Elternschaft). Der Eintrag bleibt, weil `test_p11_ausnahmen_sind_alle_erreichbar` ihn
    # nicht als tot meldet (die Funktion bildet die Menge weiter); er ist seit N-775 redundant zum Selektor-Aufruf.
    "backend/services/energie_profil/_helpers.py::_lts_sensoren_je_rolle",
    # LADEPFAD, keine Summe: holt die Erzeuger-Zeilen aus der DB und reicht sie
    # weiter. Die Menge wird erst in `soll_fuer_monat` gebildet — dort läuft sie
    # durch den Selektor, und zwar NACH dem Zeitfilter. Den Selektor schon beim
    # Laden anzuwenden wäre sogar falsch: er entscheidet je Monat, und ein BKW,
    # das seine kWp erst später abtritt, dürfte für die früheren Monate nicht
    # fehlen (#387/F-45, `services/pvgis_soll.py`).
    "backend/services/pvgis_soll.py::lade_erzeuger",
    # Derselbe Fall, dieselbe Begründung (F-58): LADEPFAD. `baue_tage_werte`
    # holt die Erzeuger-Zeilen und reicht sie an
    # `core/berechnungen/anlagen_kwp.py::anlagen_kwp` weiter — DORT läuft der
    # Selektor, und zwar je Tag nach dem Zeitfilter. Den Selektor schon beim
    # Laden anzuwenden wäre auch hier falsch: ein BKW, das seine kWp erst
    # später an Modul-Kinder abtritt, dürfte an den früheren Tagen des
    # Zeitraums nicht fehlen.
    "backend/services/energie_profil/tage_werte.py::baue_tage_werte",
    # ⚠ Der ANSCHAFFUNGS-Anker: `get_naechster_monat` und `monats_luecken`
    # fragen, ab wann ein Monat erfasst sein SOLL. Ein abtretendes BKW gehört
    # dort dazu — es ist am Netz, seit es angeschafft wurde, unabhängig davon,
    # wer heute seine kWp trägt. Den Selektor hier anzuwenden würde den
    # erwarteten Monatsbereich verkürzen (die Klasse aus ARCHITEKTUR §4: zwei
    # Datums-Ebenen, zwei Fragen).

    # Vorlage 7b (18.09.2026): bis dahin im Funktionskörper von `get_finanz_prognose`
    # und dort über den Selektor-Aufruf des Lade-Abschnitts unsichtbar. Die Liste
    # `PV_RELEVANTE_TYPEN` bildet KOSTEN-Töpfe (Mehrkosten je Typ für die Response),
    # keine Erzeuger-Menge: ein abtretendes BKW hat trotzdem Geld gekostet und
    # gehört in den PV-System-Topf — der Selektor würde es dort streichen.
    "backend/api/routes/aussichten/finanz_eingaenge.py::investitionen_und_parameter",

    # ── 3. Schreib-, Import-, Migrations- und Checker-Pfade ────────────────
    "backend/services/energie_profil/aggregator.py::lade_stammdaten",
    "backend/services/snapshot/keys.py::_categorize_counter",
    "backend/services/snapshot/komponenten_beitraege.py::investition_beitraege",
    "backend/core/database.py::_migrate_connector_field_inv_map_backfill",
    # RF-65 (5.11.2026): bis dahin stand hier `::_check_energieprofil_abdeckung`. Die Typ-Menge liegt seitdem in der
    # Phase `_abdeckung_je_investition`, die den Selektor ruft (`traegt_erzeugungsgroessen_selbst`, F-39) — der
    # Suchlauf stellt sie damit selbst frei; der Eintrag war schon am HEAD nicht tragend (Nachmessung 5.11.) und entfällt.
    "backend/services/daten_checker/monatsdaten.py::_check_monatsdaten_vollstaendigkeit",
    "backend/services/daten_checker/stammdaten.py::_check_stammdaten",
    # Prüft JE GERÄT (Ausrichtung, kWp, Kosten gepflegt?) und bildet keine
    # Anlagensumme — ein abtretendes BKW braucht seine Stammdaten weiterhin,
    # allen voran die Wechselrichter-Leistung, die es NICHT abtritt.
    "backend/services/daten_checker/stammdaten.py::_check_investitionen",
    # ⚠ Der Schreibpfad adressiert bewusst BEIDE: hängen Module am BKW, schreibt
    # `services/erzeuger_ziel.py::loese_ziel` an die Kinder, sonst an das BKW
    # selbst. Ein Selektor würde dem BKW ohne Kinder seinen Empfänger nehmen.
    # (Erst mit der dritten Erkennungsform aus F-32 überhaupt sichtbar geworden —
    # die Typ-Liste `ZIEL_ERLAUBTE_TYPEN` heißt nicht `…ERZEUGER_TYPEN`.)
    "backend/services/erzeuger_ziel.py::loese_ziel",

    # ── 3b. Sie IMPLEMENTIEREN die Abtretung, statt sie anzuwenden ─────────
    # (`monats_fakten/roh.py::falte` stand hier bis Päckchen X, 9.11.2026: seit die leere `pv-module`-Phase entfallen
    # ist, vergleicht `falte` den Typ nicht mehr getrennt auf beide Erzeuger und bildet die Menge nicht — die Abtretung
    # in `_falte_bkw` über `abgetretene_bkw` ist unverändert.)
    # `pv_monatswerte.py::_lade_bkw_aggregate` ist die GEGENRICHTUNG: sie sucht
    # gezielt die abtretenden BKW, um deren Monatswert als Lückenfüller der
    # Kinder zu verwenden (P7, Stufe 2). Ein Selektor davor lieferte immer `{}`.

    "backend/services/pv_monatswerte.py::_lade_bkw_aggregate",

    # ── 4. Per-Investition-Sichten: keine Anlagensumme ─────────────────────
    # Hier ist die Ableitung im kWp-SoT zuständig (`get_bkw_kwp` liest die
    # geladenen Modul-Kinder, E5), nicht ein Mengen-Selektor.
    "backend/api/routes/investitionen/schemas.py::leistung_kwp_effektiv",   # Vorlage 5 (18.09.2026): crud.py → schemas.py
    "backend/api/routes/pvgis.py::get_pvgis_modul_prognose",
    "backend/services/pdf/builders/anlagendokumentation.py::_build_investition_tech_grid",
    # RF-9 (Serie „Funktion vor Datei"): die Komponenten-Auflistung des Jahresberichts — je Investition die
    # kWp-Spalte der Erzeuger-Typen über `get_erzeuger_kwp`, keine Anlagensumme. Bis RF-9 stand sie in
    # `build_jahresbericht_context`, das den Selektor (String-Vergleich) selbst rief und damit freigestellt war.
    "backend/services/pdf/builders/jahresbericht.py::_kontext_investitionen",

    # ── 4b. Live-Pfad: eine Entity-Zuordnung, keine Σ einer Größe ──────────
    # ⛔ Hier standen bis N-536 (20.09.2026) VIER Einträge mit der Begründung
    # „die Zuordnung folgt dem Sensor, nicht der Struktur … wer BKW und Module
    # mappt, beschreibt dieselbe Energie zweimal — genau wie heute schon bei
    # Wechselrichter + Modul-Sensoren". **Der zweite Halbsatz beschrieb einen
    # Zustand, den es nicht gibt:** `SKIP_TYPEN = {"wechselrichter"}` überspringt
    # den Wechselrichter an jeder Live-Stelle, das Balkonkraftwerk nie. Seit
    # N-266 spielt ein BKW mit Kindern dieselbe Trägerrolle — und wurde als
    # einziger Träger doppelt gezählt (Melder Kai2, Forum T89667 #354:
    # „Solarleistung 167 W" für 84 gemessene Watt).
    #
    # Die drei Summen-Stellen implementieren die Abtretung jetzt selbst
    # (`bkw_restwerte` / `kuerze_bkw_in_werte_map` / `bkw_kinder_decken_vollstaendig`)
    # und sind damit über `_P11_SELEKTOR_AUFRUFE` freigekauft — sie brauchen
    # hier keinen Eintrag mehr. Der **Kern** der alten Begründung gilt
    # unverändert und ist in der Formel aufgehoben: ohne Werte seiner Kinder
    # ist der Rest der ganze BKW-Wert, die einzige Live-Quelle bleibt also
    # erhalten.
    #
    # Was bleibt, ist die eine Stelle, die wirklich nur eine Entity AUSWÄHLT
    # und keine Größe summiert:
    "backend/services/live_tagesverlauf_service.py::_resolve_counter_eid",

    # ── 5. Durchreicher an eine Stelle, die den Selektor trägt ─────────────
    # Sie laden die Menge und geben sie weiter an `orientierungs_gruppen` bzw.
    # `zuordne_grenzen` — dort läuft der Selektor. Ihn hier ZUSÄTZLICH
    # anzuwenden wäre schlimmer als redundant: `zuordne_grenzen` braucht die
    # UNGEFILTERTE Menge, sonst finden die Modul-Kinder die AC-Grenze ihres
    # Balkonkraftwerks nicht mehr (s. dortiger Docstring).
    "backend/api/routes/live_wetter.py::get_live_wetter",
    # Dieselbe Bauform wie `get_live_wetter` (05.09.2026, #395 / N-388): laden
    # die Menge und reichen sie an `_get_pv_orientierungsgruppen` weiter —
    # der Export-Sensor für die Verbrauchsprognose und der Wetter-Nachzug des
    # Altbestands. `orientierungs_gruppen` trägt den Selektor.
    "backend/services/verbrauchsprognose_heute.py::verbrauchsprognose_heute",
    "backend/services/energie_profil/archiv_nachzug.py::wetter_nachziehen_bereich",
    "backend/api/routes/energie_profil/prognose.py::get_tagesprognose",
    "backend/services/prognose_kanon.py::pv_invs_im_horizont",
    # ⭐ N-386 (2026-09-04): dieselbe Kategorie, aber aus dem ZEITGRUND, den
    # die Fehlermeldung dieses Wächters selbst nennt („der Selektor läuft NACH
    # dem Zeitfilter"). Die Stelle gibt ihre Menge an
    # `pv_monatswerte.lade_pv_je_monat` weiter, und der Selektor sitzt dort in
    # der MONATSSCHLEIFE — hinter `ist_aktiv_im_monat`. Ein Aufruf hier liefe
    # davor und nähme einem Balkonkraftwerk seine Erzeugung auch in Monaten,
    # in denen es seine Modul-Kinder noch gar nicht gab; genau dieser Zustand
    # war bis zum 04.09. ausgeliefert (rückwirkender Verlust nach dem Zuordnen).
    "backend/api/routes/monatsdaten.py::get_monatsdaten",
    # `daten_checker/_helpers.py::_get_pv_erzeugung_map` stand bis 08.10.2026 hier (N-386); seit N-640 liest die Map
    # aus den Monats-Fakten und bildet die Erzeuger-Menge nicht mehr (Abtretung je Monat in den Fakten).
})


def _p11_mengen_funktionen() -> dict[str, list[int]]:
    """`modul.py::funktion` → Zeilen, an denen die PV-Erzeuger-Menge gebildet wird.

    Erkannt wird beides: der benannte SoT (`PV_ERZEUGER_TYPEN`) und die
    ausgeschriebene Form — ein Container-Literal, das **beide** Typ-Strings
    enthält. Die zweite Form ist die, aus der die acht BKW-Varianten entstanden
    sind; ein Wächter, der nur die Konstante kennt, sähe sie nicht.
    """
    treffer: dict[str, list[int]] = {}

    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul == _P11_SELEKTOR:
            continue
        stapel: list[str] = []

        def ist_menge(knoten: ast.AST) -> bool:
            if isinstance(knoten, ast.Name) and (
                knoten.id in _P11_MENGEN_NAMEN
                or knoten.id.endswith(_P11_MENGEN_SUFFIX)
            ):
                return True
            if isinstance(knoten, (ast.Tuple, ast.List, ast.Set)):
                werte = {
                    e.value for e in knoten.elts
                    if isinstance(e, ast.Constant) and isinstance(e.value, str)
                }
                return {"pv-module", "balkonkraftwerk"} <= werte
            return False

        def getrennte_typ_vergleiche(knoten: ast.AST) -> bool:
            """Dritte Form: die Menge entsteht über ZWEI getrennte Typ-Vergleiche.

            ⚠ **Die Blindstelle, an der F-32 sich verstecken konnte.**
            ``solar_prognose.py::get_solar_prognose_endpoint`` lädt die Module und
            die Balkonkraftwerke in **zwei** Queries (``Investition.typ ==
            "pv-module"`` und ``== "balkonkraftwerk"``) und addiert die Listen —
            es gibt dort kein Container-Literal, also sah der Wächter oben nichts.
            Genau diese Funktion hat den Selektor bis F-32 nicht angewendet: das
            abtretende BKW hätte eine dritte String-Zeile mit seiner alten
            Einzel-Ausrichtung beigetragen.

            Gemessen (17.08.): baumweit **neun** Funktionen vergleichen beide
            Typen getrennt; sieben davon kaufen sich über den Selektor frei oder
            stehen schon klassifiziert in `P11_AUSNAHMEN`. Die enge Form (nur
            ``<x>.typ == "<literal>"``) ist deshalb trennscharf — die weite
            Variante (irgendwo beide Strings in der Funktion) lieferte 13
            Kandidaten bei einem echten Treffer und wurde verworfen.
            """
            vergleiche: set[str] = set()
            for n in ast.walk(knoten):
                if not isinstance(n, ast.Compare):
                    continue
                if not (
                    isinstance(n.left, ast.Attribute) and n.left.attr == "typ"
                ):
                    continue
                for c in n.comparators:
                    if isinstance(c, ast.Constant) and isinstance(c.value, str):
                        vergleiche.add(c.value)
            return {"pv-module", "balkonkraftwerk"} <= vergleiche

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                if getrennte_typ_vergleiche(knoten):
                    treffer.setdefault(f"{modul}::{knoten.name}", []).append(
                        knoten.lineno
                    )
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            if ist_menge(knoten):
                schluessel = f"{modul}::{stapel[-1] if stapel else '<modul>'}"
                treffer.setdefault(schluessel, []).append(
                    getattr(knoten, "lineno", 0)
                )
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)

    return treffer


def _p11_funktionen_mit_selektor() -> set[str]:
    """`modul.py::funktion` aller Funktionen, die den Selektor aufrufen."""
    mit: set[str] = set()
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        stapel: list[str] = []

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            if (
                isinstance(knoten, ast.Call)
                and getattr(knoten.func, "id", None) in _P11_SELEKTOR_AUFRUFE
            ):
                # ⚠ Für den GANZEN Rahmen-Stapel eintragen, nicht nur für die
                # innerste Funktion. `_erzeugung_ausgebaut` bildet die Menge und
                # ruft den Selektor in seiner verschachtelten `_kwp`-Hilfe — die
                # Stelle IST gedeckt, und der erste Entwurf dieses Wächters
                # meldete sie trotzdem als offen.
                for rahmen in (stapel or ["<modul>"]):
                    mit.add(f"{modul}::{rahmen}")
                if not stapel:
                    mit.add(f"{modul}::<modul>")
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)
    return mit


def test_p11_pv_erzeuger_menge_laeuft_durch_den_selektor():
    """Baumweit: keine neue Σ über `{pv-module, balkonkraftwerk}` ohne Selektor."""
    mit_selektor = _p11_funktionen_mit_selektor()
    offen = sorted(
        f"{schluessel} (Z. {zeilen[0]})"
        for schluessel, zeilen in _p11_mengen_funktionen().items()
        if schluessel not in mit_selektor and schluessel not in P11_AUSNAHMEN
    )

    assert offen == [], (
        f"{len(offen)} Funktionen bilden die PV-Erzeuger-Menge ohne Selektor: {offen}\n"
        "Seit N-266 darf ein `balkonkraftwerk` Parent von `pv-module` sein — "
        "Eltern und Kind liegen damit in DERSELBEN Typ-Menge. Ein BKW mit "
        "Modul-Kindern hat kWp, Erzeugung und Ausrichtung an die Kinder "
        "abgetreten; wer über die Menge summiert, filtert sie vorher durch "
        "`core/berechnungen/erzeuger_traeger.py::erzeuger_traeger`.\n"
        "⚠ Der Selektor läuft NACH dem Zeitfilter, nicht davor: in einem Monat "
        "vor der Anschaffung der Module trägt das BKW seine Größen noch selbst.\n"
        "Reine Typ-Filter (»ist das ein PV-Erzeuger?«), Schreib-/Import-/"
        "Zuordnungspfade und per-Investition-Sichten gehören mit Begründung in "
        "P11_AUSNAHMEN — jede Anlagensumme gehört durch den Selektor."
    )


def test_p11_ausnahmen_sind_alle_erreichbar():
    """Kein Eintrag in `P11_AUSNAHMEN` zeigt auf eine verschwundene Stelle.

    Ohne diese Probe wächst die Liste mit jedem Umbau weiter und behält
    Freistellungen für Code, den es nicht mehr gibt — dann deckt sie eines Tages
    eine Stelle, die niemand geprüft hat (die N-182-Klasse im Wächter selbst).
    """
    vorhanden = set(_p11_mengen_funktionen())
    toter_eintrag = sorted(P11_AUSNAHMEN - vorhanden)
    assert toter_eintrag == [], (
        f"P11_AUSNAHMEN nennt Stellen, die die Menge nicht mehr bilden: "
        f"{toter_eintrag} — Eintrag löschen."
    )


def test_p11_selektor_ist_ohne_lazy_zugriff_gebaut():
    """Der Selektor liest `parent_investition_id`, NICHT `children`.

    ``children`` ist ein Lazy-Backref; ein Zugriff darauf liefe in async
    SQLAlchemy auf ``MissingGreenlet`` — genau die Schranke, die im Register als
    „hart" geführt wurde und an der die Ableitung scheiterte, solange sie im
    Dispatcher sitzen sollte. Ohne diese Probe könnte ein späterer Umbau den
    Selektor auf `children` umstellen: er wäre in den Unit-Tests grün (Doubles
    haben die Beziehung) und in jeder Route ein 500er.
    """
    quelle = (_BACKEND / "core/berechnungen/erzeuger_traeger.py").read_text()
    assert "parent_investition_id" in quelle
    assert ".children" not in quelle, (
        "`children` ist ein Lazy-Backref — der Selektor arbeitet auf der "
        "übergebenen Menge über die Spalte `parent_investition_id`."
    )


# ============================================================================
# P12 — eine Arbeitszahl entsteht nur im Layer
# ============================================================================
#
# **Die Regel:** Ein Quotient aus einer Wärme- und einer Stromgröße entsteht
# ausschließlich in `core/berechnungen/waermepumpe_kennzahl.py::arbeitszahl`.
# Jede andere Stelle liest das Ergebnis (`Arbeitszahl.wert`) samt Begründung
# (`.grund`).
#
# **Warum ausgerechnet diese Kennzahl einen baumweiten Wächter braucht.** Sie
# ist die einzige in eedc, die **nicht erscheinen darf**, wenn Zähler und Nenner
# verschieden abgegrenzt sind — SOLL §1 („dasselbe Gerät, dieselbe Funktion,
# denselben Zeitraum"), §4.2 (vier Lagen) und §5 (Bauartmischung). Eine rohe
# Division kann von alldem nichts wissen: nicht von der Anwender-Angabe
# „Heizstab auf dem Zähler", nicht vom funktionsfremden Strom (Kühlen, Lüften,
# Entfeuchten), nicht von aus `Strom × JAZ` abgeleiteter Wärme — die durch
# denselben Strom geteilt exakt die gepflegte JAZ zurückgibt und dabei aussieht
# wie eine Messung.
#
# **Die Fläche ist an dieser Bauform dreimal gescheitert**, jedes Mal mit
# demselben Muster „dieselbe Anlage, zwei Aussagen":
#   • **W-3**  — dieselbe Frage an drei Stellen, eine davon im Client
#   • **W-15** — der Hub sagte 2,31, das Cockpit 3,00 für denselben Monat
#   • **P12**  — am 02.09.2026 rechneten HA-Sensor, Jahresbericht-PDF, die
#                Werte-Tabelle, der Monats-/Saisonvergleich und der
#                Effizienz-Trend noch selbst; der Community-Payload sendet die
#                Mengen, aus denen der Server serverseitig dividiert.
#
# Der Melder-Fall: eine Anlage mit Wärmepumpe **und** Split-Klimaanlage. Beide
# Ströme im Nenner, nur eine Wärme im Zähler ⇒ angezeigt **0,7**, während die
# Wärmepumpe selbst bei **2,2** liegt. Die Zahl beschreibt kein Gerät der Anlage;
# sie bewegt sich mit dem Betrieb des ungezählten Geräts statt mit Effizienz.
#
# **Grenze, gemessen und benannt:** Der Wächter ist namensbasiert. Wer beide
# Größen erst in neutral benannte Variablen legt (`a / b`), läuft vorbei —
# dieselbe Grenze wie bei P3-a (`getattr`-Zweig) und `check:co2-roh`. Die
# Client-Hälfte hält `npm run check:cop-roh`.

P12_SOT_MODUL = "backend/core/berechnungen/waermepumpe_kennzahl.py"

#: Namensteile, die eine Wärme- bzw. Stromgröße kennzeichnen. `heiz` deckt
#: `heizenergie_kwh`/`heizwaerme` mit ab — beide Schreibweisen kommen im Baum vor.
P12_WAERME_TEILE: tuple[str, ...] = ("waerme", "wärme", "heiz", "kaelte", "kälte")
P12_STROM_TEILE: tuple[str, ...] = ("strom",)

#: Bewusst freigestellt — Form `modul.py` oder `modul.py::zeile`.
#: **Leer, und das ist die Aussage:** Es gibt im Backend keine zweite Stelle,
#: die eine Arbeitszahl bildet. Wer hier etwas einträgt, begründet im Klartext,
#: warum sein Quotient KEINE Arbeitszahl ist.
P12_BASELINE_AUSNAHMEN: frozenset[str] = frozenset()


def _p12_namen(knoten: ast.AST) -> str:
    """Alle Bezeichner unterhalb eines Knotens, kleingeschrieben verkettet.

    Deckt Attributketten (`f.wp.waerme_kwh`), Indexzugriffe
    (`d["heizenergie_kwh"]`) und einfache Namen in einem Durchgang ab — der
    Nenner steht im Baum in allen drei Formen.
    """
    teile: list[str] = []
    for k in ast.walk(knoten):
        if isinstance(k, ast.Name):
            teile.append(k.id)
        elif isinstance(k, ast.Attribute):
            teile.append(k.attr)
        elif isinstance(k, ast.Constant) and isinstance(k.value, str):
            teile.append(k.value)
    return " ".join(teile).lower()


def _p12_fundstellen() -> list[str]:
    """Divisionen `Wärmegröße / Stromgröße` außerhalb des Layer-SoT."""
    treffer: list[str] = []
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        if modul == P12_SOT_MODUL or modul in P12_BASELINE_AUSNAHMEN:
            continue
        for knoten in ast.walk(baum):
            if not (isinstance(knoten, ast.BinOp) and isinstance(knoten.op, ast.Div)):
                continue
            zaehler = _p12_namen(knoten.left)
            nenner = _p12_namen(knoten.right)
            if not any(t in zaehler for t in P12_WAERME_TEILE):
                continue
            if not any(t in nenner for t in P12_STROM_TEILE):
                continue
            # Der Nenner darf nicht selbst eine Wärmegröße sein — `waerme /
            # waerme_mit_ersatz` ist ein Anteil, keine Arbeitszahl.
            if any(t in nenner for t in P12_WAERME_TEILE):
                continue
            ort = _ort(pfad, knoten)
            if f"{modul}::{knoten.lineno}" in P12_BASELINE_AUSNAHMEN:
                continue
            treffer.append(f"  {ort} — {zaehler.strip()[:40]!r} / {nenner.strip()[:40]!r}")
    return sorted(treffer)


def test_p12_arbeitszahl_nur_im_layer():
    """Keine Datei außer dem SoT bildet `Wärme / Strom` (**ADR-002/P12**)."""
    verstoesse = _p12_fundstellen()
    assert not verstoesse, (
        "Eine Arbeitszahl entsteht nur in "
        f"{P12_SOT_MODUL}::arbeitszahl:\n" + "\n".join(verstoesse) + "\n\n"
        "Sie darf NICHT erscheinen, wenn Zähler und Nenner verschieden "
        "abgegrenzt sind (SOLL §1/§4.2/§5) — das weiß nur der Layer: "
        "Bauartmischung, Geräte ohne Wärmemeldung, Heizstab am Zähler, "
        "abgeleitete Wärme und funktionsfremder Strom im Nenner.\n"
        "Richtig: `arbeitszahl(waerme, strom, waerme_abgeleitet_kwh=…, "
        "strom_funktionsfremd_kwh=…, abgrenzung_verletzt=abgrenzungs_grund(…))` "
        "und BEIDES ausliefern — `.wert` UND `.grund`.\n"
        "Ein Quotient, der KEINE Arbeitszahl ist, gehört mit Klartext-"
        "Begründung in P12_BASELINE_AUSNAHMEN."
    )


# ============================================================================
# P13 — Die Bauart einer Wärmepumpe entscheidet keine Größe (SOLL Wärme/Klima R1)
# ============================================================================
#
# **Die Regel** (`plans/soll-waerme-klima.md` §3.2a, R1, 26.08.2026): *Angeboten
# wird jede Größe, die das Gerät liefern kann — und was es liefern kann, sagt der
# zugeordnete Zähler, nicht seine Bauart.* Es gibt **keine** bauartabhängige
# Feldliste. Die Bauart (`wp_art`) darf drei Dinge: **vorschlagen** (Vorbelegung,
# Beschriftung, weiche Herabstufung — „die Bauart schlägt nur vor", `cf3b0a16`),
# eine **Kennzahl abgrenzen** (zwei Bauarten ergeben keine gemeinsame Arbeitszahl,
# E1/§5/R2) und als **Stammdatum** reisen. Sie darf nie entscheiden, welche Größe
# gemessen, gefordert oder gezeigt wird — das ist die Bauform, an der W-1, W-2,
# W-12 und N-304/N-379 gescheitert sind, jedes Mal mit demselben Muster:
# *dieselbe Anlage, zwei Flächen, gegenteilige Aussage.*
#
# **Warum ein Wächter und keine Regression.** Zwischen 20.08. und 05.09.2026 kamen
# **sechs** neue Bauart-Leser dazu, im Schnitt einer alle drei Tage. Der vom
# 03.09. (`b9807ac4`) entschied die Warmwasser-**Achse** nach Bauart — zwei Tage
# später (`67ddcc54`, #404) wurde genau das auf Beleglage umgebaut, weil der
# Maintainer fragte „passt das ins Konzept?". Zwei Regressionen auf benannte
# Stellen (`test_i5c_…`, `test_klima_die_bauart_unterdrueckt_die_hinweise_NICHT_mehr`)
# haben ihn nicht gefangen; sie fangen die Stelle nicht, die es heute noch nicht
# gibt. Dieser Wächter stellt die Frage als roten Test: **jede Funktion, die die
# Bauart liest, steht klassifiziert in `P13_AUSNAHMEN` — mit ihrer Gruppe.**
#
# **Was er erkennt** (`_p13_bauart_leser`): Aufrufe von `ist_luft_luft_waermepumpe`
# / `ist_brauchwasser_waermepumpe`, den Zugriff `PARAM_WAERMEPUMPE["WP_ART"]`,
# das Attribut bzw. Keyword `bauarten_gemischt` und die Literale `"wp_art"`,
# `"luft_luft"`, `"luft_wasser"`, `"brauchwasser"`. Funktions-granular wie P10/P11.
#
# **Was er NICHT sieht** (gehört in die „gesichert durch"-Spalte von ADR-002):
# Semantik. Ob ein neuer Leser Gruppe 2 oder ein R1-Verstoß ist, entscheidet, wer
# ihn einträgt — der Wächter erzwingt nur, dass die Frage gestellt wird. Und einen
# Leser über einen Alias (`params.get(art_key)`) — dieselbe Grenze wie P3-a/`getattr`.
#
# ⚠ **Gruppe 4 (`P13_NOCH_NICHT_GEMESSEN`) ist der offene Rest:** vier
# Daten-Checker-Stellen, die nach Bauart **fordern oder schweigen**, statt den
# Zähler zu fragen. Sie werden im Matrix-Durchgang (Vorlage B, Paket Daten-
# Checker) einzeln gemessen — Konformitätsfehler oder erlaubte Herabstufung. Die
# Liste hat eine Obergrenze und wird danach leer gehalten (das P10-Vorgehen).

_P13_HELFER: frozenset[str] = frozenset({
    "ist_luft_luft_waermepumpe",
    "ist_brauchwasser_waermepumpe",
})
_P13_ATTRIBUTE: frozenset[str] = frozenset({"bauarten_gemischt"})
_P13_LITERALE: frozenset[str] = frozenset({
    "wp_art", "luft_luft", "luft_wasser", "brauchwasser",
})

#: Klassifizierte Leser, Form `modul.py::funktion` (Modulebene: `<modul>`).
P13_AUSNAHMEN: frozenset[str] = frozenset({
    # ── 0. Definition / Registry — hier ENTSTEHT die Bauart bzw. ihre Bedingung ─
    "backend/core/investition_parameter.py::<modul>",             # Default luft_wasser
    "backend/core/investition_parameter.py::ist_luft_luft_waermepumpe",
    "backend/core/investition_parameter.py::ist_brauchwasser_waermepumpe",
    # Vorlage 3 (18.09.2026): `core/field_definitions.py` ist ein Paket — die Literale stehen in
    # der Registry und im Bedingungs-Modul, der Auswerter im Bedingungs-Modul.
    "backend/core/field_definitions/registry.py::<modul>",        # `bedingung`-Literale (N-304, B5)
    "backend/core/field_definitions/bedingungen.py::<modul>",     # `bedingung`-Literale (N-304, B5)
    "backend/core/field_definitions/bedingungen.py::_bedingungs_werte",  # der EINE Auswerter
    "backend/core/field_definitions/registry.py::_betriebsart_felder",   # weiche Bedingung je Innengerät
    "backend/core/betriebsmodus.py::<modul>",                     # Modus-Wort „brauchwasser" → Funktion Warmwasser

    # ── 1. Kennzahl-Abgrenzung (E1 · §5 · R2): zwei Bauarten, keine gemeinsame Zahl ─
    # Die Bauart bestimmt hier die ABGRENZUNG einer Kennzahl, nicht das
    # Feldangebot. `bauarten_gemischt` kommt aus den Stammdaten (monats_fakten)
    # und wird an `abgrenzungs_grund` gereicht — P12 hält, dass daraus nie eine
    # rohe Division wird.
    "backend/services/monats_fakten/roh.py::_falte_wp",           # zählt luft_luft/luft_wasser je Block (RF-62: Phase von `_RohMonat.falte`)
    # RF-71 (5.11.2026): `get_tag_detail` ist ein Orchestrator und liest die Bauart nicht mehr; beide Ketten, die
    # `bauarten_gemischt` lesen (`abgrenzungs_grund` der Block-Lage — Bauarten des Tages über `ist_luft_luft_waermepumpe`,
    # nur Geräte mit Strom des Tages —, `abgrenzung_je_funktion` nach SOLL §3.2b), stehen in der Phase `_abgrenzung_tag`
    # — dieselbe Abgrenzung einer Kennzahl wie bisher, kein Feldangebot.
    "backend/api/routes/energie_profil/tag.py::_abgrenzung_tag",  # dieselbe Frage je Tag (Vorlage 4: views.py → tag.py)
    # Vorlage 2 (18.09.2026): die R2-/SOLL-3.2b-Abgrenzung zog aus dem Endpunkt nach waerme.py.
    # RF-67 (5.11.2026): `waerme_klima_monat` ist ein Orchestrator und liest die Bauart nicht mehr; beide Ketten, die
    # `bauarten_gemischt` lesen (`abgrenzungs_grund` der anlagenweiten Lage, `abgrenzung_je_funktion` nach SOLL §3.2b),
    # stehen in der Phase `_wp_abgrenzung` — dieselbe Abgrenzung einer Kennzahl wie bisher, kein Feldangebot.
    "backend/api/routes/aktueller_monat/waerme.py::_wp_abgrenzung",
    "backend/api/routes/cockpit/komponenten.py::get_komponenten_zeitreihe",
    "backend/api/routes/monatsdaten_aggregiert.py::_arbeitszahl_des_monats",
    # B6/Y-2 (05.09.2026): Jahresroute UND PDF-Jahresbericht lesen die Abgrenzung
    # jetzt über EINE Service-Funktion — bis dahin standen beide einzeln hier,
    # mit je eigener Faltung (der Bericht warf den Grund weg).
    "backend/services/waermepumpe_jahreskennzahlen.py::waermepumpe_jahreskennzahlen",
    "backend/services/community_service.py::_monatswert",         # Flag im Payload (N-367)
    # SOLL §3.2b (10.09.2026): die Schwester von `abgrenzungs_grund` — sie sagt
    # nicht WARUM gesperrt wird, sondern WO. Sie liest `bauarten_gemischt` aus
    # demselben Grund und trifft dieselbe Art Entscheidung (Abgrenzung einer
    # Kennzahl), nur je Funktion statt für den ganzen Block.
    #
    # ⭐ **Sie schwächt R1, statt es zu verletzen:** Bis hierher sperrte die
    # gemischte Bauart BEIDE Funktionszahlen; jetzt entscheidet die
    # Geräte-Deckung je Funktion, und die Bauart tritt nur noch als Grund-TEXT
    # auf. Die Trennlinie ist die Abgrenzung, nicht die Bauart.
    "backend/core/berechnungen/waermepumpe_kennzahl.py::abgrenzung_je_funktion",

    # ── 2. Vorschlag: Vorbelegung · Beschriftung · weiche Herabstufung ────────
    "backend/core/field_definitions/bedingungen.py::get_feld_bedarf",  # Pflicht → optional, nie weg (N-86)
    # ⛔ `crud.py::_wp_nicht_bewertbar` (heute `roi.py`) stand hier bis WK-15c (14.09.2026) — die
    # Vorbelegungs-Sperre fragte `ist_luft_luft_waermepumpe`. Sie fragt jetzt die
    # **Achsen** (`feld_urteil`) und liest die Bauart nicht mehr; der Eintrag wäre
    # tot und die Liste ist damit um einen Leser kürzer.

    # ── 3. Stammdatum: die Bauart reist als Eigenschaft ──────────────────────
    # RF-83 (5.11.2026): `prepare_community_data` ist ein Orchestrator und liest die Bauart nicht mehr; die Wärmepumpen-
    # Art der ersten Wärmepumpe (`PARAM_WAERMEPUMPE["WP_ART"]`) und ihr Schlüssel `wp_art` im Datensatz stehen in der Phase
    # `_payload` — dieselbe Eigenschaft wie bisher, der Server nimmt sie für den fairen JAZ-Vergleich und rechnet nichts.
    "backend/services/community_service.py::_payload",

    # ── 2b. Hinweis-Auswahl: die Bauart schlägt vor, die Beleglage ergänzt ────
    # B2 (05.09.2026): `_check_klima_modus_sensor` bietet den Modus-Hinweis an
    # Geräten an, die heizen UND kühlen — an einer Split-Klimaanlage ist das der
    # Regelfall (Bauart als VORSCHLAG, keine Forderung: INFO, freiwillig), und
    # zusätzlich an jedem Gerät mit zugeordneter oder gepflegter Kühl-Spur
    # (Beleglage, bauartblind). Die Bauart entscheidet hier kein Feld und keine
    # Erwartung, nur ob ein Angebot gezeigt wird.
    "backend/services/daten_checker/datenquelle/klima.py::_check_klima_modus_sensor",   # Vorlage 9 (18.09.2026): datenquelle.py → Unterpaket datenquelle/
})

#: Gruppe 4 — nach Bauart FORDERN oder SCHWEIGEN, statt den Zähler zu fragen.
#: R1-Verdacht, einzeln zu messen (Vorlage B, Paket Daten-Checker). Die Liste
#: darf nur schrumpfen; `P13_NOCH_NICHT_GEMESSEN_MAX` ist ihr heutiger Stand.
P13_NOCH_NICHT_GEMESSEN: frozenset[str] = frozenset()
# ✅ Geleert mit B2 (05.09.2026, Matrix-Durchgang Paket Daten-Checker): Die vier
# Stellen fragen jetzt die REGISTRY (`feld_urteil` · `feld_herabgestuft` ·
# `pflicht_felder_am_geraet` · `get_feld_bedarf` · `groesse_gibt_es_am_geraet`)
# statt der Bauart — Erwartung, Schweigen und Label kommen damit aus derselben
# Quelle wie die Zuordnungs-Fläche und der Monatsabschluss. Der Modus-Hinweis
# (`_check_klima_modus_sensor`) liest die Bauart weiter, als VORSCHLAG neben der
# Kühl-Beleglage — klassifiziert in Gruppe 2b. Die Liste bleibt leer; die
# Obergrenze steht auf 0 und hält sie leer (das P10-Vorgehen).
P13_NOCH_NICHT_GEMESSEN_MAX = 0


def _p13_bauart_leser() -> dict[str, set[str]]:
    """`modul.py::funktion` → Formen, in denen die Bauart dort gelesen wird."""
    treffer: dict[str, set[str]] = {}
    for pfad, baum in _quelldateien():
        modul = f"backend/{pfad.relative_to(_BACKEND).as_posix()}"
        stapel: list[str] = []

        def form(knoten: ast.AST) -> Optional[str]:
            if isinstance(knoten, ast.Call) and getattr(knoten.func, "id", None) in _P13_HELFER:
                return f"aufruf:{knoten.func.id}"
            if isinstance(knoten, ast.Attribute) and knoten.attr in _P13_ATTRIBUTE:
                return f"attribut:{knoten.attr}"
            if isinstance(knoten, ast.keyword) and knoten.arg in _P13_ATTRIBUTE:
                return f"keyword:{knoten.arg}"
            if (
                isinstance(knoten, ast.Subscript)
                and isinstance(knoten.value, ast.Name)
                and knoten.value.id == "PARAM_WAERMEPUMPE"
                and isinstance(knoten.slice, ast.Constant)
                and knoten.slice.value == "WP_ART"
            ):
                return "param:WP_ART"
            if isinstance(knoten, ast.Constant) and knoten.value in _P13_LITERALE:
                return f"literal:{knoten.value}"
            return None

        def besuche(knoten: ast.AST) -> None:
            if isinstance(knoten, (ast.FunctionDef, ast.AsyncFunctionDef)):
                stapel.append(knoten.name)
                for kind in ast.iter_child_nodes(knoten):
                    besuche(kind)
                stapel.pop()
                return
            f = form(knoten)
            if f:
                schluessel = f"{modul}::{stapel[-1] if stapel else '<modul>'}"
                treffer.setdefault(schluessel, set()).add(f)
            for kind in ast.iter_child_nodes(knoten):
                besuche(kind)

        besuche(baum)
    return treffer


def test_p13_bauart_leser_sind_klassifiziert():
    """Baumweit: kein neuer Leser der Bauart ohne Gruppe (R1)."""
    leser = _p13_bauart_leser()
    offen = sorted(
        f"{schluessel} ({', '.join(sorted(formen))})"
        for schluessel, formen in leser.items()
        if schluessel not in P13_AUSNAHMEN and schluessel not in P13_NOCH_NICHT_GEMESSEN
    )
    assert offen == [], (
        f"{len(offen)} Funktionen lesen die Bauart einer Wärmepumpe ohne Klassifikation: {offen}\n"
        "SOLL Wärme/Klima §3.2a, R1: was ein Gerät liefern kann, sagt der zugeordnete "
        "Zähler, nicht seine Bauart. Die Bauart darf VORSCHLAGEN (Vorbelegung, "
        "Beschriftung, weiche Herabstufung — Gruppe 2), eine KENNZAHL ABGRENZEN "
        "(zwei Bauarten, keine gemeinsame Zahl — Gruppe 1) oder als STAMMDATUM "
        "reisen (Gruppe 3). Sie entscheidet nie, welche Größe gemessen, gefordert "
        "oder gezeigt wird — dafür gibt es die Beleglage (#404: ein Wert ODER ein "
        "zugeordneter Zähler). Eintragen in P13_AUSNAHMEN mit Gruppe und Grund; "
        "wer nach Bauart fordert oder schweigt, gehört mit Fund-ID nach "
        "P13_NOCH_NICHT_GEMESSEN — und die Liste darf nur schrumpfen."
    )


def test_p13_ausnahmen_sind_alle_erreichbar():
    """Kein Eintrag zeigt auf eine Stelle, die die Bauart nicht mehr liest.

    Sonst deckt die Liste eines Tages Code, den niemand geprüft hat
    (dieselbe Probe wie bei P11).
    """
    vorhanden = set(_p13_bauart_leser())
    tot = sorted((P13_AUSNAHMEN | P13_NOCH_NICHT_GEMESSEN) - vorhanden)
    assert tot == [], (
        f"P13 nennt Stellen, die die Bauart nicht mehr lesen: {tot} — Eintrag löschen."
    )


def test_p13_offener_rest_schrumpft_nur():
    """Gruppe 4 hat eine Obergrenze und wächst nicht — der Matrix-Durchgang leert sie."""
    assert len(P13_NOCH_NICHT_GEMESSEN) <= P13_NOCH_NICHT_GEMESSEN_MAX, (
        "Ein neuer Leser, der nach Bauart fordert oder schweigt, ist kein Fall für "
        "diese Liste, sondern ein R1-Verstoß — an die Beleglage hängen (#404)."
    )
    assert not (P13_NOCH_NICHT_GEMESSEN & P13_AUSNAHMEN), "eine Stelle, eine Gruppe"
