"""
Daten-Checker — die Prüfungen der Monatsdaten-Plausibilität (RF-13, Serie „Funktion vor Datei“).

Der Orchestrator `MonatsdatenChecks._check_monatsdaten_plausibilitaet` bleibt in `monatsdaten.py` — dort
rufen ihn die Tests, und dort liest er `date.today()` (Patch-Ziel `daten_checker.monatsdaten.date`).
Hier stehen seine Phasen, wortgleich umgezogen: der Speicher-Index über die Gerätezeilen und je Monat
eine Funktion je Prüfung, in der Reihenfolge des Orchestrators. Meldung, Schwere, Kategorie und Link
jeder Zeile sind Anwender-Verträge; die Reihenfolge der Meldungen ergibt sich aus der Aufrufreihenfolge.
"""

from typing import NamedTuple, Optional

from backend.core.berechnungen.pv_verteilung import anlagenwert_ueber_geraeten_kwh, gemessene_module_mit_null
from backend.core.field_definitions import get_speicher_netzladung_kwh
from backend.core.zahlenformat import fmt_zahl
from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten

from .kategorien import CheckErgebnis, CheckSeverity
from .ziele import ziel_monat_label


# Theoretisches PV-Maximum pro kWp und Monat (kWh) für Mitteleuropa
# Großzügig bemessen um False Positives zu vermeiden – obere Grenze
# für optimale Ausrichtung und überdurchschnittliche Einstrahlung
PV_MAX_KWH_PRO_KWP = {
    1: 55, 2: 75, 3: 110, 4: 140, 5: 170, 6: 180,
    7: 180, 8: 165, 9: 140, 10: 90, 11: 55, 12: 40,
}


#: Toleranz der Prüfung «mehr PV verwendet als erzeugt?» (Einspeisung + Speicherladung aus PV gegen die Erzeugung):
#: mindestens 5 kWh, sonst 2 % der Monatserzeugung — Zählerstände werden je Quelle gerundet, und die drei Zahlen kommen
#: aus verschiedenen Sensoren mit eigenen Messfehlern (Päckchen Z2, 9.11.2026 benannt; Handbuch Daten-Checker §4.5).
_TOLERANZ_MIN_KWH = 5.0
_TOLERANZ_ANTEIL = 0.02


#: Feld-Schlüssel der Anzeige-Namen dieser Prüfungen — für das Sprung-Ziel (`ziele.ziel_monat_label`, Etappe E2).
_FELD_KEY = {"Einspeisung": "einspeisung_kwh", "Netzbezug": "netzbezug_kwh", "PV-Erzeugung": "pv_erzeugung_kwh",
             "Batterie-Ladung": "batterie_ladung_kwh", "Batterie-Entladung": "batterie_entladung_kwh"}
#: «Batterie Ladung/Entladung» der Monatszeile zeigt das Formular nur ohne Speicher — mit Speicher springt der Knopf in
#: dessen Gerätezeile wie `_batterie_legacy_fehlt` (Wächter W-14).
_SPEICHER_FELD = {"Batterie-Ladung": "ladung_kwh", "Batterie-Entladung": "entladung_kwh"}


class PvSprung(NamedTuple):
    """Wohin der Knopf eines Befunds zur PV-Erzeugung eines Monats springt (Wächter W-14): `geraet` = Zeile dieses
    PV-Moduls, sonst `ohne_feld` = nur der Monat, sonst das Feld «PV-Erzeugung» der Monatszeile."""
    geraet: Optional[int] = None
    ohne_feld: bool = False


#: Ohne Kenntnis des Monats: das Feld der Monatszeile (das bisherige Ziel).
PV_MONATSZEILE = PvSprung()


def pv_sprung(anlagenzeile: Monatsdaten, investitionen) -> PvSprung:
    """Sprungziel «PV-Erzeugung» eines Monats, das es im Formular gibt (Wächter W-14). Ohne gespeicherten Anlagenwert
    zeigt `MonatsdatenForm.tsx` bei aktiven PV-Modulen die Summe als «PV-Erzeugung (berechnet)» ohne Eingabefeld — dann
    springt der Knopf in die Zeile des ersten aktiven PV-Moduls; mit nur einem Wechselrichter (dessen Feld der
    Monatsabschluss nicht mehr zeigt) in den Monat. Steht ein Anlagenwert, gibt es die Zeile «PV-Gesamtwert».

    Die Frage handelt VOM gespeicherten Feld (Vorhandensein, keine Menge — wie `MonatsdatenForm.tsx`
    `gespeicherterPvGesamt`); eigener Empfängername für die P7-Freistellung, wie `anlagenzeile` in N-651."""
    if anlagenzeile.pv_erzeugung_kwh is not None:
        return PV_MONATSZEILE
    jahr, monat = anlagenzeile.jahr, anlagenzeile.monat
    aktiv = [i for i in investitionen if i.ist_aktiv_im_monat(jahr, monat)]
    module = sorted(i.id for i in aktiv if i.typ == "pv-module")
    if module:
        return PvSprung(geraet=module[0])
    if any(i.typ == "wechselrichter" for i in aktiv):
        return PvSprung(ohne_feld=True)
    return PV_MONATSZEILE


#: Prüfung 0 (N-734): je Netzfeld, wofür es gebraucht wird — eine Liste für den Monat mit und ohne Zeile (N-751).
_NETZFELDER_PRUEFUNG_0 = (
    ("einspeisung_erfasst", "Einspeisung", "Eigenverbrauch und Autarkie"),
    ("netzbezug_erfasst", "Netzbezug", "Gesamtverbrauch, Autarkie und Stromkosten"),
)


def _details_mit_zeile(feld: str, folge: str) -> str:
    return (
        f"eedc braucht für jeden Monat einen erfassten Wert für {feld} — auch 0 ist ein Wert. "
        f"Für diesen Monat steht keiner in der Monatszeile (etwa nach einem Import, der nur "
        f"Wallbox- oder PV-Werte enthielt). Die Monatsansicht im Cockpit nimmt ihn dann aus der HA-Statistik, "
        f"sofern dort ein Zähler zugeordnet ist; sonst bleiben {folge} des Monats in der Monats- "
        f"und der Jahresansicht im Cockpit leer. "
        # N-736: die Fakten-Sichten nehmen den Monat aus der Bilanz (`meta.netz_erfasst`), statt mit 0 zu rechnen.
        f"Übersicht, Jahresbericht, HA-Sensoren, die Tabelle der Auswertungen und die Finanz-Aussicht "
        f"lassen den Monat bis dahin aus Eigenverbrauch, Autarkie, Ersparnis und CO₂ heraus (seine "
        f"PV-Erzeugung zählen sie weiter), der Community-Upload teilt ihn nicht; tragen die Tageswerte "
        f"des Monats das Feld, können sie es von dort nehmen. "
        # N-739 (c): zuerst der Weg, der den Messwert holt — der Monatsabschluss zeigt das Feld leer.
        f"Abhilfe: zuerst den HA-Statistik-Import für diesen Monat (ohne „Überschreiben“ genügt, "
        f"solange der Monat so gemeldet ist); sonst im Monatsabschluss den gemessenen Wert eintragen "
        f"— ein leeres Feld ist keine 0."
    )


def _details_ohne_zeile(feld: str, folge: str) -> str:
    return (
        f"eedc braucht für jeden Monat einen erfassten Wert für {feld} — auch 0 ist ein Wert. Für diesen Monat gibt "
        f"es keinen Monatsabschluss, und an keinem seiner Tage hat ein Zähler {feld} gemessen; eedc rechnet das Feld "
        f"deshalb nicht als 0: {folge} des Monats bleiben in der Monats- und der Jahresansicht im Cockpit leer („–“). "
        f"Abhilfe: Datenquelle zuordnen (der Zähler zählt ab dann) oder den Monat im "
        f"Monatsabschluss pflegen — ein leeres Feld ist keine 0."
    )


def _netzfelder_nicht_erfasst(
    kat, prefix: str, *, einspeisung_erfasst: bool, netzbezug_erfasst: bool, ohne_zeile: bool = False,
) -> list[CheckErgebnis]:
    """Prüfung 0 der Plausibilität: ERROR je Netzfeld ohne erfassten Wert (N-734, ``netzfeld_ist_erfasst``) — die EINE
    Stelle der Regel. ⭐ N-751 (16.10.2026): ``ohne_zeile`` für den Monat ohne Monatszeile (Feld-Flags der Monats-Fakten
    aus den Marken der Tagesebene, ``_netzfelder_nicht_erfasst_ohne_zeile``) — eigener Satz und Rat, eigene Meldung."""
    erfasst = {"einspeisung_erfasst": einspeisung_erfasst, "netzbezug_erfasst": netzbezug_erfasst}
    ergebnisse: list[CheckErgebnis] = []
    for flag, feld, folge in _NETZFELDER_PRUEFUNG_0:
        if erfasst[flag]:
            continue
        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.ERROR, code="md_feld_nicht_erfasst",
            meldung=f"{prefix}: {feld} nicht erfasst" + (" (Monat ohne Monatsabschluss)" if ohne_zeile else ""),
            details=_details_ohne_zeile(feld, folge) if ohne_zeile else _details_mit_zeile(feld, folge),
            ziel=ziel_monat_label(prefix, feld=_FELD_KEY[feld]),
        ))
    return ergebnisse


def _hat_echte_tage(f, monate_mit_stunden: set[tuple[int, int]]) -> bool:
    """Trägt der Monat ohne Zeile wirklich Tage? (N-751, Entscheid Master 16.10.) Ja, wenn eine seiner Tageszeilen
    Stunden hat (``stunden_verfuegbar > 0``) oder die Tagesebene ein Bilanz-Feld erfasst (Netzfeld, PV, BKW, Speicher).
    Nein für den Stub-Monat, den ein Monatsabschluss des laufenden Monats mit Zukunftstagen anlegt (Tageszeile mit
    ``stunden_verfuegbar = 0`` und leeren ``komponenten_kwh`` — gemessen 09/2026 auf mess3/skala3/skala3_kanaele)."""
    from backend.services.monats_fakten import TAGESWERT_BKW, TAGESWERT_PV, TAGESWERT_SPEICHER

    return (
        (f.jahr, f.monat) in monate_mit_stunden
        or f.meta.einspeisung_erfasst or f.meta.netzbezug_erfasst
        or bool(f.meta.tageswert_gruppen & {TAGESWERT_PV, TAGESWERT_BKW, TAGESWERT_SPEICHER})
    )


def _netzfelder_nicht_erfasst_ohne_zeile(kat, fakten, monate_mit_stunden: set[tuple[int, int]]) -> list[CheckErgebnis]:
    """Prüfung 0 für Monate OHNE Monatszeile (N-751): Monate mit Tageswerten (``TAGESWERT_ZAEHLER``) und echten Tagen
    (``_hat_echte_tage``), je Netzfeld mit Flag ``False`` (``bau._zaehler_fakten``) — über dieselbe Regel-Stelle wie mit
    Zeile (``_netzfelder_nicht_erfasst``). Monate MIT Zeile meldet Prüfung 0 im Orchestrator (keine Doppelmeldung).

    ``fakten``: die Monats-Fakten mit ``inkl_nur_tageswerte`` (eigener Aufruf im Orchestrator — die Fakten des Helfers
    ``_get_pv_erzeugung_map`` laden bewusst ohne das Flag, ``_helpers.py``)."""
    ergebnisse: list[CheckErgebnis] = []
    for f in _fakten_ohne_zeile_mit_tagen(fakten, monate_mit_stunden):
        prefix = f"{f.monat:02d}/{f.jahr}"
        ergebnisse += _netzfelder_nicht_erfasst(
            kat, prefix, einspeisung_erfasst=f.meta.einspeisung_erfasst,
            netzbezug_erfasst=f.meta.netzbezug_erfasst, ohne_zeile=True,
        )
    return ergebnisse


def _fakten_ohne_zeile_mit_tagen(fakten, monate_mit_stunden: set[tuple[int, int]]):
    """Die Monate ohne Monatszeile, die Prüfung 0 prüft (N-751): Tageswerte der Zählergruppe (``TAGESWERT_ZAEHLER``) und
    echte Tage (``_hat_echte_tage``) — für den Befund (``_netzfelder_nicht_erfasst_ohne_zeile``) und für die Frage, ob er
    einen Monat nennt (``netzfelder_nicht_erfasst_monate``)."""
    from backend.services.monats_fakten import TAGESWERT_ZAEHLER

    for f in fakten:
        if f.meta.hat_zaehlerzeile or TAGESWERT_ZAEHLER not in f.meta.tageswert_gruppen:
            continue
        if _hat_echte_tage(f, monate_mit_stunden):
            yield f


def netzfelder_nicht_erfasst_monate(
    monatsdaten: list[Monatsdaten], fakten, monate_mit_stunden: set[tuple[int, int]],
) -> frozenset[tuple[str, int, int]]:
    """Die ``(feld, jahr, monat)``, die der Befund ``md_feld_nicht_erfasst`` nennt — ohne den Befund zu bauen, für das
    Symbol «siehe Daten-Checker» am «—» eines Monats (``zaehler_ohne_monatswert.MonatsDeckung``). Dieselben Prädikate
    wie die Prüfung 0: mit Monatszeile ``netzfeld_ist_erfasst`` (wie im Orchestrator ``monatsdaten.py``), ohne Zeile die
    Feld-Flags der Monats-Fakten der Monate aus ``_fakten_ohne_zeile_mit_tagen``. ``fakten``: mit ``inkl_nur_tageswerte``."""
    from backend.services.monats_fakten import netzfeld_ist_erfasst

    out: set[tuple[str, int, int]] = set()
    for md in monatsdaten:
        out |= {(_FELD_KEY[feld], md.jahr, md.monat) for _, feld, _ in _NETZFELDER_PRUEFUNG_0
                if not netzfeld_ist_erfasst(md, _FELD_KEY[feld])}
    for f in _fakten_ohne_zeile_mit_tagen(fakten, monate_mit_stunden):
        erfasst = {"einspeisung_erfasst": f.meta.einspeisung_erfasst, "netzbezug_erfasst": f.meta.netzbezug_erfasst}
        out |= {(_FELD_KEY[feld], f.jahr, f.monat) for flag, feld, _ in _NETZFELDER_PRUEFUNG_0 if not erfasst[flag]}
    return frozenset(out)


async def monate_mit_stunden(db, anlage_id: int) -> set[tuple[int, int]]:
    """N-751: Monate mit mindestens einer Tageszeile, die Stunden trägt (``stunden_verfuegbar > 0``) — EINE Abfrage."""
    from sqlalchemy import select

    from backend.models.tages_energie_profil import TagesZusammenfassung

    tage = (await db.execute(select(TagesZusammenfassung.datum).distinct().where(
        TagesZusammenfassung.anlage_id == anlage_id, TagesZusammenfassung.stunden_verfuegbar > 0,
    ))).scalars().all()
    return {(d.year, d.month) for d in tage}


def _speicher_index(
    anlage: Anlage, monatsdaten: list[Monatsdaten],
) -> tuple[
    dict[tuple[int, int], tuple[float, float]],
    dict[tuple[int, int], float],
    dict[tuple[int, int], int],
    dict[tuple[int, int], list[tuple[str, float]]],
]:
    """Speicher je Monat aus den Gerätezeilen: Ladung/Entladung, Netzladung, aktive Monate, Ladung ohne Entladung je Gerät."""
    # Monate mit Speicher-Daten in InvestitionMonatsdaten (neuer Weg).
    # Legacy-Felder batterie_ladung/entladung_kwh in Monatsdaten sind dann NULL –
    # das ist korrekt und darf keine Warnung auslösen.
    # Werte werden auch für die Energiebilanz gebraucht (aggregiert über alle Speicher).
    speicher_imd_bat: dict[tuple[int, int], tuple[float, float]] = {}  # (jahr,monat) → (ladung, entladung)
    speicher_imd_netzladung: dict[tuple[int, int], float] = {}  # (jahr,monat) → Netzladung
    # Monate, in denen mind. ein Speicher zeitlich aktiv war (Anschaffung erfolgt,
    # noch nicht stillgelegt). Verhindert Warnungen für Monate VOR der ersten
    # Batterie-Installation (Issue #226 JanKgh: PV seit 11/2021, Speicher erst
    # ab 11/2022 — der Datenchecker monierte Batterie-Daten für 11/2021).
    # E6.D D3: je Monat der aktive Speicher mit der kleinsten Id — das Sprungziel der Legacy-Warnung (Wächter W-14).
    speicher_aktiv_monate: dict[tuple[int, int], int] = {}
    # (e') Ladung erfasst, Entladung fehlt — JE GERÄT, nicht aggregiert.
    #
    # ⭐ Die Warnung darunter („Batterie-Entladung nicht erfasst") gibt es
    # seit jeher, aber **nur auf dem Legacy-Pfad** (`md.batterie_*`, und
    # auch nur, solange für den Monat gar keine `InvestitionMonatsdaten`
    # vorliegen). Auf dem heutigen Erfassungsweg blieb ein Monat mit
    # `ladung_kwh > 0` und fehlender `entladung_kwh` **stumm** — derselbe
    # Fall, den der HA-Export seit A7 `keine-entladung` nennt.
    #
    # ⚠ Je Gerät, weil die Aggregation darunter (`speicher_imd_bat`) die
    # Lücke gerade verdeckt: zwei Speicher, einer davon vollständig, und
    # die Summe sieht heil aus. Der Anwender muss wissen, an welchem Gerät
    # das Feld fehlt — er füllt es dort.
    speicher_ohne_entladung: dict[tuple[int, int], list[tuple[str, float, int]]] = {}
    for inv in anlage.investitionen:
        if inv.typ == "speicher" and inv.aktiv:
            start = (inv.anschaffungsdatum.year, inv.anschaffungsdatum.month) if inv.anschaffungsdatum else None
            end = (inv.stilllegungsdatum.year, inv.stilllegungsdatum.month) if inv.stilllegungsdatum else None

            def _aktiv_im(key: tuple[int, int], _s=start, _e=end) -> bool:
                """Zählt dieser Monat für DIESES Gerät? (Anschaffung/Stilllegung)"""
                return not (
                    (_s is not None and key < _s) or (_e is not None and key > _e)
                )

            for md in monatsdaten:
                md_key = (md.jahr, md.monat)
                if not _aktiv_im(md_key):
                    continue
                speicher_aktiv_monate[md_key] = min(inv.id, speicher_aktiv_monate.get(md_key, inv.id))
            for imd in inv.monatsdaten:
                daten = imd.verbrauch_daten or {}
                ladung = daten.get("ladung_kwh")
                entladung = daten.get("entladung_kwh")
                imd_key = (imd.jahr, imd.monat)
                # `entladung == 0` ist ein WERT und kein Hinweis (ADR-002/P4):
                # ein Speicher, der in einem Monat nichts abgegeben hat, ist
                # erfasst. Nur `None` heißt „Feld leer".
                if (
                    entladung is None
                    and ladung is not None
                    and float(ladung) > 0
                    and _aktiv_im(imd_key)
                ):
                    speicher_ohne_entladung.setdefault(imd_key, []).append(
                        (inv.bezeichnung or f"#{inv.id}", float(ladung), inv.id)
                    )
                if ladung is not None or entladung is not None:
                    key = imd_key
                    prev = speicher_imd_bat.get(key, (0.0, 0.0))
                    speicher_imd_bat[key] = (
                        prev[0] + (ladung or 0),
                        prev[1] + (entladung or 0),
                    )
                    # Netzladung (Arbitrage) getrennt mitführen: sie kommt
                    # NICHT aus der PV und darf im Verwendungs-Stapel (N51)
                    # nicht gegen die Erzeugung gerechnet werden.
                    speicher_imd_netzladung[key] = (
                        speicher_imd_netzladung.get(key, 0.0)
                        + get_speicher_netzladung_kwh(daten)
                    )
    return speicher_imd_bat, speicher_imd_netzladung, speicher_aktiv_monate, speicher_ohne_entladung


def _batterie_legacy_fehlt(
    kat, prefix: str, md: Monatsdaten, *,
    hat_speicher: bool, speicher_aktiv_monate: dict, speicher_imd_monate: set,
) -> list[CheckErgebnis]:
    """Batterie-Felder der Monatszeile fehlen (Legacy-Pfad, nur ohne Gerätezeilen im Monat). Die Felder «Batterie Ladung/
    Entladung» der Monatszeile zeigt das Formular nur ohne Speicher (`MonatsdatenForm.tsx`, Abschnitt «Batterie
    (optional)»); mit Speicher springt der Knopf in dessen Gerätezeile (E6.D D3, Wächter W-14)."""
    ergebnisse: list[CheckErgebnis] = []
    if (
        hat_speicher
        and (md.jahr, md.monat) in speicher_aktiv_monate
        and (md.jahr, md.monat) not in speicher_imd_monate
    ):
        # Legacy-Felder nur prüfen wenn keine InvestitionMonatsdaten vorhanden
        if md.batterie_ladung_kwh is None:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="md_batterie_ladung_fehlt",
                meldung=f"{prefix}: Batterie-Ladung nicht erfasst (Speicher vorhanden)",
                details="Ohne Batterie-Daten wird der Gesamtverbrauch falsch berechnet",
                ziel=ziel_monat_label(prefix, geraet=speicher_aktiv_monate[(md.jahr, md.monat)], feld="ladung_kwh"),
            ))
        if md.batterie_entladung_kwh is None:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="md_batterie_entladung_fehlt",
                meldung=f"{prefix}: Batterie-Entladung nicht erfasst (Speicher vorhanden)",
                details="Ohne Batterie-Daten wird der Gesamtverbrauch falsch berechnet",
                ziel=ziel_monat_label(prefix, geraet=speicher_aktiv_monate[(md.jahr, md.monat)], feld="entladung_kwh"),
            ))
    return ergebnisse


def _speicher_entladung_fehlt(
    kat, prefix: str, md: Monatsdaten, *,
    speicher_ohne_entladung: dict,
) -> list[CheckErgebnis]:
    """(e') Ladung erfasst, Entladung fehlt — je Gerät (N-550)."""
    ergebnisse: list[CheckErgebnis] = []
    # (e') Derselbe Befund auf dem HEUTIGEN Erfassungsweg — je Gerät.
    #
    # ⛔ **Er steht bewusst AUSSERHALB des `not in speicher_imd_monate`-
    # Zweigs darüber.** Genau dieser Zweig ist der Grund, warum es den
    # Fall bisher nicht gab: sobald für den Monat irgendein
    # `InvestitionMonatsdaten`-Wert vorliegt, schweigt die
    # Legacy-Prüfung — und der neue Weg hatte gar keine. Ein Monat
    # bekommt deshalb entweder die Legacy-Warnung ODER diese hier, nie
    # beide: `speicher_ohne_entladung` ist nur befüllt, wo eine
    # IMD-Zeile mit Ladung existiert, und dann ist der Monat in
    # `speicher_imd_monate`.
    for geraet, ladung_kwh, inv_id in speicher_ohne_entladung.get((md.jahr, md.monat), []):
        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING, code="md_geraet_entladung_fehlt",
            meldung=(
                f"{prefix}: {geraet}: Entladung nicht erfasst "
                f"(Ladung {fmt_zahl(ladung_kwh, 1)} kWh vorhanden)"
            ),
            details=(
                "Ohne Entladung gibt es keinen gemessenen Wirkungsgrad "
                "und keine Speicher-Ersparnis"
            ),
            ziel=ziel_monat_label(prefix, geraet=inv_id, feld="entladung_kwh"),
        ))
    return ergebnisse


def _negative_werte(
    kat, prefix: str, md: Monatsdaten, *,
    pv_erzeugung: Optional[float], speicher_geraet: Optional[int] = None, pv: PvSprung = PV_MONATSZEILE,
) -> list[CheckErgebnis]:
    """Prüfung 1: negative Werte. Sprungziel W-14: «Batterie-Ladung/-Entladung» mit aktivem Speicher (`speicher_geraet`)
    in dessen Gerätezeile — das Formular zeigt die Felder der Monatszeile nur ohne Speicher, wie
    `_batterie_legacy_fehlt`; «PV-Erzeugung» nach `pv` (`pv_sprung`)."""
    ergebnisse: list[CheckErgebnis] = []
    # 1. Negative Werte
    for feld, wert in [
        ("Einspeisung", md.einspeisung_kwh),
        ("Netzbezug", md.netzbezug_kwh),
        ("PV-Erzeugung", pv_erzeugung),
        ("Batterie-Ladung", md.batterie_ladung_kwh),
        ("Batterie-Entladung", md.batterie_entladung_kwh),
    ]:
        if wert is not None and wert < 0:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="md_feld_negativ",
                meldung=f"{prefix}: {feld} ist negativ ({fmt_zahl(wert, 1)} kWh)",
                ziel=(
                    ziel_monat_label(prefix, geraet=speicher_geraet, feld=_SPEICHER_FELD[feld])
                    if feld in _SPEICHER_FELD and speicher_geraet is not None
                    else ziel_monat_label(prefix, geraet=pv.geraet, feld="pv_erzeugung_kwh")
                    if feld == "PV-Erzeugung" and pv.geraet is not None
                    else ziel_monat_label(prefix) if feld == "PV-Erzeugung" and pv.ohne_feld
                    else ziel_monat_label(prefix, feld=_FELD_KEY[feld])
                ),
            ))
    return ergebnisse


def _pv_ueber_maximum(
    kat, prefix: str, md: Monatsdaten, *,
    pv_erzeugung: Optional[float], gesamt_kwp: float, pvgis_monat_map: dict, pr: float, pr_count: int,
    pv: PvSprung = PV_MONATSZEILE,
) -> list[CheckErgebnis]:
    """Prüfung 2: PV-Erzeugung über der Obergrenze (PVGIS × Performance Ratio, sonst statisch)."""
    ergebnisse: list[CheckErgebnis] = []
    # 2. PV-Produktion > Maximum (PVGIS + Performance Ratio oder statisch)
    if pv_erzeugung is not None and gesamt_kwp > 0:
        pvgis_soll = pvgis_monat_map.get(md.monat)
        if pvgis_soll is not None:
            # Dynamische Obergrenze: PVGIS × Performance Ratio × 1.45
            # Der 1.45-Faktor deckt die natürliche Monatsvariation ab
            # (±40% um den Anlagen-Durchschnitt ist typisch)
            # Mindestens PVGIS × 1.5 (für Anlagen ohne genug Historie)
            pr_faktor = max(pr, 1.0) * 1.45 if pr_count >= 6 else 1.5
            max_kwh = pvgis_soll * max(pr_faktor, 1.5)
        else:
            # Statischer Fallback
            max_kwh = gesamt_kwp * PV_MAX_KWH_PRO_KWP.get(md.monat, 180)

        if pv_erzeugung > max_kwh:
            if pvgis_soll is not None:
                details = (
                    f"PVGIS-Prognose: {fmt_zahl(pvgis_soll, 0)} kWh, "
                    f"Obergrenze (×{fmt_zahl(max_kwh / pvgis_soll, 1)}): {fmt_zahl(max_kwh, 0)} kWh"
                )
            else:
                details = (
                    f"Statisches Maximum für {fmt_zahl(gesamt_kwp, 1)} kWp "
                    f"im Monat {md.monat}: ca. {fmt_zahl(max_kwh, 0)} kWh"
                )
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="md_pv_ungewoehnlich_hoch",
                meldung=f"{prefix}: PV-Erzeugung ungewöhnlich hoch ({fmt_zahl(pv_erzeugung, 0)} kWh)",
                details=details,
                ziel=(
                    ziel_monat_label(prefix, geraet=pv.geraet, feld="pv_erzeugung_kwh") if pv.geraet is not None
                    else ziel_monat_label(prefix) if pv.ohne_feld
                    else ziel_monat_label(prefix, feld="pv_erzeugung_kwh")
                ),
            ))
    return ergebnisse


def _beide_kernfelder_null(
    kat, prefix: str, md: Monatsdaten, *,
    einspeisung_erfasst: bool, netzbezug_erfasst: bool,
) -> list[CheckErgebnis]:
    """Prüfung 4: Einspeisung und Netzbezug beide als 0 erfasst."""
    ergebnisse: list[CheckErgebnis] = []
    # 4. Beide Kernfelder 0
    # ⚑ Der Text sagt seit 2026-08-16, was gilt, WENN MAN NICHTS TUT
    # (P-6). Vorher stand hier als vollständige Begründung
    # „Wahrscheinlich fehlende Daten" — für eine Anlage ohne
    # Netzanschluss oder einen Monat außer Betrieb ist die 0 aber
    # richtig, und der Befund war für sie durch keine Eingabe
    # abstellbar: die P-6-Falle. Dasselbe Muster wie beim
    # WP-Spezialtarif-Hinweis und bei „Tarif ohne Einspeisevergütung"
    # — der Befund bleibt stehen, sagt aber, dass er in diesem Fall
    # eine Auskunft ist und kein Mangel.
    #
    # ⚠ Bewusst KEIN Stammdaten-Schalter „Inselanlage": Er wäre die
    # richtige Bauform (Tatsachenaussage, widerlegbar über Netzbezug
    # > 0 — das N-235-Muster), zöge aber die Finanzseite nach sich
    # (eedc bewertet Eigenverbrauch als eingesparten Netzbezug; eine
    # Insel spart nichts ein) und bedient eine Gruppe, für die es
    # keinen einzigen bekannten Anwender gibt (Gernot, 16.08.).
    # Trigger für den Schalter: ein echter Melder mit Insel- oder
    # Notstromanlage, oder ein zweiter Check, der dieselbe Erklärung
    # bräuchte — ab dem zweiten Abnehmer trägt sich eine
    # Stammdaten-Angabe, für einen Textfall nicht.
    # N-734: nur für zwei ERFASSTE 0 — fehlt die Herkunft, meldet Prüfung 0 „nicht erfasst", sonst doppelt.
    if (
        einspeisung_erfasst and netzbezug_erfasst
        and md.einspeisung_kwh == 0 and md.netzbezug_kwh == 0
    ):
        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING, code="md_einspeisung_netzbezug_null",
            meldung=f"{prefix}: Einspeisung und Netzbezug sind beide 0",
            details=(
                "In den allermeisten Fällen fehlen hier schlicht die "
                "Zählerwerte — dann trag sie nach, der Link führt direkt "
                "in diesen Monat. Sind beide Werte bei dir tatsächlich 0 "
                "— weil die Anlage keinen Netzanschluss hat (Inselbetrieb) "
                "oder den ganzen Monat außer Betrieb war (Umzug, Defekt) —, "
                "dann ist 0 richtig und es ist nichts zu tun: Der Hinweis "
                "bleibt dann als Auskunft stehen und sagt, womit eedc für "
                "diesen Monat rechnet."
            ),
            ziel=ziel_monat_label(prefix, feld="einspeisung_kwh"),
        ))
    return ergebnisse


def _energiebilanz_negativ(
    kat, prefix: str, md: Monatsdaten, *,
    pv_erzeugung: Optional[float], speicher_imd_bat: dict, hat_speicher: bool,
) -> list[CheckErgebnis]:
    """Prüfung 6: die Energiebilanz des Monats ergibt einen negativen Gesamtverbrauch."""
    ergebnisse: list[CheckErgebnis] = []
    # 6. Energiebilanz: Hausverbrauch = PV - Einspeisung + Netzbezug ± Batterie
    # Nur prüfbar wenn alle Kernfelder vorhanden — die PV gehört dazu.
    # `pv_erzeugung or 0` stand hier bis 2026-07-29 und machte aus einer
    # unauflösbaren PV eine 0; bei erfasster Einspeisung ergab das einen
    # negativen Hausverbrauch und damit einen ERROR über eine Bilanz,
    # die schlicht nicht prüfbar ist.
    if (
        md.einspeisung_kwh is not None
        and md.netzbezug_kwh is not None
        and pv_erzeugung is not None
    ):
        pv = pv_erzeugung
        # Batterie: InvestitionMonatsdaten bevorzugen (neuer Weg), Legacy als Fallback
        imd_key = (md.jahr, md.monat)
        if imd_key in speicher_imd_bat:
            bat_ladung, bat_entladung = speicher_imd_bat[imd_key]
        else:
            bat_ladung = md.batterie_ladung_kwh or 0
            bat_entladung = md.batterie_entladung_kwh or 0
        hausverbrauch = pv - md.einspeisung_kwh + md.netzbezug_kwh + bat_entladung - bat_ladung

        if hausverbrauch < -0.5:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="md_negativer_gesamtverbrauch",
                meldung=f"{prefix}: Energiebilanz ergibt negativen Gesamtverbrauch ({fmt_zahl(hausverbrauch, 1)} kWh)",
                details=(
                    f"PV {fmt_zahl(pv, 0)} – Einspeisung {fmt_zahl(md.einspeisung_kwh, 0)} "
                    f"+ Netzbezug {fmt_zahl(md.netzbezug_kwh, 0)} "
                    f"+ Bat.Entladung {fmt_zahl(bat_entladung, 0)} "
                    f"– Bat.Ladung {fmt_zahl(bat_ladung, 0)} = {fmt_zahl(hausverbrauch, 1)} kWh. "
                    f"Häufige Ursachen: vertauschte Einspeisungs-/Netzbezugs-Sensoren "
                    f"im Mapping oder fehlende Batterie-Daten."
                ),
                ziel=ziel_monat_label(prefix, feld="netzbezug_kwh"),
            ))
        elif hat_speicher and (md.batterie_ladung_kwh is None or md.batterie_entladung_kwh is None):
            # Bilanz rechnerisch positiv, aber Batterie-Daten fehlen → Warnung dass Wert unzuverlässig
            pass  # bereits durch Check 0 abgedeckt
    return ergebnisse


def _anlagenwert_ueber_geraeten(kat, prefix: str, anlagenzeile: Monatsdaten, fakt) -> list[CheckErgebnis]:
    """Prüfung 7 (N-881 Teil 2): der gespeicherte Anlagenwert liegt über der Summe der eigenen Werte aller PV-Quellen.

    Nur in einem Monat mit gespeichertem Anlagenwert, in dem jede PV-Quelle einen eigenen Wert trägt (alle Module
    «gemessen», kein Balkonkraftwerk mit Anteil am Anlagenwert) — dann rechnet eedc mit der Summe der Geräte (P7), und die
    Differenz fiele ohne Satz weg. Ein Monat, den die Kanäle mit Anlagenzähler decken
    (``erzeugung.wandlungsverluste_bezug_kwh``), gehört zur Regel (b) der Kategorie Messpunkt
    (``messpunkt_zaehler_mehr_als_strings``) — kein Monat in beiden. Schwelle wie dort (``MEHR_ALS_STRINGS_PROZENT``).
    Die Frage handelt VOM gespeicherten Feld (Empfängername ``anlagenzeile`` wie ``pv_sprung``)."""
    from backend.services.daten_checker.datenquelle.messpunkt import MEHR_ALS_STRINGS_PROZENT

    if fakt is None or anlagenzeile.pv_erzeugung_kwh is None:
        return []
    erz = fakt.erzeugung
    module = erz.pv_je_modul
    bkw = fakt.bkw.erzeugung_je_investition
    if erz.wandlungsverluste_bezug_kwh is not None or erz.bkw_aus_anlagenwert_je_investition or not (module or bkw):
        return []
    null_module = gemessene_module_mit_null(module)
    if null_module is None:
        return []
    differenz = anlagenwert_ueber_geraeten_kwh(
        anlagenzeile.pv_erzeugung_kwh, erz.pv_kwh, schwelle_prozent=MEHR_ALS_STRINGS_PROZENT)
    if differenz is None:
        return []
    null_bkw = sorted(i for i, kwh in bkw.items() if kwh == 0)
    sprung = (null_module or null_bkw or sorted(module) or sorted(bkw))[0]
    return [CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.INFO, code="md_anlagenwert_ueber_geraeten",
        meldung=(f"{prefix}: Anlagenwert über der Summe der Geräte ({fmt_zahl(anlagenzeile.pv_erzeugung_kwh, 0)} "
                 f"gegen {fmt_zahl(erz.pv_kwh, 0)} kWh)"),
        details=(
            f"Im Monatsabschluss steht als PV-Gesamtwert der Anlage {fmt_zahl(anlagenzeile.pv_erzeugung_kwh, 1)} kWh, "
            f"die PV-Quellen tragen zusammen {fmt_zahl(erz.pv_kwh, 1)} kWh — {fmt_zahl(differenz, 1)} kWh weniger"
            + (f"; {len(null_module) + len(null_bkw)} Quelle(n) mit 0 kWh" if null_module or null_bkw else "")
            + ". eedc rechnet mit der Summe der Geräte: jede Quelle mit eigenem Wert behält ihn, auch eine 0. Hat eine "
            "Quelle wirklich nichts erzeugt, ist nichts zu tun. Stand ihr Zähler in Home Assistant still, ist das ein Fehler "
            "an der Quelle: den Sensor in Home Assistant prüfen und im Monat in «PV-Erzeugung» (Balkonkraftwerk: «Erzeugung») "
            "dieser Quelle den richtigen Wert eintragen."
        ),
        ziel=ziel_monat_label(prefix, geraet=sprung, feld="pv_erzeugung_kwh"),
    )]


class MonatsdatenPlausibilitaetChecks:
    """Die zwei Prüfungen, die den Checker brauchen (Tageswerte aus der DB, Ausbau-Helfer von `MonatsdatenChecks`)."""

    async def _erzeugung_gegen_verwendung(
        self, kat, prefix: str, anlage: Anlage, md: Monatsdaten, *,
        pv_erzeugung: Optional[float], speicher_imd_bat: dict, speicher_imd_netzladung: dict,
        pv: PvSprung = PV_MONATSZEILE,
    ) -> list[CheckErgebnis]:
        """Prüfungen 3 und 3b mit dem gemeinsamen, faulen Nachzug-Hinweis (eine Tageswert-Abfrage je Monat höchstens)."""
        ergebnisse: list[CheckErgebnis] = []
        # Diskriminator für 3 + 3b: stehen in den Tageswerten deutlich mehr
        # kWh als im Monatswert, wurde der Monat schlicht nie nachgezogen —
        # dann ist die sonst zuerst genannte Ursache falsch (coolxmad #353).
        # Lazy: nur berechnen, wenn eine der beiden Prüfungen anschlägt.
        nachzug: Optional[str] = None
        nachzug_geprueft = False

        async def _hole_nachzug_hinweis() -> Optional[str]:
            nonlocal nachzug, nachzug_geprueft
            if not nachzug_geprueft:
                nachzug_geprueft = True
                nachzug = self._nachzug_hinweis(
                    await self._tages_pv_summe_monat(anlage.id, md.jahr, md.monat),
                    pv_erzeugung,
                )
            return nachzug

        # 3. Einspeisung > PV-Erzeugung
        if (
            pv_erzeugung is not None
            and pv_erzeugung > 0
            and md.einspeisung_kwh is not None
            and md.einspeisung_kwh > pv_erzeugung
        ):
            details_3 = (
                "Einspeisung kann nicht höher als die Erzeugung sein. "
                "Häufigste Ursache: Einspeisungs- und Netzbezugs-Sensor "
                "sind im Sensor-Mapping vertauscht (oder das Vorzeichen "
                "eines kombinierten Netz-Sensors ist invertiert)."
            )
            vorspann = await _hole_nachzug_hinweis()
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="md_einspeisung_groesser_pv",
                meldung=f"{prefix}: Einspeisung ({fmt_zahl(md.einspeisung_kwh, 0)} kWh) > PV-Erzeugung ({fmt_zahl(pv_erzeugung, 0)} kWh)",
                details=(vorspann or "") + details_3,
                ziel=ziel_monat_label(prefix, feld="einspeisung_kwh"),
            ))

        # 3b. Verwendungs-Stapel > Erzeugung (N51, Gernot 2026-07-29)
        #
        # Prüfung 3 vergleicht nur die Einspeisung mit der Erzeugung. Was
        # in den Speicher geladen wurde, kam aber ebenfalls aus der PV —
        # AUSSER dem Arbitrage-Anteil, der aus dem Netz stammt. Übersteigt
        # `Einspeisung + (Speicherladung − Netzladung)` die Erzeugung, ist
        # eine der drei Zahlen falsch.
        #
        # **Bewusst als FRAGE und als WARNING**, nicht als Fehler: der
        # häufigste Auslöser ist eine ungepflegte Netzladung — wer nachts
        # billig lädt und das nicht erfasst, bekommt hier einen ehrlichen
        # Hinweis statt einer Anschuldigung. Rein diagnostisch: die Meldung
        # ändert keine Berechnung und keine Anzeige.
        #
        # Nur wenn PV-Ladung > 0, sonst wäre es eine zweite (und schwächere)
        # Meldung über denselben Sachverhalt wie Prüfung 3.
        bat_ladung_monat, _ = speicher_imd_bat.get((md.jahr, md.monat), (0.0, 0.0))
        pv_ladung_speicher = max(
            0.0,
            bat_ladung_monat - speicher_imd_netzladung.get((md.jahr, md.monat), 0.0),
        )
        if (
            pv_erzeugung is not None
            and pv_erzeugung > 0
            and md.einspeisung_kwh is not None
            and pv_ladung_speicher > 0
        ):
            stapel = md.einspeisung_kwh + pv_ladung_speicher
            # Toleranz: Zählerstände werden je Quelle gerundet, und die drei
            # Zahlen kommen aus verschiedenen Sensoren mit eigenen Messfehlern.
            toleranz = max(_TOLERANZ_MIN_KWH, pv_erzeugung * _TOLERANZ_ANTEIL)
            if stapel > pv_erzeugung + toleranz:
                vorspann = await _hole_nachzug_hinweis()
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.WARNING, code="md_mehr_pv_verwendet_als_erzeugt",
                    meldung=(
                        f"{prefix}: mehr PV verwendet als erzeugt? "
                        f"Einspeisung ({fmt_zahl(md.einspeisung_kwh, 0)}) + Speicherladung aus PV "
                        f"({fmt_zahl(pv_ladung_speicher, 0)}) = {fmt_zahl(stapel, 0)} kWh, "
                        f"erzeugt wurden {fmt_zahl(pv_erzeugung, 0)} kWh"
                    ),
                    details=(vorspann or "") + (
                        "Beides kommt aus derselben Erzeugung — zusammen kann es "
                        "nicht mehr sein als die PV geliefert hat. Drei häufige "
                        "Ursachen, in dieser Reihenfolge: (1) Der Speicher wird "
                        "auch aus dem Netz geladen (Arbitrage/Notladung), aber das "
                        "Feld „Ladung aus Netz“ ist nicht gepflegt — dann ist nur "
                        "die Zuordnung unvollständig, nicht die Energie. "
                        "(2) Die Erzeugung ist zu niedrig erfasst, etwa weil ein "
                        "String-Sensor im Monat ausgesetzt hat. (3) Einspeisung "
                        "und Netzbezug sind vertauscht (dann meldet die Prüfung "
                        "darüber meist zusätzlich). Rein diagnostisch — es wird "
                        "nichts automatisch korrigiert."
                    ),
                    ziel=(
                        ziel_monat_label(prefix, geraet=pv.geraet, feld="pv_erzeugung_kwh") if pv.geraet is not None
                        else ziel_monat_label(prefix) if pv.ohne_feld
                        else ziel_monat_label(prefix, feld="pv_erzeugung_kwh")
                    ),
                ))
        return ergebnisse

    def _vorjahressprung(
        self, kat, prefix: str, anlage: Anlage, md: Monatsdaten, *,
        md_map: dict,
    ) -> list[CheckErgebnis]:
        """Prüfung 5: Einspeisung bzw. Netzbezug über dem Dreifachen des Vorjahresmonats."""
        ergebnisse: list[CheckErgebnis] = []
        # 5. Extreme Sprünge zum Vorjahr
        # #240 NongJoWo: Wenn der Vorjahresmonat der Inbetriebnahme-Monat
        # der Anlage (oder davor) ist, sind die Werte nur Bruchteil-
        # Erfassung — keine valide Vergleichsbasis. Beispiel: Anlage seit
        # Ende März 2022 → März 2022 = ein paar Tage, der März-2023-
        # Vergleich (3× höher) ist deshalb keine Anomalie.
        vorjahr = md_map.get((md.jahr - 1, md.monat))
        inst = anlage.installationsdatum
        if (
            vorjahr
            and not (inst and (vorjahr.jahr, vorjahr.monat) <= (inst.year, inst.month))
        ):
            # #362 kingcap1: Eine in Stufen ausgebaute Anlage erzeugt den
            # Sprung selbst — 2024 hingen mehr Module am Netz als 2023.
            # Für die Einspeisung setzt die Prüfung dann aus (Begründung
            # in `_erzeugung_ausgebaut`). Der Netzbezug hat sein eigenes
            # Gegenstück: er sinkt mit mehr PV — der Erzeuger-Zubau wäre
            # dort die falsche Erklärung —, aber er wächst mit neuen
            # Verbrauchern (WP, E-Auto, Wallbox). Jede Seite bekommt also
            # die Ausnahme, die zu ihrer Ursache gehört.
            ausgebaut = self._erzeugung_ausgebaut(anlage, vorjahr, md)
            verbraucher_zugebaut = self._verbrauch_ausgebaut(anlage, vorjahr, md)
            for feld, wert, vj_wert in [
                ("Einspeisung", md.einspeisung_kwh, vorjahr.einspeisung_kwh),
                ("Netzbezug", md.netzbezug_kwh, vorjahr.netzbezug_kwh),
            ]:
                if feld == "Einspeisung" and ausgebaut:
                    continue
                if feld == "Netzbezug" and verbraucher_zugebaut:
                    continue
                if vj_wert and vj_wert > 50 and wert is not None and wert > 3 * vj_wert:
                    ergebnisse.append(CheckErgebnis(
                        kategorie=kat, schwere=CheckSeverity.WARNING, code="md_feld_dreifach_vorjahr",
                        meldung=f"{prefix}: {feld} > 3× Vorjahr ({fmt_zahl(wert, 0)} vs. {fmt_zahl(vj_wert, 0)} kWh)",
                        details="Deutliche Abweichung zum Vorjahresmonat",
                        ziel=ziel_monat_label(prefix, feld=_FELD_KEY[feld]),
                    ))
        return ergebnisse
