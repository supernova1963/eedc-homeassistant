"""Daten-Checker — Quellen: Provenance-Konflikte, Datenquelle-Status und -Drift (IST je Komponente gegen HA-LTS).
"""
# Reiner Umzug aus `services/daten_checker/datenquelle.py` (18.09.2026, Vorlage 9 des Refactorings grosser
# Dateien): Methoden, Attribute und Helfer 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py`
# traegt `DatenquelleChecks` als Verbund dieser Mixins weiter; `DatenChecker` komponiert wie bisher.

import logging
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Optional
from sqlalchemy import select
from backend.models.anlage import Anlage
from backend.models.data_provenance_log import DataProvenanceLog
from backend.core.berechnungen import PV_KOMPONENTEN_PREFIXE
from backend.services.daten_checker.kategorien import (
    CheckErgebnis,
    CheckKategorie,
    Aktion,
    CheckSeverity,
    _quelle_label,
)
from backend.core.zahlenformat import fmt_zahl
from backend.services.daten_checker.datenquelle.drift_zeilen import (
    drift_komponentenzeilen, drift_tageszeilen, ohne_ziel_sammeln, ohne_ziel_zeilen,
)

logger = logging.getLogger(__name__)

#: Abweichung, ab der der Vergleich mit Home Assistant (Drift) einen Tag meldet — beide Schwellen zugleich: mindestens
#: ``DRIFT_SCHWELLE_KWH`` und mindestens ``DRIFT_SCHWELLE_ANTEIL`` des größeren Werts. Dieselbe Toleranz nimmt die Prüfung
#: «andere Werte des Tages bleiben gleich», wenn eedc nach dem Löschen eines Felds einen gemeinsamen Tageswert neu bildet
#: (``services/feld_loeschen_geteilt.py``, «Ein Sensor je Feld», Abschnitt 2r, H53 = A).
DRIFT_SCHWELLE_KWH = 2.0
DRIFT_SCHWELLE_ANTEIL = 0.05


@dataclass
class _DriftKontext:
    """Was die Phasen von ``QuellenChecks._check_datenquelle_drift`` teilen (RF-64, Bauform RF-1).

    Die Eingänge lädt der Orchestrator (die Tageszeilen der 90 Tage, die eedc-Seite je Tag aus der Lesestelle, alle
    Investitionen der Anlage); die beiden Achsen füllen die drei Sammlungen darunter, die Zeilen-Phasen lesen sie.
    """

    anlage: Anlage
    kat: str
    tz_list: list
    komp_je_tag: dict
    alle_invs: list
    drift_pro_tag: list[tuple[date, float, float]] = field(default_factory=list)  # (datum, eedc, ha)
    # N-201, zweite Achse: dieselbe Frage je NICHT-PV-Komponente.
    # `{key: [(datum, eedc, ha), …]}` — je Gerät gesammelt statt je Tag,
    # weil eine Wallbox mit 30 Drift-Tagen sonst 30 Zeilen erzeugt, die
    # alle dasselbe sagen.
    drift_komponente: dict[str, list[tuple[date, float, float]]] = field(default_factory=dict)
    # Der LTS-Read ist das Teure an dieser Prüfung. Er wird EINMAL gefahren
    # und aufgehoben — die zweite Achse liest nicht noch einmal.
    ha_komp_je_tag: dict[date, dict] = field(default_factory=dict)
    # N-790: trägt die Anlage gespeicherte Stundenwerte aus Home Assistant (``kanal/konsistenz.spiegel_quellen_anzahl``)?
    # Dann tragen die Zeilen «Aus Home Assistant neu übernehmen», sonst «Tag neu aufbauen».
    hat_spiegel: bool = False
    #: Der HA-Leser der Prüfung (``ha_vergleich.py``): je Feld der zugeordnete Sensor, mit den Argumenten des Schreibers.
    vergleich: object = None
    #: «Ein Sensor je Feld» C1: die Weiche des Schreibers je Tag (``mengen_weiche_bereich``) — ein Schlüssel, der an einem
    #: Tag aus den gespeicherten Stundenwerten kommt, wird hier nicht verglichen (dort fragt ``stundenwerte.py``
    #: «gespeichert = Home Assistant?»); verglichen wird nur, was die Tageszeile trägt — gegen das, was ein Neu-Aufbau schriebe.
    weichen: object = None
    #: Gegenrichtung (C1, «beidseitig»): ``{Schlüssel: [(Tag, Wert)]}`` der Tageszeile ohne Ziel des Lesers.
    ohne_ziel: dict = field(default_factory=dict)


#: Die Herkunft einer Tageszeile aus dem Snapshot-Pfad (eedcs Zählerstände statt der Statistik in Home Assistant) — W5:
#: ``auto:monatsabschluss`` ist das Label dieses Pfads (``energie_profil/aggregator.py``), kein Auslöser.
_QUELLE_SNAPSHOT = "auto:monatsabschluss"


def _haeufigste_quelle(tz) -> Optional[str]:
    """Die häufigste ``source`` der Provenance einer Tageszeile (der Repräsentant der Zeile)."""
    from collections import Counter

    quellen = [e.get("source", "") for e in (tz.source_provenance or {}).values() if isinstance(e, dict)]
    return Counter(quellen).most_common(1)[0][0] if quellen else None


async def _hat_ha_zaehler(db, anlage) -> bool:
    """Trägt die Anlage heute einen Zähler aus der Statistik in Home Assistant (die Auswahl des Schreibers)?"""
    from backend.models.investition import Investition
    from backend.services.snapshot.lts_aggregator import _lts_eintraege

    from datetime import date as _date   # beim Aufruf (Proben stellen «heute» über ``sys.modules``)

    heute = _date.today()
    invs = {str(i.id): i for i in (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id)))
            .scalars().all() if i.ist_aktiv_an(heute)}
    return bool(_lts_eintraege(anlage, invs, heute))


async def _neuaufbau_schreibt(db, anlage, tag: date) -> Optional[str]:
    """M1 des Knopfs «Tage neu aufbauen» der Zeile «Aggregate aus älterer Quelle»: schreibt ein Neu-Aufbau am jüngsten Tag der
    Liste überhaupt etwas? ``None`` ja; sonst der Satz, warum nicht (keine Leistungs-/Zählerzuordnung, wie «vor dem Umbau
    gerechnet»; Home Assistant führt für den Tag keine Statistik der zugeordneten Zähler — der Leser des Schreibers)."""
    from backend.models.investition import Investition
    from backend.services.energie_profil.aggregations_quelle import ermittle_aggregations_quelle
    from backend.services.snapshot import lts_aggregator as lts

    if not (await ermittle_aggregations_quelle(db, anlage, tag)).vorhanden:
        return ("Für den Neu-Aufbau braucht diese Anlage eine Leistungs- oder Zähler-Zuordnung in den Datenquellen; deshalb "
                "steht hier kein Knopf.")
    invs = {str(i.id): i for i in (await db.execute(select(Investition).where(Investition.anlage_id == anlage.id)))
            .scalars().all() if i.ist_aktiv_an(tag)}
    if not await lts.get_komponenten_tageskwh_lts(anlage, invs, tag, **await lts.tag_kwargs(db, anlage.id, tag)):
        return ("Home Assistant führt für diese Tage keine Statistik der zugeordneten Zähler — ein Neu-Aufbau schriebe nichts; "
                "deshalb steht hier kein Knopf.")
    return None


async def _snapshot_bestandstage(db, anlage) -> list[date]:
    """W5 (C2): die Tage der letzten 90 bis gestern, deren Tageszeile aus dem Snapshot-Pfad kam und aus der Tageszeile gelesen
    wird (die Weiche des Schreibers) — über sie läuft «Tage neu aufbauen»."""
    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ
    from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage

    from datetime import date as _date   # beim Aufruf (Proben stellen «heute» über ``sys.modules``)

    bis = _date.today() - timedelta(days=1)
    von = bis - timedelta(days=89)
    zeilen = (await db.execute(select(TZ).where(TZ.anlage_id == anlage.id, TZ.datum >= von, TZ.datum <= bis,
                                                TZ.stunden_verfuegbar > 0))).scalars().all()
    tage = [z.datum for z in zeilen if _haeufigste_quelle(z) == _QUELLE_SNAPSHOT]
    return (await weichen_der_tage(db, anlage.id, von, bis)).bestandstage(tage) if tage else []


class QuellenChecks:
    """Prüfungen zu Quellen-Konflikten, Datenquelle-Status und Drift gegen HA."""

    async def _check_provenance_conflicts(
        self, anlage: Anlage, days: int = 30,
    ) -> list[CheckErgebnis]:
        """Prüft das Audit-Log auf Felder mit ≥ 2 distinct sources im Zeitraum.

        Hinweis-Charakter (Memory-Linie feedback_daten_checker_kein_akzeptiert.md):
        kein Quittier-Knopf, nur Diagnose. Der Resolver hat den angezeigten Wert
        bereits aus der höchstprioren Quelle gewählt — für den Anwender gibt es
        nichts zu tun, daher INFO und kein Aktions-Link (#305 Befund 1). Eine
        echte „Quellen-Konflikte auflösen"-Aktion bleibt eine eigene spätere
        Etappe (P4); erst wenn sie existiert, darf hier wieder ein Link stehen.
        """
        from sqlalchemy import func

        kat = CheckKategorie.PROVENANCE_CONFLICT.value
        cutoff = datetime.now() - timedelta(days=days)

        # Investition-IDs der Anlage für InvestitionMonatsdaten-Joins
        inv_ids = [inv.id for inv in anlage.investitionen]

        # row_pk_json als Substring-Filter:
        #   - monatsdaten / tages_zusammenfassung / tages_energie_profil:
        #     '{"anlage_id": <id>, ...}'
        #   - investition_monatsdaten: '{"investition_id": <id>, ...}' für jede
        #     Investition der Anlage
        # N-802: jede Nadel endet mit dem Trennzeichen des Natural Keys (`,` vor dem
        # nächsten Feld bzw. `}` am Ende, Serialisierung `services/provenance.py::_row_pk_json`)
        # — ohne Abschluss traf `"anlage_id": 1` auch die Anlagen 10–19 (ebenso Geräte).
        needles = [
            f'"{schluessel}": {wert}{ende}'
            for schluessel, wert in [("anlage_id", anlage.id), *(("investition_id", iid) for iid in inv_ids)]
            for ende in (",", "}")
        ]

        from sqlalchemy import or_
        row_filter = or_(*(DataProvenanceLog.row_pk_json.contains(n) for n in needles))

        stmt = (
            select(
                DataProvenanceLog.table_name,
                DataProvenanceLog.row_pk_json,
                DataProvenanceLog.field_name,
                func.count(func.distinct(DataProvenanceLog.source)).label("n_sources"),
                func.group_concat(DataProvenanceLog.source.distinct()).label("sources"),
            )
            .where(
                DataProvenanceLog.written_at >= cutoff,
                row_filter,
            )
            .group_by(
                DataProvenanceLog.table_name,
                DataProvenanceLog.row_pk_json,
                DataProvenanceLog.field_name,
            )
            .having(func.count(func.distinct(DataProvenanceLog.source)) >= 2)
        )
        result = await self.db.execute(stmt)
        konflikte = result.all()

        if not konflikte:
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="provenance_ok",
                meldung=f"Keine Quellen-Konflikte in den letzten {days} Tagen",
            )]

        # Detail-Zeile nennt künftig „Feld X im Zeitraum Y (Quelle ↔ Quelle)"
        # statt nur „1× in monatsdaten" — Safi105 #301: der Anwender will den
        # konkreten Treffer sehen, um in Einstellungen → Daten gezielt
        # nachzusehen. row_pk_json trägt den Natural Key (jahr/monat bzw. datum),
        # group_concat(sources) die beteiligten Schreiber.
        inv_label = {
            inv.id: f"{inv.bezeichnung}" for inv in anlage.investitionen
        }

        def _zeitraum(pk_raw: str) -> str:
            try:
                pk = json.loads(pk_raw)
            except (TypeError, ValueError):
                return ""
            if "datum" in pk:
                stunde = pk.get("stunde")
                return f"{pk['datum']} {stunde:02d}:00" if stunde is not None else str(pk["datum"])
            if "jahr" in pk and "monat" in pk:
                return f"{pk['jahr']}-{pk['monat']:02d}"
            return ""

        def _kontext(table_name: str, pk_raw: str) -> str:
            # investition_monatsdaten: Komponenten-Name statt anonymer Tabelle
            if table_name == "investition_monatsdaten":
                try:
                    iid = json.loads(pk_raw).get("investition_id")
                except (TypeError, ValueError):
                    iid = None
                return inv_label.get(iid, "Komponente")
            return "Monatsdaten" if table_name == "monatsdaten" else "Tagesdaten"

        details_lines = []
        for table_name, pk_raw, field_name, _n, sources in konflikte:
            zeitraum = _zeitraum(pk_raw)
            quellen = " ↔ ".join(
                _quelle_label(s) for s in sorted((sources or "").split(",")) if s
            )
            teile = [_kontext(table_name, pk_raw), field_name]
            if zeitraum:
                teile.append(zeitraum)
            zeile = " · ".join(teile)
            if quellen:
                zeile += f" ({quellen})"
            details_lines.append(zeile)

        # Bei vielen Treffern Liste kürzen, damit der Hinweis lesbar bleibt.
        MAX_ZEILEN = 15
        if len(details_lines) > MAX_ZEILEN:
            rest = len(details_lines) - MAX_ZEILEN
            details_lines = details_lines[:MAX_ZEILEN] + [f"… und {rest} weitere"]
        details = "\n".join(details_lines)

        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO.value, code="provenance_konflikte",
            meldung=(
                f"{len(konflikte)} Felder hatten in den letzten {days} Tagen "
                f"Werte aus mehreren Quellen — der Resolver hat automatisch die "
                f"höchstpriore Quelle gewählt. Reiner Nachvollziehbarkeits-"
                f"Hinweis, kein Handlungsbedarf."
            ),
            details=details,
        )]

    async def _check_datenquelle_status(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Etappe 4 v3.31.0: zeigt, welcher Datenquellen-Pfad für die Energie-
        Aggregate aktiv ist.

        Konstellationen:
          a) HA-LTS aktiv (HA-Add-on-Modus, sensor_mapping vorhanden) →
             externe Statistics-Quelle, höchste Genauigkeit (Σ Hourly == Daily)
          a') HA-Spiegel (Kanal-Tag, `TZ_QUELLE_KANAL`, seit HA-Bauform S3/S5) →
             ebenfalls OK, Σ Stunden = Tag per Konstruktion (Z4, 9.11.2026)
          b) Snapshot-Fallback (HA-LTS verfügbar, aber Aggregat-Provenance
             noch auf älteren Quellen) → typischer Zustand nach Upgrade,
             heilt sich mit nächstem Auto-Vollbackfill
          c) Standalone-Modus (kein HA-LTS) → MQTT-Sensor-Snapshots,
             eingeschränkt durch Sub-Stunden-Boundary-Effekte

        Memory-Linie `feedback_grenze_externe_daten_diagnose.md`: ehrliche
        Diagnose, keine Beschönigung. Memory `project_etappe_4_ha_lts_sot.md`.
        """
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.services.snapshot.boundary_range import TZ_QUELLE_GESPEICHERT, TZ_QUELLE_KANAL
        from backend.models.tages_energie_profil import TagesZusammenfassung

        kat = CheckKategorie.DATENQUELLE_STATUS.value
        ha_svc = get_ha_statistics_service()
        ha_lts_verfuegbar = ha_svc.is_available

        # Letzte TagesZusammenfassung-Provenance prüfen (Hint, welcher Pfad
        # tatsächlich beim letzten Aggregator-Lauf griff).
        # stunden_verfuegbar > 0 schließt leere Stub-Rows aus: Ein Monats-
        # abschluss für den laufenden Monat legt via backfill_range auch für
        # noch nicht stattgefundene Tage TagesZusammenfassung-Rows an
        # (stunden_verfuegbar=0, Source 'auto:monatsabschluss'). Ohne diesen
        # Filter griffe datum.desc() so eine Zukunfts-Row und der Hint zeigte
        # bis zum Verstreichen dieser Tage einen Fehlalarm.
        result = await self.db.execute(
            select(TagesZusammenfassung)
            .where(TagesZusammenfassung.anlage_id == anlage.id)
            .where(TagesZusammenfassung.stunden_verfuegbar > 0)
            .order_by(TagesZusammenfassung.datum.desc())
            .limit(1)
        )
        tz = result.scalar_one_or_none()

        letzte_source = _haeufigste_quelle(tz) if tz is not None else None

        if ha_lts_verfuegbar and letzte_source in (
            "external:ha_statistics:hourly", "external:ha_statistics:daily",
        ):
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="datenquelle_ha_lts_ok",
                meldung="HA-Statistics als Source-of-Truth aktiv",
                details=(
                    "Energie-Aggregate werden direkt aus den HA-Long-Term-"
                    "Statistics gelesen. Stunden- und Tageswerte sind konsistent "
                    "(Σ Stundenwerte = Tagessumme per Konstruktion)."
                ),
            )]
        if ha_lts_verfuegbar and letzte_source in (TZ_QUELLE_KANAL, TZ_QUELLE_GESPEICHERT):   # N4: umgelegter Tag
            # Z4 (9.11.2026): seit der HA-Bauform (S3/S5) schreibt ein Kanal-Tag `auto:kanal_tag` als Herkunft — Tag und
            # Stunde kommen aus dem gespiegelten HA-Zähler. Bis dahin fiel er in den Zweig «ältere Quelle» darunter, und
            # jeder HA-Anwender mit Kanal-Tagen sah dauerhaft eine INFO, die sich «mit dem nächsten Lauf» heilen sollte.
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="datenquelle_kanal_ok",
                meldung="Gespeicherte Stundenwerte aus Home Assistant als Quelle aktiv",
                details=(
                    "Tag und Stunde kommen aus dem gespiegelten HA-Zähler (Kanal-Tag). Stunden- und Tageswerte "
                    "sind konsistent (Σ Stunden = Tag per Konstruktion)."
                ),
            )]
        if ha_lts_verfuegbar and tz is None:
            # Es gibt ÜBERHAUPT keine aggregierte Tageszeile. Bis 2026-08-05
            # fiel dieser Fall in den Zweig darunter und erzeugte den Satz
            # „die TagesZusammenfassung vom **?** wurde aber noch aus
            # **unbekannt** geschrieben" — eine Behauptung über eine Zeile, die
            # es nicht gibt, und ein Fehlerbild, das jeder frisch eingerichtete
            # Anwender in der ersten Stunde zu sehen bekam. Der Zustand ist
            # nicht „falsche Quelle", sondern „noch nichts da"; ein Anwender,
            # der nach der Quelle sucht, sucht am falschen Ort.
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO.value, code="datenquelle_noch_keine_tageswerte",
                meldung="Noch keine Tageswerte aggregiert",
                details=(
                    "HA-Statistics ist erreichbar, aber es liegt noch keine "
                    "Tageszusammenfassung mit Stundenwerten vor. Direkt nach "
                    "der Einrichtung ist das normal — die Aggregation läuft "
                    "stündlich, die ersten Werte stehen also innerhalb einer "
                    "Stunde bereit. Bleibt es dabei, fehlt meist die Zuordnung "
                    "der kWh-Zähler in den Datenquellen (es müssen die "
                    "kWh-Zeilen belegt sein, nicht nur die Watt-Zeilen). "
                    "Zurückliegende Tage holt „Lücken aus HA-LTS nachfüllen“ "
                    "in der Reparatur-Werkbank."
                ),
            )]
        if ha_lts_verfuegbar:
            return await self._aeltere_quelle(anlage, tz, letzte_source, kat)
        # HA-LTS nicht verfügbar → Standalone-Modus (Docker ohne HA-Verbindung
        # oder fehlende HA-Recorder-URL)
        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO.value, code="betriebsart_standalone",
            meldung="Standalone-Modus aktiv (kein HA-LTS)",
            details=(
                "Keine HA-Long-Term-Statistics verfügbar — Energie-Aggregate "
                "werden aus 5-Minuten-Sensor-Snapshots berechnet. Im HA-Add-on-"
                "Modus wäre eine höhere Konsistenz möglich (Σ Stunden = Tag). "
                "Die Prüfungen gegen Home Assistant (Sensoren in der Langzeitstatistik, Abweichung zu Home Assistant) "
                "laufen deshalb nicht — der Kopf des Daten-Checkers nennt sie als nicht ausführbar."
            ),
        )]

    async def _aeltere_quelle(self, anlage: Anlage, tz, letzte_source: Optional[str], kat: str) -> list[CheckErgebnis]:
        """«Aggregate aus älterer Quelle» nach W5 (Gegenprüfung Knöpfe/Quellen, «Ein Sensor je Feld» C2): Befund nur, wenn die
        jüngste Tageszeile aus dem Snapshot-Pfad kam (eedcs Zählerstände) und die Anlage einen Zähler aus Home Assistant
        trägt — an einer Anlage ohne solchen Zähler (MQTT) ist der Snapshot-Pfad ihr Weg, kein Befund. Knopf: «Tage neu
        aufbauen» über die Tage aus dem Snapshot-Pfad (Tagesliste, ohne gehaltene Tage)."""
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, liste_text, tagesliste

        if letzte_source != _QUELLE_SNAPSHOT or not await _hat_ha_zaehler(self.db, anlage):
            return []
        liste, weitere, gehalten = await tagesliste(self.db, anlage, await _snapshot_bestandstage(self.db, anlage))
        ohne_wirkung = await _neuaufbau_schreibt(self.db, anlage, liste[-1]) if liste else None
        if ohne_wirkung:
            liste, weitere = [], 0
        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO.value, code="datenquelle_aggregate_aeltere_quelle",
            meldung="HA-Statistics-Pfad bereit, Aggregate aus älterer Quelle",
            details=(
                f"Home Assistant ist erreichbar, die Tageszeile vom {tz.datum:%d.%m.%Y} hat eedc aber aus den eigenen "
                "Zählerständen gebildet statt aus der Statistik in Home Assistant. Diese Tage behalten ihre Werte — der "
                "Monatsabschluss rechnet nur Tage nach, die noch fehlen. " + (ohne_wirkung or liste_text(liste, weitere, gehalten))
            ),
            action=aktion_tage(liste),
        )]

    async def _check_datenquelle_drift(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Etappe 6 v3.31.1: Per-Tag-PV-Tagessumme der TagesZusammenfassung
        gegen HA-LTS-Daily-Read der letzten 90 Tage vergleichen. Bei Drift
        über Schwelle pro Tag ein Eintrag mit Inline-Reparatur-Action.

        Hintergrund: Etappe 4 hat den Aggregator auf HA-LTS umgestellt,
        bestehende Tage stehen aber noch auf alten Mix-Source-Werten
        (additive Migration, #190). Dieses Werkzeug macht die Drift
        sichtbar und bietet pro Tag einen Reparatur-Pfad — getrennt von
        Sammel-Aktionen in der Reparatur-Werkbank, damit Massen-
        Reparaturen aktiv gewählt werden müssen.

        Schwelle: |Δ| ≥ 2 kWh UND |Δ|/max ≥ 5 % gleichzeitig. Sortierung
        nach |Δ| desc, Limit 20 Einträge.

        **Zwei Achsen, seit N-201.** Bis dahin verglich diese Prüfung
        ausschließlich die PV-Tagessumme (Σ ``pv_*`` + ``bkw_*``) — die
        Begründung dafür lautete „andere Größen koppeln meistens mit" und war
        nie gemessen. Wallbox, E-Auto, Wärmepumpe und Sonstiges liefen damit
        **nie** gegen HA, obwohl ihre Werte ROI, Ersparnis und CO₂ tragen.

        * **PV/BKW als Summe.** Mehrere Strings messen dieselbe Sache; ihre
          Summe ist die Größe, die der Anwender kennt.
        * **Alles andere je Gerät.** Geräte sind keine gemeinsame Menge — in
          einer Summe gliche ein Plus an der Wärmepumpe ein Minus an der
          Wallbox aus, und übrig bliebe eine unauffällige Null. Ausgabe: ein
          Eintrag je Komponente mit dem größten Tag als Beleg und
          Reparatur-Ziel.

        Nicht in der zweiten Achse: ``batterie_*`` (Netto darf 0 sein, das
        Vorzeichen hat ``_check_batterie_vorzeichen_historie``) und jeder Key,
        der auf einer der beiden Seiten fehlt oder 0 ist — das ist eine Lücke
        und gehört ``_check_leere_tage_trotz_zaehler``, kein zweiter Turm.

        #311: Verglichen wird ausschließlich über PV-/BKW-Keys, die der
        LTS-Read für den Tag liefern konnte. Keys, die der LTS-Pfad nicht
        lesen kann (Sensor ohne `has_sum`, nicht in statistics_meta,
        Stunden-Lücke), werden NICHT als „HA = 0" gewertet — sonst entsteht
        Phantom-Drift (-100 %) plus ein destruktiver Reparatur-Knopf, der
        korrekte Snapshot-Werte überschreiben würde. Der Aggregator fällt im
        selben Fall auf den Snapshot-Pfad zurück; der Check tut es analog,
        indem er nicht-lesbare Keys aus dem Vergleich ausnimmt.

        **Phasenform (RF-64, 5.11.2026).** Der Orchestrator lädt (Tageszeilen der 90 Tage bis gestern, die eedc-Seite
        über die Lesestelle, die Investitionen) und reicht einen ``_DriftKontext`` durch vier Phasen in Lesereihenfolge:
        ``_drift_pv_achse`` (Achse 1, PV/BKW als Summe je Tag — Aktiv-Grenze N-64, #311, der LTS-Read einmal),
        ``_drift_komponenten_achse`` (Achse 2, N-201 — je Nicht-PV-Komponente ohne ``batterie_*``),
        ``_drift_tageszeilen`` (|Δ| absteigend, höchstens 20) und ``_drift_komponentenzeilen`` (je Komponente EIN
        Eintrag). Die OK-Zeile und die «… plus N weitere»-Zeile bleiben im Orchestrator; Texte und Reihenfolge wie vorher.

        Memory-Linien:
          - feedback_kein_grosser_heiler_knopf.md (keine Sammel-Reparatur
            in der Liste — Verweis auf Reparatur-Werkbank)
          - feedback_daten_checker_kein_akzeptiert.md (keine Quittier-
            Aktion — Eintrag verschwindet nur durch tatsächliche Reparatur)
          - feedback_reparatur_statt_loesch_features.md (Reparatur-Pfad
            ist der einzige Pfad)
          - feedback_grenze_externe_daten_diagnose.md („nicht gelesen"
            ≠ „= 0" — #311 Phantom-Drift)
        """
        from datetime import date, timedelta as _td
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.models.investition import Investition as _Inv

        kat = CheckKategorie.DATENQUELLE_DRIFT.value

        ha_svc = get_ha_statistics_service()
        if not ha_svc.is_available:  # Standalone-Modus: kein Vergleich möglich (E5 V4: Kopfzeile «nicht ausführbar»)
            self._nicht_ausfuehrbar_merken("Abweichung zu Home Assistant", "Standalone")
            return []

        bis = date.today() - _td(days=1)
        von = bis - _td(days=89)  # 90 Tage inkl. bis

        tz_result = await self.db.execute(
            select(TagesZusammenfassung).where(
                TagesZusammenfassung.anlage_id == anlage.id,
                TagesZusammenfassung.datum >= von,
                TagesZusammenfassung.datum <= bis,
            )
        )
        tz_list = list(tz_result.scalars().all())
        if not tz_list:
            return []  # Keine Daten — frische Anlage, kein Vergleich nötig
        # HA-Bauform S5 (E-S5-2, Bauplan §5): die eedc-Seite über die Lesestelle — an einem Kanal-Tag der Bilanz
        # PV/BKW, Netz und Speicher aus dem HA-Spiegel bzw. den eigenen Zählerständen (wie Cockpit → Tag; der Vergleich
        # mit HA ergibt dort keinen Befund), alle übrigen Schlüssel und jeder Bestandstag aus der Tageszeile. Lade-Hinweis
        # (E-S5-3 Nachzug M-1): die zweite Achse liest jeden Geräte-Schlüssel, den HA liefert (Wallbox, E-Auto, Wärmepumpe,
        # Sonstiges) — alle Gruppen; an einem Kanal-Tag trägt die Tageszeile sie seit S5b nicht mehr.
        from backend.services.energie_profil.kanal_stunden import KOMPONENTEN_GRUPPEN, komponenten_der_tage

        komp_je_tag = await komponenten_der_tage(self.db, anlage.id, von, bis, gruppen=KOMPONENTEN_GRUPPEN)

        inv_result = await self.db.execute(
            select(_Inv).where(_Inv.anlage_id == anlage.id)
        )
        alle_invs = list(inv_result.scalars().all())

        from backend.services.daten_checker.datenquelle.ha_vergleich import lade_ha_vergleich

        from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage
        from backend.services.kanal.konsistenz import spiegel_quellen_anzahl

        ctx = _DriftKontext(
            anlage=anlage, kat=kat, tz_list=tz_list, komp_je_tag=komp_je_tag, alle_invs=alle_invs,
            vergleich=await lade_ha_vergleich(self.db, anlage, von, bis + _td(days=1)),
            weichen=await weichen_der_tage(self.db, anlage.id, von, bis),
        )
        await self._drift_pv_achse(ctx)
        self._drift_komponenten_achse(ctx)
        await ohne_ziel_sammeln(self.db, ctx)
        if ctx.drift_pro_tag or ctx.drift_komponente or ctx.ohne_ziel:
            ctx.hat_spiegel = await spiegel_quellen_anzahl(self.db, anlage.id) > 0

        if not ctx.drift_pro_tag and not ctx.drift_komponente and not ctx.ohne_ziel:
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="drift_ok",
                meldung="Keine signifikanten Abweichungen zu HA-Statistics (letzte 90 Tage)",
                details=(
                    "Geprüft wurde die PV-Tagessumme gegen die HA-Statistics-"
                    "Tagessumme — und zusätzlich jede andere zugeordnete "
                    "Komponente einzeln (Wallbox, E-Auto, Wärmepumpe, "
                    "Sonstiges). Schwelle je Vergleich: ≥ 2 kWh UND ≥ 5 % "
                    "Abweichung gleichzeitig — kleinere Boundary-Drift wird "
                    "bewusst ignoriert. Der Speicher steht nicht in dieser "
                    "Liste: sein Tages-Netto darf 0 sein, und sein Vorzeichen "
                    "hat eine eigene Prüfung."
                ),
            )]

        # Seit «Ein Sensor je Feld» C1 tragen die Zeilen nur Werte aus der Tageszeile (die Weiche); mit gespeicherten
        # Stundenwerten aus Home Assistant der Abgleich + Neu-Aggregation des Tages (N-790), sonst «Tag neu aufbauen».
        # E5 V2: die Zeilen in `drift_zeilen.py`; die über 20 hinaus weggelassenen Tage stehen als `weitere` an der
        # Gruppenzeile der Tageszeilen (früher eine Restzeile «… plus n weitere Tag(e) mit Drift»).
        return drift_tageszeilen(ctx) + drift_komponentenzeilen(ctx) + await ohne_ziel_zeilen(self.db, ctx)

    @staticmethod
    async def _drift_pv_achse(ctx: _DriftKontext) -> None:
        """Achse 1 (Etappe 6, #311, N-64): die PV-/BKW-Tagessumme je Tageszeile gegen HA-LTS.

        Je Tag die Aktiv-Grenze des Tages, EIN LTS-Read (aufgehoben in ``ctx.ha_komp_je_tag`` für die zweite Achse),
        verglichen nur über die PV-/BKW-Keys, die der LTS-Read liefern konnte; ein Tag mit beiden Seiten ≤ 0 fällt
        heraus. Drift bei ``Δ ≥ 2 kWh UND Δ/max ≥ 5 %`` ⇒ ``ctx.drift_pro_tag``.
        """
        anlage, alle_invs, komp_je_tag = ctx.anlage, ctx.alle_invs, ctx.komp_je_tag
        tz_list, drift_pro_tag, ha_komp_je_tag = ctx.tz_list, ctx.drift_pro_tag, ctx.ha_komp_je_tag
        for tz in tz_list:
            # N-64 — **die Aktiv-Grenze gehört PRO TAG gezogen**, sonst entsteht
            # Phantom-Drift. `get_komponenten_tageskwh_lts` liest, was das
            # `sensor_mapping` hergibt, und filtert selbst nicht; der Schreiber
            # der Gegenseite (`energie_profil.aggregator.aggregate_day`) lädt
            # seine Investitionen dagegen mit `aktiv_am_tag(datum)`. Ein an
            # diesem Tag noch nicht angeschafftes, bereits stillgelegtes oder
            # auf `aktiv=False` gesetztes PV-Modul stand damit auf der HA-Seite
            # mit voller Tagesernte und auf der eedc-Seite gar nicht — Drift
            # ≥ 2 kWh und ≥ 5 %, also eine Meldung samt „Tag reparieren".
            # Der Knopf löst sie nicht auf: der Lauf schreibt für diese
            # Komponente nichts, antwortet HTTP 200, die Meldung bleibt stehen.
            #
            # **Exakt der Befund, den der Zwilling `_check_leere_tage_trotz_
            # zaehler` seit N-57/#368 (v4.0.6) nicht mehr hat** — dort über
            # `erwartete_komponenten_keys`, ebenfalls tagesabhängig. Dass eine
            # von zwei baugleichen Funktionen den Filter trägt und die andere
            # nicht, ist die Klasse aus #236/#239: *ein Filter auf einer Schicht
            # reicht nicht, wenn zwei Pfade parallel laufen.*
            #
            # `ist_aktiv_an` ist die In-Memory-Zwillingsdefinition von
            # `utils.investition_filter.aktiv_am_tag` (dort im Docstring als
            # identisch festgehalten) — dieselbe Wahl wie beim Zwilling, aus
            # demselben Grund: die Investitionen sind bereits geladen.
            invs_by_id = {
                str(inv.id): inv for inv in alle_invs if inv.ist_aktiv_an(tz.datum)
            }
            try:
                ha_komp = await ctx.vergleich.tag(invs_by_id, tz.datum)   # B-0 (§8 Nr. 22 c), zugeordneter Sensor (L5)
            except Exception as e:
                logger.debug(
                    f"Drift-Check Anlage {anlage.id} {tz.datum}: "
                    f"HA-LTS-Read fehlgeschlagen: {type(e).__name__}: {e}"
                )
                continue
            ha_komp_je_tag[tz.datum] = ha_komp

            # #311 JanKgh: Nur PV-/BKW-Keys vergleichen, die der LTS-Read
            # tatsächlich liefern konnte. Fehlt ein Key im LTS-Read (Sensor
            # mit has_sum=0 / nicht in statistics_meta / Stunden-Lücke), ist
            # das „nicht gelesen", NICHT „= 0". Sonst meldet der Check Phantom-
            # Drift (-100 %) und bietet einen destruktiven „Tag reparieren"-Knopf
            # an, der die korrekten (Snapshot-)Werte mit 0 überschreiben würde.
            # Der Aggregator selbst fällt in genau diesem Fall auf den Snapshot-
            # Pfad zurück (energie_profil/aggregator.py) — der Drift-Check darf
            # die fehlende LTS-Lesbarkeit nicht als Abweichung interpretieren.
            tz_komp = komp_je_tag.get(tz.datum) or {}
            # C1: nur Schlüssel aus der Tageszeile — einen Schlüssel aus den gespeicherten Stundenwerten prüft ``stundenwerte.py``.
            vergleich_keys = {
                k for k, v in ha_komp.items()
                if isinstance(v, (int, float))
                and any(k.startswith(p) for p in PV_KOMPONENTEN_PREFIXE)
                and not ctx.weichen.aus_kanal(tz.datum, k)
            }
            if not vergleich_keys:
                continue  # LTS konnte keinen PV-Sensor lesen → kein Vergleich

            # Tagessumme NUR über die LTS-lesbaren Keys — auf beiden Seiten
            # identische Key-Basis (analog _summe_pv_bkw_kwh: nur positiv).
            eedc_kwh = sum(
                v for k in vergleich_keys
                if isinstance((v := tz_komp.get(k)), (int, float)) and v > 0
            )
            ha_kwh = sum(
                v for k in vergleich_keys
                if isinstance((v := ha_komp.get(k)), (int, float)) and v > 0
            )

            if eedc_kwh <= 0 and ha_kwh <= 0:
                continue  # Nichts zu vergleichen (z. B. Inbetriebnahme-Monat)

            delta = abs(eedc_kwh - ha_kwh)
            maxv = max(eedc_kwh, ha_kwh)
            rel = delta / maxv if maxv > 0 else 0.0

            if delta >= DRIFT_SCHWELLE_KWH and rel >= DRIFT_SCHWELLE_ANTEIL:
                drift_pro_tag.append((tz.datum, eedc_kwh, ha_kwh))

    @staticmethod
    def _drift_komponenten_achse(ctx: _DriftKontext) -> None:
        """Achse 2 (N-201): je Nicht-PV-Komponente ohne ``batterie_*``, beide Seiten > 0, dieselben Schwellen.

        Liest den aufgehobenen LTS-Read der ersten Achse (kein zweiter Read) und sammelt je Key in ``ctx.drift_komponente``.
        «Ein Sensor je Feld» C1: nur Schlüssel aus der Tageszeile (die Weiche des Schreibers, ``ctx.weichen``); bis dahin
        verglich die Achse auch Kanal-Schlüssel gegen HAs Kalendertag (N-815) — der zweite Rechenweg ist entfernt.
        """
        tz_list, komp_je_tag = ctx.tz_list, ctx.komp_je_tag
        ha_komp_je_tag, drift_komponente = ctx.ha_komp_je_tag, ctx.drift_komponente

        # ── N-201: dieselbe Prüfung für alles, was keine PV ist ──────────────
        #
        # Bis hierher vergleicht dieser Check **nur** die PV-/BKW-Tagessumme;
        # Wallbox, E-Auto, Wärmepumpe und Sonstiges liefen nie gegen HA. Das
        # war keine Aussage, sondern eine Lücke: Diese Werte tragen ROI, CO₂
        # und die Ersparnis-Rechnung, eine Drift dort ist genauso teuer.
        #
        # **Warum je Komponente und nicht als zweite Summe.** Eine Wallbox in
        # dieselbe Summe zu werfen versteckt beide: ein Plus bei der Wärmepumpe
        # gleicht ein Minus bei der Wallbox aus, und am Ende steht eine
        # unauffällige Null. Geräte sind keine gemeinsame Menge — die PV-Summe
        # ist eine, weil dort mehrere Strings *dasselbe* messen.
        #
        # **Drei Abgrenzungen, jede gegen einen bestehenden Turm:**
        # * ``batterie_*`` bleibt draußen — das Netto darf legitim ~0 sein und
        #   sein Vorzeichen hat mit ``_check_batterie_vorzeichen_historie``
        #   seinen eigenen Punkt.
        # * Beide Seiten müssen einen Wert **> 0** tragen. Ein Key, den HA
        #   liefert und die gespeicherte Zeile nicht, ist eine *Lücke* und
        #   gehört ``_check_leere_tage_trotz_zaehler`` (Kategorie
        #   TAGESWERTE_FEHLEN) — kein zweiter Turm über denselben Sachverhalt.
        # * Dieselben Schwellen wie oben (≥ 2 kWh UND ≥ 5 %). Eigene Zahlen je
        #   Gerätetyp wären erfunden, solange sie niemand gemessen hat.
        for tz in tz_list:
            ha_komp = ha_komp_je_tag.get(tz.datum)
            if not ha_komp:
                continue
            tz_komp = komp_je_tag.get(tz.datum) or {}
            for k, ha_v in ha_komp.items():
                if not isinstance(ha_v, (int, float)):
                    continue
                if any(k.startswith(p) for p in PV_KOMPONENTEN_PREFIXE):
                    continue  # oben als Summe geprüft
                if k.startswith("batterie_"):
                    continue
                # C1: ein Schlüssel aus den gespeicherten Stundenwerten wird hier nicht verglichen (``stundenwerte.py``);
                # die Tageszeile und ein Neu-Aufbau rechnen beide im Fenster ``[Vortag 23:00, 23:00)``.
                if ctx.weichen.aus_kanal(tz.datum, k):
                    continue
                eedc_v = tz_komp.get(k)
                if not isinstance(eedc_v, (int, float)):
                    continue
                if eedc_v <= 0 or ha_v <= 0:
                    continue  # Lücke, nicht Abweichung → TAGESWERTE_FEHLEN
                k_delta = abs(eedc_v - ha_v)
                k_max = max(eedc_v, ha_v)
                if k_delta >= DRIFT_SCHWELLE_KWH and (k_delta / k_max) >= DRIFT_SCHWELLE_ANTEIL:
                    drift_komponente.setdefault(k, []).append(
                        (tz.datum, float(eedc_v), float(ha_v))
                    )
