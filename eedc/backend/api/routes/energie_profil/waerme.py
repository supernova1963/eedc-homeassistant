"""Energie-Profil — Waerme/Klima-Verlauf und -Verteilung (Konzept Waerme/Klima §8).

GET /api/energie-profil/{anlage_id}/waerme-verlauf         — Tagesreihe des Verlaufs (Cockpit → Monat)
GET /api/energie-profil/{anlage_id}/waerme-verlauf-stunden — 24 Stunden eines Tages (Cockpit → Tag)
GET /api/energie-profil/{anlage_id}/waerme-temperaturen-stunden — Vorlauf/Rücklauf/Warmwasser je Gerät und Stunde (Tag)
GET /api/energie-profil/{anlage_id}/waerme-verteilung      — Verteilung des Waerme/Klima-Stroms (Tag · Monat · Jahr)
"""
# Reiner Umzug aus `api/routes/energie_profil/views.py` (18.09.2026, Vorlage 4 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `views.py` haengt den Router ein und
# exportiert die Endpunkt-Namen weiter, die Aufrufer und Tests bisher von dort importierten.

from dataclasses import dataclass, field
from datetime import date
from typing import Any, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from backend.core.exceptions import bad_request, not_found
from backend.api.deps import get_db
from backend.models.anlage import Anlage
from backend.models.investition import Investition
from backend.models.tages_energie_profil import TagesEnergieProfil, TagesZusammenfassung
from ._shared import (
    VerteilungPeriodeResponse,
    VerteilungSegmentResponse,
    VerteilungVerlaufResponse,
    WaermeTemperaturGeraetResponse,
    WaermeTemperaturOhneKanalResponse,
    WaermeTemperaturStundeResponse,
    WaermeTemperaturStundenResponse,
    WaermeVerlaufStundeResponse,
    WaermeVerlaufStundenResponse,
    WaermeVerlaufTagResponse,
)

router = APIRouter()


@router.get(
    "/{anlage_id}/waerme-verlauf",
    response_model=list[WaermeVerlaufTagResponse],
)
async def get_waerme_verlauf(
    anlage_id: int,
    von: date = Query(..., description="Startdatum (inklusiv)"),
    bis: date = Query(..., description="Enddatum (inklusiv)"),
    db: AsyncSession = Depends(get_db),
):
    """Die Tagesreihe des Wärme/Klima-Verlaufs für *Cockpit → Monat*.

    **Warum eine eigene Route neben ``/tage-werte``** (Konzept §8, Bauschnitt 4):
    Jene Route beliefert fünf Konsumenten — die Monats- und die Tagessicht, die
    Auswertungen-Tabelle mit bis zu 366 Tagen und den Monatsbericht — und ihr
    Schema ist an die Frontend-Registry gekoppelt. Ihr ``wp_strom`` ist die Σ
    der Stundenspalte ``waermepumpe_kw`` — ⚠ hier stand bis 11.09.2026
    „Leistungspfad", richtig ist: **Zählerpfad im Rückwärts-Raster**; der
    Unterschied zu ``komponenten_kwh`` ist das Fenster (N-434). Der Verlauf
    nimmt ``komponenten_kwh``, weil die Aufteilung darunter damit rechnet.
    Zwei Zahlen für dieselbe Größe in **einem** Bild wären genau W-17b, den
    dietmar1968 gemeldet hat.

    ⚠ **Der Zeitraum ist auf einen Monat begrenzt.** Die Wärme entsteht aus
    Zähler-Randständen; über ein Jahr wären das Reihen, die niemand für eine
    Linie braucht — die Jahressicht hat ihre eigene Quelle (Monatszeilen).
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    if (bis - von).days > 31:
        raise bad_request("Zeitraum darf maximal 31 Tage umfassen")

    from backend.services.energie_profil.waerme_verlauf import lade_waerme_verlauf

    inv_result = await db.execute(
        select(Investition).where(Investition.anlage_id == anlage_id)
    )
    investitionen_by_id = {str(inv.id): inv for inv in inv_result.scalars().all()}
    zeilen = await lade_waerme_verlauf(
        db, anlage, investitionen_by_id, von, bis,
    )
    return [
        WaermeVerlaufTagResponse(
            datum=z.datum,
            wp_strom_kwh=z.strom_kwh,
            wp_waerme_kwh=z.waerme_kwh,
            wp_kaelte_kwh=z.kaelte_kwh,
            temperatur_c=(
                round(z.temperatur_c, 1) if z.temperatur_c is not None else None
            ),
            # ⚠ **Alles-oder-nichts je Tag** — dieselbe Bauform wie in der
            # Tagesantwort: Wo es keine Aufteilung gibt, stehen `None` statt
            # sechs Nullen. Eine Null sähe aus wie „nichts gelaufen", während
            # die Kachel Strom zeigt.
            wp_modus_strom_heizen_kwh=(
                round(z.stapel.heizen_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_strom_warmwasser_kwh=(
                round(z.stapel.warmwasser_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_strom_kuehlen_kwh=(
                round(z.stapel.kuehlen_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_strom_lueften_kwh=(
                round(z.stapel.lueften_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_strom_entfeuchten_kwh=(
                round(z.stapel.entfeuchten_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_nicht_aufgeteilt_kwh=(
                round(z.stapel.nicht_aufgeteilt_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_strom_bezug_kwh=(
                round(z.stapel.bezug_kwh, 2) if z.stapel.hat_split else None
            ),
            wp_modus_abdeckung_h=(
                round(z.stapel.abdeckung_h, 1) if z.stapel.hat_split else None
            ),
            wp_modus_gemessen=z.stapel.hat_gemessen if z.stapel.hat_split else None,
        )
        for z in zeilen
    ]

def _verteile_linie(ausgaben, nur_geraete, verteilte_felder: dict, formen_je_key: dict, basis_je_ausgabe: dict,
                    wp_aus_kanal: bool) -> tuple[list, float, list[bool]]:
    """Eine Linie des Stunden-Verlaufs über die genannten Ausgabe-Keys — ``(24 Werte, ohne Stundenform, leer je Stunde)``.

    ``nur_geraete`` schränkt **je Ausgabe-Key** auf eine Geräte-Menge ein
    (fehlt der Key darin, zählen alle Geräte). Die Wärme braucht das, weil
    D1 je Gerät entscheidet, WELCHE Zähler es zeichnen — s. ``get_waerme_verlauf_stunden``.

    ⭐ **Spannen-Stunden leer statt 0,0 (HA-Bauform S5, S5-R5; S4 §10e H-2c, S3-R2 «eine Stunde ohne Zeile ist keine 0»):**
    an einem WP-Kanal-Tag (``wp_aus_kanal``, Stunden im Beginn-Raster) trägt eine Stunde, in der KEINER der Zähler der
    Linie eine Zeile hat (alle Formen ``None`` — HAs Lückenregel legt ihre Menge in die Folgestunde mit der Spanne),
    ``None`` statt 0,0; die Folgestunde trägt die Energie, Σ der Stunden = Balken bleibt. Bestandstage unverändert.
    Ohne jede verteilte Menge ``[None] * 24`` wie bisher (S4: keine Linie aus Nullen).
    """
    from backend.core.berechnungen.tages_stapel import STUNDEN, verteile_felder_auf_stunden

    summe = [0.0] * STUNDEN
    ohne_linie = 0.0
    mit_form = [False] * STUNDEN
    hat_formen = False
    for ausgabe in ausgaben:
        je_inv = verteilte_felder.get(ausgabe) or {}
        _erlaubt = (nur_geraete or {}).get(ausgabe)
        if _erlaubt is not None:
            je_inv = {i: f for i, f in je_inv.items() if i in _erlaubt}
        formen = {
            inv_id: {f: formen_je_key.get(f"inv:{inv_id}:{f}", [None] * STUNDEN) for f in felder}
            for inv_id, felder in je_inv.items()
        }
        werte, rest = verteile_felder_auf_stunden(je_inv, formen, basis_je_ausgabe[ausgabe])
        summe = [summe[h] + werte[h] for h in range(STUNDEN)]
        ohne_linie += rest
        for form in (f for je in formen.values() for f in je.values()):
            hat_formen = True
            mit_form = [m or form[h] is not None for h, m in enumerate(mit_form)]
    if sum(summe) <= 1e-9:
        return [None] * STUNDEN, ohne_linie, [False] * STUNDEN
    leer = [wp_aus_kanal and hat_formen and not mit_form[h] and summe[h] == 0.0 for h in range(STUNDEN)]
    return [None if leer[h] else summe[h] for h in range(STUNDEN)], ohne_linie, leer


def _stapel_leer(*linien: tuple[list, list[bool]]) -> list[bool]:
    """Die Stunden des Funktions-Stapels ohne eigene Zeile: mindestens eine Linie ist dort leer (``_verteile_linie``) und
    jede andere ebenfalls leer oder am ganzen Tag ohne Menge — dann gibt es in dieser Stunde keinen Stapel, keine 0."""
    return [
        any(leer[h] for _, leer in linien)
        and all(leer[h] or all(v is None for v in werte) for werte, leer in linien)
        for h in range(len(linien[0][1]))
    ]


def _segment(wert: float, leer: bool) -> Optional[float]:
    """Ein Segment des Funktions-Stapels einer Stunde: ``None`` in einer Stunde ohne eigene Zeile (``_verteile_linie``),
    sonst der Wert auf drei Stellen."""
    return None if leer else round(wert, 3)


def _waerme_funktions_stapel(linie, achsen_geraete: frozenset, waerme_je_slot: list) -> tuple[list[dict], bool]:
    """Der Wärme-Stapel nach Funktion (P-433-3 S3, Bauplan G3/E-P3-10) — je Slot ``wp_waerme_heizen_kwh``,
    ``wp_waerme_warmwasser_kwh`` und ``wp_waerme_uebrige_kwh``, dazu ``verfuegbar``.

    ⭐ **Stapel mit Rest-Segment, nicht Gleichheitsprobe.** Heizen und Warmwasser kommen aus den Summanden-Formen
    (``wp_heizung_kwh``/``wp_warmwasser_kwh``) **nur der Geräte, die D1 nicht über den Gesamtzähler auflöst**
    (``achsen_geraete``, dieselbe Menge wie die Wärme-Linie); was die Linie darüber hinaus trägt — die Wärme eines
    Geräts mit gemeinsamem Wärmemengenzähler —, ist ``wp_waerme_uebrige_kwh`` = Linie − Heizen − Warmwasser, geklemmt
    auf ≥ 0 («Wärme nicht je Funktion gemessen»). Die Stapelhöhe ist damit per Konstruktion die Wärme-Linie
    (``wp_waerme_kwh``), auch an Mischanlagen. Gemessene Wärme bleibt die einzige Quelle; nur die Form ändert sich.

    Die Segmente rechnen auf den gerundeten Werten (drei Stellen wie die Linie), damit ihre Summe die gezeigte Linie
    trifft. Eine Stunde ohne Linien-Wert (Spannen-Stunde eines Kanal-Tags) trägt keine Segmente. ``verfuegbar``: ein
    Gerät (gleich welches) trägt Summanden-Formen mit Menge — sonst setzt die Antwort keines der drei Felder (wie der
    Strom-Stapel)."""
    heizen, _h_ohne, _h_leer = linie(("wp_heizung_kwh",), nur_geraete={"wp_heizung_kwh": achsen_geraete})
    warmwasser, _w_ohne, _w_leer = linie(("wp_warmwasser_kwh",), nur_geraete={"wp_warmwasser_kwh": achsen_geraete})
    # «Verfügbar», wenn IRGENDEIN Gerät Summanden-Formen trägt (Bauplan S3-4) — auch eines, das D1 über den
    # Gesamtzähler auflöst: dann ist sein Segment der Rest (Fixture B, §5 «die Wahrheit über den Zähler»).
    alle, _a_ohne, _a_leer = linie(("wp_heizung_kwh", "wp_warmwasser_kwh"))
    verfuegbar = any(v is not None for v in alle)
    if not verfuegbar:
        return [{} for _ in waerme_je_slot], False
    segmente: list[dict] = []
    for h, waerme in enumerate(waerme_je_slot):
        if waerme is None:
            segmente.append({})
            continue
        hz, ww = round(heizen[h] or 0.0, 3), round(warmwasser[h] or 0.0, 3)
        segmente.append({
            "wp_waerme_heizen_kwh": hz,
            "wp_waerme_warmwasser_kwh": ww,
            "wp_waerme_uebrige_kwh": round(max(0.0, round(waerme, 3) - hz - ww), 3),
        })
    return segmente, True


@dataclass
class _WaermeStundenKontext:
    """Die geteilten Eingänge von ``get_waerme_verlauf_stunden`` (RF-58): der Tag (Eingänge wie ``tag-detail``, Beiträge,
    Tagesmengen ``detail``), die Zuordnung (Mapping, Energie-Quellen, MQTT-Zähler), die Formen aus der Standreihe bzw. dem
    Kanal-Stundentag, die Verteilung und — nach ``_waerme_linie_d1``/``_funktions_stapel`` — Linien und Stapel."""

    anlage_id: int
    investitionen_by_id: dict
    eingaenge: Any
    beitraege: list
    detail: Any
    mapping: dict
    quellen_energy: dict
    mqtt_keys: set
    # ── Verteilung (`_stunden_verteilung`) ──
    verteilte_felder: dict = field(default_factory=dict)
    formen_je_key: dict = field(default_factory=dict)
    gesamt_felder: dict = field(default_factory=dict)
    verteilung: Any = None
    basis_je_ausgabe: dict = field(default_factory=dict)
    # ── Linien und Wärme-Stapel (`_waerme_linie_d1`) ──
    waerme_je_slot: list = field(default_factory=list)
    waerme_ohne: float = 0.0
    kaelte_je_slot: list = field(default_factory=list)
    kaelte_ohne: float = 0.0
    waerme_segmente: list = field(default_factory=list)
    waerme_stapel_verfuegbar: bool = False
    # ── Funktions-Stapel (`_funktions_stapel`) ──
    funk_heizen: list = field(default_factory=list)
    funk_ww: list = field(default_factory=list)
    funktions_stapel_verfuegbar: bool = False
    funktion_ohne: float = 0.0
    leer_funktion: list = field(default_factory=list)
    wp_kw: dict = field(default_factory=dict)
    anlage: Any = None

    def linie(self, ausgaben, *, nur_geraete=None) -> tuple[list, float, list[bool]]:
        """Eine Linie über die genannten Ausgabe-Keys (``_verteile_linie``)."""
        return _verteile_linie(ausgaben, nur_geraete, self.verteilte_felder, self.formen_je_key, self.basis_je_ausgabe,
                               self.eingaenge.wp_aus_kanal)

    def zaehler(self, inv_id: str, feld: str):
        """``(sensor_key, sensor_id)`` des Feldes, wenn es einen Zähler trägt (``feld_hat_zaehler``), sonst ``None``."""
        from backend.services.snapshot.keys import feld_hat_zaehler

        cfg = ((self.mapping.get(inv_id) or {}).get("felder") or {}).get(feld)
        key = f"inv:{inv_id}:{feld}"
        if not feld_hat_zaehler(cfg, key, self.quellen_energy, self.mqtt_keys):
            return None
        return key, (cfg.get("sensor_id") if isinstance(cfg, dict) else None)


# Form (RF-58, Bauform RF-1; als Kommentar, weil der Route-Docstring die OpenAPI-Beschreibung ist): `_waerme_tag` (die
# Tagesmengen wie `tag-detail`) · `_stunden_verteilung` (je Zähler die Form, Verteilung des Tages-Stapels: Σ Stunden = Balken) ·
# `_waerme_linie_d1` (Wärme-Linie mit D1 je Gerät, N-391b; Kälte-Linie; Wärme-Stapel nach Funktion) · `_funktions_stapel`
# (Heizen/Warmwasser-Strom, «übrige» = max(0, Gesamt − Heizen − WW) je Slot, `None` ohne Gesamtstrom) · `_antwort` (die 24 Zeilen
# und die Tageswerte ohne Stundenform). Geteilte Eingänge: `_WaermeStundenKontext`.
@router.get(
    "/{anlage_id}/waerme-verlauf-stunden",
    response_model=WaermeVerlaufStundenResponse,
)
async def get_waerme_verlauf_stunden(
    anlage_id: int,
    datum: date = Query(..., description="Tag (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Der Wärme/Klima-Verlauf von *Cockpit → Tag* — 24 Stunden (Bauschnitt 5).

    **Warum eine eigene Route und nicht ``tag-detail``** (Entscheid Gernot
    11.09.2026): ``tag-detail`` wird im Client mit ``.catch(() => null)``
    geladen — ein Fehler im Stundenteil nähme den ganzen Wärmepumpen-Block des
    Tages mit. Und die Stundenform kostet beim ersten Aufruf je Zähler 25
    Stände; die Kacheln sollen darauf nicht warten. Präzedenz: der Monat.

    ⭐ **Die Stunde verteilt den Tag** (``core/berechnungen/tages_stapel.py``):
    dieselbe Geräte-Auswahl wie ``tag-detail`` (``beitraege_des_tages``), dieselbe
    Tageszeile, dasselbe Fenster (N-434/N-435) — die Summe der 24 Stunden ist
    der Balken darunter. Temperatur liefert die Stundenantwort, nicht diese.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    ctx = await _waerme_tag(db, anlage, anlage_id, datum)
    await _stunden_verteilung(db, anlage, datum, ctx)
    _waerme_linie_d1(ctx)
    await _funktions_stapel(db, datum, ctx)
    return _antwort(ctx)


async def _waerme_tag(db: AsyncSession, anlage, anlage_id: int, datum: date) -> _WaermeStundenKontext:
    """Der Tag (RF-58): dieselben Eingänge wie ``tag-detail`` (``tages_eingaenge``, an einem WP-Kanal-Tag aus dem
    Kanal-Stundentag), dieselben Beiträge (``beitraege_des_tages`` mit Stufe N-462 und Summanden N-766) und die Zuordnung
    für die Formen."""
    from backend.core.berechnungen.tages_stapel import beitraege_des_tages, summanden_aus_tageswerten
    from backend.services.energie_profil.kanal_stunden import tages_eingaenge
    from backend.services.snapshot.aggregator import get_wp_strom_stufe_je_investition
    from backend.services.snapshot.keys import extract_quellen_energy
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    inv_result = await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))
    investitionen_by_id = {str(inv.id): inv for inv in inv_result.scalars().all()}

    # ── Der Tag: dieselben Eingänge wie `tag-detail` ─────────────────────────
    # HA-Bauform S4 (E-S4-1, §10a (2)): an einem WP-Kanal-Tag die Tagesmengen aus dem Kanal-Stundentag (Σ Stunden ≡
    # Tag) — derselbe Aufruf wie `tag-detail`; die Normierung der Stundenform trifft dann den Kanal, «ohne Stundenform»
    # bleibt 0, wo Balken = Kanal.
    eingaenge = await tages_eingaenge(db, anlage, investitionen_by_id, datum)
    wp_kwh_je_inv = eingaenge.wp_kwh_je_inv
    gemessen_je_inv = eingaenge.gemessen_je_inv
    beitraege = beitraege_des_tages(
        gemessen_je_inv, wp_kwh_je_inv, eingaenge.splits, investitionen_by_id, datum,
        # N-462: dieselbe Stufe wie im Tag-Detail — sonst nennt derselbe Tag
        # zwei verschiedene Abzüge.
        stufe_je_inv=await get_wp_strom_stufe_je_investition(
            db, anlage, investitionen_by_id, tag=datum,      # N10 (Regel 5): die Stufe des Tags
        ),
        # N-766: dieselben Summanden wie im Tag-Detail.
        summanden_je_inv=summanden_aus_tageswerten(eingaenge.detail.werte_je_inv),
    )
    detail = eingaenge.detail

    # ── Die Form: je Zähler die 24 Slots aus derselben Standreihe ───────────
    mapping = (anlage.sensor_mapping or {}).get("investitionen", {}) or {}
    quellen_energy = extract_quellen_energy(anlage)
    mqtt_keys = await mqtt_zaehler_keys(db, anlage.id)
    return _WaermeStundenKontext(anlage_id=anlage_id, investitionen_by_id=investitionen_by_id, eingaenge=eingaenge,
                                 beitraege=beitraege, detail=detail, mapping=mapping, quellen_energy=quellen_energy,
                                 mqtt_keys=mqtt_keys, anlage=anlage)


def _zaehler_der_verteilung(ctx: _WaermeStundenKontext, investitionen_by_id: dict) -> tuple[dict, dict[str, list[str]]]:
    """Die Zähler, deren Form der Tag braucht (RF-58): je gemessenem Beitrag seine Felder und Summanden (N-766) und die
    Gesamt-Felder der Beitragsschicht, dazu die Felder, die den TAGESWERT der Linien trugen (N-437, WK-09 B2) —
    ``(zaehler, gesamt_felder)``; ``ctx.verteilte_felder`` wird hier gesetzt."""
    from backend.services.snapshot.aggregator import WAERME_AUSGABE_KEYS
    from backend.services.snapshot.keys import feld_hat_zaehler
    from backend.services.snapshot.komponenten_beitraege import investition_beitraege

    mapping, quellen_energy, mqtt_keys, detail = ctx.mapping, ctx.quellen_energy, ctx.mqtt_keys, ctx.detail
    _zaehler = ctx.zaehler
    zaehler: dict[str, tuple[str, object]] = {}
    gesamt_felder: dict[str, list[str]] = {}
    for b in ctx.beitraege:
        if not b.gemessen:
            continue
        for feld in (*b.felder, *b.summanden):   # N-766: auch die Summanden-Zähler
            z = _zaehler(b.inv_id, feld)
            if z:
                zaehler[z[0]] = z
        inv = investitionen_by_id.get(b.inv_id)
        felder_cfg = (mapping.get(b.inv_id) or {}).get("felder") or {}
        gesamt_felder[b.inv_id] = [
            beitrag.feld for beitrag in investition_beitraege(
                inv, mapping.get(b.inv_id) or {},
                ist_verfuegbar=lambda f, _c=felder_cfg, _i=b.inv_id: feld_hat_zaehler(
                    _c.get(f), f"inv:{_i}:{f}", quellen_energy, mqtt_keys,
                ),
            )
        ]
        for feld in gesamt_felder[b.inv_id]:
            z = _zaehler(b.inv_id, feld)
            if z:
                zaehler[z[0]] = z
    # ── Linien (Wärme, Kälte): nur die Felder, die den TAGESWERT trugen ──
    # N-437: Bis 11.09.2026 las diese Schleife die Form JEDES zugeordneten
    # Wärmezählers — auch eines Geräts, dessen Tageswert wegen Rücksprung oder
    # Tagesreset verworfen war —, und nur das exakte Gerätefeld (Kälte je
    # Innengerät bekam keine Form). `felder_je_inv` ist genau die Schlüsselmenge,
    # mit der der Tag aufgelöst hat.
    # ⭐ Seit WK-09 B2 stehen hier auch die **Funktions**-Zähler
    # (`strom_heizen_kwh`/`strom_warmwasser_kwh`, SOLL §3.3/S2a). Sie brauchen
    # dieselbe Stundenform aus derselben Standreihe wie die Linien — eine
    # zweite Leseschleife wäre die F-56-Klasse.
    verteilte_felder = {
        ausgabe: detail.felder_je_inv.get(ausgabe, {})
        for ausgabe in (
            *sorted(WAERME_AUSGABE_KEYS), "wp_waerme_kwh", "wp_kaelte_kwh",
            "wp_strom_heizen_kwh", "wp_strom_warmwasser_kwh",
        )
    }
    for je_inv in verteilte_felder.values():
        for inv_id, felder in je_inv.items():
            for feld in felder:
                z = _zaehler(inv_id, feld)
                if z:
                    zaehler[z[0]] = z
    ctx.verteilte_felder = verteilte_felder
    return zaehler, gesamt_felder


def _summe_je_slot(formen_je_key: dict, keys: list[str]) -> list:
    """Σ der Formen der genannten Zähler je Slot; ein Slot ohne jede Form ``None`` (RF-58, vorher Closure)."""
    from backend.core.berechnungen.tages_stapel import STUNDEN

    reihen = [formen_je_key[k] for k in keys if k in formen_je_key]
    if not reihen:
        return [None] * STUNDEN
    return [
        (sum(r[h] for r in reihen if r[h] is not None)
         if any(r[h] is not None for r in reihen) else None)
        for h in range(STUNDEN)
    ]


async def _stunden_verteilung(db: AsyncSession, anlage, datum: date, ctx: _WaermeStundenKontext) -> None:
    """Die Verteilung des Tages auf 24 Stunden (RF-58): je Zähler die Form (Standreihe bzw. Kanal-Stundentag,
    ``wp_stundenformen``), daraus ``verteile_tages_stapel_auf_stunden`` — Σ Stunden = Balken; dazu die Basis-Felder je
    Ausgabe-Key für die Linien."""
    from backend.core.berechnungen.tages_stapel import STUNDEN, StundenFormen, verteile_tages_stapel_auf_stunden
    from backend.services.energie_profil.kanal_stunden import wp_stundenformen
    from backend.services.snapshot.aggregator import TAGESDETAIL_AUSGABE

    zaehler, gesamt_felder = _zaehler_der_verteilung(ctx, ctx.investitionen_by_id)
    beitraege = ctx.beitraege
    # HA-Bauform E-S3-2 (H-1 → A): an einem WP-Kanal-Tag kommt die Form aus dem Kanal-Stundentag (HAs `change` je
    # Zähler, Modus-Stunden aus den abgeleiteten Kanälen) — die Verteilung darunter bleibt, Σ Stunden = Balken.
    formen_je_key, modus_stunden = await wp_stundenformen(db, anlage, datum, zaehler)

    formen = StundenFormen(
        felder_je_inv={
            b.inv_id: {
                feld: formen_je_key.get(f"inv:{b.inv_id}:{feld}", [None] * STUNDEN)
                for feld in (*b.felder, *b.summanden)   # N-766: Summanden mit eigener Form
            }
            for b in beitraege if b.gemessen
        },
        gesamt_je_inv={
            inv_id: _summe_je_slot(formen_je_key, [f"inv:{inv_id}:{f}" for f in felder])
            for inv_id, felder in gesamt_felder.items()
        },
        modus_stunden_je_inv=modus_stunden,
    )
    ctx.formen_je_key = formen_je_key
    ctx.gesamt_felder = gesamt_felder
    ctx.verteilung = verteile_tages_stapel_auf_stunden(beitraege, formen)

    # ── Linien: je Gerät, je Feld verteilt, je Stunde aufgelöst (N-437) ────
    # Die Bauform des Stapels (`verteile_felder_auf_stunden`). Was keine Form
    # hat, wird NICHT still fallen gelassen, sondern je Größe genannt
    # (`*_ohne_stundenform_kwh`, Entscheid E6 (a), BS5 W1).
    # ⛔ Hier stand bis 11.09.2026: „Fehlt einem Schlüssel die Form, bekommt er
    # KEINE Linie" — die ganze Wärme eines Keys verschwand, und die Linie war
    # kleiner als die Kachel, ohne Hinweis (gemessen: Tag 7,0, Linie 2,0).
    # S4 bleibt gewahrt: Ohne jede verteilte Menge entsteht keine Linie aus
    # Nullen — dann steht nur der genannte Rest da.
    ctx.basis_je_ausgabe = {
        ausgabe: feld for (t, feld), ausgabe in TAGESDETAIL_AUSGABE.items()
        if t == "waermepumpe"
    }


def _waerme_linie_d1(ctx: _WaermeStundenKontext) -> None:
    """Wärme- und Kälte-Linie (RF-58): die Wärme mit D1 je Gerät (N-391/N-391b — Gesamtzähler, wo er den Tageswert trug,
    sonst die Achsen), die Kälte über ``wp_kaelte_kwh``, dazu der Wärme-Stapel nach Funktion mit Rest-Segment
    (``_waerme_funktions_stapel``, P-433-3 S3)."""
    from backend.core.berechnungen.waermepumpe_kennzahl import geraete_mit_gesamtwaerme
    from backend.services.snapshot.aggregator import WAERME_AUSGABE_KEYS

    detail, verteilte_felder, _linie = ctx.detail, ctx.verteilte_felder, ctx.linie
    # N-391/D1 — **Gesamtwert vor Summanden, auch in der Linie.** Der gemeinsame
    # Wärmemengenzähler steht bewusst NICHT in `WAERME_AUSGABE_KEYS`: die Menge
    # dort wird **summiert**, und ein Gerät mit Gesamtzähler UND Aufteilung
    # zeichnete seine Wärme dann zweimal. Gemessen wird deshalb dieselbe
    # Vorrangfrage wie im Monat — trug der Gesamtzähler den Tageswert, ist er
    # die Linie; sonst sind es die beiden Achsen.
    #
    # ⛔ **N-391b: die Frage wird je GERÄT gestellt, nicht für die Anlage.** Hier
    # stand bis zum 14.09.2026 ein Alles-oder-nichts: *trägt IRGENDEIN Gerät
    # `wp_waerme_kwh`, zeichne für ALLE nur den Gesamtschlüssel.* Bei zwei
    # verschieden zählenden Wärmepumpen fiel damit die ganze Wärme der zweiten
    # aus der Linie — sie stand weder im Balken noch im genannten Rest, weil das
    # Feld gar nicht erst gelesen wurde. Jetzt bekommt jedes Gerät den Zähler,
    # den D1 für es wählt: die Summe je Slot ist Σ je Gerät nach D1.
    _gesamt_geraete = geraete_mit_gesamtwaerme(
        detail.werte_je_inv.get("wp_waerme_kwh"),
    )
    _achsen_geraete = frozenset(
        inv_id
        for key in WAERME_AUSGABE_KEYS
        for inv_id in (verteilte_felder.get(key) or {})
    ) - _gesamt_geraete
    ctx.waerme_je_slot, ctx.waerme_ohne, _ = _linie(
        (*sorted(WAERME_AUSGABE_KEYS), "wp_waerme_kwh"),
        nur_geraete={
            **{key: _achsen_geraete for key in WAERME_AUSGABE_KEYS},
            "wp_waerme_kwh": _gesamt_geraete,
        },
    )
    ctx.kaelte_je_slot, ctx.kaelte_ohne, _ = _linie(("wp_kaelte_kwh",))
    # P-433-3 S3 (G3): dieselbe Wärme als Stapel nach Funktion mit Rest-Segment — Höhe = die Linie darüber.
    ctx.waerme_segmente, ctx.waerme_stapel_verfuegbar = _waerme_funktions_stapel(
        _linie, _achsen_geraete, ctx.waerme_je_slot)


async def _funktions_stapel(db: AsyncSession, datum: date, ctx: _WaermeStundenKontext) -> None:
    """Der Funktions-Stapel (RF-58, WK-09 B2): Heizen- und Warmwasser-Strom als Linien, «verfügbar» am TAGESWERT, die
    Stunden ohne eigene Zeile (``_stapel_leer``) und die Zählerspalte des Slots (``wp_strom_je_stunde``) — die Segmente
    je Slot bildet ``_funktions_segmente``."""
    from backend.services.energie_profil.kanal_stunden import wp_strom_je_stunde

    _linie, detail = ctx.linie, ctx.detail
    # ── Der Funktions-Stapel (WK-09 B2, SOLL §3.3/S2a) ─────────────────────
    #
    # **Dieselbe Verteilung wie die Linien**, nur eine andere Familie: Heizen und
    # Warmwasser sind **Summanden** des Gesamtstroms, während der Betriebsart-
    # Stapel darüber **Teilmengen** führt (SOLL §3.2). Beide gleichzeitig zu
    # stapeln hieße, Teilmengen zu Summanden zu addieren — deshalb schaltet der
    # Verlauf um, statt zu überlagern (S2a), und deshalb tragen die Felder
    # eigene Namen.
    #
    # ⚠ `_linie` gibt `[None] * 24` zurück, wenn nichts verteilt wurde. Für einen
    # **Stapel** ist das kein brauchbarer Eingang (eine Stunde ohne Warmwasser
    # ist eine echte 0, keine fehlende Aussage) — die Segmente werden deshalb
    # unten gegen `funktions_stapel_verfuegbar` aufgelöst, wie der
    # Betriebsart-Stapel gegen `hat_split`.
    funk_heizen, funk_heizen_ohne, leer_heizen = _linie(("wp_strom_heizen_kwh",))
    funk_ww, funk_ww_ohne, leer_ww = _linie(("wp_strom_warmwasser_kwh",))
    # „Nach Funktion" gibt es nur, wo Funktions-Zähler gepflegt sind — sonst hat
    # die Sicht nichts zu sagen (S2a). Maßgeblich ist der TAGESWERT, nicht die
    # Stundenform: ein Zähler ohne Form wird unten genannt, nicht verschwiegen.
    ctx.funktions_stapel_verfuegbar = any(
        (detail.werte.get(k) or 0.0) > 0.0
        for k in ("wp_strom_heizen_kwh", "wp_strom_warmwasser_kwh")
    )
    ctx.funk_heizen, ctx.funk_ww = funk_heizen, funk_ww
    ctx.funktion_ohne = funk_heizen_ohne + funk_ww_ohne
    ctx.leer_funktion = _stapel_leer((funk_heizen, leer_heizen), (funk_ww, leer_ww))

    # Die Zählerspalte des Slots — ihre Summe ist die Kachel „Strom verbraucht" (an einem WP-Kanal-Tag der Adapter).
    gespeichert = await wp_strom_je_stunde(db, ctx.anlage_id, datum)
    ctx.wp_kw = await _gesamtstrom_aus_staenden(db, datum, ctx, gespeichert) or gespeichert


#: Rundung der gespeicherten Zählerspalte über 24 Slots — bis dahin ist «derselbe Tageswert» (H-F1).
_GESAMT_TOL_KWH = 0.05


async def _gesamtstrom_aus_staenden(db: AsyncSession, datum: date, ctx: _WaermeStundenKontext,
                                   gespeichert: Optional[dict] = None) -> Optional[dict[int, Optional[float]]]:
    """Fund-Päckchen F (H-F1, Entscheid Master 23.11.2026, «eine Sicht, eine Quelle für alle Formen des Tages»): an einem
    Tag ohne WP-Kanal-Deckung kommt der Gesamtstrom je Slot aus denselben Ständen wie die Summanden-Formen
    (``lade_stundenformen``: Lücke ⇒ Bündel in der Stunde danach, N-817) — sonst stünde die gespeicherte Stundenzeile
    neben gebündelten Summanden, und «übrige» (Gesamt − Heizen − Warmwasser, je Slot ≥ 0) entstünde aus zwei Quellen.
    Die Gesamt-Zähler: je an dem Tag aktiver Wärmepumpe die Zähler der Beitragsschicht (``_strom_zaehler_der_geraete``,
    dieselbe Auswahl wie ``waermepumpe_kw`` der Stundenzeile). Nur, wenn jedes Gerät solche Zähler hat und jeder Stände
    trägt, und nur, wenn die Stände denselben Tageswert ergeben wie die gespeicherte Zählerspalte (``gespeichert``, bis auf
    deren Rundung ``_GESAMT_TOL_KWH``) — es wird nur die Verteilung auf die Stunden getauscht, nie die Menge (Kachel
    «Strom verbraucht»). Sonst ``None``: die Zählerspalte der Stundenzeile bleibt (etwa ein Gerät nur mit
    Leistungssensor, eine seither geänderte Zuordnung)."""
    from backend.services.snapshot.stunden_leser import lade_stundenformen

    if ctx.eingaenge.wp_aus_kanal:
        return None
    geraete = [i for i, inv in ctx.investitionen_by_id.items()
               if getattr(inv, "typ", None) == "waermepumpe" and inv.ist_aktiv_an(datum)]
    je_geraet = _strom_zaehler_der_geraete(ctx.anlage, ctx.investitionen_by_id, geraete, ctx.mqtt_keys)
    if not geraete or not all(je_geraet.get(i) for i in geraete):
        return None
    keys = [k for i in geraete for k in je_geraet[i]]
    fehlend = [k for k in keys if k not in ctx.formen_je_key]
    formen = dict(ctx.formen_je_key)
    if fehlend:
        formen.update(await lade_stundenformen(db, ctx.anlage, datum, [(k, _sensor_id(ctx.anlage, k)) for k in fehlend]))
    if any(k not in formen for k in keys):
        return None
    reihe = dict(enumerate(_summe_je_slot(formen, keys)))
    tag_gespeichert = sum(v for v in (gespeichert or {}).values() if v is not None)
    if abs(sum(v for v in reihe.values() if v is not None) - tag_gespeichert) > _GESAMT_TOL_KWH:
        return None
    return reihe


def _funktions_segmente(ctx: _WaermeStundenKontext, h: int) -> dict:
    """Die drei Segmente der Funktions-Sicht eines Slots.

    ⭐ **Die Stapelhöhe ist der Gesamtstrom** (SOLL §3.3/S2a, K1): `uebrige`
    füllt auf, was die Funktions-Zähler nicht erklären — Standby, ein
    zweites Gerät ohne solche Zähler. Bezug ist **`wp_strom_kwh` dieses
    Slots**, also genau die Größe, deren Summe die Kachel „Strom
    verbraucht" ist; hier entsteht kein zweiter Gesamtstrom.

    ⚠ **`bezug_kwh` des Betriebsart-Stapels wäre hier falsch:** die Größe
    zählt nur Geräte, die eine **Betriebsart**-Aufteilung beigesteuert
    haben. Ein Gerät mit Funktions-Zählern, aber ohne Betriebsart-Zähler und
    ohne Modus-Signal (Sprosse **F5**) trägt dort 0 bei — der Rest wäre
    negativ, und genau diese Lage ist der Anlass von B2.
    """
    if not ctx.funktions_stapel_verfuegbar:
        return {}
    leer_funktion = ctx.leer_funktion
    heizen = ctx.funk_heizen[h] or 0.0
    warmwasser = ctx.funk_ww[h] or 0.0
    gesamt = ctx.wp_kw.get(h)
    return {
        # HA-Bauform S5 (S5-R5): eine Stunde ohne eigene Zeile an einem WP-Kanal-Tag ist leer, keine 0.
        "wp_funktion_strom_heizen_kwh": _segment(heizen, leer_funktion[h]),
        "wp_funktion_strom_warmwasser_kwh": _segment(warmwasser, leer_funktion[h]),
        # Ohne Gesamtstrom in diesem Slot gibt es keinen Rest zu benennen —
        # `None` heißt „keine Aussage", nicht 0 (ADR-002/P4).
        "wp_funktion_uebrige_kwh": (
            round(max(0.0, gesamt - heizen - warmwasser), 3)
            if gesamt is not None else None
        ),
    }


def _r(v: float, hat: bool, stellen: int = 3):
    """Gerundet, wenn der Slot eine Aufteilung trägt (``hat_split``), sonst ``None`` (RF-58, vorher Closure)."""
    return round(v, stellen) if hat else None


def _antwort(ctx: _WaermeStundenKontext) -> WaermeVerlaufStundenResponse:
    """Die Antwort (RF-58): je Stunde Strom (Zählerspalte), Wärme, Kälte, Betriebsart-Stapel (nur mit Aufteilung, sonst
    ``None``), Funktions-Segmente und Wärme-Segmente; dazu Raster und die Tageswerte ohne Stundenform."""
    from backend.core.berechnungen.slot_konvention import RASTER_BEGINN, RASTER_ENDE

    wp_kw, waerme_je_slot, kaelte_je_slot = ctx.wp_kw, ctx.waerme_je_slot, ctx.kaelte_je_slot
    zeilen = []
    for h, s in enumerate(ctx.verteilung.stunden):
        hat = s.hat_split
        zeilen.append(WaermeVerlaufStundeResponse(
            stunde=h,
            wp_strom_kwh=(round(wp_kw[h], 3) if wp_kw.get(h) is not None else None),
            wp_waerme_kwh=(
                round(waerme_je_slot[h], 3) if waerme_je_slot[h] is not None else None
            ),
            wp_kaelte_kwh=(
                round(kaelte_je_slot[h], 3) if kaelte_je_slot[h] is not None else None
            ),
            wp_modus_strom_heizen_kwh=_r(s.heizen_kwh, hat),
            wp_modus_strom_warmwasser_kwh=_r(s.warmwasser_kwh, hat),
            wp_modus_strom_kuehlen_kwh=_r(s.kuehlen_kwh, hat),
            wp_modus_strom_lueften_kwh=_r(s.lueften_kwh, hat),
            wp_modus_strom_entfeuchten_kwh=_r(s.entfeuchten_kwh, hat),
            wp_modus_nicht_aufgeteilt_kwh=_r(s.nicht_aufgeteilt_kwh, hat),
            wp_modus_strom_bezug_kwh=_r(s.bezug_kwh, hat),
            wp_modus_abdeckung_h=_r(s.abdeckung_h, hat, 1),
            wp_modus_gemessen=s.hat_gemessen if hat else None,
            **_funktions_segmente(ctx, h),
            **ctx.waerme_segmente[h],
        ))
    ohne = ctx.verteilung.ohne_stundenform_kwh
    waerme_ohne, kaelte_ohne, funktion_ohne = ctx.waerme_ohne, ctx.kaelte_ohne, ctx.funktion_ohne
    return WaermeVerlaufStundenResponse(
        stunden=zeilen,
        # HA-Bauform S4 (S4-E2 A): an einem WP-Kanal-Tag liegen alle Stunden auf dem Beginn (Kanal-Stunden, Modus aus
        # den abgeleiteten Kanälen, Snapshot-Formen umgelegt), sonst auf dem Ende (Backward-Slots).
        raster=RASTER_BEGINN if ctx.eingaenge.wp_aus_kanal else RASTER_ENDE,
        ohne_stundenform_kwh=round(ohne, 2) if ohne > 0.005 else None,
        waerme_ohne_stundenform_kwh=round(waerme_ohne, 2) if waerme_ohne > 0.005 else None,
        kaelte_ohne_stundenform_kwh=round(kaelte_ohne, 2) if kaelte_ohne > 0.005 else None,
        funktions_stapel_verfuegbar=ctx.funktions_stapel_verfuegbar,
        waerme_funktions_stapel_verfuegbar=ctx.waerme_stapel_verfuegbar,
        funktion_ohne_stundenform_kwh=(
            round(funktion_ohne, 2) if funktion_ohne > 0.005 else None
        ),
    )

def _strom_zaehler_der_geraete(anlage, investitionen_by_id: dict, inv_ids, mqtt_keys) -> dict[str, list[str]]:
    """Je Gerät die Schlüssel seiner Gesamt-Strom-Zähler (K3-Auswahl der Beitragsschicht, nur mit Zähler) — der Strom je
    Stunde, an dem ``temperatur_tagesmittel`` ohne Modus-Signal die Betriebsstunden erkennt. Dieselbe Auswahl wie die
    Gesamt-Form des Wärme-Verlaufs (``gesamt_felder`` in ``_zaehler_der_verteilung``, Phase von ``get_waerme_verlauf_stunden``)."""
    from backend.services.snapshot.keys import extract_quellen_energy, feld_hat_zaehler
    from backend.services.snapshot.komponenten_beitraege import investition_beitraege

    mapping = (anlage.sensor_mapping or {}).get("investitionen", {}) or {}
    quellen_energy = extract_quellen_energy(anlage)
    out: dict[str, list[str]] = {}
    for inv_id in inv_ids:
        felder_cfg = (mapping.get(inv_id) or {}).get("felder") or {}

        def _hat(f, _c=felder_cfg, _i=inv_id) -> bool:
            return feld_hat_zaehler(_c.get(f), f"inv:{_i}:{f}", quellen_energy, mqtt_keys)

        out[inv_id] = [f"inv:{inv_id}:{b.feld}" for b in investition_beitraege(
            investitionen_by_id.get(inv_id), mapping.get(inv_id) or {}, ist_verfuegbar=_hat) if _hat(b.feld)]
    return out


def _sensor_id(anlage, key: str):
    _, inv_id, feld = key.split(":", 2)
    cfg = ((((anlage.sensor_mapping or {}).get("investitionen", {}) or {}).get(inv_id) or {}).get("felder") or {}).get(feld)
    return cfg.get("sensor_id") if isinstance(cfg, dict) else None


def _r1(v: Optional[float]) -> Optional[float]:
    return round(v, 1) if v is not None else None


def _temperatur_stunde(h: int, reihen: dict):
    """Eine Stunde: die Mittel auf 0,1 °C und die Spreizung aus dem Layer auf den gezeigten Werten (wie live, S1-N3)."""
    from backend.core.berechnungen.temperatur import spreizung_k

    werte = {name: _r1(reihe[h]) for name, reihe in reihen.items()}
    return WaermeTemperaturStundeResponse(
        stunde=h, **werte, spreizung_k=_r1(spreizung_k(werte.get("vorlauf_c"), werte.get("ruecklauf_c"))),
    )


def _temperatur_geraet(g, inv, formen_je_key: dict, modus_stunden: dict, strom_keys: list[str]):
    """Ein Gerät der Temperatur-Antwort: 24 Stunden und der Kopf aus dem Layer (``temperatur_tagesmittel``)."""
    from backend.core.berechnungen.temperatur_tagesmittel import temperatur_tagesmittel

    leer = [None] * 24
    vorlauf, ruecklauf = g.reihen.get("vorlauf_c", leer), g.reihen.get("ruecklauf_c", leer)
    reihen = [formen_je_key[k] for k in strom_keys if k in formen_je_key]
    strom = [sum(r[h] for r in reihen if r[h] is not None) if any(r[h] is not None for r in reihen) else None
             for h in range(24)] if reihen else []
    m = temperatur_tagesmittel(vorlauf, ruecklauf, modus_stunden=modus_stunden.get(g.inv_id, ()), strom_kwh=strom)
    return WaermeTemperaturGeraetResponse(
        investition_id=int(g.inv_id), bezeichnung=getattr(inv, "bezeichnung", "") or "",
        stunden=[_temperatur_stunde(h, g.reihen) for h in range(24)],
        abdeckung_h=g.abdeckung_h,
        vorlauf_mittel_c=_r1(m.vorlauf_c), spreizung_mittel_k=_r1(m.spreizung_k),
        betriebsstunden=m.betriebsstunden, betrieb_aus=m.betrieb_aus,
    )


@router.get(
    "/{anlage_id}/waerme-temperaturen-stunden",
    response_model=WaermeTemperaturStundenResponse,
)
async def get_waerme_temperaturen_stunden(
    anlage_id: int,
    datum: date = Query(..., description="Tag (YYYY-MM-DD)"),
    db: AsyncSession = Depends(get_db),
):
    """Vorlauf, Rücklauf und Warmwasser je Wärmepumpe und Stunde — das Temperatur-Diagramm in *Cockpit → Tag*
    (P-433-3 S3, #432; Bauplan G4, E-P3-11).

    **Eigene Route** aus demselben Grund wie der Wärme-Verlauf (Entscheid 11.09.2026): bleibt sie aus, fehlt nur das
    Diagramm. Die Stunden kommen aus dem Tagesleser ``kanal_stunden.wp_temperaturen_je_stunde`` (Stundenmittel der
    Mittelwert-Kanäle, im Raster des Verlaufs desselben Tages); der Kopf je Gerät — Ø Vorlauf, Ø Spreizung,
    Betriebsstunden — aus dem Layer ``temperatur_tagesmittel`` mit den Modus- und Strom-Stunden des Tages
    (``kanal_stunden.wp_stundenformen``, dieselbe Quelle wie der Verlauf). Nur HA-Langzeitstatistik füllt den Kanal;
    ein zugeordnetes Feld ohne Kanal steht in ``ohne_kanal``.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    from backend.services.energie_profil.kanal_stunden import wp_stundenformen, wp_temperaturen_je_stunde
    from backend.services.snapshot.reader import mqtt_zaehler_keys

    inv_result = await db.execute(select(Investition).where(Investition.anlage_id == anlage_id))
    investitionen_by_id = {str(inv.id): inv for inv in inv_result.scalars().all()}
    tag = await wp_temperaturen_je_stunde(db, anlage, investitionen_by_id, datum)
    mit_stunden = [g for g in tag.geraete if g.abdeckung_h > 0]
    strom_keys = _strom_zaehler_der_geraete(anlage, investitionen_by_id, [g.inv_id for g in mit_stunden],
                                            await mqtt_zaehler_keys(db, anlage.id)) if mit_stunden else {}
    zaehler = {k: (k, _sensor_id(anlage, k)) for keys in strom_keys.values() for k in keys}
    formen, modus = await wp_stundenformen(db, anlage, datum, zaehler) if mit_stunden else ({}, {})
    return WaermeTemperaturStundenResponse(
        raster=tag.raster,
        geraete=[_temperatur_geraet(g, investitionen_by_id.get(g.inv_id), formen, modus, strom_keys.get(g.inv_id, []))
                 for g in tag.geraete],
        ohne_kanal=[WaermeTemperaturOhneKanalResponse(
            investition_id=int(i), bezeichnung=getattr(investitionen_by_id.get(i), "bezeichnung", "") or "",
            felder=felder,
        ) for i, felder in tag.ohne_kanal.items()],
    )


@router.get(
    "/{anlage_id}/waerme-verteilung",
    response_model=VerteilungVerlaufResponse,
)
async def get_waerme_verteilung(
    anlage_id: int,
    sicht: str = Query(
        ..., description="tag | monat | jahr — die Cockpit-Sicht",
    ),
    jahr: Optional[int] = Query(None, description="Jahr (Sicht monat/jahr)"),
    monat: Optional[int] = Query(None, description="Monat 1–12 (Sicht monat)"),
    datum: Optional[date] = Query(None, description="Tag (Sicht tag)"),
    db: AsyncSession = Depends(get_db),
):
    """Verteilung des Wärme/Klima-Stroms und ihr Verlauf (WK-16c).

    **Eine Route für alle drei Cockpit-Sichten** — die Auflösung der Perioden
    folgt aus ``sicht`` (Jahr → Monate, Monat → Tage, Tag → Stunden). Drei
    Routen wären dreimal dieselbe Regel; die Rechnung selbst steht ohnehin an
    **einer** Stelle (``services/waerme_verteilung.py``).

    ⚠ **Sie lädt NEBEN der Sicht**, wie der Wärme/Klima-Verlauf daneben: Bleibt
    sie aus, fehlt genau dieser Blockteil und sonst nichts.
    """
    result = await db.execute(select(Anlage).where(Anlage.id == anlage_id))
    anlage = result.scalar_one_or_none()
    if not anlage:
        raise not_found("Anlage", anlage_id)

    if sicht not in ("tag", "monat", "jahr"):
        raise bad_request("sicht muss tag, monat oder jahr sein")
    if sicht in ("monat", "jahr") and jahr is None:
        raise bad_request("jahr ist für diese Sicht erforderlich")
    if sicht == "monat" and not (monat and 1 <= monat <= 12):
        raise bad_request("monat (1–12) ist für die Monatssicht erforderlich")
    if sicht == "tag" and datum is None:
        raise bad_request("datum ist für die Tagessicht erforderlich")

    from backend.services.waerme_verteilung import lade_verteilung_verlauf

    v = await lade_verteilung_verlauf(
        db, anlage, sicht=sicht, jahr=jahr, monat=monat, datum=datum,
    )
    return VerteilungVerlaufResponse(
        sicht=v.sicht,
        stufe=v.stufe,
        segmente=[VerteilungSegmentResponse(**vars(s)) for s in v.segmente],
        perioden=[VerteilungPeriodeResponse(**vars(p)) for p in v.perioden],
        menge_kwh=v.menge_kwh,
        aufgeteilt_kwh=v.aufgeteilt_kwh,
        kosten_gesamt_euro=v.kosten_gesamt_euro,
        verlauf_kwh=v.verlauf_kwh,
        ohne_stundenform_kwh=v.ohne_stundenform_kwh,
    )
