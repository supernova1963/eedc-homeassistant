"""Daten-Checker — ein zugeordneter Zähler hat für abgeschlossene Monate keine Menge (``zaehler_ohne_monatswert``).

**Warum es das gibt.** Ein abgeschlossener Monat, für den ein zugeordneter Zähler keine Menge führt, zeigt «—» (Harte
Regel «Zähler und HA-Parität» Nr. 2 b, Fall HP-1). Nennt der Daten-Checker den Monat, steht am «—» das Symbol «siehe
Daten-Checker»; sonst steht dort nichts — kein Satz (Entscheid Gernot 18.12.2026). Dieser Befund nennt die Monate mit
dem Lösungsweg an der Quelle (Nr. 6); eedc schätzt und verteilt nichts.

**Die Regel.** Je Feld von Cockpit → Monat mit Zähler-Grund (PV-Erzeugung, Einspeisung, Netzbezug —
``aktueller_monat.quellen_leser._GRUND_FELDER``) mit heute zugeordnetem Zähler (``zugeordnete_grundzaehler``, dieselbe
Regel wie die Sicht) jeder abgeschlossene Monat, für den Cockpit → Monat keinen Wert zeigt: weder die Quelle noch ein
gespeicherter Monatsabschluss trägt die Menge (der Monatsabschluss geht vor, Nr. 7 — ein Monat mit Abschluss für das
Feld ist kein Fall). Gezählt ab dem Monat der ersten Zeile eines Zählers des Felds (``kanal_statistik``, wie
``zaehler_ohne_tageswerte`` ab der ersten Zeile; der Monat der ersten Zeile zählt mit — er führt einen Wert des Zählers,
und er kann eine Menge tragen). Monate vor der ersten Zeile, der laufende Monat und ein Monat mit Wert, auch mit 0, sind
kein Fall. Ob die Sicht einen Wert zeigt, fragt der Befund die Sicht selbst (``_quellen_des_monats`` der Route, nur für
die Monate ohne gespeicherten Wert, samt ``aggregiere_typen``) — so nennt er genau die Monate, die dort «—» zeigen.

**Abgrenzung zu ``md_feld_nicht_erfasst``** (``monatsdaten_plausibilitaet.py``): ein Fall, ein Befund. Nennt der
bestehende Befund einen Monat für Einspeisung oder Netzbezug (eine gespeicherte Monatszeile ohne das Feld, oder ein Monat
ohne Zeile, dessen Tage das Feld nicht erfassen), nennt ihn dieser nicht, und das Symbol zeigt auf den bestehenden.

**Unabhängig von der laufenden Quelle.** Anders als die Schwester prüft der Befund auch, wenn Home Assistant gerade
nicht erreichbar ist oder MQTT nicht verbunden: ein vergangener Monat zeigt in Cockpit → Monat, was die Sicht in diesem
Moment für ihn bildet, und der Befund nennt genau diese Lage — das Symbol am «—» braucht einen Befund, der den Monat
nennt, gleich ob die Quelle läuft.

**Eine Regel, ein Ort.** :meth:`MonatsDeckung.verweis` entscheidet, ob ein Befund den Monat eines Felds nennt und welches
Symbol am «—» steht — Cockpit → Monat (``aktueller_monat``), über dessen Monate Cockpit → Jahr (``jahres_aggregat``)
und dieser Befund fragen dieselbe Funktion. Die Antwort trägt Code, Schwere und die eine Zeile; der Client bildet nichts.
Am «—» der PV-Erzeugung zeigt das Symbol, wo dieser Befund den Monat nicht nennt, auf ``pv_erzeugung_fehlt_monate``, wenn
der ihn nennt — Monate aus derselben Funktion wie dessen Prüfung (``energieprofil.pv_monats_lage``, 22.12.2026).

Schwesterdateien: ``zaehler_luecke.py`` (Tage ohne Zeile), ``verweis.py`` (Symbol an den Tageswerten).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Mapping, Optional

from sqlalchemy import func, select

from backend.core.zahlenformat import fmt_zahl
from backend.models.anlage import Anlage

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import ziel_datenquelle_schluessel

CODE = "zaehler_ohne_monatswert"
#: Code und Schwere des bestehenden Befunds, auf den das Symbol eines Netzfelds zeigt, das er nennt.
CODE_NICHT_ERFASST = "md_feld_nicht_erfasst"
SCHWERE_NICHT_ERFASST = CheckSeverity.ERROR
#: Code und Schwere des bestehenden Befunds, auf den das Symbol der PV-Erzeugung zeigt, wenn er den Monat nennt (keine
#: PV-Quelle im Monat: weder Werte je Modul noch ein Gesamtwert — ``energieprofil.pv_monats_lage``).
CODE_PV_FEHLT = "pv_erzeugung_fehlt_monate"
SCHWERE_PV_FEHLT = CheckSeverity.ERROR
#: Das Feld der PV-Erzeugung in Cockpit → Monat.
FELD_PV = "pv_erzeugung_kwh"
#: Schwere des Befunds — wie die Schwester; auch die Farbe des Symbols «siehe Daten-Checker» am Wert.
SCHWERE = CheckSeverity.INFO

#: Anzeige-Name je Feld (wie die Kacheln von Cockpit → Monat).
FELD_NAME: Mapping[str, str] = {"pv_erzeugung_kwh": "PV-Erzeugung", "einspeisung_kwh": "Einspeisung",
                                "netzbezug_kwh": "Netzbezug"}

SATZ_EIN = "{feld}: {monate} ohne Monatswert ({zeitraum})"
SATZ_MEHR = "{n} Größen haben Monate ohne Monatswert"
SATZ_EINLEITUNG = ("Für diese abgeschlossenen Monate zeigt die Monatsansicht im Cockpit beim zugeordneten Zähler keinen Wert («—»): "
                   "die Quelle führt für den Monat keine Menge, und es gibt keinen Monatsabschluss mit dem Feld. Gezählt "
                   "wird ab dem Monat des ersten Werts des Zählers; der laufende Monat zählt erst, wenn er vorbei ist. "
                   "Ein Monat mit einer Menge von 0 kWh hat einen Wert und steht hier nicht.")
SATZ_ZEILE = "«{feld}» ({zaehler}): {zeitraum}, {monate} ohne Wert."
SATZ_REGEL = ("eedc zeigt wie Home Assistant für diese Monate keinen Wert, und die Summen des Jahres zählen nur die "
              "Monate mit Wert (als unvollständig beschriftet). eedc schätzt nichts und verteilt keine Menge. Eine "
              "gespeicherte Monatszeile ohne Einspeisung oder Netzbezug nennt der Hinweis «… nicht erfasst».")
SATZ_WEG = ("Zu tun ist etwas an der Quelle: prüfen, ob der Sensor in Home Assistant (bzw. das MQTT-Topic) für diese "
            "Monate Werte geführt hat. Fehlt die Menge in Home Assistant, kann der Monatsabschluss des Monats sie "
            "tragen.")
#: Die eine Zeile am Symbol «siehe Daten-Checker» neben dem «—» eines Monats, den dieser Befund nennt.
ZEILE_VERWEIS = "Der Zähler hat für diesen Monat keinen Monatswert — siehe Daten-Checker."
#: Dieselbe Zeile, wenn ``md_feld_nicht_erfasst`` den Monat nennt.
ZEILE_NICHT_ERFASST = "Die Monatszeile führt dieses Feld nicht — siehe Daten-Checker."
#: Dieselbe Zeile an der PV-Erzeugung, wenn ``pv_erzeugung_fehlt_monate`` den Monat nennt.
ZEILE_PV_FEHLT = "Für diesen Monat gibt es keine PV-Quelle — siehe Daten-Checker."

Monat = tuple[int, int]


def _verweis(code: str, schwere: CheckSeverity, zeile: str):
    # Lazy-Import wie ``verweis.py``: das Schema liegt bei der Route (Zyklus routes ↔ Service).
    from backend.api.routes.energie_profil._shared import BefundVerweisResponse

    return BefundVerweisResponse(code=code, schwere=schwere.value, zeile=zeile)


@dataclass(frozen=True)
class MonatsDeckung:
    """Was der Befund und das Symbol je Feld und Monat wissen müssen (einmal geladen, danach ohne Datenbank).

    ``zaehler``: Feld → Kanal-Schlüssel der heute zugeordneten Zähler · ``erster``: Feld → Monat der ersten Zeile eines
    seiner Zähler (fehlt: noch keine Zeile) · ``nicht_erfasst``: ``(feld, jahr, monat)``, die ``md_feld_nicht_erfasst``
    nennt · ``pv_fehlt``: die Monate, die ``pv_erzeugung_fehlt_monate`` nennt · ``laufend``: der laufende Monat."""

    laufend: Monat
    zaehler: Mapping[str, frozenset[str]] = field(default_factory=dict)
    erster: Mapping[str, Monat] = field(default_factory=dict)
    nicht_erfasst: frozenset[tuple[str, int, int]] = frozenset()
    pv_fehlt: frozenset[Monat] = frozenset()

    def faellt(self, feld: str, jahr: int, monat: int) -> bool:
        """Liegt der Monat für dieses Feld im Bereich des Befunds (Regel im Kopf) — ohne die Frage nach dem Wert?"""
        erster = self.erster.get(feld)
        return (feld in self.zaehler and erster is not None and erster <= (jahr, monat) < self.laufend
                and (feld, jahr, monat) not in self.nicht_erfasst)

    def verweis(self, feld: str, jahr: int, monat: int):
        """Das Symbol am «—» dieses Felds in diesem Monat (nur zu fragen, wenn die Sicht keinen Wert zeigt): auf
        ``md_feld_nicht_erfasst``, wenn der den Monat nennt, sonst auf diesen Befund, wenn der Monat in seinem Bereich
        liegt, sonst an der PV-Erzeugung auf ``pv_erzeugung_fehlt_monate``, wenn der den Monat nennt, sonst keins. Die
        eine Entscheidung für Befund, Cockpit → Monat und Cockpit → Jahr."""
        if (jahr, monat) >= self.laufend:
            return None
        if (feld, jahr, monat) in self.nicht_erfasst:
            return _verweis(CODE_NICHT_ERFASST, SCHWERE_NICHT_ERFASST, ZEILE_NICHT_ERFASST)
        if self.faellt(feld, jahr, monat):
            return _verweis(CODE, SCHWERE, ZEILE_VERWEIS)
        if feld == FELD_PV and (jahr, monat) in self.pv_fehlt:
            return _verweis(CODE_PV_FEHLT, SCHWERE_PV_FEHLT, ZEILE_PV_FEHLT)
        return None

    def vor_erstem_wert(self, feld: str, jahr: int, monat: int) -> bool:
        """Liegt der Monat vor dem ersten Wert des zugeordneten Zählers (oder hat der noch keine Zeile)? Dann ist ein «—»
        kein Fall und steht ohne Symbol und ohne Satz."""
        erster = self.erster.get(feld)
        return feld in self.zaehler and (erster is None or (jahr, monat) < erster)


#: Cockpit → Jahr: die Beschriftung der Summen, wenn ein Befund einen Monat des Jahres nennt (Regel Nr. 6).
BESCHRIFTUNG_JAHR = "Summe unvollständig"
#: Die eine Zeile je Befund am Symbol des Jahres: die Felder mit ihren Monaten.
ZEILE_JAHR: Mapping[str, str] = {CODE: "Ohne Monatswert: {teile}", CODE_NICHT_ERFASST: "Nicht erfasst: {teile}",
                                  CODE_PV_FEHLT: "Keine PV-Quelle: {teile}"}
_RANG = {CheckSeverity.ERROR.value: 0, CheckSeverity.WARNING.value: 1, CheckSeverity.INFO.value: 2}


def jahres_datenlage(deckung: Optional[MonatsDeckung], jahr: int, verweise_je_monat: Mapping[int, Mapping[str, Mapping]],
                     ohne_wert: list[int], monat_kurz: Mapping[int, str]):
    """Cockpit → Jahr (HP-1): das Symbol am Vergleich und was vom Satz «… ohne Wert» bleibt — aus den Symbolen der
    Monatsantworten (``datenlage_verweise``, entschieden von :meth:`MonatsDeckung.verweis`), nichts Neues.

    Liefert ``(verweise, ungedeckt)``: je Befund ein Verweis mit einer Zeile (Felder und Monate), schwerster zuerst ·
    die abgeschlossenen Monate ganz ohne Wert (``ohne_wert``), in denen **kein** Feld ein Symbol trägt und mindestens ein
    Feld weder ein Symbol hat noch vor dem ersten Wert seines Zählers liegt — nur für sie bleibt der Satz. Trägt ein Feld
    des Monats ein Symbol, sagen Symbol und «Summe unvollständig» es schon (Symbol statt Satz, CLAUDE.md «Design»); ein
    Monat ohne Symbol mit einem Feld ohne Zähler behält ihn — nichts fällt still aus der Summe (Harte Regel Nr. 6)."""
    je_code: dict[str, dict[str, list[int]]] = {}
    schwere: dict[str, str] = {}
    for monat in sorted(verweise_je_monat):
        for feld, v in verweise_je_monat[monat].items():
            je_code.setdefault(v["code"], {}).setdefault(feld, []).append(monat)
            schwere[v["code"]] = v["schwere"]
    verweise = [
        _verweis(code, CheckSeverity(schwere[code]), ZEILE_JAHR[code].format(teile=", ".join(
            f"{FELD_NAME[f]} ({', '.join(monat_kurz[m] for m in je_code[code][f])})"
            for f in FELD_NAME if f in je_code[code])))
        for code in sorted(je_code, key=lambda c: (_RANG[schwere[c]], c))
    ]
    ungedeckt = [m for m in ohne_wert if not verweise_je_monat[m] and any(
        not (deckung is not None and deckung.vor_erstem_wert(f, jahr, m)) for f in FELD_NAME)]
    return verweise, ungedeckt


def uhr() -> datetime:
    """Die Uhr des Befunds (Ortszeit; in Tests gestellt)."""
    return datetime.now()


async def _erster_monat(db, anlage_id: int, zaehler: Mapping[str, frozenset[str]]) -> dict[str, Monat]:
    """Je Feld der Monat (Ortszeit) der frühesten ``kanal_statistik``-Zeile über die Kanäle seiner Zähler — eine Abfrage."""
    from backend.models.kanal import Kanal, KanalStatistik

    schluessel = {k for keys in zaehler.values() for k in keys}
    if not schluessel:
        return {}
    erste = dict((await db.execute(
        select(Kanal.key, func.min(KanalStatistik.start_ts))
        .join(KanalStatistik, KanalStatistik.kanal_id == Kanal.id)
        .where(Kanal.anlage_id == anlage_id, Kanal.key.in_(schluessel))
        .group_by(Kanal.key)
    )).all())
    out: dict[str, Monat] = {}
    for feld, keys in zaehler.items():
        ts = [erste[k] for k in keys if erste.get(k) is not None]
        if ts:
            tag = date.fromtimestamp(min(ts))
            out[feld] = (tag.year, tag.month)
    return out


async def nicht_erfasst_monate(db, anlage_id: int, von: Optional[Monat], bis: Optional[Monat]):
    """Die ``(feld, jahr, monat)`` von ``von``…``bis`` (ohne Angabe: alle), die ``md_feld_nicht_erfasst`` nennt —
    dieselben Prädikate wie seine Prüfung (``monatsdaten_plausibilitaet.netzfelder_nicht_erfasst_monate``)."""
    from backend.models.monatsdaten import Monatsdaten
    from backend.services.monats_fakten import lade_monats_fakten

    from .monatsdaten_plausibilitaet import monate_mit_stunden, netzfelder_nicht_erfasst_monate

    abfrage = select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id)
    if von is not None:
        abfrage = abfrage.where(Monatsdaten.jahr * 12 + Monatsdaten.monat >= von[0] * 12 + von[1])
    if bis is not None:
        abfrage = abfrage.where(Monatsdaten.jahr * 12 + Monatsdaten.monat <= bis[0] * 12 + bis[1])
    zeilen = list((await db.execute(abfrage)).scalars().all())
    fakten = await lade_monats_fakten(db, anlage_id, von=von, bis=bis, inkl_nur_tageswerte=True)
    return netzfelder_nicht_erfasst_monate(zeilen, fakten, await monate_mit_stunden(db, anlage_id))


async def lade_monats_deckung(
    db, anlage: Anlage, *, laufend: Monat, von: Optional[Monat] = None, bis: Optional[Monat] = None,
    mit_nicht_erfasst: bool = True,
) -> MonatsDeckung:
    """Die Deckung einer Anlage für die Monate ``von``…``bis`` (ohne Angabe: alle) — die Zuordnung, die erste Zeile je
    Feld, die Monate, die ``md_feld_nicht_erfasst`` nennt, und die, die ``pv_erzeugung_fehlt_monate`` nennt
    (``mit_nicht_erfasst=False``: ohne beide, für die Vorauswahl des Befunds, der die ersten danach für die verbliebenen
    Monate lädt und die zweiten nicht braucht)."""
    from backend.api.routes.aktueller_monat.quellen_leser import zugeordnete_grundzaehler

    # Auch ohne zugeordneten Zähler: die Monate von ``md_feld_nicht_erfasst`` tragen ihr Symbol (eine Regel, ein Ort).
    zaehler = await zugeordnete_grundzaehler(db, anlage) or {}
    return MonatsDeckung(
        laufend=laufend, zaehler=zaehler, erster=await _erster_monat(db, anlage.id, zaehler) if zaehler else {},
        nicht_erfasst=await nicht_erfasst_monate(db, anlage.id, von, bis) if mit_nicht_erfasst else frozenset(),
        pv_fehlt=await pv_fehlt_monate(db, anlage.id) if mit_nicht_erfasst else frozenset(),
    )


async def pv_fehlt_monate(db, anlage_id: int) -> frozenset[Monat]:
    """Die Monate, die ``pv_erzeugung_fehlt_monate`` nennt — dieselbe Funktion wie der Befund
    (``energieprofil.pv_monats_lage``) mit denselben Eingängen wie der Checker-Lauf (alle Investitionen der Anlage mit
    ihren Monatswerten, die Monatszeilen der Anlage, heute)."""
    from sqlalchemy.orm import selectinload

    from backend.models.investition import Investition
    from backend.models.monatsdaten import Monatsdaten

    from .energieprofil import pv_monats_lage

    investitionen = (await db.execute(
        select(Investition).where(Investition.anlage_id == anlage_id).options(selectinload(Investition.monatsdaten))
    )).scalars().all()
    monatsdaten = (await db.execute(
        select(Monatsdaten).where(Monatsdaten.anlage_id == anlage_id).order_by(Monatsdaten.jahr, Monatsdaten.monat)
    )).scalars().all()
    lage = pv_monats_lage(investitionen, list(monatsdaten), date.today())
    if lage is None:
        return frozenset()
    return frozenset((int(label[3:]), int(label[:2])) for label in lage[0])


async def verweise_des_monats(db, anlage: Anlage, kontext, jahr: int, monat: int, leer: list[str], jetzt: datetime):
    """Das Symbol je Feld ohne Wert (``leer``) in Cockpit → Monat — :meth:`MonatsDeckung.verweis`, mit der Deckung des
    Jahres am Kontext der Route (``MonatsKontext.deckung`` je Jahr; die Jahresroute lädt sie so einmal für zwölf Monate). Im
    laufenden Monat und ohne leeres Feld keine Abfrage. Liefert ``(verweise, zugeordnet)`` — ``zugeordnet``: die Felder
    mit heute zugeordnetem Zähler (dieselbe Regel wie ``zugeordnete_grundfelder``) für den Grund-Satz der Route."""
    from backend.api.routes.aktueller_monat.quellen_leser import zugeordnete_grundfelder

    if not leer:
        return {}, frozenset()
    if (jahr, monat) >= (jetzt.year, jetzt.month):
        return {}, await zugeordnete_grundfelder(db, anlage)
    if jahr not in kontext.deckung:
        kontext.deckung[jahr] = await lade_monats_deckung(db, anlage, laufend=(jetzt.year, jetzt.month), von=(jahr, 1),
                                                          bis=(jahr, 12))
    deckung: MonatsDeckung = kontext.deckung[jahr]
    verweise = {f: v for f in leer if (v := deckung.verweis(f, jahr, monat)) is not None}
    return verweise, frozenset(deckung.zaehler)


def _monate_bis(erster: Monat, laufend: Monat) -> list[Monat]:
    jm, out = erster, []
    while jm < laufend:
        out.append(jm)
        jm = _naechster(jm)
    return out


def _kandidaten(deckung: MonatsDeckung) -> dict[Monat, list[str]]:
    out: dict[Monat, list[str]] = {}
    for feld in deckung.zaehler:
        erster = deckung.erster.get(feld)
        for jm in _monate_bis(erster, deckung.laufend) if erster is not None else ():
            if deckung.faellt(feld, *jm):
                out.setdefault(jm, []).append(feld)
    return out


async def monate_ohne_wert(db, anlage: Anlage, deckung: MonatsDeckung) -> dict[str, list[Monat]]:
    """Je Feld die Monate des Befunds: im Bereich (``MonatsDeckung.faellt``), ohne Wert in Cockpit → Monat und mit
    ``MonatsDeckung.verweis`` auf diesen Befund. ``deckung`` ohne die Monate von ``md_feld_nicht_erfasst``
    (``mit_nicht_erfasst=False``) — die lädt diese Funktion erst für die Monate, die ohne Wert bleiben.

    Ein Monat mit gespeichertem Wert des Felds zeigt ihn (gespeichert geht vor, ``merge_datenquellen``; eine Abfrage der
    Monats-Fakten über den ganzen Bereich) — nur die übrigen fragen die Quellen der Sicht (``_quellen_des_monats``, ein
    Kontext je Jahr wie die Jahresroute)."""
    from dataclasses import replace

    from backend.api.routes.aktueller_monat import _quellen_des_monats
    from backend.api.routes.aktueller_monat.aggregation import aggregiere_typen
    from backend.api.routes.aktueller_monat.kontext import lade_monats_kontext
    from backend.api.routes.aktueller_monat.quellen_leser import _collect_saved_data
    from backend.services.monats_fakten import lade_monats_fakten

    kandidaten = _kandidaten(deckung)
    if not kandidaten:
        return {}
    fakten = {f.schluessel: f for f in await lade_monats_fakten(db, anlage.id, von=min(kandidaten), bis=max(kandidaten))}
    investitionen = [i for i in anlage.investitionen if i.aktiv]
    kontexte: dict[int, object] = {}
    leer: dict[Monat, list[str]] = {}
    for (jahr, monat), felder in sorted(kandidaten.items()):
        offen = [f for f in felder if f not in _collect_saved_data(fakten.get((jahr, monat)), null_ist_wert=True)]
        if not offen:
            continue
        if jahr not in kontexte:
            kontexte[jahr] = await lade_monats_kontext(db, anlage, jahr)
        quellen = await _quellen_des_monats(db, anlage, anlage.id, investitionen, jahr, monat, False, kontexte[jahr])
        # Wie die Route: die Gerätefelder gehen in ihre Zielfelder (PV der Module ⇒ PV-Erzeugung), dann gilt ``get_val``.
        aggregiere_typen(investitionen=investitionen, jahr=jahr, monat=monat, resolved=quellen["resolved"],
                         teilzeitraum=quellen["teilzeitraum"])
        if offen := [f for f in offen if not quellen["resolved"].get(f)]:
            leer[(jahr, monat)] = offen
    if not leer:
        return {}
    deckung = replace(deckung, nicht_erfasst=await nicht_erfasst_monate(db, anlage.id, min(leer), max(leer)))
    out: dict[str, list[Monat]] = {}
    for (jahr, monat), felder in sorted(leer.items()):
        for feld in felder:
            v = deckung.verweis(feld, jahr, monat)
            if v is not None and v.code == CODE:
                out.setdefault(feld, []).append((jahr, monat))
    return out


def _mm(jm: Monat) -> str:
    return f"{jm[1]:02d}/{jm[0]}"


def zeitraeume(monate: list[Monat]) -> str:
    """Die Monate als Zeiträume: «07/2026 bis 11/2026, 01/2027» (aufeinanderfolgende Monate zusammengefasst)."""
    teile: list[list[Monat]] = []
    for jm in sorted(monate):
        if teile and _naechster(teile[-1][-1]) == jm:
            teile[-1].append(jm)
        else:
            teile.append([jm])
    return ", ".join(_mm(t[0]) if len(t) == 1 else f"{_mm(t[0])} bis {_mm(t[-1])}" for t in teile)


def _naechster(jm: Monat) -> Monat:
    return (jm[0] + 1, 1) if jm[1] == 12 else (jm[0], jm[1] + 1)


def _monate_nom(n: int) -> str:
    return f"{fmt_zahl(n)} Monat" if n == 1 else f"{fmt_zahl(n)} Monate"


def _befund(namen: Mapping[str, str], deckung: MonatsDeckung, je_feld: Mapping[str, list[Monat]]) -> CheckErgebnis:
    """Die eine Erzeuger-Stelle des Codes (W-1); Sprung «Zur Zuordnung» an den Zähler des Felds mit den meisten Monaten
    ohne Wert (W-2: Ziel-Bauer)."""
    felder = [f for f in FELD_NAME if je_feld.get(f)]
    ziel = max(felder, key=lambda f: (len(je_feld[f]), max(je_feld[f]), f))
    if len(felder) == 1:
        meldung = SATZ_EIN.format(feld=FELD_NAME[ziel], monate=_monate_nom(len(je_feld[ziel])),
                                  zeitraum=zeitraeume(je_feld[ziel]))
    else:
        meldung = SATZ_MEHR.format(n=fmt_zahl(len(felder)))
    zeilen = [SATZ_ZEILE.format(feld=FELD_NAME[f], zaehler=", ".join(f"«{namen[k]}»" for k in sorted(deckung.zaehler[f])),
                                zeitraum=zeitraeume(je_feld[f]), monate=_monate_nom(len(je_feld[f]))) for f in felder]
    schluessel = sorted(deckung.zaehler[ziel])[0]
    teile = schluessel.split(":")
    return CheckErgebnis(
        kategorie=CheckKategorie.ENERGIEPROFIL_ABDECKUNG.value,
        schwere=SCHWERE,
        meldung=meldung,
        details=" ".join([SATZ_EINLEITUNG, *zeilen, SATZ_REGEL, SATZ_WEG]),
        investition_id=int(teile[1]) if len(teile) == 3 and teile[0] == "inv" and teile[1].isdigit() else None,
        code="zaehler_ohne_monatswert",
        ziel=ziel_datenquelle_schluessel(schluessel),
        werte={"felder": [{"feld": f, "zaehler": sorted(deckung.zaehler[f]), "monate": len(je_feld[f]),
                           "liste": [f"{j:04d}-{m:02d}" for j, m in sorted(je_feld[f])]} for f in felder]},
    )


class ZaehlerOhneMonatswertChecks:
    """Ein Befund je Anlage mit Feldern, deren zugeordneter Zähler für abgeschlossene Monate keine Menge hat (Regel im
    Kopf)."""

    async def _check_zaehler_ohne_monatswert(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.models.investition import Investition
        from backend.services.daten_checker.datenquelle.geloescht import feld_name

        jetzt = uhr()
        deckung = await lade_monats_deckung(self.db, anlage, laufend=(jetzt.year, jetzt.month), mit_nicht_erfasst=False)
        je_feld = await monate_ohne_wert(self.db, anlage, deckung) if deckung.zaehler else {}
        if not je_feld:
            return []
        invs = {str(i.id): i for i in (await self.db.execute(
            select(Investition).where(Investition.anlage_id == anlage.id))).scalars().all()}
        namen = {k: feld_name(invs, k) for f in je_feld for k in deckung.zaehler[f]}
        return [_befund(namen, deckung, je_feld)]


__all__ = ["BESCHRIFTUNG_JAHR", "CODE", "SCHWERE", "ZEILE_VERWEIS", "MonatsDeckung", "ZaehlerOhneMonatswertChecks",
           "jahres_datenlage", "lade_monats_deckung", "monate_ohne_wert", "verweise_des_monats", "zeitraeume"]
