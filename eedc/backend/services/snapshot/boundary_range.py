"""
Typed Range über Snapshot-Boundaries (Etappe 3c P2, KONZEPT-ENERGIEPROFIL-3C.md).

Kapselt die Backward-Konvention nach Issue #144 für Hourly-Slots
und das HA-konforme Tagesfenster für Boundary-Diff-Tagesgesamt.
Konsumenten dürfen Slot-Indices nicht selbst rechnen — sie iterieren über
`boundary_offsets` und `slot_pairs`, lesen Snapshots an `boundary_at(offset)`
und nehmen für jeden Slot das Tupel `(slot_idx, prev_offset, curr_offset)`.

Backward-Konvention #144 (Slot 0..23):
    Snapshots @ Vortag 23:00, Heute 00:00, ..., Heute 23:00 → 25 Boundaries
    Slot h = snap[curr=h] − snap[prev=h-1]                  → 24 Slots
    Slot 0  = Energie [Vortag 23:00, Heute 00:00)
    Slot 23 = Energie [Heute 22:00, Heute 23:00)

HA-Tagesgesamt (Boundary-Diff über [Heute 00:00, Folgetag 00:00)):
    Snapshots @ Heute 00:00, Folgetag 00:00 → 2 Boundaries
    Tagesgesamt = snap[24] − snap[0]

Beide Fenster sind 24 Stunden lang, aber semantisch verschieden — Konsumenten
dürfen nicht erwarten, dass `Σ slot[0..23] == Tagesgesamt` ist (Slot-Σ deckt
[Vortag-23, Heute-23) ab, nicht [Heute-00, Folgetag-00)).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any, Optional

#: Die Herkunfts-Kennung einer Tageszeile, deren Werte aus den HA-LTS-Stunden
#: stammen (Σ der 24 Rückwärts-Slots). **Eine Konstante für Schreiber und
#: Leser** (N-434): Der Energieprofil-Aggregator schreibt sie, die Tagessichten
#: lesen an ihr ab, in welchem Fenster `komponenten_kwh` steht. Zwei Literale
#: wären die F-56-Klasse — benennt jemand die Kennung um, läse der Leser still
#: das falsche Fenster.
TZ_QUELLE_LTS: str = "external:ha_statistics:daily"

#: Die Herkunfts-Kennung einer Tageszeile eines **Kanal-Tags** (HA-Bauform S5, E-S5-3, Bauplan §10h 4): seit S5b
#: schreibt `aggregate_day` an einem Tag, dessen Bilanz-Gruppe aus den Kanälen kommt, keine gefalteten Mengen
#: (`energie_profil/mengen_weiche.py`); die Zeile trägt Bahnen und Kennzahlen, die geleerten Gruppen stehen im
#: Provenance-Eintrag (`gruppen`). Eine Konstante für Schreiber und Leser wie `TZ_QUELLE_LTS`; `datenquelle` bleibt
#: der Trigger. Eine solche Zeile steht im Kalendertag (`tageszeile_ist_rueckwaerts` ⇒ `False`).
TZ_QUELLE_KANAL: str = "auto:kanal_tag"
#: Nachtrag N4 (H69 = Weg (b)): ein Kanal-Tag, der seine Wahl verloren hat und den der Lauf «umgelegte Tage» aus den
#: gespeicherten Stundenwerten als Bestandstag geschrieben hat (Rückwärts-Fenster wie jeder Bestandstag; ``gruppen`` im
#: Eintrag: die Gruppen, die weiter aus den Kanälen kommen).
TZ_QUELLE_GESPEICHERT: str = "auto:gespeicherte_stunden"

#: Präfix der Wärmepumpen-Schlüssel in `komponenten_kwh` bzw. ihrer Provenance.
_WP_PROVENANCE_PRAEFIX = "komponenten_kwh.waermepumpe_"


def _ist_kanal_zeile(source_provenance: Optional[dict[str, Any]]) -> bool:
    """Trägt die Tageszeile die Herkunft {@link TZ_QUELLE_KANAL} (ein Eintrag genügt — der Schreiber sät sie je Zeile)?"""
    return isinstance(source_provenance, dict) and any(
        isinstance(e, dict) and e.get("source") == TZ_QUELLE_KANAL for e in source_provenance.values()
    )


def tageszeile_ist_rueckwaerts(
    source_provenance: Optional[dict[str, Any]],
    verworfen: Optional[dict[str, Any]] = None,
) -> bool:
    """Steht der Wärmepumpen-Tagesstrom dieser Tageszeile im Rückwärtsfenster?

    ``True``, wenn

    * die Zeile die **Regelmarke** trägt (``verworfen is not None``, Zählerlücken
      wie HA R9/E5): seit dem Umbau ist `komponenten_kwh` in **beiden** Pfaden
      Σ der Stunden-Slots [Vortag 23:00, Heute 23:00) — auch im Snapshot-Pfad
      (Standalone), der vorher im Kalendertag rechnete. Ohne diesen Schalter
      läsen die vier WP-Sichten die Teilmengen eines Standalone-Tages im
      falschen Fenster („2,23 statt 4,04"-Klasse, Ü1); **oder**
    * ein ``komponenten_kwh.waermepumpe_*``-Eintrag die Quelle
      {@link TZ_QUELLE_LTS} trägt (N-434) — dann ist der Wert Σ der LTS-Slots,
      auch bei einer Zeile von vor dem Umbau.

    Jede Teilmenge desselben Geräts muss dann über
    {@link BoundaryRange.for_day_backward} gelesen werden.

    ``False`` sonst — auch ohne Provenance und ohne Marke (Snapshot-Altbestand,
    Fixture): dann gilt das bisherige Tagesfenster [00:00, 24:00). Eine Zeile
    ohne Angabe wird nicht umgedeutet. **Und ``False`` für die Zeile eines
    Kanal-Tags** ({@link TZ_QUELLE_KANAL}, HA-Bauform S5 E-S5-3): sie trägt die
    Regelmarke, aber ihre Mengen stehen in den Kanälen im Kalendertag.
    """
    if _ist_kanal_zeile(source_provenance):
        return False
    if verworfen is not None:
        return True
    if not isinstance(source_provenance, dict):
        return False
    for key, eintrag in source_provenance.items():
        if not str(key).startswith(_WP_PROVENANCE_PRAEFIX):
            continue
        if isinstance(eintrag, dict) and eintrag.get("source") == TZ_QUELLE_LTS:
            return True
    return False


async def tageszeile_marken(db, anlage_id: int, datum: date, *, mit_mengen: bool = False):
    """Die EINE Ladestelle der Marken einer Tageszeile (Sensorwechsel S3, Bauplan §9 Nr. 26): ``(source_provenance,
    verworfen)`` — mit ``mit_mengen`` dazu ``komponenten_kwh`` (die Tages-Eingänge ``kanal_stunden.tages_eingaenge`` lesen
    beides in einer Anweisung). Keine Zeile ⇒ ``None``."""
    from sqlalchemy import select

    from backend.models.tages_energie_profil import TagesZusammenfassung as TZ

    spalten = [TZ.source_provenance, TZ.verworfen] + ([TZ.komponenten_kwh] if mit_mengen else [])
    return (await db.execute(select(*spalten).where(TZ.anlage_id == anlage_id, TZ.datum == datum))).one_or_none()


@dataclass(frozen=True)
class BoundaryRange:
    """Typed Range über Snapshot-Zeitstempel für eine bestimmte Aggregat-Variante."""

    datum: date
    boundary_offsets: tuple[int, ...]
    """Stunden-Offsets relativ zu `datum` 00:00, an denen Snapshots gelesen werden."""

    slot_pairs: tuple[tuple[int, int, int], ...]
    """Liste von `(slot_idx, prev_offset, curr_offset)` für die Slot-Aggregation.

    Leer für `for_day_total` — dort `boundary_offsets` direkt nutzen.
    """

    @classmethod
    def for_hourly_slots(cls, datum: date) -> "BoundaryRange":
        """Backward-Hourly nach Issue #144.

        25 Boundaries (offsets `-1..23`), 24 Slots (`0..23`).
        Slot h = `snap[curr=h] − snap[prev=h-1]`.
        Slot 0 = Energie [Vortag 23:00, Heute 00:00).
        """
        return cls(
            datum=datum,
            boundary_offsets=tuple(range(-1, 24)),
            slot_pairs=tuple((h, h - 1, h) for h in range(24)),
        )

    @classmethod
    def for_day_backward(cls, datum: date) -> "BoundaryRange":
        """Tagesgesamt über das **Rückwärtsfenster** — dasselbe wie Σ der Slots.

        2 Boundaries (offsets `-1` und `23`).
        Tagesgesamt = `snap[23] − snap[-1]` = Energie [Vortag 23:00, Heute 23:00).

        ⭐ **Warum es dieses Fenster als Tageswert gibt (N-434, 11.09.2026).** Im
        HA-Add-on entsteht `TagesZusammenfassung.komponenten_kwh` als Σ der 24
        LTS-Slots (`get_komponenten_tageskwh_lts`) — also in DIESEM Fenster, nicht
        in [00:00, 24:00). Wer einen zweiten Zähler desselben Geräts als Teilmenge
        dagegenstellt (die gemessenen Betriebsart-Zähler), muss ihn im selben
        Fenster lesen. Sonst erscheint die Differenz zweier Randstunden als
        Messung: 1,8 von 7,0 kWh „nicht aufgeteilt" bei einem Gerät, das nur
        heizt — oder die Aufteilung verschwindet, weil die Teilmenge größer
        wirkt als ihr Ganzes. Welches Fenster eine Tageszeile trägt, sagt
        {@link tageszeile_ist_rueckwaerts}.
        """
        return cls(
            datum=datum,
            boundary_offsets=(-1, 23),
            slot_pairs=(),
        )

    @classmethod
    def for_day_total(cls, datum: date) -> "BoundaryRange":
        """HA-konformer Tagesgesamt-Range.

        2 Boundaries (offsets `0` und `24`).
        Tagesgesamt = `snap[24] − snap[0]` = Energie [Heute 00:00, Folgetag 00:00).
        Wird in Päckchen 3 (E2) primärer Truth-Pfad für TagesZusammenfassung-Felder.
        """
        return cls(
            datum=datum,
            boundary_offsets=(0, 24),
            slot_pairs=(),
        )

    @classmethod
    def for_day_naht(cls, datum: date, *, ab_null: bool, bis_24: bool) -> "BoundaryRange":
        """Das Rückwärtsfenster eines Bestandstags an einer Naht zum Kanal-Tag (Nachtrag N2, H64 = A,
        ``kanal/tagesnaht.fenster_naehte``): ``ab_null`` — Slot 0 zählt der Kanal-Tag davor, das Fenster beginnt 00:00;
        ``bis_24`` — die Stunde 23–24 kommt aus dem Kanal dazu, das Fenster endet 24:00."""
        return cls(datum=datum, boundary_offsets=(0 if ab_null else -1, 24 if bis_24 else 23), slot_pairs=())

    def boundary_at(self, offset: int) -> datetime:
        """Zeitstempel für einen Boundary-Offset (Stunden seit `datum` 00:00)."""
        return datetime.combine(self.datum, datetime.min.time()) + timedelta(hours=offset)


#: Welches Tagesfenster ein Gerätetyp trägt — **die eine Tabelle** (SOLL §3.3/S1a).
#:
#: ``"rueckwaerts"`` = immer [Vortag 23:00, Heute 23:00) · ``"bedingt"`` = das
#: Fenster der Tageszeile (``tageszeile_ist_rueckwaerts``) · ein Typ, der hier
#: **fehlt**, bekommt [00:00, 24:00) — bitgleich zu vor N-444.
#:
#: ⛔ **Ein neuer Typ in ``TAGESDETAIL_AUSGABE`` gehört hierher**, und zwar
#: bewusst: ``test_n444_tagesdetail_ein_fenster.py::TestJederTypHatEinFenster``
#: verlangt für jeden dort vorkommenden Typ einen Eintrag. Der stille Default
#: soll niemanden treffen, der ein Feld hinzufügt, ohne über sein Fenster
#: nachgedacht zu haben.
TAGESFENSTER_JE_TYP: dict[str, str] = {
    # Bezug: `TagesZusammenfassung.komponenten_kwh` — sein Fenster hängt an der
    # HERKUNFT der Tageszeile (HA-Add-on: Σ der LTS-Slots ⇒ rückwärts;
    # Snapshot-Pfad: [00:00, 24:00)). Quelle: `energie_profil/aggregator.py`
    # schreibt die Provenance, `tageszeile_ist_rueckwaerts` liest sie.
    "waermepumpe": "bedingt",
    # Bezug: `Σ max(0, −batterie_kw)` über die 24 Stundenzeilen —
    # `core/berechnungen/tagesbilanz.py::bilanz_aus_stundenrows`, ausgeliefert
    # über `services/energie_profil/tage_werte.py`. Die Stundenzeile liegt seit
    # N-382 IMMER rückwärts (`core/berechnungen/slot_konvention.py`).
    "speicher": "rueckwaerts",
    # Bezug: Σ der Wallbox-/E-Auto-Serien aus `TagesEnergieProfil.komponenten` —
    # gebucketet mit `slot_konvention.leistungspfad_slot`
    # (`services/energie_profil/aggregator.py`), gelesen in
    # `frontend/src/v4/TagKomponenten.tsx`. Ebenfalls immer rückwärts.
    "wallbox": "rueckwaerts",
    "e-auto": "rueckwaerts",
}


def tagesfenster_fuer(
    typ: Optional[str], datum: date, *, tageszeile_rueckwaerts: bool, kanal_tag: bool = False,
    naht: tuple[bool, bool] = (False, False),
) -> BoundaryRange:
    """Das Tagesfenster, in dem der Tageswert dieses Gerätetyps steht (N-444).

    ⛔ **Warum es diese Funktion gibt (SOLL §3.3/S1a, abgenommen 12.09.2026).**
    Jede Teilmenge, jeder Anteil und jeder Quotient einer Tagessicht wird in dem
    Fenster erhoben, in dem **der Bezug dieser Zeile** steht. Der Bezug ist je
    Gerätetyp verschieden — und darum ist die Regel **nicht** „alle rückwärts":

    ======================  ====================================  ==================
    Typ                     Bezug der Tageszeile                  Fenster
    ======================  ====================================  ==================
    ``waermepumpe``         ``TagesZusammenfassung.komponenten_    **bedingt** —
                            kwh`` (``energie_profil/              ``tageszeile_ist_
                            aggregator.py`` schreibt, N-434)      rueckwaerts``
    ``speicher``            ``Σ max(0, −batterie_kw)``            **immer**
                            (``core/berechnungen/tagesbilanz.py``  rückwärts
                            über ``energie_profil/tage_werte.py``)
    ``wallbox`` /           ``Σ`` der Serien aus ``TagesEnergie    **immer**
    ``e-auto``              Profil.komponenten`` (``energie_       rückwärts
                            profil/aggregator.py`` nach ``slot_
                            konvention.leistungspfad_slot``)
    *unbekannt*             — (kein Tages-Bezug bekannt)          ``[00:00, 24:00)``
    ======================  ====================================  ==================

    **Der Unterschied zwischen „bedingt" und „immer" ist gemessen, nicht
    stilistisch.** Bei der Wärmepumpe hängt das Fenster des Bezugs am
    Deployment: im HA-Add-on ist ``komponenten_kwh`` die Σ der 24 LTS-Slots
    (rückwärts), im Snapshot-Pfad steht dort [00:00, 24:00). Bei Speicher und
    E-Mobilität hängt der Bezug an den **Stundenzeilen**, und die liegen seit
    N-382 unbedingt rückwärts — der Versatz ist dort in **jeder** Installation
    da. Ein unbedingter Schalter über alle Typen machte die Arbeitszahl im
    Snapshot-Pfad wieder falsch (``test_n435_tages_jaz_ein_fenster.py::
    test_snapshot_tag_bleibt_im_tagesfenster``).

    **Was der Versatz anrichtet** (Demo-DB, 12.09.2026): an 18 von 182 Tagen
    weicht die Speicher-Ladung zwischen den beiden Fenstern um mehr als 5 % ab,
    am 25.11.2025 um +131,9 % (1,11 gegen 2,58 kWh). Der Zähler
    ``ladung_netz_kwh`` konnte damit größer sein als sein eigener Bezug — im
    Client still auf 100 % gekappt (``Math.min(1, …)``).

    ⚑ **Der nächste Leser ist der Bereichs-Leser.**
    ``services/snapshot/bereichs_leser.py::lade_tageswerte_je_feld`` trägt
    heute ``rueckwaerts_tage`` **je Tag**, nicht je Typ — das genügt, solange
    ihm sein einziger Aufrufer (``energie_profil/waerme_verlauf.py``) nur
    Wärme-/Kälte-Felder hereinreicht. Sobald ein Aufrufer Typen **mischt**,
    braucht er dieselbe Tabelle; er wird dann hierher umgehängt und nicht mit
    einer zweiten Weiche versehen (F-56). ⛔ In N-444 **nicht** umgebaut: es
    gibt keinen Konsumenten.

    Args:
        typ: ``Investition.typ``. Unbekannt/``None`` ⇒ ``for_day_total``.
        datum: der Tag, dessen Fenster gefragt ist.
        tageszeile_rueckwaerts: Ergebnis von {@link tageszeile_ist_rueckwaerts}
            für **dieselbe** Tageszeile, aus der der Aufrufer seinen Bezug nimmt.
        kanal_tag: der Tag ist ein **Kanal-Tag** (HA-Bauform S4, Bauplan §10a (1)):
            sein Bezug — Bilanz-Ladung, Wallbox-Ladung, WP-Strom — steht im
            Kalendertag ``[00:00, 24:00)`` (``services/kanal/fenster.py``, R-3).
            Dieselbe Regel N-444 (Teilmenge im Fenster ihres Bezugs) gibt dann
            für **jeden** Typ ``for_day_total``; ``TAGESFENSTER_JE_TYP`` gilt
            für Bestandstage unverändert. Damit bleibt auch die
            Speicher-Netzladung (kein Kanal) im Fenster ihrer Ladung.
        naht: ``(ab 00:00, bis 24:00)`` eines Bestandstags an einer Naht zum Kanal-Tag (Nachtrag N2, H64 = A;
            ``kanal/tagesnaht.NahtFenster.fuer``): das Rückwärtsfenster folgt seinem Bezug — die Randstunde, die der
            Kanal-Tag zählt, fällt weg, die aus dem Kanal kommt dazu. Ein Fenster ``[00:00, 24:00)`` bleibt.
    """
    if kanal_tag:
        return BoundaryRange.for_day_total(datum)
    modus = TAGESFENSTER_JE_TYP.get(typ or "")
    if modus == "rueckwaerts" or (modus == "bedingt" and tageszeile_rueckwaerts):
        if any(naht):
            return BoundaryRange.for_day_naht(datum, ab_null=naht[0], bis_24=naht[1])
        return BoundaryRange.for_day_backward(datum)
    return BoundaryRange.for_day_total(datum)
