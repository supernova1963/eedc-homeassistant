"""Prognose-Kanon — EIN kanonischer Rechenweg für die PV-Tagesprognose.

Single Source of Truth für „PV-Tagesprognose heute (+ Rest, + morgen/
übermorgen, + VM/NM, + Stundenprofil)". Vor diesem Service holten vier Pfade
(``live_wetter``, ``solar_forecast_service``, ``eedc_prognose_service``,
``ha_export_prognose``) OpenMeteo je eigenständig, korrigierten an
verschiedenen Stellen (GTI vs. Energie-Slot) und mit verschiedenen
losses-Quellen → vier verschiedene „heute"-Werte (Rainer-PN 2026-06-26).

Bau-Vertrag: ``docs/drafts/archive/KONZEPT-PROGNOSE-KANON.md``.

Kanon-Rechenweg (abgenommen):

1. **Orientierungsgruppen** (``pv_orientation.orientierungs_gruppen``) — Multi-
   String-Fan-out wie der Live-Pfad: pro Gruppe ein OpenMeteo-Abruf
   (``get_solar_prognose``, PVGIS-Losses via ``resolve_system_losses``,
   Wettermodell aus ``Anlage.wetter_modell`` — A30/N16).
2. **Gruppen slot-weise summieren** → rohes OM-kWh-Stundenprofil/Tag
   (= „OpenMeteo"-Spalte überall, multi-string, unkorrigiert).
3. **eedc-Korrektur PRO ENERGIE-SLOT** (``korrigiere_tagesprofil`` +
   Kaskade ``korrekturfaktoren_fuer_tag``): GTI bleibt voll im Basismodell
   (GTI→kWh mit Temp/Schnee), nur der gelernte Residual-Faktor liegt auf der
   Energie — self-consistent (Faktor = Σ IST_kWh / Σ Prognose_kWh) und
   Invariante ``tageswert == Σ Export-Slots``.
4. **VM/NM**-Split an Solar-Noon; **rest_heute**/**ist_bisher**/
   **heute_rollend** aus den korrigierten Slots + ``TagesEnergieProfil``.
5. **Bestandsfilter je Prognosetag** (N31): Anschaffungs-/Stilllegungsdatum
   werden gegen das jeweilige TAGESDATUM geprüft, nicht gegen heute — ein am
   Tag +5 stillgelegter String zählt ab Tag +5 nicht mehr mit.

Konsumenten (alle über diesen Service → per Konstruktion derselbe Wert):
``eedc_prognose_service`` (dünner Adapter), ``live_wetter`` (Anzeige +
Persistenz + Chart-Slots), ``ha_export_prognose`` (MQTT), ``api/routes/
prognosen`` (Vergleich eedc-/OM-Spalte).

Robustheit: fehlende Koordinaten/kWp/OpenMeteo → ``None``. Multi-String-
Unvollständigkeit (#306) wird pro Tag als ``om_vollstaendig=False`` markiert
**und liefert für diesen Tag keine Zahlen mehr** (``eedc_kwh``/``om_kwh``/
``profil`` = ``None``): ein um die fehlenden Gruppen untergewichteter Tageswert
ist keine kleinere Wahrheit, sondern eine falsche Zahl. Bis 09.09.2026 markierte
das Flag den Fall nur, und **einer** von sechs Konsumenten las es — der
Persist-Pfad in ``live_wetter``, damit er nichts Kollabiertes einfriert. Alle
übrigen (Anzeige, MQTT-/HA-Export, Prognosen-Vergleich, ``/solar-prognose``,
Energieprofil-Tagesprognose) lieferten den kollabierten Wert unbesehen aus.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional
from zoneinfo import ZoneInfo

from sqlalchemy import select

from backend.core.berechnungen.prognose_korrektur import (
    KorrigiertesTagesprofil,
    korrigiere_tagesprofil,
    slot_faktor,
)
from backend.core.berechnungen.prognose_korrektur_nutzen import KorrekturNutzen
from backend.models.investition import Investition
from backend.services.prognose_auswahl import lade_aktive_prognose
from backend.models.tages_energie_profil import TagesEnergieProfil
from backend.services import solar_forecast_service as sfs
from backend.services.korrekturprofil_lookup import korrekturfaktoren_fuer_tag
from backend.services.pv_orientation import (
    Orientierungsgruppe,
    erzeuger_abrufe,
    orientierungs_gruppen,
    resolve_system_losses,
)
from backend.core.berechnungen.anlagen_kwp import anlagen_kwp
from backend.core.berechnungen.erzeuger_traeger import erzeuger_traeger
from backend.core.berechnungen.wr_kappung import (
    Mitglied,
    hat_kappung,
    kappe_profile,
    kappungs_faktoren,
    zuordne_grenzen,
)

logger = logging.getLogger(__name__)

_BERLIN_TZ = ZoneInfo("Europe/Berlin")


@dataclass
class KanonTag:
    """Kanonische Prognose eines Tages (Offset ab heute)."""

    datum: str
    om_kwh: Optional[float]            # Multi-String roh-OM-Tagessumme (= OM-Spalte)
    eedc_kwh: Optional[float]          # korrigierte Tagessumme (= Σ Export-Slots)
    vm_kwh: Optional[float]            # eedc vor Solar-Noon
    nm_kwh: Optional[float]            # eedc ab Solar-Noon
    # Korrigiertes Stundenprofil (eedc); None im OpenMeteo-Schätzpfad ohne
    # Hourly-Basis (dann eedc_kwh = Σ Tages-Ertrag × Skalar).
    profil: Optional[KorrigiertesTagesprofil]
    om_stundenprofil_kwh: Optional[list]   # 24 roh-OM-Slots (multi-string)
    om_vollstaendig: bool             # #306: False wenn Fan-out untergewichtet
    #: ⭐ **S3b: der erwartete Kappungsverlust — in der Skala, in der gekappt wird.**
    #: Σ(roh − gekappt) je Slot bzw. über den Tag, **vor** der eedc-Korrektur
    #: (OpenMeteo-Rohprognose). `None`, wenn an dieser Anlage gar nicht gekappt
    #: wird (keine AC-Grenze, oder nur DC-Speicher am Träger, F-11).
    #:
    #: ⛔ **Warum der Verlust NICHT mitkorrigiert wird.** Die Kappung ist
    #: `max(0, P − Grenze)` und damit **nichtlinear**: sie skaliert nicht mit
    #: einem Korrekturfaktor. Eine Anlage, deren Rohprognose die Grenze um
    #: 1 kW überschreitet, hat bei Faktor 0,8 nicht 0,8 kW Verlust, sondern
    #: möglicherweise **gar keinen** (das korrigierte Profil liegt dann unter
    #: der Grenze). Den Verlust in der korrigierten Skala auszuweisen hieße,
    #: eine Zahl zu bilden, die niemand gerechnet hat. Das Attribut `skala`
    #: sagt dem Anwender, worauf er schaut.
    abregelung_om_kwh: Optional[float] = None
    abregelung_om_stundenprofil_kwh: Optional[list] = None
    #: `{grenz_id: kW}` — die Grenzen, an denen gekappt wurde.
    grenzen_kw: Optional[dict] = None
    #: Päckchen CC (Wächter «Korrektur nur, wenn sie hilft»): die 24 Export-Slots der **Kaskaden**-Reihe — immer gerechnet,
    #: auch wenn der Wächter die Korrektur aussetzt und `profil` dann die Rohreihe trägt. Persistiert als
    #: `pv_prognose_kaskade_stundenprofil`, damit der Wächter weiter gegen die Kaskade messen kann. `None` ohne Stundenprofil.
    kaskade_stundenprofil_kwh: Optional[list] = None
    #: «App: Prognose-Seiten» C5 («Nächste Tage»): das Wetter-Symbol des Tages, wie es der Abruf der ersten liefernden
    #: Orientierungsgruppe trägt (`SolarPrognoseTag.wetter_symbol`, gebildet von `wetter_symbol_aus_tag`) — Wetter hängt
    #: am Standort, nicht an der Ausrichtung. Kein eigener Abruf, keine eigene Regel; `None`, wenn keine Gruppe den Tag
    #: lieferte oder der Abruf kein Symbol trägt.
    wetter_symbol: Optional[str] = None
    #: «App: Prognose-Seiten» C5 («Sonnenbahn und Korrekturprofil», Entscheid Gernot E2): je Slot (24, Backward) die
    #: Stufe der Kaskade und der Faktor, mit dem dieser Slot von `profil` gerechnet wurde — aus denselben Nachschlägen
    #: wie die Rechnung (`Tagesfaktoren.je_stunde`), kein zweiter Lookup. `None` im OpenMeteo-Schätzpfad (kein
    #: Stundenprofil) und wenn die Faktoren ohne Ergebnisse kamen (Attrappe in Tests/Golden Master).
    korrektur_je_slot: Optional[list] = None

    @property
    def roh_kwh(self) -> Optional[float]:
        """Die **ungekappte** Roh-Tagessumme (Σ `roh_slots`) — die Lage, in der
        `TagesZusammenfassung.pv_prognose_kwh` geführt wird.

        ⭐ **Warum abgeleitet und nicht als eigenes Feld.** `om_kwh` ist Σ der
        **gekappten** Slots, `abregelung_om_kwh` ist Σ(roh − gekappt) über
        dieselben Slots derselben Schleife (`_gekappte_gruppe`). Ihre Summe ist damit
        exakt Σ roh — eine zweite gespeicherte Zahl könnte nur noch davon
        abdriften. Ohne Kappung ist `abregelung_om_kwh` `None` und `om_kwh`
        bereits die Rohsumme.

        ⛔ **Wozu sie gebraucht wird (N-547, W1).** Zwei Schreiber füllen
        `pv_prognose_kwh`: der Prefetch alle 45 Minuten mit Σ der rohen
        OM-Tageswerte je String (ungekappt, unkorrigiert), der Live-Pfad beim
        Seitenbesuch bis 22.09.2026 mit `eedc_kwh` (korrigiert **und**
        gekappt). Gleiche Provenance-Quelle, „letzter gewinnt" — dasselbe Feld
        trug je nach Tageszeit zwei verschiedene Größen, und seine drei Leser
        (Genauigkeits-Tracking, HA-Export-Schwelle, Energieprofil-Tages-SOLL)
        multiplizieren es alle mit dem Legacy-Lernfaktor. Seit N-547 schreiben
        **beide** dieselbe Lage: roh.
        """
        if self.om_kwh is None:
            return None
        return round(self.om_kwh + (self.abregelung_om_kwh or 0.0), 1)


@dataclass
class KanonPrognose:
    """Kanonische Prognose über mehrere Tage. ``tage[i]`` = heute + i Tage."""

    tage: list[Optional[KanonTag]]
    #: Rest des Tages: laufende Stunde anteilig + Σ Slots danach (#339), **nachgeführt** — × `nachfuehr_faktor` aus dem
    #: gemessenen Vormittag (Päckchen CC, `core/berechnungen/prognose_nachfuehrung.py`); `rest_modell_kwh` ist der
    #: ungedämpfte Modell-Rest.
    rest_heute_kwh: Optional[float]
    #: IST heute bis jetzt (PV-Zähler, `pv_ist_heute`); `None`, solange der Zähler heute nichts geliefert hat —
    #: eine gelieferte 0 bleibt 0 (Harte Regel «Zähler und HA-Parität» Nr. 2 b/c, Etappe 1 Lauf 9).
    ist_bisher_kwh: Optional[float]
    heute_rollend_kwh: Optional[float]  # N-835: IST bis zur Grenze + nachgeführte Slots NACH der Grenze (nicht + rest_heute)
    skalar_fallback: Optional[float]   # Legacy-Lernfaktor (Diagnose/Fallback)
    #: ⭐ **Bis zu welchem Backward-Slot `ist_bisher_kwh` reicht** (N-544,
    #: 22.09.2026) — der höchste Slot, der einen Messwert beigesteuert hat, oder
    #: `None` ohne jede Messung.
    #:
    #: ⚠ **Das ist NICHT `jetzt.hour`.** `ist_profil` summiert jede Zeile mit
    #: `pv_kw`; HA schreibt die LTS-Stunde erst gegen Minute ~12, und die Zeile
    #: der laufenden Stunde existiert bereits ohne Zählerwert. Die IST-Summe
    #: endet damit im Regelfall **einen Slot vor** dem, was eine
    #: „bis jetzt"-Rechnung annimmt, zwischen :00 und :12 dagegen gleich. Wer
    #: eine SOLL-Summe danebenstellt (P6), muss dieselbe Grenze nehmen — sonst
    #: vergleicht er 13 IST-Stunden gegen 14 SOLL-Stunden und meldet morgens
    #: eine Abweichung, die es nicht gibt.
    ist_bisher_bis_slot: Optional[int] = None
    #: Päckchen CC: hat der Wächter die Korrektur ausgesetzt (Faktor 1,0 auf allen Slots des Horizonts)?
    korrektur_ausgesetzt: bool = False
    #: Päckchen CC: der Wächter-Stand (beide MAE der letzten 30 Tage, Tage, Zustand) — `None`, wenn er nicht lief.
    korrektur_nutzen: Optional[KorrekturNutzen] = None
    #: Päckchen CC (Nachführung «Rest heute»): der Faktor `f = clip(1 + (r − 1)·√w, 0,4, 1,6)` aus IST bisher gegen
    #: SOLL bis zur IST-Grenze — 1,0 ohne IST-Messung oder unterhalb der Schwellen; `None` ohne Stundenprofil.
    nachfuehr_faktor: Optional[float] = None
    #: Päckchen CC: Σ Prognose-Slots bis einschließlich `ist_bisher_bis_slot` (N-544-Regel) — `None` ohne Grenze/Profil.
    soll_bisher_kwh: Optional[float] = None
    #: Päckchen CC: der Rest aus dem Modell (#339, ungedämpft) — `rest_heute_kwh` = dieser × `nachfuehr_faktor`.
    rest_modell_kwh: Optional[float] = None


# Untergrenze des Kanon-Horizonts: so viele Tage, wie der weitest blickende
# Konsument braucht — MQTT/HA-Export und der Prognosen-Vergleich lesen fix
# `tage[0..3]`.
#
# Bis A29 stand hier eine zweite, inzwischen überholte Begründung: der
# OpenMeteo-Cache-Key enthielt `days`, weshalb ein abweichender Horizont einen
# ANDEREN Snapshot desselben Tages zog und 4 der erzwungene gemeinsame Nenner
# war. Seit E15 bestimmt nicht mehr der Aufrufer den Cache-Key, sondern das
# Wettermodell (`services/wetter/cache.snapshot_days`) — `days` ist hier wieder
# das, was es sein soll: wie viele Tage der Kanon RECHNET.
KANON_MIN_DAYS = 4


def kanon_days(horizont_tage: int) -> int:
    """``days`` für ``kanon_tagesprognose`` aus dem gewünschten Horizont.

    EINE Horizont-Formel für alle Aufrufer mit variablem Ziel (Tagesprognose-
    Datumspicker, ``/solar-prognose?tage=N``): mindestens ``KANON_MIN_DAYS``,
    darüber der angefragte Horizont. OpenMeteo deckelt selbst bei 16
    (``fetch_gti_forecast``), der Picker erlaubt +14 → maximal 15.
    """
    return max(int(horizont_tage), KANON_MIN_DAYS)


async def pv_invs_im_horizont(db, anlage, von: date, bis: date) -> list[Investition]:
    """PV-/BKW-Investitionen, die im Horizont [von, bis] **irgendwann** aktiv sind.

    Obermenge für den Fan-out; die tagesgenaue Gewichtung passiert danach über
    ``ist_aktiv_an`` je Prognosetag (N31). Vorher filterte der Kanon gegen HEUTE
    und ignorierte das Anschaffungsdatum — ein am Zieltag bereits stillgelegter
    (oder erst später angeschaffter) String zählte im ganzen Horizont mit.

    **Öffentlich seit N-317**, weil der Prognosen-Vergleich
    (``api/routes/prognosen.py``) dieselbe Obermenge braucht: er rechnete seine
    14 Tage mit einer ``aktiv_jetzt()``-Kopfzahl, während der Kanon daneben
    tagesgenau lief — zwei Bestandsbasen in einer Antwort. Die Bestandsfrage
    hat jetzt EINEN Beantworter; die Gewichtung machen beide Seiten je Tag,
    der Kanon je Orientierungsgruppe (``_tages_gewichte``), der Vergleich über
    ``anlagen_kwp``.
    """
    res = await db.execute(
        select(Investition).where(
            Investition.anlage_id == anlage.id,
            Investition.typ.in_(["pv-module", "balkonkraftwerk"]),
            Investition.aktiv.is_(True),
        )
    )
    return [i for i in res.scalars().all() if i.ist_aktiv_im_zeitraum(von, bis)]


def _tages_gewichte(
    invs: list[Investition],
    gruppen: list[Orientierungsgruppe],
    tage: list[date],
) -> Optional[list[list[float]]]:
    """kWp-Anteil je (Tag, Orientierungsgruppe) — ``None``, wenn durchgehend 1.

    Hintergrund (N31): OpenMeteo wird EINMAL je Orientierungsgruppe über den
    ganzen Horizont abgerufen; wechselt der Bestand innerhalb des Horizonts
    (Anschaffung/Stilllegung), muss der Ertrag dieser Gruppe pro Tag auf die an
    diesem Tag aktive kWp heruntergewichtet werden. Das ist exakt äquivalent zu
    einem eigenen Abruf mit kleinerer kWp: ``berechne_pv_ertrag`` ist strikt
    linear in kWp (kWp ist reiner Multiplikator; Temperatur-/Schnee-Korrektur
    hängen nicht davon ab).

    ``None`` heißt „kein Bestandswechsel im Horizont" — der Normalfall läuft
    dann rechnerisch unverändert (keine zusätzliche Multiplikation, keine
    Rundungsdrift gegenüber vorher).
    """
    if not invs or not gruppen:
        return None
    if not any(
        (i.anschaffungsdatum and i.anschaffungsdatum > tage[0])
        or (i.stilllegungsdatum and i.stilllegungsdatum < tage[-1])
        for i in invs
    ):
        return None

    keys = [(g.neigung, g.ausrichtung) for g in gruppen]
    gewichte: list[list[float]] = []
    for tag in tage:
        # Bewusst über die SoT-Gruppierung, damit die kWp-Ermittlung (Spalte →
        # parameter-JSON → Default) dieselbe ist wie beim Fan-out.
        kwp_am_tag = {
            (g.neigung, g.ausrichtung): g.kwp
            for g in orientierungs_gruppen([i for i in invs if i.ist_aktiv_an(tag)])
        }
        gewichte.append([
            (kwp_am_tag.get(k, 0.0) / g.kwp) if g.kwp else 0.0
            for k, g in zip(keys, gruppen)
        ])
    return gewichte


async def _wechselrichter(db, anlage) -> list[Investition]:
    """Wechselrichter der Anlage — Träger der AC-Grenze der PV-Strings (#354).

    Ohne Aktiv-Filter auf das Datum: ein String ist nur so lange aktiv wie sein
    Wechselrichter, und ein stillgelegter Wechselrichter, dessen String noch
    läuft, ist ein Pflegefehler — dann lieber weiter kappen als still die
    Grenze verlieren.
    """
    res = await db.execute(
        select(Investition).where(
            Investition.anlage_id == anlage.id,
            Investition.typ == "wechselrichter",
        )
    )
    return list(res.scalars().all())


async def _speicher(db, anlage) -> list[Investition]:
    """Speicher der Anlage — entscheiden, ob die AC-Grenze überhaupt kappt (F-11).

    Ein DC-gekoppelter Speicher am Träger der Grenze nimmt den Überschuss auf,
    der sonst weggekappt würde. Dieselbe Begründung wie oben gegen den
    Aktiv-Filter: ein stillgelegter Speicher an einem laufenden Erzeuger ist ein
    Pflegefehler, und im Zweifel lieber nicht kappen als eine Ernte wegrechnen,
    die es gegeben hat.
    """
    res = await db.execute(
        select(Investition).where(
            Investition.anlage_id == anlage.id,
            Investition.typ == "speicher",
        )
    )
    return list(res.scalars().all())


def _kappungs_mitglieder(
    invs: list[Investition],
    gruppen: list[Orientierungsgruppe],
    tag: date,
    grenzen: dict[Any, tuple[Optional[float], Optional[str]]],
) -> list[list[Mitglied]]:
    """Mitglieder je Orientierungsgruppe für die an `tag` aktiven Komponenten.

    Nur nötig, wenn überhaupt eine AC-Grenze gepflegt ist (#347/#354) — sonst
    nimmt der Aufrufer den unveränderten Pfad mit den kWp-Tagesgewichten, und
    die Rechnung bleibt für alle anderen Anlagen bitgleich.

    Die Gruppenzuordnung läuft über dieselben Helper wie
    ``orientierungs_gruppen``, damit ein Mitglied nicht in einer anderen Gruppe
    landet als beim Fan-out. Die **Grenze** kommt aus ``zuordne_grenzen`` und
    nicht aus dem Mitglied selbst: sie kann einem Wechselrichter gehören, den
    sich mehrere Gruppen teilen.
    """
    index = {(g.neigung, g.ausrichtung): i for i, g in enumerate(gruppen)}
    mitglieder: list[list[Mitglied]] = [[] for _ in gruppen]
    # N-266: dieselbe Menge wie beim Fan-out — ein Balkonkraftwerk mit
    # Modul-Kindern ist kein Mitglied mehr, sondern der TRÄGER der Grenze
    # (`zuordne_grenzen` gibt ihm deshalb keine Zeile). Bliebe es drin und
    # stimmte seine alte Ausrichtung zufällig mit der eines Kindes überein,
    # stünde es mit voller kWp im Kappungs-Pool und verschöbe die Aufteilung.
    # N-614 (Klasse „Selektor vor Zeitfilter", ADR-002/P11 (a)): erst die am
    # `tag` aktiven, dann der Selektor — dieselbe Reihenfolge wie
    # `_tages_gewichte`. An einem Tag vor der Anschaffung der Kinder ist das BKW
    # noch Mitglied; vorher fehlte es dort, wo es eine Gruppe mit gekappten
    # Mitgliedern teilt (der Kappungs-Zweig ersetzt das kWp-Tagesgewicht).
    for inv in erzeuger_traeger([i for i in invs if i.ist_aktiv_an(tag)]):
        abrufe = erzeuger_abrufe(inv)
        if not abrufe:
            continue
        grenze_kw, grenz_id = grenzen.get(inv.id, (None, None))
        # N-527: die zwei Hälften einer Ost-West-Komponente liegen in zwei
        # Gruppen und teilen sich EINE Grenze — `kappe_stunde` poolt über die
        # `grenz_id`, sonst dürfte jede Hälfte für sich bis an die volle Grenze
        # liefern. `zuordne_grenzen` vergibt für die eigene Grenze bereits
        # `inv:<id>`; der Rückfall hier hält die Invariante auch dann, wenn
        # eine Grenze einmal ohne Kennung ankommt.
        if len(abrufe) > 1 and grenze_kw is not None and grenz_id is None:
            grenz_id = f"inv:{inv.id}"
        for abruf in abrufe:
            pos = index.get((abruf.neigung, abruf.ausrichtung))
            if pos is None:
                continue
            mitglieder[pos].append(
                Mitglied(kwp=abruf.kwp, grenze_kw=grenze_kw, grenz_id=grenz_id)
            )
    return mitglieder


async def kanon_tagesprognose(
    db,
    anlage,
    days: int = 4,
    skip_jitter: bool = False,
    heute: Optional[date] = None,
) -> Optional[KanonPrognose]:
    """Berechnet die kanonische PV-Tagesprognose einer Anlage.

    Quelle ist IMMER die eedc-eigene Prognose (OpenMeteo-Basis × Korrektur) —
    Solcast/SFML sind eigene Pfade. Als OpenMeteo-Basis dient das in der Anlage
    gewählte ``wetter_modell`` (A30/N16, s. u.). ``None`` bei fehlenden
    Koordinaten, fehlender PV-Leistung oder fehlgeschlagenem OpenMeteo-Abruf.
    """
    if not anlage.latitude or not anlage.longitude:
        return None

    # `heute` ist injizierbar, damit Proben den Horizont festnageln können
    # (der Wächter `test_konformitaet_echte_uhr_in_tests.py` verbietet
    # `date.today()` in neuen Proben, und ein Fake-Forecast muss dieselben
    # ISO-Daten tragen wie die Schleife unten). Default unverändert.
    if heute is None:
        heute = date.today()
    tagesdaten = [heute + timedelta(days=o) for o in range(days)]
    invs = await pv_invs_im_horizont(db, anlage, tagesdaten[0], tagesdaten[-1])
    gruppen = orientierungs_gruppen(invs)
    # N31: kWp-Gewicht je (Tag, Gruppe); None = Bestand ändert sich im Horizont
    # nicht (Normalfall → Rechnung bleibt bitgleich zu vorher).
    gewichte = _tages_gewichte(invs, gruppen, tagesdaten)

    gruppen = _gruppen_oder_default(gruppen, invs, heute, anlage)
    if gruppen is None:
        return None

    by_datum = await _fan_out(db, anlage, gruppen, days, skip_jitter)
    if by_datum is None:
        return None

    # Legacy-Skalar (Kaskaden-Miss-Fallback). Function-local Import =
    # Monkeypatch-fähig (Tests patchen live_wetter._get_lernfaktor).
    from backend.api.routes.live_wetter import (
        _get_lernfaktor, _get_lernfaktor_gekappt,
    )
    skalar = await _get_lernfaktor(anlage.id, db)
    # ⭐ **N-551: für die gekappten Slots der zweite Faktor.** `skalar` ist auf
    # der **rohen** Tagesprognose gelernt (`pv_prognose_kwh`, W1); `om_slots`
    # unten sind an der AC-/WR-Grenze bereits **gekappt**. Der rohe Faktor
    # rechnete die Abregelung dort ein zweites Mal heraus (an einer Messkopie
    # mit 12-kW-Grenze −12,4 %). `None`, solange zu wenige Tage ein
    # `lern_soll_kwh` tragen — dann bleibt es beim bisherigen Verhalten.
    skalar_gekappt = await _get_lernfaktor_gekappt(anlage.id, db)
    # Päckchen CC: Wächter «Korrektur nur, wenn sie hilft» — je Tag einmal gemessen (Tagescache im Service).
    nutzen = await _korrektur_nutzen(db, anlage.id, heute)

    # #347/#354: AC-Grenze. Sie kann dem Erzeuger selbst gehören (BKW) oder
    # dem Wechselrichter, dem er zugeordnet ist (PV-String) — beides löst
    # `zuordne_grenzen` auf. Nur wenn überhaupt eine gepflegt ist, wird je
    # Komponente gerechnet; sonst bleibt der Pfad unverändert.
    grenzen = zuordne_grenzen(
        invs, await _wechselrichter(db, anlage), await _speicher(db, anlage)
    )
    kappung_aktiv = any(grenze for grenze, _ in grenzen.values())

    kx = _KanonKontext(
        tagesdaten=tagesdaten, invs=invs, gruppen=gruppen, gewichte=gewichte,
        by_datum=by_datum, skalar=skalar, skalar_gekappt=skalar_gekappt,
        grenzen=grenzen, kappung_aktiv=kappung_aktiv,
        korrektur_ausgesetzt=bool(nutzen is not None and nutzen.ausgesetzt),
    )
    tage: list[Optional[KanonTag]] = []
    for offset in range(days):
        tage.append(await _kanon_tag(db, anlage, kx, offset))

    prognose = await _prognose_mit_heute(db, anlage, heute, tage, skalar)
    prognose.korrektur_ausgesetzt = kx.korrektur_ausgesetzt
    prognose.korrektur_nutzen = nutzen
    return prognose


async def _korrektur_nutzen(db, anlage_id: int, heute: date) -> Optional[KorrekturNutzen]:
    """Der Wächter-Stand (Päckchen CC) — ``None``, wenn er nicht ermittelt werden konnte (dann gilt die Korrektur).

    Aufruf über das Modul (``pkn.korrektur_nutzen``) — Monkeypatch-fähig wie ``_get_lernfaktor``.
    """
    from backend.services import prognose_korrektur_nutzen as pkn

    try:
        return await pkn.korrektur_nutzen(db, anlage_id, heute)
    except Exception as e:  # der Kanon darf am Wächter nicht sterben
        logger.warning("Korrektur-Wächter übersprungen (Anlage %s): %s: %s", anlage_id, type(e).__name__, e)
        return None


@dataclass
class _KanonKontext:
    """Was jeder Prognosetag liest — je Anfrage einmal gebaut, danach nur gelesen.

    Feldnamen = die lokalen Namen von `kanon_tagesprognose` vor RF-21.
    """

    tagesdaten: list[date]
    invs: list[Investition]
    gruppen: list[Orientierungsgruppe]
    gewichte: Optional[list[list[float]]]
    by_datum: list[dict]
    skalar: Optional[float]
    skalar_gekappt: Optional[float]
    grenzen: dict
    kappung_aktiv: bool
    #: Päckchen CC: Wächter «Korrektur nur, wenn sie hilft» — `True` ⇒ Faktor 1,0 auf allen Tagen des Horizonts.
    korrektur_ausgesetzt: bool = False


@dataclass
class _Einsammlung:
    """Je Orientierungsgruppe der Rohstand EINES Prognosetags, noch ungekappt."""

    roh_stunden: list[list[float]]
    roh_tageswert: list[float]
    roh_gewicht: list[float]
    vorhanden: list[bool]
    groups_present: int
    wetter_bew: Optional[list]
    wetter_nieder: Optional[list]
    wetter_code: Optional[list]
    #: Das Tages-Symbol der ersten liefernden Gruppe (`KanonTag.wetter_symbol`).
    wetter_symbol: Optional[str] = None


@dataclass
class _TagesSlots:
    """Die über alle Gruppen summierten Slots EINES Prognosetags (veränderlich, je Tag neu)."""

    om_slots: list[float]
    roh_slots: list[float]
    abregelung_slots: list[float]
    grenzen_kw: dict
    pv_ertrag_sum: float
    has_hourly: bool


def _gruppen_oder_default(
    gruppen: list[Orientierungsgruppe], invs: list[Investition], heute: date, anlage,
) -> Optional[list[Orientierungsgruppe]]:
    """Die Fan-out-Gruppen — ohne gepflegte Orientierung eine Default-Gruppe, ``None`` ohne kWp."""
    if not gruppen:
        # Keine Modul-Orientierung gepflegt → eine Default-Gruppe (Süd/35°),
        # damit Bestandsanlagen ohne Orientierungs-Pflege weiter eine Prognose
        # erhalten.
        # F-58: deren kWp ist die Σ der Erzeuger im Horizont — der gepflegte
        # `anlage.leistung_kwp` bleibt Fallback für Bestände ganz ohne
        # Erzeuger-Investitionen. Er ist hier der Multiplikator des gesamten
        # Prognose-Ertrags; eine veraltete Zahl zieht die ganze Prognosen-Seite
        # mit (dieselbe Wirkung wie N-J, nur mit anderer Ursache).
        kwp = anlagen_kwp(
            invs, heute, mit_bkw=True, referenzwert=anlage.leistung_kwp,
        )
        if kwp <= 0:
            return None
        gruppen = [Orientierungsgruppe(neigung=35, ausrichtung=0, kwp=kwp)]
    return gruppen


async def _fan_out(db, anlage, gruppen, days: int, skip_jitter: bool) -> Optional[list[dict]]:
    """Je Orientierungsgruppe ein OpenMeteo-Abruf → Tag-Index je Gruppe; ``None``, wenn keine Gruppe liefert."""
    system_losses = resolve_system_losses(await lade_aktive_prognose(db, anlage.id))

    # A30/N16: das in der Anlage gewählte Wettermodell — in derselben Form wie
    # `prefetch_service` und `/solar-prognose` (WETTER_MODELLE-Key; die Kaskade
    # „bevorzugtes Modell + best_match für die Tage jenseits seines Horizonts"
    # steckt in `get_solar_prognose`, hier wird nichts nachgebaut).
    #
    # Bis dahin rechnete der Kanon IMMER mit best_match, während Live-Wetter,
    # 14-Tage-Wettertabelle und die OpenMeteo-Spalte in `/solar-prognose` das
    # gewählte Modell schon nutzten: dieselbe Seite zeigte für denselben Tag
    # OM-Balken aus Modell A und den eedc-Wert aus Modell B, und der MQTT-/HA-
    # Export folgte dem Kanon (= best_match). Für `wetter_modell="auto"` — den
    # Default — ändert sich dadurch nichts.
    wetter_modell = getattr(anlage, "wetter_modell", None) or "auto"

    # Fan-out: pro Orientierungsgruppe ein get_solar_prognose (eigener Cache-
    # Eintrag, parallel). Aufruf über das Modul (sfs.) — Monkeypatch-fähig.
    coros = [
        sfs.get_solar_prognose(
            latitude=anlage.latitude,
            longitude=anlage.longitude,
            kwp=g.kwp,
            neigung=g.neigung,
            ausrichtung=g.ausrichtung,
            days=days,
            system_losses=system_losses,
            wetter_modell=wetter_modell,
            skip_jitter=skip_jitter,
        )
        for g in gruppen
    ]
    ergebnisse = await asyncio.gather(*coros)
    if all(r is None or not getattr(r, "tageswerte", None) for r in ergebnisse):
        return None

    # Pro Gruppe: Tag-Index nach Datum.
    by_datum: list[dict] = []
    for r in ergebnisse:
        if r is None or not getattr(r, "tageswerte", None):
            by_datum.append({})
        else:
            by_datum.append({t.datum: t for t in r.tageswerte})
    return by_datum


async def _kanon_tag(db, anlage, kx: _KanonKontext, offset: int) -> Optional[KanonTag]:
    """``tage[offset]`` — ``None``, wenn keine Gruppe diesen Tag lieferte."""
    datum = kx.tagesdaten[offset]
    datum_iso = datum.isoformat()
    mitglieder = (
        _kappungs_mitglieder(kx.invs, kx.gruppen, datum, kx.grenzen)
        if kx.kappung_aktiv
        else None
    )
    ein = _einsammeln(kx.gruppen, kx.by_datum, kx.gewichte, offset, datum_iso)
    kappen, gekappte, kapp_faktoren = _kappen(ein.roh_stunden, kx.gruppen, mitglieder)
    s = _summiere_slots(kx.gruppen, ein, mitglieder, kappen, gekappte, kapp_faktoren)

    # #306: untergewichtet, wenn nicht alle Gruppen den Tag lieferten.
    om_vollstaendig = ein.groups_present == len(kx.gruppen)

    if ein.groups_present == 0:
        return None

    if not om_vollstaendig:
        return _unvollstaendiger_tag(datum_iso, ein.groups_present, kx.gruppen, ein.wetter_symbol)

    return await _korrigierter_tag(db, anlage, kx, datum, datum_iso, ein, s, kappen, om_vollstaendig)


def _einsammeln(gruppen, by_datum: list[dict], gewichte, offset: int, datum_iso: str) -> _Einsammlung:
    """Je Gruppe den Prognosetag einsammeln — Stunden, Tageswert, kWp-Gewicht, Wetter."""
    groups_present = 0
    wetter_bew = wetter_nieder = wetter_code = wetter_symbol = None

    # Erst einsammeln, dann kappen: die AC-Grenze eines Wechselrichters gilt
    # für **alle** seine Strings gemeinsam, und die können in verschiedenen
    # Orientierungsgruppen liegen (#354). Eine Kappung mitten in dieser
    # Schleife sähe immer nur eine Gruppe und ließe denselben
    # Wechselrichter mehrfach bis an seine Grenze liefern.
    roh_stunden: list[list[float]] = [[] for _ in gruppen]
    roh_tageswert: list[float] = [0.0] * len(gruppen)
    roh_gewicht: list[float] = [1.0] * len(gruppen)
    vorhanden: list[bool] = [False] * len(gruppen)

    for grp_idx in range(len(gruppen)):
        tag = by_datum[grp_idx].get(datum_iso)
        if tag is None:
            continue
        groups_present += 1
        vorhanden[grp_idx] = True
        # N31: Anteil der an DIESEM Tag aktiven kWp der Gruppe (1.0, wenn
        # sich im Horizont nichts ändert). Ein Faktor 0 ist kein fehlender
        # Tag — die Gruppe hat an diesem Tag legitim keinen Ertrag.
        roh_gewicht[grp_idx] = (
            gewichte[offset][grp_idx] if gewichte is not None else 1.0
        )
        roh_stunden[grp_idx] = list(getattr(tag, "stunden_kw", None) or [])
        roh_tageswert[grp_idx] = getattr(tag, "pv_ertrag_kwh", 0.0) or 0.0
        # Wetter ist standort- (nicht orientierungs-)abhängig → erste
        # liefernde Gruppe genügt für die Kaskaden-Klassifikation.
        if wetter_bew is None:
            wetter_bew = getattr(tag, "stunden_bewoelkung", None)
            wetter_nieder = getattr(tag, "stunden_niederschlag", None)
            wetter_code = getattr(tag, "stunden_wetter_code", None)
        if wetter_symbol is None:
            wetter_symbol = getattr(tag, "wetter_symbol", None)

    return _Einsammlung(
        roh_stunden=roh_stunden, roh_tageswert=roh_tageswert, roh_gewicht=roh_gewicht,
        vorhanden=vorhanden, groups_present=groups_present,
        wetter_bew=wetter_bew, wetter_nieder=wetter_nieder, wetter_code=wetter_code, wetter_symbol=wetter_symbol,
    )


def _kappen(
    roh_stunden: list[list[float]], gruppen, mitglieder: Optional[list[list[Mitglied]]],
) -> tuple[bool, Optional[list[list[float]]], Optional[list[float]]]:
    """Stündlich an der AC-Grenze kappen — ``(kappen, gekappte, kapp_faktoren)``."""
    # #347/#354: gepflegte AC-Grenze ⇒ je Komponente rechnen und stündlich
    # kappen. Das ersetzt das kWp-Tagesgewicht (`gew`) — die Mitglieder
    # sind bereits die an DIESEM Tag aktiven, die Gewichtung steckt also in
    # der Mitgliederliste statt in einem Skalar.
    #
    # Gruppen ohne Stundenprofil (OpenMeteo-Schätzpfad) liegen mit einer
    # leeren Liste dabei und tragen zur Pool-Summe nichts bei. Für sie
    # bleibt es beim `gew`-Pfad — eine Grenze auf einen Tageswert
    # anzuwenden, für den es kein Profil gibt, wäre der kWp-Deckel, gegen
    # den dieses Modul geschrieben ist.
    kappen = mitglieder is not None and hat_kappung(mitglieder)
    gekappte: Optional[list[list[float]]] = None
    # ⚠ **Baufalle, seit S3b entschärft:** diese Variable hiess bis zum
    # 22.09.2026 `faktoren` — genauso wie die **Korrektur**faktoren, die
    # weiter unten (`korrekturfaktoren_fuer_tag`) an denselben Namen
    # gebunden werden. Zwei voellig verschiedene Groessen, ein Name, 70
    # Zeilen auseinander; wer dazwischen etwas einfuegt, greift leicht die
    # falsche ab.
    kapp_faktoren: Optional[list[float]] = None
    if kappen:
        gruppen_kwp = [g.kwp for g in gruppen]
        gekappte = kappe_profile(roh_stunden, gruppen_kwp, mitglieder)
        kapp_faktoren = kappungs_faktoren(roh_stunden, gruppen_kwp, mitglieder)
    return kappen, gekappte, kapp_faktoren


def _summiere_slots(
    gruppen, ein: _Einsammlung, mitglieder, kappen: bool, gekappte, kapp_faktoren,
) -> _TagesSlots:
    """Die Gruppen slot-weise summieren — gekappt je Komponente oder mit dem kWp-Tagesgewicht."""
    s = _TagesSlots(
        om_slots=[0.0] * 24,
        # ⭐ **S3b: die UNGEKAPPTE Rohreihe daneben.** `om_slots` traegt nach
        # der Kappung die gekappten Werte — die Differenz zur Rohprognose ist
        # der Abregelungsverlust, und sie laesst sich danach nicht mehr
        # zurueckrechnen. Sie entsteht deshalb hier mit, im selben Durchgang.
        roh_slots=[0.0] * 24,
        abregelung_slots=[0.0] * 24,
        grenzen_kw={},
        pv_ertrag_sum=0.0,
        has_hourly=False,
    )
    for grp_idx in range(len(gruppen)):
        if not ein.vorhanden[grp_idx]:
            continue
        stunden_kw = ein.roh_stunden[grp_idx]
        tages_kwh = ein.roh_tageswert[grp_idx]
        gew = ein.roh_gewicht[grp_idx]
        grp_mitglieder = mitglieder[grp_idx] if mitglieder is not None else None

        if kappen and grp_mitglieder and stunden_kw:
            _gekappte_gruppe(s, grp_idx, stunden_kw, tages_kwh, grp_mitglieder, gekappte, kapp_faktoren)
        else:
            _ungekappte_gruppe(s, stunden_kw, tages_kwh, gew)
    return s


def _gekappte_gruppe(
    s: _TagesSlots, grp_idx: int, stunden_kw: list, tages_kwh: float,
    grp_mitglieder: list[Mitglied], gekappte, kapp_faktoren,
) -> None:
    """Eine Gruppe mit Kappungs-Mitgliedern: gekappte Slots, Rohreihe und Verlust daneben (S3b)."""
    werte = gekappte[grp_idx] if gekappte is not None else []
    s.pv_ertrag_sum += tages_kwh * (
        kapp_faktoren[grp_idx] if kapp_faktoren is not None else 1.0
    )
    if any(werte):
        s.has_hourly = True
        for h in range(min(24, len(werte))):
            s.om_slots[h] += werte[h]
            roh = float(stunden_kw[h] or 0.0) if h < len(stunden_kw) else 0.0
            s.roh_slots[h] += roh
            # `max(0, …)` ist keine Vorsicht, sondern die Definition:
            # gekappt ist nie mehr als roh.
            s.abregelung_slots[h] += max(0.0, roh - werte[h])
    for m in grp_mitglieder:
        if m.grenze_kw is not None and m.grenze_kw > 0 and m.grenz_id is not None:
            s.grenzen_kw.setdefault(str(m.grenz_id), round(float(m.grenze_kw), 2))


def _ungekappte_gruppe(s: _TagesSlots, stunden_kw: list, tages_kwh: float, gew: float) -> None:
    """Eine Gruppe ohne Kappung: Slots mit dem kWp-Tagesgewicht (N31), roh == gekappt."""
    s.pv_ertrag_sum += tages_kwh * gew
    if stunden_kw and any(v for v in stunden_kw):
        s.has_hourly = True
        for h in range(min(24, len(stunden_kw))):
            gewichtet = (stunden_kw[h] or 0.0) * gew
            s.om_slots[h] += gewichtet
            # Ungekappte Gruppe: roh == gekappt, Verlust 0.
            s.roh_slots[h] += gewichtet


def _unvollstaendiger_tag(datum_iso: str, groups_present: int, gruppen, wetter_symbol: Optional[str] = None) -> KanonTag:
    """Teil-Fan-out (#306): der Tag trägt das Flag, aber keine Zahl."""
    # Ein Teil-Fan-out liefert KEINEN Tageswert — er lieferte bis hier
    # einen um die fehlenden Gruppen untergewichteten, und der ist keine
    # kleinere Wahrheit, sondern eine falsche Zahl. Knallfrosch (simon42
    # T89667 #306, 08.09.2026): PV1 20,24 kWp + PV2 1,74 kWp, der
    # HA-Sensor „PV-Prognose heute" stand für je eine volle Stunde auf
    # **7,9 statt 92,3 kWh** — genau dem Anteil der kleinen Anlage,
    # zweimal an zwei Tagen. Jede Gruppe hat ihren eigenen Cache-Key
    # (Neigung/Ausrichtung); fällt ein Abruf aus, landet nur SEIN Key im
    # Negativ-Cache, die übrigen behalten ihren gültigen Eintrag.
    #
    # ⛔ Warum hier und nicht bei den Lesern: `om_vollstaendig` gibt es
    # seit #306, aber von SECHS Konsumenten des Kanons hat es genau
    # EINER je gelesen — `live_wetter` für die Frage, ob der Tageswert
    # eingefroren werden darf. Anzeige, MQTT-/HA-Export, Prognosen-
    # Vergleich, /solar-prognose und die Energieprofil-Tagesprognose
    # nahmen den kollabierten Wert unbesehen. Eine Invariante, an die
    # jeder Leser denken muss, ist keine.
    #
    # Das Stundenprofil fällt mit: es ist um dieselben Gruppen zu klein,
    # und die Kanon-Invariante lautet „Tageswert == Σ Export-Slots".
    # Das Flag bleibt am Tag stehen, damit „unvollständig abgerufen"
    # vom Fall „gar kein Ergebnis" (`None`) unterscheidbar ist —
    # `live_wetter` liest genau diesen Unterschied.
    logger.warning(
        "Prognose-Fan-out unvollständig für %s: %d von %d "
        "Orientierungsgruppen geliefert — kein Tageswert für diesen Tag "
        "(ein untergewichteter wäre eine falsche Zahl, #306)",
        datum_iso, groups_present, len(gruppen),
    )
    return KanonTag(
        datum=datum_iso,
        om_kwh=None,
        eedc_kwh=None,
        vm_kwh=None,
        nm_kwh=None,
        profil=None,
        om_stundenprofil_kwh=None,
        om_vollstaendig=False,
        wetter_symbol=wetter_symbol,
    )


async def _korrigierter_tag(
    db, anlage, kx: _KanonKontext, datum: date, datum_iso: str,
    ein: _Einsammlung, s: _TagesSlots, kappen: bool, om_vollstaendig: bool,
) -> KanonTag:
    """Ein vollständiger Tag: eedc-Korrektur je Energie-Slot oder OpenMeteo-Schätzpfad."""
    if s.has_hourly:
        faktoren = await korrekturfaktoren_fuer_tag(
            db,
            anlage_id=anlage.id,
            lat=anlage.latitude,
            lon=anlage.longitude,
            datum=datum,
            stunden_bewoelkung=ein.wetter_bew,
            stunden_niederschlag=ein.wetter_nieder,
            stunden_wetter_code=ein.wetter_code,
        )
        # N-551: `om_slots` sind die **gekappten** Slots ⇒ der Rückfall für
        # Stunden ohne Korrekturprofil ist der auf der gekappten Basis
        # gelernte Faktor (sonst der bisherige Roh-Faktor).
        rueckfall = kx.skalar_gekappt if kx.skalar_gekappt is not None else kx.skalar
        kaskade = korrigiere_tagesprofil(s.om_slots, faktoren, fallback_faktor=rueckfall)
        korrektur_je_slot = _korrektur_je_slot(faktoren, rueckfall, kx.korrektur_ausgesetzt)
        # Päckchen CC: Wächter «Korrektur nur, wenn sie hilft» — ausgesetzt ⇒ Faktor 1,0 (die gekappte Rohreihe).
        # Die Kaskade ist trotzdem gerechnet; sie reist als `kaskade_stundenprofil_kwh` zur Persistenz.
        profil = (
            korrigiere_tagesprofil(s.om_slots, [None] * 24, fallback_faktor=None)
            if kx.korrektur_ausgesetzt else kaskade
        )
        eedc_kwh = profil.tageswert_kwh
        om_kwh = round(sum(s.om_slots), 1)
        vm_kwh, nm_kwh = vm_nm_split(
            profil.stundenprofil_export_kwh, datum_iso, anlage.longitude
        )
    else:
        # OpenMeteo-Schätzpfad (Tagessumme ohne Hourly): Tages-Ertrag ×
        # Skalar, kein Profil (bisheriges Verhalten, eedc_prognose_service).
        profil = kaskade = korrektur_je_slot = None
        # ⚠ **Hier bleibt der ROHE Faktor** (N-551): `pv_ertrag_sum` ist der
        # ungekappte OpenMeteo-Tagesertrag — dieselbe Basis, auf der der
        # Skalar gelernt wurde. Der gekappte Faktor gehört nur dorthin, wo
        # die Reihe selbst gekappt ist (Stundenpfad oben).
        # Päckchen CC: ausgesetzte Korrektur ⇒ auch hier Faktor 1,0.
        faktor = 1.0 if kx.korrektur_ausgesetzt else (kx.skalar or 1.0)
        eedc_kwh = round(s.pv_ertrag_sum * faktor, 1) if s.pv_ertrag_sum else None
        om_kwh = round(s.pv_ertrag_sum, 1) if s.pv_ertrag_sum else None
        vm_kwh = nm_kwh = None

    return KanonTag(
        datum=datum_iso,
        om_kwh=om_kwh,
        eedc_kwh=eedc_kwh,
        vm_kwh=vm_kwh,
        nm_kwh=nm_kwh,
        profil=profil,
        om_stundenprofil_kwh=[round(v, 3) for v in s.om_slots] if s.has_hourly else None,
        om_vollstaendig=om_vollstaendig,
        # S3b: nur wo ueberhaupt gekappt wird — sonst bleibt der Sensor weg
        # (ADR-002/P4: **0 ist ein Wert**, „nicht gekappt" ist keiner).
        abregelung_om_kwh=(
            round(sum(s.abregelung_slots), 2) if (kappen and s.has_hourly) else None
        ),
        abregelung_om_stundenprofil_kwh=(
            [round(v, 3) for v in s.abregelung_slots] if (kappen and s.has_hourly) else None
        ),
        grenzen_kw=(s.grenzen_kw or None) if kappen else None,
        kaskade_stundenprofil_kwh=list(kaskade.stundenprofil_export_kwh) if kaskade is not None else None,
        wetter_symbol=ein.wetter_symbol,
        korrektur_je_slot=korrektur_je_slot,
    )


#: Stufen-Schlüssel des Feldes `KanonTag.korrektur_je_slot` neben denen der Kaskade (`PROFIL_TYP_*`): der Slot fiel auf
#: den Legacy-Lernfaktor zurück (`_get_lernfaktor`/`_get_lernfaktor_gekappt`) bzw. rechnet ohne jede Korrektur (1,0).
STUFE_RUECKFALL = "rueckfall"
STUFE_OHNE = "ohne"


@dataclass(frozen=True)
class SlotKorrektur:
    """Stufe und Faktor EINES Slots (`KanonTag.korrektur_je_slot`).

    ``faktor`` = der Faktor, mit dem `profil` diesen Slot rechnet (ausgesetzte Korrektur ⇒ 1,0); ``faktor_kaskade`` =
    der Faktor der Kaskaden-Reihe (`kaskade_stundenprofil_kwh`), gleich ``faktor``, solange nichts ausgesetzt ist.
    ``stufe`` = `PROFIL_TYP_*` des Treffers, sonst `STUFE_RUECKFALL`/`STUFE_OHNE`; ``bin_key``/``datenpunkte`` wie
    `KorrekturfaktorResult` (Feld bzw. Zelle und deren Stunden bzw. Tage), ``klasse`` = Wetterklasse des Nachschlags.
    """

    stunde: int
    stufe: str
    faktor: float
    faktor_kaskade: float
    klasse: Optional[str] = None
    bin_key: Optional[str] = None
    datenpunkte: Optional[int] = None


def _korrektur_je_slot(faktoren, rueckfall: Optional[float], ausgesetzt: bool) -> Optional[list[SlotKorrektur]]:
    """Das Feld `KanonTag.korrektur_je_slot` aus den Ergebnissen derselben Nachschläge (`Tagesfaktoren.je_stunde`).

    Der Faktor je Slot kommt aus `slot_faktor` — derselben Auswahl, mit der `korrigiere_tagesprofil` rechnet. `None`,
    wenn die Faktoren keine Ergebnisse tragen (Attrappe).
    """
    je_stunde = getattr(faktoren, "je_stunde", None)
    if je_stunde is None:
        return None
    slots: list[SlotKorrektur] = []
    for e in je_stunde:
        r = e.ergebnis
        f_kaskade = slot_faktor(r.faktor if r is not None else None, rueckfall)
        if r is not None:
            stufe = r.stufe
        else:
            stufe = STUFE_RUECKFALL if rueckfall is not None else STUFE_OHNE
        slots.append(SlotKorrektur(
            stunde=e.stunde, stufe=stufe,
            # ausgesetzt ⇒ `profil` ist `korrigiere_tagesprofil(om_slots, [None] * 24, fallback_faktor=None)`, also 1,0.
            faktor=slot_faktor(None, None) if ausgesetzt else f_kaskade,
            faktor_kaskade=f_kaskade, klasse=e.klasse,
            bin_key=r.bin_key if r is not None else None, datenpunkte=r.datenpunkte if r is not None else None,
        ))
    return slots


async def _prognose_mit_heute(
    db, anlage, heute: date, tage: list[Optional[KanonTag]], skalar: Optional[float],
) -> KanonPrognose:
    """Die Tage plus die rollenden „heute"-Größen (IST bisher, Rest, nachgeführt)."""
    # Rollende „heute"-Größen aus den korrigierten Slots + IST.
    rest_heute = ist_bisher = heute_rollend = ist_roh = None
    ist_bis_slot: Optional[int] = None
    heute_tag = tage[0] if tage else None
    if heute_tag is not None:
        from backend.services.energie_profil.pv_ist_heute import pv_ist_heute
        now = datetime.now(_BERLIN_TZ)
        # „Bereits erzeugt" ist GEMESSEN und hängt an keiner Prognose. Es steht
        # deshalb vor der Profil-Weiche: sonst nimmt ein ausgefallener
        # Wetterabruf — seit dem Teil-Fan-out-Riegel oben auch ein teilweise
        # ausgefallener — dem Anwender eine Zahl mit, die eedc selbst gemessen
        # hat. Das gilt genauso für den OpenMeteo-Schätzpfad (Tageswert ohne
        # Stundenprofil), der den IST-Wert bis hierher ebenfalls verlor.
        # HA-Bauform S5 (S5-R1): die IST-Stunden von heute aus `stunden_der_tage` (an einem Kanal-Tag die Mischzeilen).
        # N-852: über `pv_ist_heute` — PV-Module und Balkonkraftwerke ohne sonstige Erzeuger (die Prognose kennt nur
        # sie) — dieselbe Stelle wie *Prognosen → Vergleich*.
        pv_heute = await pv_ist_heute(db, anlage.id, heute)
        ist_p = pv_heute.profil()
        # N-544: bis wohin reicht diese Summe? Der hoechste Slot, der einen
        # Messwert beigesteuert hat — `ist_profil` summiert jede Zeile mit
        # `pv_kw`, unabhaengig von `now.hour`. Wer eine SOLL-Summe daneben
        # stellt (P6), braucht genau diese Grenze und nicht die Uhr.
        # N-784: `ist_profil` legt die Mischzeilen eines Kanal-Tags auf den
        # Backward-Slot — die Grenze ist damit an jedem Tag ein Backward-Index.
        # Zählerlücken wie HA: ein gebündelter Slot trägt Energie in der Summe, also reicht die Summe bis zu ihm.
        from backend.core.berechnungen.prognose_nachfuehrung import messgrenze_slot

        ist_bis_slot = messgrenze_slot(ist_p.slots_kw, ist_p.buendel_stunden)
        # Harte Regel «Zähler und HA-Parität» Nr. 2 b/c (Etappe 1, Lauf 9): «Ist bis jetzt» hat einen Wert, wenn der
        # PV-Zähler heute geliefert hat — eine Stunde mit Wert (auch 0) oder ein Bündel; an einem Bestandstag mit
        # lieferndem sonstigem Erzeuger die Tagessumme der PV-Zähler. Sonst hat er keinen (bis Lauf 9: 0,0 — die
        # Abweichung im Export stand dann auf −100 %).
        if ist_bis_slot is not None or pv_heute.summe_kwh is not None:
            ist_roh = ist_p.tageswert_kwh
            ist_bisher = round(ist_roh, 1)
    nf = _Nachfuehrung()
    if heute_tag is not None and heute_tag.profil is not None:
        nf = _nachfuehrung(heute_tag.profil.stunden_kwh, now, ist_roh, ist_bis_slot)
        rest_heute = nf.rest_kwh
        # N-835: «heute (nachgeführt)» = IST bis zur Grenze + nachgeführte Slots NACH der Grenze (nicht «+ Rest ab
        # der Uhr»: die Stunden zwischen letzter Messstunde und Uhr fielen sonst heraus). «Rest heute» bleibt an der Uhr.
        heute_rollend = nf.heute_kwh

    return KanonPrognose(
        tage=tage,
        rest_heute_kwh=rest_heute,
        ist_bisher_kwh=ist_bisher,
        heute_rollend_kwh=heute_rollend,
        skalar_fallback=skalar,
        ist_bisher_bis_slot=ist_bis_slot,
        nachfuehr_faktor=nf.faktor,
        soll_bisher_kwh=nf.soll_bisher_kwh,
        rest_modell_kwh=nf.rest_modell_kwh,
    )


@dataclass
class _Nachfuehrung:
    """Ergebnis von `_nachfuehrung` — ohne Stundenprofil alles `None`."""
    rest_kwh: Optional[float] = None
    rest_modell_kwh: Optional[float] = None
    faktor: Optional[float] = None
    soll_bisher_kwh: Optional[float] = None
    #: N-835: «heute (nachgeführt)» — IST bis zur Grenze + nachgeführte Slots nach der Grenze.
    heute_kwh: Optional[float] = None


def _nachfuehrung(slots, now, ist_roh: Optional[float], ist_bis_slot: Optional[int]) -> _Nachfuehrung:
    """Rest heute aus dem Modell (#339) und nachgeführt aus dem gemessenen Vormittag (Päckchen CC, Variante K).

    #339: laufende Stunde anteilig nach verstrichenen Minuten. Backward-Konvention (#144): Slot N = Energie [N-1, N),
    also ist slots[now.hour] bereits abgelaufen und slots[now.hour + 1] die laufende Stunde. Ohne den frac-Term sinkt
    der Rest nur einmal je Stunde in EINEM Sprung (bei kleinen Anlagen 5–8 kWh) statt gleichmäßig.

    Nachführung: SOLL bisher = Σ Slots bis einschließlich der IST-Grenze (N-544, `soll_bisher_kwh` — dieselbe Summe wie
    die Abweichungs-Ampel), SOLL Tag = Σ Slots, `f = nachfuehr_faktor(IST, SOLL bisher, SOLL Tag)` mit dem ungerundeten
    IST (`ist_roh`); ohne IST-Messung (`ist_bis_slot is None`) ist `f = 1,0` und der Rest bleibt das Modell. Formeln im
    Layer `core/berechnungen/prognose_nachfuehrung.py`.

    N-835: «heute (nachgeführt)» (`heute_kwh`) beginnt an der Grenze, nicht an der Uhr — IST bis zur Grenze + f × Σ Slots
    nach der Grenze (`heute_nachgefuehrt_kwh`); ohne Messung zählen alle Slots.
    """
    from backend.core.berechnungen.prognose_nachfuehrung import (
        heute_nachgefuehrt_kwh,
        nachfuehr_faktor,
        rest_nachgefuehrt_kwh,
        soll_bisher_kwh,
    )

    rest_modell = rest_aus_slots(slots, now)
    soll_bisher = soll_bisher_kwh(slots, ist_bis_slot)
    faktor = nachfuehr_faktor(
        ist_roh if ist_bis_slot is not None else None, soll_bisher, sum(float(v or 0.0) for v in slots),
    )
    return _Nachfuehrung(
        rest_kwh=rest_nachgefuehrt_kwh(rest_modell, faktor),
        rest_modell_kwh=rest_modell,
        faktor=round(faktor, 3),
        soll_bisher_kwh=round(soll_bisher, 2) if soll_bisher is not None else None,
        heute_kwh=heute_nachgefuehrt_kwh(ist_roh if ist_bis_slot is not None else None, slots, ist_bis_slot, faktor),
    )


def rest_aus_slots(slots, jetzt) -> Optional[float]:
    """Rest des Tages aus 24 Backward-Slots (kWh): laufende Stunde anteilig + Σ danach.

    Die #339-Rechnung des Kanons, herausgezogen, damit **jede** Prognosequelle
    denselben Rest bildet. Vorher hatte der Live-Pfad diese Größe nur für die
    eedc-Quelle; Solcast/SFML liefen weiter über den Kanon, und in *Cockpit →
    Live* standen dann Kopfzahl (gewählte Quelle) und Rest (eedc) nebeneinander,
    ohne dass die Summe aufging (Burkard #401, rapahl PN 91821, 2026-08-30).

    ⛔ NICHT durch ``_tagesprojektion`` (``routes/prognosen.py``) ersetzen: die
    ist ein Tageswert (IST bis zur Messgrenze + ganze Slots danach, N-835), kein
    Rest ab der Uhr — ohne den frac-Term sinkt ein Rest einmal je Stunde in
    EINEM Sprung statt gleichmäßig.

    Backward-Konvention (#144): Slot N = Energie [N-1, N), also ist
    ``slots[jetzt.hour]`` bereits abgelaufen und ``slots[jetzt.hour + 1]`` die
    laufende Stunde. ``None`` bei fehlendem Profil — eine Quelle ohne
    Stundenwerte bekommt keinen geschätzten Rest.
    """
    if not slots:
        return None
    frac = 1.0 - jetzt.minute / 60.0
    laufend = frac * slots[jetzt.hour + 1] if jetzt.hour + 1 < len(slots) else 0.0
    return round(laufend + sum(slots[h] for h in range(jetzt.hour + 2, len(slots))), 1)


def vm_nm_split(
    export_slots, datum_iso: str, longitude: Optional[float]
) -> tuple[Optional[float], Optional[float]]:
    """Splittet die korrigierten Export-Slots am Solar-Noon (Backward-Slots).

    Slot ``h`` = Energie im Intervall ``[h-1, h)``. Konsistent zur
    ``_berechne_tageshaelfte``-Logik im Prognosen-Vergleich.
    """
    if longitude is None:
        return None, None
    noon = sfs._solar_noon_hour(datum_iso, longitude)
    vm = 0.0
    nm = 0.0
    for h in range(24):
        wert = export_slots[h] if h < len(export_slots) else 0.0
        slot_start = h - 1
        if h <= noon:
            vm += wert
        elif slot_start >= noon:
            nm += wert
        else:
            frac_vm = max(0.0, min(1.0, noon - slot_start))
            vm += wert * frac_vm
            nm += wert * (1 - frac_vm)
    return round(vm, 1), round(nm, 1)
