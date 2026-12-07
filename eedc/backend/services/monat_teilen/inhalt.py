"""Monatstext und Monatskarte — der Inhalt aus der Monats-Antwort (Bauplan 6.12.2026, Abschnitte 2 und 3).

**Eine Quelle für Text und Bild.** ``baue_inhalt`` erzeugt aus derselben ``AktuellerMonatResponse``, die *Cockpit → Monat*
zeigt, ein ``MonatsInhalt``-Objekt; ``als_text`` (``text.py``) und die Karte (P2) lesen nur dieses Objekt. Keine Regel steht
im Text oder in der Karte selbst.

**Hier wird nicht gerechnet, nur formatiert.** Jede Zahl ist ein Feld der Antwort (Quellentreue, «eine Formel, ein Ort»);
gerundet wird wie die Kacheln — halb weg von null, Stellen wie *Cockpit → Monat* (``zahl``).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Optional

from backend.core.zahlenformat import fmt_anzahl, fmt_zahl

if TYPE_CHECKING:  # nur für die Typen — die Antwort kommt fertig vom Aufrufer
    from backend.api.routes.aktueller_monat.schemas import AktuellerMonatResponse
    from backend.services.monat_teilen.community import CommunityWert


@dataclass(frozen=True)
class Schalter:
    """Die vier Schalter des Dialogs (Vorgaben wie die Oberfläche beim ersten Öffnen)."""

    bundesland: bool = True
    community: bool = True
    hinweis: bool = True
    euro: bool = False


@dataclass(frozen=True)
class Kennzahl:
    """Eine Kachel der Karte = eine Zeile im Kennzahlen-Block des Texts."""

    rolle: str      # Schlüssel der Farbe (P2: ``farben.ROLLEN_FARBEN``)
    titel: str      # «PV-Erzeugung»
    wert: str       # «1.047» — fertig formatiert
    einheit: str    # «kWh»


@dataclass(frozen=True)
class GeraeteZeile:
    """Eine Gerätezeile: Titel, Teile (im Text mit « · » verbunden) und die Zahl der Geräte, die sie trägt.

    ``geraete`` zählt für «+ n weitere Geräte» der Karte (Entscheid G-3: eine Typ-Zeile mit 2 Geräten zählt 2,
    «Laden zu Hause» zählt 1)."""

    titel: str
    teile: tuple[str, ...]
    geraete: int


@dataclass(frozen=True)
class MonatsInhalt:
    """Alles, was Text und Karte zeigen — fertig formatiert, Schalter schon angewendet."""

    monat_titel: str                      # «Oktober 2026»
    kwp: Optional[str]                    # «12,3» (ohne Einheit)
    region: Optional[str]                 # «Nordrhein-Westfalen» — nur bei Schalter Bundesland an
    kennzahlen: tuple[Kennzahl, ...]      # [0] = PV-Erzeugung, danach die Raster-Kacheln in Reihenfolge
    community: Optional[str]              # fertiger Satz «Ertrag je kWp in der Community: …»
    geraete: tuple[GeraeteZeile, ...]
    euro: Optional[str]                   # «242,89 €»
    hinweis: bool


@dataclass(frozen=True)
class Angebote:
    """Welche Schalter eine Wirkung haben — die Oberfläche blendet die übrigen aus."""

    bundesland: bool
    community: bool
    euro: bool


KEINE_ANGEBOTE = Angebote(bundesland=False, community=False, euro=False)

#: Die drei Grundwerte (Feld der Antwort, Name im Satz) — ohne einen von ihnen gibt es keinen Text (Entscheid 1).
GRUNDWERTE: tuple[tuple[str, str], ...] = (
    ("pv_erzeugung_kwh", "PV-Erzeugung"),
    ("einspeisung_kwh", "Einspeisung"),
    ("netzbezug_kwh", "Netzbezug"),
)

GRUND_ZUKUNFT = "Dieser Monat hat noch nicht begonnen."
GRUND_LAUFEND = "Der Monat läuft noch. Den Monatstext gibt es ab dem ersten Tag des Folgemonats."
#: Entscheid Gernot 7.12.2026: Text und Karte nur mit Monatsabschluss. Die Knöpfe heißen wie in ``pages/MonatsdatenTeile.tsx``
#: («Monat einfügen» immer; «Erfassen» nur in einer Zeile «offen» — die gibt es erst ab der ersten Monatszeile und nur im
#: Bereich Anlagen-Anker … Vormonat) und ``components/forms/MonatsdatenForm.tsx`` (Felder «Jahr», «Monat»; Knopf «Monat erfassen &
#: abschließen»). Ein Wortlaut für beide Lagen, weil der Grund nicht weiß, ob die Tabelle den Monat als «offen» führt.
#: Gernot 7.12.2026 «keine Werte erfinden»: der Grund nennt die Tatsache und den Weg nur für gemessene Werte dieses Monats.
GRUND_NICHT_ABGESCHLOSSEN = (
    "Für diesen Monat gibt es keinen Monatsabschluss. Hast du gemessene Werte dieses Monats, kannst du ihn unter "
    "Einstellungen → Daten → Monatsdaten nachholen: „Monat einfügen“ wählen, Jahr und Monat einstellen und mit "
    "„Monat erfassen & abschließen“ speichern. Steht der Monat dort als „offen“, geht es auch über „Erfassen“ in seiner Zeile."
)
GRUND_GRUNDWERTE = "Für den Monatstext brauchen PV-Erzeugung, Einspeisung und Netzbezug einen Wert."
GRUND_KEIN_SATZ = "für diesen Monat liegt kein Wert vor."
GRUND_TEILWERT = "Für den Monatstext müssen PV-Erzeugung, Einspeisung und Netzbezug den ganzen Monat decken."


def zahl(wert: float, stellen: int) -> str:
    """Deutsche Zahl, gerundet halb weg von null wie die Kacheln (``toLocaleString('de-DE')``)."""
    return fmt_zahl(wert, stellen, halb_weg_von_null=True)


# ── Verfügbarkeit (Abschnitt 3) ─────────────────────────────────────────────────────────────────────────────────────


def verfuegbar_grund(antwort: "AktuellerMonatResponse", heute: date, *, abgeschlossen: bool) -> Optional[str]:
    """``None`` = es gibt einen Monatstext; sonst der Grund (Zeilen mit ``\\n``), den der Dialog zeigt.

    Reihenfolge: Zukunft · läuft noch · nicht abgeschlossen · Grundwert fehlt · Teilwert. «Vergangen» per Tupel-Vergleich wie
    ``_kopf_des_monats`` (Entscheid M-c) — nicht über ``monatsfenster``, das am letzten Tag des laufenden Monats «nicht
    angefangen» meldet. ``heute`` und ``abgeschlossen`` kommen vom Aufrufer (testbar ohne Uhr und ohne Datenbank);
    ``abgeschlossen`` ist die Bestimmung des Monatsabschlusses (``api/routes/monat_teilen.py::_abgeschlossen``)."""
    monat, jetzt = (antwort.jahr, antwort.monat), (heute.year, heute.month)
    if monat > jetzt:
        return GRUND_ZUKUNFT
    if monat == jetzt:
        return GRUND_LAUFEND
    if not abgeschlossen:
        return GRUND_NICHT_ABGESCHLOSSEN
    fehlend = [(feld, name) for feld, name in GRUNDWERTE if getattr(antwort, feld) is None]
    if fehlend:
        zeilen = [f"{name}: {antwort.datenlage_gruende.get(feld) or GRUND_KEIN_SATZ}" for feld, name in fehlend]
        return "\n".join([GRUND_GRUNDWERTE, *zeilen])
    teilwert = _teilwert_zeilen(antwort)
    if teilwert:
        return "\n".join([GRUND_TEILWERT, *teilwert])
    return None


def _teilwert_zeilen(antwort: "AktuellerMonatResponse") -> list[str]:
    """Entscheid G-1: kennzeichnet die Antwort einen Grundwert als Teilwert, gibt es keinen Text — auch im abgeschlossenen
    Monat erreichbar (7.12.2026): die Monatszeile trägt nicht jeden Grundwert (ein Import nur mit PV- oder Wallbox-Werten,
    ``netzfeld_ist_erfasst``; ein Modul ohne Wert ⇒ PV-Teilsumme), und die fehlende Größe füllt eine andere Quelle.

    Zwei Zeichen (Bauplan Abschnitt 3): die ``hinweise`` der Antwort (ihre Sätze gehen in den Grund) **bzw.** — ohne
    Hinweis — eine Abdeckung eines Grundwerts (``feld_quellen[f].abdeckung_von/_bis``), die den Monat nicht deckt.
    Die Hinweise haben drei Quellen: der PV-Teilsummen-Satz (``pv_unvollstaendig_hinweis``), die N-726-Sätze zu Netzbezug
    und Einspeisung (``_tagesebene_teilwert_hinweise``) und der Satz zum ausgefallenen Vorjahresvergleich — nur dieser
    betrifft keinen Grundwert und sperrt nicht (``vergleich.ist_vorjahr_hinweis``, Entscheid Master 6.12.2026)."""
    from backend.api.routes.aktueller_monat import _tage_text  # die Tagesform der Monats-Route, ein Ort
    from backend.api.routes.aktueller_monat.vergleich import ist_vorjahr_hinweis

    teilwerte = [h for h in antwort.hinweise if not ist_vorjahr_hinweis(h)]
    if teilwerte:
        return teilwerte

    beginn = datetime(antwort.jahr, antwort.monat, 1)
    ende = datetime(antwort.jahr + antwort.monat // 12, antwort.monat % 12 + 1, 1)
    zeilen = []
    for feld, name in GRUNDWERTE:
        info = antwort.feld_quellen.get(feld)
        if info is None or info.abdeckung_von is None or info.abdeckung_bis is None:
            continue
        bis = _tagesende(info.abdeckung_bis)
        if info.abdeckung_von <= beginn and bis >= ende:
            continue
        zeilen.append(f"{name}: Werte gibt es nur {_tage_text(info.abdeckung_von, bis)}")
    return zeilen


def _tagesende(bis: datetime) -> datetime:
    """Das (exklusive) Ende einer Abdeckung auf das Ende ihres letzten Tages gerundet — die zwei Formen, die die Monats-Route
    liefert (gemessen bzw. gelesen 6.12.2026): die **Tagesebene** endet auf Mitternacht nach dem letzten Tag (voller Oktober:
    ``2026-11-01T00:00``, bleibt), der **Connector** auf dem Zeitpunkt seines letzten Zählerstands im Monat (Tagesabruf 03:30,
    voller Oktober: ``2026-10-31T0x:30`` → ``2026-11-01T00:00``). Ohne Rundung sperrte jeder abgeschlossene Monat, dessen
    Monatszeile einen Grundwert nicht trägt und den der Connector füllt, und `_tage_text` nennte den Vortag als letzten Tag."""
    if bis.time() == time.min:
        return bis
    return datetime.combine(bis.date(), time.min) + timedelta(days=1)


# ── Inhalt (Abschnitt 2) ────────────────────────────────────────────────────────────────────────────────────────────


def angebote(antwort: "AktuellerMonatResponse", *, region: Optional[str], teilnehmer: bool) -> Angebote:
    """Welche Schalter wirken: Bundesland nur mit Region, Community nur für teilnehmende Anlagen (Entscheid 8), Euro nur
    mit einem Monatsergebnis ohne fehlenden Posten (Entscheid 9)."""
    return Angebote(
        bundesland=region is not None,
        community=teilnehmer,
        euro=antwort.ergebnis_euro is not None and not antwort.fehlende_posten,
    )


def _kennzahlen(antwort: "AktuellerMonatResponse") -> tuple[Kennzahl, ...]:
    """PV-Erzeugung zuerst, dann die Raster-Kacheln; Direktverbrauch nur mit Speicher (Entscheid 3), sonst entfällt jede
    Zeile ohne Wert. Stellen wie *Cockpit → Monat* (Entscheid 10): alle ohne Nachkommastelle."""
    zeilen: list[tuple[str, str, Optional[float], str]] = [("pv", "PV-Erzeugung", antwort.pv_erzeugung_kwh, "kWh")]
    if antwort.hat_speicher:
        zeilen.append(("direktverbrauch", "Direktverbrauch", antwort.direktverbrauch_kwh, "kWh"))
    zeilen += [
        ("eigenverbrauch", "Eigenverbrauch", antwort.eigenverbrauch_kwh, "kWh"),
        ("autarkie", "Autarkie", antwort.autarkie_prozent, "%"),
        ("ertrag_je_kwp", "Ertrag je kWp", antwort.spez_ertrag, "kWh/kWp"),
        ("einspeisung", "Einspeisung", antwort.einspeisung_kwh, "kWh"),
        ("netzbezug", "Netzbezug", antwort.netzbezug_kwh, "kWh"),
    ]
    return tuple(Kennzahl(rolle, titel, zahl(wert, 0), einheit) for rolle, titel, wert, einheit in zeilen
                 if wert is not None)


def community_satz(wert: "CommunityWert") -> str:
    """«Ertrag je kWp in der Community: Ø 72 kWh/kWp aus 312 Anlagen» (bei einer: «aus 1 Anlage»)."""
    return (f"Ertrag je kWp in der Community: Ø {zahl(wert.durchschnitt, 0)} kWh/kWp "
            f"aus {fmt_anzahl(wert.anlagen, 'Anlage', 'Anlagen')}")


def baue_inhalt(
    antwort: "AktuellerMonatResponse", *, region: Optional[str], community: Optional["CommunityWert"],
    schalter: Schalter,
) -> MonatsInhalt:
    """Wendet die Regeln aus Abschnitt 2.2 an. ``community`` ist schon nach Teilnahme abgerufen (sonst ``None``)."""
    from backend.services.monat_teilen.geraete import geraete_zeilen

    kwp = antwort.spez_ertrag_nenner_kwp
    euro_wert = antwort.ergebnis_euro
    euro = (f"{zahl(euro_wert, 2)} €" if schalter.euro and euro_wert is not None and not antwort.fehlende_posten
            else None)
    return MonatsInhalt(
        monat_titel=f"{antwort.monat_name} {antwort.jahr}",
        kwp=zahl(kwp, 1) if kwp is not None else None,
        region=region if schalter.bundesland else None,
        kennzahlen=_kennzahlen(antwort),
        community=community_satz(community) if schalter.community and community is not None else None,
        geraete=geraete_zeilen(antwort),
        euro=euro,
        hinweis=schalter.hinweis,
    )
