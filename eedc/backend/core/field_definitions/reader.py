"""Lesetueren auf das `verbrauch_daten`-JSON (`get_*_kwh`).
"""
# Reiner Umzug aus `core/field_definitions.py` (18.09.2026, Vorlage 3 des Refactorings grosser
# Dateien): Code 1:1 uebernommen, kein Verhaltenswechsel. Die Fassade `__init__.py` exportiert
# alle Namen weiter, die Aufrufer und Tests bisher aus dem Modul importierten.

from typing import Mapping, Optional
from backend.core.field_definitions.auswahl import (
    ist_abgabe_kategorie, ist_gepflegte_sonstiges_kategorie, ist_zaehler_kategorie,
)
from backend.core.field_definitions.bedingungen import groesse_gibt_es_am_geraet
from backend.core.field_definitions.registry import INVESTITION_FELDER


# =============================================================================
# Reader-Helper für `verbrauch_daten`-JSON
#
# Drift-Audit Domäne F: bisher waren 27+ Aufrufer mit Mustern wie
# `data.get("a", 0) or data.get("b", 0)` über das Repo verstreut. Bei
# Schema-Drift (alter Key bleibt in Daten, neuer Key fehlt) führte das
# zu inkonsistentem Verhalten zwischen Endpoints.
#
# Diese Helper sind die SoT für PV/WP/E-Auto/Speicher-Energiewerte. Bei
# künftigen Schema-Wechseln nur hier anpassen.
# =============================================================================

def get_pv_erzeugung_kwh(data: dict) -> float:
    """PV-Modul- oder BKW-Erzeugung. Liest `pv_erzeugung_kwh` (kanonisch),
    Legacy-Fallback `erzeugung_kwh`.
    """
    if not data:
        return 0.0
    return float(data.get("pv_erzeugung_kwh") or data.get("erzeugung_kwh") or 0)

def get_wp_heizenergie_kwh(data: dict) -> float:
    """Wärmepumpen-Heizenergie (nicht Warmwasser).
    Liest `heizenergie_kwh` (kanonisch), Legacy-Fallback `heizung_kwh`.
    """
    if not data:
        return 0.0
    return float(data.get("heizenergie_kwh") or data.get("heizung_kwh") or 0)

def get_wp_warmwasser_kwh(data: dict, params: Optional[dict] = None) -> float:
    """Abgegebene Warmwasser-Wärme einer Wärmepumpe — **die eine Lesetür**.

    Spiegelbild zu `get_wp_heizenergie_kwh`, mit einem Zusatz: Es fragt die
    Registry, ob **dieses Gerät die Größe überhaupt hat**
    (`groesse_gibt_es_am_geraet`). Eine Split-Klimaanlage hat keinen
    Warmwasserkreis; ein dort gespeicherter Wert ist keine Wärme dieses Geräts
    und darf in keiner Summe erscheinen, die eine Abgabe behauptet.

    ⭐ **N-379 — warum es diese Funktion gibt.** N-304 hat das Feld am
    22.08.2026 aus der **Erfassung** genommen und im Docstring seiner Probe den
    Schaden wörtlich benannt: *„Ein an einer Luft-Luft-Anlage gepflegter
    Warmwasser-Wert erzeugt eine Ersparnis für Wärme, die das Gerät nie erzeugt
    hat."* Für **bereits gespeicherte** Werte galt das weiter, denn elf
    Faltstellen in sechs Dateien lasen `warmwasser_kwh` roh aus
    `verbrauch_daten` — Hub, Cockpit → Monat, Aussichten, HA-Export und der
    Gas-/CO₂-Vergleich. Gemeldet von dietmar1968 (T89667 #295): 889 kWh
    „Warmwasser" an seiner Klimaanlage, daraus „Ersparnis vs. Gas 38 €" und
    „CO₂-Ersparnis −112 kg".

    ⚠ **Vierte Runde der #236-Folgewellen-Klasse.** `ist-waerme-klima.md` §W-12
    nennt N-304 selbst die dritte: *ein Filter auf einer Schicht reicht nicht,
    wenn mehrere Pfade dieselbe Größe lesen.* Deshalb eine Tür statt fünf
    Pflaster — wer eine sechste Read-Site baut, liest hier.

    ⛔ **Der gespeicherte Wert bleibt** (keine Migration): eedc weiß nicht, was
    er ist, nur dass er an diesem Gerät keine Warmwasser-Wärme sein kann. Der
    Daten-Checker benennt ihn und nennt seinen Platz.

    ⛔ **Ohne `params` verhält sie sich wie der Rohzugriff.** Das ist kein
    Schlupfloch, sondern die Lage der Aufrufer, die keine Investition zur Hand
    haben (Import-/Schreibpfade); sie sollen nichts filtern.
    """
    if not data:
        return 0.0
    if params is not None and not groesse_gibt_es_am_geraet(
        "waermepumpe", "warmwasser_kwh", params
    ):
        return 0.0
    return float(data.get("warmwasser_kwh") or 0)

def hat_wp_warmwasser_wert(data: dict, params: Optional[dict] = None) -> bool:
    """Trägt diese Monatszeile überhaupt einen Warmwasser-Wert? — **Anwesenheit,
    nicht Menge.**

    Schwester von `get_wp_warmwasser_kwh` mit derselben Geräte-Bedingung, aber
    der anderen Frage. Die Lesetür liefert `float` und macht aus einem fehlenden
    Wert eine 0 (`data.get(...) or 0`) — für eine Summe ist das richtig, für die
    Frage *„wurde hier je etwas gemessen?"* nicht: Eine **gepflegte** 0 ist eine
    Messung, ein fehlender Eintrag ist eine Leerstelle, und beide kämen als
    `0.0` zurück. Das ist die `is not None`-Regel aus `CLAUDE.md`, hier als
    eigene Tür statt als Rohzugriff daneben.

    ⭐ **Wofür sie gebraucht wird (8ear, #404):** SOLL Wärme/Klima §3.2a **R1**
    sagt *„was ein Gerät liefern kann, sagt der zugeordnete Zähler, nicht seine
    Bauart — wer keinen zuordnet, sieht die Achse nicht."* Die Warmwasser-Achse
    im Komponenten-Hub hing bis dahin allein an der Bauart
    (`groesse_gibt_es_am_geraet`) und stand deshalb an **jeder** Luft-Wasser-WP,
    auch an einer, die nachweislich nie Warmwasser gemessen hat — dauerhaft auf
    Null, samt Balken, Spalte und Legendeneintrag.

    ⛔ **Sie ersetzt `groesse_gibt_es_am_geraet` NICHT, sie ergänzt es.** Die
    Bauart-Frage bleibt die härtere: Eine Split-Klimaanlage hat keinen
    Warmwasserkreis, dort zählt ein gespeicherter Wert auch dann nicht, wenn er
    dasteht (N-379). Diese Funktion trägt die weichere Hälfte und darf nur
    **zusätzlich** geprüft werden, nie an ihrer Stelle.

    ⚠ **Und sie entscheidet nur über die ANZEIGE einer Achse, nie über eine
    Kennzahl je Monatszeile.** Eine Arbeitszahl fragt, ob das Gerät die Größe
    hat — nicht, ob ein anderer Monat sie trug.
    """
    if not data:
        return False
    if params is not None and not groesse_gibt_es_am_geraet(
        "waermepumpe", "warmwasser_kwh", params
    ):
        return False
    return data.get("warmwasser_kwh") is not None

def get_eauto_ladung_kwh(data: dict) -> float:
    """E-Auto- oder Wallbox-Gesamtladung in kWh — **nur** `ladung_kwh`.

    ⛔ **Hier stand bis 25.09.2026 ein Ersatz: `ladung_kwh or verbrauch_kwh`** (N-555).
    Am E-Auto ist `verbrauch_kwh` der **Fahrverbrauch**, keine Ladung; der Ersatz
    stammte aus der Zeit vor der Schlüssel-Migration (v3.25.8), als die Wallbox ihre
    Ladung noch unter `verbrauch_kwh` führte. Er setzte den Fahrverbrauch still als
    Heimladung ein — auch neben einer Wallbox, die gemessen 0 kWh geladen hatte, und
    gleich neun Aufrufer weit. Die Schätzung aus dem Fahrverbrauch gibt es weiter,
    aber nur noch **ausdrücklich** und an **einer** Stelle:
    `services/eauto_wirtschaftlichkeit.entscheide_emob_heimladung` (Konzept
    Heimladung/Fahrverbrauch, Regel 1 + 6). Eine Wallbox trägt kein `verbrauch_kwh`
    mehr (die Startroutine benennt es um), für sie ändert sich nichts.
    """
    if not data:
        return 0.0
    return float(data.get("ladung_kwh") or 0)

def get_speicher_netzladung_kwh(data: dict) -> float:
    """Speicher-Netzladung (Arbitrage). Liest `ladung_netz_kwh` (kanonisch),
    Legacy-Fallback `speicher_ladung_netz_kwh`.
    """
    if not data:
        return 0.0
    return float(data.get("ladung_netz_kwh") or data.get("speicher_ladung_netz_kwh") or 0)

#: N-771 F11: das Feld «Netzbezug zum Wallbox-Tarif» (an der Wärmepumpe derselbe Name, dort «… zum WP-Tarif»).
NETZBEZUG_EIGENER_TARIF_FELD = "netzbezug_eigener_tarif_kwh"


class ZeileImZuordnungsmonat(dict):
    """N-771 Rest 1 (E6, 31.10.2026): eine Wallbox-Zeile im **Zuordnungsmonat** ihres Felds «Netzbezug zum
    Wallbox-Tarif» — dem Kalendermonat, in dem der Kanal des Felds beginnt (F10, ``kanal/netzanteil_leser``). Eine
    **Kopie** der Zeile (Inhalt unverändert, das Feld bleibt stehen), die die Auskunft des Lesers trägt; gebildet nur von
    ``netzanteil_leser.mit_zuordnungsauskunft`` (EINE Stelle kennt die Zuordnungsmonate je Gerät). Sie reist durch jede
    Liste und jeden Pool, die eine Zeile weiterreichen, ohne deren Signatur zu ändern, und ``netzladung_des_zaehlers``
    liest die Auskunft daran (Parameter ``zuordnungsmonat``, Vorgabe: der Typ der Zeile). In die Datenbank gelangt sie nie
    anders als ein gewöhnliches ``dict`` mit demselben Inhalt."""

    __slots__ = ()


def ist_zuordnungsmonat(data: Optional[Mapping]) -> bool:
    """Trägt die Zeile die Auskunft «Zuordnungsmonat des Felds» (``ZeileImZuordnungsmonat``)?"""
    return isinstance(data, ZeileImZuordnungsmonat)


def kopie_der_zeile(data: Mapping) -> dict:
    """Eine änderbare Kopie der Zeile, die die Auskunft behält (Lesezeit-Anreicherung, ``emob_ladeanteil``)."""
    return ZeileImZuordnungsmonat(data) if ist_zuordnungsmonat(data) else dict(data)


def misst_netz_zaehler(data: Optional[Mapping]) -> bool:
    """Gilt an dieser Wallbox-Zeile der **Netzbezug zum Wallbox-Tarif** als ihre Netzladung (F11)? — das Feld ist
    erfasst und die Zeile liegt nicht im Zuordnungsmonat des Felds (Rest 1). Die Frage aller Leser, die eine Zeile als
    «aufgeteilt» erkennen (``emob_ladeanteil``) oder die Herkunft nennen (Cockpit-Herleitung)."""
    return bool(data) and data.get(NETZBEZUG_EIGENER_TARIF_FELD) is not None and not ist_zuordnungsmonat(data)


def hat_pv_aufteilung(data: Optional[Mapping]) -> bool:
    """Trägt die Ladezeile eine Aufteilung — «PV» oder «Netz» (auch 0) oder den Zähler «Netzbezug zum Wallbox-Tarif»
    (``misst_netz_zaehler``)? Die eine Frage hinter «erfasste 0 gegen kein Wert» (N-878, ``docs/EMOBILITAET.md`` §4.4):
    eine Zeile mit Ladung und Aufteilung hat einen PV-Wert (an einer angereicherten Zeile auch den abgeleiteten), eine
    Zeile mit Ladung ohne Aufteilung keinen — ihr PV-Teil 0 ist dann «kein Wert», nicht 0 %. Gelesen von
    ``emob_ladeanteil._zeile_ohne_aufteilung`` (wann abgeleitet wird) und ``summiere_emob_quelle`` (welche Ladung einen
    PV-Wert trägt)."""
    if not data:
        return False
    return (data.get("ladung_pv_kwh") is not None or data.get("ladung_netz_kwh") is not None
            or misst_netz_zaehler(data))


def netzladung_des_zaehlers(
    data: Optional[Mapping], total_kwh: float | None = None, *, zuordnungsmonat: Optional[bool] = None,
) -> tuple[float, float] | None:
    """N-771 F11 (Entscheid Gernot 31.10.2026): ``(pv, netz)`` einer Wallbox-Zeile, die den **Netzbezug zum
    Wallbox-Tarif** misst — dann IST er die Netzladung der Zeile, auch gegen einen gepflegten evcc-Wert
    (``ladung_pv_kwh``/``ladung_netz_kwh``): der Zähler des Versorgers misst die Menge, die zum Wallbox-Tarif bezahlt wird.
    Netz = N auf ``[0, Ladung]`` geklemmt (Trias geschlossen), PV = Ladung − Netz. ``None`` ohne das Feld — dann gilt
    die bisherige Regel (evcc-Wert bzw. Gesamt − PV). Vorrang der Netzladung für Geld: *Zähler des Versorgers* →
    *evcc-Regel* → *eedc-Tagesquote* (``emob_ladeanteil``, nur Zeilen ohne Aufteilung).

    ⭐ **N-771 Rest 1 (E6): dieselbe F10-Regel wie die Stromrechnung, je Gerät.** Im Zuordnungsmonat des Felds
    (``zuordnungsmonat``; ohne Angabe die Auskunft der Zeile, ``ZeileImZuordnungsmonat``) ist der Monatswert eine
    Teilmenge — er gilt an DIESER Zeile nicht, ``None``: es greift die bisherige Regel. Bis dahin trug die Zeile den
    Teilwert als Netzladung weiter (Netzladung zu klein, PV-Ladung zu groß), während die Stromrechnung den Monat schon
    als nicht gemessen nahm (``monats_fakten/laden._zuordnungsmonate_nicht_gemessen``).

    ⚠ Die zweite Klemme der Stromrechnung (N_wb ≤ Netzbezug − N_wp, ``klemme_netzanteil``) gilt hier NICHT — die
    E-Mob-Zeile behält N_wb bis zur Ladung; der Daten-Checker nennt den Monat (Nachtrag Master 31.10.2026)."""
    if not data or data.get(NETZBEZUG_EIGENER_TARIF_FELD) is None:
        return None
    if ist_zuordnungsmonat(data) if zuordnungsmonat is None else zuordnungsmonat:
        return None
    if total_kwh is None:
        total_kwh = get_eauto_ladung_kwh(data)
    netz = max(0.0, min(float(data[NETZBEZUG_EIGENER_TARIF_FELD]), float(total_kwh)))
    return (float(total_kwh) - netz, netz)


def get_emob_pv_netz_kwh(data: dict, total_kwh: float | None = None) -> tuple[float, float]:
    """E-Mobilitäts-PV-/Netz-Anteil aus Wallbox-/E-Auto-Monatsdaten.

    Liest `ladung_pv_kwh` direkt. Für `ladung_netz_kwh`:
    - wenn als Key vorhanden → verwenden (auch 0 ist ein gültiger gepflegter Wert)
    - sonst aus Gesamt-Ladung ableiten: `netz = max(0, total - pv)`.

    Hintergrund #262 (junky84): der evcc-Portal-Import liefert pro Session nur
    `Energie (kWh)` + `Sonne (%)` und schreibt damit `ladung_kwh` + `ladung_pv_kwh`,
    aber kein `ladung_netz_kwh`. Pool-Max-Aggregationen, die nur diese beiden Keys
    direkt lasen, sahen Netz = 0 und damit PV-Anteil = 100 %.

    `total_kwh` darf vom Aufrufer übergeben werden, wenn die Gesamt-Ladung bereits
    via `get_eauto_ladung_kwh()` bestimmt wurde — spart eine zweite Lesung.

    ⛔ Ohne `total_kwh` ist die Gesamt-Ladung **nur** `ladung_kwh` — kein
    Fahrverbrauch (N-555, Begründung an `get_eauto_ladung_kwh`). Eine Zeile, die
    nur „Heim: PV" trägt, hat damit Netz 0 statt `Verbrauch − PV`.
    """
    if not data:
        return (0.0, 0.0)
    netz_zaehler = netzladung_des_zaehlers(data, total_kwh)
    if netz_zaehler is not None:
        return netz_zaehler
    pv = float(data.get("ladung_pv_kwh") or 0)
    if "ladung_netz_kwh" in data and data["ladung_netz_kwh"] is not None:
        return (pv, float(data["ladung_netz_kwh"]))
    if total_kwh is None:
        total_kwh = get_eauto_ladung_kwh(data)
    return (pv, max(0.0, total_kwh - pv))

# Die Verbrauchs-Felder eines *Sonstiges*-Geräts, in Präzedenz-Reihenfolge:
# `verbrauch_sonstig_kwh` ist der **kanonische** Registry-Name — so heißt der
# `sensor_mapping`-Key, und unter diesem Namen publiziert eedc auch sein
# MQTT-Topic. `verbrauch_kwh` ist der Legacy-Zwilling und bleibt nur lesbar
# (Altbestand im Mapping); er darf nie zusätzlich zählen, beide gehören
# derselben Either-Or-Gruppe an.
SONSTIGES_VERBRAUCH_FELDER: tuple[str, ...] = ("verbrauch_sonstig_kwh", "verbrauch_kwh")

def sonstiges_feld_reihenfolge(kategorie: str | None) -> tuple[str, ...]:
    """Energie-Felder eines *Sonstiges*-Geräts in **Präzedenz-Reihenfolge**.

    Ein solches Gerät hat entweder eine Erzeugung oder einen Verbrauch, nie
    beides — die gepflegte ``kategorie`` sagt, welches Feld führt. Wer keine
    gepflegt hat, wird als Verbraucher gelesen (dieselbe Lesart wie in den
    Schreibpfaden, siehe ``berechnungen.energie.sonstiges_richtung``).

    **Warum das eine Funktion ist (N-259).** Dieselbe Reihenfolge stand am
    16.08.2026 an **drei** Stellen handgeschrieben — und ein einziger
    abweichender Name hat gereicht, damit eedc ein MQTT-Topic **selbst
    publizierte und beim Einlesen wieder verwarf**: Der Snapshot suchte
    ``verbrauch_kwh``, die Zuordnungsfläche schrieb ``verbrauch_sonstig_kwh``.
    Der Monat kam trotzdem an (dieser Getter liest beide), der Tageswert nicht —
    es sah nach „Wert fehlt" aus statt nach „Feld wird nirgends gefunden".
    Eine vierte Kopie wäre dieselbe Wette noch einmal.

    ⚠ **Ein Zähler liefert `()` — und das ist kein Sonderfall, sondern die
    Antwort auf die gestellte Frage** (#377): Diese Funktion nennt die
    **Energie**-Felder eines Geräts, und ein Gaszähler hat keine. Ohne den
    leeren Rückgabewert liefe der Fallback in Zeile darunter, und der Snapshot
    suchte am Gaszähler nach `verbrauch_sonstig_kwh` — die N-259-Klasse in der
    Gegenrichtung: nicht ein falscher Name, sondern ein Feld, das es an diesem
    Gerät gar nicht geben darf.
    """
    if ist_zaehler_kategorie(kategorie):
        return ()
    if ist_abgabe_kategorie(kategorie):
        return ("abgabe_kwh",)
    if kategorie == "erzeuger":
        return ("erzeugung_kwh", *SONSTIGES_VERBRAUCH_FELDER)
    return (*SONSTIGES_VERBRAUCH_FELDER, "erzeugung_kwh")

# Die Felder, die der **Monatszweig** (`core/berechnungen/imd_monatsaggregat.py::imd_typ_beitrag`, Zweig
# `sonstiges`) je Kategorie behält — der dritte Lesepfad neben der Feldliste der Kategorie und
# `sonstiges_feld_reihenfolge` (Tag). Eine gepflegte Kategorie ohne eigene Weiche dort (heute `speicher`) läuft in den
# Site-3-Zweig «alles mitnehmen» (`_SONSTIGES_MONAT_OHNE_WEICHE`). Abgeschrieben, nicht abgeleitet: der Layer importiert
# diese Fassade, nicht umgekehrt — deshalb hält `test_n789_sonstiges_totes_feld.py` beide Seiten gegeneinander.
_SONSTIGES_MONAT_FELDER: dict[str, tuple[str, ...]] = {
    "zaehler": (),
    "abgabe": ("abgabe_kwh", "einspeise_erloes_euro"),
    "erzeuger": ("erzeugung_kwh", *SONSTIGES_VERBRAUCH_FELDER, "eigenverbrauch_kwh", "einspeisung_kwh",
                 "einspeise_erloes_euro"),
    "verbraucher": (*SONSTIGES_VERBRAUCH_FELDER, "bezug_pv_kwh", "bezug_netz_kwh"),
}
_SONSTIGES_MONAT_OHNE_WEICHE: tuple[str, ...] = (
    "erzeugung_kwh", *SONSTIGES_VERBRAUCH_FELDER, "eigenverbrauch_kwh", "einspeisung_kwh",
    "bezug_pv_kwh", "bezug_netz_kwh", "einspeise_erloes_euro",
)

#: Jedes Feld, das ein *Sonstiges*-Gerät überhaupt tragen kann (Vereinigung der Kategorie-Listen, der Ersatzgruppe
#: und der Monatszweige). Ein Feld außerhalb ist **unbekannt** und gilt als vorhanden (fail-open, wie
#: `groesse_gibt_es_am_geraet`).
SONSTIGES_FELDER_BEKANNT: frozenset[str] = frozenset(
    {f["feld"] for liste in INVESTITION_FELDER["sonstiges"].values() for f in liste}
    | set(SONSTIGES_VERBRAUCH_FELDER)
    | {f for felder in _SONSTIGES_MONAT_FELDER.values() for f in felder}
    | set(_SONSTIGES_MONAT_OHNE_WEICHE)
)

def sonstiges_gelesene_felder(kategorie: str | None) -> Optional[frozenset[str]]:
    """Welche Felder liest **irgendein** Pfad an einem *Sonstiges*-Gerät dieser Kategorie? (N-789, #443)

    Der eine Ort für die Antwort: Feldliste der Kategorie (Monatsabschluss, Zählerstand-Pfad) ∪
    `sonstiges_feld_reihenfolge` (Tag) ∪ die Felder, die der Monatszweig behält (`_SONSTIGES_MONAT_FELDER`).
    **Maßstab ist der Lesepfad, nicht die Feldliste:** der Erzeuger liest `verbrauch_sonstig_kwh`/`verbrauch_kwh`
    als Ersatz (N-667), Abgabe und Erzeuger lesen `einspeise_erloes_euro` — diese Felder sind lebendig, auch wo die
    Liste sie nicht anbietet.

    ``None`` heißt «alles wird gelesen»: ohne gepflegte Kategorie nimmt der Monat beide Richtungen mit (Site-3).
    """
    if not ist_gepflegte_sonstiges_kategorie(kategorie):
        return None
    return frozenset(
        {f["feld"] for f in INVESTITION_FELDER["sonstiges"][kategorie]}
        | set(sonstiges_feld_reihenfolge(kategorie))
        | set(_SONSTIGES_MONAT_FELDER.get(kategorie, _SONSTIGES_MONAT_OHNE_WEICHE))
    )

def sonstiges_feld_wird_gelesen(feld: str, parameter: Optional[dict]) -> bool:
    """Die *Sonstiges*-Antwort von `groesse_gibt_es_am_geraet`: ``False`` genau dann, wenn die Kategorie gepflegt
    ist und kein Pfad das (bekannte) Feld liest — siehe `sonstiges_gelesene_felder`."""
    kategorie = parameter.get("kategorie") if isinstance(parameter, dict) else None
    gelesen = sonstiges_gelesene_felder(kategorie)
    if gelesen is None or feld not in SONSTIGES_FELDER_BEKANNT:
        return True
    return feld in gelesen

def get_sonstiges_verbrauch_kwh(data: dict) -> float:
    """Sonstiges-Verbraucher-Energie. Liest `verbrauch_sonstig_kwh` (kanonisch),
    Legacy-Fallback `verbrauch_kwh` — Reihenfolge aus
    `SONSTIGES_VERBRAUCH_FELDER`, damit sie nicht neben dem SoT driftet.
    """
    if not data:
        return 0.0
    for feld in SONSTIGES_VERBRAUCH_FELDER:
        wert = data.get(feld)
        if wert:
            return float(wert)
    return 0.0

#: Altbestand-Schlüssel eines *Sonstiges*-Speichers (Ladung, Entladung) — nur noch lesbar als Rückfall. Die Registry
#: (`registry.py`, Kategorie `speicher`, «diese Feldnamen sind bindend») und die Monats-Fakten (`imd_typ_beitrag`)
#: führen die Ladung unter `verbrauch_sonstig_kwh` (`SONSTIGES_VERBRAUCH_FELDER`), die Entladung unter `erzeugung_kwh`.
SONSTIGES_SPEICHER_ALT_FELDER: tuple[str, str] = ("ladung_kwh", "entladung_kwh")

def get_sonstiges_speicher_kwh(data: dict) -> tuple[float, float]:
    """Ladung und Entladung eines *Sonstiges*-Speichers in kWh — der eine Ort für die Feldwahl.

    Registry-Felder zuerst (Ladung über `get_sonstiges_verbrauch_kwh`, dieselbe Lesart wie die Monats-Fakten;
    Entladung `erzeugung_kwh`); trägt die Zeile keines davon, die Altbestand-Schlüssel `ladung_kwh`/`entladung_kwh`.
    Trägt sie beide, gewinnt das Registry-Feld — auch eine gepflegte 0 (`is not None`).
    """
    if not data:
        return 0.0, 0.0
    alt_ladung, alt_entladung = SONSTIGES_SPEICHER_ALT_FELDER
    if any(data.get(f) is not None for f in SONSTIGES_VERBRAUCH_FELDER):
        ladung = get_sonstiges_verbrauch_kwh(data)
    else:
        ladung = float(data.get(alt_ladung) or 0.0)
    entladung = data.get("erzeugung_kwh")
    if entladung is None:
        entladung = data.get(alt_entladung)
    return ladung, float(entladung or 0.0)
