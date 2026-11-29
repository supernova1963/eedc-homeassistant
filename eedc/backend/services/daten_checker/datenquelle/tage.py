"""Daten-Checker — Tagesebene: leere Tage trotz zugeordnetem Zähler (Tages-Zusammenfassung ohne Wert).
"""
# Reiner Umzug aus `services/daten_checker/datenquelle.py` (18.09.2026, Vorlage 9 des Refactorings grosser
# Dateien): Methoden, Attribute und Helfer 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py`
# traegt `DatenquelleChecks` als Verbund dieser Mixins weiter; `DatenChecker` komponiert wie bisher.

import logging
from sqlalchemy import select
from backend.models.anlage import Anlage
from backend.core.berechnungen import PV_KOMPONENTEN_PREFIXE
from backend.services.daten_checker.kategorien import (
    CheckErgebnis,
    CheckKategorie,
    Aktion,
    CheckSeverity,
)
from backend.core.zahlenformat import fmt_zahl
from backend.services.daten_checker.ziele import ziel_datenquelle

logger = logging.getLogger(__name__)


class TageChecks:
    """Prüfung der Tagesebene: leere Tage trotz zugeordnetem Zähler."""

    async def _check_leere_tage_trotz_zaehler(
        self, anlage: Anlage,
    ) -> list[CheckErgebnis]:
        """Nachlauf v4.0.3: „Zähler zugeordnet, Tageswerte fehlen".

        Nach dem v4.0.3-Fix (Zuordnung der Datenquellen-Fläche landet wieder im
        ``sensor_mapping``) ist die Zuordnung heil — die **Historie** bleibt
        leer, denn für die Tage davor hat nie ein Aggregator-Lauf stattgefunden.
        Der Daten-Checker meldete dafür „Zähler-Abdeckung: OK": technisch
        richtig (der Zähler IST zugeordnet), für den Anwender irreführend. Drei
        Melder sind genau hier hängengeblieben, und die Energieprofil-Daten
        stehen in keiner Exportdatei — nach einem Restore können sie
        ausschließlich aus HA-LTS kommen.

        **Erkennung per Daten-Signal** (Muster von
        ``_check_batterie_vorzeichen_historie``): ein frischer HA-LTS-Read gegen
        die gespeicherte ``TagesZusammenfassung``. Gemeldet wird ein Tag, wenn
        HA für einen zugeordneten Zähler einen nennenswerten Tageswert liefert
        und die gespeicherte Zeile für denselben Key leer oder 0 ist.

        Leitplanken:

        - **#311:** fehlende LTS-Lesbarkeit ist „nicht gelesen", nie „= 0".
          Verglichen wird ausschließlich über Keys, die der LTS-Read wirklich
          geliefert hat — sonst meldete der Check Phantom-Lücken und böte einen
          Knopf an, der korrekte Snapshot-Werte mit 0 überschreibt.
        - **Kein Dauer-Nörgeln** (``feedback_daten_checker_kein_akzeptiert``):
          gemeldet wird nur, solange HA-LTS den Wert überhaupt hergibt. Reicht
          die Lücke weiter zurück als die HA-Historie, ist sie kein Befund,
          sondern eine Tatsache — und die Meldung sagt genau das.
        - **Kein zweiter Turm:** PV/BKW auf einer **vorhandenen** Tageszeile
          gehört ``_check_datenquelle_drift`` (dort „PV 0,0 → HA 30,0 kWh" mit
          demselben Reparatur-Knopf). Hier zählen solche Keys nur, wenn die
          Tageszeile ganz fehlt — dann ist der Drift-Check blind.
        - **Speicher-Keys bleiben außen vor:** ``batterie_*`` ist ein Netto und
          darf legitim ~0 sein; das Vorzeichen-/Historien-Thema hat mit
          ``_check_batterie_vorzeichen_historie`` seinen eigenen Punkt.
        - **Reichweite benennen:** die Tagesreparatur heilt Tag und Stunden,
          **nicht** die Monatswerte — dafür der Statistik-Import.

        Aktion: ``reaggregate_range`` über das jüngste
        ``REAGGREGATE_RANGE_MAX_DAYS``-Fenster plus Einzeltag-Knöpfe —
        user-getriggert, nie als Start-Migration
        (``feedback_migration_startup_kein_http``,
        ``feedback_kein_grosser_heiler_knopf``).

        Nur HA-LTS-Modus: im Standalone-Betrieb fehlt die unabhängige Referenz.
        """
        from datetime import date, timedelta as _td
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.services.daten_checker.datenquelle.ha_vergleich import lade_ha_vergleich
        from backend.services.snapshot.komponenten_beitraege import (
            erwartete_komponenten_keys, komponenten_key_label,
        )
        from backend.services.energie_profil.kanal_stunden import gruppen_der_schluessel, komponenten_der_tage
        from backend.models.investition import Investition as _Inv

        kat = CheckKategorie.TAGESWERTE_FEHLEN.value

        ha_svc = get_ha_statistics_service()
        if not ha_svc.is_available:
            return []  # Standalone: keine unabhängige Referenz

        sensor_mapping = anlage.sensor_mapping or {}

        inv_result = await self.db.execute(
            select(_Inv).where(_Inv.anlage_id == anlage.id)
        )
        invs_by_id = {str(inv.id): inv for inv in inv_result.scalars().all()}

        bis = date.today() - _td(days=1)  # heute ist unvollständig
        von = bis - _td(days=89)
        if anlage.installationsdatum:
            # Vor der Inbetriebnahme hat eedc keinen Anspruch auf Tageswerte —
            # die Basiszähler existierten in HA womöglich lange vorher
            # (feedback_anschaffungsdatum_grenze).
            von = max(von, anlage.installationsdatum)
        if von > bis:
            return []

        # HA-Bauform S5 (E-S5-2, Bauplan §5): die gespeicherte Seite über die Lesestelle — jede Tageszeile, an einem
        # Kanal-Tag der Bilanz mit PV/BKW, Netz und Speicher aus dem HA-Spiegel bzw. den eigenen Zählerständen (wie
        # Cockpit → Tag); ein Kanal-Tag ohne Tageszeile steht mit seinen Kanal-Schlüsseln drin. Ein «leerer Tag» mit
        # Kanal-Deckung ist damit kein Befund (Cockpit → Tag zeigt ihn); Wärmepumpe, Wallbox und Sonstiges ohne Kanal
        # bleiben die der Tageszeile. Geladen wird unten, nach den versprochenen Schlüsseln.

        def _erwartet_am_tag(tag: date, leer: frozenset) -> set[str]:
            """Welche Keys verspricht die Zuordnung für GENAU diesen Tag?

            Dieselbe Normalisierung, die auch der Aggregator benutzt — keine
            zweite Feld-Liste daneben. **Pro Tag**, weil `aggregate_day` seine
            Investitionen per `aktiv_am_tag(datum)` lädt: für eine an diesem
            Tag noch nicht angeschaffte, bereits stillgelegte oder auf
            `aktiv=False` gesetzte Komponente schreibt der Lauf nichts. Bis
            v4.0.6 stand die Menge einmal für alle 90 Tage — der Check meldete
            solche Tage als Lücke und bot „Tag reparieren" an, der Lauf
            antwortete HTTP 200 und schrieb nichts, die Meldung blieb stehen
            (N-57, dietmar1968, Forum simon42 #89667/83).

            Speicher-Netto (`batterie_*`) bleibt draußen: darf legitim ~0 sein
            und hat mit `_check_batterie_vorzeichen_historie` seinen eigenen
            Punkt.
            """
            # K1 «Keine» (2i): die Zuordnung des Tags — vor der Grenze verspricht das Feld (gegen nichts verglichen, es
            # hat keinen Sensor), danach zählt es 0 nach Regel und verspricht nichts Gemessenes (``ohne_regel_null``).
            return {
                k for k in erwartete_komponenten_keys(ohne_regel_null(mapping_am_tag(sensor_mapping, g_keine, tag)),
                                                      invs_by_id, tag, leer=leer)      # N10: am Tag leere Felder
                if not k.startswith("batterie_")
            }

        from backend.services.kanal.bilanz_adapter import geloeschte_eauto_felder
        from backend.services.snapshot.feld_bis_grenze import grenzen, mapping_am_tag, ohne_regel_null

        g_keine = await grenzen(self.db, anlage.id)
        tage = [bis - _td(days=i) for i in range((bis - von).days + 1)]
        erwartet_je_tag = {d: _erwartet_am_tag(d, await geloeschte_eauto_felder(self.db, anlage.id, d)) for d in tage}
        # Die Lesestelle (s. o.) mit Lade-Hinweis (E-S5-3 Nachzug M-1): die Regel liest genau die versprochenen Schlüssel —
        # die Gruppen dieser Schlüssel (`gruppen_der_schluessel`); an einem Kanal-Tag trägt die Tageszeile sie seit S5b
        # nicht mehr, ohne die Gruppe wäre ein Kanal-Tag eine Phantom-Lücke.
        komp_je_tag = await komponenten_der_tage(
            self.db, anlage.id, von, bis, gruppen=gruppen_der_schluessel(set().union(*erwartet_je_tag.values())))
        # «Ein Sensor je Feld» C1: ein Schlüssel, der an einem Tag aus den gespeicherten Stundenwerten kommt (die Weiche des
        # Schreibers), wird hier nicht geprüft — ein Neu-Aufbau schriebe ihn nicht; dort fragt ``stundenwerte.py``.
        from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage

        weichen = await weichen_der_tage(self.db, anlage.id, von, bis)

        # Vorfilter aus der DB — teuer ist nur der LTS-Read. Eine gesunde
        # Anlage kommt so ganz ohne HA-Abfrage aus.
        kandidaten: list[tuple[date, set[str]]] = []
        etwas_versprochen = False
        for d in tage:
            erwartete_keys = erwartet_je_tag[d]
            if not erwartete_keys:
                # An diesem Tag war keine zugeordnete Komponente aktiv → nichts
                # versprochen, also auch keine Lücke.
                continue
            etwas_versprochen = True
            if d not in komp_je_tag:
                # Zeile fehlt ganz → auch PV zählt, der Drift-Check sieht sie nicht.
                pruef_keys = set(erwartete_keys)
                gespeichert: dict = {}
            else:
                # Vorhandene Zeile: PV/BKW gehört dem Drift-Check.
                pruef_keys = {
                    k for k in erwartete_keys
                    if not any(k.startswith(p) for p in PV_KOMPONENTEN_PREFIXE)
                }
                gespeichert = komp_je_tag[d] or {}
            leer = {
                k for k in pruef_keys
                if (not isinstance(gespeichert.get(k), (int, float)) or gespeichert.get(k) <= 0)
                and not weichen.aus_kanal(d, k)
            }
            if leer:
                kandidaten.append((d, leer))

        if not etwas_versprochen:
            # Kein kWh-Zähler zugeordnet — oder keine zugeordnete Komponente war
            # im Fenster überhaupt aktiv. Beides verspricht nichts, also gibt es
            # auch nichts zu bestätigen.
            return []

        def _ok(meldung: str, details: str) -> list[CheckErgebnis]:
            # E5 V3 (Teil B Nr 33 + 34): EINE OK-Zeile der Kategorie, zwei Wortlaute (alle Tage tragen Werte · die Lücken
            # hat auch HA nicht).
            return [CheckErgebnis(kategorie=kat, schwere=CheckSeverity.OK.value, code="tageswerte_ok",
                                  meldung=meldung, details=details)]

        if not kandidaten:
            return _ok(
                "Alle Tage mit zugeordnetem Zähler tragen Werte (letzte 90 Tage)",
                "Für jeden zugeordneten kWh-Zähler steht in der gespeicherten "
                "Tages-Zusammenfassung ein Wert. Tage, an denen die Zuordnung "
                "zwar steht, aber nie aggregiert wurde, würden hier mit einem "
                "Reparatur-Knopf erscheinen.",
            )

        # LTS-Reads deckeln — ohne stilles Abschneiden (die Meldung nennt den Rest).
        MAX_LTS_READS = 45
        gepruefte = kandidaten[:MAX_LTS_READS]
        ungeprueft = len(kandidaten) - len(gepruefte)

        # (datum, {key: ha_kwh})
        befunde: list[tuple[date, dict[str, float]]] = []
        SCHWELLE_KWH = 1.0
        # Fix 4.3.3 (F1): an einem Kanal-Tag liest der Vergleich HA aus der Quelle, aus der der Tageswert entstand.
        vergleich = None   # geladen beim ersten Lesezugriff, Kanal-Gruppen über die geprüften Tage
        for datum_, leere_keys in gepruefte:
            try:
                # N-619: am Tag aktive Investitionen — dieselbe Menge wie
                # `aggregate_day` (`aktiv_am_tag`) und wie `_erwartet_am_tag`
                # oben. Mit allen las der Check Sensoren von Geräten, die es am
                # Tag noch nicht gab, und verlor dafür den Wert eines Geräts,
                # das der Lauf schreibt (Balkonkraftwerk vor der Anschaffung
                # seiner Modul-Kinder: „Balkon" fehlte in der Liste).
                vergleich = vergleich or await lade_ha_vergleich(
                    self.db, anlage, min(d for d, _ in gepruefte), max(d for d, _ in gepruefte))
                ha_komp = await vergleich.tag(
                    {k: v for k, v in invs_by_id.items() if v.ist_aktiv_an(datum_)},
                    datum_,   # B-0 (§8 Nr. 22 c), zugeordneter Sensor (L5)
                )
            except Exception as e:
                logger.debug(
                    f"Leere-Tage-Check Anlage {anlage.id} {datum_}: "
                    f"HA-LTS-Read fehlgeschlagen: {type(e).__name__}: {e}"
                )
                continue
            # #311: nur Keys, die der LTS-Read WIRKLICH geliefert hat.
            fehlend = {
                k: v for k in leere_keys
                if isinstance((v := ha_komp.get(k)), (int, float)) and v >= SCHWELLE_KWH
            }
            if fehlend:
                befunde.append((datum_, fehlend))

        if not befunde:
            return _ok(
                "Keine reparierbaren Tages-Lücken gefunden (letzte 90 Tage)",
                f"{len(kandidaten)} Tag(e) tragen für einen zugeordneten Zähler "
                f"keinen Wert — die HA-Langzeitstatistik liefert für diese Tage "
                f"aber ebenfalls nichts. eedc reicht nur so weit zurück wie HA "
                f"selbst; solche Lücken sind keine Fehlfunktion, sondern lassen "
                f"sich nicht mehr füllen.",
            )

        befunde.sort(key=lambda x: x[0])
        aeltester, neuester = befunde[0][0], befunde[-1][0]

        # Kann die Reparatur überhaupt etwas holen? `aggregate_day` steigt ohne
        # Leistungs-Zuordnung (`basis.live` / `inv.live`) und ohne MQTT-Energie
        # sofort aus (`energie_profil/aggregator.py:143-168`) — dann liefert der
        # Bereichs-Lauf `erfolgreich: 0, keine_daten: n` bei HTTP 200. Am
        # 2026-07-30 E2E gemessen. Ein Knopf, der garantiert nichts holen kann,
        # ist schlimmer als keiner (der Anwender sucht den Fehler bei sich),
        # deshalb wird er hier gar nicht angeboten und die Meldung sagt, was
        # fehlt. Dieselbe Bedingung wie im Aggregator, nicht eine zweite —
        # seit v4.0.10 auch buchstäblich: `ermittle_aggregations_quelle` ist der
        # geteilte Ort, vorher stand hier eine wortgleiche Kopie.
        from backend.services.energie_profil.aggregations_quelle import (
            ermittle_aggregations_quelle,
        )
        reparatur_moeglich = (
            await ermittle_aggregations_quelle(self.db, anlage, aeltester)
        ).vorhanden

        # C2 («Ein Sensor je Feld»): der Knopf bekommt die Tagesliste des Befunds (höchstens 31 je Lauf, die jüngsten), ohne
        # die Tage, die eedc wegen behaltener Werte nicht neu bildet; ältere Tage nennt die Zeile nach dem Lauf.
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, gehaltene_tage, liste_text, tagesliste

        liste, rest_aelter, n_gehalten = await tagesliste(self.db, anlage, [dt for dt, _ in befunde])
        gehalten = await gehaltene_tage(self.db, anlage, [dt for dt, _ in befunde])

        def _key_label(key: str) -> str:
            # Geteilt mit der Reparatur-Rückmeldung (N-58) — dieselbe Komponente
            # darf nicht in zwei Sichten verschieden heißen.
            _praefix, _, inv_id = key.rpartition("_")
            return komponenten_key_label(key, invs_by_id.get(inv_id))

        betroffene_keys = sorted({k for _dt, f in befunde for k in f})
        keys_text = ", ".join(_key_label(k) for k in betroffene_keys)

        ergebnisse: list[CheckErgebnis] = []

        summen_details = (
            f"{len(befunde)} Tag(e) zwischen {aeltester.isoformat()} und "
            f"{neuester.isoformat()} tragen keinen Wert für: {keys_text}. Die "
            f"HA-Langzeitstatistik hat für dieselben Tage Werte — die Zuordnung "
            f"stand damals nur noch nicht, deshalb hat nie ein Lauf sie "
            f"aufgeschrieben."
        )
        if reparatur_moeglich:
            summen_details += " " + liste_text(liste, rest_aelter, n_gehalten)
        else:
            summen_details += (
                " Nachrechnen ist hier allerdings NICHT möglich: der Tages-Lauf "
                "braucht zusätzlich eine Leistungs-Zuordnung (W), und dieser "
                "Anlage ist keine zugeordnet. Der Zählerstand allein genügt ihm "
                "nicht. Deshalb steht hier kein Reparatur-Knopf — er würde "
                "durchlaufen und nichts schreiben —, sondern „Sensor zuordnen“: "
                "zuerst in den Datenquellen einen Leistungssensor zuordnen (z. B. „Netz-"
                "Leistung“), danach erscheint die Reparatur hier."
            )
        if ungeprueft > 0:
            summen_details += (
                f" Weitere {ungeprueft} Tag(e) wurden noch nicht gegen HA geprüft "
                f"(max. {MAX_LTS_READS} Abfragen pro Durchlauf) — nach dem Lauf "
                f"erneut prüfen."
            )
        summen_details += (
            " Reichweite: die Tagesreparatur heilt Tages- und Stundenwerte, "
            "NICHT die Monatswerte. Für abgeschlossene Monate anschließend "
            "im Statistik-Import „Vorschau laden“ — "
            "bereits belegte Monate stehen dort unter „Konflikte“ und sind zum "
            "Überschreiben vorausgewählt, also vor dem Import einmal durchsehen."
        )

        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value,
            meldung=(
                f"{len(befunde)} Tag(e) ohne Werte trotz zugeordnetem Zähler "
                f"({aeltester.isoformat()} … {neuester.isoformat()})"
            ),
            details=summen_details,
            action=aktion_tage(liste) if reparatur_moeglich else None,
            # E5 (E4 ⚑1, Master-Entscheid): ohne Reparaturweg springt der Befund auf das fehlende Feld (Leistung am Netz).
            ziel=ziel_datenquelle(feld="netzbezug_w") if not reparatur_moeglich else None,
            code="tageswerte_fehlen_tage",
            werte={"tage": len(befunde), "von": aeltester.isoformat(), "bis": neuester.isoformat(),
                   "komponenten": betroffene_keys, "reparatur_moeglich": reparatur_moeglich,
                   "liste": [d.isoformat() for d in liste], "aelter_ausserhalb": rest_aelter,
                   "ungeprueft": ungeprueft},
        ))

        if not reparatur_moeglich:
            # Ohne Reparatur-Pfad keine Einzeltag-Zeilen: 15 Knöpfe, die alle
            # nichts holen können, sind fünfzehnmal derselbe falsche Eindruck.
            return ergebnisse

        MAX_EINZEL = 15
        weitere = max(0, len(befunde) - MAX_EINZEL)  # E5 V2: statt Restzeile `weitere` an der Gruppenzeile
        for datum_, fehlend in [b for b in sorted(befunde, key=lambda x: x[0], reverse=True)
                                if b[0] not in gehalten][:MAX_EINZEL]:
            teile = ", ".join(
                f"{_key_label(k)} {fmt_zahl(v, 1)} kWh" for k, v in sorted(fehlend.items())
            )
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING.value,
                meldung=f"{datum_.isoformat()}: keine Tageswerte, HA hat {teile}",
                details=(
                    "Einzelnen Tag aus HA-Statistics nachaggregieren — schreibt "
                    "Tages- und Stundenwerte, nicht die Monatswerte."
                ),
                action=Aktion("reaggregate_day", {"datum": datum_.isoformat()}),
                code="tageswerte_fehlen_tag",
                werte={"datum": datum_.isoformat(), "ha_kwh": dict(sorted(fehlend.items())),
                       **({"weitere": weitere} if weitere else {})},
            ))
        return ergebnisse
