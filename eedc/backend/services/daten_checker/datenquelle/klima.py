"""Daten-Checker — Wärme/Klima: Betriebsmodus-Sensor, Kühlspur und geschätzter Kühlanteil (SOLL Wärme/Klima, K3/R-1).
"""
# Reiner Umzug aus `services/daten_checker/datenquelle.py` (18.09.2026, Vorlage 9 des Refactorings grosser
# Dateien): Methoden, Attribute und Helfer 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py`
# traegt `DatenquelleChecks` als Verbund dieser Mixins weiter; `DatenChecker` komponiert wie bisher.
#
# RF-26 (Serie „Funktion vor Datei"): `_check_klima_modus_sensor` ist der Orchestrator — er laedt (beide
# `select` bleiben bei ihm, er ist der P10-Lader), waehlt die Geraete und haengt die Meldungen in der
# Reihenfolge an, die der Anwender sieht: geschaetzter Kuehlanteil · mehrdeutige Modus-Quelle · nicht
# zugeordnet (bzw. die eine OK-Zeile). Die Pruefungen darunter sind reine Modulfunktionen in Lesereihenfolge;
# ihre Koerper, Kommentare und Meldungstexte sind wortgleich aus den frueheren Closures uebernommen.

from typing import Optional
from sqlalchemy import select
from backend.core.betriebsmodus import ist_betriebsart_strom_feld, modus_quelle
from backend.core.betriebsmodus import (
    UNBESTIMMT,
    betriebsmodus_werte_klartext,
    ist_bekannter_betriebsmodus_wert,
    normalisiere_betriebsmodus,
)
from backend.core.field_definitions import basis_feld_key
from backend.models.anlage import Anlage
from backend.models.investition import InvestitionMonatsdaten
from backend.core.berechnungen import hat_gemessene_betriebsart
# RF-26: die frueher lokalen Importe der Funktion (alle Blattmodule, schon anderswo auf Modulebene importiert).
from datetime import date
from backend.core.berechnungen.betriebsart_gemessen import (
    betriebsart_nutzenergie_kwh,
    betriebsart_strom_kwh,
    modus_strom_zeile,
    summanden_gelten,
)
from backend.core.betriebsmodus import (
    BETRIEBSART_NUTZENERGIE_FELD,
    BETRIEBSART_STROM_FELD,
    HEIZEN,
    KUEHLEN,
    MODUS_STROM_FELD,
    WARMWASSER,
)
from backend.core.investition_parameter import ist_luft_luft_waermepumpe
from backend.models.investition import Investition as _Inv
from backend.services.daten_checker.kuehl_zaehler import hat_kuehl_zaehler
from backend.services.daten_checker.kategorien import (
    CheckErgebnis,
    CheckKategorie,
    CheckSeverity,
)
from backend.services.daten_checker.ziele import ziel_datenquelle

_KUEHL_FELDER = {BETRIEBSART_STROM_FELD[KUEHLEN], BETRIEBSART_NUTZENERGIE_FELD[KUEHLEN]}


class KlimaChecks:
    """Prüfung des Klima-Modus-Sensors und der Kühl-Zuordnung."""

    async def _check_klima_modus_sensor(self, anlage: Anlage) -> list[CheckErgebnis]:
        """#263 K-2: Split-Klimaanlage ohne zugeordneten Betriebsmodus-Sensor.

        Eine Klimaanlage heizt im Winter und kühlt im Sommer — über **denselben**
        Zähler. eedc sieht deshalb nur eine Zahl „Stromverbrauch" und kann nicht
        sagen, welcher Teil davon ins Heizen ging. **Die Aufteilung ist aus
        keinem vorhandenen Feld rekonstruierbar**; sie entsteht nur, wenn der
        Betriebsmodus zur Messzeit mitgeschrieben wird.

        **INFO, nicht WARNING, und mit einem Weg statt eines Vorwurfs.** Das
        Feld ist optional: ohne es rechnet alles weiter wie bisher, es fehlt
        nur die Aufteilung. Eine Warnung stünde in keinem Verhältnis — und ein
        Hinweis ohne Weg wäre die P-6-Falle.

        **Welche Geräte den Hinweis bekommen — B2 (05.09.2026, R1).** Zwei Wege,
        beide erlaubt: (1) die **Bauart schlägt vor** — an einer Split-Klimaanlage
        (`luft_luft`) ist Heizen und Kühlen über einen Zähler der Regelfall, der
        Hinweis ist ein Angebot, keine Forderung (ADR-002/P13, Gruppe 2);
        (2) die **Beleglage** — jedes Gerät, an dem eine Kühl-Spur zugeordnet
        oder gepflegt ist (Kühl-Leistung live, Kältemenge, Kühl-Betriebsart),
        kühlt nachweislich, egal welcher Bauart. Bis B2 zählte nur (1): eine
        Luft-Wasser-Wärmepumpe mit Kühlfunktion (MartyBr, T89667 #199) bekam
        den Hinweis nie, obwohl ihr Strom genauso ungeteilt blieb. ⛔ *„Ob ein
        Gerät kühlen kann, ist Bauart"* stand hier bis dahin wörtlich — und ist
        genau der Satz, den SOLL §3.2a/E6 verwirft.

        ⛔ **Kein Befund für Altbestand-Zeiträume.** Der Modus lässt sich nicht
        nachtragen (Konzept D9: recorder-Purge, keine LTS für Zustände) — wer
        heute zuordnet, bekommt die Aufteilung ab heute. Ein Hinweis auf die
        Vergangenheit wäre unauflösbar.

        **Aufbau (RF-26):** Dieser Orchestrator lädt und wählt aus; die Prüfungen
        sind die Modulfunktionen darunter. ⚠ Die Reihenfolge der Meldungen ist
        ein Anwender-Vertrag und entsteht hier, aus der Reihenfolge der `+`.
        """
        kat = CheckKategorie.KLIMA_MODUS_SENSOR.value

        inv_result = await self.db.execute(
            select(_Inv).where(
                _Inv.anlage_id == anlage.id,
                _Inv.typ == "waermepumpe",
            )
        )
        # ⚠ `aktiv` allein reicht nicht: Ein ERSETZTES Geraet wird per
        # `stilllegungsdatum` beendet, nicht per Haken — die Anleitung zum
        # Geraetetausch (HANDBUCH_EINSTELLUNGEN §3.2) verbietet den Haken sogar
        # ausdruecklich. Ohne die Tages-Ebene fordert dieser Check an einem
        # laengst ersetzten Geraet weiter einen Betriebsmodus-Sensor ein — ein
        # Hinweis, den niemand mehr aufloesen kann (P-6-Falle, dieselbe Klasse
        # wie N-313 und der SoC-Check oben).
        heute = date.today()
        sensor_mapping = anlage.sensor_mapping or {}
        mapping = sensor_mapping.get("investitionen", {}) or {}
        quellen_alle = sensor_mapping.get("quellen") or {}
        aktive = [i for i in inv_result.scalars().all() if i.ist_aktiv_an(heute)]

        # Kühl-Spur aus den Monatszeilen: gemessener Kühlstrom oder Kältemenge.
        imd_alle = (await self.db.execute(
            select(InvestitionMonatsdaten).where(
                InvestitionMonatsdaten.investition_id.in_([i.id for i in aktive] or [-1])
            )
        )).scalars().all()
        kuehl_in_daten = {
            imd.investition_id for imd in imd_alle
            if betriebsart_strom_kwh(imd.verbrauch_daten or {}, KUEHLEN) is not None
            or betriebsart_nutzenergie_kwh(imd.verbrauch_daten or {}, KUEHLEN) is not None
        }

        geschaetzter_kuehlanteil = _geschaetzter_kuehlanteil(
            kat, aktive, imd_alle=imd_alle, mapping=mapping, quellen_alle=quellen_alle,
        )

        klimas = [
            i for i in aktive
            if ist_luft_luft_waermepumpe(i) or _hat_kuehl_spur(
                i.id, kuehl_in_daten=kuehl_in_daten, mapping=mapping, quellen_alle=quellen_alle,
            )
        ]
        if not klimas:
            return geschaetzter_kuehlanteil

        # F-60: der ZWEITE Weg zu derselben Aufteilung — s. `_ganz_mit_zaehlern` (N-845, F10).
        quellen = sensor_mapping.get("quellen") or {}

        # Und die Gegenrichtung: eingerichtet ist nicht dasselbe wie angekommen.
        # Wer die vier Werte im Monatsabschluss von Hand pflegt, hat gar keine
        # Zuordnung — und trotzdem die Aufteilung. Deshalb zusätzlich am Datum
        # gemessen, über denselben SoT-Helfer, den auch die Rechnung befragt.
        klima_ids = [i.id for i in klimas]
        imd_result = await self.db.execute(
            select(InvestitionMonatsdaten).where(
                InvestitionMonatsdaten.investition_id.in_(klima_ids)
            )
        )
        zeilen_je_id: dict[int, list] = {}
        for imd in imd_result.scalars().all():
            zeilen_je_id.setdefault(imd.investition_id, []).append(imd.verbrauch_daten or {})
        mit_gemessenen_daten = {
            i.id for i in klimas if _ganz_mit_zaehlern(i, mapping, quellen, zeilen_je_id.get(i.id, ()))
        }
        # N-845 (Schnitt 2): je Gerät, welche Betriebsarten einen Zähler haben und welche nicht — für die Texte (ein
        # Gerät mit einem Zähler ist weder «gemessen» noch «Heiz- und Kühlstrom bleiben zusammen»).
        deckung = {i.id: _deckung(i, mapping, quellen, zeilen_je_id.get(i.id, ())) for i in klimas}

        zustand = {
            i.id: _hat_aufteilung(
                i, mapping=mapping, quellen=quellen, mit_gemessenen_daten=mit_gemessenen_daten,
            )
            for i in klimas
        }
        ohne = [i for i in klimas if not zustand[i.id][0]]
        if not ohne:
            return geschaetzter_kuehlanteil + [_ok_meldung(kat, klimas, zustand, deckung)]

        # N-340: Wer zugeordnet hat, aber mehrdeutig, braucht eine ANDERE
        # Auskunft als wer gar nicht zugeordnet hat. Ihm zu sagen „ordne den
        # Betriebsmodus zu" wäre die Meldung, die in die Irre führt — er hat es
        # getan. Ihm fehlt die **Eindeutigkeit**, und der Weg dorthin ist ein
        # Template-Sensor, der seine Innengeräte zu einer Aussage über die
        # ANLAGE zusammenfasst (Handbuch „Wärme & Klima").
        # ⚠ Beide Listen werden gemeldet, nicht die eine STATT der anderen: Eine
        # Anlage kann ein mehrdeutiges und ein gar nicht zugeordnetes Gerät haben.
        mehrdeutig = [i for i in ohne if _hat_modus(i.id, mapping)]
        gar_nicht = [i for i in ohne if not _hat_modus(i.id, mapping)]
        return (
            geschaetzter_kuehlanteil
            + _meldungen_mehrdeutig(kat, mehrdeutig)
            + _meldungen_gar_nicht(kat, gar_nicht, deckung)
        )


    async def _check_klima_modus_wert(self, anlage: Anlage) -> list[CheckErgebnis]:
        """P-433-0 (Konzept #433 E12 b): der zugeordnete Betriebsmodus-Sensor liefert einen Wert, den eedc nicht kennt.

        ``_check_klima_modus_sensor`` meldet nur den **fehlenden** Sensor. Liefert ein zugeordneter einen Wert außerhalb
        der Werte-Tabelle (`core/betriebsmodus.py::_ZUSTAND_ZU_KANON`), fällt die Stunde still auf `unbestimmt`
        (`normalisiere_betriebsmodus`), ihr Strom steht unter „nicht aufgeteilt“ — und niemand sagt es dem Anwender.
        Der Kanon bleibt die feste Vorgabe (Gernot 24.10.: Herstellerwörter sind nicht einholbar); der Hinweis nennt
        sie und den Weg (Template-Sensor in HA, Handbuch Wärme & Klima, Weg B).

        **Eng gefasst (P-6):** nur Geräte mit **genau einer** Modus-Quelle (`modus_quelle`, N-340 — bei mehreren
        verschiedenen wird der Wert ohnehin nicht verwendet, das meldet der Nachbar); nur ein **Wert** (HA erreichbar,
        nicht `unknown`/`unavailable`/leer); nur wenn der Wert **nicht** in der Tabelle steht — die bewusst
        unbestimmten `auto`/`heat_cool`/`automatik` sind bekannt — **und** die Stunde dadurch wirklich `unbestimmt`
        wird (ein `hvac_action` mit Richtung schlägt den Zustand, dann ist der Wert unschädlich).

        **Gelesen wird der aktuelle State**, einmal je Prüfung über ``ha_state_service`` — dasselbe Muster wie
        ``_check_sensor_mapping_einheit`` (Einheit aus HA). Benannte Grenze: ein Sensor, der den unbekannten Wert nur
        zeitweise liefert, fällt nur auf, wenn er ihn beim Prüfen meldet; der Rohwert der Historie wird nach dem
        Mapping verworfen und ist nirgends gespeichert.
        """
        kat = CheckKategorie.KLIMA_MODUS_WERT.value
        heute = date.today()
        mapping = (anlage.sensor_mapping or {}).get("investitionen", {}) or {}
        invs = (await self.db.execute(
            select(_Inv).where(_Inv.anlage_id == anlage.id, _Inv.typ == "waermepumpe")
        )).scalars().all()
        je_quelle: dict[str, list] = {}
        for inv in invs:
            if not inv.ist_aktiv_an(heute):
                continue
            quelle = _quelle(inv.id, mapping)
            if quelle:
                je_quelle.setdefault(quelle, []).append(inv)
        if not je_quelle:
            return []

        from backend.services.ha_state_service import get_ha_state_service

        ha = get_ha_state_service()
        if not ha.is_available:
            return []
        try:
            zustaende = await ha.get_zustand_states_batch(list(je_quelle))
        except Exception:  # noqa: BLE001 — HA nicht lesbar: keine Meldung statt einer, die niemand auflösen kann
            return []

        ergebnisse: list[CheckErgebnis] = []
        for entity, geraete in je_quelle.items():
            roh = zustaende.get(entity)
            if not roh:
                continue
            zustand, aktion = roh
            if ist_bekannter_betriebsmodus_wert(zustand):
                continue
            if normalisiere_betriebsmodus(zustand, aktion) != UNBESTIMMT:
                continue
            ergebnisse.extend(_meldung_unbekannter_wert(kat, inv, entity, zustand) for inv in geraete)
        return ergebnisse


def _meldung_unbekannter_wert(kat: str, inv, entity: str, zustand: str) -> CheckErgebnis:
    """Das INFO je Gerät — die Werte-Liste kommt aus dem Kanon, nicht aus diesem Text."""
    return CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.INFO.value, code="klima_modus_wert_unbekannt",
        meldung=(
            f"„{inv.bezeichnung}“: Betriebsmodus-Sensor liefert „{zustand}“ — "
            f"diesen Wert kennt eedc nicht"
        ),
        details=(
            f"Der Betriebsmodus-Sensor {entity} liefert gerade „{zustand}“. Diesen Wert kennt "
            f"eedc nicht und zählt die Stunden als unbestimmt — ihr Strom steht unter „nicht "
            f"aufgeteilt“. Verstanden werden: {betriebsmodus_werte_klartext()}. "
            f"Groß-/Kleinschreibung ist egal. Der Weg: in Home Assistant einen Template-Sensor "
            f"anlegen, der aus deinen Werten einen dieser Texte macht, und ihn hier zuordnen "
            f"(Vorlage und Werte-Tabelle im Handbuch „Wärme & Klima“, Schritt 4, Weg B). Die "
            f"Aufteilung beginnt mit dem neuen Sensor; Stunden davor bleiben, wie sie sind."
        ),
        investition_id=inv.id,
    )


def _hat_kuehl_spur(
    inv_id: int, *, kuehl_in_daten: set[int], mapping: dict, quellen_alle: dict,
) -> bool:
    """Ist an diesem Gerät irgendeine Kühl-Größe zugeordnet oder gepflegt?"""
    if inv_id in kuehl_in_daten:
        return True
    eintrag = mapping.get(str(inv_id))
    if isinstance(eintrag, dict):
        for k, m in (eintrag.get("felder") or {}).items():
            if basis_feld_key(k) in _KUEHL_FELDER and isinstance(m, dict) \
                    and m.get("strategie") == "sensor" and m.get("sensor_id"):
                return True
        for k, v in (eintrag.get("live") or {}).items():
            if basis_feld_key(k) == "leistung_kuehlen_w" and bool(v):
                return True
    praefix = f"inv_energy_{inv_id}_"
    for feld_id, q in quellen_alle.items():
        if isinstance(feld_id, str) and feld_id.startswith(praefix) \
                and basis_feld_key(feld_id[len(praefix):]) in _KUEHL_FELDER:
            quelle = (q or {}).get("quelle") if isinstance(q, dict) else None
            if quelle and quelle != "keine":
                return True
    return False


# ── WK-06 / SOLL-§9-E7: der Kühlanteil wird geschätzt, nicht gelesen ──
#
# ⭐ **Was der Anwender hier erfährt** (`[[feedback_eedc_rechnet_
# voraussetzungen_handgriff]]`): *was eedc rechnet* — es verteilt den
# gemessenen Gesamtstrom nach dem Betriebsmodus —, *was es voraussetzt*
# — dass die zwei Zähler den Kühlbetrieb **nicht** getrennt führen —,
# und *den einen Handgriff*, der aus der Schätzung eine Messung macht.
#
# ⛔ **Kein zweiter Turm** (N-346): Es ist ein INFO-Befund in der
# **bestehenden** Kategorie `KLIMA_MODUS_SENSOR`, die die Nachbarfrage
# („ist der Betriebsmodus zugeordnet?") schon trägt. Sie meldet für
# genau diese Anlagen heute „Betriebsmodus ist zugeordnet — OK"; dass
# daneben eine Größe geschätzt wird, sagt bisher niemand.
#
# ⚠ **Nicht auf `klimas` beschränkt, und das ist der Kern.** `klimas`
# verlangt eine **Kühl-Spur** (gemessener Kühlstrom, Kältemenge oder
# eine Zuordnung) — und genau die fehlt in dieser Lage. Eine
# Luft-Wasser-WP mit F5 und Betriebsmodus-Sensor stünde sonst nie in
# der Liste, obwohl sie der Anlass ist.
def _geschaetzter_kuehlanteil(
    kat: str, aktive: list, *, imd_alle, mapping: dict, quellen_alle: dict,
) -> list[CheckErgebnis]:
    """Je aktivem Gerät mit getrennter Strommessung, ohne Kühl-Zähler und mit abgeleitetem Kühlanteil: ein INFO.

    Die Zeilen (`imd_alle`) lädt der Orchestrator `_check_klima_modus_sensor` (P10-Lader); hier werden sie
    nur befragt.
    """
    geschaetzter_kuehlanteil = []
    for i in aktive:
        if not (i.parameter or {}).get("getrennte_strommessung"):
            continue
        # Ist ein **Stromzähler Kühlbetrieb** zugeordnet oder gepflegt?
        #
        # ⚠ Enger als `_hat_kuehl_spur`: Eine Kältemenge und erst recht
        # ein `leistung_kuehlen_w` sind **kein** kWh-Zähler und lösen den
        # Fall nicht auf. Wer nur sie hat, soll den Hinweis bekommen.
        #
        # ⭐ **Die Regel steht seit dem 21.09.2026 auf Modulebene**
        # (`daten_checker/kuehl_zaehler.py`): das Kühlfenster des HA-Exports
        # (S3/P8) stellt dieselbe Frage, und ein Nachbau dort hieße, dass der
        # Checker „Kühlanteil wird geschätzt" sagt, während der Sensor
        # daneben so tut, als wäre er gemessen.
        if hat_kuehl_zaehler(
            i.id, imd_zeilen=imd_alle, mapping=mapping, quellen=quellen_alle,
        ):
            continue
        # Die Aufteilung über denselben SoT, den auch die Rechnung befragt:
        # Kühlen abgeleitet, mit Modus-Abdeckung und Kühlanteil. ⭐ N-845 (Schnitt 2): je Betriebsart — seit «der
        # Zähler ersetzt seine Betriebsart» kann Kühlen neben einem anderen Zähler (etwa Lüften) abgeleitet sein; bis
        # dahin fragte die Zeile «gemessen» (mindestens ein Zähler) und der Hinweis blieb dort aus. Mit dem
        # Kennzeichen (Summanden-Tor N-766), wie die Anzeige (B5).
        if not any(
            imd.investition_id == i.id
            and not (_z := modus_strom_zeile(
                imd.verbrauch_daten or {}, summanden_zaehlen=summanden_gelten(i.parameter),
            )).ist_gemessen(KUEHLEN)
            and _z.abdeckung_h > 0
            and _z.kuehlen_kwh > 0
            for imd in imd_alle
        ):
            continue
        geschaetzter_kuehlanteil.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO.value, code="klima_kuehlanteil_geschaetzt",
            meldung=(
                f"„{i.bezeichnung}“: Kühlanteil wird geschätzt — "
                f"es fehlt ein Stromzähler für den Kühlbetrieb"
            ),
            # N-845 (Schnitt 2, Nachmessung S2-B4): jeder Satz stimmt in jeder Lage, in der der Hinweis erscheint — mit
            # und ohne Gesamtzähler, neben einem Zähler, der nicht Kühlen ist. Bis dahin stand hier «aus der Summe der
            # beiden anderen Zähler» und «kürzt die Arbeitszahl nicht»; mit Gesamtzähler war beides falsch.
            details=(
                "Deine Wärmepumpe misst Heizen und Warmwasser getrennt, und "
                "eedc teilt ihren Strom zusätzlich nach dem Betriebsmodus auf. "
                "Für den Kühlbetrieb gibt es keinen eigenen Stromzähler — den "
                "Kühlanteil leitet eedc deshalb aus den Stunden im Kühlbetrieb "
                "ab; er ist eine Schätzung, keine Messung. "
                "Verbrauch, Kosten und CO₂ rechnen weiter mit dem vollen Strom. "
                "Rechnet die Arbeitszahl mit deinem Gesamtzähler "
                "„Stromverbrauch“, zählt eedc den geschätzten Kühlanteil dabei "
                "nicht zum Strom; rechnet sie mit „Strom Heizen“ und „Strom "
                "Warmwasser“, zählt der ganze Strom dieser beiden Zähler. "
                "Ordne „Strom Kühlbetrieb“ zu, dann liest eedc den Kühlstrom "
                "ab, statt ihn zu schätzen. "
                "Das ist freiwillig — ohne die Zuordnung bleibt alles wie "
                "bisher."
            ),
            ziel=ziel_datenquelle(geraet=i.id, feld="betriebsart_strom_kuehlen_kwh"),
            investition_id=i.id,
        ))
    return geschaetzter_kuehlanteil


def _hat_modus(inv_id: int, mapping: dict) -> bool:
    """Hat dieses Gerät IRGENDEINE Modus-Zuordnung?

    ⚠ **Nicht `live["betriebsmodus"]` allein** (#263): Mit einer
    Innengeräte-Liste heißt der Key `betriebsmodus-3`. Wer nur den
    nackten Namen prüft, meldet „Betriebsmodus nicht zugeordnet" an
    einer Anlage, an der alle drei Innengeräte zugeordnet sind.
    """
    eintrag = mapping.get(str(inv_id))
    if not isinstance(eintrag, dict):
        return False
    live = eintrag.get("live") or {}
    return any(
        bool(v) and basis_feld_key(k) == "betriebsmodus"
        for k, v in live.items()
    )


# ── F-60: der ZWEITE Weg zu derselben Aufteilung ─────────────────────
#
# Seit v4.0.24 kann der Verbrauch je Betriebsart **gemessen** ankommen
# (vier Zähler, am Gerät oder je Innengerät). ⭐ **N-845 (F10):** seit
# «der Zähler ersetzt seine Betriebsart, die Ableitung bleibt»
# (`betriebsart_gemessen.modus_strom_zeile`) macht ein Zähler den
# Betriebsmodus nur für **seine** Betriebsart überflüssig. Der Hinweis
# «Betriebsmodus nicht zugeordnet» entfällt deshalb nur noch, wenn
# **jede** Betriebsart des Geräts einen Zähler hat — Heizen, Kühlen und,
# wo das Gerät es belegt, Warmwasser. Bis dahin entfiel er
# schon beim ersten Zähler («eine Zuordnung des Betriebsmodus wäre dann
# wirkungslos») — seit N-845 stimmte das nicht mehr.
#
# ⛔ Ohne diese Weiche log der Hinweis doppelt: „Heiz- und Kühlstrom
# bleiben zusammen" war falsch, UND er riet zu einer Zuordnung, deren
# Ergebnis eedc anschließend verwirft — ein Weg ohne Wirkung.

#: Die Felder, deren Wert oder Zuordnung belegt, dass ein Gerät Warmwasser bereitet (Beleglage statt Bauart, SOLL §3.2a R1).
_WARMWASSER_BELEG_FELDER = ("strom_warmwasser_kwh", "warmwasser_kwh")


def _betriebsarten_des_geraets(inv, mapping: dict, quellen: dict, zeilen) -> frozenset[str]:
    """Die Betriebsarten, deren Strom ein Gerät der Klima-Prüfung aufteilt: Heizen und Kühlen, dazu Warmwasser, wenn das
    Gerät es belegt — Warmwasser-Strom oder -Wärme zugeordnet oder in einer Monatszeile, oder abgeleiteter
    Warmwasser-Strom über 0 (Beleglage, nicht Bauart: SOLL §3.2a R1, Wächter P13)."""
    ww = (any(_feld_zugeordnet(inv.id, f, mapping, quellen) for f in _WARMWASSER_BELEG_FELDER)
          or any((d or {}).get(f) is not None for d in zeilen for f in _WARMWASSER_BELEG_FELDER)
          # Der Abschluss schreibt `modus_strom_warmwasser_kwh` für jedes Gerät mit Split, auch 0,0 — Beleg ist es nur mit
          # einem Wert über 0 (Nachmessung N-845, B2).
          or any(_zahl_oder_0((d or {}).get(MODUS_STROM_FELD[WARMWASSER])) > 0 for d in zeilen))
    return frozenset({HEIZEN, KUEHLEN, WARMWASSER}) if ww else frozenset({HEIZEN, KUEHLEN})


def _zahl_oder_0(wert) -> float:
    try:
        return float(wert or 0)
    except (TypeError, ValueError):
        return 0.0


def _feld_zugeordnet(inv_id: int, feld: str, mapping: dict, quellen: dict) -> bool:
    """Ist dieses Feld (oder eine Innengerät-Kopie davon) als Zähler eingerichtet? Zwei Ablagen, beide zählen:
    `felder` (HA-Sensor) und `quellen` (MQTT, Connector); „keine" ist eine Absage."""
    eintrag = mapping.get(str(inv_id))
    if isinstance(eintrag, dict):
        for f, m in (eintrag.get("felder") or {}).items():
            if basis_feld_key(f) == feld and isinstance(m, dict) and m.get("strategie") == "sensor" \
                    and m.get("sensor_id"):
                return True
    praefix = f"inv_energy_{inv_id}_"
    for feld_id, eintrag_q in quellen.items():
        if not isinstance(feld_id, str) or not feld_id.startswith(praefix):
            continue
        if basis_feld_key(feld_id[len(praefix):]) != feld:
            continue
        quelle = (eintrag_q or {}).get("quelle") if isinstance(eintrag_q, dict) else None
        if quelle and quelle != "keine":
            return True
    return False


def _modi_der_zuordnung(inv, mapping: dict, quellen: dict) -> tuple[frozenset[str], frozenset[str]]:
    """(Betriebsart-Zähler, Summanden) — welche Betriebsarten tragen eine EINGERICHTETE Zuordnung? Lüften/Entfeuchten
    zählen als Betriebsart-Zähler für das Summanden-Tor, decken aber keine der drei Betriebsarten."""
    ba = {m for m, f in ((HEIZEN, "betriebsart_strom_heizen_kwh"), (KUEHLEN, "betriebsart_strom_kuehlen_kwh"),
                         ("lueften", "betriebsart_strom_lueften_kwh"), ("entfeuchten", "betriebsart_strom_entfeuchten_kwh"))
          if _feld_zugeordnet(inv.id, f, mapping, quellen)}
    summanden = {m for m, f in ((HEIZEN, "strom_heizen_kwh"), (WARMWASSER, "strom_warmwasser_kwh"))
                 if _feld_zugeordnet(inv.id, f, mapping, quellen)}
    return frozenset(ba), frozenset(summanden)


def _modi_der_zeilen(zeilen) -> tuple[frozenset[str], frozenset[str]]:
    """(Betriebsart-Zähler, Summanden) — welche Betriebsarten tragen in irgendeiner Monatszeile einen Wert
    (``is not None``; Gerätefeld oder Innengerät, ``betriebsart_strom_kwh``)?"""
    ba: set[str] = set()
    summanden: set[str] = set()
    for daten in zeilen:
        daten = daten or {}
        ba |= {m for m in (HEIZEN, KUEHLEN, "lueften", "entfeuchten") if betriebsart_strom_kwh(daten, m) is not None}
        summanden |= {m for m, f in ((HEIZEN, "strom_heizen_kwh"), (WARMWASSER, "strom_warmwasser_kwh"))
                      if daten.get(f) is not None}
    return frozenset(ba), frozenset(summanden)


def _deckung(inv, mapping: dict, quellen: dict, zeilen) -> tuple[frozenset[str], frozenset[str]]:
    """(Betriebsarten des Geräts mit Zähler, Betriebsarten des Geräts ohne Zähler) — eingerichtet oder mit
    angekommenen Werten (F10, N-845). Lüften/Entfeuchten zählen für das Summanden-Tor, stehen aber in keiner der zwei
    Mengen (sie gehören nicht zu den Betriebsarten, die der Betriebsmodus aufteilt).

    Summanden (``strom_heizen_kwh``/``strom_warmwasser_kwh``) zählen wie in ``betriebsart_gemessen.modus_strom_zeile``
    nur mit getrennter Strommessung und neben mindestens einem Betriebsart-Zähler (Tor N-766)."""
    ba_z, sum_z = _modi_der_zuordnung(inv, mapping, quellen)
    ba_d, sum_d = _modi_der_zeilen(zeilen)
    ba = ba_z | ba_d
    gedeckt = set(ba)
    if ba and summanden_gelten(getattr(inv, "parameter", None)):
        gedeckt |= sum_z | sum_d
    modi = _betriebsarten_des_geraets(inv, mapping, quellen, zeilen)
    return frozenset(modi & gedeckt), frozenset(modi - gedeckt)


def _ganz_mit_zaehlern(inv, mapping: dict, quellen: dict, zeilen) -> bool:
    """Hat JEDE Betriebsart dieses Geräts einen Zähler — eingerichtet oder mit angekommenen Werten? (F10, N-845)

    Ohne jeden Betriebsart-Zähler nie (auch nicht mit Summanden allein, Tor N-766)."""
    ba_z, _ = _modi_der_zuordnung(inv, mapping, quellen)
    ba_d, _ = _modi_der_zeilen(zeilen)
    return bool(ba_z | ba_d) and not _deckung(inv, mapping, quellen, zeilen)[1]


#: Anzeigenamen der Betriebsarten in den Texten dieser Prüfung, in der Reihenfolge des Balkens.
_MODUS_NAME = {HEIZEN: "Heizen", WARMWASSER: "Warmwasser", KUEHLEN: "Kühlen"}


def _namen(modi) -> str:
    """«Heizen», «Heizen und Warmwasser», «Heizen, Warmwasser und Kühlen» — Reihenfolge des Balkens."""
    namen = [n for m, n in _MODUS_NAME.items() if m in modi]
    return namen[0] if len(namen) == 1 else f"{', '.join(namen[:-1])} und {namen[-1]}"


def _quelle(inv_id: int, mapping: dict) -> Optional[str]:
    """Die EINE Modus-Quelle dieses Geräts — oder ``None`` (N-340)."""
    eintrag = mapping.get(str(inv_id))
    return modus_quelle(eintrag.get("live") if isinstance(eintrag, dict) else None)


def _hat_aufteilung(
    inv, *, mapping: dict, quellen: dict, mit_gemessenen_daten: set[int],
) -> tuple[bool, bool]:
    """(hat Aufteilung, ist sie gemessen?) — die Herkunft gehört dazu."""
    if inv.id in mit_gemessenen_daten:
        return True, True
    # ⚠ **`_hat_modus` reicht hier NICHT** (N-340): Es sagt „irgendeine
    # Zuordnung", die Aufteilung braucht aber **eine eindeutige Quelle**.
    # Wer drei Innengeräte auf drei verschiedene `climate`-Entitäten
    # legt, hatte bis zum 27.08.2026 eine grün gemeldete Zuordnung und
    # trotzdem keine Aufteilung — die Meldung log den Anwender an.
    return _quelle(inv.id, mapping) is not None, False


def _ok_meldung(kat: str, klimas: list, zustand: dict, deckung: dict) -> CheckErgebnis:
    """Die EINE OK-Zeile, wenn jedes heizend-kühlende Gerät eine Aufteilung hat — der Titel nennt die Herkunft.

    N-845 (Schnitt 2): ein Gerät mit Betriebsmodus und einem Teil der Zähler ist weder «gemessen» noch nur
    «Betriebsmodus ist zugeordnet» — seine Betriebsarten mit Zähler liest eedc ab, die übrigen leitet es ab."""
    gemessen = sum(1 for i in klimas if zustand[i.id][1])
    teils = any(not zustand[i.id][1] and deckung[i.id][0] for i in klimas)
    if gemessen == len(klimas):
        herkunft = (
            "Der Verbrauch je Betriebsart kommt gemessen aus deinen Zählern — "
            "eedc rechnet ihn nicht aus dem Betriebsmodus, sondern liest ihn ab."
        )
        titel = "Betriebsart wird gemessen"
    elif teils:
        herkunft = (
            "Betriebsarten mit eigenem Zähler liest eedc aus dem Zähler ab, "
            "die übrigen leitet es stündlich aus dem Betriebsmodus ab."
        )
        titel = "Heiz- und Kühlstrom werden getrennt"
    elif gemessen:
        herkunft = (
            "Bei einem Teil der Geräte kommt der Verbrauch je Betriebsart "
            "gemessen aus Zählern, beim Rest leitet eedc ihn stündlich aus "
            "dem Betriebsmodus ab."
        )
        titel = "Heiz- und Kühlstrom werden getrennt"
    else:
        herkunft = (
            "eedc schreibt damit stündlich mit, ob das Gerät geheizt oder "
            "gekühlt hat, und kann den Stromverbrauch entsprechend aufteilen."
        )
        titel = "Betriebsmodus ist zugeordnet"
    return CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.OK.value, code="klima_modus_ok",
        meldung=(
            f"{titel} bei {'allen ' if len(klimas) > 1 else ''}"
            f"{len(klimas)} heizend-kühlenden Gerät(en)"
        ),
        details=herkunft,
    )


def _meldungen_mehrdeutig(kat: str, mehrdeutig: list) -> list[CheckErgebnis]:
    """N-340: je Gerät mit Modus-Zuordnung, aber ohne eindeutige Quelle, ein INFO mit zwei Wegen."""
    return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO.value, code="klima_modus_quellen_mehrdeutig",
            meldung=(
                f"„{i.bezeichnung}“: mehrere verschiedene Modus-Quellen — "
                f"eedc teilt den Strom nicht auf"
            ),
            details=(
                "Du hast den Betriebsmodus an mehreren Innengeräten zugeordnet, "
                "und sie zeigen auf verschiedene Entitäten. Der Stromzähler "
                "dieses Geräts ist aber einer — für die Aufteilung braucht eedc "
                "deshalb genau eine Aussage darüber, was die ANLAGE gerade tut. "
                "Aus mehreren Innengeräte-Zuständen einen Anlagen-Zustand zu "
                "bilden, hängt an deiner Anlage: ob ein Innengerät lüften kann, "
                "während ein anderes heizt, ob das Außengerät beim Enteisen "
                "etwas meldet. Das weiß eedc nicht, und es rät nicht. "
                "Zwei Wege: Ordne dieselbe climate-Entität bei allen "
                "Innengeräten zu — dann ist es eine Quelle (bei einer "
                "Ein-Kreis-Anlage gibt ohnehin das Außengerät die Richtung vor). "
                "Oder baue in Home Assistant einen Template-Sensor, der deine "
                "Innengeräte zu einer Aussage zusammenfasst, und ordne dessen "
                "Ergebnis zu — die Vorlage steht im Handbuch unter „Wärme & Klima“. "
                "Bis dahin bleibt alles wie bisher, der Stromverbrauch zählt "
                "vollständig."
            ),
            ziel=ziel_datenquelle(geraet=i.id, feld="betriebsmodus"),
            investition_id=i.id,
        ) for i in mehrdeutig]


def _meldungen_gar_nicht(kat: str, gar_nicht: list, deckung: dict) -> list[CheckErgebnis]:
    """Je Gerät ohne vollständige Aufteilung ein INFO mit dem Handgriff „Betriebsmodus zuordnen"."""
    return [CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.INFO.value, code="klima_modus_nicht_zugeordnet",
        meldung=f"„{i.bezeichnung}“: Betriebsmodus nicht zugeordnet — {_folge_ohne_modus(*deckung[i.id])}",
        details=_details_ohne_modus(*deckung[i.id]),
        ziel=ziel_datenquelle(geraet=i.id, feld="betriebsmodus"),
        investition_id=i.id,
    ) for i in gar_nicht]


def _folge_ohne_modus(mit: frozenset, ohne: frozenset) -> str:
    """Was ohne Betriebsmodus bleibt — N-845 (Schnitt 2): mit Zählern für einen Teil der Betriebsarten nur die übrigen
    («Heizen bleibt „nicht aufgeteilt“»), ohne jeden Zähler wie bisher alles."""
    if not mit:
        return "Heiz- und Kühlstrom bleiben zusammen"
    return f"{_namen(ohne)} {'bleibt' if len(ohne) == 1 else 'bleiben'} „nicht aufgeteilt“"


def _details_ohne_modus(mit: frozenset, ohne: frozenset) -> str:
    """Die Details des Hinweises — mit Zählern für einen Teil der Betriebsarten nennt der Text, was gemessen ist und was
    der Betriebsmodus ableiten würde (N-845, Schnitt 2); der Zähler bleibt, wie er ist."""
    if mit:
        anfang = (
            f"{_namen(mit)} liest eedc aus deinem Zähler ab. Für {_namen(ohne)} gibt es keinen eigenen Zähler — "
            "dieser Strom steht unter „nicht aufgeteilt“. "
        )
        weg = (
            "Dann leitet eedc die Betriebsarten ohne eigenen Zähler stündlich aus dem Betriebsmodus ab; deine Zähler "
            "bleiben, wie sie sind. "
        )
    else:
        anfang = (
            "Dieses Gerät heizt und kühlt über denselben Zähler. eedc "
            "sieht deshalb nur eine Zahl und kann nicht sagen, welcher Teil "
            "des Stroms ins Heizen ging und welcher ins Kühlen — aus den "
            "vorhandenen Werten lässt sich das nicht nachrechnen. "
        )
        weg = ""
    return (
        anfang
        + "Ordne dafür die climate-Entität des Geräts zu (in Home Assistant "
        "meist „climate.…“, sie zeigt Heizen/Kühlen/Aus) — beim Gerät das "
        "Feld „Betriebsmodus“. "
        + weg
        + "Das ist freiwillig — ohne die Zuordnung bleibt alles wie bisher, "
        "der Stromverbrauch zählt vollständig. "
        "Ein Hinweis zur Erwartung: Die Aufteilung beginnt mit der "
        "Zuordnung und lässt sich nicht rückwirkend nachtragen."
    )
