"""Welche Zeile der ROI-Auswertung eedc nicht bewertet — der Grund und der Befund, der ihn nennt.

**Eine Regel, zwei Leser.** Die ROI-Route (``api/routes/investitionen/roi_standalone.py``) zeigt an einer nicht
bewerteten Zeile «—» und das Symbol «siehe Daten-Checker»; den Grund nennt der Daten-Checker
(``services/daten_checker/roi_bewertung.py``). Beide fragen ``nicht_bewertet`` — dieselbe Bedingung, derselbe Text.

**Welcher Befund.** Meldet der Daten-Checker den Grund schon an einem Pflichtfeld des Geräts, zeigt der Verweis dorthin;
sonst nennt ihn ``roi_nicht_bewertet``. Die Pflichtfelder prüft der Daten-Checker nur an Geräten, die heute in Betrieb
sind — an einem stillgelegten oder künftigen Gerät ist es deshalb immer ``roi_nicht_bewertet``.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Iterable, Optional

from backend.core.berechnungen import ersetzt_keine_heizung
from backend.core.berechnungen.investitions_jahresertrag import jahresertrag_posten
from backend.core.field_definitions import URTEIL_GILT, feld_urteil, ist_abgabe_kategorie, ist_zaehler_kategorie
from backend.core.investition_kennwerte import get_speicher_nutzbare_kapazitaet_kwh
from backend.core.investition_parameter import (
    PARAM_E_AUTO,
    PARAM_WAERMEPUMPE,
    PARAM_WAERMEPUMPE_DEFAULTS,
    ist_dienstlich,
    ist_gastfahrzeug,
    ist_plug_in_hybrid,
)
from backend.models.investition import InvestitionTyp
from backend.utils.investition_value import param_zahl

#: Der Befund für jeden Grund, den kein anderer Befund nennt.
CODE = "roi_nicht_bewertet"

_GRUND_SPEICHER = (
    'Keine Kapazität gepflegt — ohne sie lässt sich die '
    'Ersparnis nicht abschätzen. Kapazität in der '
    'Investitionspflege nachtragen.'
)
_GRUND_ABGABE = (
    'Kein Erlös gepflegt — die abgegebenen Kilowattstunden '
    'tragen ohne ihn kein Geld: weder als Eigenverbrauch '
    'noch als Einspeisung, und eedc kennt deinen Satz '
    'nicht. Der Erlös lässt sich am Gerät monatlich als '
    '„Erlös (€)" pflegen; ersatzweise ein Jahresbetrag als '
    '„Ertrag/Jahr (€)" in der Investitionspflege.'
)
_GRUND_ERTRAGSFELD = (
    'Kein Ertrag/Jahr gepflegt — ohne ihn bewertet eedc diese '
    'Zeile nicht. Der Wert lässt sich in der Investitionspflege '
    'als „Ertrag/Jahr (€)" nachtragen.'
)
#: Ein Verbrauchszähler ohne gepflegten Ertrag: nichts fehlt, die Zeile bleibt mit Absicht ohne Bewertung. Derselbe Satz
#: steht am Verbrauchszähler im Komponenten-Hub (``investitionen/dashboard_sonstiges.py``).
GRUND_VERBRAUCHSZAEHLER = (
    "Ein Verbrauchszähler wird in eedc erfasst und angezeigt, aber "
    "nicht bewertet: Gas, Wasser oder Heizöl sind Haushaltskosten "
    "und gehören nicht in die Wirtschaftlichkeit der PV-Anlage."
)

#: Typen, deren Zeile eedc immer rechnet (Balkonkraftwerk) oder deren Zeile kein eigenes Urteil trägt (Wechselrichter
#: ohne PV-Module: Hinweis ohne ``nicht_bewertet``).
_OHNE_URTEIL = (InvestitionTyp.BALKONKRAFTWERK.value, InvestitionTyp.WECHSELRICHTER.value)


@dataclass(frozen=True)
class NichtBewertet:
    """Der Grund (Text der Zeile und des Befunds) und der Code des Befunds, der ihn nennt."""

    grund: str
    code: str


def nicht_bewertet(
    inv, *, fakten: Iterable, speicher_ist: Optional[Any] = None, heute: Optional[date] = None,
) -> Optional[NichtBewertet]:
    """Warum die Zeile dieser eigenständigen Investition nicht bewertet ist — ``None``, wenn sie es ist.

    Args:
        fakten: die Monats-Fakten der Anlage (Erlöse einer Abgabe an Dritte).
        speicher_ist: das IST-Aggregat des Speichers — mit ihm rechnet eedc auch ohne gepflegte Kapazität.
        heute: Stichtag, ob das Gerät in Betrieb ist.
    """
    params = inv.parameter or {}
    if inv.typ in _OHNE_URTEIL:
        return None
    if inv.typ == InvestitionTyp.SPEICHER.value:
        if speicher_ist is not None or get_speicher_nutzbare_kapazitaet_kwh(inv) is not None:
            return None
        grund, code = _GRUND_SPEICHER, "speicher_kapazitaet_fehlt"
    elif inv.typ == InvestitionTyp.E_AUTO.value:
        grund, code = eauto_nicht_bewertbar(params), _code_eauto(params)
    elif inv.typ == InvestitionTyp.WAERMEPUMPE.value:
        grund, code = wp_nicht_bewertbar(params), _code_wp(params)
    elif jahresertrag_posten(inv, fakten) is None:
        kategorie = params.get('kategorie')
        grund = (_GRUND_ABGABE if ist_abgabe_kategorie(kategorie)
                 else GRUND_VERBRAUCHSZAEHLER if ist_zaehler_kategorie(kategorie) else _GRUND_ERTRAGSFELD)
        code = CODE
    else:
        return None
    if grund is None:
        return None
    return NichtBewertet(grund, code if inv.ist_aktiv_an(heute or date.today()) else CODE)


def _code_eauto(params: dict) -> str:
    """Der Befund «Fahrleistung/Verbrauch fehlt» meldet nur, wenn beide Angaben leer sind; nach Dienstwagen und
    Gastfahrzeug fragt er nicht."""
    beide_leer = (not params.get(PARAM_E_AUTO["JAHRESFAHRLEISTUNG_KM"])
                  and not params.get(PARAM_E_AUTO["VERBRAUCH_KWH_100KM"]))
    if beide_leer and not ist_dienstlich(params) and not ist_gastfahrzeug(params):
        return "eauto_fahrleistung_fehlt"
    return CODE


def _code_wp(params: dict) -> str:
    """Die Befunde zum fehlenden Bedarf fragen nach der Achse, die das Gerät hat — nicht bei «Kein Vergleich»."""
    if (ersetzt_keine_heizung(params.get(PARAM_WAERMEPUMPE["ALTER_ENERGIETRAEGER"]))
            or params.get(PARAM_WAERMEPUMPE["WAERMEBEDARF_KWH"])):
        return CODE
    if achse_gilt(params, "heizenergie_kwh"):
        return CODE if params.get(PARAM_WAERMEPUMPE["HEIZWAERMEBEDARF_KWH"]) else "wp_heizwaermebedarf_fehlt"
    if achse_gilt(params, "warmwasser_kwh") and not params.get(PARAM_WAERMEPUMPE["WARMWASSERBEDARF_KWH"]):
        return "wp_warmwasserbedarf_fehlt"
    return CODE


def eauto_nicht_bewertbar(params: dict) -> Optional[str]:
    """Der Grund, aus dem ein E-Auto keine Prognose bekommt (E-7, E-15, E-19 Satz 6) — sonst ``None``.

    E-8: der Dienstwagen zuerst. Seine Kosten bleiben in der Zeile und im Kapitaleinsatz wie bei jeder nicht bewerteten
    Zeile."""
    if ist_dienstlich(params):
        return 'Dienstwagen: die Ersparnis gehört nicht dem Haushalt'
    if ist_gastfahrzeug(params):
        return 'Gastfahrzeug: die Ladung gehört dem Gast — keine Ersparnis des Haushalts'
    if ist_plug_in_hybrid(params) and param_zahl(params, PARAM_E_AUTO["JAHRESFAHRLEISTUNG_KM"]) is None:
        return 'Plug-in-Hybrid ohne elektrische Jahresfahrleistung — keine Prognose'
    return None


def achse_gilt(params: dict, feld: str) -> bool:
    """Gilt diese Wärme-Achse am Gerät? — **die Registry antwortet, nie die Bauart.**

    WK-15c/R1 (ADR-002/P13). ``feld`` ist ``"heizenergie_kwh"`` (Heiz-Achse) oder
    ``"warmwasser_kwh"`` (Warmwasser-Achse); `URTEIL_GILT` heißt *uneingeschränkt
    vorhanden*. Eine **Brauchwasser**-WP hat keine Heiz-Achse (`!brauchwasser`,
    weich), eine **Split-Klimaanlage** keinen Warmwasserkreis (`!luft_luft`,
    hart — N-304).

    ⚠ **`feld_urteil` und nicht `groesse_gibt_es_am_geraet`** — das liefert an der
    Brauchwasser-WP `True`, weil die Bedingung dort weich ist („untypisch, nicht
    unmöglich": wer doch einen kleinen Heizkreis hat, darf seinen Zähler
    behalten). Für den **Lesepfad** einer gemessenen Menge ist das richtig; für
    die Frage, ob eine **geschätzte** Achse eine Geldzahl tragen darf, ist es zu
    weit. Dieselbe Trennlinie wie in `daten_checker/stammdaten.py` (WK-15b).
    """
    return feld_urteil("waermepumpe", feld, params) == URTEIL_GILT


def wp_nicht_bewertbar(params: dict) -> Optional[str]:
    """Warum lässt sich diese Wärmepumpe nicht gegen eine Altanlage rechnen?

    Gibt den Anzeige-Hinweis zurück (truthy) oder ``None``, wenn die Bewertung
    laufen darf. **Drei** Gründe, alle **gepflegt statt geraten** (N-88/F2b):

    1. **Es wurde nichts ersetzt.** Dann gibt es keinen Vergleichsgegenstand —
       unabhängig von der Bauart. Ein Neubau ohne Vorgängerheizung, eine
       Klimaanlage, die nur kühlt.
    2. **An den Achsen dieses Geräts steht nur die alte Vorbelegung**
       (12.000/3.000). Sie beschreibt ein Haus mit Heizung *und* Warmwasser;
       fehlt dem Gerät eine der beiden Achsen, ist sie keine Antwort, sondern
       eine offene Frage (WK-15c — der Absatz im Rumpf nennt die Messung).
    3. **Es ist kein Wärmebedarf gepflegt.** Die ROI-Zeile ist eine *Prognose*
       aus Bedarf × JAZ/COP, nicht die gemessene Ersparnis. Ohne Bedarf gäbe es
       nichts zu rechnen — bis 2026-08-16 sprang hier ein Default von 12.000 +
       3.000 kWh ein und erfand damit die Eingabe, die fehlte. **Ein Bedarf auf
       einer Achse, die es am Gerät nicht gibt, zählt dabei nicht mit.**

    ⚠ **Sichtbare Folge für Bestandsanlagen:** Eine Wärmepumpe, die nie über das
    Investitionsformular gespeichert wurde (Import, Setup-Wizard), trug bisher
    diese 12.000/3.000 stillschweigend und bekam daraus eine Zeile. Sie steht
    jetzt als „nicht bewertet" da, bis der Bedarf gepflegt ist. Das ist der
    Punkt: Die alte Zahl war keine Schätzung des Anwenders, sondern eine
    Behauptung von eedc.
    """
    if ersetzt_keine_heizung(params.get(PARAM_WAERMEPUMPE["ALTER_ENERGIETRAEGER"])):
        return (
            'Nicht bewertet: Für dieses Gerät ist beim Energieträger der Vergleichsheizung '
            '„Kein Vergleich" hinterlegt — es gibt also keine Heizung, gegen die sich '
            'eine Ersparnis rechnen ließe. Stromverbrauch, PV-Anteil und Kosten '
            'werden unverändert ausgewertet.'
        )
    # Bestandsschutz gegen den K-0b-Phantomwert, ohne Daten still zu ändern:
    # Das Investitionsformular hat die Vorbelegung 12.000/3.000 bis v4.0.6
    # MITGESPEICHERT, und seit K-0b sind die zwei Felder für Klimaanlagen
    # unsichtbar — der Anwender konnte den Wert seither weder sehen noch
    # korrigieren. Er als „gepflegt" zu lesen, gäbe genau diesen Geräten die
    # 1.100 €/Jahr zurück, die K-0b abgeschafft hat.
    #
    # Deshalb: exakt die unveränderte Vorbelegung an einer Luft-Luft-WP zählt
    # nicht als Antwort, sondern als offene Frage — Befund plus Weg heraus,
    # statt eine Migration, die rät ([[feedback_kein_grosser_heiler_knopf]]).
    # Wer wirklich damit heizt, trägt seinen echten Bedarf ein und bekommt die
    # Bewertung; wer nur kühlt, wählt „nichts ersetzt". Für klassische
    # Wärmepumpen bleibt die Vorbelegung eine brauchbare Schätzung und wird
    # unverändert gerechnet — dort war sie immer sichtbar und änderbar.
    # ⭐ **WK-15c: dieselbe Sperre, an der Achse statt an der Bauart.** Sie galt
    # bis zum 14.09.2026 nur für `luft_luft` — und ließ damit genau den Fall
    # durch, der sie ausgelöst hat: Das Formular belegt `heizwaermebedarf_kwh`
    # auch an einer **Brauchwasser**-WP mit 12.000 vor (die Ausnahme in
    # `investitionFormHelpers.ts` kannte nur `luft_luft`), und daraus wurden
    # **714,29 €/Jahr und 1.721 kg CO₂** — gemessen; mit `heiz = 0` sind es
    # 142,86 € und 344 kg. **571 € erfundene Ersparnis** für Heizwärme, die das
    # Gerät nie abgibt. Exakt die K-0b-Bauform, nur eine Bauart weiter.
    #
    # Die Verallgemeinerung fragt die **Achsen**: Die Vorbelegung 12.000/3.000
    # beschreibt ein Haus mit Heizung **und** Warmwasser. Fehlt dem Gerät eine
    # der beiden Achsen, passt das Paar als Ganzes nicht — dann zählt es als
    # offene Frage, nicht als Antwort. Wo **beide** Achsen gelten (klassische
    # Wärmepumpe), bleibt es unverändert eine brauchbare Schätzung und wird
    # gerechnet; dort war die Zahl immer sichtbar und änderbar.
    #
    # ⚠ **Die Bedingung ist ein Oberbegriff der alten, nicht ihr Ersatz:** Jedes
    # Gerät, das bisher gesperrt war, bleibt gesperrt (`luft_luft` mit beiden
    # Defaults erfüllt sie weiter). Neu gesperrt ist, wessen **geltende** Achse
    # nur die Vorbelegung trägt — an einer Klimaanlage also auch dann, wenn
    # jemand daneben einen Warmwasserbedarf gepflegt hat: Der zählt an einem
    # Gerät ohne Warmwasserkreis ohnehin nicht mehr mit (N-304), und übrig
    # bliebe allein die vorbelegte Heizwärme.
    #
    # ⛔ Ein gepflegter **Gesamtbedarf** (`waermebedarf_kwh`, nur über Importe
    # erreichbar) ist eine echte Antwort und hebt die Sperre auf.
    heiz_gilt = achse_gilt(params, "heizenergie_kwh")
    ww_gilt = achse_gilt(params, "warmwasser_kwh")
    nur_vorbelegung = (
        not (heiz_gilt and ww_gilt)
        and not params.get(PARAM_WAERMEPUMPE["WAERMEBEDARF_KWH"])
        and (
            not heiz_gilt
            or params.get(PARAM_WAERMEPUMPE["HEIZWAERMEBEDARF_KWH"])
            == PARAM_WAERMEPUMPE_DEFAULTS["heizwaermebedarf_kwh"]
        )
        and (
            not ww_gilt
            or params.get(PARAM_WAERMEPUMPE["WARMWASSERBEDARF_KWH"])
            == PARAM_WAERMEPUMPE_DEFAULTS["warmwasserbedarf_kwh"]
        )
    )
    if nur_vorbelegung:
        # Der Weg heraus hängt daran, welche Achse das Gerät hat — ein Rat, der
        # auf eine nicht vorhandene Achse zeigt, wäre so wenig auflösbar wie der
        # Hinweis, den WK-15b abgeschafft hat.
        weg = (
            'Heizt du mit dem Gerät, trag deinen tatsächlichen Bedarf ein; '
            'kühlst du nur, wähle beim Energieträger der Vergleichsheizung „Kein Vergleich".'
            if heiz_gilt else
            'Trag deinen tatsächlichen Warmwasserbedarf ein; hat das Gerät keine '
            'frühere Anlage ersetzt, wähle beim Energieträger der Vergleichsheizung '
            '„Kein Vergleich".'
        )
        return (
            'Nicht bewertet: Bei diesem Gerät steht noch die alte Vorbelegung von '
            '12.000 kWh Heizwärme und 3.000 kWh Warmwasser — Werte, die eedc früher '
            f'selbst eingesetzt hat. {weg} Stromverbrauch, PV-Anteil und Kosten '
            'werden unverändert ausgewertet.'
        )
    # ⚠ **Ein Bedarf auf einer Achse, die es am Gerät nicht gibt, ist kein
    # Bedarf** (WK-15c). Sonst liefe der Rechenzweig unten an — und lieferte,
    # weil er dieselbe Achse auf 0 setzt, eine **0-€-Zeile** statt der
    # ehrlichen Auskunft „nicht bewertet": eine Null, die wie ein Messergebnis
    # aussieht, ist die schlechtere Falschaussage (dieselbe Unterscheidung wie
    # beim AC-Speicher ohne Kapazität).
    hat_bedarf = bool(
        params.get(PARAM_WAERMEPUMPE["WAERMEBEDARF_KWH"])
        or (heiz_gilt and params.get(PARAM_WAERMEPUMPE["HEIZWAERMEBEDARF_KWH"]))
        or (ww_gilt and params.get(PARAM_WAERMEPUMPE["WARMWASSERBEDARF_KWH"]))
    )
    if not hat_bedarf:
        # Der Rat nennt nur Achsen, die es am Gerät gibt (WK-15c) — eine
        # Brauchwasser-WP nach dem Heizwärmebedarf zu fragen, ist genau der
        # Hinweis, den WK-15b im Daten-Checker abgeschafft hat.
        felder = (
            'den Heizwärme- und Warmwasserbedarf' if heiz_gilt and ww_gilt
            else 'deinen Warmwasserbedarf' if ww_gilt
            else 'deinen Heizwärmebedarf'
        )
        return (
            'Nicht bewertet: Für dieses Gerät ist kein Wärmebedarf gepflegt. '
            f'Trag {felder} pro Jahr ein (Energieausweis '
            'oder Schätzung), oder wähle beim Energieträger der Vergleichsheizung '
            '„Kein Vergleich", wenn es keine Vorgängerheizung gab. Stromverbrauch, '
            'PV-Anteil und Kosten werden unverändert ausgewertet.'
        )
    return None
