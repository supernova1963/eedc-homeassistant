"""Werkbank-Operation «Werte vor dem Sensorbeginn verwerfen» (HA-Bauform S3, E-S3-5; Bauplan §7, Entscheid S3-E2).

**Was sie tut.** Für **ein** zugeordnetes Feld (einen Zählerkanal ``basis:<feld>`` bzw. ``inv:<id>:<feld>``) und einen
Zeitpunkt ``t`` (Vorbelegung: Beginn der jüngsten Quelle = des neuen Sensors) verwirft sie die Werte des alten Sensors
in **beiden Schichten, feldgenau, ohne eine Zeile zu löschen** (außer den Kanalzeilen der älteren Quellen und den verzeichneten Wechseln davor):

* **Kanalschicht** (``services/kanal/verwerfen.py``): ``kanal_statistik``-Zeilen der älteren Quellen mit ``start_ts < t``
  löschen; die ``kanal_quelle``-Zeilen bleiben als Herkunft mit Marke ``verworfen_ts``.
* **Bestand** (hier): für die Tage, deren Tagesfenster ganz vor ``t`` liegt, in ``TagesEnergieProfil`` (Stunden) und
  ``TagesZusammenfassung`` (Tag) **nur die Schlüssel dieses Feldes** leeren, über die Provenance-Schreiber mit Quelle
  ``verworfen:werkbank``: den ``komponenten_kwh``-Eintrag (Beitragsschicht ``komponenten_beitraege``: genau die Ziel-Schlüssel,
  in die **allein** dieses Feld schreibt — einen Schlüssel, den ein anderes Feld derselben Investition speist, lässt sie stehen,
  Abschnitt 2p, P1), bei ``basis:einspeisung``/``basis:netzbezug`` dazu die Achsenspalte der Stunde und den
  ``spannen``-Eintrag der Achse; bei ``basis:pv_gesamt`` statt der geteilten Spalte ``pv_kw`` die aus dem Anlagenwert
  zerlegten Geräte-Einträge (#406-Marke ``kwp_anteil``; ⛔ H-5 im Bericht E-S3-5).
  **Monate mit Abschluss bleiben unberührt** — eedc erkennt den Abschluss an der ``Monatsdaten``-Zeile des Monats
  (``monats_fakten/laden.py``: ``monatsdaten_by_ym``; ohne Zeile rechnet der Monat aus den Tagen, Lesart 1).
* **Bleibt stehen:** Wetter, Prognose, Preise, Betriebsart, SoC, andere Geräte, die abgeleiteten Stundengrößen
  (``verbrauch_kw``, ``ueberschuss_kw``, ``defizit_kw``) und die Tagesgrößen daraus, die Marken ``verworfen``/``nachtrag``
  der Tageszeile — und ``TagesEnergieProfil.komponenten``: diese Spalte ist der **Leistungspfad** (Stundenmittel der
  Leistungssensoren, Bauplan S3-R6 / E-S3-1 H-1), nicht der Wert dieses Zählers (⛔ H-3 im Bericht E-S3-5; die Vorschau
  nennt, wie viele Stunden des Geräts er trägt).
* **Verzeichnete Wechsel** des Felds bis zum Ende der ersten Stunde ab ``t`` (etwa ein Wechsel «bleiben» zum Sensor ab ``t``)
  löscht sie über denselben Baustein wie «löschen» (``feld_loeschen.loesche_wechsel``, Bauplan Sensorwechsel Nr. 184/2): sonst
  läse «Aus HA laden» vor ``t`` weiter den alten Sensor (Zuordnung zum Zeitpunkt). Ein späterer Wechsel bleibt, ebenso ein
  «Zähler getauscht» (dieselbe Quelle) mit ``ab_ts`` nach ``t`` — sein Sprung zählte sonst wieder als Menge.

**Ein Lauf, idempotent:** der zweite Lauf findet keine Kanalzeile und keinen Schlüssel mehr und sagt «nichts zu
verwerfen». **Rückweg nur aus einem Vollbackup** (seit S6 des Vollbackups; die Vorschau nennt es). Aktivität in derselben Sitzung
(N-532). Seit dem Rückbau des Korrektur-Kerns (Sensorwechsel Weg B, Sitzung B3a) wieder der Weg von v4.3.1; die Bestands-Bausteine
(``bestand_ziele``, ``leere_bestand``, ``abschluss_monate``, ``_tz_zeilen``) teilt sie mit «Daten vor der Änderung löschen»
(``services/feld_loeschen.py``).

Schwesterdateien: ``services/kanal/verwerfen.py``, ``services/repair_orchestrator.py`` (``_plan_/_execute_verwerfen_…``),
Tests ``test_werkbank_verwerfen_vor_quellbeginn.py``, ``test_werkbank_verwerfen_kommt_nicht_zurueck.py``.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.core.zahlenformat import fmt_datum, fmt_zahl
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.kanal import Kanal
from backend.models.monatsdaten import Monatsdaten
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from backend.services.kanal import verwerfen as kv

logger = logging.getLogger(__name__)

QUELLE = "verworfen:werkbank"
WRITER = "repair_orchestrator:verwerfen_vor_quellbeginn"
_GRUND = "Werkbank «Werte vor dem Sensorbeginn verwerfen»"
#: #406: ein ``komponenten_kwh``-Sub-Key, der aus dem Anlagenwert ``pv_gesamt`` zerlegt wurde (``provenance.ABGELEITET_KWP_ANTEIL``).
_PV_AGGREGAT_MARKE = "kwp_anteil"


# ── Was «dieses Feld» im Bestand ist ────────────────────────────────────────


@dataclass(frozen=True)
class BestandZiele:
    """Die Schlüssel des Bestands, die zu EINEM Feld gehören."""

    #: Achsenspalte der Stundenzeile (nur ``basis:*``), z. B. ``einspeisung_kw``.
    spalte: Optional[str] = None
    #: ``spannen``-Eintrag der Achse (nur ``basis:*``).
    spannen_achse: Optional[str] = None
    #: ``komponenten_kwh``-Schlüssel, in die dieses Feld schreibt (Beitragsschicht).
    tz_keys: frozenset[str] = frozenset()
    #: ``basis:pv_gesamt``: dazu die aus dem Anlagenwert zerlegten Sub-Keys (#406-Marke).
    pv_aggregat: bool = False
    #: Andere Felder, die in dieselben ``komponenten_kwh``-Schlüssel schreiben. Ohne ``nur_eigene`` wird der Eintrag als Ganzes
    #: geleert; mit ``nur_eigene`` sind es die Felder, deretwegen die Schlüssel in ``geteilt`` stehen bleiben.
    mitbetroffen: tuple[str, ...] = ()
    #: Investition (für die Zählung des Leistungspfads, der stehen bleibt — H-3).
    inv_id: Optional[int] = None
    #: «Ein Sensor je Feld», Abschnitt 2p (P1, Regel «die Entscheidung trifft nur dieses Feld»): ``komponenten_kwh``-Schlüssel,
    #: die auch ein anderes Feld derselben Investition speist — sie bleiben stehen und werden nicht geleert (nur mit
    #: ``nur_eigene``; ``tz_keys`` trägt sie dann nicht).
    geteilt: frozenset[str] = frozenset()
    #: Teil 2t (Q4): ein Stand-Feld (``KUMULATIVE_COUNTER_FELDER``) trägt seinen Tageswert in ``komponenten_starts[feld][inv]``
    #: der Tageszeile — ``(feld, inv_id, letzter Kalendertag mit Stunden vor t oder None)``; er gehört allein diesem Feld.
    starts: Optional[tuple[str, str, Optional[date]]] = None


def _basis_ziele(feld: str) -> BestandZiele:
    """Einspeisung/Netzbezug: die Achsenspalte und ihr ``spannen``-Eintrag gehören dem Feld allein. ``pv_gesamt``: die Achse
    ``pv`` ist geteilt (``pv_kw`` = Σ aller PV-/Erzeuger-Zähler der Stunde, #406 wählt je Tag Anlagen- ODER Geräte-Zähler) —
    Spalte und Spanne bleiben; geleert werden die aus dem Anlagenwert zerlegten Tageswerte (⛔ H-5 im Bericht E-S3-5)."""
    from backend.core.berechnungen.spannen import _SPALTE_JE_ACHSE, achse_der_kategorie
    from backend.services.snapshot.keys import BASIS_ZAEHLER_FELDER, _categorize_counter

    if feld not in BASIS_ZAEHLER_FELDER:
        return BestandZiele()
    if feld == "pv_gesamt":
        return BestandZiele(tz_keys=frozenset({feld}), pv_aggregat=True)
    achse = achse_der_kategorie(_categorize_counter(feld, None, None))
    return BestandZiele(spalte=_SPALTE_JE_ACHSE.get(achse or ""), spannen_achse=achse, tz_keys=frozenset({feld}))


def _inv_ziele(inv: Investition, mapping_inv: dict, feld: str, kanal_keys: set[str], *,
               nur_eigene: bool = False) -> BestandZiele:
    """Ziel-Schlüssel über ``investition_beitraege`` — mit der Verfügbarkeit, die die Anlage heute hat (Feld mit Kanal
    oder HA-Sensor), damit Stufen- und Ersatzregeln (Wärmepumpe K3, E-Auto, Sonstiges) wie im Lauf entscheiden.

    ``nur_eigene`` (Abschnitt 2p, P1 — **die Entscheidung trifft nur dieses Feld**): ein Schlüssel, den ein anderes Feld
    derselben Investition speist, gehört nicht diesem Feld allein — er bleibt stehen (``geteilt``). «Speist» heißt: das andere
    Feld schreibt nach der Regel des Typs in ihn, mit dem Feld (geteilter Eintrag, etwa Speicher ``batterie_<id>`` aus Ladung
    und Entladung) oder ohne es (das Feld steht auf «Keine» und ein anderes trägt den Schlüssel heute, etwa ``eauto_<id>`` aus
    ``ladung_kwh`` neben «Heim: Netz»)."""
    from backend.services.snapshot.komponenten_beitraege import _is_sensor_mapping, investition_beitraege

    felder = (mapping_inv or {}).get("felder", {}) or {}

    def hat_quelle(f: str) -> bool:
        return f"inv:{inv.id}:{f}" in kanal_keys or _is_sensor_mapping(felder.get(f))

    from backend.services.snapshot.keys import KUMULATIVE_COUNTER_FELDER

    starts = (feld, str(inv.id), None) if feld in KUMULATIVE_COUNTER_FELDER.get(inv.typ, ()) else None
    beitraege = investition_beitraege(inv, mapping_inv or {}, ist_verfuegbar=lambda f: f == feld or hat_quelle(f))
    ziele = frozenset(b.target_key for b in beitraege if b.feld == feld)
    andere = [b for b in beitraege if b.feld != feld]
    if nur_eigene:
        andere += investition_beitraege(inv, mapping_inv or {}, ist_verfuegbar=lambda f: f != feld and hat_quelle(f))
    mit = tuple(sorted({f"inv:{inv.id}:{b.feld}" for b in andere if b.target_key in ziele}))
    if not nur_eigene:
        return BestandZiele(tz_keys=ziele, mitbetroffen=mit, inv_id=inv.id, starts=starts)
    geteilt = frozenset(b.target_key for b in andere if b.target_key in ziele)
    return BestandZiele(tz_keys=ziele - geteilt, mitbetroffen=mit, inv_id=inv.id, geteilt=geteilt, starts=starts)


async def bestand_ziele(db: AsyncSession, anlage: Anlage, key: str, *, nur_eigene: bool = False,
                        t: Optional[int] = None) -> BestandZiele:
    """Die Bestand-Schlüssel des Felds ``key``. ``nur_eigene`` (Abschnitt 2p, P1): nur, was allein dieses Feld trägt — die
    Lese- und Löschwege der Entscheidung über EIN Feld (Werkbank, «Werte löschen», «Daten vor der Änderung löschen»); ohne
    die bisherige Zuordnung (Zähler getauscht, ``zaehler_getauscht.tag_fest``)."""
    teile = key.split(":")
    if teile[0] == "basis":
        return _basis_ziele(teile[1])
    inv = (await db.execute(select(Investition).where(and_(
        Investition.anlage_id == anlage.id, Investition.id == int(teile[1]))))).scalar_one_or_none()
    if inv is None:
        return BestandZiele()
    kanal_keys = set((await db.execute(select(Kanal.key).where(Kanal.anlage_id == anlage.id))).scalars().all())
    mapping_inv = ((anlage.sensor_mapping or {}).get("investitionen") or {}).get(str(inv.id)) or {}
    z = _inv_ziele(inv, mapping_inv, teile[2], kanal_keys, nur_eigene=nur_eigene)
    if z.starts and t is not None:     # Teil 2t (Q4): der Tageswert ist der Kalendertag — betroffen bis zum Tag der Stunde vor t
        from dataclasses import replace
        z = replace(z, starts=(*z.starts[:2], datetime.fromtimestamp(t - 3600).date()))
    return z


def feld_label(key: str, invs: dict[int, Investition]) -> str:
    """«Süddach · PV-Erzeugung» bzw. «Anlage · Einspeisung» — der Name des Feldes für Vorschau und Auswahl (Label je Gerätetyp,
    `feld_label_fuer_investition`)."""
    from backend.core.field_definitions import FELD_LABELS, feld_label_fuer_investition

    teile = key.split(":")
    feld = teile[-1]
    if teile[0] == "basis":
        return f"Anlage · {FELD_LABELS.get(feld, feld)}"
    inv = invs.get(int(teile[1]))
    name = inv.bezeichnung if inv is not None else f"Gerät {teile[1]}"
    return f"{name} · {feld_label_fuer_investition(inv, feld)}"


async def _investitionen(db: AsyncSession, anlage_id: int) -> dict[int, Investition]:
    return {i.id: i for i in (await db.execute(
        select(Investition).where(Investition.anlage_id == anlage_id))).scalars().all()}


async def abschluss_monate(db: AsyncSession, anlage_id: int) -> frozenset[tuple[int, int]]:
    """Monate mit Abschluss = Monate mit ``Monatsdaten``-Zeile (dieselbe Weiche wie ``monats_fakten/laden.py``)."""
    return frozenset((int(j), int(m)) for j, m in (await db.execute(
        select(Monatsdaten.jahr, Monatsdaten.monat).where(Monatsdaten.anlage_id == anlage_id))).all())


def _im_abschluss(tag: date, abschluss: frozenset[tuple[int, int]]) -> bool:
    return (tag.year, tag.month) in abschluss


# ── Bestand: zählen ─────────────────────────────────────────────────────────


def _hat(spalte, key: str):
    return func.json_type(spalte, f'$."{key}"').is_not(None)


def _tep_bedingung(ziele: BestandZiele):
    teile = []
    if ziele.spalte:
        teile.append(getattr(TagesEnergieProfil, ziele.spalte).is_not(None))
    if ziele.spannen_achse:
        teile.append(_hat(TagesEnergieProfil.spannen, ziele.spannen_achse))
    return or_(*teile) if teile else None


def _tz_bedingung(ziele: BestandZiele):
    teile = [_hat(TagesZusammenfassung.komponenten_kwh, k) for k in sorted(ziele.tz_keys)]
    if ziele.pv_aggregat:
        teile.append(TagesZusammenfassung.source_provenance.like(f"%{_PV_AGGREGAT_MARKE}%"))
    if ziele.starts:
        feld, inv, bis = ziele.starts
        b = func.json_type(TagesZusammenfassung.komponenten_starts, f'$."{feld}"."{inv}"').is_not(None)
        teile.append(and_(b, TagesZusammenfassung.datum <= bis) if bis is not None else b)
    return or_(*teile) if teile else None


def _pv_aggregat_keys(row: TagesZusammenfassung) -> list[str]:
    """Sub-Keys von ``komponenten_kwh``, die die #406-Marke tragen (aus dem Anlagenwert zerlegt)."""
    prov = row.source_provenance or {}
    werte = row.komponenten_kwh or {}
    return [k for k in werte if (prov.get(f"komponenten_kwh.{k}") or {}).get("abgeleitet") == _PV_AGGREGAT_MARKE]


def tz_keys_der_zeile(row: TagesZusammenfassung, ziele: BestandZiele) -> list[str]:
    werte = row.komponenten_kwh or {}
    keys = [k for k in sorted(ziele.tz_keys) if k in werte]
    if ziele.pv_aggregat:
        keys += [k for k in _pv_aggregat_keys(row) if k not in keys]
    return keys


def starts_der_zeile(row: TagesZusammenfassung, ziele: BestandZiele) -> bool:
    """Teil 2t (Q4): trägt die Tageszeile den Tageswert des Stand-Felds (``komponenten_starts[feld][inv]``)?"""
    if not ziele.starts or (ziele.starts[2] is not None and row.datum > ziele.starts[2]):
        return False
    return ziele.starts[1] in ((row.komponenten_starts or {}).get(ziele.starts[0]) or {})


def traegt_feld(row: TagesZusammenfassung, ziele: BestandZiele) -> bool:
    """Trägt die Tageszeile einen Wert, der allein diesem Feld gehört (Mengen-Schlüssel oder Stand-Feld)?"""
    return bool(tz_keys_der_zeile(row, ziele)) or starts_der_zeile(row, ziele)


@dataclass
class BestandZaehlung:
    """Was der Bestand vor ``t`` von diesem Feld trägt (Monate mit Abschluss getrennt gezählt)."""

    tage: set[date] = field(default_factory=set)
    stundenzeilen: int = 0
    tageszeilen: int = 0
    abschluss_tage: set[date] = field(default_factory=set)
    #: Stunden, in denen der Leistungspfad (``komponenten``) einen Eintrag des Geräts trägt — bleibt stehen (H-3).
    leistungspfad_stunden: int = 0
    #: Abschnitt 2p (P1): Tage (alle Monate) mit einem geteilten Schlüssel (``BestandZiele.geteilt``) — er bleibt stehen —
    #: und die Namen der Felder, die ihn auch tragen.
    geteilt_tage: set[date] = field(default_factory=set)
    geteilt_namen: tuple[str, ...] = ()


async def _tep_daten(db: AsyncSession, anlage_id: int, bis_tag: date, ziele: BestandZiele) -> list[date]:
    bed = _tep_bedingung(ziele)
    if bed is None:
        return []
    return [d for (d,) in (await db.execute(select(TagesEnergieProfil.datum).where(and_(
        TagesEnergieProfil.anlage_id == anlage_id, TagesEnergieProfil.datum <= bis_tag, bed)))).all()]


async def _tz_zeilen(db: AsyncSession, anlage_id: int, bis_tag: date, ziele: BestandZiele,
                     von_tag: Optional[date] = None) -> list[TagesZusammenfassung]:
    """Tageszeilen mit einem Schlüssel des Felds bis ``bis_tag`` (``von_tag``: Untergrenze, ``None`` = von Beginn an)."""
    bed = _tz_bedingung(ziele)
    if bed is None:
        return []
    unten = TagesZusammenfassung.datum >= von_tag if von_tag is not None else TagesZusammenfassung.datum.is_not(None)
    return list((await db.execute(select(TagesZusammenfassung).where(and_(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.datum <= bis_tag, unten, bed))
        .order_by(TagesZusammenfassung.datum))).scalars().all())


async def _leistungspfad_stunden(db: AsyncSession, anlage_id: int, bis_tag: date, inv_id: Optional[int]) -> int:
    """Stunden vor ``bis_tag`` mit einem ``komponenten``-Eintrag des Geräts (``<kategorie>_<id>``, ohne ``soc_``)."""
    if inv_id is None:
        return 0
    from sqlalchemy import text

    return int((await db.execute(text(
        "SELECT count(*) FROM tages_energie_profil t WHERE t.anlage_id = :a AND t.datum <= :d AND EXISTS ("
        "SELECT 1 FROM json_each(t.komponenten) j WHERE j.key LIKE :muster ESCAPE '!' AND j.key NOT LIKE 'soc!_%' ESCAPE '!')"
    ), {"a": anlage_id, "d": bis_tag.isoformat(), "muster": f"%!_{inv_id}"})).scalar_one())


async def zaehle_bestand(db: AsyncSession, anlage_id: int, ziele: BestandZiele, bis_tag: date,
                         abschluss: frozenset[tuple[int, int]]) -> BestandZaehlung:
    z = BestandZaehlung()
    for d in await _tep_daten(db, anlage_id, bis_tag, ziele):
        if _im_abschluss(d, abschluss):
            z.abschluss_tage.add(d)
            continue
        z.tage.add(d)
        z.stundenzeilen += 1
    for row in await _tz_zeilen(db, anlage_id, bis_tag, ziele):
        if not traegt_feld(row, ziele):
            continue
        if _im_abschluss(row.datum, abschluss):
            z.abschluss_tage.add(row.datum)
            continue
        z.tage.add(row.datum)
        z.tageszeilen += 1
    z.leistungspfad_stunden = await _leistungspfad_stunden(db, anlage_id, bis_tag, ziele.inv_id)
    if ziele.geteilt:
        z.geteilt_tage = {row.datum for row in await _tz_zeilen(db, anlage_id, bis_tag, BestandZiele(tz_keys=ziele.geteilt))}
        invs = await _investitionen(db, anlage_id)
        z.geteilt_namen = tuple(feld_label(k, invs) for k in ziele.mitbetroffen)
    return z


# ── Bestand: leeren (Provenance-Schreiber, Quelle `verworfen:werkbank`) ─────


async def _leere_tep_zeile(db: AsyncSession, row: TagesEnergieProfil, ziele: BestandZiele) -> int:
    from backend.services.provenance import remove_json_subkey_with_provenance, write_with_provenance

    n = 0
    if ziele.spalte and getattr(row, ziele.spalte) is not None:
        res = await write_with_provenance(db, row, ziele.spalte, None, source=QUELLE, writer=WRITER)
        n += bool(res.applied)
    if ziele.spannen_achse and ziele.spannen_achse in (row.spannen or {}):
        await remove_json_subkey_with_provenance(db, row, "spannen", ziele.spannen_achse, source=QUELLE,
                                                 writer=WRITER, decision_reason=_GRUND)
        n += 1
    return n


async def _leere_tz_zeile(db: AsyncSession, row: TagesZusammenfassung, ziele: BestandZiele) -> int:
    from backend.services.provenance import remove_json_subkey_with_provenance

    n = 0
    for key in tz_keys_der_zeile(row, ziele):
        await remove_json_subkey_with_provenance(db, row, "komponenten_kwh", key, source=QUELLE, writer=WRITER,
                                                 decision_reason=_GRUND)
        n += 1
    if starts_der_zeile(row, ziele):
        n += await _leere_starts(db, row, *ziele.starts[:2])
    return n


async def _leere_starts(db: AsyncSession, row: TagesZusammenfassung, feld: str, inv: str) -> int:
    """Teil 2t (Q4): den Tageswert des Stand-Felds aus ``komponenten_starts[feld]`` nehmen (die anderen Geräte bleiben)."""
    from backend.services.provenance import remove_json_subkey_with_provenance, write_json_subkey_with_provenance

    rest = {k: v for k, v in ((row.komponenten_starts or {}).get(feld) or {}).items() if k != inv}
    if rest:
        await write_json_subkey_with_provenance(db, row, "komponenten_starts", feld, rest, QUELLE, WRITER,
                                                force_override=True)
    else:
        await remove_json_subkey_with_provenance(db, row, "komponenten_starts", feld, source=QUELLE, writer=WRITER,
                                                 decision_reason=_GRUND)
    return 1


async def leere_bestand(db: AsyncSession, anlage_id: int, ziele: BestandZiele, bis_tag: date,
                        abschluss: frozenset[tuple[int, int]]) -> dict[str, int]:
    """Die Schlüssel dieses Feldes in Stunden- und Tageszeilen bis ``bis_tag`` leeren — Monate mit Abschluss ausgenommen."""
    out = {"stundenzeilen_geleert": 0, "tageszeilen_geleert": 0, "felder_geleert": 0}
    bed = _tep_bedingung(ziele)
    if bed is not None:
        for row in (await db.execute(select(TagesEnergieProfil).where(and_(
            TagesEnergieProfil.anlage_id == anlage_id, TagesEnergieProfil.datum <= bis_tag, bed)))).scalars().all():
            if _im_abschluss(row.datum, abschluss):
                continue
            n = await _leere_tep_zeile(db, row, ziele)
            out["stundenzeilen_geleert"] += bool(n)
            out["felder_geleert"] += n
    for row in await _tz_zeilen(db, anlage_id, bis_tag, ziele):
        if _im_abschluss(row.datum, abschluss):
            continue
        n = await _leere_tz_zeile(db, row, ziele)
        out["tageszeilen_geleert"] += bool(n)
        out["felder_geleert"] += n
    return out


# ── Vorschau ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Lage:
    """Alles, was Vorschau und Ausführung über EINEN Plan wissen."""

    anlage: Anlage
    key: str
    label: str
    t: int
    kanal: kv.KanalVorschau
    ziele: BestandZiele
    bestand: BestandZaehlung
    abschluss: frozenset[tuple[int, int]]
    #: V-H4-4 (16.10.2026): Tage vor ``t``, die die Bilanz-Gruppe NUR aus dem Kanal tragen (Kanal-Tag ohne Tages- und
    #: Stundenzeile im Bestand) — unabhängig vom Monatsabschluss; leer, wenn das Feld nicht zur Bilanz-Gruppe gehört.
    nur_kanal: tuple[date, ...] = ()
    #: «Ein Sensor je Feld» (L8): das Feld trägt behaltene Werte vor T1 — die Operation ist «Behaltene Werte löschen», fest an
    #: T1, und wirkt wie «Daten vor der Änderung löschen» im Dialog (Platzhalter, danach zieht ältere Statistik ein).
    behaltene: bool = False

    @property
    def bis_tag(self) -> date:
        """Der letzte Bestandstag ganz vor ``t`` (Fenster ``[Vortag 23:00, 23:00)``; HA-Bauform S4: Kanal-Tage sind
        Kalendertage und haben ihre eigene Grenze ``kanal.letzter_ganzer_tag``)."""
        return self.kanal.letzter_ganzer_bestandstag

    def lesart1_ohne_werte(self) -> list[date]:
        """Tage, die danach weder eine Kanalzeile noch einen Bestandswert dieses Feldes haben."""
        kanal_tage = {d for d in self.kanal.tage
                      if d <= self.kanal.letzter_ganzer_tag and not _im_abschluss(d, self.abschluss)}
        return sorted(kanal_tage | self.bestand.tage)

    def lesart1_mit_bestand(self) -> list[date]:
        """Tage, die ihre Kanalzeilen (oder den Anker) verlieren, deren Bestand aber stehen bleibt."""
        betroffen = set(self.kanal.tage) | ({self.kanal.tag_von_t} if self.kanal.zeilen else set())
        return sorted(betroffen - set(self.lesart1_ohne_werte()))

    def abschluss_monate_betroffen(self) -> list[tuple[int, int]]:
        tage = set(self.kanal.tage) | self.bestand.abschluss_tage
        return sorted({(d.year, d.month) for d in tage if _im_abschluss(d, self.abschluss)})

    @property
    def nichts_zu_tun(self) -> bool:
        return not self.kanal.zeilen and not self.bestand.tage


async def lage(db: AsyncSession, anlage_id: int, params: dict[str, Any]) -> Lage:
    """Eingaben prüfen und beide Schichten zählen (kein Schreiben)."""
    from backend.services.zuordnung_wechsel.einzug import t1_der_zeile

    key = params.get("kanal")
    if not key or not isinstance(key, str):
        raise ValueError("Verwerfen braucht params.kanal (das zugeordnete Feld, z. B. basis:einspeisung)")
    t1 = await t1_der_zeile(db, anlage_id, key)
    if t1 is None and not params.get("zeitpunkt"):
        raise ValueError("Verwerfen braucht params.zeitpunkt (JJJJ-MM-TTTHH:MM, volle Stunde)")
    t = t1 if t1 is not None else kv.zeitpunkt_aus_text(str(params["zeitpunkt"]))
    anlage = (await db.execute(select(Anlage).where(Anlage.id == anlage_id))).scalar_one_or_none()
    if anlage is None:
        raise LookupError(f"Anlage {anlage_id} nicht gefunden")
    kanal, quellen = await kv.lade_kanal(db, anlage_id, key)
    kv.pruefe_zeitpunkt(key, quellen, t)
    kanal_v = await kv.vorschau(db, kanal, quellen, t)
    ziele = await bestand_ziele(db, anlage, key, nur_eigene=True, t=t)      # Abschnitt 2p (P1)
    abschluss = await abschluss_monate(db, anlage_id)
    bestand = await zaehle_bestand(db, anlage_id, ziele, kanal_v.letzter_ganzer_bestandstag, abschluss)
    nur_kanal = await _nur_kanal_tage(db, anlage_id, key, kanal_v)
    return Lage(anlage, key, feld_label(key, await _investitionen(db, anlage_id)), t, kanal_v, ziele, bestand, abschluss,
                nur_kanal, behaltene=t1 is not None)


async def _nur_kanal_tage(db: AsyncSession, anlage_id: int, key: str, kanal_v: kv.KanalVorschau) -> tuple[date, ...]:
    """V-H4-4: die Kanal-Tage vor ``t``, die im Bestand weder eine Tages- noch eine Stundenzeile haben — dort trägt nur der
    Kanal die Bilanz-Gruppe. Nach dem Verwerfen ist das Feld dort «bewusst leer» (HA-Bauform S4 E-S4-3, S4-R-V4,
    ``bilanz_adapter.BewusstLeer``): die Gruppe bleibt aus den Kanälen, das Feld fehlt wie ein nie zugeordnetes (bis
    E-S4-3 verlor der Tag seine ganze Energiebilanz). Nur für Felder der Bilanz-Gruppe (``bilanz_benoetigte_kanaele``, vor
    dem Verwerfen gefragt); gezählt unabhängig vom Monatsabschluss (der schützt den Bestand, nicht die Kanal-Deckung)."""
    from backend.services.kanal.bilanz_quellenwahl import bilanz_benoetigte_kanaele

    tage = sorted(d for d in kanal_v.tage if d <= kanal_v.letzter_ganzer_tag)
    if not tage or key not in await bilanz_benoetigte_kanaele(db, anlage_id, tage[-1]):
        return ()
    bestand: set[date] = set()
    for spalte in (TagesZusammenfassung.datum, TagesEnergieProfil.datum):
        modell = spalte.class_
        bestand |= set((await db.execute(select(spalte).distinct().where(and_(
            modell.anlage_id == anlage_id, spalte >= tage[0], spalte <= tage[-1])))).scalars().all())
    return tuple(d for d in tage if d not in bestand)


def _zeit(ts: Optional[int]) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m.%Y %H:%M") if ts is not None else ""


def _quelle_satz(q: kv.QuelleInfo, t: int) -> str:
    art = "alter Sensor" if q.familie == "spiegel" else "alte Mitschrift" if q.familie == "mitschrift" else "alte Quelle"
    name = f" {q.statistic_id}" if q.statistic_id else ""
    if q.familie == "eingefroren":     # «Ein Sensor je Feld»: behaltene Werte, die Kennung trägt den Vorsatz «eingefroren:»
        frueher = (q.statistic_id or "").removeprefix("eingefroren:")
        if frueher.startswith("sensor_snapshots:"):     # Abschnitt 2k (N6): eedcs Mitschrift in Anwender-Sprache, keine Kennung
            frueher = "eedcs eigene Mitschrift der Zählerstände"
        art, name = "behaltene Werte", f" (früher {frueher})" if frueher else ""
    ende = min(q.bis, t) if q.bis is not None else t
    marke = f" (schon verworfen am {_zeit(q.verworfen_ts)})" if q.verworfen_ts is not None else ""
    return (f"{art}{name} von {_zeit(q.gueltig_ab)} bis {_zeit(ende)}: {fmt_zahl(q.zeilen)} Stunden im Kanal"
            f"{marke}.")


def _spanne(tage: list[date]) -> str:
    if not tage:
        return ""
    return fmt_datum(tage[0]) if tage[0] == tage[-1] else f"{fmt_datum(tage[0])} … {fmt_datum(tage[-1])}"


def _monate_text(monate: list[tuple[int, int]]) -> str:
    """Bis sechs Monate einzeln, sonst «erster bis letzter» — die Liste steht vollständig in ``operation_preview``."""
    namen = [f"{m:02d}/{j}" for j, m in monate]
    return ", ".join(namen) if len(namen) <= 6 else f"{namen[0]} bis {namen[-1]}"


def _saetze_kanal(la: Lage) -> list[str]:
    s = [f"Verworfen werden die Werte von «{la.label}» vor {_zeit(la.t)} — Beginn der jüngsten Quelle "
         f"{la.kanal.juengste.statistic_id or ''} am {_zeit(la.kanal.juengste.gueltig_ab)}."]
    s += [_quelle_satz(q, la.t) for q in la.kanal.aeltere]
    if la.kanal.zeilen:
        s.append(f"Kanal: {_anzahl(la.kanal.zeilen, 'Stundenzeile', 'Stundenzeilen')} an "
                 f"{_anzahl(len(la.kanal.tage), 'Tag', 'Tagen')} "
                 f"({_spanne(list(la.kanal.tage))}) werden gelöscht; die Quellen bleiben als Herkunft mit Marke "
                 "«verworfen am» stehen.")
    return s


def _saetze_bestand(la: Lage) -> list[str]:
    b, s = la.bestand, []
    if b.tage:
        s.append(f"Bestand: an {_anzahl(len(b.tage), 'Tag', 'Tagen')} ({_spanne(sorted(b.tage))}) werden nur die Werte "
                 f"dieses Feldes geleert ({_anzahl(b.stundenzeilen, 'Stundenzeile', 'Stundenzeilen')}, "
                 f"{_anzahl(b.tageszeilen, 'Tageszeile', 'Tageszeilen')}) "
                 "— Wetter, Prognose, Preise, Betriebsart, SoC und andere Geräte bleiben.")
    monate = la.abschluss_monate_betroffen()
    if monate:
        s.append(f"{_anzahl(len(monate), 'Monat mit Abschluss bleibt', 'Monate mit Abschluss bleiben')} im Bestand "
                 f"unberührt: {_monate_text(monate)}.")
    s += [x for x in [satz_geteilt(la.ziele, b)] if x]     # 2r/2s (H61): beide Formen bilden die Tage geprüft neu
    if b.leistungspfad_stunden:
        s.append(f"Die Leistungswerte des Geräts in {_anzahl(b.leistungspfad_stunden, 'Stundenzeile', 'Stundenzeilen')} "
                 "kommen von seinem "
                 "Leistungssensor, nicht von diesem Zähler — sie bleiben stehen.")
    return s


def _anzahl(n: int, eins: str, mehr: str) -> str:
    """«1 Tag» / «2 Tage» (Fund-Päckchen B, H1; wie ``zuordnung_wechsel.abfrage._anzahl`` und ``lib/plural.ts``)."""
    return f"{fmt_zahl(n)} {eins if n == 1 else mehr}"


#: Abschnitt 2p (P1), Wortlaut 2q (Anwender-Sprache, ohne Kennung): der gemeinsame Tageswert des Geräts. Seit 2r (H53 = A) bildet
#: jeder Lösch-Weg die Tage geprüft neu (``SATZ_GETEILT_NEU``, ``feld_loeschen_geteilt``) — seit 2s (H61 = A) auch die
#: Werkbank-Form ohne behaltene Werte (``fuehre_aus``).
SATZ_GETEILT = "An {tage} ({spanne}) hat eedc für das Gerät nur einen gemeinsamen Tageswert gespeichert, den auch {andere} trägt."
SATZ_GETEILT_NEU = ("eedc bildet diese Tage danach im Hintergrund neu, damit dort nur noch {andere} zählt. Ein Tag bleibt stehen, "
                    "wie er ist, wenn {andere} dort danach keinen Wert hätte oder sich beim Neubilden ein anderer Wert des "
                    "Tages ändern würde. Wie viele Tage neu gebildet werden und wie viele stehen bleiben, nennt eedc, sobald "
                    "es damit fertig ist.")


def satz_geteilt(ziele: BestandZiele, b: BestandZaehlung) -> str:
    """Abschnitt 2p (P1): der Satz zu den Tagen mit einem gemeinsamen Tageswert, den auch ein anderes Feld derselben
    Investition trägt — beide Werkbank-Formen und der Dialog «Daten vor der Änderung löschen» (``feld_loeschen.angaben``);
    jeder Weg bildet die Tage danach geprüft neu (2r H53, 2s H61). Leer, wenn kein Tag einen solchen Schlüssel trägt."""
    if not ziele.geteilt or not b.geteilt_tage:
        return ""
    tage = sorted(b.geteilt_tage)
    andere = ", ".join(f"«{n}»" for n in b.geteilt_namen) or "ein anderes Feld des Geräts"
    weiter = SATZ_GETEILT_NEU.format(andere=andere)
    return SATZ_GETEILT.format(tage=_anzahl(len(tage), "Tag", "Tagen"), spanne=_spanne(tage), andere=andere) + " " + weiter


def _saetze_danach(la: Lage) -> list[str]:
    s = []
    ohne = la.lesart1_ohne_werte()
    if ohne:
        s.append(f"Danach {'hat' if len(ohne) == 1 else 'haben'} {_anzahl(len(ohne), 'Tag', 'Tage')} ({_spanne(ohne)}) "
                 "keinen Wert dieses Feldes mehr: kein Kanal, und der Bestand trägt das Feld nicht mehr.")
    if la.nur_kanal:
        s.append(f"An {_anzahl(len(la.nur_kanal), 'Tag', 'Tagen')} ({_spanne(list(la.nur_kanal))}), die nur die gespeicherten "
                 "Stundenwerte aus Home Assistant (bzw. die eigene Summe) tragen, gilt das Feld danach als nicht erfasst — die übrigen Felder des Tages bleiben "
                 "(auch in Monaten mit Abschluss).")
    mit = la.lesart1_mit_bestand()
    if mit:
        s.append(f"{_anzahl(len(mit), 'Tag verliert seine', 'Tage verlieren ihre')} Kanalzeilen ({_spanne(mit)}), "
                 f"{'sein' if len(mit) == 1 else 'ihr'} Bestand bleibt unverändert (Monate mit Abschluss, der angebrochene "
                 "Tag des Sensorwechsels).")
    s.append(SATZ_RUECKWEG)
    return s


#: Der Rückweg (Sensorwechsel Weg B, B3a; B3b: «Das Verwerfen» statt «Die Korrektur» — die Korrektur gibt es nicht mehr).
SATZ_RUECKWEG = ("Das Verwerfen lässt sich nicht rückgängig machen — außer aus einem Vollbackup, das vorher entstanden ist "
                 "(Einstellungen → System → Backup).")


SATZ_BEHALTENE = ("«Behaltene Werte löschen»: «{label}» trägt Werte aus der Zeit vor {t1}, als ein anderer Sensor bzw. eine "
                  "andere Quelle galt. Sie werden gelöscht wie mit «Daten vor der Änderung löschen» im Dialog — danach gilt der "
                  "zugeordnete Sensor, und führt Home Assistant für ihn Statistik vor {t1}, übernimmt eedc sie im Hintergrund.")


def klartext(la: Lage) -> list[str]:
    if la.behaltene:
        return [SATZ_BEHALTENE.format(label=la.label, t1=_zeit(la.t))] + _saetze_kanal(la) + _saetze_bestand(la) + [SATZ_RUECKWEG]
    if la.nichts_zu_tun:
        return [f"Nichts zu verwerfen — vor {_zeit(la.t)} tragen weder der Kanal noch der Bestand (außerhalb von Monaten "
                f"mit Abschluss) Werte von «{la.label}»."]
    return _saetze_kanal(la) + _saetze_bestand(la) + _saetze_danach(la)


def geschaetzt(la: Lage) -> dict[str, int]:
    return {
        "kanalzeilen": la.kanal.zeilen,
        "bestand_tage": len(la.bestand.tage),
        "stundenzeilen": la.bestand.stundenzeilen,
        "tageszeilen": la.bestand.tageszeilen,
        "abschluss_monate": len(la.abschluss_monate_betroffen()),
        "tage_ohne_werte": len(la.lesart1_ohne_werte()),
    }


def vorschau_daten(la: Lage) -> dict[str, Any]:
    return {
        "kanal": la.key, "label": la.label, "zeitpunkt": kv.text_aus_zeitpunkt(la.t),
        "quellen": [{"statistic_id": q.statistic_id, "familie": q.familie, "gueltig_ab": kv.text_aus_zeitpunkt(q.gueltig_ab),
                     "zeilen": q.zeilen, "verworfen_ts": q.verworfen_ts} for q in la.kanal.aeltere],
        "letzter_ganzer_tag": la.bis_tag.isoformat(),
        "abschluss_monate": [f"{j}-{m:02d}" for j, m in la.abschluss_monate_betroffen()],
        "tage_ohne_werte": [d.isoformat() for d in la.lesart1_ohne_werte()],
        "tage_mit_bestand": [d.isoformat() for d in la.lesart1_mit_bestand()],
        "tage_nur_kanal": [d.isoformat() for d in la.nur_kanal],
        "bestand_ziele": {"spalte": la.ziele.spalte, "spannen": la.ziele.spannen_achse,
                          "komponenten_kwh": sorted(la.ziele.tz_keys), "pv_aggregat": la.ziele.pv_aggregat,
                          **({"geteilt": sorted(la.ziele.geteilt)} if la.ziele.geteilt else {})},
    }


# ── Ausführung ──────────────────────────────────────────────────────────────


async def fuehre_aus(db: AsyncSession, anlage_id: int, params: dict[str, Any]) -> dict[str, Any]:
    """Beide Schichten in EINER Sitzung, ein Commit. Aktivität in derselben Sitzung (N-532)."""
    from backend.services import feld_loeschen
    from backend.services.activity_service import log_activity

    la = await lage(db, anlage_id, params)
    if la.behaltene:
        return await _behaltene_loeschen(db, anlage_id, la)
    geteilt = await _geteilt_auftrag(db, la)     # 2s (H61): vor dem Löschen
    bestand = await leere_bestand(db, anlage_id, la.ziele, la.bis_tag, la.abschluss)
    geloescht = await kv.loesche_zeilen(db, la.kanal.kanal_id, la.t)
    markiert = await kv.markiere_quellen(db, la.kanal.kanal_id, la.t, int(datetime.now().timestamp())) if geloescht else 0
    # Bauplan Sensorwechsel Nr. 184/2: verzeichnete Wechsel in der verworfenen Zeit aufheben, wie «löschen» (derselbe Baustein) —
    # bis zum Ende der ersten Stunde ab ``t``: ein Wechsel «bleiben» gilt ab der vollen Stunde nach seiner Kanal-Quelle
    # (``zuordnung_wechsel/ansatz``: ``ab_ts`` = G + 1 h). Ein späterer Wechsel bleibt, ebenso ein «Zähler getauscht» in der
    # ersten Stunde ab ``t`` (WEGB-K, Nachmessung B1: die Vorgabe-Zeit ist an einem MQTT-Feld die Stunde des jüngsten Tauschs).
    await feld_loeschen.loesche_wechsel(db, anlage_id, la.key, bis=datetime.fromtimestamp(la.t + 3600),
                                        gleiche_quelle_bis=datetime.fromtimestamp(la.t))
    summary = {"kanal": la.key, "zeitpunkt": kv.text_aus_zeitpunkt(la.t), "kanalzeilen_geloescht": geloescht,
               "quellen_markiert": markiert, **bestand}
    if geloescht or bestand["felder_geleert"]:
        await log_activity(
            kategorie="repair", aktion=f"Werte vor dem Sensorbeginn verworfen: {la.label}", erfolg=True,
            details=(f"vor {_zeit(la.t)}: {fmt_zahl(geloescht)} Stundenwerte gelöscht, "
                     f"{fmt_zahl(bestand['stundenzeilen_geleert'])} Stunden- und "
                     f"{fmt_zahl(bestand['tageszeilen_geleert'])} Tageszeilen feldgenau geleert."),
            details_json=summary, anlage_id=anlage_id, db=db,
        )
    lauf = await _geteilt_lauf(db, anlage_id, la, geteilt)
    if lauf:
        summary["lauf"] = lauf
    await db.commit()
    if lauf:
        from backend.core.database import get_session
        from backend.services.zuordnung_wechsel import korrektur_lauf
        from backend.services.zuordnung_wechsel.korrektur import sitzungen_wie

        korrektur_lauf.starten(lauf, sitzungen=sitzungen_wie(db, get_session))
    return summary


async def _geteilt_auftrag(db: AsyncSession, la: "Lage") -> Optional[dict]:
    """Teil 2s (H61 = A): der Auftrag für die Tage mit gemeinsamem Tageswert — dieselbe Stelle und dieselben Tage wie jeder
    Lösch-Weg (``feld_loeschen_geteilt.auftrag``; der Satz der Vorschau zählt sie ebenso, ``zaehle_bestand.geteilt_tage``)."""
    from backend.services import feld_loeschen_geteilt

    return await feld_loeschen_geteilt.auftrag(db, la.anlage, la.key, la.ziele, la.bis_tag, set())


async def _geteilt_lauf(db: AsyncSession, anlage_id: int, la: "Lage", geteilt: Optional[dict]) -> Optional[str]:
    """Teil 2s (H61 = A): die Tage mit einem gemeinsamen Tageswert des Geräts bildet derselbe Lauf geprüft neu wie bei jedem
    anderen Lösch-Weg (``feld_loeschen.lauf_anlegen`` mit ``geteilt``, ohne Nachlauf — es kommt kein neuer Sensor dazu)."""
    from backend.services import feld_loeschen

    if not geteilt:
        return None
    g = feld_loeschen.Geloescht(key=la.key, t=datetime.fromtimestamp(la.t), geteilt=geteilt)
    return await feld_loeschen.lauf_anlegen(db, anlage_id, g, mit_ha=False, jetzt=datetime.now().replace(microsecond=0),
                                            nachlauf=False)


async def _behaltene_loeschen(db: AsyncSession, anlage_id: int, la: Lage) -> dict[str, Any]:
    """L8: wie «Daten vor der Änderung löschen» (``feld_loeschen.loesche_vor`` mit Platzhalter, alle Wechsel des Felds, Marke
    des Nachfüllens weg), fest an T1; der Lauf holt aus Home Assistant, was es vor T1 führt, und bildet die Tage neu."""
    from backend.core.database import get_session
    from backend.services import feld_loeschen
    from backend.services.activity_service import log_activity
    from backend.services.zuordnung_wechsel import korrektur_lauf
    from backend.services.zuordnung_wechsel.korrektur import ha_eingerichtet, sitzungen_wie

    jetzt = datetime.now().replace(microsecond=0)
    g = await feld_loeschen.loesche_vor(db, la.anlage, la.key, datetime.fromtimestamp(la.t), auch_abschluss=True,
                                        zum_platzhalter=True, jetzt=jetzt)
    lauf = await feld_loeschen.lauf_anlegen(db, anlage_id, g, mit_ha=ha_eingerichtet(), jetzt=jetzt)
    summary = {"kanal": la.key, "zeitpunkt": kv.text_aus_zeitpunkt(la.t), "behaltene_geloescht": True,
               "kanalzeilen_geloescht": g.kanalzeilen, "zaehlerstaende_geloescht": g.staende + g.rohstaende,
               "wechsel_geloescht": g.wechsel, "tage_neu": len(g.tage), "lauf": lauf}
    await log_activity(kategorie="repair", aktion=f"Behaltene Werte gelöscht: {la.label}", erfolg=True,
                       details=f"vor {_zeit(la.t)}", details_json=summary, anlage_id=anlage_id, db=db)
    await db.commit()
    korrektur_lauf.starten(lauf, sitzungen=sitzungen_wie(db, get_session))
    return summary


# ── Auswahl für die Werkbank (lesende Route) ────────────────────────────────


async def auswahl(db: AsyncSession, anlage_id: int) -> list[dict[str, Any]]:
    """Die Zählerkanäle zugeordneter Felder mit mindestens zwei Quellen (Sensortausch) — mit Vorbelegung."""
    invs = await _investitionen(db, anlage_id)
    out = []
    for kanal, quellen in await kv.kanaele_mit_quellen(db, anlage_id):
        if len(quellen) < 2:
            continue
        teile = kanal.key.split(":")
        inv = invs.get(int(teile[1])) if teile[0] == "inv" else None
        out.append({
            "key": kanal.key, "label": feld_label(kanal.key, invs),
            "investition_id": inv.id if inv is not None else None, "typ": inv.typ if inv is not None else None,
            "quellen": [{"gueltig_ab": kv.text_aus_zeitpunkt(q.gueltig_ab), "familie": q.familie,
                         "statistic_id": q.statistic_id,
                         "verworfen_am": kv.text_aus_zeitpunkt(q.verworfen_ts) if q.verworfen_ts is not None else None}
                        for q in quellen],
            "vorbelegung": kv.text_aus_zeitpunkt(quellen[-1].gueltig_ab),
        })
    return out
