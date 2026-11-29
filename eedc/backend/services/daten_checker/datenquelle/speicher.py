"""Daten-Checker — Speicher: Vorzeichen-Historie der Batterie-Zähler und SoC-Ablage bei mehreren Speichern (#389).
"""
# Reiner Umzug aus `services/daten_checker/datenquelle.py` (18.09.2026, Vorlage 9 des Refactorings grosser
# Dateien): Methoden, Attribute und Helfer 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py`
# traegt `DatenquelleChecks` als Verbund dieser Mixins weiter; `DatenChecker` komponiert wie bisher.

import logging
from sqlalchemy import select
from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import (
    Aktion,
    CheckErgebnis,
    CheckKategorie,
    CheckSeverity,
)

logger = logging.getLogger(__name__)

def _heute():
    """Der Stichtag des Netzladung-Befunds (eigene Funktion, damit eine Probe die Uhr stellen kann)."""
    from datetime import date

    return date.today()


class SpeicherChecks:
    """Prüfungen zum Speicher: Vorzeichen-Historie und SoC-Ablage."""

    async def _check_batterie_vorzeichen_historie(
        self, anlage: Anlage,
    ) -> list[CheckErgebnis]:
        """v3.45.9: Erkennt Alt-Tage mit vertauschtem Batterie-Vorzeichen.

        Vor dem Vorzeichen-Fix (v3.45.7/8, SoT ``batterie_kw_spalte``:
        **ENTLADUNG positiv**) schrieb der Aggregator das Batterie-Netto in
        umgekehrter Richtung. Bestehende Tage tragen den Fehler bis zur
        Neu-Aggregation weiter — die Live-Ansicht ist NICHT betroffen (eigener
        Pfad), nur die gespeicherte Tages-/Energieprofil-Historie.

        Erkennung per **Daten-Signal** (kein Zeitstempel-Heuristik): das
        gespeicherte Tages-Netto (``summe_batterie_netto_kwh`` über
        ``TagesZusammenfassung.komponenten_kwh``) wird gegen einen **frischen**
        HA-LTS-Read mit aktueller Konvention verglichen. Zeigen beide Seiten
        bei beidseitig nennenswertem Betrag in **entgegengesetzte** Richtung,
        ist der Tag mit alter Logik aggregiert. Reine Betrags-Drift (Achse-2,
        gleiche Richtung) wird hier bewusst NICHT geflaggt — das ist ein
        getrenntes, diagnose-only Thema.

        Aktion: manueller Re-Aggregations-Trigger — ein Summen-Eintrag mit
        Bereichs-Knopf (Bulk, max. ``REAGGREGATE_RANGE_MAX_DAYS`` Tage/Lauf)
        plus Einzeltag-Knöpfe (bestehender ``reaggregate_day``-Pfad). NIE als
        Start-Migration (Memory ``feedback_migration_startup_kein_http`` — der
        v3.45.7-Migrations-Versuch hat das Add-on in eine Neustart-Schleife
        gebracht): Pull statt Push, user-getriggert, nicht beim Boot.

        Nur HA-LTS-Modus — im Standalone-Betrieb fehlt die unabhängige
        Referenz für den Vorzeichen-Vergleich (analog ``_check_datenquelle_drift``).
        """
        from datetime import date, timedelta as _td
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.services.daten_checker.datenquelle.ha_vergleich import lade_ha_vergleich
        from backend.core.berechnungen import summe_batterie_netto_kwh
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.models.investition import Investition as _Inv

        kat = CheckKategorie.BATTERIE_VORZEICHEN_HISTORIE.value

        ha_svc = get_ha_statistics_service()
        if not ha_svc.is_available:
            return []  # Standalone: keine unabhängige Referenz für den Vergleich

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
            return []
        # HA-Bauform S5 (E-S5-2, Bauplan §5): das gespeicherte Netto über die Lesestelle — an einem Kanal-Tag der Bilanz
        # das Speicher-Netto des HA-Spiegels bzw. der eigenen Zählerstände (wie Cockpit → Tag; gegen HA kein Befund),
        # an jedem Bestandstag die Tageszeile. Lade-Hinweis (E-S5-3 Nachzug M-1): die Regel liest nur ``batterie_*`` —
        # die Bilanz, keine Geräte-Gruppe.
        from backend.services.energie_profil.kanal_stunden import GRUPPE_BILANZ, komponenten_der_tage

        komp_je_tag = await komponenten_der_tage(self.db, anlage.id, von, bis, gruppen=(GRUPPE_BILANZ,))
        # «Ein Sensor je Feld» C1: an einem Tag, an dem das Speicher-Netto aus den gespeicherten Stundenwerten kommt (die
        # Weiche des Schreibers), prüft ``stundenwerte.py`` «gespeichert = Home Assistant?» — hier nur Tage der Tageszeile.
        from backend.services.energie_profil.mengen_weiche_bereich import weichen_der_tage

        weichen = await weichen_der_tage(self.db, anlage.id, von, bis)

        inv_result = await self.db.execute(
            select(_Inv).where(_Inv.anlage_id == anlage.id)
        )
        alle_invs = list(inv_result.scalars().all())

        # Beidseitige Mindest-Magnitude: Balance-/Rauschtage (Netto ~0 kWh)
        # raus, sonst kippt das Vorzeichen zufällig → Fehlalarm. 1 kWh ist
        # konservativ (ein realer Speicher lädt/entlädt deutlich mehr/Tag).
        SCHWELLE_KWH = 1.0
        vergleich = None   # L5: HA aus dem zugeordneten Sensor — geladen beim ersten Lesezugriff
        hat_batterie = False
        konflikt_tage: list[date] = []
        for tz in tz_list:
            if weichen.bilanz_aus_kanal(tz.datum):
                continue
            stored_netto = summe_batterie_netto_kwh(komp_je_tag.get(tz.datum) or {})
            if abs(stored_netto) < SCHWELLE_KWH:
                continue  # kein nennenswertes gespeichertes Batterie-Netto
            hat_batterie = True
            # N-313 — **die Aktiv-Grenze gehört PRO TAG gezogen**, wortgleich
            # zum Drift-Check darüber (N-64). `invs_by_id` entscheidet, welche
            # Sensoren `get_komponenten_tageskwh_lts` überhaupt liest; die
            # Gegenseite (`energie_profil.aggregator.aggregate_day`) lädt ihre
            # Investitionen mit `aktiv_am_tag(datum)`. Ohne den Filter steht ein
            # an diesem Tag stillgelegter, noch nicht angeschaffter oder auf
            # `aktiv=False` gesetzter Speicher nur auf der HA-Seite — und wenn
            # sein Beitrag das Netto-Vorzeichen kippt, meldet eedc einen
            # „vertauschten" Tag samt Reparatur-Knopf, den die Neu-Aggregation
            # nicht auflösen kann: sie schreibt für dieses Gerät nichts, die
            # Meldung bleibt stehen. Genau die P-6-Falle aus N-57/#368.
            #
            # ⚠ Das braucht einen **zweiten, aktiven** Speicher: bei nur einem
            # ist `stored_netto` unter der Schwelle und die Schleife bricht
            # oben ab, bevor überhaupt gelesen wird.
            invs_by_id = {
                str(inv.id): inv for inv in alle_invs if inv.ist_aktiv_an(tz.datum)
            }
            try:
                vergleich = vergleich or await lade_ha_vergleich(self.db, anlage, von, bis)
                ha_komp = await vergleich.tag(invs_by_id, tz.datum)   # B-0 (§8 Nr. 22 c), zugeordneter Sensor (L5)
            except Exception as e:
                logger.debug(
                    f"Vorzeichen-Check Anlage {anlage.id} {tz.datum}: "
                    f"HA-LTS-Read fehlgeschlagen: {type(e).__name__}: {e}"
                )
                continue
            ha_netto = summe_batterie_netto_kwh(ha_komp)
            if abs(ha_netto) < SCHWELLE_KWH:
                continue  # HA lieferte kein nennenswertes Netto → kein Vergleich
            # Vorzeichen-Konflikt: gespeichert und frisch zeigen in andere Richtung.
            if (stored_netto > 0) != (ha_netto > 0):
                konflikt_tage.append(tz.datum)

        if not konflikt_tage:
            if not hat_batterie:
                return []  # Keine Batterie-Aktivität → Kategorie nicht zeigen
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="batterie_vorzeichen_ok",
                meldung="Batterie-Vorzeichen in der Historie konsistent (letzte 90 Tage)",
                details=(
                    "Gespeichertes Batterie-Tagesnetto und frischer HA-Statistics-"
                    "Read zeigen in dieselbe Richtung (ENTLADUNG positiv). Tage, die "
                    "vor dem Vorzeichen-Fix (v3.45.7) aggregiert wurden, würden hier "
                    "mit umgekehrtem Vorzeichen erscheinen."
                ),
            )]

        konflikt_tage.sort()
        aeltester, neuester = konflikt_tage[0], konflikt_tage[-1]
        # C2 («Ein Sensor je Feld»): der Knopf bekommt die Tagesliste (höchstens 31 je Lauf, die jüngsten), ohne die Tage, die
        # eedc wegen behaltener Werte nicht neu bildet.
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, gehaltene_tage, liste_text, tagesliste

        liste, rest_aelter, n_gehalten = await tagesliste(self.db, anlage, konflikt_tage)
        gehalten = await gehaltene_tage(self.db, anlage, konflikt_tage)
        ergebnisse: list[CheckErgebnis] = [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value,
            meldung=(
                f"{len(konflikt_tage)} Tag(e) mit vertauschtem Batterie-Vorzeichen "
                f"({aeltester.isoformat()} … {neuester.isoformat()})"
            ),
            details=(
                f"{len(konflikt_tage)} Tag(e) zwischen {aeltester.isoformat()} und "
                f"{neuester.isoformat()} wurden vor dem Vorzeichen-Fix (v3.45.7) "
                f"aggregiert und tragen das Batterie-Netto in vertauschter Richtung "
                f"(Laden/Entladen verdreht). Die Live-Ansicht ist NICHT betroffen — "
                f"nur die gespeicherte Historie. " + liste_text(liste, rest_aelter, n_gehalten)
            ),
            action=aktion_tage(liste),
            code="batterie_vorzeichen_tage",
            werte={"tage": len(konflikt_tage), "von": aeltester.isoformat(), "bis": neuester.isoformat(),
                   "liste": [d.isoformat() for d in liste], "aelter_ausserhalb": rest_aelter},
        )]

        # 2) Einzeltag-Einträge (bestehender reaggregate_day-Pfad) — bis 15 Tage,
        #    neueste zuerst (Datums-Listen Default absteigend, Regel 0a); keine über gehaltene Tage.
        MAX_EINZEL = 15
        einzeln = [d for d in sorted(konflikt_tage, reverse=True) if d not in gehalten]
        weitere = max(0, len(einzeln) - MAX_EINZEL)  # E5 V2: statt Restzeile `weitere` an der Gruppenzeile
        for d in einzeln[:MAX_EINZEL]:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING.value,
                meldung=f"{d.isoformat()}: Batterie-Vorzeichen vertauscht",
                details=(
                    "Einzelnen Tag neu aus HA-Statistics aggregieren — schreibt das "
                    "Batterie-Netto in der korrigierten Richtung (ENTLADUNG positiv)."
                ),
                action=Aktion("reaggregate_day", {"datum": d.isoformat()}),
                code="batterie_vorzeichen_tag",
                werte={"datum": d.isoformat(), **({"weitere": weitere} if weitere else {})},
            ))
        return ergebnisse

    #: Teil 2u (Regel 3, Gernot 26.11.2026): ab dieser Menge an einem Tag gilt er als Tag mit Netzladung (Σ je Stunde
    #: Ladung + Einspeisung − PV, `TagesBilanz.netzladung_mindestens_kwh`) …
    NETZLADUNG_TAG_SCHWELLE_KWH = 1.0
    #: … und ab so vielen solchen Tagen im Fenster steht der Befund (gemessen an den Kopien ohne echte Netzladung).
    NETZLADUNG_TAGE_MINDESTENS = 3
    #: das Fenster: die letzten Tage mit Regelmarke.
    NETZLADUNG_FENSTER_TAGE = 60

    async def _check_speicher_netzladung_ohne_zaehler(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Teil 2u (Regel 3): **der Speicher lädt aus dem Netz, ein Netzlade-Zähler ist nicht zugeordnet.**

        Ohne Netzlade-Zähler kennt eedc die Herkunft der Entladung nicht und schätzt nichts: Gesamtverbrauch und
        Autarkie stehen wie in Home Assistant (Autarkie bei 0 gekappt), der Eigenverbrauch zählt die Entladung ganz.
        Erkennung: an mindestens ``NETZLADUNG_TAGE_MINDESTENS`` der letzten ``NETZLADUNG_FENSTER_TAGE`` Tage lud der
        Speicher in Stunden, deren PV die Ladung nicht deckte, zusammen mindestens ``NETZLADUNG_TAG_SCHWELLE_KWH``
        (``TagesBilanz.netzladung_mindestens_kwh`` aus den Stundenzeilen — eine Untergrenze). Nur, wenn **kein** Speicher der Anlage einen
        Netzlade-Zähler trägt (sonst rechnet eedc mit ihm). Sprung: die Zuordnung des Felds «Netzladung» am Speicher."""
        from datetime import date, timedelta

        from collections import defaultdict

        from backend.core.berechnungen.tagesbilanz import bilanz_aus_stundenrows
        from backend.services.daten_checker.ziele import ziel_datenquelle
        from backend.services.energie_profil.kanal_stunden import UEBERSCHUSS_FELDER, stunden_der_tage
        from backend.services.snapshot.keys import extract_quellen_energy, feld_hat_zaehler
        from backend.services.snapshot.reader import mqtt_zaehler_keys
        from backend.core.zahlenformat import fmt_zahl

        heute = _heute()
        speicher = [i for i in (getattr(anlage, "investitionen", None) or [])
                    if i.typ == "speicher" and i.aktiv and i.ist_aktiv_an(heute)]
        if not speicher:
            return []
        inv_map = (anlage.sensor_mapping if isinstance(anlage.sensor_mapping, dict) else {}).get("investitionen") or {}
        quellen, mqtt_keys = extract_quellen_energy(anlage), await mqtt_zaehler_keys(self.db, anlage.id)
        if any(feld_hat_zaehler(((inv_map.get(str(i.id)) or {}).get("felder") or {}).get("ladung_netz_kwh"),
                                f"inv:{i.id}:ladung_netz_kwh", quellen, mqtt_keys) for i in speicher):
            return []
        # Die Stunden der Tage über die Lesestelle der Stundenleser (an einem Kanal-Tag die Mischzeilen) — die Untergrenze
        # ist stundengepaart wie Überschuss und Defizit.
        zeilen_je_tag: dict = defaultdict(list)
        for z in await stunden_der_tage(self.db, anlage.id, heute - timedelta(days=self.NETZLADUNG_FENSTER_TAGE),
                                        heute - timedelta(days=1), felder=UEBERSCHUSS_FELDER):
            zeilen_je_tag[z.datum].append(z)
        tage = sorted((d, k) for d, k in ((d, bilanz_aus_stundenrows(z).netzladung_mindestens_kwh)
                                          for d, z in zeilen_je_tag.items())
                      if (k or 0.0) >= self.NETZLADUNG_TAG_SCHWELLE_KWH)
        if len(tage) < self.NETZLADUNG_TAGE_MINDESTENS:
            return []
        ziel = speicher[0]
        liste = "; ".join(f"{d.isoformat()}: mindestens {fmt_zahl(k, 1)} kWh" for d, k in tage[-5:])
        return [CheckErgebnis(
            kategorie=CheckKategorie.SPEICHER_NETZLADUNG.value,
            schwere=CheckSeverity.INFO, code="speicher_netzladung_ohne_zaehler",
            meldung="Der Speicher lädt aus dem Netz, ein Netzlade-Zähler ist nicht zugeordnet",
            details=(
                f"An {len(tage)} der letzten {self.NETZLADUNG_FENSTER_TAGE} Tage hat der Speicher mehr geladen, als die "
                f"PV in derselben Stunde übrig hatte (jüngste: {liste}). Ohne Netzlade-Zähler kennt eedc die Herkunft "
                "der Entladung nicht: der Eigenverbrauch zählt die ganze Entladung, die Autarkie fällt dort wie in Home "
                "Assistant nicht unter 0 %. Ordne in den Datenquellen am Speicher den Zähler "
                "„Netzladung“ zu — dann ist Netzstrom aus dem Speicher kein Eigenverbrauch und kein Beitrag zur "
                "Autarkie, und eedc weist ihn als „Netzstrom über den Speicher“ aus."
            ),
            ziel=ziel_datenquelle(geraet=ziel.id, feld="ladung_netz_kwh"),
            investition_id=ziel.id,
        )]

    async def _check_soc_nur_ein_speicher(self, anlage: Anlage) -> list[CheckErgebnis]:
        """N-239: Mehrspeicher-Anlage, deren Historie nur EINEN Ladestand kennt.

        Bis 2026-08-12 nahm ``_get_soc_history`` den **ersten** gemappten
        SoC-Sensor mit Daten und brach ab. ``TagesEnergieProfil.soc_prozent``
        trug damit den Ladestand *eines* Geräts — welches, entschied die
        Reihenfolge im Sensor-Mapping —, während Vollzyklen, SoC-Hübe, die
        Potential-Heatmap und die Sizing-Kalibrierung ihn als anlagenweit lasen.

        **Die Erkennung braucht weder HA-Read noch Heuristik.** Die Spalte
        ``soc_je_speicher`` existiert erst seit dem Fix; ihr Fehlen auf einer
        Stunde mit Ladestand IST die Signatur eines vor dem Fix aggregierten
        Tages. Zusammen mit „≥ 2 Speicher mit gemapptem SoC-Sensor" ist das
        eindeutig — keine Schwelle, kein Ratespiel.

        **Anlagen mit einem Speicher tauchen hier nie auf**: dort war die alte
        Rechnung wertgleich mit der neuen (``anlagen_soc_prozent`` über ein
        Gerät ist dessen SoC), es gibt also nichts zu reparieren.

        Aktion wie beim Vorzeichen-Befund: manueller Re-Aggregations-Trigger,
        **nie** eine Start-Migration.
        """
        from backend.models.investition import Investition as _Inv
        from backend.models.tages_energie_profil import TagesEnergieProfil as _TEP
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, liste_text, tagesliste

        kat = CheckKategorie.SOC_NUR_EIN_SPEICHER.value

        inv_result = await self.db.execute(
            select(_Inv).where(
                _Inv.anlage_id == anlage.id,
                _Inv.typ == "speicher",
            )
        )
        speicher = list(inv_result.scalars().all())
        mapping = (anlage.sensor_mapping or {}).get("investitionen", {}) or {}
        mit_soc = [
            s for s in speicher
            if isinstance(mapping.get(str(s.id)), dict)
            and (mapping[str(s.id)].get("live") or {}).get("soc")
        ]
        if len(mit_soc) < 2:
            return []   # Ein Speicher (oder keiner mit Sensor) — nichts zu heilen.

        alt_result = await self.db.execute(
            select(_TEP.datum)
            .where(
                _TEP.anlage_id == anlage.id,
                _TEP.soc_prozent.isnot(None),
                _TEP.soc_je_speicher.is_(None),
            )
            .distinct()
        )
        # N-313-Klasse, fuenfte Stelle (Radiocarbonat, simon42 T89667 #273).
        # Die Menge `mit_soc` ist die HEUTIGE Ausstattung; ein Tag braucht die,
        # die an IHM aktiv war. Ohne diesen Filter meldet jeder Speicher-Tausch
        # nach der dokumentierten Anleitung (HANDBUCH_EINSTELLUNGEN §3.2, Weg B:
        # altes Geraet stilllegen, neues mit Gesamtkapazitaet anlegen) die ganze
        # Zeit VOR dem Wechsel als defekt — beim Melder 114 Tage, an denen es
        # tatsaechlich nur einen Speicher gab.
        # ⚠ Stilllegung setzt `stilllegungsdatum`, NICHT `aktiv=False` (die
        # Anleitung verbietet den Haken ausdruecklich) — ein reiner Aktiv-Filter
        # wie bei N-313 greift hier also nicht, es braucht die Tages-Ebene.
        # ⛔ Es ist die P-6-Falle aus N-313 im Wortlaut: „Zeitraum neu
        # aggregieren" kann den zweiten Ladestand nicht erzeugen, den es nie gab
        # — der Lauf laeuft und die Meldung bleibt stehen.
        # `ist_aktiv_an` wortgleich zu :401 und :1027 (dort steht die Begruendung).
        alt_tage = sorted(
            d for d in alt_result.scalars().all()
            if sum(1 for s in mit_soc if s.ist_aktiv_an(d)) >= 2
        )

        if not alt_tage:
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="soc_ok",
                meldung=(
                    f"Ladestand aller {len(mit_soc)} Speicher wird in der Historie "
                    f"getrennt geführt"
                ),
                details=(
                    "Der gespeicherte Anlagen-Ladestand ist das kapazitätsgewichtete "
                    "Mittel über alle Speicher; die Aufschlüsselung je Gerät steht "
                    "daneben. Tage, die vor dieser Umstellung aggregiert wurden, "
                    "würden hier auftauchen — Tage vor einem Geräte-Wechsel "
                    "dagegen nicht: An ihnen war nur ein Speicher aktiv, ein "
                    "zweiter Ladestand konnte gar nicht entstehen."
                ),
            )]

        aeltester, neuester = alt_tage[0], alt_tage[-1]
        # C2 («Ein Sensor je Feld»): Tagesliste (höchstens 31 je Lauf), ohne Tage, die eedc wegen behaltener Werte hält.
        liste, rest_aelter, n_gehalten = await tagesliste(self.db, anlage, alt_tage)

        details = (
            f"Diese Anlage hat {len(mit_soc)} Speicher mit eigenem Ladestands-Sensor. "
            f"An {len(alt_tage)} Tag(en) zwischen {aeltester.isoformat()} und "
            f"{neuester.isoformat()} wurde nur der Ladestand EINES Geräts gespeichert — "
            f"welches, entschied die Reihenfolge der Zuordnung. Betroffen sind die "
            f"Vollzyklen dieser Tage, die SoC-Hübe und die Speicher-Auswertungen im "
            f"Komponenten-Hub; Erzeugung, Verbrauch und Netzbezug sind es NICHT. "
            + liste_text(liste, rest_aelter, n_gehalten)
        )

        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value, code="soc_nur_ein_speicher_tage",
            meldung=(
                f"{len(alt_tage)} Tag(e) kennen nur den Ladestand eines von "
                f"{len(mit_soc)} Speichern ({aeltester.isoformat()} … "
                f"{neuester.isoformat()})"
            ),
            details=details,
            action=aktion_tage(liste),
        )]
