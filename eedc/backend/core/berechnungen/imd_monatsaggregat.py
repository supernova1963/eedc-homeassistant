"""Per-Zeilen-Resolver für monatliche per-Typ-IMD-Aggregate (Schläfer-Abbau Block 1).

Single Source of Truth dafür, **welche Felder** eine `InvestitionMonatsdaten`-
Zeile pro Investitions-Typ zu den Monats-Aggregaten beiträgt und **mit welchem
Resolver** sie gelesen werden. Vor dieser Konsolidierung dupliziert jede der
Read-Sites (`aktueller_monat`, `monatsdaten`-`/aggregiert`, `cockpit/komponenten`,
`cockpit/uebersicht`) dieselbe `if inv.typ == "..."`-Schleife — die größte
Drift-Klasse der Read-Pfade (Pool-Bug, #289, #290; siehe
`docs/drafts/archive/BLOCK1-FELD-MATRIX-20260614.md`).

Diese Funktion ist **rein** (kein DB-/Service-I/O, ADR-001): sie nimmt eine
Investition + ihr `verbrauch_daten`-Dict und gibt einen `ImdTypBeitrag` mit allen
kanonisch aufgelösten Skalar-Beiträgen zurück. Jede Read-Site faltet den Beitrag
in ihre eigene Form (flach / pro-Monat-Dict / kumuliert+by_ym) und nimmt die
Felder, die sie braucht. Aktiv-/Stilllegungs- und Dienstwagen-Filter bleiben
**Caller-Sache** (Verhalten je Site erhalten).

NICHT hier: der E-Mob-Heimladungs-**Pool** (`get_emob_heimladung_canonical` /
`compute_emob_pool_attribution`) — der braucht ALLE E-Auto-/Wallbox-Zeilen
zusammen und ist bereits SoT. Dieser Resolver liefert nur die per-Zeilen-
Skalare (km, Fahrverbrauch, V2H) sowie die roh-/kanonisch gelesenen Lade-
Felder, die einzelne Sites direkt (ohne Pool) verwenden.

D1-Entscheid (2026-06-14): WP-Heizung/Wärme werden hier **kanonisch** gelesen
(`get_wp_heizenergie_kwh` inkl. `heizung_kwh`-Legacy-Fallback; `wp_waerme` =
`waerme_kwh` oder `heizung + warmwasser`). Sites, die vorher roh lasen
(`/aggregiert`, Vorjahr-Variante), übernehmen damit die kanonische Semantik.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from backend.core.field_definitions.wp_strom import WP_GESAMT_STROM_FELDER
from backend.core.berechnungen.betriebsart_gemessen import (
    betriebsart_nutzenergie_kwh,
    nutzenergie_ohne_kennzahl_kwh,
    funktionsfremd_abzug_kwh,
    herkunft_je_betriebsart,
    modus_strom_zeile,
    summanden_gelten,
)
from backend.core.berechnungen.modus_split import (
    heizwaerme_ist_abgeleitet,
    warmwasser_ist_abgeleitet,
)
from backend.core.berechnungen.waermepumpe_kennzahl import (
    heizwaerme_kwh,
    waerme_gesamt_kwh,
)
from backend.core.betriebsmodus import MODUS_ABDECKUNG_FELD, MODUS_STROM_FELD
from backend.core.betriebsmodus import HEIZEN as _HEIZEN
from backend.core.betriebsmodus import KUEHLEN as _KUEHLEN
from backend.core.field_definitions import (
    SONSTIGES_VERBRAUCH_FELDER,
    get_pv_erzeugung_kwh,
    get_sonstiges_verbrauch_kwh,
    get_wp_warmwasser_kwh,
    hat_wp_warmwasser_wert,
    ist_abgabe_kategorie,
    ist_zaehler_kategorie,
    get_speicher_netzladung_kwh,
    get_wp_heizenergie_kwh,  # noqa: F401  (Re-Export fuer Altaufrufer)
    netzladung_des_zaehlers,
    wp_strom_aufteilung,
)
from backend.core.investition_parameter import abgrenzung_stoerung


@dataclass(frozen=True)
class ImdTypBeitrag:
    """Kanonisch aufgelöste Skalar-Beiträge EINER IMD-Zeile.

    Alle Felder default 0.0/0/False — pro Typ werden nur die relevanten gesetzt.
    `typ` erlaubt dem Caller typ-spezifische Faltung (z. B. Pool-Sammlung) ohne
    eigene `inv.typ`-Abfrage.
    """

    typ: str | None = None
    #: **N-881 Teil 2 — «hat Wert» je Menge.** Die Namen der Mengen dieser Zeile (Feldnamen dieser Klasse:
    #: ``bkw_erzeugung``, ``bkw_eigenverbrauch``, ``speicher_ladung``, ``speicher_entladung``, ``eauto_km``,
    #: ``eauto_verbrauch``, ``eauto_v2h`` (Teil 3), ``sonstiges_erzeugung``, ``sonstiges_abgabe``), für die die Zeile einen
    #: Wert trägt — auch 0 (``_hat``). Die Mengen selbst sind ``float`` mit 0-Default und können «0 erfasst» und «nichts
    #: erfasst» nicht trennen; dieselbe Frage wie ``wp_strom_gemessen`` für die übrigen Typen des gespeicherten Zweigs von
    #: *Cockpit → Monat* (Grundregel Quellentreue: eine 0 des Monatsabschlusses ist 0).
    mengen_mit_wert: frozenset = frozenset()

    # PV-Module
    pv_erzeugung: float = 0.0

    # Balkonkraftwerk (BKW) — separat von pv-module gehalten; Caller entscheidet,
    # ob die BKW-Erzeugung zusätzlich in die Gesamt-PV einfließt.
    bkw_erzeugung: float = 0.0
    bkw_eigenverbrauch: float = 0.0
    bkw_speicher_ladung: float = 0.0
    bkw_speicher_entladung: float = 0.0

    # Speicher
    speicher_ladung: float = 0.0
    speicher_entladung: float = 0.0
    speicher_arbitrage: float = 0.0       # Netzladung (get_speicher_netzladung_kwh)
    speicher_ladepreis_cent: float = 0.0  # für gewichteten Ø Ladepreis

    # Wärmepumpe (kanonisch, D1)
    wp_strom: float = 0.0
    wp_heizung: float = 0.0
    wp_warmwasser: float = 0.0
    wp_waerme: float = 0.0
    wp_strom_heizen: float = 0.0
    wp_strom_warmwasser: float = 0.0
    #: **WK-16d/K5: der Rest der SUMMANDEN-Aufteilung** —
    #: ``wp_strom − (Strom Heizen + Strom Warmwasser + gemessene
    #: Betriebsart-Teilmengen)``. Er entsteht, sobald ein Gesamtzähler **mehr**
    #: misst als die Achsen zusammen: Standby, Steuerung, Umwälzpumpen
    #: (dietmar1968s „Systemverbrauch").
    #:
    #: ⛔ **Nicht zu verwechseln mit** ``WpFakten.modus_nicht_aufgeteilt_kwh``.
    #: Zwei Reste, zwei **verschiedene** Aufteilungen derselben Menge: hier die
    #: der Summanden-Achsen, dort die der Betriebsart-Teilmengen (Stunden ohne
    #: Modus-Signal). Sie zu addieren wäre Doppelzählung — die Klasse, gegen die
    #: der ganze Kanon in Kapitel 3 steht.
    wp_strom_nicht_aufgeteilt: float = 0.0
    #: ⛔ **Das Kennzeichen ``getrennte_strommessung``, und das bleibt es**
    #: (N-462): Die Frage hier lautet *liegt der Strom getrennt je Funktion
    #: vor?* (Konsumenten: Jahreskennzahlen, ``/aggregiert``, PDF) — nicht
    #: *ist der Nenner die feine Summe?*, wie bei
    #: {@link funktionsfremd_abzug_kwh}. Ein Wort, zwei Fragen.
    #: **N-479 — „gemessen" je Funktion, nicht „größer als null".** Die vier
    #: Mengen darüber sind ``float`` mit 0-Default; eine gemessene Null und ein
    #: fehlender Zähler sehen dort gleich aus. Monat und Jahr summieren sie
    #: (``sum()`` ⇒ immer eine Zahl) und konnten den Unterschied deshalb nicht
    #: mehr sehen — sie meldeten im Sommer „kein Wärmemengenzähler zugeordnet",
    #: obwohl beide Zähler hingen und lieferten (simon42 T89667, dietmar1968).
    #: Der **Tag** konnte es schon immer; er liest die Zeile selbst.
    wp_heizung_gemessen: bool = False
    wp_warmwasser_gemessen: bool = False
    wp_strom_heizen_gemessen: bool = False
    wp_strom_warmwasser_gemessen: bool = False
    #: **HA-Bauform E4d (Bauplan §8a, Rest N-585) — die MENGEN gemessen?** Trägt die Zeile irgendeinen Strom- bzw.
    #: Wärmewert, auch 0? Dieselbe Frage wie die vier Funktions-Marken darüber, eine Ebene höher: eine gemessene 0
    #: beim Strom ist erfasst (F-5) — Strom 0 und Wärme 0 heißt „kein Betrieb", nicht „kein Zähler". Ohne die Marke
    #: sehen beide in ``wp_strom``/``wp_waerme`` gleich aus (``0.0``).
    wp_strom_gemessen: bool = False
    wp_waerme_gemessen: bool = False
    wp_hat_split: bool = False
    #: N-391: Trägt die Zeile eine **gemessene Gesamtwärme** (Feld
    #: ``waerme_kwh``, EIN gemeinsamer Wärmemengenzähler)? Dann gilt sie (D1) —
    #: und die Kennzahlen **je Funktion** haben für die Funktionen ohne eigenen
    #: Wärmewert keinen Zähler, sondern einen Grund
    #: ({@link GRUND_WAERME_NICHT_JE_FUNKTION}).
    #: ⚠ Die MENGE steht schon in ``wp_waerme``; dies hier ist ihre **Herkunft**,
    #: und nur die kann die Frage „je Funktion?" beantworten.
    wp_waerme_ist_gesamt: bool = False
    # #263 K-2 (S3): der Modus-Split. NICHT mit `wp_strom_heizen` verwechseln —
    # das ist der SUMMAND bei getrennter Strommessung (zwei physische Zähler),
    # dies hier sind TEILMENGEN von `wp_strom` (ein Zähler, Modus mitgeschrieben).
    # Genau diese Zweideutigkeit war der Grund für eigene Feldnamen (E-G).
    wp_modus_strom_heizen: float = 0.0
    wp_modus_strom_kuehlen: float = 0.0
    #: N-336/N-766: abgeleitet aus dem Modus oder gemessen aus dem Summanden — s. ``ModusStromZeile``.
    wp_modus_strom_warmwasser: float = 0.0
    #: E4 (Konzept §2.3): **nur aus gemessenen Zählern.** Der abgeleitete Split
    #: kann sie nicht (``AUFGETEILTE_MODI``, D11) und lässt sie bei 0 — das ist
    #: die Aussage, keine Lücke. Sie sind *erfassbar, aber keine bewertete
    #: Funktion*: sie erscheinen in der Aufteilung und fallen über
    #: ``ModusStromZeile.funktionsfremd_kwh`` aus dem Nenner der Arbeitszahl.
    wp_modus_strom_lueften: float = 0.0
    wp_modus_strom_entfeuchten: float = 0.0
    #: **R-C / N-398 (WK-16f):** die abgegebene **Nutzenergie** derselben zwei
    #: Betriebsarten — die Gegenstuecke zu den zwei Feldern darueber.
    #:
    #: ⚠ **Menge ja, Kennzahl nein.** E4 bleibt unveraendert: Aus diesen Zahlen
    #: entsteht keine Arbeitszahl, weil eedc den Nutzen von Lueften und
    #: Entfeuchten nicht bewerten kann. Sie stehen als **Zeile** neben ihrem
    #: Strom, damit ein zugeordneter Zaehler ueberhaupt irgendwo erscheint —
    #: bis zum 14.09.2026 las sie niemand (N-398, Prinzip F-7).
    wp_nutzenergie_lueften: float = 0.0
    wp_nutzenergie_entfeuchten: float = 0.0
    #: **SOLL-§9-E7 / Ergänzung (Option A):** der Teil des funktionsfremden
    #: Stroms, der vom Nenner einer Arbeitszahl abgezogen werden **darf** —
    #: aufgelöst von {@link funktionsfremd_abzug_kwh}.
    #:
    #: ⛔ **Nicht dasselbe wie die Summe der drei Felder darüber, und deshalb
    #: ein eigenes Feld statt einer Property.** Die Entscheidung hängt an
    #: ``getrennte_strommessung`` — also an **diesem Gerät**. Eine Anlage darf
    #: ein F5-Gerät neben einem nicht-F5-Gerät haben; auf der Aggregat-Ebene
    #: wäre sie nicht mehr zu treffen, weil ``wp_hat_split`` dort schon zu
    #: ``any(...)`` gefaltet ist. Sie fällt deshalb hier, je Zeile.
    #:
    #: ⚠ Die drei Mengen-Felder darüber bleiben **unverändert** — sie tragen
    #: die Aufteilung, die Balken und die Restmenge (K1). Nur der Nenner der
    #: Kennzahl liest dieses Feld.
    wp_modus_strom_funktionsfremd_abzug: float = 0.0
    #: W-5 (SOLL §4.1): die **Kältemenge** — abgegebene Nutzenergie im
    #: Kühlbetrieb. Bewusst nicht „waerme": im Kühlbetrieb ist die Nutzenergie
    #: Kälte, und ein Feldname, der etwas anderes behauptet als er trägt, ist
    #: die Klasse, an der `heizenergie_kwh` schon einmal missverstanden wurde
    #: (#120). **Nur gemessen** — es gibt keinen Weg, sie abzuleiten.
    #:
    #: ⚠ **Nur Kühlen von den vier Betriebsarten.** Heizen wäre redundant zu
    #: `heizenergie_kwh` (Wärmemengenzähler), Lüften und Entfeuchten sind nach
    #: E4 ausdrücklich **nicht bewertet** — für sie gibt es keine Kennzahl, für
    #: die man eine Nutzenergie bräuchte.
    wp_nutzenergie_kuehlen: float = 0.0
    wp_modus_abdeckung_h: float = 0.0
    #: #263 — die Aufteilung dieser Zeile ist **gemessen**, nicht abgeleitet.
    #: Trägt zwei Folgen: der aus dem Betriebsmodus gerechnete Split darf hier
    #: nicht zusätzlich angewandt werden (sonst steht die Menge zweimal), und
    #: die Aufteilung ist zu zeigen, obwohl `wp_modus_abdeckung_h` 0 ist —
    #: ein Zähler hat keine „Stunden mit Signal".
    wp_modus_gemessen: bool = False
    #: N-845 (Schnitt 2): die Herkunft **je Betriebsart** dieser Zeile (``gemessen`` / ``abgeleitet``,
    #: ``betriebsart_gemessen.herkunft_je_betriebsart``) — das Etikett, das ``wp_modus_gemessen`` («mindestens ein
    #: Zähler») nicht mehr tragen kann, seit eine Zeile beides enthalten darf.
    wp_modus_herkunft: dict = field(default_factory=dict)
    #: Der **Gesamtstrom dieser Zeile**, aber nur wenn sie einen Modus-Split
    #: trägt. Er ist die Bezugsgröße für „nicht aufgeteilt".
    #:
    #: ⚠ **Ohne ihn wird die Restmenge auf Anlagenebene falsch.** An einer
    #: Instanz gemessen: eine Anlage mit einer Klimaanlage (Split, 191,2 kWh)
    #: **und** einer Luft-Wasser-WP ohne Modus-Sensor (90 kWh) wies
    #: „nicht aufgeteilt 96,4 kWh" aus — 90 davon gehörten dem anderen Gerät,
    #: das gar keine Aufteilung hat. `Gesamt − Σ Teilmengen` ist nur je Gerät
    #: richtig; anlagenweit braucht es diesen Bezug.
    wp_modus_strom_bezug: float = 0.0
    # Der Anteil von `wp_waerme`, der aus `Strom × JAZ` stammt statt aus einem
    # Wärmemengenzähler (Konzept §3.4). Er trägt die JAZ-Sperre aus §3.5 zu
    # allen Lesestellen — ohne ihn müsste jede Stelle die Provenance selbst
    # lesen, und die erste, die es vergisst, zeigt die gepflegte JAZ als
    # gemessene an.
    wp_waerme_abgeleitet: float = 0.0
    # R2/W-7 + R2/F12 (SOLL Wärme/Klima §3.2b): Die vom Anwender gemeldete
    # Abgrenzungs-Störung dieses Geräts — `"fremdstrom"`, `"fremdwaerme"` oder
    # `None`. Sie hängt am **Gerät**, nicht an der Monatszeile: ein Heizstab am
    # WP-Zähler bleibt es auch im nächsten Monat.
    #
    # ⚠ Sie ändert **keine Menge**. Sie sagt nur, dass Zähler und Nutzen dieses
    # Geräts für verschiedene Dinge stehen — die Mengen bleiben, die Kennzahl
    # entfällt (SOLL §4.2: „die Mengen und den Grund, nie den Quotienten").
    wp_abgrenzung: Optional[str] = None
    #: P-433-3 S2 (#432): der gemessene **Heizstab-Strom** dieser Zeile (Feld ``heizstab_strom_kwh``) — eine
    #: **Teilmenge** des Gerätestroms (H-B), nie dazu zu addieren. Er trägt allein die Ausweis-Zahl
    #: „AZ ohne Zusatzheizung" ({@link waermepumpe_kennzahl.arbeitszahl_ohne_zusatzheizung}); Strom, Wärme,
    #: Ersparnis und CO₂ lesen ihn nicht. ``wp_heizstab_gemessen`` trennt eine gemessene 0 von „kein Zähler".
    wp_heizstab: float = 0.0
    wp_heizstab_gemessen: bool = False
    #: N-770: der gemessene **Netzbezug zum WP-Tarif** dieser Zeile (Feld ``netzbezug_eigener_tarif_kwh``) — die Menge,
    #: die der Versorger zum eigenen WP-Tarif abrechnet; eine Teilmenge des Gerätestroms wie der Heizstab. Gelesen von der
    #: Stromrechnung und der Eigenverbrauchs-Ersparnis (``monats_fakten/tarif.py::komponenten_anteile``).
    wp_netz_eigener_tarif: float = 0.0
    wp_netz_eigener_tarif_gemessen: bool = False

    # E-Mobilität (Skalar-Summen; Heimladungs-Pool bleibt separat)
    eauto_km: float = 0.0
    eauto_verbrauch: float = 0.0          # gemessener Fahrverbrauch
    eauto_v2h: float = 0.0
    eauto_ladung_pv_netz: float = 0.0     # ladung_pv + ladung_netz (/aggregiert)
    wallbox_ladung: float = 0.0
    wallbox_ladung_pv: float = 0.0
    #: N-771: der gemessene **Netzbezug zum Wallbox-Tarif** dieser Zeile — Teilmenge der Ladung, nur für die Stromrechnung.
    wallbox_netz_eigener_tarif: float = 0.0
    wallbox_netz_eigener_tarif_gemessen: bool = False

    # Sonstiges
    sonstiges_erzeugung: float = 0.0
    sonstiges_verbrauch: float = 0.0
    # C1d: die Detail-Größen der Sonstiges-Zeile. Sie folgen derselben
    # Kategorie-Regel wie `erzeugung`/`verbrauch` — ein Erzeuger hat keinen
    # Bezug, ein Verbraucher speist nicht ein. Bis C1d las die Monatsroute sie
    # roh und ohne Kategorie aus `verbrauch_daten`; genau diese Doppel-Lesart
    # ist die Klasse, gegen die P10 gebaut ist.
    sonstiges_eigenverbrauch: float = 0.0
    sonstiges_einspeisung: float = 0.0
    sonstiges_bezug_pv: float = 0.0
    sonstiges_bezug_netz: float = 0.0
    #: Konzept §9 Weg 2: Erlös DIESES Erzeugers in € (eigener Einspeisetarif,
    #: den eedc nicht kennen kann — es gibt einen Satz je Anlage). Folgt der
    #: Kategorie-Regel wie Eigenverbrauch/Einspeisung: ein Verbraucher hat
    #: keinen Einspeise-Erlös.
    sonstiges_einspeise_erloes_euro: float = 0.0
    #: Ist der Erlös **gepflegt** — im Unterschied zu „nicht gepflegt"? Die Zahl
    #: darüber kann beides nicht trennen: `_f` macht aus `None` wie aus einem
    #: fehlenden Schlüssel dieselbe `0.0`. Für die **Bilanz** ist das egal (0 €
    #: addieren sich weg), für die **Kapitalrechnung** nicht: Wer unentgeltlich
    #: an den Nachbarn abgibt und `0` pflegt, hat eine Aussage getroffen
    #: („bringt nichts") — seine ROI-Zeile ist damit **bewertet**. Wer nichts
    #: gepflegt hat, ist **unbewertet**; dort wäre eine 0 die Fake-0 aus
    #: N-87/N-258. Dieselbe Trennung, die `hat_erzeuger_zeile` in
    #: `SonstigesFakten` zieht (ADR-002/P4).
    hat_einspeise_erloes: bool = False
    #: §9.2 — an Dritte abgegebene kWh (Kategorie „abgabe"); keine Erzeugung,
    #: keine Einspeisung, wird vom Eigenverbrauch abgezogen.
    sonstiges_abgabe: float = 0.0


#: N-770/N-771: das Registry-Feld «Netzbezug zum WP-Tarif» bzw. «… zum Wallbox-Tarif» — ein Name für beide Typen.
NETZBEZUG_EIGENER_TARIF_FELD = "netzbezug_eigener_tarif_kwh"


def _f(data: dict, key: str) -> float:
    """`data.get(key)` als float mit 0-Default (None/fehlend → 0.0)."""
    return float(data.get(key, 0) or 0)


def _hat(data: dict, key: str) -> bool:
    """Trägt die Zeile für ``key`` überhaupt einen Wert? (N-479)

    Die Umkehrung zu {@link _f} an derselben Lesetür — keine zweite Regel,
    sondern die Information, die ``_f`` verwirft: Eine **gemessene 0** und ein
    **fehlender Zähler** kommen dort beide als ``0.0`` heraus, sind aber
    verschiedene Aussagen (``CLAUDE.md``: ``is not None`` statt ``if val``).

    Wer sie unterscheiden muss, ist die Kennzahl: „diesen Monat nicht geheizt"
    ist ein **Zeitraum**-Grund, „kein Zähler zugeordnet" ein **Ausstattungs**-Grund
    — und der zweite schickt den Anwender zu einem Handgriff, den er nicht braucht.
    """
    return data.get(key) is not None


def _mengen_mit_wert(data: dict, felder: dict[str, tuple[str, ...]]) -> frozenset:
    """N-881 Teil 2: die Mengen (Schlüssel von ``felder``), für die eines ihrer Felder einen Wert trägt — auch 0."""
    return frozenset(menge for menge, keys in felder.items() if any(_hat(data, k) for k in keys))


def _sonstiges_mengen_mit_wert(data: dict, kategorie: str) -> frozenset:
    """N-881 Teil 2: «hat Wert» der Erzeugung bzw. Abgabe eines sonstigen Geräts — dieselbe Kategorie-Weiche wie die
    Mengen in ``imd_typ_beitrag``: Erzeuger mit Ersatzfeld (N-667), Gerät ohne Kategorie nur ``erzeugung_kwh``, Abgabe
    nur ``abgabe_kwh``; Zähler und Verbraucher tragen keine Erzeugung."""
    if ist_abgabe_kategorie(kategorie):
        return _mengen_mit_wert(data, {"sonstiges_abgabe": ("abgabe_kwh",)})
    if kategorie == "erzeuger":
        return _mengen_mit_wert(data, {"sonstiges_erzeugung": ("erzeugung_kwh", *SONSTIGES_VERBRAUCH_FELDER)})
    if not kategorie:
        return _mengen_mit_wert(data, {"sonstiges_erzeugung": ("erzeugung_kwh",)})
    return frozenset()


def imd_typ_beitrag(
    inv, data: dict | None, source_provenance: dict | None = None
) -> ImdTypBeitrag:
    """Kanonischer per-Zeilen-Beitrag einer IMD-Zeile (`inv`, `data`).

    `inv` braucht `typ` und (für WP-Split) `parameter`. `data` ist das
    `verbrauch_daten`-Dict (oder None/{}).

    `source_provenance` ist optional und wird **nur** für die Frage gebraucht,
    ob die Heizwärme gemessen oder abgeleitet ist (#263 K-2, Konzept §3.5).
    Ohne sie bleibt `wp_waerme_abgeleitet` 0 — das ist der bisherige Zustand
    und für jede Zeile ohne Modus-Split auch der richtige. Die Funktion bleibt
    damit rein: sie liest ein zweites Dict, sie holt es nicht.
    """
    data = data or {}
    typ = getattr(inv, "typ", None)

    if typ == "pv-module":
        return ImdTypBeitrag(typ=typ, pv_erzeugung=_f(data, "pv_erzeugung_kwh"))

    if typ == "balkonkraftwerk":
        return ImdTypBeitrag(
            typ=typ,
            bkw_erzeugung=get_pv_erzeugung_kwh(data),
            bkw_eigenverbrauch=_f(data, "eigenverbrauch_kwh"),
            bkw_speicher_ladung=_f(data, "speicher_ladung_kwh"),
            bkw_speicher_entladung=_f(data, "speicher_entladung_kwh"),
            mengen_mit_wert=_mengen_mit_wert(data, {
                "bkw_erzeugung": ("pv_erzeugung_kwh", "erzeugung_kwh"),
                "bkw_eigenverbrauch": ("eigenverbrauch_kwh",),
            }),
        )

    if typ == "speicher":
        return ImdTypBeitrag(
            typ=typ,
            speicher_ladung=_f(data, "ladung_kwh"),
            speicher_entladung=_f(data, "entladung_kwh"),
            speicher_arbitrage=get_speicher_netzladung_kwh(data),
            speicher_ladepreis_cent=_f(data, "speicher_ladepreis_cent"),
            mengen_mit_wert=_mengen_mit_wert(data, {
                "speicher_ladung": ("ladung_kwh",), "speicher_entladung": ("entladung_kwh",),
            }),
        )

    if typ == "waermepumpe":
        params = getattr(inv, "parameter", None) or {}
        hat_split = bool(params.get("getrennte_strommessung"))
        # N-398: `heizwaerme_kwh` statt der Rohspalte — dieselbe Lesetuer plus
        # den Rueckfall auf die gemessene *Nutzenergie Heizbetrieb*, wenn kein
        # Waermemengenzaehler am Geraet haengt (die eine Weiche, s. dort).
        # N-479: Das ``or 0.0`` verwirft die Auskunft, die ``heizwaerme_kwh``
        # ausdrücklich gibt — sie liefert **0.0 bei gemessener Null** und
        # **None ohne Zähler** (s. dort, Stufe 4: „kein Zähler" und „Zähler
        # stand auf null" sind verschiedene Aussagen). Die Menge braucht die
        # 0, der GRUND braucht die Unterscheidung. Beides festhalten.
        _heizung_roh = heizwaerme_kwh(data)
        heizung = _heizung_roh or 0.0
        # N-379: **Der Lesepfad fragt dieselbe Registry wie die Erfassung.**
        # An einer Split-Klimaanlage gibt es keinen Warmwasserkreis (N-304); ein
        # dort noch gespeicherter Altwert floss trotzdem in `wp_waerme` und von
        # dort in Gas-Ersparnis und CO2-Bilanz — genau der Schaden, den der
        # Docstring der N-304-Probe beschreibt. Der Wert bleibt in der Zeile
        # stehen (keine Migration); er wird nur nicht mehr als Waerme dieses
        # Geraets gelesen. Der Daten-Checker benennt ihn und nennt seinen Platz.
        #
        # ⛔ **Der STROM bleibt ausdrücklich ungefiltert**, obwohl
        # `strom_warmwasser_kwh` dieselbe Bedingung trägt. Er ist eine andere
        # Kategorie: Diese Kilowattstunden sind über den Zähler **geflossen**,
        # die Wärme daneben ist eine Behauptung über die Abgabe. Ihn
        # herauszurechnen machte das Gerät billiger und sauberer, als es ist —
        # und `get_wp_strom_kwh` zählt ihn im getrennten Zweig weiter in die
        # Gesamtsumme, sodass die Aufteilung nicht mehr auf ihr eigenes Gesamt
        # führte. Ohne Wärme daneben sperrt `arbeitszahl` die Kennzahl ohnehin
        # mit Grund; eine falsche Zahl entsteht dort nicht.
        warmwasser = get_wp_warmwasser_kwh(data, params)
        # D1: waerme_kwh hat Vorrang, sonst Heizung + Warmwasser (kanonisch).
        # Seit 2026-08-26 im Layer-SoT `waermepumpe_kennzahl.waerme_gesamt_kwh`
        # — der Client hatte dieselbe Regel als zweite Stelle (Befund W-9).
        _waerme_gesamt = _f(data, "waerme_kwh")
        waerme = waerme_gesamt_kwh(_waerme_gesamt, heizung, warmwasser)
        # F-56: die Weiche liegt im Layer-SoT `modus_strom_zeile` — sie stand
        # bis dahin hier inline und war im HA-Export daneben nachgebaut, ohne
        # den Gemessen-Zweig. Eine Regel, zwei Codestellen, eine Drift.
        # N-766: mit getrennter Strommessung zählen die Summanden im gemessenen Zweig mit.
        _modus = modus_strom_zeile(data, summanden_zaehlen=summanden_gelten(params))
        _gemessen = _modus.gemessen
        _nutz = nutzenergie_ohne_kennzahl_kwh(data)
        # WK-16d: Menge UND Rest kommen aus **einem** Aufruf. Den Rest daneben
        # selbst zu bilden hieße, die Stufenregel nachzubauen (F-56).
        _strom = wp_strom_aufteilung(data, params)
        return ImdTypBeitrag(
            typ=typ,
            wp_strom=_strom.menge_kwh,
            wp_strom_nicht_aufgeteilt=_strom.nicht_aufgeteilt_kwh,
            wp_heizung=heizung,
            wp_warmwasser=warmwasser,
            wp_waerme=waerme,
            wp_strom_heizen=_f(data, "strom_heizen_kwh"),
            wp_strom_warmwasser=_f(data, "strom_warmwasser_kwh"),
            # N-479: Ist die Größe an diesem Gerät GEMESSEN — unabhängig davon,
            # ob dabei 0 herauskam? Die Mengen oben können das nicht sagen.
            wp_heizung_gemessen=_heizung_roh is not None,
            wp_warmwasser_gemessen=hat_wp_warmwasser_wert(data, params),
            wp_strom_heizen_gemessen=_hat(data, "strom_heizen_kwh"),
            wp_strom_warmwasser_gemessen=_hat(data, "strom_warmwasser_kwh"),
            # E4d: Strom gemessen = irgendein Strom-Feld der Zeile trägt einen Wert (Gesamt · Summanden · gemessene
            # Betriebsart); Wärme gemessen = Gesamtwärme oder eine Funktions-Wärme trägt einen Wert.
            wp_strom_gemessen=any(_hat(data, f) for f in (
                *WP_GESAMT_STROM_FELDER, "strom_heizen_kwh", "strom_warmwasser_kwh",
            )) or _gemessen,
            wp_waerme_gemessen=(
                _hat(data, "waerme_kwh") or _heizung_roh is not None or hat_wp_warmwasser_wert(data, params)
            ),
            wp_hat_split=hat_split,
            # N-391: die Herkunft der Wärme, nicht ihre Menge — s. Feld-Docstring.
            wp_waerme_ist_gesamt=bool(_waerme_gesamt),
            # ⭐ **N-845 (7.12.2026): der Zähler ersetzt seine Betriebsart,
            # die Ableitung bleibt** (`modus_strom_zeile`; Deckel auf
            # Strom − Zähler). Der Absatz darunter beschreibt die bis dahin
            # geltende Regel und ihren Grund; das «halbwahre Etikett» löst die
            # Herkunft je Betriebsart (`ModusStromZeile.gemessene_modi`).
            #
            # #263 — bis N-845: **gemessen schlägt abgeleitet** (ADR-002/P8),
            # und zwar **ganz oder gar nicht je Zeile**.
            #
            # ⚠ Der naheliegende Weg wäre je Betriebsart: Kühlen gemessen,
            # Heizen aus dem Modus nachgereicht. Er ist beim Durchspielen der
            # Varianten durchgefallen — dann steht in **einem** Balken die
            # eine Hälfte aus einem Zähler und die andere aus einer Rechnung,
            # während `wp_modus_gemessen` für beide „gemessen" sagt. Ein
            # halbwahres Etikett ist schlechter als eine fehlende Zahl
            # (ADR-002/P4). Wer Kühlen misst und Heizen nicht, sieht Heizen
            # deshalb nicht in dieser Zeile — nicht als 0 mit falscher
            # Herkunft. ⭐ N-766: gemessene Summanden (`strom_heizen_kwh`,
            # `strom_warmwasser_kwh` bei getrennter Strommessung) SIND Zähler
            # und werden im gemessenen Zweig mitgelesen — dann ist der ganze
            # Balken gemessen, die Regel bleibt gewahrt.
            #
            # Zugleich ist es die Regel, die `monats_fakten` für den
            # *gerechneten* Split ohnehin schon anwendet (`hat_gemessene_
            # betriebsart` sperrt ihn je Gerät). Beide Wege sagen jetzt
            # dasselbe, statt sich je nach Fläche zu unterscheiden.
            wp_modus_strom_heizen=_modus.heizen_kwh,
            wp_modus_strom_kuehlen=_modus.kuehlen_kwh,
            wp_modus_strom_warmwasser=_modus.warmwasser_kwh,
            wp_modus_strom_lueften=_modus.lueften_kwh,
            wp_modus_strom_entfeuchten=_modus.entfeuchten_kwh,
            # SOLL-§9-E7/Option A: **abgezogen wird nur, was im Nenner steht.**
            # Die Regel liegt im Layer, nicht hier — sie gilt für DIESES Gerät,
            # und genau deshalb fällt die Entscheidung in dieser Zeile und nicht
            # in der Anlagen-Summe (Mischanlagen).
            # ⛔ **die STUFE dieser Zeile, nicht das Kennzeichen** (N-462,
            # 13.09.2026): Das Kennzeichen sagt nichts darüber, WELCHE Menge
            # `wp_strom_aufteilung` für diese Zeile gewählt hat. Ist es der
            # Gesamtzähler, steckt der Kühlstrom darin und muss abgezogen
            # werden — sonst zeigt dasselbe Gerät mit denselben Zählern 3,0
            # statt 3,75, allein weil ein Schalter gesetzt ist. `wp_hat_split`
            # unten bleibt das Kennzeichen: es beantwortet die ANDERE Frage
            # („liegt der Strom getrennt je Funktion vor?").
            # ⚠ Seit WK-16d ist der Gesamtzähler auch neben einer
            # **vollständigen** Achse die Menge — der Abzug folgt mit, weil er
            # dieselbe Antwort liest und keine eigene bildet (N-450).
            wp_modus_strom_funktionsfremd_abzug=funktionsfremd_abzug_kwh(
                _modus, hat_split=_strom.stufe == "fein",
            ),
            wp_nutzenergie_kuehlen=(
                betriebsart_nutzenergie_kwh(data, _KUEHLEN) or 0.0
            ),
            # R-C (N-398): dieselbe Lesetuer, die andere Frage — die zwei
            # Betriebsarten OHNE Kennzahl. Ueber den Layer-SoT, nicht ueber
            # zwei Direktaufrufe daneben (F-56).
            wp_nutzenergie_lueften=_nutz.lueften_kwh,
            wp_nutzenergie_entfeuchten=_nutz.entfeuchten_kwh,
            wp_modus_abdeckung_h=_f(data, MODUS_ABDECKUNG_FELD),
            wp_modus_gemessen=_gemessen,
            wp_modus_herkunft=herkunft_je_betriebsart(_modus),
            wp_modus_strom_bezug=(
                _strom.menge_kwh
                if (_f(data, MODUS_ABDECKUNG_FELD) > 0 or _gemessen) else 0.0
            ),
            # Ist die Heizwärme abgeleitet, ist der abgeleitete Anteil die
            # ganze Heizwärme dieser Zeile — es gibt keine Mischung je Zeile.
            # B1 (05.09.2026): dasselbe für die Warmwasser-Wärme — der
            # Vorschlag im Monatsabschluss kann seit B1 auch sie schätzen
            # (`strom_warmwasser_kwh × JAZ`), und ein abgeleiteter Teil sperrt
            # die Arbeitszahl (`jaz_belastbar`), egal in welcher Funktion er sitzt.
            wp_waerme_abgeleitet=(
                (heizung if heizwaerme_ist_abgeleitet(source_provenance) else 0.0)
                + (warmwasser if warmwasser_ist_abgeleitet(source_provenance) else 0.0)
            ),
            wp_abgrenzung=abgrenzung_stoerung(params),
            wp_heizstab=_f(data, "heizstab_strom_kwh"),
            wp_heizstab_gemessen=_hat(data, "heizstab_strom_kwh"),
            wp_netz_eigener_tarif=_f(data, NETZBEZUG_EIGENER_TARIF_FELD),
            wp_netz_eigener_tarif_gemessen=_hat(data, NETZBEZUG_EIGENER_TARIF_FELD),
        )

    if typ == "e-auto":
        return ImdTypBeitrag(
            typ=typ,
            eauto_km=_f(data, "km_gefahren"),
            eauto_verbrauch=_f(data, "verbrauch_kwh"),
            eauto_v2h=_f(data, "v2h_entladung_kwh"),
            eauto_ladung_pv_netz=_f(data, "ladung_pv_kwh") + _f(data, "ladung_netz_kwh"),
            # N-881 Teil 3: auch V2H — eine gespeicherte 0 ist 0 (Tabelle, Cockpit → Monat/Jahr im abgeschlossenen Monat).
            mengen_mit_wert=_mengen_mit_wert(data, {"eauto_km": ("km_gefahren",), "eauto_verbrauch": ("verbrauch_kwh",),
                                                    "eauto_v2h": ("v2h_entladung_kwh",)}),
        )

    if typ == "wallbox":
        return ImdTypBeitrag(
            typ=typ,
            wallbox_ladung=_f(data, "ladung_kwh"),
            # N-771 F11: mit gemessenem Netzbezug zum Wallbox-Tarif ist die PV-Ladung Ladung − N (der Zähler schlägt evcc).
            wallbox_ladung_pv=(_zaehler[0] if (_zaehler := netzladung_des_zaehlers(data, _f(data, "ladung_kwh")))
                               is not None else _f(data, "ladung_pv_kwh")),
            wallbox_netz_eigener_tarif=_f(data, NETZBEZUG_EIGENER_TARIF_FELD),
            wallbox_netz_eigener_tarif_gemessen=_hat(data, NETZBEZUG_EIGENER_TARIF_FELD),
        )

    if typ == "sonstiges":
        params = getattr(inv, "parameter", None) or {}
        kategorie = params.get("kategorie", "")
        erzeugung = _f(data, "erzeugung_kwh")
        verbrauch = get_sonstiges_verbrauch_kwh(data)
        # C1d: Detail-Größen. Eigenverbrauch/Einspeisung gehören zur
        # Erzeugerseite, Bezug PV/Netz zur Verbraucherseite — sie werden
        # zusammen mit ihrer Hauptgröße stummgeschaltet, sonst trüge ein
        # Erzeuger einen Netzbezug, den seine eigene Zeile gar nicht ausweist.
        eigenverbrauch = _f(data, "eigenverbrauch_kwh")
        einspeisung = _f(data, "einspeisung_kwh")
        bezug_pv = _f(data, "bezug_pv_kwh")
        bezug_netz = _f(data, "bezug_netz_kwh")
        erloes_euro = _f(data, "einspeise_erloes_euro")
        # `is not None` statt truthy (CLAUDE.md, 0-Werte): eine gepflegte 0 ist
        # eine Aussage des Anwenders, kein fehlender Wert.
        hat_erloes = data.get("einspeise_erloes_euro") is not None
        abgabe = 0.0
        if ist_zaehler_kategorie(kategorie):
            # #377 — ein Zähler trägt **nichts** zur Energiebilanz bei, und das
            # steht hier ausdrücklich statt sich aus leeren Feldern zu ergeben.
            #
            # ⚠ **Der Unterschied ist nicht akademisch.** Ein neu angelegter
            # Zähler hat ohnehin keine Energiefelder — aber wer ein
            # BESTEHENDES *Sonstiges*-Gerät auf „Zähler" umstellt (etwa weil er
            # den Gasverbrauch bisher als Verbraucher gepflegt hat), trägt
            # seine alten `verbrauch_sonstig_kwh`-Zeilen weiter in der
            # IMD-Zeile. Ohne diesen Zweig liefen sie unverändert in
            # Hausverbrauch und Autarkie ein — die Kategorie sagte „kein
            # Strom", die Zahlen sagten weiter etwas anderes.
            erzeugung = verbrauch = 0.0
            eigenverbrauch = einspeisung = 0.0
            bezug_pv = bezug_netz = 0.0
            erloes_euro = 0.0
            hat_erloes = False
        elif ist_abgabe_kategorie(kategorie):
            # §9.2: das Gerät erzeugt nichts und verbraucht nichts — es gibt ab.
            # Ein „Erzeugung"-Wert (W-Integral des Übergabe-Wechselrichters) zählt
            # hier bewusst nicht mehr als Erzeugung hinter dem Zähler.
            abgabe = _f(data, "abgabe_kwh")
            erzeugung = verbrauch = 0.0
            eigenverbrauch = einspeisung = 0.0
            bezug_pv = bezug_netz = 0.0
        elif kategorie == "erzeuger":
            # N-667 (10.10.2026): dieselbe Ersatzgruppe wie der Tag (`sonstiges_feld_reihenfolge('erzeuger')`:
            # `erzeugung_kwh` vor `verbrauch_sonstig_kwh` vor `verbrauch_kwh`, ein Wert je Gerät). Trägt die Zeile
            # KEIN `erzeugung_kwh`, ist das Ersatzfeld die Erzeugung — bis dahin las der Monat nur `erzeugung_kwh`
            # und stand bei 0, während der laufende Monat (aus den Tagen) den Wert zeigte. Eine gepflegte 0 in
            # `erzeugung_kwh` bleibt 0 (`is None`, nicht truthy).
            if data.get("erzeugung_kwh") is None:
                erzeugung = verbrauch
            verbrauch = 0.0
            bezug_pv = bezug_netz = 0.0
        elif kategorie == "verbraucher":
            erzeugung = 0.0
            eigenverbrauch = einspeisung = 0.0
            # Ein Verbraucher speist nicht ein und hat deshalb auch keinen
            # Einspeise-Erlös — dieselbe Stummschaltung wie oben (C1d).
            erloes_euro = 0.0
            hat_erloes = False
        # sonst (leere Kategorie): beide Werte mitnehmen (Site-3-Verhalten)
        return ImdTypBeitrag(
            typ=typ,
            sonstiges_erzeugung=erzeugung,
            sonstiges_verbrauch=verbrauch,
            sonstiges_eigenverbrauch=eigenverbrauch,
            sonstiges_einspeisung=einspeisung,
            sonstiges_bezug_pv=bezug_pv,
            sonstiges_bezug_netz=bezug_netz,
            sonstiges_einspeise_erloes_euro=erloes_euro,
            hat_einspeise_erloes=hat_erloes,
            sonstiges_abgabe=abgabe,
            mengen_mit_wert=_sonstiges_mengen_mit_wert(data, kategorie),
        )

    return ImdTypBeitrag(typ=typ)
