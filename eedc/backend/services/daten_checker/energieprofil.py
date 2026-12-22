"""
Daten-Checker — Energieprofil-Abdeckung, -Plausibilität & PV-Erfassung
(`EnergieprofilChecks`).

Reiner Move aus dem früheren Modul `daten_checker.py` (Tier-4 Achse C).
"""

from dataclasses import dataclass, field
from datetime import date
from typing import Optional

from sqlalchemy import select

from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.services.snapshot.keys import extract_quellen_energy, feld_hat_zaehler, quellen_aus_mapping
from backend.utils.investition_filter import sort_investitionen_nach_typ
from backend.core.investition_parameter import (
    PARAM_SONSTIGES,
    ist_dienstlich,
)
from backend.core.field_definitions import (
    BEDARF_GRUPPEN_ALTERNATIV,
    FELD_BEDARF,
    feld_herabgestuft,
    get_feld_bedarf,
    pflicht_felder_am_geraet,
    pv_netz_ohne_eingabe,
    sonstiges_feld_reihenfolge,
)
from backend.core.berechnungen.anlagen_kwp import anlagen_kwp
from backend.core.berechnungen.erzeuger_traeger import (
    abgetretene_bkw_ids,
    traegt_erzeugungsgroessen_selbst,
)
from backend.core.berechnungen import (
    klassifiziere_pv_monat,
    PV_STATUS_OK,
    PV_STATUS_VERTEILT,
    PV_STATUS_TEIL_LUECKE,
    PV_STATUS_FEHLT,
)

from ._helpers import erwartete_monate
from .kategorien import Aktion, CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_datenquelle, ziel_monat_label
from backend.core.zahlenformat import fmt_zahl


# Achse B deckt die MONATS-Ebene ab. Tages- und Stundenwerte lesen ausschließlich
# kumulative kWh-Zähler (`snapshot/lts_aggregator` liest nur den `felder`-Zweig,
# nie `live`) — eine manuell/importiert gepflegte Anlage hat dort weiterhin
# nichts. Ohne diesen Zusatz las sich „Energieprofil-Abdeckung ist damit erfüllt"
# als Gesamt-Freigabe: Forum #32 (Johannes, 2026-07-28) hatte einen vollständigen
# Monat, Cockpit/Tag durchgehend 0 und einen stillen Checker.
_REICHWEITE_MONAT = (
    " Das gilt für die Monatsauswertungen: Tages- und Stundenwerte brauchen "
    "weiterhin kumulative kWh-Zähler — ohne sie bleiben Cockpit/Tag und die "
    "Stundenwerte leer."
)


# Datenquelle-Werte, die für eine manuell/importiert befüllte Monatsdaten-
# Historie stehen (Daten-Checker Achse B, project_datenchecker_konsistenz).
# Wenn eine Anlage so gepflegt wird, braucht eine Komponente KEINEN gemappten
# kumulativen kWh-Sensor — die Energieprofil-Abdeckung gilt dann als erfüllt
# (OK mit Quellen-Hinweis statt WARNING). Werte stammen aus den Import-/
# Wizard-Pfaden: custom_import (custom_import/apply.py), csv
# (csv_operations.py), json_import (JSON-Import bis 4.3.6; vorhandene Zeilen tragen die Marke weiter), manuell/manual
# (monatsabschluss-Wizard).
MANUELLE_DATENQUELLEN: dict[str, str] = {
    "custom_import": "Custom-Import",
    "csv": "CSV-Import",
    "json_import": "JSON-Import",
    "manuell": "manuell",
    "manual": "manuell",
}


def _alternativ_geschwister(typ: str, feld: str, parameter: Optional[dict]) -> list[str]:
    """Die Felder, die **dieselbe Größe** erfüllen können — inklusive ``feld``.

    Eine ALTERNATIV-Gruppe (``BEDARF_GRUPPEN_ALTERNATIV``) sind Wege zu **einer**
    Größe: *Heizwärme* und *Wärme gesamt* führen beide zur Wärmemenge, keiner ist
    ein Summand des anderen (N-391). Wer einen davon zugeordnet hat, hat die
    Größe — ihn nach dem anderen zu fragen wäre die N-86-Klasse.

    ⛔ **Nur ALTERNATIV-Gruppen, und das ist der Kern.** ``wp_strom`` ist
    ebenfalls eine Gruppe der Bedarfs-Tabelle, aber seine Felder sind
    **Summanden** (N-456): ``strom_heizen_kwh`` deckt ``strom_warmwasser_kwh``
    nicht ab. Die Unterscheidung steht genau einmal, an der Gruppe — hier wird
    sie nur gelesen, wie in ``mqtt_topic_registry`` (``pflicht_am_geraet``).

    Ohne Gruppe (oder ohne ALTERNATIV-Eigenschaft) bleibt es beim Feld selbst;
    für ``ladung_pv_kwh`` an Wallbox und E-Auto ändert sich damit nichts.
    """
    gruppe = get_feld_bedarf(typ, feld, parameter)[1]
    if gruppe not in BEDARF_GRUPPEN_ALTERNATIV:
        return [feld]
    return [f for (t, f), (_bedarf, g) in FELD_BEDARF.items()
            if t == typ and g == gruppe]


def _tage_text(n: int) -> str:
    """«1 Tag» bzw. «n Tage»."""
    return "1 Tag" if n == 1 else f"{n} Tage"


@dataclass
class _AbdeckungsKontext:
    """Was die Phasen von ``EnergieprofilChecks._check_energieprofil_abdeckung`` teilen (RF-65, Bauform RF-1).

    Eingänge (vom Orchestrator): die Anlage, die Kategorie, die drei Teile des ``sensor_mapping``, die Achse-B-Quelle
    ``manuelle_quelle``, die ``quellen``-Ablage und die angekommenen MQTT-Zählerstände (N-328). Die Investitions-Phase
    schreibt ``heute`` und die Zählung zurück (fehlend · gemappt · Quelle · Anlagen-Zählerstand · Modul-Kind), die
    Meldungs-Phase liest sie.
    """

    anlage: Anlage
    kat: CheckKategorie
    sensor_mapping: dict
    basis: dict
    inv_map: dict
    manuelle_quelle: Optional[str]
    quellen_energy: dict
    mqtt_zaehler: Optional[set[str]]
    heute: Optional[date] = None
    fehlend_pro_komponente: list[tuple[str, str, list[str], int]] = field(default_factory=list)
    gemappt_count: int = 0
    quelle_count: int = 0
    aggregat_count: int = 0
    kind_count: int = 0

    def basis_zaehler(self, feld: str) -> bool:
        """N-328: trägt das Basis-Feld einen Zähler — HA-Sensor oder angekommene MQTT-Zählerstände?"""
        return feld_hat_zaehler(
            self.basis.get(feld), f"basis:{feld}", self.quellen_energy, self.mqtt_zaehler,
        )

    def inv_zaehler(self, inv_id, feld: str) -> bool:
        """N-328: dieselbe Frage für ein Feld der Investition ``inv_id``."""
        felder = ((self.inv_map.get(str(inv_id), {}) or {}).get("felder", {}) or {})
        return feld_hat_zaehler(
            felder.get(feld), f"inv:{inv_id}:{feld}", self.quellen_energy, self.mqtt_zaehler,
        )


def pv_monats_lage(investitionen, monatsdaten: list[Monatsdaten], heute: date):
    """Die Quellenlage der PV je erwartetem Monat (SoT ``klassifiziere_pv_monat``) — ``(fehlt, teil_luecke, verteilt,
    ok_count, erstes_modul)`` mit Monats-Labels ``MM/JJJJ``; ``None`` ohne heute aktive PV-Module oder erwarteten Monat.

    **Eine Regel, ein Ort (22.12.2026).** Der Befund ``pv_erzeugung_fehlt_monate`` (``_check_pv_erzeugung``) und das
    Symbol «siehe Daten-Checker» am «—» der PV-Erzeugung in Cockpit → Monat
    (``zaehler_ohne_monatswert.MonatsDeckung.verweis``, über dessen Monate Cockpit → Jahr) nehmen die Monate aus dieser
    Funktion. ``investitionen``: alle der Anlage, mit geladenen ``monatsdaten``. Aus ``_check_pv_erzeugung`` herausgelöst,
    Regel unverändert."""
    pv_module = [i for i in investitionen if i.typ == "pv-module" and i.ist_aktiv_an(heute)]
    if not pv_module:
        return None  # „keine PV-Module" meldet bereits _check_stammdaten

    # Erwartete Monate = Vereinigung der Pro-Modul-Erwartungen (jeweils ab
    # anschaffungsdatum, nur Monate mit Monatsdaten-Zeile).
    erwartete = sorted({m for inv in pv_module for m in erwartete_monate(inv, monatsdaten)})
    if not erwartete:
        return None

    agg_map = {(md.jahr, md.monat): md.pv_erzeugung_kwh for md in monatsdaten}

    # N-537: Der Checker kannte bis hierher nur das ANLAGEN-Aggregat. Ein
    # Balkonkraftwerk mit `pv-module`-Kindern ist aber selbst das Aggregat
    # seiner Kinder (N-266/N-536, `pv_monatswerte._lade_bkw_aggregate`,
    # Stufe 2 der P7-Präzedenz). Ohne diese Zeilen meldete er
    # `teil_luecke` — WARNING „teilgemessen, kein Aggregat" — für Monate,
    # die die Rechnung über den BKW-Wert längst schließt, und der Anwender
    # konnte die Warnung nicht abstellen.
    #
    # Die Kinder eines deckenden BKW zählen als ABGELEITET, nicht als
    # gemessen: ihr Wert ist eine kWp-Zerlegung, keine Messung — genau die
    # Rolle, die `n_abgeleitet` seit #352 beschreibt.
    # Die Abtretung selbst kommt aus dem SoT (`abgetretene_bkw_ids`), nicht
    # aus einer Handarbeit daneben — sonst stünde hier die einundzwanzigste
    # eigene `if typ == balkonkraftwerk`-Fallunterscheidung.
    abgetretene = abgetretene_bkw_ids(investitionen)
    bkw_deckt: set[tuple[int, int, int]] = {
        (b.id, imd.jahr, imd.monat)
        for b in investitionen
        if b.id in abgetretene
        for imd in b.monatsdaten
        if (imd.verbrauch_daten or {}).get("pv_erzeugung_kwh") is not None
        or (imd.verbrauch_daten or {}).get("erzeugung_kwh") is not None
    }
    imd_map = {
        (inv.id, imd.jahr, imd.monat): (imd.verbrauch_daten or {})
        for inv in pv_module for imd in inv.monatsdaten
    }
    # #352: Ein gespeicherter Wert kann selbst eine kWp-Zerlegung sein
    # (Import oder übernommener Connector-/Cloud-Vorschlag). Er steht in
    # der Zeile, ist aber keine Messung — sonst meldet der Checker OK für
    # einen Monat, in dem kein einziger String gemessen wurde.
    abgeleitet_map = {
        (inv.id, imd.jahr, imd.monat)
        for inv in pv_module for imd in inv.monatsdaten
        if isinstance(
            (imd.source_provenance or {}).get("verbrauch_daten.pv_erzeugung_kwh"), dict
        )
        and (imd.source_provenance or {})
        .get("verbrauch_daten.pv_erzeugung_kwh", {})
        .get("abgeleitet")
    }

    fehlt: list[str] = []
    teil_luecke: list[str] = []
    verteilt: list[str] = []
    ok_count = 0
    erstes_modul: dict[str, int] = {}  # E4: Sprung auf das Feld des ersten aktiven Moduls im Monat

    for (jahr, monat) in erwartete:
        aktive = [inv for inv in pv_module if inv.ist_aktiv_im_monat(jahr, monat)]
        if not aktive:
            continue
        n_gemessen = sum(
            1 for inv in aktive
            if imd_map.get((inv.id, jahr, monat), {}).get("pv_erzeugung_kwh") is not None
            and (inv.id, jahr, monat) not in abgeleitet_map
        )
        n_abgeleitet = sum(
            1 for inv in aktive
            if imd_map.get((inv.id, jahr, monat), {}).get("pv_erzeugung_kwh") is not None
            and (inv.id, jahr, monat) in abgeleitet_map
        )
        # N-537: ein Kind ohne eigenen Wert, dessen Balkonkraftwerk den
        # Monat trägt, ist gedeckt — dieselbe Träger-Ebene wie in
        # `ergaenze_kinder_deckung` auf der Stundenachse.
        n_abgeleitet += sum(
            1 for inv in aktive
            if imd_map.get((inv.id, jahr, monat), {}).get("pv_erzeugung_kwh") is None
            and inv.parent_investition_id is not None
            and (inv.parent_investition_id, jahr, monat) in bkw_deckt
        )
        status = klassifiziere_pv_monat(
            n_aktive_module=len(aktive),
            n_gemessen=n_gemessen,
            aggregat_kwh=agg_map.get((jahr, monat)),
            n_abgeleitet=n_abgeleitet,
        )
        label = f"{monat:02d}/{jahr}"
        erstes_modul[label] = aktive[0].id
        if status == PV_STATUS_OK:
            ok_count += 1
        elif status == PV_STATUS_VERTEILT:
            verteilt.append(label)
        elif status == PV_STATUS_TEIL_LUECKE:
            teil_luecke.append(label)
        else:  # PV_STATUS_FEHLT
            fehlt.append(label)
    return fehlt, teil_luecke, verteilt, ok_count, erstes_modul


class EnergieprofilChecks:
    """Prüfungen rund um Energieprofil-Abdeckung, Counter-Spikes und PV-Erfassung."""

    # PR > 1.05 ist physikalisch unmöglich (mehr Energie raus als rein),
    # spez. Tagesertrag > kwp × 7 kWh entspricht > 7 Vollbenutzungsstunden —
    # in DE auch im Hochsommer extrem selten. Beides zusammen oder einzeln
    # über mehrere Tage = typisches Symptom Doppelerfassung (BKW im WR-Wert
    # enthalten + separates Mapping). Memory: feedback_grenze_externe_daten_diagnose.
    PR_PLAUSI_SCHWELLE = 1.05
    PR_PLAUSI_MINDESTTAGE = 3
    PR_PLAUSI_MINDEST_ANTEIL = 0.20
    # N-798: ein Fenster für PR- und Counter-Spike-Prüfung — 30 Kalendertage einschließlich heute (`bis − (N − 1)`),
    # wie es beide Texte und Lösungswege sagen.
    PR_PLAUSI_FENSTER_TAGE = 30
    SPEZ_TAGES_ERTRAG_OBERGRENZE_KWH_PRO_KWP = 7.0

    # ─── Energieprofil-Abdeckung (Issue #135) ────────────────────────────

    def _check_energieprofil_abdeckung(
        self,
        anlage: Anlage,
        monatsdaten: Optional[list[Monatsdaten]] = None,
        mqtt_zaehler: Optional[set[str]] = None,
        tag_mapping: Optional[dict] = None,
    ) -> list[CheckErgebnis]:
        """
        Prüft welche kumulativen kWh-Zähler im sensor_mapping gesetzt sind.

        Issue #135: Ohne gemappte kumulative Zähler bleibt das Energieprofil
        für die betroffenen Kategorien leer (strikte NULL-Semantik). Der Check
        zeigt, welche Zähler fehlen und welche Energieprofil-Bereiche dadurch
        nicht funktionieren (Prognosen-IST, Heatmap, Lernfaktor, Monatsberichte).

        ⭐ **Die Meldungstexte nennen seit N-346 (31.08.2026) die teuerste Folge
        mit:** Fehlt der Zähler an einem **Speicher** oder einer **PV-Erzeugung**,
        bleibt der bilanzielle Hausverbrauch nicht leer, sondern wird **zu
        niedrig** — ``stundenbilanz.stunden_verbrauch_kwh`` zählt einen fehlenden
        Batterie-Beitrag als 0 —, und mit ihm die Grundlast (Median der
        Nachtstunden, ``_load_grundlast_nacht_kw``) samt HA-Sensor
        ``eedc_grundlast_kw``. ⛔ Wärmepumpe, Wallbox und E-Auto stehen **nicht**
        in dieser Formel; der Satz nennt deshalb ausdrücklich nur die zwei Typen.

        Achse B (project_datenchecker_konsistenz): Wer seine Monatsdaten per
        Custom-/CSV-/JSON-Import oder manuell pflegt, braucht keinen Sensor-
        Zähler. Liegt eine solche `datenquelle` in den Monatsdaten vor, gilt die
        Abdeckung als erfüllt — OK mit Quellen-Hinweis statt WARNING. Logik pro
        Komponente: (1) Sensor-Mapping → OK(Sensor), (2) sonst manuelle
        Datenquelle → OK(Quelle), (3) sonst → WARNING.

        **Achse MQTT (N-328, #396 gruaGit).** „Zähler zugeordnet" hieß hier bis
        zum 27.08. ausschließlich „HA-Sensor zugeordnet". Wer per MQTT misst,
        hat gar keinen `sensor_mapping`-Eintrag — `datenquellen.py:1332` räumt
        ihn ausdrücklich weg („Inbound = Grundeinstellung → kein Eintrag
        nötig") —, und alle drei Meldungen dieser Prüfung waren für ihn
        **falsch**, ohne abstellbar zu sein: Der Beheben-Knopf führte in ein
        Formular ohne dieses Feld.

        ⭐ **Dieselbe Klasse war schon gelöst, und derselbe Melder hatte sie
        gemeldet:** `datenquelle/speicher.py::_check_soc_nur_ein_speicher` liest seit #389 beide Ablagen und sagt
        wörtlich, warum. Dieses Modul hatte den Sweep verpasst.

        Args:
            mqtt_zaehler: `sensor_key`s mit **angekommenen** MQTT-Zählerständen
                (`snapshot/reader.mqtt_zaehler_keys`, Fenster `MQTT_AKTIV_TAGE`).
                Der Aufrufer erhebt sie mit **einer** Abfrage. ``None`` ⇒ nur
                HA-Sensoren zählen (das Verhalten vor N-328).

                ⛔ **Warum nicht der `quellen`-Eintrag selbst genügt:** Die
                B8-1-Materialisierung stempelt `mqtt_inbound_standard` auf
                **jedes** unzugeordnete Feld, ohne MQTT je zu prüfen. Am 27.08.
                gemessen: 31 Felder, 31-mal Inbound, auf einer Anlage ohne eine
                einzige MQTT-Nachricht. Der Eintrag allein hätte diese Prüfung
                auf jeder Bestandsanlage verstummen lassen — s.
                `snapshot/keys.feld_hat_zaehler`.

        **Phasenform (RF-65, 5.11.2026).** Der Orchestrator liest das Mapping, die Achse-B-Quelle und die
        ``quellen``-Ablage und reicht einen ``_AbdeckungsKontext`` (mit den N-328-Fragen ``basis_zaehler``/
        ``inv_zaehler``) durch drei Phasen: ``_abdeckung_basis`` (Einspeisung + Netzbezug), ``_abdeckung_je_investition``
        (je heute aktive Investition in Typ-Reihenfolge #214 — F-39-Abtretung, Wallbox-Schwäche B, Achse C über den
        Anlagen-Zählerstand F-7, Achse B, WP-Erwartung aus der Registry) und ``_abdeckung_meldungen`` (WARNING mit
        Details, dann die OK-Zeilen Modul-Kind · gemappt · Anlagen-Zählerstand · Quelle); danach wie bisher die
        Tages-Zusatzfelder. Texte und Reihenfolge der Meldungen wie vorher.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.ENERGIEPROFIL_ABDECKUNG

        sensor_mapping = tag_mapping if tag_mapping is not None else (anlage.sensor_mapping or {})   # K1 2i: Zuordnung heute
        basis = sensor_mapping.get("basis", {}) or {}
        inv_map = sensor_mapping.get("investitionen", {}) or {}

        # Achse B: Wird die Anlage manuell/importiert gepflegt? Erste passende
        # datenquelle liefert das Anwender-Label für den Quellen-Hinweis.
        manuelle_quelle: Optional[str] = None
        for md in (monatsdaten or []):
            label = MANUELLE_DATENQUELLEN.get((md.datenquelle or "").strip())
            if label:
                manuelle_quelle = label
                break

        # N-328: EINE Antwort für alle Frager — HA-Sensor ODER angekommene
        # MQTT-Zählerstände, „keine" schlägt beides.
        quellen_energy = quellen_aus_mapping(sensor_mapping) if tag_mapping is not None else extract_quellen_energy(anlage)

        ctx = _AbdeckungsKontext(
            anlage=anlage, kat=kat, sensor_mapping=sensor_mapping, basis=basis, inv_map=inv_map,
            manuelle_quelle=manuelle_quelle, quellen_energy=quellen_energy, mqtt_zaehler=mqtt_zaehler,
        )
        ergebnisse.extend(self._abdeckung_basis(ctx))
        self._abdeckung_je_investition(ctx)
        ergebnisse.extend(self._abdeckung_meldungen(ctx))

        ergebnisse.extend(
            self._check_tages_zusatzfelder(anlage, ctx.inv_zaehler, ctx.heute)
        )

        return ergebnisse

    @staticmethod
    def _abdeckung_basis(ctx: _AbdeckungsKontext) -> list[CheckErgebnis]:
        """Die Basis-Zähler Einspeisung + Netzbezug: gemappt ⇒ OK, sonst über die Achse-B-Quelle ⇒ OK, sonst WARNING."""
        ergebnisse: list[CheckErgebnis] = []
        kat, manuelle_quelle, _basis_zaehler = ctx.kat, ctx.manuelle_quelle, ctx.basis_zaehler

        # Basis: Einspeisung + Netzbezug
        fehlende_basis: list[str] = []
        if not _basis_zaehler("einspeisung"):
            fehlende_basis.append("Einspeisung")
        if not _basis_zaehler("netzbezug"):
            fehlende_basis.append("Netzbezug")

        if fehlende_basis and manuelle_quelle:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="basis_zaehler_manuell_ok",
                meldung=f"Basis-Zähler über {manuelle_quelle} befüllt",
                details=(
                    f"Einspeisung/Netzbezug ohne Zuordnung, aber die "
                    f"Monatsdaten werden über {manuelle_quelle} gepflegt — "
                    f"Energieprofil-Abdeckung ist damit erfüllt."
                    + _REICHWEITE_MONAT
                ),
            ))
        elif fehlende_basis:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="basis_zaehler_fehlt",
                meldung=f"Kein Basis-Zähler für: {', '.join(fehlende_basis)}",
                details=(
                    "Ohne kumulative kWh-Zähler bleibt der bilanzielle Verbrauch im "
                    "Energieprofil leer — und damit auch die Grundlast, die als "
                    "Median der Nachtstunden daraus gebildet wird. Bitte in den "
                    "Datenquellen die kWh-Zeilen belegen (nicht "
                    "nur die Watt-Zeilen)."
                ),
                ziel=ziel_datenquelle(feld="einspeisung_kwh" if fehlende_basis[0] == "Einspeisung" else "netzbezug_kwh"),
            ))
        else:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="basis_zaehler_ok",
                meldung="Basis-Zähler (Einspeisung + Netzbezug) gemappt",
            ))

        return ergebnisse

    @staticmethod
    def _abdeckung_je_investition(ctx: _AbdeckungsKontext) -> None:
        """Je heute aktive Investition in Typ-Reihenfolge (#214): fehlt ihr ein erwarteter kWh-Zähler?

        Ausnahmen in dieser Reihenfolge: stillgelegt · BKW mit abgetretenen Erzeugungsgrößen (F-39, zählt als
        Modul-Kind) · ohne Erwartung · Dienstwagen · E-Auto unter einer Wallbox mit Zähler (Wallbox-Schwäche B) ·
        PV/BKW über den Anlagen-Zählerstand (Achse C, F-7, zählt als Aggregat); die Wärmepumpe erwartet, was die
        Registry verlangt (B2). Ohne Zähler zählt die Achse-B-Quelle, sonst ist die Komponente fehlend. Schreibt
        ``heute`` und die Zählung in den Kontext.
        """
        anlage, sensor_mapping, manuelle_quelle = ctx.anlage, ctx.sensor_mapping, ctx.manuelle_quelle
        _basis_zaehler, _inv_zaehler = ctx.basis_zaehler, ctx.inv_zaehler

        # Pro Investition prüfen.
        # Jeder Eintrag ist eine Liste von Alternativen — gemappt sein muss
        # mindestens EINE davon. Hintergrund: e-auto hat zwei akzeptierte
        # Schlüssel für den Gesamt-Ladung-Zähler (`verbrauch_kwh` aus dem
        # Field-Schema, `ladung_kwh` als kanonischer Helper-Name; beide werden
        # vom Snapshot-Service und get_eauto_ladung_kwh akzeptiert). Vorher
        # prüfte der Checker hartcodiert nur `ladung_kwh` und meldete trotz
        # korrekt gemapptem `verbrauch_kwh`-Sensor eine fehlende Abdeckung
        # (Joachim-PN 2026-05-02).
        erwartete_felder: dict[str, list[list[str]]] = {
            "pv-module": [["pv_erzeugung_kwh"]],
            "balkonkraftwerk": [["pv_erzeugung_kwh"]],
            "speicher": [["ladung_kwh"], ["entladung_kwh"]],
            "waermepumpe": [["stromverbrauch_kwh"]],
            "wallbox": [["ladung_kwh"]],
            "e-auto": [["verbrauch_kwh", "ladung_kwh"]],
        }

        def _erwartet_sonstiges(inv) -> list[list[str]]:
            """Was ein *Sonstiges*-Gerät verspricht — **aus der Registry**.

            Bis D3 (22.08.2026) fiel der ganze Typ aus dieser Prüfung
            (`continue  # sonstiges … skippen`): ein Sauna-Zähler und ein BHKW
            standen nicht einmal im Nenner der Meldung „N von M Komponenten ohne
            Abdeckung". Der Aggregator kennt sie längst — `sonstige_<id>` steht
            in `komponenten_kwh` (`komponenten_beitraege.investition_beitraege`).

            **Registry-getrieben statt vier `if kategorie == …`** (Entscheid
            Gernot 22.08.): `sonstiges_feld_reihenfolge` ist derselbe SoT, den
            der Aggregator für seine Either-Or-Gruppe benutzt — der Checker
            verspricht damit exakt, was der Lauf einlöst. Eine fünfte Kategorie
            nimmt diese Prüfung automatisch mit; eine handgeschriebene Liste
            wäre die N-244-Wette ein weiteres Mal.

            ⛔ **Ein Zähler fällt hier heraus, und zwar von selbst** —
            `sonstiges_feld_reihenfolge("zaehler")` liefert `()` (#377). Das ist
            der Punkt der Registry-Bindung und **keine Auslassung**: Diese
            Kategorie beantwortet die Abdeckung des **Energieprofils** —
            Tages-/Stundenwerte, Prognosen-IST, Heatmap, Lernfaktor,
            Monatsberichte. In keines davon geht ein Zählerstand ein, er trägt
            gar keinen `komponenten_kwh`-Beitrag. Ihn hier zu fordern hieße,
            einen Hinweis zu stellen, den nichts einlöst (P-6), mit einem Text,
            der für ihn nicht stimmt („Integral-Sensor aus der Leistung bauen").
            **Seine Quellenfrage stellt `ZaehlerChecks._check_zaehler_quelle`** —
            datengetrieben und mit der Handpflege als vollwertigem Weg. Zwei
            Prüfungen auf dieselbe Frage wären der „zweite Turm", den dieses
            Modul an drei Stellen ausdrücklich vermeidet.
            """
            kategorie = (inv.parameter or {}).get(PARAM_SONSTIGES["KATEGORIE"])
            felder = list(sonstiges_feld_reihenfolge(kategorie))
            # EINE Alternativen-Liste, nicht mehrere: der Aggregator wertet sie
            # als Either-Or-Gruppe aus (genau ein Delta je Gruppe). Mehrere
            # Listen hießen „alle drei nötig" — eine Forderung, die der Lauf
            # gar nicht einlöst.
            return [felder] if felder else []

        fehlend_pro_komponente: list[tuple[str, str, list[str], int]] = []
        gemappt_count = 0   # über Sensor-Mapping abgedeckt
        quelle_count = 0    # über manuelle/importierte Datenquelle abgedeckt
        aggregat_count = 0  # über den Anlagen-Gesamtzähler abgedeckt
        kind_count = 0      # BKW, das seine Erzeugungsgrößen abgetreten hat (F-39)

        # Achse C (Stufe 1 zu F-7, 2026-08-07): der Anlagen-Zählerstand
        # `basis["pv_gesamt"]` ist ein Snapshot-Zähler und trägt Tag und Stunde
        # für die **ganze** Anlage. Eine PV-Komponente ohne eigenen Zähler ist
        # damit nicht ungedeckt — ihre Erzeugung steckt in der Anlagensumme, nur
        # die Aufschlüsselung je Erzeuger ist verteilt statt gemessen.
        #
        # ⛔ **Hier stand bis #406 zusätzlich `and not pv_je_investition_belegt(…)`**
        # — die Kopplung an die Alles-oder-nichts-Regel des Aggregators: sobald
        # ein Erzeuger selbst maß, galt das Aggregat als abgeschaltet und die
        # übrigen Erzeuger als wirklich ungedeckt. Mit der Präzedenz je Tag
        # (`core/berechnungen/pv_tages_praezedenz.py`) ist das **nicht mehr
        # wahr**: das Aggregat trägt die Bilanz gerade dann, wenn die
        # Einzelzähler sie nicht vollständig tragen. Die Kopplung stehenzulassen
        # hieße, eine Lücke zu melden, die der Bau geschlossen hat.
        #
        # ⚠ Die Frage des Checkers bleibt die von F-7 — **ist die Bilanz
        # gedeckt?**, nicht **ist sie aufgeschlüsselt?**. Was ein eigener Zähler
        # zusätzlich brächte, sagt die Datenquellen-Fläche an der Komponenten-
        # Zeile; hier wäre es ein zweiter Turm über demselben Sachverhalt.
        pv_aggregat_deckt = _basis_zaehler("pv_gesamt")

        # Reihenfolge nach Typ (#214 detLAN: WP vor Wallbox), nicht DB-ID
        heute = date.today()

        # Wallbox-Schwäche B (Archiv docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md »Bekannte Schwächen«):
        # Deckt eine aktive Wallbox mit gemapptem kWh-Zähler die Ladeenergie ab,
        # ist ein kWh-Zähler an den Heim-Feldern des E-Autos redundant — Phase 2a führt die
        # Ladeenergie kanonisch an der Wallbox. Strukturelle Regel (Wallbox mit
        # Zähler vorhanden?), nicht magnitudenabhängig.
        # #425: über die eine Funktion der Beitragsschicht (verhaltensgleich zur
        # bisherigen Inline-Fassung: Typ wallbox, in Betrieb am Tag, Zähler über
        # `_inv_zaehler`) — der MQTT-Topic-Check fragt dieselbe.
        from backend.services.snapshot.komponenten_beitraege import (
            wallbox_deckt_ladung_ab,
        )
        wallbox_deckt_eauto_ladung = wallbox_deckt_ladung_ab(
            anlage.investitionen, sensor_mapping,
            ist_verfuegbar=lambda inv, feld: _inv_zaehler(inv.id, feld),
            datum=heute,
        )

        # F-39 (#384 azywietz-web): Die Menge, gegen die die Abtretung geprüft
        # wird, ist die HEUTE aktive — nicht `anlage.investitionen` roh. Der
        # Selektor beantwortet ausdrücklich nur, was in der übergebenen Menge
        # steht (`erzeuger_traeger`-Docstring), und irrt dabei in die sichere
        # Richtung: ohne sichtbare Kinder trägt das BKW seine Größen selbst.
        # Ein stillgelegtes Modul-Kind darf sein BKW also nicht entlasten —
        # dieselbe Zeitgrenze, die die Schleife eine Zeile später zieht.
        aktive = [inv for inv in anlage.investitionen if inv.ist_aktiv_an(heute)]

        for inv in sort_investitionen_nach_typ(anlage.investitionen):
            # Stilllegungsdatum respektieren (#608 MartyBr): stillgelegte
            # Komponente braucht keine Sensor-Mapping-Pflege mehr.
            if not inv.ist_aktiv_an(heute):
                continue

            # F-39: Ein Balkonkraftwerk mit `pv-module`-Kindern hat seine
            # Erzeugungsgrößen an die Kinder abgetreten (N-266) — die Kinder
            # stehen als eigene Investitionen in derselben Schleife und werden
            # dort geprüft. Das BKW selbst braucht dann keinen eigenen
            # kWh-Zähler; es trotzdem zu fordern ist ein Hinweis, den der
            # Anwender nicht auflösen kann (P-6), gemeldet als #384.
            # ⚠ Bewusst über den SoT und NICHT über den Typ allein: Ein BKW
            # OHNE Modul-Kinder (nur Speicher, seit v4.0.5 möglich) trägt seine
            # Erzeugung weiter selbst — aus der Falschmeldung würde sonst eine
            # Nullprüfung (die Beinahe-Falle aus F-33).
            if inv.typ == "balkonkraftwerk" and not traegt_erzeugungsgroessen_selbst(inv, aktive):
                kind_count += 1
                continue
            if inv.typ == "sonstiges":
                erwartet = _erwartet_sonstiges(inv)
            else:
                erwartet = erwartete_felder.get(inv.typ)
            if not erwartet:
                continue  # wechselrichter (misst nichts eigenes) etc. skippen

            # Dienstwagen: kein PV-Bezug, kein Verbrauchs-Tracking nötig.
            # Konsistent mit `_check_investitionen` (Zeile ~443), wo ROI-Checks
            # für Dienstwagen ebenfalls übersprungen werden. (Joachim-PN
            # 2026-05-04: ID.4 als Dienstwagen meldete trotzdem kWh-Counter
            # fehlt.)
            if inv.typ == "e-auto" and ist_dienstlich(inv):
                continue

            # Wallbox-Schwäche B: E-Auto-Ladeenergie ist bereits über den
            # Wallbox-kWh-Zähler gedeckt → kein eigener E-Auto-Zähler nötig.
            if inv.typ == "e-auto" and wallbox_deckt_eauto_ladung:
                continue
            if inv.typ == "e-auto":
                # E-15 (Stufe 2b): genannt wird nur ein Feld, das dieses Auto führt — ein Gastfahrzeug hat keinen
                # Fahrverbrauch (`verbrauch_kwh`), nur «Heim: gesamt» (`ladung_kwh`).
                erwartet = [[f for f in alts if not feld_herabgestuft(inv.typ, f, inv.parameter)] for alts in erwartet]
                erwartet = [alts for alts in erwartet if alts]

            # Achse C: PV/BKW über den Anlagen-Gesamtzähler gedeckt (s. oben).
            if inv.typ in ("pv-module", "balkonkraftwerk") and pv_aggregat_deckt:
                aggregat_count += 1
                continue

            # Wärmepumpe: die erwarteten Zähler kommen aus der REGISTRY (B2,
            # 05.09.2026, R1). Ohne getrennte Strommessung ist das
            # `stromverbrauch_kwh`; mit ihr `strom_heizen_kwh` +
            # `strom_warmwasser_kwh` (#183: der Aggregator ignoriert dann das
            # Gesamtfeld, dietmar1968 PN 2026-05-17). Die Warmwasser-Seite
            # entfällt an einer Split-Klimaanlage (B5/N-304, OB73-gif #263),
            # die Heiz-Seite an einer Brauchwasser-Wärmepumpe (A6) — beides
            # steht als `bedingung` in `INVESTITION_FELDER`, nicht hier.
            # ⛔ Bis B2 stand hier `if ist_luft_luft_waermepumpe(inv)` — die
            # Bauart entschied die Erwartung, und die Brauchwasser-WP hätte
            # einen Heizstrom-Zähler liefern müssen, den die Zuordnungs-Fläche
            # ihr gar nicht in der ersten Reihe anbietet.
            if inv.typ == "waermepumpe":
                erwartet = [
                    [f] for f in pflicht_felder_am_geraet("waermepumpe", inv.parameter, gruppe="wp_strom")
                ]
                if not erwartet:
                    continue

            fehlend = [
                " oder ".join(alts)
                for alts in erwartet
                if not any(_inv_zaehler(inv.id, f) for f in alts)
            ]

            if not fehlend:
                gemappt_count += 1
            elif manuelle_quelle:
                # Achse B: kein Sensor, aber Monatsdaten werden manuell/importiert
                # gepflegt → Abdeckung erfüllt (kein WARNING).
                quelle_count += 1
            else:
                fehlend_pro_komponente.append((inv.bezeichnung, inv.typ, fehlend, inv.id))

        ctx.heute = heute
        ctx.fehlend_pro_komponente = fehlend_pro_komponente
        ctx.gemappt_count, ctx.quelle_count = gemappt_count, quelle_count
        ctx.aggregat_count, ctx.kind_count = aggregat_count, kind_count

    @staticmethod
    def _abdeckung_meldungen(ctx: _AbdeckungsKontext) -> list[CheckErgebnis]:
        """Die Meldungen aus der Zählung: WARNING (fehlend, mit Details), dann OK Modul-Kind · gemappt ·
        Anlagen-Zählerstand · Quelle."""
        ergebnisse: list[CheckErgebnis] = []
        kat, manuelle_quelle = ctx.kat, ctx.manuelle_quelle
        fehlend_pro_komponente = ctx.fehlend_pro_komponente
        gemappt_count, quelle_count = ctx.gemappt_count, ctx.quelle_count
        aggregat_count, kind_count = ctx.aggregat_count, ctx.kind_count

        if fehlend_pro_komponente:
            gesamt = (
                len(fehlend_pro_komponente)
                + gemappt_count + quelle_count + aggregat_count + kind_count
            )
            details_parts = [
                f"{name} ({typ}): {', '.join(fehlend)}"
                for name, typ, fehlend, _ in fehlend_pro_komponente
            ]
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="komponenten_ohne_zaehler",
                meldung=(
                    f"{len(fehlend_pro_komponente)} von {gesamt} "
                    "Komponenten ohne vollständige kWh-Zähler-Abdeckung"
                ),
                details=(
                    "Ohne kumulative Zähler bleibt das Energieprofil für diese "
                    "Komponenten leer. Betroffen sind Prognosen-IST, Heatmap, "
                    "Lernfaktor und Monatsberichte. Bei einem Speicher oder "
                    "einer PV-Erzeugung kommt die teuerste Folge hinzu: Der "
                    "bilanzielle Gesamtverbrauch je Stunde (PV + Netzbezug − "
                    "Einspeisung − Speicher) rechnet den fehlenden Anteil als 0 "
                    "und fällt damit zu niedrig aus — und mit ihm die Grundlast, "
                    "die als Median der Nachtstunden daraus gebildet wird "
                    "(Monatsansicht im Cockpit, Monatsbericht, HA-Sensor "
                    "eedc_grundlast_kw). Diese Zahl sieht nicht falsch aus, "
                    "sondern plausibel. Zuzuordnen in den Datenquellen "
                    "(die kWh-Zeilen, nicht nur die "
                    "Watt-Zeilen). Liefert ein Gerät nur Leistung (W), baut Home "
                    "Assistant unter Helfer → „Integral-Sensor“ (Riemannsche "
                    "Summe) einen kWh-Zähler daraus. Details: "
                    + "; ".join(details_parts)
                ),
                ziel=ziel_datenquelle(geraet=fehlend_pro_komponente[0][3]),
            ))
        if kind_count > 0:
            # F-39/E1: eigene Zeile statt Verrechnung mit `aggregat_count` — der
            # Grund der Entlastung ist ein anderer (Modul-Kind statt
            # Anlagen-Gesamtzähler), und diese Zeile ist die einzige Stelle, an
            # der der Anwender sieht, warum er nichts tun muss.
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="bkw_ueber_module_ok",
                meldung=(
                    f"{kind_count} Balkonkraftwerk(e) über die zugeordneten "
                    f"PV-Module gedeckt"
                ),
                details=(
                    "Hängen PV-Module an einem Balkonkraftwerk, tragen sie dessen "
                    "Erzeugung — gemessen wird am Modul. Das Balkonkraftwerk "
                    "selbst braucht dann keinen eigenen kWh-Zähler."
                ),
            ))

        if gemappt_count > 0:
            # "Alle" nur wenn keine andere Quelle / kein Fehlend daneben steht
            prefix = "Alle " if (quelle_count == 0 and not fehlend_pro_komponente) else ""
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="komponenten_zaehler_ok",
                meldung=f"{prefix}{gemappt_count} aktiven Komponenten haben kWh-Zähler gemappt",
            ))
        if aggregat_count > 0:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="erzeuger_ueber_anlagenzaehler_ok",
                meldung=(
                    f"{aggregat_count} Erzeuger über den Anlagen-Zählerstand "
                    "abgedeckt"
                ),
                details=(
                    "Der PV-Zählerstand der ganzen Anlage versorgt Monat, Tag "
                    "und Stunde als Summe. Was fehlt, ist die Aufschlüsselung "
                    "je Erzeuger — dafür braucht jeder einzelne einen eigenen "
                    "Zähler. Misst nur ein Teil der Erzeuger, trägt weiter der "
                    "Anlagen-Zählerstand die Summe des Tages; erst wenn alle "
                    "Erzeuger den ganzen Tag messen, rechnet eedc Tag und "
                    "Stunde aus den Einzelzählern."
                ),
            ))
        if quelle_count > 0:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="komponenten_manuell_ok",
                meldung=f"{quelle_count} Komponente(n) über {manuelle_quelle} befüllt",
                details=(
                    f"Keine Zuordnung nötig — die Monatsdaten dieser "
                    f"Komponenten werden über {manuelle_quelle} gepflegt."
                    + _REICHWEITE_MONAT
                ),
            ))

        return ergebnisse

    # Tages-ableitbare Zusatzfelder: nicht kritisch für die Abdeckung, aber
    # ohne Zuordnung bleiben genau diese Tageswerte auf „—". Der Tooltip in
    # Cockpit/Tag nennt sie längst als fehlende Zuordnung — der Checker
    # schwieg dazu (DOK-9). Bewusst INFO, nicht WARNING: es sind
    # Zusatz-Messstellen (Wärmemengenzähler, getrennte PV-Ladung), kein
    # Pflichtprogramm. Wer sie nicht hat, soll keine Dauerwarnung bekommen.
    _TAGES_ZUSATZFELDER: dict[str, list[tuple[str, str]]] = {
        "waermepumpe": [
            ("heizenergie_kwh", "Heizwärme"),
            ("warmwasser_kwh", "Warmwasser"),
        ],
        "wallbox": [("ladung_pv_kwh", "Ladung PV")],
        "e-auto": [("ladung_pv_kwh", "Ladung PV")],
    }

    def _check_tages_zusatzfelder(
        self, anlage: Anlage, inv_zaehler, heute: date,
    ) -> list[CheckErgebnis]:
        """INFO über Zusatz-Zähler, deren Tageswerte sonst leer bleiben (DOK-9).

        Args:
            inv_zaehler: `(inv_id, feld) -> bool` aus
                `_check_energieprofil_abdeckung` — beantwortet die Zählerfrage
                für **beide** Ablagen (N-328). Die Prüfung bekam bis zum 27.08.
                `inv_map` und einen Prüfer, der nur HA-Sensoren kannte; genau
                sie hat gruaGit „Offen: go-e Charger, Ladung PV" gemeldet,
                während über das Feld 1286,62 kWh liefen.
        """
        # Deckt eine Wallbox die Heimladung ab, ist die PV-Ladung am E-Auto
        # redundant — wie oben bei `ladung_kwh`. (Bis N-555 Stufe 2 dieselbe Regel
        # wie `bedingung_anlage: "keine_wallbox"`; seitdem darf ein Auto neben der
        # Wallbox eine eigene Messung tragen — sie ist freiwillig, nichts fehlt.)
        hat_wallbox = any(
            i.typ == "wallbox" and i.ist_aktiv_an(heute) for i in anlage.investitionen
        )

        offen: list[str] = []
        erstes: list[int] = []
        for inv in sort_investitionen_nach_typ(anlage.investitionen):
            zusatz = self._TAGES_ZUSATZFELDER.get(inv.typ)
            if not zusatz or not inv.ist_aktiv_an(heute):
                continue
            if inv.typ == "e-auto" and (hat_wallbox or ist_dienstlich(inv)
                                        or pv_netz_ohne_eingabe(inv.typ, inv.parameter, "ladung_pv_kwh",
                                                                anlage.investitionen)):
                # E-14 (15.12.2026): «Heim: PV» am privaten E-Auto ist kein Eingabefeld mehr — eine Zuordnung dort
                # einzufordern, führte ins Leere (der PV-Anteil kommt von der Wallbox oder wird abgeleitet).
                continue
            # B2 (05.09.2026, R1): genannt wird nur eine Größe, die eedc an
            # diesem Gerät **erwartet** — und ob es das tut, sagt die Registry
            # (`feld_herabgestuft`), nicht die Bauart. Herabgestuft ist die
            # Heizwärme an einer Split-Klimaanlage (kein Wärmemengenzähler
            # möglich, Hinweis war unauflösbar — dietmar1968 #89667/87), die
            # Warmwasser-Wärme dort gar nicht vorhanden (kein Warmwasserkreis),
            # die Heizwärme an einer Brauchwasser-WP erweitert (A6). Eine
            # Luft-Wasser-Wärmepumpe wird weiter nach beiden gefragt.
            # ⛔ Bis B2: `if ist_luft_luft_waermepumpe(inv): continue` — die
            # Bauart entschied das Schweigen, und die Brauchwasser-WP wäre nach
            # einem Heizwärme-Zähler gefragt worden, den sie nicht braucht.
            # N-451b (14.09.2026): **die Gruppe zählt, nicht das eine Feld.**
            # Hier stand `not inv_zaehler(inv.id, feld)`. Wer seit WK-14b EINEN
            # gemeinsamen Wärmemengenzähler unter *Wärme gesamt* (`waerme_kwh`)
            # führt, bekam trotzdem „Offen: … Heizwärme" zu lesen — obwohl
            # beide Felder Alternativen **derselben** Größe sind (Gruppe
            # `wp_waerme`, gemessen: `get_feld_bedarf` liefert für beide
            # `('pflicht', 'wp_waerme')`) und der Tag daraus `wp_waerme_kwh`
            # bildet. Das ist die N-86-Klasse: dieselbe Anlage, zwei Flächen,
            # gegenteilige Aussage — die Zuordnungs-Fläche zählt das Feld
            # bereits als gedeckt. Der Monats-Checker hat dieselbe Frage mit
            # WK-14b gelernt (`monatsdaten.py`, *„die Gruppe zählt"*).
            fehlend = [
                label for feld, label in zusatz
                if not feld_herabgestuft(inv.typ, feld, inv.parameter)
                and not any(
                    inv_zaehler(inv.id, geschwister)
                    for geschwister in _alternativ_geschwister(
                        inv.typ, feld, inv.parameter,
                    )
                )
            ]
            if fehlend:
                offen.append(f"{inv.bezeichnung}: {', '.join(fehlend)}")
                erstes.append(inv.id)

        if not offen:
            return []

        return [CheckErgebnis(
            kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG,
            schwere=CheckSeverity.INFO, code="komponenten_ohne_zusatzzaehler",
            meldung=f"{len(offen)} Komponente(n) ohne Zusatz-Zähler für Tageswerte",
            details=(
                "Diese Werte lassen sich nur aus einem eigenen kumulativen Zähler "
                "ableiten und bleiben in der Tagesansicht im Cockpit sonst auf „—“ — die "
                "Monatsauswertungen sind davon nicht betroffen, dort lassen sie "
                "sich von Hand pflegen. Kein Fehler: Wärmemengenzähler und eine "
                "getrennte PV-Ladungsmessung sind Zusatz-Messstellen, die längst "
                "nicht jede Anlage hat. Offen: " + "; ".join(offen)
            ),
            ziel=ziel_datenquelle(geraet=erstes[0]),
        )]

    # ─── Counter-Spikes: EINE Ermittlung, zwei Leser ──────────────────────

    async def _spike_tage(
        self, anlage: Anlage, von: date, bis: date, kwp: float,
    ) -> dict:
        """Tage mit physikalisch unmöglichen Stundenwerten → {Tag: [(stunde, feld, wert)]}.

        **Warum geteilt (F-40, #385 azywietz-web):** Dieses Signal hatte bis zum
        18.08.2026 genau einen Leser — die Counter-Spike-Meldung. Der
        Doppelerfassungs-Verdacht 200 Zeilen weiter unten misst dieselben 30 Tage
        derselben Anlage und kannte es nicht: Nach einem Verbindungsausfall
        liefert ein `total_increasing`-Sensor den Zuwachs nach, Home Assistant
        bucht ihn in den ersten Slot danach, und eedc meldete für **ein**
        Ereignis **zwei** Dinge — einmal richtig (Counter-Spike) und einmal
        falsch (»Verdacht auf PV-Doppelerfassung« samt erfundener Ursache).
        Eine zweite Kopie der Ermittlung wäre die Drift-Klasse gewesen, die
        dieses Projekt mehrfach eingeholt hat; deshalb eine Funktion, zwei Leser.

        **Nur Bestandstage** (HA-Bauform S3, E-S3-3, Entscheid H-1 → A): die Stunden liefert
        ``_spike_stundenzeilen`` — an einem Kanal-Tag keine (Begründung dort).
        """
        from backend.core.berechnungen.spannen import deckel_fenster_je_slot, spanne
        from backend.services.snapshot.plausibility import (
            schwelle_pv_einspeisung_stunde_kwh,
        )

        spike_tage: dict = {}
        stunden, ohne_pv_stunden = await self._spike_stundenzeilen(anlage, von, bis)
        for tag, rows in stunden.items():
            for feld_name, achse in (("pv_kw", "pv"), ("einspeisung_kw", "einspeisung")):
                if achse == "pv" and tag in ohne_pv_stunden:
                    # N-858 (Gernot 10.12.2026): geprüft wird die PV ohne sonstige Erzeuger, wie der Deckel. An einem
                    # Bestandstag, an dem einer geliefert hat, trägt die Stundenzeile ihn mit, eine PV-Stundenmenge gibt
                    # es nicht (`pv_ist_heute.pv_stunden_der_tage`) — der Tag bekommt auf der PV-Achse keinen Befund.
                    continue
                # Zählerlücken wie HA (R3, Nachträge II): dieselbe Schwelle wie der
                # Aggregator — mal dem Fenster „Zeit seit der letzten Änderung"
                # (Spanne der Zeile plus vorangehende Nullzeilen des Tages). Eine
                # Stunde mit der Energie einer Lücke oder dem Nachtrag eines
                # eingefrorenen Zählers ist kein Spike, solange sie so viele
                # Stunden Erzeugung nicht übersteigt.
                werte = [
                    (r.stunde, getattr(r, feld_name), spanne(getattr(r, "spannen", None), achse))
                    for r in rows if getattr(r, feld_name, None) is not None
                ]
                fenster = deckel_fenster_je_slot(werte)
                for stunde, wert, _n in werte:
                    schwelle_kw = schwelle_pv_einspeisung_stunde_kwh(kwp, spanne=fenster[stunde])
                    if schwelle_kw is not None and abs(wert) > schwelle_kw:
                        spike_tage.setdefault(tag, []).append((stunde, feld_name, wert))
        for tag in spike_tage:
            spike_tage[tag].sort(key=lambda t: (t[0], t[1]))
        return spike_tage

    # ─── Kanal-Tage (HA-Bauform S3, Etappe E-S3-3; Bauplan §5) ────────────

    async def _spike_stundenzeilen(self, anlage: Anlage, von: date, bis: date) -> tuple[dict, frozenset]:
        """Die Stundenzeilen ``{Tag: [Zeilen]}`` für ``_spike_tage`` und die Bestandstage mit lieferndem sonstigem Erzeuger
        (``PvStunden.ohne_pv_stunden``, N-858) — nur **Bestandstage** (Weiche HA-Bauform S3, E-S3-3,
        Entscheid Master H-1 → A). An einem Kanal-Tag (Bilanz-Gruppe Wahl ``kanal``, ``_bilanz_kanal_tage``) kommen
        ``pv_kw`` und ``einspeisung_kw`` aus HAs Statistik: ein Sprung in HAs ``sum`` ist dort HAs Zahl (S3-R9 «HA-konform
        bleibt HA-konform», Soll N-586 «Tag = Monat = HA»), keine eigene Spitzen-Erkennung auf HA-Kanälen. Das
        Reset-Muster (Reset und Rückkehr) meldet die Spiegel-Prüfung «Zählerstände – Sprung in Home Assistant»
        (``datenquelle/ha_sprung.py``) mit dem Weg in HA — eine Lage, eine Meldung.

        ⚠ **Benannte Grenze:** ein reiner Sprung ohne Reset-Muster (Form N3 der Achsen-Matrix) bekommt an einem Kanal-Tag
        keinen Befund — wie vor dem Umbau, als der Schreiber die Stunde klemmte und die Stundenzeile leer blieb.

        **Über die Lesestelle** (HA-Bauform S5, E-S5-2, Wächter S5-R6): ``kanal_stunden.stunden_der_tage`` (EIN Aufruf,
        über ``pv_ist_heute.pv_stunden_der_tage``, N-858); ein Kanal-Tag kommt dort als Mischzeilen im Beginn-Raster und
        fällt über ``ist_beginn_raster`` heraus — dieselbe Tageswahl wie ``_bilanz_kanal_tage`` (``bilanz_leser.kanal_tage``)."""
        from backend.core.berechnungen.slot_konvention import ist_beginn_raster
        from backend.services.energie_profil.pv_ist_heute import pv_stunden_der_tage

        rows_je_tag: dict = {}
        kanal: set = set()
        pv = await pv_stunden_der_tage(self.db, anlage.id, von, bis, felder=self._SPIKE_FELDER, randluecke=False)
        for row in pv.zeilen:
            if ist_beginn_raster(row):
                kanal.add(row.datum)
            rows_je_tag.setdefault(row.datum, []).append(row)
        return {t: rows for t, rows in rows_je_tag.items() if t not in kanal}, pv.ohne_pv_stunden

    #: Die Spalten der Spitzen-Erkennung — Lade-Hinweis für ``stunden_der_tage`` (``spannen`` lädt sie immer).
    _SPIKE_FELDER = ("pv_kw", "einspeisung_kw")

    async def _bilanz_kanal_tage(self, anlage: Anlage, tage) -> dict:
        """Die Tage aus ``tage``, deren Bilanz-Gruppe aus den Kanälen kommt (Wahl ``kanal``) — der Tages-Leser
        ``bilanz_leser.kanal_tage`` (dieselbe Quellenwahl wie Cockpit → Tag), nie die Kanal-Tabelle roh.

        Je Prüflauf und Anlage EIN Aufruf über den weitesten gefragten Bereich (gemerkt am Checker): E7 fragt den
        Bereich aller Tage mit Stundenzeilen, „Einspeisung über Erzeugung" einen Teil davon. Ergebnis
        ``{datum: KanalTag}``."""
        tage = sorted(set(tage))
        if not tage:
            return {}
        vorrat = self.__dict__.setdefault("_kanal_tage_vorrat", {})
        von, bis, gelesen = vorrat.get(anlage.id, (None, None, {}))
        if von is None or tage[0] < von or tage[-1] > bis:
            from backend.services.kanal.bilanz_leser import kanal_tage

            von, bis = min(tage[0], von or tage[0]), max(tage[-1], bis or tage[-1])
            gelesen = await kanal_tage(self.db, anlage.id, von, bis)
            vorrat[anlage.id] = (von, bis, gelesen)
        return {d: gelesen[d] for d in tage if d in gelesen}

    async def _bestandstage_ohne_marke(self, anlage: Anlage, zeilen) -> tuple[list, Optional[int]]:
        """E7 an Kanal-Tagen (Bauplan §5): ``zeilen`` = ``(datum, ohne_marke)`` je Tag mit Stundenzeilen. Ein Tag, dessen
        Bilanz-Gruppe aus den Kanälen kommt, rechnet nicht nach N-92 (Cockpit → Tag liest dort die Kanäle) — er wird
        übersprungen. Rückgabe: die Bestandstage ohne Regelmarke (aufsteigend) und, nur wenn ein Kanal-Tag übersprungen
        wurde, die Zahl aller Bestandstage mit Stundenzeilen (für «von n Bestandstagen»), sonst ``None``."""
        ohne_marke = sorted(d for d, ohne in zeilen if ohne)
        if not ohne_marke:
            return [], None
        kanal = await self._bilanz_kanal_tage(anlage, [d for d, _ in zeilen])
        tage = [d for d in ohne_marke if d not in kanal]
        if len(tage) == len(ohne_marke):
            return tage, None
        return tage, sum(1 for d, _ in zeilen if d not in kanal)

    # ─── Energieprofil-Plausibilität (Counter-Spikes) ─────────────────────

    async def _check_bestandstage_ohne_regelmarke(self, anlage: Anlage) -> list[CheckErgebnis]:
        """E7 (Zählerlücken wie HA, Vorlage Fassung 7 §5): Tage, die **vor dem
        Umbau** gerechnet wurden — ohne Regelmarke (``TagesZusammenfassung.
        verworfen`` NULL, R9) —, begrenzt auf Tage mit Stundenzeilen.

        **Kanal-Tage zählen nicht** (HA-Bauform S3, E-S3-3, Bauplan §5): an einem Tag, dessen Bilanz-Gruppe aus den
        Kanälen kommt, rechnet Cockpit → Tag nicht nach N-92. Wurde einer übersprungen, nennt die Zeile die Zahl
        «k von n Bestandstagen»; sonst bleibt der Wortlaut.

        Solche Tage rechnen weiter nach N-92 (E6): fehlt einer Achse eine
        Stunde, zeigt Cockpit → Tag „—" bei EV/Autarkie/Verbrauch, obwohl die
        neue Regel dort einen Wert hätte (die Energie der Lücke steht in der
        Folgestunde, wie im HA-Dashboard). Nach dem Update heilen nur neu
        aggregierte Tage — ohne diese Zeile blieben Bestandstage still bei
        „—" (Doktrin „Fehleranzeige = Daten-Checker"; Präzedenz v3.45.6
        Speicher-Vorzeichen: **kein** automatischer Nachzug beim Start).

        Eine Zeile für die Anlage, mit dem bestehenden Reparaturweg
        („Zeitraum neu aggregieren", `reaggregate_range`, max. 31 Tage je
        Lauf — das jüngste Fenster, ältere Tage bleiben für den nächsten Lauf
        stehen und werden genannt). Ohne Bestandstage: still.
        """
        from sqlalchemy import and_, exists
        from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung

        tz, tep = TagesZusammenfassung, TagesEnergieProfil
        tage, n_bestand = await self._bestandstage_ohne_marke(anlage, (await self.db.execute(
            select(tz.datum, tz.verworfen.is_(None)).where(
                tz.anlage_id == anlage.id,
                exists().where(and_(tep.anlage_id == tz.anlage_id, tep.datum == tz.datum)),
            )
        )).all())
        if not tage:
            return []

        aeltester, neuester = tage[0], tage[-1]
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, liste_text, tagesliste
        liste, rest, n_gehalten = await tagesliste(self.db, anlage, tage)   # C2: Tagesliste, ohne gehaltene Tage
        from backend.services.energie_profil.aggregations_quelle import (
            ermittle_aggregations_quelle,
        )
        reparatur_moeglich = (
            await ermittle_aggregations_quelle(self.db, anlage, neuester)
        ).vorhanden

        details = (
            "Diese Tage wurden vor dem Update „Zählerlücken wie HA“ gerechnet. "
            "Fehlt dort einer Achse eine Stunde, zeigt die Tagesansicht im Cockpit bei "
            "Eigenverbrauch, Autarkie und Gesamtverbrauch noch „—“. Neu "
            "aggregiert trägt die Stunde nach einer Lücke deren Energie — wie im "
            "Home-Assistant-Energie-Dashboard — und die Tageswerte erscheinen."
        )
        if reparatur_moeglich:
            details += " " + liste_text(liste, rest, n_gehalten)
        else:
            details += (
                " Für die Neuaggregation braucht diese Anlage eine Leistungs- oder "
                "Zähler-Zuordnung in den Datenquellen."
            )
        return [CheckErgebnis(
            kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG,
            schwere=CheckSeverity.INFO, code="tage_vor_umbau_ohne_regelmarke",
            meldung=(
                (f"{len(tage)} Tag(e)" if n_bestand is None else f"{len(tage)} von {n_bestand} Bestandstagen")
                + f" sind vor dem Umbau gerechnet (keine Regelmarke) "
                f"— {aeltester.isoformat()} … {neuester.isoformat()}"
            ),
            details=details,
            action=aktion_tage(liste) if reparatur_moeglich else None,
            # E5 (E4 ⚑1, Master-Entscheid): ohne Quelle springt der Befund auf die fehlende Zuordnung (Leistung am Netz).
            ziel=ziel_datenquelle(feld="netzbezug_w") if not reparatur_moeglich else None,
        )]

    async def _check_tage_ohne_kanal_deckung(self, anlage: Anlage) -> list[CheckErgebnis]:
        """**S5-E2 (b)** (HA-Bauform S5, Bauplan §5, Entscheid Gernot 17.10.2026): die Tage ohne Kanal-Deckung — eine
        INFO-Zeile je Anlage, die Lesart 1 sichtbar macht, ohne sie zu tadeln (kein Handgriff, kein neuer Enum-Wert).

        Gezählt werden die Tage mit Tageszeile, die Stunden tragen (``stunden_verfuegbar > 0`` oder Stundenzeilen; eine
        reine Prognose-Zeile zählt nicht), deren Bilanz-Gruppe NICHT aus den Kanälen kommt (``_bilanz_kanal_tage`` —
        dieselbe Quellenwahl wie Cockpit → Tag; der Vorrat des Prüflaufs, kein zweiter Aufruf). An diesen Tagen liest
        eedc die Mengen aus den gespeicherten Stunden- und Tageswerten (Lesart 1, S5-R3). Ohne solche Tage: still."""
        from sqlalchemy import and_, exists, or_
        from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung

        tz, tep = TagesZusammenfassung, TagesEnergieProfil
        tage = [d for (d,) in (await self.db.execute(
            select(tz.datum).where(
                tz.anlage_id == anlage.id,
                or_(tz.stunden_verfuegbar > 0,
                    exists().where(and_(tep.anlage_id == tz.anlage_id, tep.datum == tz.datum))),
            ).order_by(tz.datum)
        )).all()]
        kanal = await self._bilanz_kanal_tage(anlage, tage)
        ohne = [d for d in tage if d not in kanal]
        if ohne:
            from backend.services.kanal.bilanz_leser import bewusst_leere_tage

            leer = await bewusst_leere_tage(self.db, anlage.id, ohne)
            ohne = [d for d in ohne if d not in leer]
        if not ohne:
            return []
        return [CheckErgebnis(
            kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG,
            schwere=CheckSeverity.INFO, code="tage_ohne_kanal_deckung",
            meldung=(
                f"{_tage_text(len(ohne))} ohne gespeicherte Stundenwerte aus Home Assistant — Mengen aus den Tageswerten "
                f"({ohne[0].isoformat()} … {ohne[-1].isoformat()})"
            ),
            details=(
                "An diesen Tagen kommen PV, Netz oder Speicher nicht aus den bei eedc gespeicherten Stundenwerten aus Home "
                "Assistant und nicht aus den eigenen Zählerständen. eedc liest ihre Mengen deshalb aus seinen Stunden- und "
                "Tageswerten von damals — so wie vor der Umstellung. Tage vor dem ersten gespeicherten Zählerstand sind "
                "kein Fehler und brauchen keinen Handgriff. Liegen Tage danach, hat dort ein Zähler noch keinen "
                "gespeicherten Stand oder seinen ersten erst im Lauf des Tages, während die übrigen schon liefern. Eine "
                "Lücke eines Zählers, der schon geliefert hat, bringt keinen Tag hierher — ob er wieder liefert oder "
                "die Lücke bis heute andauert: ein Tag der Lücke zeigt für ihn den Teil bis zu seinem letzten Stand "
                "oder keinen Wert («—»), wie in Home Assistant. Den Zähler und seine Tage nennt der Hinweis «… keine "
                "Werte geliefert» (für einen PV-Zähler «PV-Zähler … liefert keine Stundenwerte») mit seinem Lösungsweg. "
                "eedc füllt die Lücke nicht. Mit gespeicherten Stundenwerten aus Home "
                f"Assistant: {len(kanal)} Tag(e)."
            ),
        )]

    #: Toleranz der Tagesprüfung „Einspeisung über Erzeugung" (kWh) — Rundung
    #: der Stundenwerte und Netto-Batterie je Stunde (Laden und Entladen in
    #: derselben Stunde heben sich in der Stundenzeile auf).
    EINSPEISUNG_UEBER_ERZEUGUNG_TOLERANZ_KWH = 0.5

    async def _tagesbilanzen(self, anlage: Anlage, marken: dict) -> dict:
        """Je Tag aus ``marken`` (``{datum: verworfen}``) die Tagesbilanz (``TagesBilanz``) — die Weiche Kanal-Tag/
        Bestandstag (HA-Bauform S3, E-S3-3, Bauplan §5): an einem Tag, dessen Bilanz-Gruppe aus den Kanälen kommt, die
        Bilanz des Tages-Lesers (``bilanz_leser.kanal_tage``, Weg 2, kein Deckel); sonst wie bisher aus den
        Stundenzeilen (``bilanz_aus_stundenrows`` mit der Regelmarke). Ein Bestandstag ohne Stundenzeile fehlt."""
        from backend.core.berechnungen.tagesbilanz import bilanz_aus_stundenrows
        from backend.models.tages_energie_profil import TagesEnergieProfil

        tep = TagesEnergieProfil
        kanal = await self._bilanz_kanal_tage(anlage, marken)
        out: dict = {d: k.bilanz for d, k in kanal.items()}
        rows_je_tag: dict = {}
        bestand = [d for d in marken if d not in kanal]
        if bestand:
            for r in (await self.db.execute(
                select(tep).where(tep.anlage_id == anlage.id, tep.datum.in_(bestand))
            )).scalars().all():
                rows_je_tag.setdefault(r.datum, []).append(r)
        for d, rows in rows_je_tag.items():
            out[d] = bilanz_aus_stundenrows(rows, verworfen=marken[d])
        return out

    async def _check_einspeisung_ueber_erzeugung(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Tage **mit Regelmarke**, an denen mehr eingespeist als erzeugt und aus
        dem Speicher entladen wurde (Zählerlücken wie HA, Vorlage §10 Nachträge II).

        Seit der Eigenverbrauch einmal bei 0 geklemmt ist (EV = max(0, ΣPV −
        ΣEinsp)), zeigt Cockpit → Tag an einem solchen Tag 0 statt eines
        Minuswerts. Die Klemme verweist auf den Daten-Checker — der prüfte das
        bis hierher nur je Monat (`monatsdaten.py`, „Einspeisung > PV-Erzeugung").
        Geprüft wird Σ Einspeisung > Σ PV + Σ Entladung + Toleranz: **Entladung
        ins Netz ist erlaubt** (Arbitrage, netzdienlicher Betrieb). Altbestand
        ohne Marke wird nicht geprüft (er rechnet N-92, E7 nennt ihn).

        Häufige Ursachen: PV-Zähler liefert nicht (steht auf 0), Einspeisung und
        Netzbezug vertauscht, Vorzeichen eines kombinierten Netz-Sensors
        umgekehrt. Eine Zeile je Anlage mit Tagesliste; Reparaturweg wie E7
        («Tage neu aufbauen» über das jüngste Fenster der Bestandstage, Kanal-Lage-Weiche
        `_weiche_bereich`, E3), nachdem die
        Zuordnung geprüft ist.

        Die Tageswerte liest ``_tagesbilanzen`` (HA-Bauform S3, E-S3-3): an einem Kanal-Tag die Bilanz des
        Tages-Lesers (Weg 2, kein Deckel), sonst die Stundenzeilen wie bisher.
        """
        from backend.services.energie_profil.kanal_stunden import verworfen_der_tage

        # HA-Bauform S5 (E-S5-2, Wächter S5-R6): die Regelmarken über die Lesestelle — jede Marke, auch die leere (R9),
        # ungemischt (``kanal=()``): an einem Kanal-Tag liest ``_tagesbilanzen`` die Bilanz des Tages-Lesers, die Marke
        # zählt dort nicht; der Kanal-Tag fällt so auch nicht in einen zweiten ``kanal_tage``-Aufruf.
        marken = await verworfen_der_tage(self.db, anlage.id, None, None, kanal=(), leere_marken=True)
        if not marken:
            return []

        from backend.services.daten_checker.datenquelle.keine_laeuft import tage_ab_grenze

        befunde: list[tuple] = []
        ab_keine = await tage_ab_grenze(self.db, anlage)   # H33 (a): ab dort nennt «keine_geraet_zaehlt_weiter» die Ursache
        for d, b in (await self._tagesbilanzen(anlage, marken)).items():
            if not b.einspeisung_erfasst or (ab_keine is not None and d >= ab_keine):
                continue
            quelle = (b.erzeugung_kwh if b.pv_erfasst else 0.0) + b.speicher_entladung_kwh
            if b.einspeisung_kwh > quelle + self.EINSPEISUNG_UEBER_ERZEUGUNG_TOLERANZ_KWH:
                befunde.append((d, b.einspeisung_kwh, b.erzeugung_kwh if b.pv_erfasst else None,
                                b.speicher_entladung_kwh))
        if not befunde:
            return []

        befunde.sort(key=lambda t: t[0], reverse=True)
        neuester, aeltester = befunde[0][0], befunde[-1][0]
        aktion = await self._weiche_bereich(anlage, [b[0] for b in befunde])
        liste = "; ".join(
            f"{d.isoformat()}: Einspeisung {fmt_zahl(e, 1)} kWh, "
            f"PV {fmt_zahl(p, 1) if p is not None else '—'} kWh, Entladung {fmt_zahl(x, 1)} kWh"
            for d, e, p, x in befunde[:10]
        )
        if len(befunde) > 10:
            liste += f"; … und {len(befunde) - 10} weitere"
        return [CheckErgebnis(
            kategorie=CheckKategorie.ENERGIEPROFIL_PLAUSIBILITAET,
            schwere=CheckSeverity.INFO, code="einspeisung_groesser_erzeugung_tage",
            meldung=(
                f"{len(befunde)} Tag(e) mit mehr Einspeisung als Erzeugung "
                f"({aeltester.isoformat()} … {neuester.isoformat()})"
            ),
            details=(
                f"Eingespeist wurde mehr, als PV und Speicher-Entladung zusammen "
                f"geliefert haben (Toleranz {fmt_zahl(self.EINSPEISUNG_UEBER_ERZEUGUNG_TOLERANZ_KWH, 1)} kWh). "
                f"Eigenverbrauch und Autarkie stehen an diesen Tagen auf 0 bzw. „—“. {liste}. "
                "Häufige Ursachen: der PV-Zähler liefert nicht (steht auf 0), Einspeisung und "
                "Netzbezug sind in den Datenquellen vertauscht, oder das Vorzeichen eines "
                "kombinierten Netz-Sensors ist umgekehrt. Zuerst die Zuordnung in den Datenquellen prüfen, danach "
                + ("„Tage neu aufbauen“ für " + ", ".join(f"{date.fromisoformat(t):%d.%m.%Y}" for t in aktion.params["tage"]) + "."
                   if aktion else
                   "die Werte in Home Assistant berichtigen — eedc zeigt an diesen Tagen die Statistik von Home Assistant.")
            ),
            action=aktion,
        )]

    async def _weiche_bereich(self, anlage: Anlage, tage: list) -> Optional[Aktion]:
        """«Tage neu aufbauen» einer Bereichs-Zeile («Ein Sensor je Feld» C2): über die Tage, deren Bilanz aus der Tageszeile
        kommt (die Weiche des Schreibers, ``mengen_weiche_bereich``), als Tagesliste (``neu_aufbau``: höchstens 31, ohne
        gehaltene Tage). An einem Tag aus den gespeicherten Stundenwerten zeigt eedc, was Home Assistant führt — ein Neu-Aufbau
        änderte dort nichts (M1); ohne solchen Tag kein Knopf."""
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, tagesliste
        from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage

        weichen = await weichen_der_tage(self.db, anlage.id, min(tage), max(tage))
        return aktion_tage((await tagesliste(self.db, anlage, weichen.bestandstage(tage)))[0])

    #: Achse → Anzeigename in der Tagesliste des Nachtrag-Hinweises (N-567).
    _NACHTRAG_ACHSEN_LABEL = {"pv": "PV", "einspeisung": "Einspeisung"}

    async def _check_nachtrag_nach_eingefrorenem_zaehler(self, anlage: Anlage) -> list[CheckErgebnis]:
        """N-567: Tage, an denen der Deckel eine Stunde **nur dank seines Fensters**
        durchgelassen hat — ``TagesZusammenfassung.nachtrag`` (Aggregator, `tages_tabelle`).

        Seit dem Deckel-Fenster (Vorlage Zählerlücken §10 Nachträge II) prüft der Deckel eine
        Menge gegen die Zeit seit der letzten Änderung des Standes. Ein Zähler, der Stunden
        still steht und dann nachliefert (Lab 24.05.2026: drei Nullstunden, +37 kWh), bleibt
        damit Menge — wie in HA. Dieselbe Regel lässt aber auch einen Sprung nach einer Nacht
        mit echten Nullen durch (bis ≈ Schwelle × Nullstunden), und der wäre sonst nirgends
        sichtbar: vorher (Fenster n) stand er in ``verworfen`` mit N-94-Hinweis.

        **Nur benennen:** kein Verwerfen, keine Anzeigeregel, kein Knopf. Eine Zeile je Anlage
        mit Tagesliste (neueste zuerst, höchstens zehn je Herkunft). Ohne Nachtrag: still.

        **Der Satz folgt der Herkunft der Tageszeile** (Entscheid Master 26.09.): nur ein Tag aus
        der HA-Langzeitstatistik darf sagen, die Menge habe in HA in derselben Stunde gestanden.
        Ein Tag aus Zählerständen (Snapshot-/MQTT-Pfad, Standalone) nutzt dieselbe Tagestabelle
        und bekommt denselben `nachtrag`, eine HA-Stunde gibt es dort aber nicht. Die Herkunft
        steht in der Provenance der Zeile: der Aggregator sät sie mit `TZ_QUELLE_LTS` genau
        dann, wenn die Stunden aus der HA-Statistik kamen (`aggregator.py`, `tz_source_label`).
        """
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.services.snapshot.boundary_range import TZ_QUELLE_LTS

        def _aus_lts(prov) -> bool:
            return isinstance(prov, dict) and any(
                isinstance(e, dict) and e.get("source") == TZ_QUELLE_LTS for e in prov.values()
            )

        tz = TagesZusammenfassung
        befunde = [
            (d, n, _aus_lts(p)) for d, n, p in (await self.db.execute(
                select(tz.datum, tz.nachtrag, tz.source_provenance).where(
                    tz.anlage_id == anlage.id, tz.nachtrag.is_not(None),
                )
            )).all() if n
        ]
        # HA-Bauform S5 (E-S5-2, Bauplan §10f): Kanal-Tage zählen nicht — an einem Tag, dessen Bilanz-Gruppe aus den
        # Kanälen kommt, wirkt kein Deckel; Cockpit → Tag nennt dort HAs Zahl (Lesart-1-Regel, Wächter S5-R6 erlaubt).
        kanal = await self._bilanz_kanal_tage(anlage, [b[0] for b in befunde])
        befunde = [b for b in befunde if b[0] not in kanal and b[0] not in self._erfassung_stillstand_tage]  # N-799 S3
        if not befunde:
            return []
        befunde.sort(key=lambda t: t[0], reverse=True)
        neuester, aeltester = befunde[0][0], befunde[-1][0]
        aktion = await self._weiche_bereich(anlage, [b[0] for b in befunde])

        def _teile(n: dict) -> str:
            return ", ".join(
                f"{self._NACHTRAG_ACHSEN_LABEL.get(a, a)} {fmt_zahl(float(kwh), 1)} kWh"
                for a, kwh in sorted(n.items())
            )

        def _liste(tage: list) -> str:
            s = "; ".join(f"{d.isoformat()}: {_teile(n)}" for d, n, _ in tage[:10])
            if len(tage) > 10:
                s += f"; … und {len(tage) - 10} weitere"
            return s

        lts = [b for b in befunde if b[2]]
        zaehler = [b for b in befunde if not b[2]]
        teile = []
        if lts:
            teile.append(
                f"Aus der HA-Langzeitstatistik gerechnet: {_liste(lts)}. "
                "eedc folgt hier Home Assistant: die Menge stand in HA in derselben Stunde."
            )
        if zaehler:
            teile.append(
                f"Aus Zählerständen gerechnet (ohne HA-Statistik): {_liste(zaehler)}. "
                "Die Menge steht in der Stunde, in der der Zähler sie gemeldet hat."
            )
        return [CheckErgebnis(
            kategorie=CheckKategorie.ENERGIEPROFIL_PLAUSIBILITAET,
            schwere=CheckSeverity.INFO,
            meldung=(
                f"{len(befunde)} Tag(e) mit Nachtrag nach eingefrorenem Zähler "
                f"({aeltester.isoformat()} … {neuester.isoformat()})"
            ),
            details=(
                "An diesen Tagen stand ein Zähler (PV oder Einspeisung) mehrere Stunden still und "
                "lieferte die Menge danach in einer einzigen Stunde nach — mehr, als in einer Stunde "
                "erzeugt werden kann. Sie zählt im Tag und im Monat mit. "
                + " ".join(teile) + " "
                "Dieselbe Form hat ein Zählersprung nach einer Nacht ohne Erzeugung; stimmt eine "
                "dieser Mengen nicht, liegt der Fehler in der Zähler-Historie der Quelle — in Home Assistant "
                "korrigierst du sie unter Einstellungen → Werkzeuge → Statistik (in älteren Home-Assistant-Versionen: "
                "Entwicklerwerkzeuge → Statistik) mit „Summe anpassen“."
            ),
            code="nachtrag_nach_eingefrorenem_zaehler", werte={"tage": len(befunde), "von": aeltester.isoformat(), "bis": neuester.isoformat(), "nach_lts": len(lts), "nach_zaehler": len(zaehler)},  # E1: angehängt (Dateilänge)
        )]

    async def _check_energieprofil_plausibilitaet(self, anlage: Anlage) -> list[CheckErgebnis]:
        """
        Erkennt Stundenwerte im TagesEnergieProfil, die physikalisch unmöglich sind
        (> Anlagenleistung × 1.5). Tritt typischerweise nach Update-Restarts auf,
        wenn der Counter-Snapshot-Service einen verzerrten kumulativen Wert speichert
        (z. B. der get_value_at-Off-by-one-Bug behoben in v3.25.10).

        Behebung: "Tag neu aggregieren" (für einzelne Tage) oder "Verlauf
        nachrechnen" mit aktiviertem Überschreiben (für längere Bereiche). Beide
        Pfade ziehen seit v3.25.x intern Resnap voran.
        """
        from backend.models.tages_energie_profil import TagesEnergieProfil
        from backend.services.snapshot.plausibility import (
            schwelle_pv_einspeisung_stunde_kwh,
        )
        from datetime import date, timedelta

        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.ENERGIEPROFIL_PLAUSIBILITAET

        # F-58: Nenner ist die Σ der aktiven Erzeuger, nicht der gepflegte
        # Referenzwert `Anlage.leistung_kwp` — die Spike-Schwelle gilt für die
        # Einspeisung, die tatsächlich installierte Module erzeugen können.
        # `mit_bkw=True`, weil die geprüfte Größe die Gesamteinspeisung ist.
        kwp = anlagen_kwp(
            anlage.investitionen, date.today(),
            mit_bkw=True, referenzwert=anlage.leistung_kwp,
        )
        schwelle_kw = schwelle_pv_einspeisung_stunde_kwh(kwp)
        if schwelle_kw is None:
            # Ohne kWp keine sinnvolle Schwelle — Stammdaten-Check meldet das schon
            return ergebnisse

        # Nur die letzten 30 Tage prüfen (ältere Tage sind oft schon korrigiert
        # oder nicht mehr relevant für aktuelle Lernfaktor-Basis)
        bis = date.today()
        von = bis - timedelta(days=self.PR_PLAUSI_FENSTER_TAGE - 1)

        spike_tage = await self._spike_tage(anlage, von, bis, kwp)

        if not spike_tage:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="counter_spikes_ok",
                meldung=f"Keine Counter-Spikes in den letzten {self.PR_PLAUSI_FENSTER_TAGE} Tagen (Schwelle: {fmt_zahl(schwelle_kw, 1)} kW = {fmt_zahl(kwp, 1)} kWp × 1.5)",
            ))
            return ergebnisse

        from backend.services.daten_checker.datenquelle.neu_aufbau import gehaltene_tage
        gehalten = await gehaltene_tage(self.db, anlage, spike_tage)   # C2: kein Knopf über einen gehaltenen Tag
        for datum_spike in sorted(spike_tage.keys(), reverse=True):
            spikes = spike_tage[datum_spike]
            details = "; ".join(
                f"{stunde:02d}:00 {feld}={fmt_zahl(wert, 1)} kW"
                for stunde, feld, wert in spikes
            )
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING,
                meldung=f"Counter-Spike am {datum_spike.isoformat()}: {len(spikes)} Stundenwert(e) > {fmt_zahl(schwelle_kw, 1)} kW",
                details=(
                    f"Stunden mit physikalisch unmöglichem Wert: {details}. "
                    f"Häufige Ursache sind Update-Restarts während des Tages (Counter-Off-by-one). "
                    f"Behebung: „Tag neu aufbauen“ für genau diesen Tag "
                    f"— repariert SensorSnapshots + Aggregate in einem Schritt."
                ),
                # E3 (Kanal-Lage-Weiche R7): «Tag neu aufbauen» — `_spike_tage` liest nur Bestandstage
                # (`_spike_stundenzeilen`), an einem Kanal-Tag entsteht dieser Befund nicht.
                action=None if datum_spike in gehalten else Aktion("reaggregate_day", {"datum": datum_spike.isoformat()}),
                code="counter_spike_tag", werte={"datum": datum_spike.isoformat(), "stunden": len(spikes), "schwelle_kw": schwelle_kw, "kwp": kwp, "spikes": [{"stunde": s, "feld": f, "kw": w} for s, f, w in spikes]},  # E1: angehängt (Dateilänge)
            ))

        return ergebnisse

    def _check_pv_erzeugung(
        self, anlage: Anlage, monatsdaten: list[Monatsdaten]
    ) -> list[CheckErgebnis]:
        """Anlagenweite PV-Erzeugungs-Prüfung (kWp-Verteilung-Etappe).

        Pro erwartetem Monat wird die Quellenlage klassifiziert (SoT
        ``klassifiziere_pv_monat``): alle aktiven Module messen → OK; ein
        Gesamt-Aggregat (``Monatsdaten.pv_erzeugung_kwh``) deckt fehlende
        Strings über kWp-Verteilung ab → INFO; Teil-Lücke ohne Aggregat →
        WARNING; gar keine PV-Quelle → ERROR (Konvention Gernot 2026-06-06:
        nichts berechenbar = ERROR, konsistent mit „Kein Strompreis").

        Scope: PV-Module (Strings). Balkonkraftwerk behält die eigene Pro-
        Modul-Prüfung (eigener Einzel-Sensor, keine String-Verteilung) — seit
        N-651 nur für Monate ohne Anlagenwert: mit ihm trägt das BKW ohne
        eigenen Zähler seinen kWp-Anteil (N-621), es fehlt nichts.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.INVESTITIONEN
        heute = date.today()

        if (lage := pv_monats_lage(anlage.investitionen, monatsdaten, date.today())) is None:
            return ergebnisse
        fehlt, teil_luecke, verteilt, ok_count, erstes_modul = lage

        def _monate(liste: list[str]) -> str:
            txt = ", ".join(liste[:6])
            if len(liste) > 6:
                txt += f" (+{len(liste) - 6} weitere)"
            return txt

        if fehlt:
            # A16/N44: dieser Zustand kann auch entstanden sein, ohne dass der
            # Nutzer je etwas gelöscht hat — die frühere Start-Migration
            # `_migrate_pv_erzeugung_aggregat_clear` hat den Gesamtwert bei
            # Anlagen mit eigenem BKW-Sensor mitgeleert. Deshalb nennt der
            # Befund jetzt den Weg zurück statt nur den Zustand. Kein zweiter
            # Check daneben — der Zustand war hier schon abgedeckt.
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="pv_erzeugung_fehlt_monate",
                meldung=f"PV-Erzeugung fehlt in {len(fehlt)} Monat(en)",
                details=(
                    "Keine PV-Quelle (weder Pro-Modul-Werte noch ein "
                    f"Gesamtwert): {_monate(fehlt)}. Wo ein PV-Sensor zugeordnet "
                    "ist, lassen sich diese Monate neu befüllen — über "
                    "den Statistik-Import („Monatsdaten aus HA-Statistik laden“) "
                    "oder über den Monatsabschluss des betreffenden Monats; "
                    "beide schreiben die Werte je Modul. Ohne zugeordneten "
                    "Sensor müssen die Werte von Hand nachgetragen werden."
                ),
                ziel=ziel_monat_label(fehlt[0], geraet=erstes_modul[fehlt[0]], feld="pv_erzeugung_kwh"),
            ))
        if teil_luecke:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="pv_erzeugung_unvollstaendig",
                meldung=f"PV-Erzeugung unvollständig in {len(teil_luecke)} Monat(en)",
                details=(
                    "Nur ein Teil der Strings erfasst und kein Gesamtwert zum "
                    f"Verteilen hinterlegt: {_monate(teil_luecke)}"
                ),
                ziel=ziel_monat_label(teil_luecke[0], geraet=erstes_modul[teil_luecke[0]], feld="pv_erzeugung_kwh"),
            ))
        if verteilt:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="pv_erzeugung_geschaetzt",
                meldung=f"PV-Erzeugung über kWp-Anteil geschätzt in {len(verteilt)} Monat(en)",
                details=(
                    "Gesamtwert wird anteilig nach kWp auf die Strings verteilt — "
                    f"Pro-String-Genauigkeit eingeschränkt: {_monate(verteilt)}. Ohne Handlung bleibt das so: die Summe "
                    "stimmt, nur die Aufteilung je String ist geschätzt; genauer wird sie mit einem Zähler je String."
                ),
                # Kein `?erfassen=`: hier fehlt nichts, der Gesamtwert wird nur
                # verteilt. Der Block genügt, ein geöffnetes Formular wäre eine
                # Handlungsaufforderung, die die Meldung gar nicht stellt.
            ))
        if not fehlt and not teil_luecke and not verteilt and ok_count:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="pv_erzeugung_ok",
                meldung=f"PV-Erzeugung: Monatsdaten vollständig ({ok_count} Monate)",
            ))

        return ergebnisse

    async def _check_pv_ueber_erfassung(self, anlage: Anlage) -> list[CheckErgebnis]:
        """
        Doppelerfassungs-Verdacht aus eedc-eigenen Tageswerten.

        Zwei unabhängige Signale aus `TagesZusammenfassung` der letzten 30 Tage:
        - PR > 1.05 an ≥ 3 Tagen UND ≥ 20 % der Tage mit verfügbarem PR-Wert
        - Spez. Tagesertrag > 7 kWh/kWp an ≥ 3 Tagen

        Diagnose-Charakter, kein Cap und keine Reparatur-Action — der Anwender
        muss am Sensor-Mapping entscheiden (kein großer Heiler-Knopf).

        ⭐ **Die Ursachenliste nennt BEIDE Seiten des Bruchs (2026-09-02).** Die
        PR ist ``Ertrag ÷ (Einstrahlung × kWp)``; bis dahin nannte der Text nur
        Ursachen im Zähler (Doppelzählung) und bei ``kWp``. Wer die drei
        genannten sauber ausschloss, hatte **keinen nächsten Schritt** und
        landete in den Logs — genau so passiert (coolxmad, #353). Dass die
        Einstrahlungsseite die PR über 1 treiben kann, ist im Baum belegt:
        ``aggregator.py`` warnt bei der PR-Rechenstelle vor GTI-Fehlern
        (#139, PR 1,5–2,8), und v4.0.21 hat einen Standort-Fall behoben, bei dem
        gar keine Strahlung ankam (0,0 statt 206,5 kWh/m²). Eine Liste, die eine
        von zwei Seiten verschweigt, liest sich trotz „weiß eedc nicht" als
        abgeschlossen.
        """
        from datetime import date, timedelta
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.services.snapshot.plausibility import (
            schwelle_pv_einspeisung_stunde_kwh,
        )

        kat = CheckKategorie.PV_UEBER_ERFASSUNG.value
        ergebnisse: list[CheckErgebnis] = []

        # F-58 (NoahPaulick, T89667 #188): Der Nenner ist die Σ der aktiven
        # Erzeuger, nicht der gepflegte Referenzwert. Wer seine PV-Module
        # korrigiert, ohne `Anlage.leistung_kwp` nachzuziehen, bekam hier sonst
        # einen Doppelerfassungs-Verdacht auf Daten, die stimmen — bei ihm mit
        # exakt dem Faktor 2. `mit_bkw=True`, weil der Zähler unten
        # `summe_pv_bkw_kwh` ist (``pv_ist_je_tag``): Zähler und Nenner müssen dieselbe
        # Grundgesamtheit haben, sonst ist ein Balkonkraftwerk allein schon der
        # Grund für die Falschmeldung.
        kwp = anlagen_kwp(
            anlage.investitionen, date.today(),
            mit_bkw=True, referenzwert=anlage.leistung_kwp,
        )
        if kwp <= 0:
            return ergebnisse  # Stammdaten-Check meldet das schon

        bis = date.today()
        von = bis - timedelta(days=self.PR_PLAUSI_FENSTER_TAGE - 1)
        # N-798: die Prüfschritte zum Balkonkraftwerk nur, wenn die Anlage eines hat (wie `stammdaten.py`).
        hat_bkw = any(i.typ == "balkonkraftwerk" and i.ist_aktiv_an(bis) for i in anlage.investitionen)

        result = await self.db.execute(
            select(TagesZusammenfassung).where(
                TagesZusammenfassung.anlage_id == anlage.id,
                TagesZusammenfassung.datum >= von,
                TagesZusammenfassung.datum <= bis,
            )
        )
        tz_list = result.scalars().all()
        if not tz_list:
            return ergebnisse
        # HA-Bauform S5 (E-S5-2, Bauplan §5): die PV-Tagessumme über die Lesestelle — an einem Kanal-Tag der Bilanz die
        # PV des HA-Spiegels bzw. der eigenen Zählerstände (wie Cockpit → Tag), sonst die Tageszeile. Die Performance
        # Ratio bleibt die der Tageszeile.
        from backend.services.energie_profil.kanal_stunden import pv_ist_je_tag

        # Lücke am Rand: der Wert gilt wie in Cockpit → Tag (``mit_randluecke``; die Prognose nimmt den Tag nicht, HP-3).
        pv_je_tag = await pv_ist_je_tag(self.db, anlage.id, tz_list, mit_randluecke=True)

        # F-40 (#385): Tage, an denen ein Counter-Spike steht, sind für den
        # Doppelerfassungs-Verdacht **kein** Beleg — dort ist die Ursache bereits
        # bekannt und wird nebenan gemeldet (`_check_energieprofil_plausibilitaet`),
        # samt Reparatur-Weg. Ein nachgelieferter Zählerstand nach einem
        # Verbindungsausfall erzeugt genau dieses Muster: punktuell überhöht statt
        # dauerhaft. Die Unterscheidung ist der Kern der Meldung — ohne sie
        # behauptet eedc eine Ursache, die es nicht geprüft hat.
        # ⚠ Die Tage werden NICHT verschwiegen: Bleibt danach kein Signal übrig,
        # sagt der Checker das ausdrücklich (INFO weiter unten), statt zu
        # schweigen. Sonst könnte eine echte Doppelzählung, die selbst Spikes
        # auslöst (2× kWp am Mittag), sich hinter dieser Regel verstecken.
        schwelle_spike = schwelle_pv_einspeisung_stunde_kwh(kwp)
        spike_tage = (
            await self._spike_tage(anlage, von, bis, kwp)
            if schwelle_spike is not None else {}
        )
        # ⭐ Zählerlücken wie HA (§2): D und D+1 um ein Mitternachtsbündel sowie
        # Tage mit verworfener PV sind keine Einzeltage für PR oder spez. Ertrag
        # — der Tageswert trägt dort die Energie einer Lücke bzw. hat sie
        # verloren (wie der Lernfaktor).
        from backend.services.energie_profil.vergleichstage import tage_ohne_tagesvergleich
        ohne_vergleich = await tage_ohne_tagesvergleich(
            self.db, anlage.id, "pv", von=von, bis=bis,
        )

        pr_ueberschreitungen: list[tuple[date, float]] = []
        spez_ertrag_ueberschreitungen: list[tuple[date, float]] = []
        verdeckt_durch_spike: set = set()
        tage_mit_pr = 0
        for tz in tz_list:
            if tz.datum in ohne_vergleich:
                continue
            ist_spike_tag = tz.datum in spike_tage

            if tz.performance_ratio is not None:
                tage_mit_pr += 1
                if tz.performance_ratio > self.PR_PLAUSI_SCHWELLE:
                    if ist_spike_tag:
                        verdeckt_durch_spike.add(tz.datum)
                    else:
                        pr_ueberschreitungen.append((tz.datum, tz.performance_ratio))

            tages_pv = pv_je_tag.get(tz.datum) or 0.0
            if tages_pv > 0:
                spez = tages_pv / kwp
                if spez > self.SPEZ_TAGES_ERTRAG_OBERGRENZE_KWH_PRO_KWP:
                    if ist_spike_tag:
                        verdeckt_durch_spike.add(tz.datum)
                    else:
                        spez_ertrag_ueberschreitungen.append((tz.datum, spez))

        anzahl_pr_drueber = len(pr_ueberschreitungen)
        anteil_pr = anzahl_pr_drueber / tage_mit_pr if tage_mit_pr > 0 else 0.0
        pr_signal = (
            anzahl_pr_drueber >= self.PR_PLAUSI_MINDESTTAGE
            and anteil_pr >= self.PR_PLAUSI_MINDEST_ANTEIL
        )
        spez_signal = len(spez_ertrag_ueberschreitungen) >= self.PR_PLAUSI_MINDESTTAGE

        if not pr_signal and not spez_signal:
            if verdeckt_durch_spike:
                # Nichts verschweigen: Die auffälligen Tage sind erklärt, aber
                # der Anwender hat sie gesehen (spez. Ertrag, PR) und soll
                # wissen, wohin sie gehören.
                tage = ", ".join(d.isoformat() for d in sorted(verdeckt_durch_spike, reverse=True)[:5])
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat,
                    schwere=CheckSeverity.INFO.value, code="pv_ueber_erfassung_spike_ueberdeckt",
                    meldung=(
                        f"{len(verdeckt_durch_spike)} auffällige(r) Tag(e) fallen mit "
                        f"Counter-Spikes zusammen — kein Doppelerfassungs-Verdacht"
                    ),
                    details=(
                        f"Betroffen: {tage}. An diesen Tagen steht mindestens ein "
                        "physikalisch unmöglicher Stundenwert — typisch nach einer "
                        "Verbindungsunterbrechung, wenn ein kumulativer Zähler den "
                        "Zuwachs nachliefert und Home Assistant ihn in einen Slot "
                        "bucht. Die übrigen Tage sind unauffällig, eine "
                        "Doppelerfassung passt deshalb nicht zum Bild. Details und "
                        "Reparatur-Weg stehen im Befund „Counter-Spike am …“."
                    ),
                ))
            return ergebnisse

        # Auflistung der jüngsten Treffer (max 5 pro Marker)
        pr_recent = sorted(pr_ueberschreitungen, reverse=True)[:5]
        spez_recent = sorted(spez_ertrag_ueberschreitungen, reverse=True)[:5]

        marker_zeilen: list[str] = []
        if pr_signal:
            beispiele = ", ".join(f"{d.isoformat()}: PR={fmt_zahl(pr, 2)}" for d, pr in pr_recent)
            marker_zeilen.append(
                f"Performance Ratio > {self.PR_PLAUSI_SCHWELLE} an "
                f"{anzahl_pr_drueber} von {tage_mit_pr} Tagen mit Performance-Ratio-Wert ({beispiele})"
            )
        if spez_signal:
            beispiele = ", ".join(f"{d.isoformat()}: {fmt_zahl(s, 1)} kWh/kWp" for d, s in spez_recent)
            marker_zeilen.append(
                f"Spez. Tagesertrag > {fmt_zahl(self.SPEZ_TAGES_ERTRAG_OBERGRENZE_KWH_PRO_KWP, 0)} kWh/kWp "
                f"an {len(spez_ertrag_ueberschreitungen)} Tagen ({beispiele})"
            )

        ergebnisse.append(CheckErgebnis(
            kategorie=kat,
            schwere=CheckSeverity.WARNING.value, code="pv_ueber_erfassung_verdacht", ziel=ziel_datenquelle(feld="pv_gesamt_kwh"),
            meldung="Verdacht auf PV-Doppelerfassung (PR > 1 oder spez. Ertrag zu hoch)",
            details=(
                f"Diagnose-Marker aus den letzten {self.PR_PLAUSI_FENSTER_TAGE} Tagen:\n"
                + "\n".join(f"• {zeile}" for zeile in marker_zeilen) + "\n\n"
                "Mögliche Ursachen — welche zutrifft, weiß eedc nicht:\n"
                + ("• Der WR-Smart-Meter misst AC-seitig nach dem Einspeisepunkt "
                   "eines Balkonkraftwerks — die BKW-Erzeugung ist im WR-Wert "
                   "bereits enthalten, ein separates BKW-Mapping zählt sie nochmal.\n"
                   if hat_bkw else "")
                + "• Ein Sensor ist zweimal zugeordnet (Anlage und Komponente).\n"
                "• Die eingetragene kWp ist zu niedrig — dann ist nicht die "
                "Erzeugung zu hoch, sondern der Vergleichsmaßstab zu klein.\n"
                "• Die Einstrahlung ist zu klein angesetzt — die Performance "
                "Ratio teilt den Ertrag durch Einstrahlung × kWp, also kann "
                "auch diese Seite den Wert über 1 treiben. Typisch bei "
                "fehlender oder falscher Ausrichtung bzw. Neigung der Module, "
                "oder an einem Standort, für den der Wetterdienst keine "
                "brauchbaren Strahlungswerte liefert. Prüfen: Standort der "
                "Anlage, Ausrichtung und Neigung der PV-Module.\n\n"
                "Tage mit bekanntem Counter-Spike sind hier bereits "
                "herausgerechnet (#385)."
                + ("\n\nPrüfen: in den Datenquellen den Block des "
                   "Balkonkraftwerks.\n"
                   "Test-Variante: die BKW-Zuordnung temporär auf „keine“ setzen "
                   "und schauen, "
                   "ob PR und Tagesertrag in den physikalischen Bereich zurückkommen."
                   if hat_bkw else "")
            ),
        ))

        return ergebnisse
