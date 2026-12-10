"""HA-Export — Fenster und Steuerung je Gerät: Warmwasserbetrieb, Warmwasser-, Heiz- und Kühlfenster einer Wärmepumpe
(E2/P4/P7/P8) und Monatsverbrauch und Fenster eines sonstigen Verbrauchers (P9).
"""
# Reiner Umzug aus `api/routes/ha_export/investition_sensoren.py` (C1 «Prognose-Darstellung» Sitzung 1, 10.12.2026):
# Code 1:1 übernommen, kein Verhaltenswechsel. Einstiege `_wp_steuerung_und_plan` und `_sonstiges_sensoren`; der
# Aufrufer `calculate_investition_sensors` bleibt dort und importiert sie.
# Seit 10.12.2026 teilen sich die Geräte-Fenster einer Anlage den erwarteten Überschuss: jede Phase sammelt hier ihre
# Menge und meldet die Fenster-Rechnung (`*_plan`) bei der `FensterVerteilung` der Anlage an
# (`services/ha_export_fenster.py`); gerechnet wird in fester Reihenfolge, nachdem alle Geräte gesammelt sind.

from dataclasses import dataclass, replace
from datetime import date

from backend.core.zahlenformat import fmt_zahl
from backend.core.berechnungen.imd_monatsaggregat import imd_typ_beitrag
from backend.core.berechnungen.fenster import verteile_auf_guenstigste
from backend.services.daten_checker.kuehl_zaehler import hat_kuehl_zaehler
from backend.core.betriebsmodus import BETRIEBSMODUS_LABEL
from backend.core.berechnungen.betriebsart_gemessen import modus_strom_zeile, summanden_gelten
from backend.models.investition import Investition
from backend.services.ha_sensors_export import SensorValue


# =============================================================================
# S2/S3 — Entscheidung und Plan je Gerät (KONZEPT-EEDC-AT-HA §5, P4/P7/P8/P9)
# =============================================================================
#
# ⚠ **Die Achse entscheidet, nicht die Bauart** (ADR-002/P13, Wärme/Klima R1).
# Ob ein Gerät ein Warmwasser-, Heiz- oder Kühlfenster bekommt, hängt daran, ob
# diese Achse **gemessen oder gepflegt** ist — nie an `wp_art`. Das Wort kommt
# in diesem Abschnitt deshalb nicht vor.
#
# ⛔ **Kein Fenster wird hier gerechnet.** Die Formel steht im Layer
# (`core/berechnungen/fenster.py`), der gemeinsame Eingang im Dienst
# (`services/ha_export_fenster.py`). Hier steht nur, WELCHE Menge, WELCHE Dauer
# und WELCHE Frist für dieses Gerät gilt.

#: Wie lange ein Warmwasser-Fenster dauert. Eine Wärmepumpe lädt den
#: Warmwasserspeicher in ein bis zwei Stunden; zwei ist die Dauer, die auch
#: ohne exakte Kenntnis der Anlage nicht daneben liegt.
_WW_FENSTER_DAUER_H = 2

#: N-851: die Tarif-Verwendung der drei Fenster einer Wärmepumpe (Warmwasser, Heizen, Kühlen) — die Preis- und
#: Kostenreihe des Wärmepumpen-Tarifs, ohne eigenen Tarif dieselbe wie «allgemein» (`FensterKontext.kosten_fuer`). Bis
#: 4.3.7 rechneten die drei mit der anlagenweiten Reihe (Haushaltstarif), obwohl der Kontext die WP-Reihe trug; Kühlstrom
#: kostet auch in der Wirtschaftlichkeit den WP-Preis (`wp_wirtschaftlichkeit.py`, `kuehl_kosten`).
_WP_TARIF = "waermepumpe"

#: Über wie viele Monate der Ø-Tagesverbrauch gebildet wird. Drei Monate
#: glätten einen einzelnen Ausreißer-Monat und folgen trotzdem der Jahreszeit —
#: ein Jahresmittel täte das nicht (Warmwasser im August ist nicht Warmwasser
#: im Januar).
_MENGE_MONATE = 3


def _monatsschluessel(heute: date, zurueck: int) -> list[tuple[int, int]]:
    """Die letzten ``zurueck`` **abgeschlossenen** Monate, neueste zuerst."""
    out: list[tuple[int, int]] = []
    jahr, monat = heute.year, heute.month
    for _ in range(zurueck):
        monat -= 1
        if monat == 0:
            jahr, monat = jahr - 1, 12
        out.append((jahr, monat))
    return out


def _tage_im_monat(jahr: int, monat: int) -> int:
    import calendar
    return calendar.monthrange(jahr, monat)[1]


@dataclass
class _WpSteuerKontext:
    """Was die Steuerungs-Phasen E2/P4/P7/P8 einer Wärmepumpe gemeinsam lesen (RF-76, 5.11.2026)."""
    investition: Investition
    sensor_values: list
    fenster_ctx: object
    monatsdaten: list
    kuehl_je_monat: dict

    def an(self, key, wert, zusatz=None, berechnung=None):
        """Einen Sensor aus `WAERMEPUMPE_SENSOREN` anhängen — ohne Wert keiner; `None`-Attribute fallen weg."""
        if wert is None:
            return
        self.sensor_values.append(SensorValue(
            definition=_wp_sensor_def(key), value=wert, berechnung=berechnung,
            zusatz_attribute={k: v for k, v in (zusatz or {}).items() if v is not None},
        ))


#: Rang der Fenster-Rechnung (Reihenfolge, in der die Geräte-Fenster einer Anlage den Überschuss teilen, seit
#: 10.12.2026): erst die Wärmepumpen nach `id` — je Gerät Warmwasser, Heizen, Kühlen —, dann die sonstigen Verbraucher.
_RANG_WP, _RANG_VERBRAUCHER = 0, 1
_PHASE_WARMWASSER, _PHASE_HEIZEN, _PHASE_KUEHLEN = 0, 1, 2


def _anmelden(k: _WpSteuerKontext, verteilung, phase: int, plan, *, mit_rest: bool = True) -> None:
    """Die Fenster-Rechnung einer Wärmepumpen-Phase bei der Verteilung der Anlage anmelden.

    ``plan(k, verteilung)`` läuft erst in ``FensterVerteilung.aufloesen`` — mit einem ``k``, dessen ``an`` an die Stelle
    der Antwort schreibt, an der der Sensor bisher stand, und (``mit_rest``) dessen Kontext den Rest-Überschuss trägt.
    Das Heizfenster holt sich den Rest selbst, nur bei der Wärmepumpe, die es rechnet."""
    verteilung.melde(
        (_RANG_WP, k.investition.id, phase), k.sensor_values,
        lambda neu, v: plan(replace(k, sensor_values=neu, fenster_ctx=v.kontext() if mit_rest else k.fenster_ctx), v),
    )


def _wp_sensor_def(key):
    """Die Definition zu ``key`` aus `WAERMEPUMPE_SENSOREN` (``KeyError``, wenn es sie nicht gibt)."""
    from backend.services.ha_sensors_export import WAERMEPUMPE_SENSOREN

    for d in WAERMEPUMPE_SENSOREN:
        if d.key == key:
            return d
    raise KeyError(key)


def _warmwasser_betrieb(k: _WpSteuerKontext, modus_map) -> None:
    """E2-Phase (RF-76): Warmwasserbetrieb an/aus aus dem Betriebsmodus — ohne Zuordnung kein Sensor."""
    from backend.core.betriebsmodus import WARMWASSER

    investition, _an = k.investition, k.an

    # ── E2 · Warmwasserbetrieb ──────────────────────────────────────────────
    #
    # ⚠ Dieselbe Quelle wie `wp_betriebsmodus` (#398, `betriebsmodus_live`) —
    # und dieselbe Leer-Regel: ohne Zuordnung gibt es den Sensor nicht, statt
    # einer Entität, die in HA für immer „aus" zeigt.
    _modus = (modus_map or {}).get(investition.id)
    if _modus:
        _an("wp_warmwasserbetrieb", _modus == WARMWASSER,
            {"modus": BETRIEBSMODUS_LABEL[_modus]})


def _warmwasser_fenster(k: _WpSteuerKontext, heute: date, verteilung) -> None:
    """P4-Phase (RF-76): Warmwasser-Fenster — Ø-Warmwasserstrom je Tag der letzten drei abgeschlossenen Monate
    (der gemessene Warmwasser-Strom vor dem abgeleiteten, F-56), 2-Stunden-Fenster mit Frist ≤ Slot 24 (N-544).

    ⚠ Faltet die übergebenen Monatszeilen (`verbrauch_daten`, `imd_typ_beitrag`, `modus_strom_zeile`) — Eintrag in
    `P10_PER_INVESTITION_PHASE` mit dem Lader `calculate_investition_sensors` (Begründung im Docstring von
    `_wp_steuerung_und_plan`). Das Fenster selbst rechnet `_warmwasser_plan` in der Reihenfolge der Verteilung."""
    investition, monatsdaten = k.investition, k.monatsdaten

    # ── P4 · Warmwasser-Fenster ─────────────────────────────────────────────
    #
    # **Menge:** der Ø-Warmwasserstrom je Tag der letzten drei abgeschlossenen
    # Monate.
    #
    # ⭐ **F-56: der gemessene Warmwasser-Strom vor dem abgeleiteten, über den Layer-SoT** (eine Frage der Menge
    # dieses Fensters; die Betriebsart-Regel selbst ist seit N-845 «der Zähler ersetzt seine Betriebsart»).
    # Es gibt zwei Wege zu dieser Größe, und sie sind nicht dasselbe:
    #   * **gemessen** — `strom_warmwasser_kwh` der getrennten Strommessung
    #     (ein eigener Zähler am Warmwasserbetrieb);
    #   * **abgeleitet** — `modus_strom_warmwasser_kwh`, aus dem
    #     mitgeschriebenen Betriebsmodus gerechnet.
    # `imd_typ_beitrag` liest beide je Zeile (`wp_strom_warmwasser` +
    # `..._gemessen`) — dieselbe Tür, die die Monats-Fakten benutzen. Ein
    # eigener Griff ins `verbrauch_daten` wäre genau der Nachbau, an dem F-56
    # entstanden ist. `herkunft` sagt dem Anwender, welcher Weg es war; bis zum
    # 21.09.2026 behauptete die Hilfe „ohne Warmwasser-Zähler kein Fenster",
    # und das stimmte schon damals nicht.
    letzte = _monatsschluessel(heute, _MENGE_MONATE)
    menge_gemessen = 0.0
    menge_abgeleitet = 0.0
    tage = 0
    ist_gemessen = False
    _kz = summanden_gelten(investition.parameter)   # N-845 (B5): mit dem Kennzeichen, wie die Monats-Fakten
    for md in monatsdaten:
        if (md.jahr, md.monat) not in letzte:
            continue
        beitrag = imd_typ_beitrag(investition, md.verbrauch_daten or {})
        menge_gemessen += beitrag.wp_strom_warmwasser
        ist_gemessen = ist_gemessen or beitrag.wp_strom_warmwasser_gemessen
        menge_abgeleitet += modus_strom_zeile(md.verbrauch_daten or {}, summanden_zaehlen=_kz).warmwasser_kwh
        tage += _tage_im_monat(md.jahr, md.monat)

    menge = menge_gemessen if (ist_gemessen and menge_gemessen > 0) else menge_abgeleitet
    herkunft = "gemessen" if (ist_gemessen and menge_gemessen > 0) else "abgeleitet"
    je_tag = (menge / tage) if tage else None
    if je_tag and je_tag > 0:
        _anmelden(k, verteilung, _PHASE_WARMWASSER,
                  lambda kk, v: _warmwasser_plan(kk, v, je_tag=je_tag, tage=tage, herkunft=herkunft))


def _warmwasser_plan(k: _WpSteuerKontext, verteilung, *, je_tag: float, tage: int, herkunft: str) -> None:
    """P4-Fenster auf dem Rest-Überschuss (``k.fenster_ctx``); ein entstandenes Fenster nimmt seinen Teil."""
    from backend.services.ha_export_fenster import SLOTS_JE_TAG, fenster_fuer_menge

    fenster_ctx, _an = k.fenster_ctx, k.an
    f = fenster_fuer_menge(
        fenster_ctx, je_tag, dauer_h=_WW_FENSTER_DAUER_H, verwendung=_WP_TARIF,
        # N-544: „heute" endet backward mit Slot `SLOTS_JE_TAG` (= 24 =
        # 23–24 Uhr), nicht mit 23 (= 22–23 Uhr). Der Deckel 23 haette die
        # letzte Stunde des Tages ausgeschlossen, in der ein
        # Warmwasser-Fenster durchaus liegen kann.
        frist_slot=min(
            SLOTS_JE_TAG,
            fenster_ctx.frist_slot if fenster_ctx.frist_slot is not None else SLOTS_JE_TAG,
        ),
    )
    if f is None:
        return
    verteilung.nach_fenster(f, je_tag, _WW_FENSTER_DAUER_H)
    _an("wp_warmwasser_fenster_ab", fenster_ctx.slot_iso(f.ab), {
        **fenster_ctx.fenster_attribute(f),
        "menge_kwh": round(je_tag, 1),
        "herkunft": herkunft,
        "kosten_cent": round(f.kosten_cent_kwh * je_tag),
        "ersparnis_cent_vs_jetzt": (
            None if f.delta_vs_jetzt is None
            else round(-f.delta_vs_jetzt * je_tag)
        ),
        "preisquelle": fenster_ctx.preisquelle_fuer(_WP_TARIF),
    }, berechnung=(
        f"Ø {fmt_zahl(je_tag, 1)} kWh Warmwasserstrom je Tag aus {tage} Tagen "
        f"({'gemessen' if herkunft == 'gemessen' else 'aus dem Betriebsmodus abgeleitet'})"
    ))


def _heizfenster(k: _WpSteuerKontext, verteilung) -> None:
    """P7-Phase (RF-76): Heizfenster — die günstigsten Stunden der erwarteten Heizzeit (WP-Stundenprofil, N-332),
    Beginn je Slot ``(h−1) % 24`` (N-544).

    Seit 10.12.2026 einmal je Anlage und Lauf auf dem Rest-Überschuss (`FensterVerteilung.heizfenster`): die Reihe ist
    die der ganzen Wärmepumpen-Gruppe, jede weitere Wärmepumpe trägt dasselbe Fenster."""
    fenster_ctx = k.fenster_ctx

    # ── P7 · Heizfenster ────────────────────────────────────────────────────
    #
    # **Menge:** das **erwartete** WP-Stundenprofil von heute (Modell A mit
    # Heizgradtag-Korrektur), nicht eine Monatssumme — verschoben wird ein
    # Tagesgang, keine Jahresmenge. Ohne individuelles Profil (N-332) gibt es
    # die Reihe nicht und damit auch dieses Fenster nicht.
    wp_reihe = fenster_ctx.wp_stundenprofil_kwh
    if wp_reihe and any(v > 0 for v in wp_reihe):
        heizstunden = [i for i, v in enumerate(wp_reihe) if v > 0 and i >= fenster_ctx.jetzt_slot]
        _anmelden(k, verteilung, _PHASE_HEIZEN,
                  lambda kk, v: _heiz_plan(kk, v, wp_reihe=wp_reihe, heizstunden=heizstunden), mit_rest=False)


def _heiz_plan(k: _WpSteuerKontext, v, *, wp_reihe: list, heizstunden: list) -> None:
    """P7-Fenster: die Kostenreihe des Rest-Überschusses (``v.kontext()``), einmal je Anlage gerechnet; die Attribute
    kommen aus dem Kontext der Anlage (Preisquelle und Profil sind dieselben)."""
    def _rechne():
        fenster_ctx = v.kontext()
        return verteile_auf_guenstigste(fenster_ctx.kosten_fuer(_WP_TARIF), wp_reihe, heizstunden)

    verteilung = v.heizfenster(_rechne, wp_reihe)
    fenster_ctx, _an = k.fenster_ctx, k.an
    if verteilung is not None and verteilung.stunden:
        _an("wp_heizfenster_stunden", len(verteilung.stunden), {
            "heizstrom_stundenprofil_kwh": [round(v, 2) for v in wp_reihe],
            # N-544: Beginn-Angabe — Slot `h` beginnt `(h-1):00`. Bis
            # 22.09.2026 stand hier `h % 24`, also das ENDE: eine Automation
            # heizte eine Stunde zu spat.
            "guenstige_heizstunden": [
                f"{(h - 1) % 24:02d}:00" for h in verteilung.stunden
            ],
            "ersparnis_cent_vs_profil": round(verteilung.ersparnis_cent),
            "heizzeit_stunden": len(heizstunden),
            "preisquelle": fenster_ctx.preisquelle_fuer(_WP_TARIF),
            **fenster_ctx.profil_attribute,
        }, berechnung=(
            f"{len(verteilung.stunden)} von {len(heizstunden)} Stunden der "
            f"erwarteten Heizzeit — Verschiebung der gleichen Menge in die "
            f"günstigsten davon"
        ))


def _kuehlfenster(k: _WpSteuerKontext, heute: date, verteilung) -> None:
    """P8-Phase (RF-76): Kühlfenster — nur mit Kühl-Zähler UND gemessener Kühlstrom-Menge der letzten drei Monate;
    2-Stunden-Fenster mit Frist = Spitzen-Slot der Temperatur (N-544)."""
    from backend.services.ha_export_fenster import SLOTS_JE_TAG

    investition, fenster_ctx, monatsdaten, kuehl_je_monat = (
        k.investition, k.fenster_ctx, k.monatsdaten, k.kuehl_je_monat,
    )

    # ── P8 · Kühlfenster ────────────────────────────────────────────────────
    #
    # ⛔ **Zwei Kriterien, beide nötig** (Wärme/Klima R1/E6):
    #   1. die Kühl-Achse liegt **am Zähler** — `hat_kuehl_zaehler`, derselbe
    #      SoT, den der Daten-Checker befragt. Eine Kältemenge oder eine
    #      zugeordnete Kühl-Leistung sind kein kWh-Zähler und lösen den Fall
    #      nicht auf.
    #   2. es gibt eine **gemessene Kühlstrom-Menge** in den letzten drei
    #      abgeschlossenen Monaten — das ist die Antwort auf „wie viel?" der
    #      Aufnahmeregel (Konzept §5).
    #
    # ⛔ **Hier stand im Bauplan `leistung_kuehlen_w` als Mengen-Quelle. Das
    # geht nicht, und zwar am Code gemessen (21.09.2026):** `leistung_kuehlen_w`
    # ist ein **Live-Feld** (`field_definitions/registry.py:885`, Einheit W,
    # ausdrücklich „reine Anzeige … die Mengen kommen aus dem kWh-Zähler") und
    # steht als **Entity-Zuordnung** im `sensor_mapping`, nicht als Zahl im
    # `parameter`-JSON (`PARAM_WAERMEPUMPE` kennt keinen solchen Schlüssel).
    # Aus einer Entity-ID lässt sich keine Menge bilden. Die gemessene
    # Kühlstrom-Menge kann es — und sie stammt aus derselben Auflösung, die die
    # Modus-Sensoren oben schon gefahren haben. *Ob das Live-Feld zugeordnet
    # ist, reist trotzdem als Attribut mit: F6 (S4) soll dem Anwender sagen
    # können, was ihm zum vollen Bild noch fehlt.*
    if kuehl_je_monat and hat_kuehl_zaehler(
        investition.id,
        imd_zeilen=monatsdaten,
        mapping=_mapping_der_anlage(investition),
        quellen=_quellen_der_anlage(investition),
    ):
        letzte = _monatsschluessel(heute, _MENGE_MONATE)
        menge = sum(v for k, v in kuehl_je_monat.items() if k in letzte)
        tage = sum(_tage_im_monat(*k) for k in kuehl_je_monat if k in letzte)
        je_tag = (menge / tage) if tage else 0.0
        temperaturen = [
            # N-544: die Temperaturreihe deckt HEUTE — backward sind das die
            # Slots 0…24 (Slot 24 = 23–24 Uhr). Der Schnitt bei 24 haette die
            # letzte Stunde des Tages uebersprungen; Modell A liefert sie zwar
            # ohnehin nicht (die 24er-Reihe endet bei Slot 23), der Schnitt sagt
            # aber jetzt dasselbe wie der Rest der Achse.
            (i, t) for i, t in enumerate(fenster_ctx.temperatur_c[:SLOTS_JE_TAG + 1])
            if t is not None
        ]
        spitze = max(temperaturen, key=lambda x: x[1])[0] if temperaturen else None
        # ⭐ **N-544: `spitze` ist ein Slot, kein Zeitpunkt.** Die Temperaturreihe
        # liegt backward auf derselben Achse wie alles andere: Slot `i` deckt
        # `[i-1, i)` und ENDET um `i:00`. Vorkuehlen heisst „bis zur Spitze
        # fertig sein" — die Frist ist also `spitze` selbst (inklusiv, das
        # Fenster darf im Slot davor enden), nicht `spitze - 1`. Und die Spitze
        # zaehlt noch, wenn sie in der laufenden Stunde liegt: `>=` statt `>`.
        # Auf der frueheren forward-Achse war `spitze - 1` / `>` dasselbe.
        if je_tag > 0 and spitze is not None and spitze >= fenster_ctx.jetzt_slot:
            temperatur_max_c = round(max(t for _i, t in temperaturen), 1)
            _anmelden(k, verteilung, _PHASE_KUEHLEN,
                      lambda kk, v: _kuehl_plan(kk, v, je_tag=je_tag, spitze=spitze, temperatur_max_c=temperatur_max_c))


def _kuehl_plan(k: _WpSteuerKontext, verteilung, *, je_tag: float, spitze: int, temperatur_max_c: float) -> None:
    """P8-Fenster auf dem Rest-Überschuss (``k.fenster_ctx``); ``ueberschuss_kwh_im_fenster`` ist der Rest im Fenster
    vor dem eigenen Abzug."""
    from backend.services.ha_export_fenster import fenster_fuer_menge

    investition, fenster_ctx, _an = k.investition, k.fenster_ctx, k.an
    f = fenster_fuer_menge(
        fenster_ctx, je_tag, dauer_h=2, frist_slot=spitze, verwendung=_WP_TARIF,
    )
    if f is None:
        return
    im_fenster = sum(fenster_ctx.ueberschuss_kwh[f.ab:f.bis])
    verteilung.nach_fenster(f, je_tag, 2)
    _an("wp_kuehlfenster_ab", fenster_ctx.slot_iso(f.ab), {
        **fenster_ctx.fenster_attribute(f),
        # Die Forecast-Temperatur ist ein MOMENTANWERT um `i:00`
        # (nicht ein Stundenmittel) — die Angabe bleibt damit
        # unveraendert `spitze:00` und ist eine Zeitpunkt-Angabe,
        # keine Slot-Beschriftung.
        "temperatur_max_um": f"{spitze % 24:02d}:00",
        "temperatur_max_c": temperatur_max_c,
        "ueberschuss_kwh_im_fenster": round(im_fenster, 2),
        "menge_kwh": round(je_tag, 1),
        "leistung_kuehlen_zugeordnet": bool(
            (_mapping_der_anlage(investition)
             .get(str(investition.id), {}) or {})
            .get("live", {}).get("leistung_kuehlen_w")
        ),
        "preisquelle": fenster_ctx.preisquelle_fuer(_WP_TARIF),
    }, berechnung=(
        f"Ø {fmt_zahl(je_tag, 1)} kWh gemessener Kühlstrom je Tag — günstigstes "
        f"2-Stunden-Fenster vor der Tageshöchsttemperatur um {spitze:02d}:00"
    ))


async def _wp_steuerung_und_plan(
    *, db, investition, sensor_values, fenster_ctx, modus_map,
    monatsdaten, kuehl_je_monat: dict, verteilung=None,
):
    """E2 (Warmwasserbetrieb) sowie P4 · P7 · P8 dieser Wärmepumpe.

    ⚠ **Die Faltung über `monatsdaten` (P4, Phase `_warmwasser_fenster`) ist ein per-Investition-Aggregat;
    die Zeilen kommen aus `calculate_investition_sensors`, dem in
    `P10_PER_INVESTITION` gelisteten Lader.** Seit N-542 (22.09.2026) sieht der
    P10-Wächter auch diese Bauform: `test_wurzelmuster_konformitaet.py::_p10_imd_falter`
    findet Funktionen, die `verbrauch_daten`/`imd_typ_beitrag`/`modus_strom_zeile`
    über einen Parameter falten, und die P4-Phase `_warmwasser_fenster` steht dort in
    `P10_PER_INVESTITION_PHASE` mit ihrem Lader (bis RF-76, 5.11.2026: diese Funktion
    selbst). Wer die Phase umbenennt oder aus der Liste nimmt, macht den Wächter
    rot; dass die Zeilen tatsächlich vom
    genannten Lader kommen, prüft er nicht (gemessen 22.09.2026) — das belegt der
    Aufruf in `calculate_investition_sensors`, nicht der Test. (Hier stand bis
    N-542: „der Wächter sieht diese Funktion nicht (kein `select`)" — das war die
    Blindstelle.)

    ⛔ **Warum überhaupt je Investition und nicht über `lade_monats_fakten`:**
    `WpFakten.strom_warmwasser_kwh` ist eine **anlagenweite** Summe über alle
    Wärmepumpen — bei zwei Geräten wäre die Menge des einen die Summe beider.
    Gelesen wird deshalb über `imd_typ_beitrag`, denselben Layer-SoT, den die
    Monats-Fakten selbst benutzen; ein eigener Griff ins `verbrauch_daten` wäre
    der Nachbau, an dem F-56 entstanden ist.

    **Form (RF-76, 5.11.2026):** Orchestrator — Kontext `_WpSteuerKontext` (Gerät, Sensorliste, Fenster-Kontext,
    Monatszeilen, Kühlstrom je Monat; `an` hängt einen Sensor an), dann in dieser Reihenfolge die Phasen
    `_warmwasser_betrieb` (E2), ohne Fenster-Kontext Schluss, `_warmwasser_fenster` (P4), `_heizfenster` (P7),
    `_kuehlfenster` (P8). Die Sensoren entstehen wortgleich und in derselben Reihenfolge wie vorher.

    **Verteilung (seit 10.12.2026):** die drei Fenster melden ihre Rechnung bei ``verteilung`` an (die der Anlage, von
    `get_all_sensors` bzw. `publish_anlage_sensors`); der Aufrufer löst sie nach allen Geräten auf. Ohne ``verteilung``
    (ein Gerät allein, Tests) legt diese Funktion eine eigene an und löst sie selbst auf — dann teilen sich nur die
    Fenster dieses Geräts den Überschuss. Ein heute nicht aktives Gerät (`ist_aktiv_an`) bekommt kein Fenster und nimmt
    nichts; seine übrigen Sensoren bleiben.
    """
    k = _WpSteuerKontext(
        investition=investition,
        sensor_values=sensor_values,
        fenster_ctx=fenster_ctx,
        monatsdaten=monatsdaten,
        kuehl_je_monat=kuehl_je_monat,
    )
    _warmwasser_betrieb(k, modus_map)

    if fenster_ctx is None:
        return

    heute = fenster_ctx.heute
    if not investition.ist_aktiv_an(heute):
        return
    v = verteilung if verteilung is not None else _eigene_verteilung(fenster_ctx)

    _warmwasser_fenster(k, heute, v)
    _heizfenster(k, v)
    _kuehlfenster(k, heute, v)
    if verteilung is None:
        v.aufloesen()


def _eigene_verteilung(fenster_ctx):
    from backend.services.ha_export_fenster import FensterVerteilung

    return FensterVerteilung(fenster_ctx)


def _mapping_der_anlage(investition) -> dict:
    """`sensor_mapping["investitionen"]` der Anlage — ohne Nachladen.

    ⚠ Die Beziehung ist in diesem Pfad geladen (die Aufrufer holen die Anlage
    ohnehin); ist sie es nicht, bleibt das Mapping leer und `hat_kuehl_zaehler`
    entscheidet allein über die gepflegten Monatszeilen. Das ist die
    vorsichtige Richtung: im Zweifel **kein** Sensor.
    """
    anlage = getattr(investition, "anlage", None)
    return ((getattr(anlage, "sensor_mapping", None) or {}).get("investitionen") or {})


def _quellen_der_anlage(investition) -> dict:
    anlage = getattr(investition, "anlage", None)
    return ((getattr(anlage, "sensor_mapping", None) or {}).get("quellen") or {})


async def _sonstiges_sensoren(*, db, investition, verteilung=None, sensor_values, fenster_ctx):
    """P9 — Monatsverbrauch und bestes Fenster eines sonstigen Verbrauchers.

    ⭐ **Das ist auch Stufe 1.** Bis zum 21.09.2026 exportierte eedc für ein
    Gerät der Kategorie *Sonstiges/Verbraucher* (Pool, Sauna, Trockner,
    Heizstab mit eigenem Zähler = Fall H-A) **keinen einzigen Energiewert** —
    je Gerät gab es höchstens `investition_gesamt_euro`. Erst der Gerätesensor,
    dann das Fenster.

    ⛔ **Die Mengen kommen aus den Monats-Fakten** (ADR-002/P10): `SonstigesFakten`
    trägt seit C1d `je_geraet` mit genau diesen drei Größen, inklusive
    Laufzeit-Filter. Eine eigene Faltung über `InvestitionMonatsdaten` wäre die
    Klasse hinter der Drift-Inventur vom 31.07.2026.

    **Fenster (seit 10.12.2026):** es teilt sich den Überschuss mit den anderen Geräte-Fenstern der Anlage
    (``verteilung``, wie bei `_wp_steuerung_und_plan`; ohne sie eine eigene). Ein heute nicht aktives Gerät bekommt
    kein Fenster; der Monatsverbrauch bleibt.
    """
    from backend.core.berechnungen.pv_anteil_ladung import bezug_pv_anteil_prozent
    from backend.services.monats_fakten import lade_monats_fakten

    if (investition.parameter or {}).get("kategorie") != "verbraucher":
        return

    def _an(key, wert, zusatz=None, berechnung=None):
        _sonstiges_an(sensor_values, key, wert, zusatz, berechnung)

    heute = fenster_ctx.heute if fenster_ctx is not None else date.today()
    monate = _monatsschluessel(heute, _MENGE_MONATE)
    von = min(monate)
    fakten = await lade_monats_fakten(
        db, investition.anlage_id, von=von, bis=(heute.year, heute.month)
    )
    if not fakten:
        return

    laufend = next(
        (f for f in fakten if (f.jahr, f.monat) == (heute.year, heute.month)), None
    )
    geraet = (
        (laufend.sonstiges.je_geraet or {}).get(investition.id) if laufend else None
    )
    if geraet is not None and geraet.verbrauch_kwh > 0:
        # Päckchen DD (10.11.2026, Entscheid Gernot): dieselbe Definition wie die Cockpit-Kachel «PV-Anteil» —
        # PV-Bezug ÷ (PV-Bezug + Netz-Bezug) über den Layer. Bis dahin teilte das Attribut durch den Verbrauch; gleich,
        # solange Verbrauch = PV + Netz (gezählt: 0 abweichende Geräte-Monate auf den Kopien, Produktiv ohne Gerät).
        pv_anteil = bezug_pv_anteil_prozent(geraet.bezug_pv_kwh, geraet.bezug_netz_kwh)
        pv_anteil = round(pv_anteil, 1) if pv_anteil is not None else None
        # N-694: der Wert ungerundet — die Export-Grenze rundet ihn einmal (kWh auf 0 Stellen). Hier stand
        # `round(…, 1)`: 3,46 → 3,5 → 4 statt 3, rund 5 % der Werte um genau 1 kWh daneben. Die Attribute rundet
        # die Grenze nicht, sie bleiben hier gerundet.
        _an("sonstiges_verbrauch_monat_kwh", geraet.verbrauch_kwh, {
            "pv_anteil_prozent": pv_anteil,
            "bezug_pv_kwh": round(geraet.bezug_pv_kwh, 1),
            "bezug_netz_kwh": round(geraet.bezug_netz_kwh, 1),
        }, berechnung=f"Stromverbrauch im laufenden Monat ({heute.month}/{heute.year})")

    if fenster_ctx is None or not investition.ist_aktiv_an(fenster_ctx.heute):
        return

    # Ø-Tagesverbrauch aus den abgeschlossenen Monaten — der laufende Monat
    # ist unvollständig und würde die Menge systematisch zu klein machen.
    menge, tage = 0.0, 0
    for f in fakten:
        if (f.jahr, f.monat) not in monate:
            continue
        g = (f.sonstiges.je_geraet or {}).get(investition.id)
        if g is None:
            continue
        menge += g.verbrauch_kwh
        tage += _tage_im_monat(f.jahr, f.monat)
    je_tag = (menge / tage) if tage else None
    if not je_tag or je_tag <= 0:
        return

    v = verteilung if verteilung is not None else _eigene_verteilung(fenster_ctx)
    v.melde((_RANG_VERBRAUCHER, investition.id, 0), sensor_values,
            lambda neu, vt: _sonstiges_plan(vt.kontext(), neu, vt, je_tag=je_tag, tage=tage))
    if verteilung is None:
        v.aufloesen()


def _sonstiges_an(ziel: list, key, wert, zusatz=None, berechnung=None) -> None:
    """Einen Sensor aus `SONSTIGES_SENSOREN` an ``ziel`` hängen — ohne Wert keiner; `None`-Attribute fallen weg."""
    from backend.services.ha_sensors_export import SONSTIGES_SENSOREN

    if wert is None:
        return
    for d in SONSTIGES_SENSOREN:
        if d.key == key:
            break
    else:
        raise KeyError(key)
    ziel.append(SensorValue(
        definition=d, value=wert, berechnung=berechnung,
        zusatz_attribute={k: v for k, v in (zusatz or {}).items() if v is not None},
    ))


def _sonstiges_plan(fenster_ctx, neu: list, verteilung, *, je_tag: float, tage: int) -> None:
    """P9-Fenster auf dem Rest-Überschuss (``fenster_ctx``); ein entstandenes Fenster nimmt seinen Teil."""
    from backend.services.ha_export_fenster import fenster_fuer_menge

    fenster = fenster_fuer_menge(fenster_ctx, je_tag, dauer_h=2)
    if fenster is None:
        return
    verteilung.nach_fenster(fenster, je_tag, 2)
    _sonstiges_an(neu, "sonstiges_fenster_ab", fenster_ctx.slot_iso(fenster.ab), {
        **fenster_ctx.fenster_attribute(fenster),
        "menge_kwh": round(je_tag, 1),
        "ersparnis_cent_vs_jetzt": (
            None if fenster.delta_vs_jetzt is None
            else round(-fenster.delta_vs_jetzt * je_tag)
        ),
        "preisquelle": fenster_ctx.preisquelle,
        **fenster_ctx.profil_attribute,
    }, berechnung=(
        f"Ø {fmt_zahl(je_tag, 1)} kWh je Tag aus {tage} Tagen — günstigstes 2-Stunden-Fenster"
    ))
