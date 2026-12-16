"""
Vorschlag-Service für Monatsabschluss-Wizard.

Generiert intelligente Vorschläge für Monatsdaten basierend auf verschiedenen Quellen:
- Vormonat
- Vorjahr gleicher Monat
- Durchschnitt der letzten 12 Monate
- Berechnungen (COP, kWp-Verteilung)
- Investition-Parameter
"""

from datetime import date
from typing import Optional, Any
from dataclasses import dataclass
from enum import Enum

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_

from backend.models.monatsdaten import Monatsdaten
from backend.models.investition import Investition, InvestitionMonatsdaten
from backend.core.field_definitions import ist_stand_feld, ist_wetter_feld
from backend.core.investition_parameter import ist_gastfahrzeug, ist_plug_in_hybrid
from backend.core.berechnungen.modus_split import REGEL_JAZ_VORSCHLAG
from backend.core.berechnungen.waerme_vorschlag import (
    WAERME_FELDER,
    strom_basis_fuer_waerme_vorschlag,
)
from backend.services.vorschlag_vorgabe import (
    RECHNUNG_KM_TACHOSTAND,
    RECHNUNG_LADEPREIS_BELASTBAR,
    RECHNUNG_LADEPREIS_DUENN,
    RECHNUNG_WAERME_JAZ,
    RECHNUNG_WP_STROM_SUMME,
)


class VorschlagQuelle(str, Enum):
    """Quelle eines Vorschlags."""
    HA_SENSOR = "ha_sensor"        # Aus HA-Sensor (MQTT) — deprecated
    HA_STATISTICS = "ha_statistics"  # Aus HA Recorder-Statistik-DB
    CRON_SNAPSHOT = "cron_snapshot"  # Vom Monatswechsel-Job
    LOCAL_CONNECTOR = "local_connector"  # Vom Geräte-Connector (lokale API)
    MQTT_INBOUND = "mqtt_inbound"        # Aus MQTT Energy-Topics (Standalone)
    PORTAL_IMPORT = "portal_import"      # Aus CSV-Portal-Import
    VORMONAT = "vormonat"          # Letzter Monat
    VORJAHR = "vorjahr"            # Gleicher Monat Vorjahr
    BERECHNUNG = "berechnung"      # Berechnet (COP, kWp, etc.)
    DURCHSCHNITT = "durchschnitt"  # Ø letzte 12 Monate
    PARAMETER = "parameter"        # Aus Investition-Parametern
    # #377: der mitgeschriebene ZÄHLERSTAND zum Monatsende — eine eigene
    # Quelle, weil er als einziger Vorschlag **keine Menge** ist, sondern ein
    # Stand. Ihn unter `HA_STATISTICS` zu führen wäre doppelt falsch: dort
    # steht überall eine Zählerdifferenz (MAX−MIN), und bei einer
    # MQTT-Anlage kommt er gar nicht aus HA.
    ZAEHLERSTAND = "zaehlerstand"
    # K1 «Keine», Abschnitt 2i (Gernot 25.11.2026: «die vorhandene Summe vorschlagen … der Wert vom letzten Monat stimmt
    # nie»): die Summe der von eedc für den Monat gespeicherten Werte des Felds (Kanal, ``kanal/feld_leser``) — vor dem
    # Vormonat, hinter jeder gemessenen Fremdquelle.
    GESPEICHERT = "gespeichert"
    # Abschnitt 2p (P6 c): dieselbe Summe, wenn die gespeicherten Werte erst im Monat beginnen («…, ab <Tag>») — sie deckt den
    # Monat nicht ganz, steht hinter jedem Vorschlag, der einen ganzen Monat nennt, und zählt nicht als gemessene Quelle.
    GESPEICHERT_TEIL = "gespeichert_teil"


@dataclass
class Vorschlag:
    """Ein Vorschlag für einen Feldwert.

    ``abgeleitet`` steht, wenn der Wert die **Zerlegung** eines Anlagen-
    Gesamtwerts ist und keine Gerätemessung (#352, ``ABGELEITET_*`` aus
    ``services/provenance.py``). Der Client gibt die Marke beim Speichern
    zurück, damit die Provenance den Unterschied behält — die Beschreibung
    allein zu parsen wäre ein Wortlaut-Vertrag und würde beim ersten
    Text-Feinschliff still brechen.
    """
    wert: float
    quelle: VorschlagQuelle
    konfidenz: int  # 0-100
    beschreibung: str
    details: Optional[dict] = None
    abgeleitet: Optional[str] = None
    #: N-843: die Rechnung eines ``berechnung``-Vorschlags (``vorschlag_vorgabe.RECHNUNG_*``) — mit der Quelle entscheidet
    #: sie, ob der Vorschlag als Vorgabewert ins leere Feld kommt (``vorschlag_vorgabe.VORGABE_IM_FELD``).
    rechnung: Optional[str] = None


@dataclass
class PlausibilitaetsWarnung:
    """Eine Plausibilitätswarnung."""
    typ: str  # negativ, zu_hoch, zu_niedrig, sensor_unavailable
    schwere: str  # error, warning, info
    meldung: str
    details: Optional[dict] = None


def _arbeitszahl(feld: str, params: dict) -> Optional[float]:
    """Die Arbeitszahl des Wärme-Vorschlags je Feld und Effizienz-Modus — oder `None` (RF-84, aus `_wp_vorschlaege`)."""
    # Effizienz-Modus prüfen
    modus = params.get("effizienz_modus", "gesamt_jaz")

    cop = None
    if feld == "waerme_kwh":
        # N-391: **eine Gesamtwärme braucht eine Gesamt-Arbeitszahl.**
        # Die getrennten Werte (`scop_*`/`cop_*`) gelten je Funktion
        # — einen davon auf den Gesamtstrom anzuwenden ergäbe eine
        # Menge, die keine Funktion beschreibt. Fehlt die gepflegte
        # JAZ, gibt es hier keinen Vorschlag statt eines falschen.
        cop = params.get("jaz")
    elif modus == "gesamt_jaz":
        cop = params.get("jaz")
    elif modus == "scop":
        if feld == "heizenergie_kwh":
            cop = params.get("scop_heizung")
        else:
            cop = params.get("scop_warmwasser")
    elif modus == "getrennte_cops":
        if feld == "heizenergie_kwh":
            cop = params.get("cop_heizung")
        else:
            cop = params.get("cop_warmwasser")
    return cop


class VorschlagService:
    """Generiert intelligente Vorschläge für Monatsdaten."""

    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_vorschlaege(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int] = None,
    ) -> list[Vorschlag]:
        """
        Generiert Vorschläge für ein Feld.

        Args:
            anlage_id: ID der Anlage
            feld: Feldname (z.B. "einspeisung_kwh", "pv_erzeugung_kwh")
            jahr: Jahr
            monat: Monat
            investition_id: Optional - ID der Investition

        Returns:
            Liste von Vorschlägen, sortiert nach Konfidenz
        """
        vorschlaege: list[Vorschlag] = []

        # ⛔ Ein STAND hat keine Schätzung aus der Historie (#377 Zählerstand,
        # #407 Tachostand): der Vormonat ist sein ANFANG, nicht sein Wert, ein
        # Vorjahr sagt nichts, ein Mittelwert ist Unsinn. Bis 05.09.2026 stand
        # der Vormonats-Stand hier als Vorschlag mit Konfidenz 80 — im Formular
        # vorbelegt, hätte ein Klick eine Differenz von 0 gespeichert. Für einen
        # Stand gibt es genau zwei Quellen: den mitgeschriebenen Sensorstand
        # (`views.py`, Quelle ZAEHLERSTAND) und die Hand.
        #
        # ⛔ Ein WETTERWERT ebenso, aus der anderen Richtung (#395 Punkt 1,
        # 29.09.2026): er ist die Messung eines ANDEREN Monats, keine Schätzung
        # für diesen. Beim Stand ist der Vormonat der Anfang des Werts, hier ist
        # er schlicht ein fremder Wert — Vormonat, Vorjahr und Ø 12 Monate
        # entfallen alle drei.
        #
        # Und es blieb nicht bei einem Vorschlag: das Monatsformular belegte
        # damit jedes leere Wetterfeld vor, und beide Speicherwege stempeln jedes
        # gesendete Feld `manual:form` (MANUAL, „Niemals von Maschine
        # überschreiben", FrodoVDR #251). Ein Wert, den niemand getippt hat, war
        # damit gegen jede externe Quelle verriegelt — an einer echten Anlage
        # 4 von 38 Monatspaaren in BEIDEN Wetterfeldern identisch.
        #
        # Es kostet nichts, denn die Quelle ist einen Klick entfernt: das Feld
        # bleibt leer, der Wetter-Knopf sieht wieder eine LÜCKE (er füllt seit
        # N-426 nur noch Lücken) und der nächtliche Lückenschluss erledigt den
        # Rest ohne Klick.
        #
        # ⚠ Die Wärmepumpen-Rechnung DARUNTER bleibt unberührt: sie hängt an
        # `investition_id` und rührt kein Basisfeld an.
        if not ist_stand_feld(feld) and not ist_wetter_feld(feld):
            # 1. Vormonat
            vormonat = await self._get_vormonat_wert(
                anlage_id, feld, jahr, monat, investition_id
            )
            if vormonat is not None:
                vorschlaege.append(Vorschlag(
                    wert=vormonat,
                    quelle=VorschlagQuelle.VORMONAT,
                    konfidenz=80,
                    beschreibung=f"Wert vom Vormonat",
                ))

            # 2. Vorjahr gleicher Monat
            vorjahr = await self._get_vorjahr_wert(
                anlage_id, feld, jahr, monat, investition_id
            )
            if vorjahr is not None:
                vorschlaege.append(Vorschlag(
                    wert=vorjahr,
                    quelle=VorschlagQuelle.VORJAHR,
                    konfidenz=70,
                    beschreibung=f"Wert vom {monat:02d}/{jahr-1}",
                ))

            # 3. Durchschnitt letzte 12 Monate
            durchschnitt = await self._get_durchschnitt(
                anlage_id, feld, jahr, monat, investition_id
            )
            if durchschnitt is not None:
                vorschlaege.append(Vorschlag(
                    wert=durchschnitt,
                    quelle=VorschlagQuelle.DURCHSCHNITT,
                    konfidenz=50,
                    beschreibung="Ø letzte 12 Monate",
                ))

        # 4. Berechnungen für spezielle Felder
        if investition_id:
            berechnungen = await self._get_berechnete_werte(
                anlage_id, feld, jahr, monat, investition_id
            )
            vorschlaege.extend(berechnungen)

        # Nach Konfidenz sortieren
        vorschlaege.sort(key=lambda v: v.konfidenz, reverse=True)

        return vorschlaege

    async def vormonat_wert(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int],
    ) -> Optional[float]:
        """Der gespeicherte Wert des Vormonats — für ein Stand-Feld sein ANFANG.

        Öffentlich, weil der Monatsabschluss-Status ihn je Stand-Feld mitliefert
        (`FeldStatus.stand_vormonat`, #407): der Client zeigt daraus die Differenz
        live, während der Anwender den Stand tippt.
        """
        return await self._get_vormonat_wert(anlage_id, feld, jahr, monat, investition_id)

    async def _get_vormonat_wert(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int],
    ) -> Optional[float]:
        """Holt Wert vom Vormonat."""
        # Vormonat berechnen
        if monat == 1:
            vm_jahr, vm_monat = jahr - 1, 12
        else:
            vm_jahr, vm_monat = jahr, monat - 1

        return await self._get_feld_wert(
            anlage_id, feld, vm_jahr, vm_monat, investition_id
        )

    async def _get_vorjahr_wert(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int],
    ) -> Optional[float]:
        """Holt Wert vom gleichen Monat im Vorjahr."""
        return await self._get_feld_wert(
            anlage_id, feld, jahr - 1, monat, investition_id
        )

    async def _get_durchschnitt(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int],
    ) -> Optional[float]:
        """Berechnet Durchschnitt der letzten 12 Monate."""
        werte: list[float] = []

        # 12 Monate zurückgehen
        current_jahr, current_monat = jahr, monat
        for _ in range(12):
            # Einen Monat zurück
            if current_monat == 1:
                current_jahr -= 1
                current_monat = 12
            else:
                current_monat -= 1

            wert = await self._get_feld_wert(
                anlage_id, feld, current_jahr, current_monat, investition_id
            )
            if wert is not None:
                werte.append(wert)

        if len(werte) >= 3:  # Mindestens 3 Werte für sinnvollen Durchschnitt
            return round(sum(werte) / len(werte), 2)
        return None

    async def _get_imd_daten(
        self, jahr: int, monat: int, investition_id: int,
    ) -> dict:
        """Die `verbrauch_daten` eines Geräts für diesen Monat — oder ``{}``.

        Der Wärme-Vorschlag braucht die ganze Zeile (welche Ströme sind belegt?),
        nicht einen einzelnen Wert; `_get_feld_wert` einmal je Kandidat zu rufen
        wäre fünf Abfragen für eine Frage.
        """
        result = await self.db.execute(
            select(InvestitionMonatsdaten)
            .where(and_(
                InvestitionMonatsdaten.investition_id == investition_id,
                InvestitionMonatsdaten.jahr == jahr,
                InvestitionMonatsdaten.monat == monat,
            ))
        )
        imd = result.scalar_one_or_none()
        return dict(imd.verbrauch_daten or {}) if imd else {}

    async def _get_feld_wert(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: Optional[int],
    ) -> Optional[float]:
        """Holt einen einzelnen Feldwert aus der DB."""
        if investition_id:
            # InvestitionMonatsdaten
            result = await self.db.execute(
                select(InvestitionMonatsdaten)
                .where(and_(
                    InvestitionMonatsdaten.investition_id == investition_id,
                    InvestitionMonatsdaten.jahr == jahr,
                    InvestitionMonatsdaten.monat == monat,
                ))
            )
            imd = result.scalar_one_or_none()
            if imd and imd.verbrauch_daten:
                return imd.verbrauch_daten.get(feld)
        else:
            # Monatsdaten
            result = await self.db.execute(
                select(Monatsdaten)
                .where(and_(
                    Monatsdaten.anlage_id == anlage_id,
                    Monatsdaten.jahr == jahr,
                    Monatsdaten.monat == monat,
                ))
            )
            md = result.scalar_one_or_none()
            if md:
                return getattr(md, feld, None)

        return None

    async def _get_berechnete_werte(
        self,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: int,
    ) -> list[Vorschlag]:
        """Generiert berechnete Vorschläge basierend auf Investitions-Parametern.

        Form (RF-84, 5.11.2026): Orchestrator — Investition laden, dann die drei
        Phasen in der Reihenfolge des Bestands: `_wp_vorschlaege` (Wärme × JAZ
        über `_arbeitszahl`, Gesamtstrom = Heizen + WW), `_speicher_ladepreis`
        (stundengewichteter Ø-Ladepreis), `_eauto_km` (Tachostand,
        Jahresfahrleistung ÷ 12). Jede Phase prüft Typ und Feld selbst.
        """
        vorschlaege: list[Vorschlag] = []

        # Investition laden
        result = await self.db.execute(
            select(Investition).where(Investition.id == investition_id)
        )
        inv = result.scalar_one_or_none()
        if not inv:
            return vorschlaege

        params = inv.parameter or {}

        vorschlaege.extend(await self._wp_vorschlaege(inv, params, anlage_id, feld, jahr, monat, investition_id))
        vorschlaege.extend(await self._speicher_ladepreis(inv, anlage_id, feld, jahr, monat))
        vorschlaege.extend(await self._eauto_km(inv, params, anlage_id, feld, jahr, monat, investition_id))

        return vorschlaege

    async def _wp_vorschlaege(
        self,
        inv: Investition,
        params: dict,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: int,
    ) -> list[Vorschlag]:
        """Wärmepumpe: Wärme-Schätzung Strom × Arbeitszahl (B1, N-391) und Gesamtstrom = Heizen + WW."""
        vorschlaege: list[Vorschlag] = []

        # Wärmepumpe: Heiz-/Warmwasserwärme als SCHÄTZUNG aus Strom × JAZ.
        #
        # B1 (05.09.2026, SOLL Wärme/Klima §6 F2–F5): Die Basis kommt aus dem
        # Layer (`core/berechnungen/waerme_vorschlag.py`) — Strom DERSELBEN
        # Funktion, sonst kein Vorschlag —, und der Vorschlag trägt die Marke
        # `REGEL_JAZ_VORSCHLAG`, die der Client beim Übernehmen zurückmeldet.
        # Bis dahin: beide Felder aus dem Gesamtstrom (Doppelzählung an F2),
        # Kühlstrom als Heizwärme (dietmar1968, 889 kWh), keine Marke (die
        # Arbeitszahl gab die gepflegte JAZ zurück).
        if inv.typ == "waermepumpe" and feld in WAERME_FELDER:
            daten = await self._get_imd_daten(jahr, monat, investition_id)
            basis = strom_basis_fuer_waerme_vorschlag(feld, daten, params)

            if basis is not None:
                cop = _arbeitszahl(feld, params)

                if cop:
                    berechneter_wert = round(basis.strom_kwh * cop, 1)
                    vorschlaege.append(Vorschlag(
                        wert=berechneter_wert,
                        quelle=VorschlagQuelle.BERECHNUNG,
                        konfidenz=60,
                        beschreibung=(
                            f"Geschätzt: {basis.strom_kwh:.0f} kWh ({basis.label}) "
                            f"× JAZ {cop} — keine Messung"
                        ),
                        details={
                            "stromverbrauch": basis.strom_kwh, "cop": cop,
                            "basis": basis.label, "sprosse": basis.sprosse,
                        },
                        abgeleitet=REGEL_JAZ_VORSCHLAG,
                        rechnung=RECHNUNG_WAERME_JAZ,
                    ))

        # Wärmepumpe: Gesamtstrom als Summe der getrennten Werte
        if inv.typ == "waermepumpe" and feld == "stromverbrauch_kwh" and params.get("getrennte_strommessung"):
            strom_h = await self._get_feld_wert(anlage_id, "strom_heizen_kwh", jahr, monat, investition_id)
            strom_w = await self._get_feld_wert(anlage_id, "strom_warmwasser_kwh", jahr, monat, investition_id)
            if strom_h is not None and strom_w is not None:
                vorschlaege.append(Vorschlag(
                    wert=round(strom_h + strom_w, 1),
                    quelle=VorschlagQuelle.BERECHNUNG,
                    konfidenz=95,
                    beschreibung=f"Summe: {strom_h:.0f} (Heizen) + {strom_w:.0f} (WW)",
                    details={"strom_heizen": strom_h, "strom_warmwasser": strom_w},
                    rechnung=RECHNUNG_WP_STROM_SUMME,
                ))

        return vorschlaege

    async def _speicher_ladepreis(
        self,
        inv: Investition,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
    ) -> list[Vorschlag]:
        """Speicher: Ø-Ladepreis der Netzladung aus der Strompreis-Mitschrift (Konfidenz 90 belastbar, sonst 55)."""
        vorschlaege: list[Vorschlag] = []

        # Speicher: Ø-Ladepreis der Netzladung stundengewichtet aus der
        # Strompreis-Mitschrift (#264 Etappe C) — R15-2 (Rainer): errechneter
        # Vorschlag statt reiner Handeingabe; bei Rechnungserhalt überschreibbar.
        if inv.typ == "speicher" and feld == "speicher_ladepreis_cent":
            from calendar import monthrange
            from backend.services.speicher_wirtschaftlichkeit import (
                berechne_effektiver_ladepreis,
            )
            try:
                eff = await berechne_effektiver_ladepreis(
                    self.db, anlage_id=anlage_id,
                    von=date(jahr, monat, 1),
                    bis=date(jahr, monat, monthrange(jahr, monat)[1]),
                )
                if eff.effektiver_ladepreis_cent is not None:
                    belastbar = eff.quelle in ("dyn-tarif", "boersenpreis")
                    abdeckung = round(eff.abdeckung_prozent) if eff.abdeckung_prozent is not None else None
                    vorschlaege.append(Vorschlag(
                        wert=round(eff.effektiver_ladepreis_cent, 2),
                        quelle=VorschlagQuelle.BERECHNUNG,
                        # Über den Vormonat-Vorschlag (80), wenn belastbar —
                        # der Wert ist aus den ECHTEN Netzlade-Stunden gewichtet.
                        konfidenz=90 if belastbar else 55,
                        beschreibung=(
                            "Stundengewichtet aus Netzladung × Strompreis-Mitschrift"
                            + (f" ({abdeckung} % Abdeckung)" if abdeckung is not None and not belastbar else "")
                        ),
                        details={"quelle": eff.quelle},
                        rechnung=RECHNUNG_LADEPREIS_BELASTBAR if belastbar else RECHNUNG_LADEPREIS_DUENN,
                    ))
            except Exception:  # noqa: BLE001 — Vorschlag ist optional, Wizard darf nie daran sterben
                pass

        return vorschlaege

    async def _eauto_km(
        self,
        inv: Investition,
        params: dict,
        anlage_id: int,
        feld: str,
        jahr: int,
        monat: int,
        investition_id: int,
    ) -> list[Vorschlag]:
        """E-Auto: gefahrene km aus dem Tachostand (#407) und aus der Jahresfahrleistung ÷ 12.

        E-19 Satz 5 (Stufe 2b): beim Plug-in-Hybrid kein Vorschlag «Aus Tachostand» — der Tachostand zählt alle
        Kilometer, das Feld meint die elektrisch gefahrenen. E-16 (Nachbesserung 2b, Master 15.12.2026): beim Hybrid auch
        kein Vorschlag aus der Jahresfahrleistung — eine Jahreszahl ÷ 12 ist eine Schätzung der Monats-Kilometer, und bei
        einem bestehenden Hybrid steht dort noch die Gesamt-Fahrleistung. Ein Gastfahrzeug führt keine km (E-15): kein
        Vorschlag."""
        vorschlaege: list[Vorschlag] = []
        if inv.typ == "e-auto" and ist_gastfahrzeug(params):
            return vorschlaege
        hybrid = inv.typ == "e-auto" and ist_plug_in_hybrid(params)

        # #407 (8ear): gefahrene km aus dem TACHOSTAND — Ende − Anfang, das
        # Zählerstand-Modell aus #377. Nur wenn beide Stände da sind und der
        # Zähler nicht rückwärts lief: sonst KEIN Vorschlag statt eines falschen
        # (dieselbe Regel wie die MQTT-Reihe, #396). Konfidenz 95 — der Wert ist
        # eine Rechnung auf zwei abgelesenen Zahlen, keine Schätzung.
        if inv.typ == "e-auto" and feld == "km_gefahren" and not hybrid:
            stand = await self._get_feld_wert(
                anlage_id, "km_stand", jahr, monat, investition_id
            )
            anfang = await self._get_vormonat_wert(
                anlage_id, "km_stand", jahr, monat, investition_id
            )
            if stand is not None and anfang is not None and stand >= anfang:
                vorschlaege.append(Vorschlag(
                    wert=round(stand - anfang, 0),
                    quelle=VorschlagQuelle.BERECHNUNG,
                    konfidenz=95,
                    beschreibung=f"Aus Tachostand: {stand:.0f} − {anfang:.0f} km (Vormonat)",
                    details={"km_stand": stand, "km_stand_vormonat": anfang},
                    rechnung=RECHNUNG_KM_TACHOSTAND,
                ))

        # E-Auto: km aus Jahresfahrleistung (nicht beim Plug-in-Hybrid, E-16)
        if inv.typ == "e-auto" and feld == "km_gefahren" and not hybrid:
            jahresfahrleistung = params.get("jahresfahrleistung_km")
            if jahresfahrleistung:
                monats_km = round(jahresfahrleistung / 12, 0)
                vorschlaege.append(Vorschlag(
                    wert=monats_km,
                    quelle=VorschlagQuelle.PARAMETER,
                    konfidenz=30,
                    beschreibung=f"Aus Jahresfahrleistung: {jahresfahrleistung:.0f} km ÷ 12",
                    details={"jahresfahrleistung": jahresfahrleistung}
                ))

        return vorschlaege

    async def pruefe_plausibilitaet(
        self,
        anlage_id: int,
        feld: str,
        wert: float,
        jahr: int,
        monat: int,
        investition_id: Optional[int] = None,
    ) -> list[PlausibilitaetsWarnung]:
        """
        Prüft einen Wert auf Plausibilität.

        Args:
            anlage_id: ID der Anlage
            feld: Feldname
            wert: Zu prüfender Wert
            jahr: Jahr
            monat: Monat
            investition_id: Optional - ID der Investition

        Returns:
            Liste von Warnungen
        """
        warnungen: list[PlausibilitaetsWarnung] = []

        # 0. Ein STAND (#377/#407) hat genau eine Plausibilität: er läuft nicht
        # rückwärts. Die Mengen-Prüfungen darunter (Vorjahr ±, Null-Wert) sind
        # für ihn sinnlos — ein Tachostand liegt IMMER über dem Vorjahr.
        if ist_stand_feld(feld):
            anfang = await self._get_vormonat_wert(
                anlage_id, feld, jahr, monat, investition_id
            )
            if anfang is not None and wert < anfang:
                warnungen.append(PlausibilitaetsWarnung(
                    typ="zu_niedrig",
                    schwere="warning",
                    meldung=(
                        f"Stand liegt unter dem des Vormonats ({anfang:.0f}) — ein Zähler "
                        "läuft nicht rückwärts. Ist das Gerät gewechselt, beginnt die Reihe hier neu."
                    ),
                    details={"vormonat_wert": anfang},
                ))
            return warnungen

        # 1. Negativwert prüfen (für Energiezähler)
        if wert < 0 and feld.endswith("_kwh"):
            warnungen.append(PlausibilitaetsWarnung(
                typ="negativ",
                schwere="error",
                meldung="Wert darf nicht negativ sein (Zähler kann nicht rückwärts laufen)",
            ))

        # 2. Vergleich mit Vorjahr
        vorjahr = await self._get_vorjahr_wert(
            anlage_id, feld, jahr, monat, investition_id
        )
        if vorjahr and vorjahr > 0:
            abweichung = (wert - vorjahr) / vorjahr * 100
            if abweichung > 100:  # Mehr als doppelt so viel
                warnungen.append(PlausibilitaetsWarnung(
                    typ="zu_hoch",
                    schwere="warning",
                    meldung=f"Deutlich höher als Vorjahr (+{abweichung:.0f}%)",
                    details={"vorjahr_wert": vorjahr, "abweichung_prozent": abweichung}
                ))
            elif abweichung < -50:  # Weniger als halb so viel
                warnungen.append(PlausibilitaetsWarnung(
                    typ="zu_niedrig",
                    schwere="warning",
                    meldung=f"Deutlich niedriger als Vorjahr ({abweichung:.0f}%)",
                    details={"vorjahr_wert": vorjahr, "abweichung_prozent": abweichung}
                ))

        # 3. Null-Wert bei üblicherweise gefüllten Feldern
        if wert == 0 and feld in ["einspeisung_kwh", "netzbezug_kwh", "pv_erzeugung_kwh"]:
            vormonat = await self._get_vormonat_wert(
                anlage_id, feld, jahr, monat, investition_id
            )
            if vormonat and vormonat > 100:  # Im Vormonat war was da
                warnungen.append(PlausibilitaetsWarnung(
                    typ="zu_niedrig",
                    schwere="info",
                    meldung=f"Wert ist 0, aber im Vormonat waren es {vormonat:.0f} kWh",
                    details={"vormonat_wert": vormonat}
                ))

        return warnungen
