"""Betriebsmodus einer Wärmepumpe/Klimaanlage — Kanon und Normalisierung (#263 K-2, S1).

**Warum es diese Datei gibt.** Eine Split-Klimaanlage ist physikalisch eine
Luft-Luft-Wärmepumpe: dasselbe Gerät heizt im Winter und kühlt im Sommer, über
**denselben** Stromzähler (Konzept `docs/KONZEPT-263-klima-split.md`, D4). Die
Aufteilung „was ging ins Heizen, was ins Kühlen" ist aus keinem vorhandenen Feld
rekonstruierbar — sie entsteht nur, wenn eedc den Betriebsmodus **zur Messzeit**
mitschreibt.

**Der Lesepfad ist bewusst eng gehalten** (Konzept §3.3): eine feste Wertemenge,
eine Normalisierungstabelle Hersteller→Kanon, sonst nichts. Ein zweiter
Anwendungsfall für einen generischen Zustandssensor existiert nicht, und die
P-11-Lehre lautet: nicht auf Vorrat bauen.

**Was hier NICHT passiert:** Es wird nichts geraten. `auto`/`heat_cool` und jeder
unbekannte Wert werden zu `unbestimmt` — sie einer Seite zuzuschlagen wäre eine
erfundene Aufteilung (ADR-002/P4). `unbestimmt` fällt später in die abgeleitete
Zeile „nicht aufgeteilt", zusammen mit Entfeuchten, Lüften und Standby.

⚠ **`hvac_action` (der Ist-Betrieb) wird NICHT verlangt** (Konzept D2): in
HA-Core definiert nur `AtwDeviceZoneClimate` (Luft-**Wasser**) die Property;
`AtaDeviceClimate` (Luft-Luft, also genau der Klimaanlagen-Fall) und die
Basisklasse nicht. Wer sie verlangt, baut für Daikin und sperrt den Rest aus.
Wo sie vorhanden ist, **verfeinert** sie — deshalb der optionale zweite
Parameter, nie eine Bedingung.
"""

import re
from typing import Final, Optional

# ── Kanon ────────────────────────────────────────────────────────────────────
#
# Sieben Werte. Gespeichert und ausgewiesen werden die Teilmengen zu `heizen`,
# `warmwasser` und `kuehlen`; die vier übrigen Klassen fallen in „nicht
# aufgeteilt".
#
# ⭐ **`warmwasser` kam am 27.08.2026 dazu (N-336) — es hätte von Anfang an hier
# stehen müssen.** Der Kanon ist aus HA-`HVACMode` abgeleitet, und der kennt die
# Trinkwassererwärmung nicht: Home Assistant führt sie in einer eigenen Domäne
# (`water_heater`). Für HA ist das richtig. Übernommen wurde es, ohne es je
# gegen **eedcs eigene** Funktionsliste zu halten — und die führt Warmwasser an
# vier Stellen: `strom_warmwasser_kwh` · `warmwasser_kwh` · das Live-Feld
# „Leistung Warmwasser" · `arbeitszahl_je_funktion`. Zwei Vokabulare für
# dieselbe Sache, nie abgeglichen.
#
# ⛔ **Der Beleg für die alte Fassung war eine Aufzählung, kein Ausschluss.**
# Hier stand: *„belegt durch D11: in der Praxis fahren die drei Melder nur
# Heizen und Kühlen"*. Das war für eine **Split-Klimaanlage** richtig — dafür
# ist KONZEPT-263 geschrieben, und die hat keinen Warmwasserkreis. Als Vokabular
# der ganzen Wärme/Klima-Fläche trägt der Satz nicht: `soll-waerme-klima.md`
# §7/A8 sagt zu D11 ausdrücklich *„belegt es für drei Melder — keine
# Allgemeinaussage"*, und §3.2a führt Warmwasser als eigene Funktion mit `E_ww`
# und `Q_ww`. Am 27.08. haben es zwei Melder unabhängig hingeschrieben:
# dietmar1968 mit Begründung (T89667 #225 — ein Kältekreis, ein Umschaltventil,
# darum schließen sich die drei Betriebsformen aus) und MartyBr (#230: *„die WP
# heizt, macht WW oder kühlt"*).
#
# ⚠ **Und eedc hat es selbst verlangt, bevor es das Wort kannte:** Die
# Template-Vorlage im Handbuch (`dd5bbe41`, 27.08.) weist Anwender an, einen
# Sensor zu bauen, der `warmwasser` ausgibt — den `normalisiere_betriebsmodus`
# dann zu `unbestimmt` machte. Eine Anleitung, deren Ergebnis wir wegwerfen.
HEIZEN: Final[str] = "heizen"
WARMWASSER: Final[str] = "warmwasser"
KUEHLEN: Final[str] = "kuehlen"
ENTFEUCHTEN: Final[str] = "entfeuchten"
LUEFTEN: Final[str] = "lueften"
AUS: Final[str] = "aus"
UNBESTIMMT: Final[str] = "unbestimmt"

BETRIEBSMODUS_KANON: Final[tuple[str, ...]] = (
    HEIZEN, WARMWASSER, KUEHLEN, ENTFEUCHTEN, LUEFTEN, AUS, UNBESTIMMT,
)

#: Die Klassen, für die es eine eigene Teilmenge gibt.
#:
#: ⛔ **`AUFGETEILTE_MODI` ist KEINE Teilmenge von `MESSBARE_MODI`, und das ist
#: Absicht** (N-336). Die beiden Mengen beantworten verschiedene Fragen:
#: *„welche Betriebsart kann eedc aus einem Modus-Signal ABLEITEN?"* gegen
#: *„für welche Betriebsart bietet eedc einen eigenen ZÄHLER an?"* Warmwasser
#: kann eedc ableiten, bekommt aber **kein** `betriebsart_strom_warmwasser_kwh`
#: — die Begründung steht bei `MESSBARE_MODI`. Wer die eine Menge aus der
#: anderen ableiten will, macht aus zwei Fragen eine.
AUFGETEILTE_MODI: Final[frozenset[str]] = frozenset({HEIZEN, WARMWASSER, KUEHLEN})

#: Die beiden Funktionen, die **Wärme** abgeben — die *Wärme-Achsen* eines
#: Geräts (WK-16h/**R-1**).
#:
#: ⛔ **`KUEHLEN` gehört NICHT dazu**, obwohl es in `AUFGETEILTE_MODI` steht:
#: Seine Kennzahl hat einen anderen Zähler (die **Kälte**menge) und eine eigene
#: Sperre. Die dritte Frage dieser Datei also, neben den beiden im Kasten
#: darüber: *„welche Funktion eines Geräts kann überhaupt eine
#: WÄRME-Arbeitszahl tragen?"*
#:
#: ⚠ **Warum die Menge hier steht und nicht bei ihren zwei Lesern.** Sie wird
#: an zwei Orten gebraucht, die einander nicht sehen dürfen: die **Registry**
#: (`field_definitions.wp_waerme_achsen` — welche Achse hat *dieses* Gerät?)
#: und der **Layer** (`waermepumpe_kennzahl.arbeitszahl_je_funktion` — was
#: folgt daraus für die Zahl?). ADR-001 verbietet dem Layer den Weg zur
#: Registry; ein zweites Literalpaar wäre die Drift, gegen die der Kanon
#: gebaut ist (N-336).
WAERME_ACHSEN: Final[frozenset[str]] = frozenset({HEIZEN, WARMWASSER})

#: Kanon → deutscher Klartext für die **Zuordnungs-Fläche** (F-52/F-53).
#:
#: **Warum das hier steht und nicht im Frontend:** Es ist keine Formatierung,
#: sondern die Deutung eines Kanon-Werts — und der Kanon liegt in dieser Datei.
#: Eine zweite Tabelle im Client wäre genau die Drift, gegen die `MODUS_STROM_FELD`
#: einen Wächter hat. Die Zahlen-Labels der Auswertung („davon Heizen") sind
#: davon unberührt: sie beschriften eine **Menge**, nicht einen Zustand.
BETRIEBSMODUS_LABEL: Final[dict[str, str]] = {
    HEIZEN: "Heizen",
    WARMWASSER: "Warmwasser",
    KUEHLEN: "Kühlen",
    ENTFEUCHTEN: "Entfeuchten",
    LUEFTEN: "Lüften",
    AUS: "Aus",
    UNBESTIMMT: "Unbestimmt",
}


#: Kanon → Symbolname für die Sichten, die **jetzt** meinen (#398 Stufe 2/3).
#:
#: **Warum hier und nicht im Frontend:** dieselbe Begründung wie bei
#: `BETRIEBSMODUS_LABEL` — es ist die Deutung eines Kanon-Werts, und der Kanon
#: liegt in dieser Datei. Die Namen sind die des Client-Icon-Registers
#: (`EnergieFluss.tsx::ICON_MAP`), das sie auf Lucide-Komponenten abbildet.
#:
#: ⛔ **`aus` und `unbestimmt` stehen bewusst NICHT drin.** Für sie gibt es kein
#: eigenes Symbol: das Gerät zeigt dann sein **Typ-Icon** wie bisher. Ein
#: Sondersymbol für „ich weiß es nicht" wäre eine Aussage, die eedc nicht hat.
#:
#: ⚠ **`entfeuchten` ist NICHT `droplets`** — das trägt im Live-Bild bereits die
#: **Warmwasser**-Rolle (`live_komponenten_builder`). Zwei Bedeutungen auf einem
#: Symbol sind genau die Drift, gegen die Regel 0a steht („eine Datenrolle, ein
#: Symbol"), deshalb `waves`.
#:
#: ⭐ **Und genau deshalb ist `warmwasser` hier `droplets`** (N-336, 27.08.):
#: Die Zeile darüber hat den Tropfen für diese Rolle freigehalten, bevor es den
#: Kanon-Wert dazu gab. Regel 0a, andere Richtung — dieselbe Datenrolle, dasselbe
#: Symbol, auch wenn sie über zwei Quellen ins Bild kommt (Leistungssensor oder
#: Betriebsmodus).
BETRIEBSMODUS_ICON: Final[dict[str, str]] = {
    HEIZEN: "flame",
    WARMWASSER: "droplets",
    KUEHLEN: "snowflake",
    ENTFEUCHTEN: "waves",
    LUEFTEN: "fan",
}


#: Modi, die im **Live-Bild** keinen Klartext bekommen (MartyBr, T89667 #230).
#:
#: ⭐ **Dieselbe Regel wie bei `BETRIEBSMODUS_ICON` — und für Text wiegt sie
#: schwerer.** Dort steht als Begründung: *„Ein Sondersymbol für ‚ich weiß es
#: nicht' wäre eine Aussage, die eedc nicht hat."* Der Satz gilt für ein Wort
#: erst recht: Ein Symbol kann man übersehen, „Unbestimmt" liest man. Auf
#: MartyBrs Bildschirm stand es unter einer Wärmepumpe mit 0 W — eine Kachel,
#: die nichts behaupten musste, behauptete Unwissen.
#:
#: ⚠ **`aus` steht bewusst NICHT hier.** „Aus" ist eine Aussage: das Gerät läuft
#: nicht. Nur `unbestimmt` ist die Abwesenheit einer Aussage.
#:
#: ⛔ **`BETRIEBSMODUS_LABEL` bleibt vollständig.** Dort beschriftet der Text
#: einen **Wert** auf der Zuordnungs-Fläche („eedc versteht das als:
#: Unbestimmt") — eine richtige und nötige Auskunft. Hier behauptet er einen
#: **Zustand jetzt**. Dieselbe Trennung wie zwischen `BETRIEBSMODUS_LABEL` und
#: `BETRIEBSART_LABEL`: Zustand gegen Menge, und keiner der beiden Texte ist
#: eine Formatierung des anderen.
BETRIEBSMODUS_LIVE_OHNE_KLARTEXT: Final[frozenset[str]] = frozenset({UNBESTIMMT})


# ── Feldnamen der Teilmengen (#263 K-2, S3) ──────────────────────────────────
#
# **Warum eigene Namen und nicht `strom_heizen_kwh`** (Entscheid E-G, gemessen
# 2026-08-18; das Konzept empfahl in §3.2 noch die Wiederverwendung): Dieses
# Feld gibt es bereits, aber es trägt dort eine **andere** Bedeutung — bei
# `getrennte_strommessung=True` ist es ein **Summand**
# (`Gesamt = strom_heizen + strom_warmwasser`), hier wäre es eine **Teilmenge**
# von `stromverbrauch_kwh`. Drei Stellen schließen aus seiner bloßen
# **Anwesenheit** auf die getrennte Messung und würden mitkippen:
# `investitionen/dashboard_waermepumpe.py` (`if 'strom_heizen_kwh' in d`) → daran hängt
# `cop_heizen`, und daran wiederum `WaermepumpeHubBloecke.tsx`
# (`hatGetrennteStrom`). Mit abgeleiteter Wärme (§3.4) käme dort als „JAZ"
# exakt die gepflegte JAZ heraus — der §3.5-Verstoß, gegen den S3 gebaut ist.
# Eigene Namen machen die Kollision **strukturell** unmöglich, statt sie an
# vier Stellen abzufangen; und eine WP mit getrennter Messung **und**
# Modus-Sensor behält beide Angaben nebeneinander.
#
# ⚑ **Die Namen sind an den Kanon gebunden, nicht frei gewählt.** Sie stehen
# hier ausgeschrieben (nicht generiert), weil dieses Projekt von der
# Grep-Barkeit lebt — aber `test_263_k2_modus_split.py::test_feldnamen_folgen_dem_kanon`
# hält sie gegen `AUFGETEILTE_MODI`: für jeden aufgeteilten Modus genau ein
# Feld, und jeder Name genau `modus_strom_<modus>_kwh`. Eine siebte
# Betriebsart kostet damit **einen Eintrag oben** — und der Wächter sagt
# sofort, was dazu fehlt. Ohne ihn wäre „eine spätere Betriebsart kostet ein
# Feld, keine Migration" (Konzept §3.1, Folge 4) eine Behauptung.
MODUS_STROM_FELD: Final[dict[str, str]] = {
    HEIZEN: "modus_strom_heizen_kwh",
    WARMWASSER: "modus_strom_warmwasser_kwh",
    KUEHLEN: "modus_strom_kuehlen_kwh",
}


# ── GEMESSENE Betriebsart-Felder (#263, Fassung 2026-08-21) ──────────────────
#
# **Der Unterschied zu `MODUS_STROM_FELD` ist die Herkunft, nicht die Größe.**
# Dort steht, was eedc aus dem Betriebsmodus **abgeleitet** hat; hier steht,
# was ein Zähler **gemessen** hat. Beides nebeneinander zu führen ist kein
# Doppel, sondern dieselbe Unterscheidung, die eedc bei der Heizwärme längst
# macht (`waerme_abgeleitet`): eine gerechnete Zahl darf nie wie eine gemessene
# aussehen. Die Regel liegt an genau einer Stelle
# (`core/berechnungen/betriebsart_gemessen.py::modus_strom_zeile`): seit N-845
# **ersetzt der Zähler seine Betriebsart, die Ableitung bleibt** für die übrigen
# (bis 4.3.6 «gemessen schlägt abgeleitet» je Zeile), nie beides addiert.
#
# **Warum eigene Namen und nicht `strom_heizen_kwh`.** Das gibt es schon und
# bedeutet etwas anderes — bei `getrennte_strommessung=True` ist es ein
# **Summand** (Gesamt = Heizen + Warmwasser), hier wäre es eine **Teilmenge**
# des Gesamtverbrauchs. Drei Stellen schließen aus seiner bloßen Anwesenheit
# auf die getrennte Messung. Dieselbe Begründung wie oben bei
# `MODUS_STROM_FELD`, nur eine Ebene weiter.
#
# **Alle vier Betriebsarten, nicht nur die zwei aufgeteilten.** Der abgeleitete
# Split kann nur Heizen und Kühlen (mehr gibt ein Modus-Signal nicht her, D11);
# ein Zähler kann jede Betriebsart messen, und wer sich per Utility-Meter vier
# Tarife baut, hat vier Zahlen. `AUFGETEILTE_MODI` bleibt davon **unberührt** —
# die abgeleitete Aufteilung ändert sich nicht.
#
# Ausgeschrieben statt generiert, aus demselben Grund wie oben (Grep-Barkeit).
#
# ⛔ **Hier stand bis 2026-08-29: „`test_263_betriebsart_felder.py` hält beide
# Tabellen gegen den Kanon." Die Datei existiert nicht** — und bis zum
# 13.09.2026 hielt auch sonst **keine** Probe diese Tabellen gegen eine
# Kanon-Menge (N-347).
#
# ⭐ **Seit dem 13.09.2026 tun es vier Proben**, alle in
# `test_263_k2_modus_split.py` neben der Nachbar-Probe für `MODUS_STROM_FELD`:
# `test_die_betriebsart_tabellen_folgen_den_messbaren_modi` (Referenzmenge ist
# **`MESSBARE_MODI`**, nicht `AUFGETEILTE_MODI` — s. dort) ·
# `test_die_betriebsart_feldnamen_folgen_ihrer_konvention` ·
# `test_jeder_kanon_wert_ist_eingeordnet` (eine fünfte Betriebsart im Kanon
# muss entweder einen Zähler bekommen oder mit Grund ausgeschlossen werden) ·
# `test_die_beiden_mengen_bleiben_verschieden_und_das_ist_die_aussage`.

#: Betriebsarten, für die eedc einen eigenen **Betriebsart-Zähler** anbietet.
#:
#: ⛔ **`warmwasser` steht hier bewusst NICHT — obwohl es im Kanon steht und
#: obwohl es messbar ist** (N-336, 27.08.). Die Größe gibt es, sie heißt
#: `strom_warmwasser_kwh`, und sie gehört einer **anderen Familie** an:
#:
#: * `strom_heizen_kwh` / `strom_warmwasser_kwh` sind **Summanden** — bei
#:   `getrennte_strommessung=True` ergeben sie zusammen den Gesamtverbrauch.
#: * `betriebsart_strom_*_kwh` sind **Teilmengen** des Gesamtverbrauchs.
#:
#: Die zwei Familien unbeschriftet nebeneinander anzubieten ist die
#: Zweideutigkeit, an der ein Tester schon einmal zwei Felder addiert hat
#: (Forum simon42 #89667/62) — der Satz steht ausgeschrieben in
#: `field_definitions.py` über `_betriebsart_felder`, und er gilt unverändert.
#: Ein `betriebsart_strom_warmwasser_kwh` wäre der **zweite** Weg zu derselben
#: Zahl, ohne einen einzigen Fall, den der erste nicht kann.
#:
#: ⚠ **Gegengeprüft an einer realen Zuordnungs-Fläche** (MartyBr, T89667 #230):
#: Seine Wärmepumpe führt unter *„Weitere Größen erfassen"* bereits **acht**
#: Einträge, die er nicht braucht. Zwei weitere wären die P-6-Falle — ein
#: Angebot, das niemand einlöst.
#:
#: ⭐ **Nichts geht dabei verloren, und das ist prüfbar:** Es kann heute niemand
#: einen Warmwasser-Betriebsart-Zähler pflegen, also gibt es keine Daten, die
#: unter dem engeren Modell falsch gespeichert würden (`soll-waerme-klima.md`
#: §7, Trennlinie Modell/Ansicht). Ein späteres Hinzufügen wäre rein additiv.
MESSBARE_MODI: Final[tuple[str, ...]] = (HEIZEN, KUEHLEN, LUEFTEN, ENTFEUCHTEN)

#: Gemessener **Strom**verbrauch je Betriebsart (Teilmenge des Gesamtverbrauchs).
BETRIEBSART_STROM_FELD: Final[dict[str, str]] = {
    HEIZEN: "betriebsart_strom_heizen_kwh",
    KUEHLEN: "betriebsart_strom_kuehlen_kwh",
    LUEFTEN: "betriebsart_strom_lueften_kwh",
    ENTFEUCHTEN: "betriebsart_strom_entfeuchten_kwh",
}

#: Gemessene **abgegebene Nutzenergie** je Betriebsart (Wärme bzw. Kälte).
#: Bewusst nicht „waerme": im Kühlbetrieb ist die Nutzenergie Kälte, und ein
#: Feldname, der etwas anderes behauptet als er trägt, ist die Klasse, an der
#: `heizenergie_kwh` schon einmal missverstanden wurde (#120).
BETRIEBSART_NUTZENERGIE_FELD: Final[dict[str, str]] = {
    HEIZEN: "betriebsart_nutzenergie_heizen_kwh",
    KUEHLEN: "betriebsart_nutzenergie_kuehlen_kwh",
    LUEFTEN: "betriebsart_nutzenergie_lueften_kwh",
    ENTFEUCHTEN: "betriebsart_nutzenergie_entfeuchten_kwh",
}

def ist_betriebsart_strom_feld(feld: str) -> bool:
    """Ist dieser Feld-Key ein **gemessener** Betriebsart-Stromzähler? (F-60)

    Die Frage, die eine **Zuordnung** beantwortet — im Gegensatz zu
    ``berechnungen.hat_gemessene_betriebsart``, das eine **Zeile** befragt.
    Beide werden gebraucht und beantworten Verschiedenes: ob ein Weg
    eingerichtet ist, und ob auf ihm schon etwas angekommen ist.

    ⚠ **Suffix-tolerant**, denn es gibt diese Zähler je Innengerät
    (``betriebsart_strom_kuehlen_kwh-3``). Bauform wie ``ist_stand_feld`` und
    ``ist_zustand_feld``: *Eigenschaft am Feld, ein Leser* — statt an jeder
    Prüfstelle eine Namensliste samt Suffix-Wissen nachzubauen. Lokaler Import,
    weil ``field_definitions`` diese Datei bereits liest.
    """
    from backend.core.field_definitions import basis_feld_key

    return basis_feld_key(feld) in frozenset(BETRIEBSART_STROM_FELD.values())


#: Deutsche Bezeichnung der Betriebsart für Feld-Labels. Getrennt von
#: `BETRIEBSMODUS_LABEL`, weil das dort ein **Zustand** ist („Kühlen") und hier
#: eine **Betriebsphase** benannt wird („Kühlbetrieb") — dieselbe Trennung, die
#: `betriebsmodus_klartext` von den Mengen-Labels trennt.
BETRIEBSART_LABEL: Final[dict[str, str]] = {
    HEIZEN: "Heizbetrieb",
    KUEHLEN: "Kühlbetrieb",
    LUEFTEN: "Lüftbetrieb",
    ENTFEUCHTEN: "Entfeuchtungsbetrieb",
}

#: Stunden des Monats mit **gültigem Modus-Signal** — das Qualitätsmaß neben
#: den zwei Mengen (Konzept §3.3). Es trennt die zwei Fälle, die der Anwender
#: unterscheiden können muss: „lief in anderen Betriebsarten" (Abdeckung hoch,
#: Rest > 0) gegen „eedc hat nicht hingesehen" (Abdeckung niedrig).
#: Zugleich die Zeitbasis der Kuehl-Kennzahl.
#:
#: ⚠ Hier stand „die Zeitbasis, die K-1 (SEER) ohnehin braucht“. K-1 ist
#: seit dem 26.08.2026 beantwortet — als ``arbeitszahl_kuehlen`` und ausdruecklich
#: **nicht** unter dem Namen SEER (der ist eine genormte Pruefstandsgroesse, dies
#: ein gemessener Quotient ueber einen Zeitraum). Ein Verweis auf eine offene
#: Massnahme, die keine mehr ist, laedt zum Nachbauen ein.
MODUS_ABDECKUNG_FELD: Final[str] = "modus_abdeckung_h"

#: Alle drei Felder, die der Modus-Split in `verbrauch_daten` schreibt — für
#: Schreibpfad, Wächter und die Stellen, die sie **nicht** als Bilanzgröße
#: behandeln dürfen.
MODUS_SPLIT_FELDER: Final[tuple[str, ...]] = (
    *sorted(MODUS_STROM_FELD.values()), MODUS_ABDECKUNG_FELD,
)


# ── Normalisierung Hersteller → Kanon ────────────────────────────────────────
#
# Grundlage ist `HVACMode` aus HA-Core: HA normalisiert die Herstellerwerte
# bereits auf diese sieben Zeichenketten, bevor sie im State stehen. Die
# deutschen Schreibweisen daneben fangen Template-Sensoren ab, mit denen sich
# Anwender den Modus heute selbst bauen (der Weg, den kingcap1 und dietmar1968
# im Forum beschrieben haben).
#
# ⚠ `auto` und `heat_cool` stehen bewusst auf `unbestimmt` und nicht auf einer
# der beiden Seiten: das Gerät entscheidet dort selbst, und ohne `hvac_action`
# weiß eedc nicht, was es gerade tut (D1/D2).
_ZUSTAND_ZU_KANON: Final[dict[str, str]] = {
    # HVACMode (HA-Core)
    "heat": HEIZEN,
    "cool": KUEHLEN,
    "dry": ENTFEUCHTEN,
    "fan_only": LUEFTEN,
    "off": AUS,
    "auto": UNBESTIMMT,
    "heat_cool": UNBESTIMMT,
    # Deutsche Schreibweisen aus selbstgebauten Template-Sensoren
    "heizen": HEIZEN,
    "kuehlen": KUEHLEN,
    "kühlen": KUEHLEN,
    "entfeuchten": ENTFEUCHTEN,
    "lueften": LUEFTEN,
    "lüften": LUEFTEN,
    "aus": AUS,
    "automatik": UNBESTIMMT,
    # Warmwasser (N-336). **In `HVACMode` gibt es dafür nichts** — HA führt die
    # Trinkwassererwärmung in der Domäne `water_heater`. Die Werte hier kommen
    # deshalb aus den zwei Quellen, die es real gibt:
    #   • die deutschen Schreibweisen aus Template-Sensoren — `warmwasser` ist
    #     der Wert, den **eedcs eigene Handbuch-Vorlage** erzeugt;
    #   • die englischen Kurzformen, die Heizungs-Integrationen für
    #     *domestic hot water* verwenden.
    # ⚠ Bewusst NICHT dabei: `water_heater` als Wort und alles, was nur
    # „irgendwas mit Wasser" heißt. eedc rät nicht — wer einen Wert braucht, der
    # hier fehlt, bekommt `unbestimmt` und die Werte-Tabelle im Handbuch.
    "warmwasser": WARMWASSER,
    "brauchwasser": WARMWASSER,
    "trinkwasser": WARMWASSER,
    "dhw": WARMWASSER,
    "hot_water": WARMWASSER,
    "water_heating": WARMWASSER,
    # MQTT-Code, HA-Bauform §9 (Vorhaben «Standalone-Gleichstand», E-SG-1, 25.10.2026): Steuerungen
    # liefern den Modus über MQTT oft nur als Zahl. Die Codes stehen als Zeichenketten in DIESER
    # Tabelle — keine zweite Liste —, gelten aber **nur, wo ein Leser `codes=True` setzt: der
    # MQTT-Weg** (Entscheid des Masters 25.10.2026, H1 der Bau-Session S1). Eine Ziffer aus einem
    # HA-Sensor ist ein Hersteller-Rohcode (Viessmann `…_hk1_mode_raw` = `1`), dessen Bedeutung nur
    # das Gerät kennt; sie bleibt `unbestimmt`, und der Daten-Checker nennt sie — eedc rät nicht.
    # «1.0» (Gateway, `str(round(wert, 2))`) wird in `_aufbereitet` zu «1» — an einer Stelle.
    # Leerlauf hat keinen Code (E-SG-2: eine HA-Aktion).
    "0": AUS,
    "1": HEIZEN,
    "2": WARMWASSER,
    "3": KUEHLEN,
    "4": LUEFTEN,
    "5": ENTFEUCHTEN,
}

#: Ganzzahl als Gleitkomma-Text («1.0», «2.00») — die Form, in der das MQTT-Gateway Zahlen
#: weiterreicht. Nur ganze Werte: «1.5» ist kein Code und bleibt, wie er ist (⇒ unbestimmt).
_GANZZAHL_ALS_FLOAT: Final = re.compile(r"^(\d+)\.0+$")


#: Die Schlüssel der Werte-Tabelle, die MQTT-Codes sind — abgeleitet, keine zweite Liste.
MQTT_CODES: Final[frozenset[str]] = frozenset(roh for roh in _ZUSTAND_ZU_KANON if roh.isdigit())


def _aufbereitet(zustand, codes: bool = False) -> str:
    """Roher Zustand → Schlüssel der Werte-Tabelle: getrimmt, klein; mit ``codes`` zusätzlich «1.0» → «1».

    ⛔ **Die eine Aufbereitung** für `normalisiere_betriebsmodus` und
    `ist_bekannter_betriebsmodus_wert` — zwei getrennte Fassungen würden einen Wert, den
    die eine versteht, bei der anderen als unbekannt melden (Checker gegen Aufteilung).
    """
    roh = str(zustand).strip().lower()
    if not codes:
        return roh
    ganz = _GANZZAHL_ALS_FLOAT.match(roh)
    return str(int(ganz.group(1))) if ganz else roh


def _kanon_aus_tabelle(roh: str, codes: bool) -> Optional[str]:
    """Der Tabellen-Eintrag eines aufbereiteten Werts — ein Code nur mit ``codes`` (MQTT-Weg)."""
    if roh in MQTT_CODES and not codes:
        return None
    return _ZUSTAND_ZU_KANON.get(roh)

# `HVACAction` (HA-Core) — nur wo die Integration sie überhaupt liefert.
# Sie beschreibt den **Ist**-Betrieb und **verfeinert** damit den eingestellten
# Modus (D2). Jeder Wert hier nennt eine **Richtung**: Wo eine steht, schlägt
# sie den eingestellten Modus, denn sie sagt, was das Gerät wirklich tut.
#
# ⛔ **`idle` steht bewusst NICHT in dieser Tabelle — bis zum 28.08.2026 stand
# es hier auf `UNBESTIMMT`, und das war der Fehler aus Issue #399.** `idle`
# nennt keine Richtung; es sagt *„gerade läuft der Verdichter nicht"*. Damit
# **verfeinerte** es nichts, es **verwarf** — und zwar den einzigen Wert, der
# die Richtung kannte.
#
# ⭐ **Der Melder hat es fotografiert** (Klausnn, #399/#263, Panasonic
# Multisplit): *Zustand Roh* = `cool`, *Aktuelle Aktion* = `Leerlauf` — und
# Home Assistant selbst beschriftet die Kachel mit **„Leerlauf (Kühlbetrieb)"**.
# HA behält den Modus, wenn das Gerät taktet; eedc warf ihn weg. Bei einem
# taktenden Gerät ist das nicht eine Stunde, sondern der **Großteil** — der
# Strom fiel in „nicht aufgeteilt".
#
# ⚠ **Der Konzepttext stand die ganze Zeit auf der Seite des Melders:**
# *„`hvac_action` wird nicht verlangt (D2); wo es vorhanden ist, **verfeinert**
# es"* (`KONZEPT-263-klima-split.md`). Der Code machte daraus ein Überschreiben.
# Dieser Fix stellt die Regel her, er ändert sie nicht.
#
# ⛔ **`off` bleibt drin, `idle` nicht — der Unterschied ist keine Feinheit:**
# `off` ist eine vollständige Aussage über das Gerät („es läuft nicht"), `idle`
# eine über den Augenblick („es läuft gerade nicht"). D6 bleibt gedeckt, weil
# die Rückfallebene ihrerseits `unbestimmt` liefert, wo kein Modus dasteht.
_AKTION_ZU_KANON: Final[dict[str, str]] = {
    "heating": HEIZEN,
    "preheating": HEIZEN,
    "defrosting": HEIZEN,
    "cooling": KUEHLEN,
    "drying": ENTFEUCHTEN,
    "fan": LUEFTEN,
    "off": AUS,
}

#: Ist-Betriebsarten, die **keine Richtung** nennen und deshalb auf den
#: eingestellten Modus zurückfallen, statt ihn zu verwerfen (#399).
#:
#: ⚠ **Eine eigene Menge und kein `if aktion == "idle"`.** HA-Integrationen
#: melden denselben Zustand unter mehreren Namen; wer hier einen zweiten Fall
#: findet, trägt ihn ein, statt eine zweite Bedingung danebenzustellen — das
#: ist dieselbe Bauform wie `_KEIN_ZUSTAND` darunter.
_AKTION_OHNE_RICHTUNG: Final[frozenset[str]] = frozenset({"idle"})

# States, die HA für „gerade nichts zu sagen" benutzt. Sie sind **kein**
# Betriebsmodus und dürfen nicht zu `unbestimmt` werden: `unbestimmt` heißt
# „das Gerät lief, eedc kann die Seite nicht zuordnen", diese hier heißen
# „eedc hat gar nicht hingesehen". Der Unterschied trägt später die
# Abdeckungs-Kennzahl (Konzept §3.3).
_KEIN_ZUSTAND: Final[frozenset[str]] = frozenset({"unknown", "unavailable", "none", ""})


# ── Die Werte-Tabelle nach außen (P-433-0, Konzept #433 E12, 24.10.2026) ─────
#
# Der Kanon ist eine **feste Vorgabe**: das Mapping von Herstellerwörtern auf
# diese Texte baut der Anwender in Home Assistant (Template-Sensor, Handbuch
# Wärme & Klima, Weg B) — eedc pflegt keine Synonyme nach (Gernot 24.10.:
# Herstellerwörter sind nicht einholbar). Damit die Vorgabe sichtbar ist, zeigt
# die Zuordnungs-Fläche sie am Feld, und der Daten-Checker nennt sie, wenn ein
# zugeordneter Sensor etwas anderes liefert.
#
# ⛔ **Beide Leser bekommen die Liste von HIER, abgeleitet aus
# `_ZUSTAND_ZU_KANON`** — eine getippte zweite Liste im Client oder im
# Meldungstext wäre die Drift, gegen die dieser Kanon gebaut ist (P4-Klasse).

#: Die Zustände, die eedc kennt und **bewusst** auf `unbestimmt` legt (`auto`,
#: `heat_cool`, `automatik` — das Gerät entscheidet selbst, D1/D2). Sie sind
#: kein unbekannter Wert: wer sie liefert, bekommt keinen Checker-Hinweis.
UNBESTIMMT_ZUSTAENDE: Final[frozenset[str]] = frozenset(
    roh for roh, kanon in _ZUSTAND_ZU_KANON.items() if kanon == UNBESTIMMT
)


def ist_bekannter_betriebsmodus_wert(zustand: Optional[str], *, codes: bool = False) -> bool:
    """Steht dieser rohe State in der Werte-Tabelle (`_ZUSTAND_ZU_KANON`)?

    Groß-/Kleinschreibung und Randleerzeichen sind egal — dieselbe Aufbereitung
    wie in `normalisiere_betriebsmodus`. Die bewusst unbestimmten Zustände
    (`UNBESTIMMT_ZUSTAENDE`) zählen als bekannt. ``None`` und die Nicht-Zustände
    (`unknown`, `unavailable`, leer) sind **kein** Wert und damit auch kein
    unbekannter: die Frage stellt sich für sie nicht (Aufrufer prüfen vorher). Die MQTT-Codes
    zählen nur mit ``codes=True`` (MQTT-Weg) — eine Ziffer aus einem HA-Sensor bleibt unbekannt.
    """
    if zustand is None:
        return False
    return _kanon_aus_tabelle(_aufbereitet(zustand, codes), codes) is not None


def betriebsmodus_werte_je_betriebsart(*, codes: bool = False) -> list[dict]:
    """Die Werte-Tabelle, gruppiert nach Betriebsart — in Kanon-Reihenfolge.

    ``codes`` (MQTT-Weg, HA-Bauform §9): die Zahlencodes als letzter Wert je Gruppe; ohne den Schalter
    fehlen sie — am HA-Feld wären sie ein Versprechen, das der HA-Pfad nicht einlöst.

    Returns:
        ``[{"kanon": "heizen", "label": "Heizen", "werte": ["heat", "heizen"]}, …]``;
        `unbestimmt` steht zuletzt (die Zustände, die eedc kennt, aber keiner
        Seite zuschlägt). Die Werte stehen in der Reihenfolge der Tabelle
        (erst die HA-Schreibweise, dann die deutschen).
    """
    gruppen: dict[str, list[str]] = {k: [] for k in BETRIEBSMODUS_KANON}
    for roh, kanon in _ZUSTAND_ZU_KANON.items():
        if roh in MQTT_CODES and not codes:
            continue
        gruppen[kanon].append(roh)
    return [
        {"kanon": k, "label": BETRIEBSMODUS_LABEL[k], "werte": werte}
        for k, werte in gruppen.items() if werte
    ]


def betriebsmodus_werte_klartext(*, codes: bool = False) -> str:
    """Die Werte-Tabelle als ein Satz für Meldungstexte (Daten-Checker).

    Beispiel: ``„Heizen (heat, heizen) · … · Aus (off, aus); als unbestimmt
    gezählt: auto, heat_cool, automatik"``.
    """
    teile, unbestimmt = [], []
    for g in betriebsmodus_werte_je_betriebsart(codes=codes):
        if g["kanon"] == UNBESTIMMT:
            unbestimmt = g["werte"]
        else:
            teile.append(f"{g['label']} ({', '.join(g['werte'])})")
    satz = " · ".join(teile)
    if unbestimmt:
        satz += f"; als unbestimmt gezählt: {', '.join(unbestimmt)}"
    return satz


def betriebsmodus_codes_klartext() -> str:
    """Die Zahlencodes der Werte-Tabelle als ein Satz (Registry-Hinweis am MQTT-Topic, HA-Bauform §9).

    Beispiel: ``„0 Aus · 1 Heizen · 2 Warmwasser · 3 Kühlen · 4 Lüften · 5 Entfeuchten"``. Aus
    `_ZUSTAND_ZU_KANON` abgeleitet (die Schlüssel, die eine Ganzzahl sind) — keine zweite Liste.
    """
    codes = sorted((int(roh), kanon) for roh, kanon in _ZUSTAND_ZU_KANON.items() if roh.isdigit())
    return " · ".join(f"{code} {BETRIEBSMODUS_LABEL[kanon]}" for code, kanon in codes)


def normalisiere_betriebsmodus(
    zustand: Optional[str],
    hvac_action: Optional[str] = None,
    *,
    codes: bool = False,
) -> Optional[str]:
    """Roher HA-State → Kanon-Wert, oder ``None`` wenn es keinen Modus gibt.

    Args:
        zustand: der State der `climate`-Entität (bzw. eines Template-Sensors),
            z. B. ``"heat"``, oder der Payload eines MQTT-Modus-Topics.
            Groß-/Kleinschreibung und Randleerzeichen sind egal.
        codes: nur der MQTT-Weg setzt ihn (HA-Bauform §9) — dann gelten die Zahlencodes
            ``"0"`` … ``"5"`` (auch als ``"1.0"``). Ohne ihn ist eine Ziffer ein unbekannter
            Wert (⇒ ``unbestimmt``): ein HA-Sensor mit «1» ist ein Hersteller-Rohcode.
        hvac_action: optional der Ist-Betrieb (Attribut ``hvac_action``). Er
            wird nie verlangt (D2) und **verfeinert**, wo er da ist: Nennt er
            eine **Richtung** (heating/cooling/drying/fan) oder ``off``,
            schlägt er den eingestellten Modus. Nennt er **keine** — heute
            ``idle`` —, fällt die Auswertung auf den eingestellten Modus
            zurück, statt ihn zu verwerfen (**#399**). Ein `hvac_action`, das
            eedc gar nicht kennt, wird ignoriert.

    Returns:
        Einen Wert aus {@link BETRIEBSMODUS_KANON}, oder ``None`` für
        „kein verwertbarer Zustand" (Entity fehlt, `unknown`, `unavailable`).

        ⚠ ``None`` und ``"unbestimmt"`` sind **nicht** dasselbe und dürfen nie
        ineinander übersetzt werden: ``None`` heißt „nicht hingesehen",
        ``unbestimmt`` heißt „hingesehen, Seite nicht zuordenbar". Genau diese
        zwei Fälle muss der Anwender später unterscheiden können.
    """
    # Nennt der Ist-Betrieb eine RICHTUNG, gewinnt er — er sagt, was das Gerät
    # wirklich tut (D2).
    ohne_richtung = False
    if hvac_action is not None:
        aktion = str(hvac_action).strip().lower()
        if aktion in _AKTION_ZU_KANON:
            return _AKTION_ZU_KANON[aktion]
        # #399: `idle` nennt keine Richtung. Es darf den eingestellten Modus
        # nicht verwerfen — es fällt auf ihn zurück. Steht dort eine Richtung
        # (`cool` bei Klausnn), gehört die Stunde dorthin, auch wenn der
        # Verdichter gerade pausiert.
        ohne_richtung = aktion in _AKTION_OHNE_RICHTUNG

    if zustand is None:
        # ⚠ **Der Unterschied, der D6 trägt.** Ohne `idle` heißt „kein
        # Zustand" weiterhin `None` = *„nicht hingesehen"*. Mit `idle` haben
        # wir sehr wohl hingesehen — das Gerät hat sich gemeldet, es lief und
        # wartete (kingcap1s 10 W Standby). Das ist `unbestimmt`, nicht `None`;
        # sonst verlöre die Abdeckungs-Kennzahl genau die Stunden, die sie
        # zählen soll.
        return UNBESTIMMT if ohne_richtung else None
    roh = _aufbereitet(zustand, codes)
    if roh in _KEIN_ZUSTAND:
        return UNBESTIMMT if ohne_richtung else None

    # Unbekannter, aber vorhandener Wert: das Gerät hat etwas gemeldet, eedc
    # kann es nur nicht einordnen. Das ist `unbestimmt`, nicht `None` — sonst
    # sähe die Abdeckungs-Kennzahl aus wie ein Sensor-Ausfall.
    return _kanon_aus_tabelle(roh, codes) or UNBESTIMMT


# ── Die gemessene Ruhe (P-433-1 S1-4, Konzept #433 E6, 24.10.2026) ─────────
#
# `idle` verfeinert den Kanon-Wert nicht (#399, oben) — der bleibt «heizen»,
# wenn das Gerät auf Heizen steht und der Verdichter pausiert. Was `idle` aber
# **misst**, ist eine Aussage über den Augenblick: «läuft gerade nicht». Die
# Live-Sichten zeigen sie als **Zusatz** neben dem Kanon-Wert («Heizen ·
# Leerlauf»), nie an seiner Stelle: HA-Sensor, MQTT-Topic und Aufteilung lesen
# weiter allein den Kanon-Wert (`lade_betriebsmodus_live`).
#
# ⛔ **Keine Schwelle** (E6, Konzept §3): eine 8-W-Wärmepumpe ohne `idle` bleibt
# «Heizen». Ruhe aus der Leistung abzuleiten erfände sie aus dem Rauschen.

#: Die Aktion «gerade in Ruhe» — der einzige Wert, den die Live-Sichten heute kennen.
LEERLAUF: Final[str] = "leerlauf"

#: Aktion → Klartext, aus demselben Grund hier wie `BETRIEBSMODUS_LABEL`.
BETRIEBSMODUS_AKTION_LABEL: Final[dict[str, str]] = {LEERLAUF: "Leerlauf"}

#: Kanon-Werte, neben denen ein «Leerlauf» nichts sagt: «Aus» sagt es schon,
#: und `unbestimmt` hat im Live-Bild keinen Klartext (`BETRIEBSMODUS_LIVE_OHNE_KLARTEXT`).
_OHNE_AKTION: Final[frozenset[str]] = frozenset({AUS, UNBESTIMMT})


def betriebsmodus_aktion(kanon: Optional[str], hvac_action: Optional[str]) -> Optional[str]:
    """Die gemessene Aktion neben dem Kanon-Wert — heute nur ``LEERLAUF`` aus ``idle``.

    Args:
        kanon: das Ergebnis von `normalisiere_betriebsmodus` für dasselbe Paar.
        hvac_action: der rohe Ist-Betrieb (Attribut ``hvac_action``).

    Returns:
        ``LEERLAUF``, wenn der Ist-Betrieb eine Aktion **ohne Richtung** meldet
        (`_AKTION_OHNE_RICHTUNG`) und der Kanon-Wert eine Betriebsart ist; sonst
        ``None``. Andere Aktionen werden nicht erfunden: ``heating`` & Co. sind
        schon im Kanon-Wert enthalten.
    """
    if hvac_action is None or kanon is None or kanon in _OHNE_AKTION:
        return None
    if str(hvac_action).strip().lower() in _AKTION_OHNE_RICHTUNG:
        return LEERLAUF
    return None


def betriebsmodus_klartext(zustand: Optional[str], *, codes: bool = False) -> Optional[str]:
    """Roher HA-State → deutscher Klartext für die Zuordnungs-Fläche (F-53).

    Args:
        zustand: der State der zugeordneten Entität, z. B. ``"cool"``.

    Returns:
        Den Klartext aus {@link BETRIEBSMODUS_LABEL}, oder ``None``, wenn es
        keinen verwertbaren Zustand gibt (`unknown`, `unavailable`, leer).

    ⚑ **Warum der Klartext und nicht der Rohwert allein:** Die Fläche soll
    nicht nur zeigen, dass *etwas* ankommt, sondern ob eedc es **versteht**.
    Eine unbekannte Herstellerschreibweise erscheint hier als „Unbestimmt" —
    und genau die landet später in der Zeile „nicht aufgeteilt", statt einer
    Seite zugeschlagen zu werden. Wer nur ``cool`` läse, sähe den Unterschied
    zwischen „verstanden" und „durchgewinkt" nicht.

    ⚠ Bewusst **ohne** ``hvac_action``: die Fläche zeigt, was an *diesem* Feld
    zugeordnet ist. Die Verfeinerung durch den Ist-Betrieb passiert im
    Aggregator, nicht in der Anzeige.
    """
    kanon = normalisiere_betriebsmodus(zustand, codes=codes)
    if kanon is None:
        return None
    # ⚑ **Direkt indiziert, kein `.get(..., fallback)`.** Der erste Entwurf
    # hatte einen — und ein Sprengsatz darauf blieb STUMM: `normalisiere_…`
    # liefert ausschließlich Kanon-Werte, und die stehen vollzählig in
    # `BETRIEBSMODUS_LABEL`. Der Fallback war damit unerreichbarer Code, der
    # aussah wie eine Absicherung. Die echte Gefahr ist eine **siebte
    # Betriebsart ohne Label**, und die fängt kein Fallback, sondern der
    # Wächter `test_jeder_kanon_wert_hat_ein_label` — hier knallt sie dann
    # sichtbar statt still ein falsches Wort anzuzeigen.
    return BETRIEBSMODUS_LABEL[kanon]


#: Der Feld-Key der Modus-Zuordnung — mit Innengeräte-Liste heißt er
#: `betriebsmodus-3`, deshalb wird überall über `basis_feld_key` verglichen.
MODUS_FELD_KEY: Final[str] = "betriebsmodus"


def modus_quelle(live: Optional[dict]) -> Optional[str]:
    """Die **eine** Modus-Quelle eines Geräts — oder ``None``.

    Args:
        live: der ``live``-Block **einer** Investition aus dem
            ``sensor_mapping`` (``{feld_key: entity_id}``).

    Returns:
        Die Entity-ID der Modus-Quelle, oder ``None``, wenn es **keine** oder
        **mehr als eine verschiedene** gibt.

    ⭐ **Warum es diese Funktion gibt und warum sie hier steht** (N-340). Der
    Zähler dieses Geräts ist **einer** — bei externer Messung eine Steckdose
    am Außengerät. Die Aufteilung schreibt ``modus_strom_*_kwh`` je
    **Investition**. Zwischen N Signalen und einer Zahl muss also eine Regel
    stehen; bis zum 27.08.2026 stand dort **keine**, sondern die
    Einfüge-Reihenfolge des Mappings (``ergebnis[inv_id] = modus``, an
    **beiden** Lesestellen — die letzte Entität gewann, still).

    ⚠ **Mehrere Zuordnungen auf DIESELBE Entität sind eine Quelle**, und das
    ist der Normalfall: Der Modus gehört dem Außengerät, nicht dem Innengerät
    (Konzept D3 — in einer 2-Rohr-Anlage tut ein Innengerät auf „Heizen"
    zwischen kühlenden nichts). Wer alle drei Innengeräte auf dieselbe
    `climate`-Entität legt, bekommt seine Aufteilung wie bisher.

    ⛔ **Verschiedene Entitäten ergeben KEINEN Anlagen-Modus, und eedc rät
    keinen** (ADR-002/P4). Die Zusammenführung bräuchte ein physikalisches
    Modell der fremden Maschine — ob ein lüftendes Innengerät neben einem
    heizenden vorkommt, ob das Außengerät beim Enteisen etwas meldet, ob
    `dry` kühlseitig läuft. Das weiß der Anlagenbesitzer, nicht eedc. Er baut
    sich die Zusammenführung als Template-Sensor in Home Assistant und ordnet
    **dessen** Ergebnis zu; das Handbuch führt die Vorlage. **Der
    Daten-Checker nennt den Fall**, damit die Lücke nicht schweigt.
    """
    if not isinstance(live, dict):
        return None
    # Lokaler Import: `field_definitions` importiert seinerseits aus dieser
    # Datei (der Kanon ist die Quelle der Feldnamen) — ein Top-Level-Import
    # wäre ein Zyklus. Dasselbe Muster wie bei `_KANON_RANG`.
    from backend.core.field_definitions import basis_feld_key

    quellen = {
        str(entity)
        for feld, entity in live.items()
        if entity and basis_feld_key(str(feld)) == MODUS_FELD_KEY
    }
    return quellen.pop() if len(quellen) == 1 else None


def modus_aus_zustaenden(werte: Optional[dict]) -> Optional[str]:
    """Der **eine** Modus eines Geräts aus seinen MQTT-Werten — oder ``None`` (HA-Bauform §9, S1-4).

    Args:
        werte: die Live-Werte **eines** Geräts aus dem MQTT-Inbound-Cache (``{key: roh}``); gelesen
            werden nur die Modus-Keys (``betriebsmodus``, ``betriebsmodus-3`` …).

    Returns:
        Den Kanon-Wert, wenn alle Modus-Keys mit verwertbarem Zustand **denselben** Kanon-Wert
        melden; ``None`` ohne verwertbaren Zustand oder bei **verschiedenen** Kanon-Werten.

    ⚠ **Dieselbe Regel wie `modus_quelle` (N-340), auf Werte statt Entitäten:** Ein MQTT-Topic hat
    keine Entität, mehrere Topics desselben Geräts (Innengeräte-Suffix) sind gleichberechtigt. Sagen
    sie dasselbe, ist es eine Aussage; widersprechen sie sich, rät eedc nicht (ADR-002/P4) — das
    Gerät fehlt, wie ein HA-Gerät mit zwei verschiedenen `climate`-Entitäten. Verglichen wird der
    Kanon-Wert: «1» und «heizen» sind derselbe Modus. Der MQTT-Weg: die Zahlencodes gelten (``codes=True``).
    """
    if not isinstance(werte, dict):
        return None
    from backend.core.field_definitions import basis_feld_key

    modi = {
        normalisiere_betriebsmodus(roh, codes=True)
        for key, roh in werte.items()
        if basis_feld_key(str(key)) == MODUS_FELD_KEY
    } - {None}
    return modi.pop() if len(modi) == 1 else None
