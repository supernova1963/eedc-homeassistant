"""Speicher- und V2H-Wirtschaftlichkeit — DB-gebundene Rekonstruktionen.

Pure/DB-Split (Schläfer-Abbau Block 4): die **reinen** Spread-/Aggregat-
Funktionen leben jetzt im Berechnungs-Layer
(`backend.core.berechnungen.speicher_wirtschaftlichkeit`, ADR-001). Dieses
Service-Modul behält nur die Funktionen mit DB-I/O (`AsyncSession`,
`db.execute`, `TagesEnergieProfil`-Queries) und re-exportiert die reinen
Symbole für Bestands-Caller (Backward-Compat).

Etappe C (Issue #264): Stundengranularer effektiver Ladepreis aus
`TagesEnergieProfil` (Tibber/aWATTar-Setups bekommen den echten
Mittel-Ladepreis aus den HA-LTS-Stundenwerten), plus SoC-korrigierte
IST-Wirkungsgrad-Bilanz (löst den 110%-Effekt bei Voll-zu-Leer-
Übergängen über die Monatsgrenze).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any, Iterable, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.berechnungen.slot_konvention import forward_werte_je_backward_zeile
from backend.core.berechnungen.speicher import netz_ladung_stunde_kwh
from backend.core.berechnungen.speicher_wirkungsgrad import speicher_wirkungsgrad
from backend.models.tages_energie_profil import TagesEnergieProfil

# Re-Export der reinen Funktionen/Typen/Konstanten aus dem Berechnungs-Layer.
# Bestands-Caller importieren weiter aus diesem Service-Modul; SoT ist
# `core.berechnungen.speicher_wirtschaftlichkeit` (Pure/DB-Split Block 4).
from backend.core.berechnungen.preis_reihe import ist_dynamisch
from backend.core.berechnungen.speicher_wirtschaftlichkeit import (  # noqa: F401
    ETA_DEGRADATION_SCHWELLE_PROZENTPUNKTE,
    SOC_DRIFT_SCHWELLE_PROZENTPUNKTE,
    SPEICHER_IST_MIN_MONATE,
    SpeicherErsparnisErgebnis,
    SpeicherIstAggregat,
    GRUND_MONAT_OHNE_WERT,
    GRUND_ZU_WENIG_MONATE,
    aggregiere_speicher_ist,
    speicher_ist_mit_grund,  # A7: derselbe Lauf, plus der Grund
    berechne_speicher_ersparnis,
    berechne_v2h_ersparnis,
    ist_eta_degradation_alarm,
    ist_soc_drift_signifikant,
)

logger = logging.getLogger(__name__)


# Mindest-Abdeckung Stunden-mit-Preis im TEP-Fenster, damit der
# stundengewichtete Ø-Ladepreis als belastbar gilt. Darunter signalisiert
# der Helper `quelle="datenbasis-zu-duenn"` und der Caller (UI) zeigt den
# Param-Wert mit Hinweis-Badge — kein silentes Ausblenden.
LADEPREIS_STUNDEN_ABDECKUNG_MIN: float = 0.80

#: Lade-Hinweis für `stunden_der_tage` (HA-Bauform S5-R1): die Spalten des effektiven Ladepreises.
_LADEPREIS_FELDER = ("batterie_kw", "netzbezug_kw", "strompreis_cent", "boersenpreis_cent")

# Mindest-Fenster (Monate) Inv-Monatsdaten für die η-IST-Berechnung über
# rein quotienten-basierte Aggregation. Unter dieser Schwelle wird die
# SoC-Korrektur benötigt, sonst ist das Monats-η unzuverlässig.
WIRKUNGSGRAD_FENSTER_MONATE_MIN: int = 6


# ============================================================================
# Etappe C (Issue #264): Stundengranulare Ladepreis-Rekonstruktion aus TEP
# ============================================================================


@dataclass
class EffektiverLadepreisErgebnis:
    """Stundengewichteter Ø-Ladepreis für Speicher-Netzladung.

    Etappe C1 (Issue #264 Diskussion): Helper liefert immer ein Ergebnis —
    kein silentes None mehr. `quelle` macht für das Frontend transparent,
    woher der Wert kommt bzw. warum keiner verfügbar ist:

    - `"dyn-tarif"`: Endkundenpreis aus dem HA-Sensor (z. B. Tibber) —
      mindestens eine Stunde hatte `strompreis_cent`. Belastbarster Wert.
    - `"boersenpreis"`: EPEX Day-Ahead aus aWATTar-API — nur bei ausdrücklich
      dynamischem Tarif ohne zugeordneten Preis-Sensor. Tarif-Aufschläge
      fehlen, aber stündliche Verteilung.
    - `"kein-dyn-tarif"`: Netzladung vorhanden, aber kein Endkundenpreis je
      Stunde und kein dynamischer Tarif — bei einem Festpreis ist der
      stündliche Ladepreis keine sinnvolle Größe. `effektiver_ladepreis_cent`
      ist `None`; die Kosten rechnet der Aufrufer mit dem IMD-Ø bzw. dem
      Arbeitspreis (Forum simon42 #89667/56).
    - `"datenbasis-zu-duenn"`: TEP-Stunden vorhanden, aber Preis-Abdeckung
      unter `LADEPREIS_STUNDEN_ABDECKUNG_MIN`. Wert wird trotzdem geliefert,
      darf vom Caller aber nur informativ behandelt werden — das UI zeigt
      Param-Wert plus „Datenbasis zu dünn (m % Abdeckung)"-Badge.
    - `"keine-netzladung"`: TEP-Stunden vorhanden, aber gar keine Netz-Lade-
      Stunde (Speicher rein PV-geladen oder nur entladen). Kein Ladepreis
      ermittelbar — UI zeigt KPI-Box mit Hinweis.
    - `"erfassungsluecke"` (N-799 F5): keine Netz-Lade-Stunde **außerhalb** gebündelter Zeilen, aber eine gebündelte
      Zeile (Lücke, Nachtrag eines Erfassungs-Stillstands) trug Ladung bei Netzbezug — ob und zu welchem Preis aus dem
      Netz geladen wurde, ist nicht bestimmbar. Nicht «keine Netzladung».
    - `"keine-tep-daten"`: keine TEP-Zeilen im Zeitraum (Anlage frisch
      installiert, HA-LTS noch nicht aggregiert). `effektiver_ladepreis_cent`
      ist `None`; UI fällt auf Param-Wert oder blendet KPI aus.
    """
    quelle: str
    # None bei `"keine-netzladung"` und `"keine-tep-daten"` — UI muss damit
    # umgehen können.
    effektiver_ladepreis_cent: Optional[float]
    netz_lade_kwh: float
    netzlade_stunden_mit_preis: int
    netzlade_stunden_gesamt: int  # Stunden mit echter Netz-Ladung (mit/ohne Preis)
    stunden_gesamt_im_fenster: int  # alle TEP-Stunden im Fenster (Diagnose)

    # ── Die Entladeseite (SOLL Flex-Tarife P-5, 17.09.2026) ────────────────
    #
    # ⭐ **Warum sie HIER wohnt und nicht in einem eigenen Helper.** Die
    # Abfrage oben liest bereits jede Stundenzeile mit ``batterie_kw IS NOT
    # NULL`` im Zeitraum — also genau die Zeilen, aus denen sich auch der
    # Entladewert bildet. Ein zweiter Helper wäre ein zweiter Durchgang über
    # dieselben zehntausende Zeilen; über die Lebensdauer eines Speichers ist
    # dieser Lauf laut #333 ohnehin der Hauptkostenfaktor des Dashboards.
    # **So kostet die Entladeseite keine einzige zusätzliche Abfrage.**
    #
    # Fachlich gehören beide ohnehin zusammen: Ein Spread ist eine Differenz,
    # und nach **P-5** müssen beide Seiten dieselbe Auflösung und dieselbe
    # Quelle haben. Sie in zwei Helpern zu bilden wäre genau die Trennung, die
    # den Fehler erst möglich gemacht hat.
    #: Der mit der **Entladung** gewichtete Ø-Preis der Entladestunden — der
    #: vermiedene Bezugspreis. ``None``, wenn keine Entladestunde einen Preis
    #: trägt.
    entladewert_cent: Optional[float] = None
    #: Entladene kWh, die in ``entladewert_cent`` eingegangen sind.
    entladung_kwh_mit_preis: float = 0.0
    #: Alle entladenen kWh im Fenster (mit und ohne Preis) — für die
    #: Abdeckung **nach Menge** (A-1).
    entladung_kwh_gesamt: float = 0.0

    @property
    def abdeckung_prozent(self) -> float:
        """Anteil der Netzlade-Stunden mit Preis (0..100). Diagnose-Wert
        für das Frontend-Badge bei `quelle="datenbasis-zu-duenn"`."""
        if self.netzlade_stunden_gesamt <= 0:
            return 0.0
        return self.netzlade_stunden_mit_preis / self.netzlade_stunden_gesamt * 100.0


async def berechne_effektiver_ladepreis(
    db: AsyncSession,
    *,
    anlage_id: int,
    von: date,
    bis: date,
) -> EffektiverLadepreisErgebnis:
    """Rekonstruiert den stundengewichteten Ø-Ladepreis der Netzladung.

    Iteriert die TEP-Stundenzeilen im Zeitraum [von, bis] und summiert pro
    Ladestunde:

        ladung_kwh_h = max(0, -batterie_kw_h)        # nur Ladung
        netz_kwh_h   = max(0, netzbezug_kw_h)        # Netzbezug der Stunde
        netz_lade_h  = min(ladung_kwh_h, netz_kwh_h) # NICHT aus PV-Überschuss
        preis_h      = strompreis_cent_h or boersenpreis_cent_h*
        kosten_h     = netz_lade_h × preis_h / 100

    \\* Der Börsenpreis-Ersatz gilt **nur bei ausdrücklich dynamischem Tarif**
    (`Strompreis.vertragsart == "dynamisch"`, Verwendung `allgemein`). Dort ist
    er ein Näherungswert mit richtiger Stundenform und fehlenden Aufschlägen.
    Bei jedem anderen Tarif ist er schlicht der falsche Preis: EPEX ≈ 6 ct
    gegen einen Festpreis von 28,67 ct — gemeldet als Forum simon42 #89667/56
    (MartyBr), Kachel „Batterieladung Netz". Die Regel steht bereits in
    `strompreis_aggregator.py`: „Börsenpreis ist kein Endkundenpreis"; der
    verbrauchsgewichtete Ø-Bezugspreis hält sich daran, diese Kette tat es
    nicht. Ohne dynamischen Tarif liefert der Helper deshalb `None` und die
    Preis-Kette in `berechne_netzladung_kosten` fällt auf den IMD-Ø der
    Handeingabe bzw. den Arbeitspreis durch — beides Preise, die der Anwender
    wirklich zahlt.

    Bewusst **positive Evidenz** statt `vertragsart == "fix"`: das Feld ist ein
    optionales Dropdown („Bitte wählen"), leer ist der Normalfall. Eine Regel
    auf `"fix"` würde die Mehrheit der Festpreis-Anlagen nicht erreichen.

    Liefert immer ein Ergebnis (Etappe C1) — die `quelle` sagt, was draus
    folgt: Werte mit Quelle `dyn-tarif`/`boersenpreis` sind belastbar,
    `datenbasis-zu-duenn`/`kein-dyn-tarif`/`keine-netzladung`/`keine-tep-daten`
    sind informativ für das UI-Badge.
    """
    # Tarifart EINMAL vorab (Stichtag = Fensterbeginn; eedc rechnet Monate mit
    # einem Preis). SoT-Helper statt eigener Query — er kennt die Verwendungs-
    # Trennung allgemein/waermepumpe/wallbox. Die Speicher-Netzladung läuft über
    # den Haushaltszähler, also `allgemein`.
    from backend.api.routes.strompreise import lade_tarife_fuer_anlage

    tarife = await lade_tarife_fuer_anlage(db, anlage_id, von)
    allgemein_tarif = tarife.get("allgemein")
    hat_dyn_tarif = ist_dynamisch(allgemein_tarif)
    # Spalten-Projektion statt voller ORM-Zeilen: der Helper braucht nur diese
    # wenigen skalaren Spalten. Volle TEP-Objekte würden pro Zeile zwei
    # JSON-Spalten (komponenten + source_provenance) deserialisieren — bei
    # mehrjährigen Anlagen sind das zehntausende Stundenzeilen und der
    # Hauptkostenfaktor des Speicher-Dashboards (#333).
    #
    # ⭐ **N-387: der Preis kommt aus der Vorzeile.** `batterie_kw`/`netzbezug_kw`
    # der Zeile `s` liegen backward (`[s-1, s)`), `strompreis_cent`/
    # `boersenpreis_cent` derselben Zeile forward (`[s, s+1)`) — die Netzladung
    # einer Stunde zahlte damit den Preis der Nachbarstunde.
    # ⛔ **Deshalb steht der Filter `batterie_kw IS NOT NULL` jetzt in Python
    # und nicht mehr in SQL**: eine Zeile ohne Batteriewert ist zwar keine
    # Lade-/Entladestunde, aber sie kann die **Preiszeile** der Stunde danach
    # sein. In SQL gefiltert verschwände ihr Preis still.
    # Das Fenster beginnt einen Tag früher, damit die Zeile 0 des ersten Tages
    # ihren Preis bekommt; diese Vorzeilen zählen selbst nicht mit.
    # ⭐ HA-Bauform S5 (S5-R1): die Zeilen aus `stunden_der_tage` — an einem Kanal-Tag die Mischzeilen (Kanal-Mengen,
    # Preis zeilengleich, `raster = "beginn"` ⇒ `forward_werte_je_backward_zeile` paart sie zeilengleich), sonst die
    # Stundenzeile wie bisher (Spalten-Projektion, keine JSON-Spalte außer `spannen`).
    from backend.services.energie_profil.kanal_stunden import stunden_der_tage

    alle = await stunden_der_tage(db, anlage_id, von - timedelta(days=1), bis, felder=_LADEPREIS_FELDER)
    strom_gepaart = forward_werte_je_backward_zeile(alle, "strompreis_cent")
    boerse_gepaart = forward_werte_je_backward_zeile(alle, "boersenpreis_cent")
    # Zählerlücken wie HA (§2): eine Zeile, deren Batterie- oder Netzbezug-Menge
    # mehr als eine reale Stunde trägt, ist keine Lade-/Entladestunde — sie
    # zählt hier wie ein fehlender Batteriewert (Stunden-Paarung Ladung ×
    # Netzbezug × Preis wäre über n Stunden eine Behauptung).
    from backend.core.berechnungen.spannen import zeile_gebuendelt

    rows = [
        (z, sp, bp) for z, sp, bp in zip(alle, strom_gepaart, boerse_gepaart)
        if z.datum >= von and z.batterie_kw is not None
        and not zeile_gebuendelt(z, "batterie") and not zeile_gebuendelt(z, "netzbezug")
    ]
    # N-799 F5: trug eine ausgelassene gebündelte Zeile Ladung bei Netzbezug, ist «keine Netzladung» nicht belegt.
    luecke_mit_netzladung = any(
        z.datum >= von and z.batterie_kw is not None and z.batterie_kw < 0
        and (zeile_gebuendelt(z, "batterie") or zeile_gebuendelt(z, "netzbezug"))
        and netz_ladung_stunde_kwh(-z.batterie_kw, z.netzbezug_kw) > 0
        for z in alle
    )

    if not rows:
        return EffektiverLadepreisErgebnis(
            quelle="erfassungsluecke" if luecke_mit_netzladung else "keine-tep-daten",
            effektiver_ladepreis_cent=None,
            netz_lade_kwh=0.0,
            netzlade_stunden_mit_preis=0,
            netzlade_stunden_gesamt=0,
            stunden_gesamt_im_fenster=0,
        )

    netz_lade_summe = 0.0
    kosten_summe = 0.0
    entlade_summe = 0.0          # kWh mit Preis
    entlade_wert_summe = 0.0     # ct·kWh
    entlade_summe_gesamt = 0.0   # kWh mit und ohne Preis
    stunden_mit_preis = 0
    netzlade_stunden_gesamt = 0  # alle Stunden mit netz_lade > 0 (mit oder ohne Preis)
    hat_endkundenpreis = False

    for row, preis_stunde, boerse_stunde in rows:
        batterie = row.batterie_kw or 0
        if batterie > 0:
            # Entladestunde: die Energie ersetzt in DIESER Stunde Netzbezug,
            # also ist ihr Wert der Preis DIESER Stunde (P-5). Dieselbe
            # Preisregel wie bei der Ladung — ein Börsenpreis ist kein
            # Endkundenpreis und gilt nur bei ausdrücklich dynamischem Tarif.
            entlade_h = batterie  # kW × 1 h ≈ kWh (Stundenraster)
            entlade_summe_gesamt += entlade_h
            _preis_e = preis_stunde
            if _preis_e is None and hat_dyn_tarif:
                _preis_e = boerse_stunde
            if _preis_e is not None:
                entlade_summe += entlade_h
                entlade_wert_summe += entlade_h * _preis_e
            continue
        if batterie >= 0:
            continue  # weder Laden noch Entladen (batterie == 0)
        ladung_h = -batterie  # kW × 1 h ≈ kWh (Stundenraster)

        # Anteil der Ladung, der wirklich aus dem Netz kommt — der Rest
        # ist PV-Überschuss und kostet keinen Ladepreis. Layer-SoT, seit die
        # Potentialanalyse dieselbe Größe je Monat braucht.
        netz_lade_h = netz_ladung_stunde_kwh(ladung_h, row.netzbezug_kw)
        if netz_lade_h <= 0:
            continue  # PV-only-Ladung — keine Netz-Ladekosten

        netzlade_stunden_gesamt += 1

        preis = preis_stunde
        if preis is None and hat_dyn_tarif:
            preis = boerse_stunde
        if preis is None:
            continue
        if preis_stunde is not None:
            hat_endkundenpreis = True

        netz_lade_summe += netz_lade_h
        kosten_summe += netz_lade_h * preis / 100
        stunden_mit_preis += 1

    # ⚠ **Die Entlade-Felder gehören an JEDEN Rückgabeweg**, nicht nur an den
    # Erfolgsfall. Ein reiner PV-Speicher hat keine Netzladung und läuft in den
    # Zweig „keine-netzladung" — seine Entladung ist aber genau die Größe, mit
    # der der PV-Anteil seiner Ersparnis bewertet wird. Ohne diese Zeilen wäre
    # der Entladewert ausgerechnet dort verloren, wo er allein zählt.
    _entlade = {
        "entladewert_cent": (
            entlade_wert_summe / entlade_summe if entlade_summe > 0 else None
        ),
        "entladung_kwh_mit_preis": entlade_summe,
        "entladung_kwh_gesamt": entlade_summe_gesamt,
    }

    # Keine Netz-Ladestunden im Fenster (reiner PV-Speicher oder nur Entladung).
    if netzlade_stunden_gesamt == 0:
        return EffektiverLadepreisErgebnis(
            quelle="erfassungsluecke" if luecke_mit_netzladung else "keine-netzladung",
            effektiver_ladepreis_cent=None,
            netz_lade_kwh=0.0,
            netzlade_stunden_mit_preis=0,
            netzlade_stunden_gesamt=0,
            stunden_gesamt_im_fenster=len(rows),
            **_entlade,
        )

    # Netzladung ja, aber kein Endkundenpreis je Stunde UND kein dynamischer
    # Tarif: hier ist nichts „zu dünn" — die Frage nach einem stündlichen
    # Ladepreis stellt sich bei einem Festpreis gar nicht. Eigene `quelle`,
    # damit das UI nicht fälschlich eine Datenlücke behauptet, und Wert `None`,
    # damit die Preis-Kette auf IMD-Ø bzw. Arbeitspreis durchfällt.
    if stunden_mit_preis == 0 and not hat_dyn_tarif:
        return EffektiverLadepreisErgebnis(
            quelle="kein-dyn-tarif",
            effektiver_ladepreis_cent=None,
            netz_lade_kwh=0.0,
            netzlade_stunden_mit_preis=0,
            netzlade_stunden_gesamt=netzlade_stunden_gesamt,
            stunden_gesamt_im_fenster=len(rows),
            **_entlade,
        )

    abdeckung = stunden_mit_preis / netzlade_stunden_gesamt
    if abdeckung < LADEPREIS_STUNDEN_ABDECKUNG_MIN:
        # Wert wird trotzdem berechnet (informativ) — das UI kann die Zahl
        # zusammen mit der Abdeckungs-Diagnose anzeigen oder ignorieren.
        logger.info(
            "berechne_effektiver_ladepreis: Netzlade-Stunden-Abdeckung %.0f%% "
            "< Schwelle %.0f%% (anlage=%d, %s..%s)",
            abdeckung * 100, LADEPREIS_STUNDEN_ABDECKUNG_MIN * 100,
            anlage_id, von, bis,
        )
        eff_preis = kosten_summe / netz_lade_summe * 100 if netz_lade_summe > 0 else None
        return EffektiverLadepreisErgebnis(
            quelle="datenbasis-zu-duenn",
            effektiver_ladepreis_cent=eff_preis,
            netz_lade_kwh=netz_lade_summe,
            netzlade_stunden_mit_preis=stunden_mit_preis,
            netzlade_stunden_gesamt=netzlade_stunden_gesamt,
            stunden_gesamt_im_fenster=len(rows),
            **_entlade,
        )

    return EffektiverLadepreisErgebnis(
        quelle="dyn-tarif" if hat_endkundenpreis else "boersenpreis",
        effektiver_ladepreis_cent=kosten_summe / netz_lade_summe * 100,
        netz_lade_kwh=netz_lade_summe,
        netzlade_stunden_mit_preis=stunden_mit_preis,
        netzlade_stunden_gesamt=netzlade_stunden_gesamt,
        stunden_gesamt_im_fenster=len(rows),
        **_entlade,
    )


# ============================================================================
# Etappe C (Issue #264): SoC-korrigierte IST-Wirkungsgrad-Bilanz
# ============================================================================


@dataclass
class WirkungsgradErgebnis:
    """SoC-korrigierter IST-Wirkungsgrad eines Speichers.

    Etappe C1 (Issue #264 Diskussion): Helper liefert immer ein Ergebnis.
    `quelle` macht für das Frontend transparent, welcher Pfad genutzt
    wurde bzw. warum kein Wert verfügbar ist:

    - `"fenster_lang"`: rein quotienten-basiert über ein langes Fenster
      (≥ `WIRKUNGSGRAD_FENSTER_MONATE_MIN` Monate) — SoC-Drift mittelt
      sich aus. Belastbarster Wert; UI nutzt diesen für die η-KPI auf
      dem SpeicherDashboard.
    - `"soc_korrigiert"`: kurzes Fenster, dafür mit ΔSoC-Energiebilanz:
      η = (entladung + ΔSoC_kwh) / ladung. Löst den 110%-Effekt.
    - `"fenster-zu-kurz"`: kein langes Fenster UND keine SoC-Werte am
      Periodenrand verfügbar (Anlage frisch, SoC-Sensor nicht konfiguriert).
      `wirkungsgrad_prozent` ist `None`; UI fällt auf Param-η zurück.
    - `"keine-ladung"`: gar keine Lade-Aktivität im Fenster — keine
      η-Berechnung möglich. UI fällt auf Param-η zurück.
    """
    quelle: str
    wirkungsgrad_prozent: Optional[float]
    fenster_monate: int
    ladung_kwh: float
    entladung_kwh: float
    delta_soc_kwh: float


async def berechne_ist_wirkungsgrad(
    db: AsyncSession,
    *,
    anlage_id: int,
    von: date,
    bis: date,
    ladung_kwh: float,
    entladung_kwh: float,
    nutzbare_kapazitaet_kwh: float,
    fenster_monate: int,
) -> WirkungsgradErgebnis:
    """IST-Wirkungsgrad mit SoC-Drift-Korrektur (Etappe C, Issue #264).

    Zwei Berechnungspfade (siehe Maintainer-Klärung C2):

    1. **Langes Fenster** (≥ `WIRKUNGSGRAD_FENSTER_MONATE_MIN` Monate):
       reines `entladung/ladung` — ΔSoC zwischen Anfang und Ende mittelt
       sich aus. Bevorzugt, weil SoC-Werte am Periodenrand nicht immer
       verfügbar sind (Anlage frisch installiert, kein SoC-Sensor in HA).

    2. **SoC-Korrektur**: kurzes Fenster, SoC-Werte aus TEP am Anfang
       und am Ende lesen. Energieerhaltung:

           ladung × η = entladung + ΔSoC_energie
           η_ist     = (entladung + ΔSoC_kwh) / ladung

       Löst den 110%-Effekt bei Voll-zu-Leer-Übergängen.

    Liefert immer ein Ergebnis (Etappe C1) — bei fehlender Datenbasis
    setzt `quelle="fenster-zu-kurz"` und `wirkungsgrad_prozent=None`,
    der Caller fällt auf den Param-η zurück und das UI zeigt einen
    Hinweis-Badge an der η-KPI.
    """
    if ladung_kwh <= 0:
        return WirkungsgradErgebnis(
            quelle="keine-ladung",
            wirkungsgrad_prozent=None,
            fenster_monate=fenster_monate,
            ladung_kwh=ladung_kwh,
            entladung_kwh=entladung_kwh,
            delta_soc_kwh=0.0,
        )

    # Pfad 1: langes Fenster, ΔSoC vernachlässigbar (mittelt sich aus).
    #
    # ⚠ Hier stand bis zum 17.08.2026 `min(1.0, entladung_kwh / ladung_kwh)` —
    # ein **stilles Cap** und damit eine dritte Semantik derselben Frage
    # (N-264): Bei 104 % zeigte diese Stelle glatt **100,0 %**, während Pfad 2
    # direkt darunter längst den Layer-SoT rief und *Cockpit → Jahr* seit
    # N-252 „—" schreibt. Zwei Sichten derselben Anlage nannten damit
    # verschiedene Wirkungsgrade, und die plausibel aussehende Zahl war die
    # falsche — ein Anwender konnte nicht erkennen, dass gemessen etwas
    # anderes dasteht.
    #
    # Ein Wert über 100 % ist keine Aussage über den Speicher, sondern über
    # die erfassten Mengen (#281). Ihn auf 100 % zu runden verdeckt genau das,
    # was der Daten-Checker daneben meldet. Das lange Fenster ändert daran
    # nichts: Es mittelt den SoC-Übertrag aus, nicht eine Fehlpflege.
    #
    # `mindest_ladung_kwh=0.0` hält die Schwelle dieses Pfads unverändert
    # (`ladung_kwh <= 0` steht oben) — wie in Pfad 2.
    if fenster_monate >= WIRKUNGSGRAD_FENSTER_MONATE_MIN:
        eta_lang = speicher_wirkungsgrad(
            ladung_kwh, entladung_kwh, None,
            mindest_ladung_kwh=0.0,
            langes_fenster_quelle="fenster_lang",
        )
        return WirkungsgradErgebnis(
            # Die Quelle kommt aus derselben Ableitung wie der Wert. Bei einem
            # unmöglichen Quotienten heißt sie `nicht-ermittelbar` — die
            # Aufrufer lösen das bereits sauber auf: die Anzeige zeigt „—" mit
            # Grund, die Prognose-Rechnung fällt auf den gepflegten Param-η
            # zurück (`_aufloesen_wirkungsgrad`), genau wie bei
            # `fenster-zu-kurz`.
            quelle=eta_lang.quelle,
            wirkungsgrad_prozent=eta_lang.prozent,
            fenster_monate=fenster_monate,
            ladung_kwh=ladung_kwh,
            entladung_kwh=entladung_kwh,
            delta_soc_kwh=0.0,
        )

    # Pfad 2: SoC-Korrektur — TEP-Werte am Periodenrand lesen.
    soc_start = await _lese_soc_am_periodenrand(db, anlage_id=anlage_id, datum=von, richtung="erste")
    soc_ende = await _lese_soc_am_periodenrand(db, anlage_id=anlage_id, datum=bis, richtung="letzte")

    if soc_start is None or soc_ende is None or nutzbare_kapazitaet_kwh <= 0:
        # Weder lang genug noch SoC-Werte verfügbar — Caller nimmt Param-η.
        return WirkungsgradErgebnis(
            quelle="fenster-zu-kurz",
            wirkungsgrad_prozent=None,
            fenster_monate=fenster_monate,
            ladung_kwh=ladung_kwh,
            entladung_kwh=entladung_kwh,
            delta_soc_kwh=0.0,
        )

    delta_soc_kwh = (soc_ende - soc_start) / 100.0 * nutzbare_kapazitaet_kwh
    # η = (entladung + verbleibende Energie im Speicher) / Ladung, geklemmt.
    # Die Formel liegt seit 15.08.2026 im Layer (ADR-001), weil die Tagessicht
    # sie ebenfalls braucht — zwei Implementierungen derselben Energiebilanz
    # wären genau die Drift, die zu #163 geführt hat. `mindest_ladung_kwh=0.0`
    # hält die Schwelle dieses Pfads (`ladung_kwh <= 0`, oben) unverändert.
    eta = speicher_wirkungsgrad(
        ladung_kwh, entladung_kwh, delta_soc_kwh, mindest_ladung_kwh=0.0,
    )

    return WirkungsgradErgebnis(
        quelle="soc_korrigiert",
        wirkungsgrad_prozent=eta.prozent,
        fenster_monate=fenster_monate,
        ladung_kwh=ladung_kwh,
        entladung_kwh=entladung_kwh,
        delta_soc_kwh=delta_soc_kwh,
    )


async def wirkungsgrad_ist_fuer_speicher(
    db: AsyncSession,
    *,
    anlage_id: int,
    speicher: Any,
    verbrauch_daten_je_monat: "Iterable[dict]",
    von: date,
    bis: date,
) -> Optional[WirkungsgradErgebnis]:
    """Der gemessene Wirkungsgrad **eines** Speichers — Aggregat und Rechnung in einem Griff.

    ⭐ **Warum es diesen Helfer gibt.** Bis zum 22.09.2026 bauten **drei**
    Aufrufer dieselben vier Schritte selbst zusammen: Monatszeilen filtern,
    `aggregiere_speicher_ist`, die `None`-Wache, die nutzbare Kapazität holen,
    `berechne_ist_wirkungsgrad` rufen (`roi_pv.py:318-347`,
    `dashboard_speicher.py:269-290`, `aktueller_monat/komponenten.py:147`). Mit
    dem HA-Export käme ein vierter dazu — und der erste, dessen Ergebnis als
    ct-Betrag in eine Automation geht. Vier Nachbauten einer Kaskade sind vier
    Stellen, an denen die `None`-Wache fehlen kann; genau daran ist N-140
    entstanden (der ungeprüfte Zugriff auf `.jahres_faktor` schrieb bei jeder
    frischen Anlage eine Warnung über einen Fehler, den es nicht gab).

    Args:
        verbrauch_daten_je_monat: die `verbrauch_daten`-Dicts der Monate, die
            der Aufrufer bereits auf `Investition.ist_aktiv_im_monat` gefiltert
            hat — dieselbe Eingangsform wie bei `aggregiere_speicher_ist`.
        von/bis: die Periode, aus der bei kurzem Fenster die SoC-Ränder kommen.

    Returns:
        `None`, wenn das Aggregat nicht zustande kommt (weniger als
        `SPEICHER_IST_MIN_MONATE` Monate **oder** gar keine erfasste Entladung)
        — genau der Fall, in dem die Bestandsaufrufer heute `continue` bzw.
        `eta_ist = None` machen. Sonst das `WirkungsgradErgebnis`, dessen
        `quelle` auch dann etwas sagt, wenn kein Wert herauskam
        (`fenster-zu-kurz` · `keine-ladung` · `nicht-ermittelbar`).

    ⭐ **Den Grund liefert die Schwester-Funktion**
    `wirkungsgrad_ist_fuer_speicher_mit_grund` darunter. Hier stand bis zum 22.09.2026: „Der Grund für `None` wird hier
    NICHT beschriftet — ‚zu wenig Monate' und ‚keine Entladung erfasst' sind
    für `aggregiere_speicher_ist` derselbe Rückgabewert." Der zweite Halbsatz
    war wahr und ist es nicht mehr: der Layer trennt die beiden Lagen seit der
    Nachlese 4.0.50 (`speicher_ist_mit_grund`, A7). Die **Begründung** des
    Satzes war richtig — eine Unterscheidung nicht zu behaupten, die der SoT
    nicht trifft; sie trägt jetzt in die andere Richtung.
    """
    ergebnis, _grund = await wirkungsgrad_ist_fuer_speicher_mit_grund(
        db, anlage_id=anlage_id, speicher=speicher,
        verbrauch_daten_je_monat=verbrauch_daten_je_monat, von=von, bis=bis,
    )
    return ergebnis


async def wirkungsgrad_ist_fuer_speicher_mit_grund(
    db: AsyncSession,
    *,
    anlage_id: int,
    speicher: Any,
    verbrauch_daten_je_monat: "Iterable[dict]",
    von: date,
    bis: date,
) -> "tuple[Optional[WirkungsgradErgebnis], Optional[str]]":
    """Wie `wirkungsgrad_ist_fuer_speicher` — plus der Grund, wenn nichts herauskam.

    ⭐ **Warum daneben und nicht statt dessen** (Nachlese 4.0.50, A7): Drei der
    vier Aufrufer wollen nur den Wert und würden ein Tupel bloß auspacken und
    wegwerfen. Der vierte — der HA-Export — **schreibt den Grund in ein
    Sensor-Attribut**, das ein Anwender in seiner Automation liest; für ihn ist
    es der Unterschied zwischen „warte noch" und „erfass die Entladung deines
    Speichers".

    Returns:
        `(ergebnis, None)`, wenn das Aggregat zustande kam — das `ergebnis`
        sagt dann über seine `quelle` selbst, ob ein Wert herauskam.
        Sonst `(None, grund)` mit dem Vokabular aus
        `core/berechnungen/speicher_wirtschaftlichkeit` (`zu-wenig-monate` ·
        `keine-entladung` · `monat-ohne-wert`).

    ⭐ **Monat ohne Wert** (Harte Regel «Zähler und HA-Parität» Nr. 6, 21.12.2026): trägt eine Zeile keine Ladung oder
    keine Entladung (`SpeicherIstAggregat.unvollstaendig`), wäre der Wirkungsgrad eine Quote aus Summen über
    verschiedene Monate — `(None, GRUND_MONAT_OHNE_WERT)`; die Aufrufer fallen wie bei den beiden anderen Gründen auf
    den gepflegten Wert zurück.
    """
    from backend.core.investition_kennwerte import get_speicher_nutzbare_kapazitaet_kwh

    ist, grund = speicher_ist_mit_grund(list(verbrauch_daten_je_monat))
    if ist is None:
        return None, grund
    if ist.unvollstaendig:
        return None, GRUND_MONAT_OHNE_WERT
    if ist.jahres_faktor <= 0:
        # Kann nur bei `anzahl_monate <= 0` auftreten — das fängt schon die
        # Monatsschwelle oben ab. Die Wache bleibt trotzdem stehen: sie schützt
        # die Division darunter, und ein `None` ohne Grund wäre hier schlimmer
        # als ein konservativ gesetzter.
        return None, GRUND_ZU_WENIG_MONATE
    nutzbar = get_speicher_nutzbare_kapazitaet_kwh(speicher) or 0
    ergebnis = await berechne_ist_wirkungsgrad(
        db,
        anlage_id=anlage_id,
        von=von,
        bis=bis,
        ladung_kwh=ist.ladung_kwh_jahr / ist.jahres_faktor,
        entladung_kwh=ist.entladung_kwh_jahr / ist.jahres_faktor,
        nutzbare_kapazitaet_kwh=float(nutzbar),
        fenster_monate=ist.anzahl_monate,
    )
    return ergebnis, None


async def _lese_soc_am_periodenrand(
    db: AsyncSession,
    *,
    anlage_id: int,
    datum: date,
    richtung: str,  # "erste" | "letzte"
) -> Optional[float]:
    """Liest den SoC-Wert am Periodenrand aus TEP.

    `richtung="erste"`: erste Stunde am `datum` mit `soc_prozent IS NOT NULL`.
    `richtung="letzte"`: letzte Stunde am `datum` mit `soc_prozent IS NOT NULL`.

    Fallback: wenn am exakten `datum` keine SoC-Werte verfügbar sind,
    werden bis zu 3 Tage in die jeweilige Richtung weitergesucht.
    """
    from datetime import timedelta

    for offset in range(4):  # 0,1,2,3
        d = datum + timedelta(days=offset if richtung == "erste" else -offset)
        order = TagesEnergieProfil.stunde.asc() if richtung == "erste" else TagesEnergieProfil.stunde.desc()
        result = await db.execute(
            select(TagesEnergieProfil.soc_prozent)
            .where(
                TagesEnergieProfil.anlage_id == anlage_id,
                TagesEnergieProfil.datum == d,
                TagesEnergieProfil.soc_prozent.isnot(None),
            )
            .order_by(order)
            .limit(1)
        )
        soc = result.scalar_one_or_none()
        if soc is not None:
            return float(soc)
    return None
