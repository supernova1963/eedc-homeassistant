# E-Mobilität in eedc — Wallbox, E-Auto, Ladung

> **Pflichtlektüre.** Wer im Bereich E-Mobilität etwas ändert (Code, Tests, Doku, Daten-Checker), liest dieses Dokument
> vorher ganz. Der Hook `scripts/fachregeln-hook.py` verweigert in einer Sitzung die erste Änderung an einer Datei des
> Bereichs, bis es gelesen ist (`docs/FACHREGELN.md`, Bereich «E-Mobilität», Abschnitt «Pflichtlektüre»). Grenze des
> Hooks: er sperrt nur die Datei-Werkzeuge (Edit, Write, MultiEdit, NotebookEdit); eine Änderung über die Shell und einen
> Vorschlag im Gespräch sperrt er nicht — die Regel gilt dort trotzdem.
>
> **Was hier steht und was nicht.** Die Regeln entscheidet Gernot gemeinsam mit der Sitzung; sie stehen mit Status,
> Entscheid und Quelle in [`docs/FACHREGELN.md`](FACHREGELN.md), Bereich «E-Mobilität», Sätze E-1 bis E-20. Dieses
> Dokument erklärt und verbindet sie, es entscheidet nichts. Formeln stehen in [`docs/BERECHNUNGEN.md`](BERECHNUNGEN.md),
> Felder und Größen in den erzeugten Übersichten. Widerspricht ein Satz hier den Fachregeln oder dem Code, ist das ein
> Fehler: anhalten und melden. Stand 16.12.2026, nach Stufe 4 des Vorhabens «E-Mobilität abschließen»; ergänzt
> 23.12.2026 (§5: Situation 20 und Absatz «Demo-Datensatz»).
> Ersetzt das Konzept vom 28.8.2026 (`docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md`).

## 1. Grundsätze

1. **Die Heimladung kommt von der Ladeseite** — Wallbox, Ladekarte (Chip), evcc (E-1). Ein E-Auto kann nicht
   unterscheiden, ob PV- oder Netzstrom geladen wurde; Gernot 13.12.2026: «Ein E-Auto kann nicht wissen woher der Strom
   kommt!!!!» (E-1).
2. **«Heim: gesamt» am E-Auto ist die Zahl, die Wallbox oder evcc diesem Auto zuordnen** (Zähler je Chip an der Wallbox,
   Fahrzeug-Zähler von evcc) — nie ein Sensor der Fahrzeug-Seite (E-4b). Nötig ist sie bei mehreren Fahrzeugen, beim
   Dienstwagen und um Gäste zu trennen; ein einzelnes Auto an einer Wallbox braucht sie nicht.
3. **«Heim: PV» und «Heim: Netz» am privaten E-Auto sind keine Eingabefelder** (E-2, E-4, E-14): kein Sensor, kein
   MQTT-Topic, nicht im Monatsabschluss, nicht in der CSV-Vorlage. Den PV-Teil trägt die Wallbox («Ladung PV»).
   Gespeicherte Werte und bestehende Zuordnungen zählen weiter, bis der Anwender sie löst. Der Dienstwagen behält die
   Felder (E-6).
4. **Die Wallbox ist die Summe aller Ladungen an ihr.** Autos mit Zahl je Auto tragen diese, die Wallbox trägt den Rest;
   der Rest geht nach Kilometern an die privaten Autos ohne Zahl, sonst heißt er «Nicht zugeordnet» (E-4b, E-17).
5. **eedc schätzt keinen Fahranteil** (E-16). Ohne Kilometer gibt es keinen Verbrauch je 100 km; beim Plug-in-Hybrid
   ohne Kilometer-Wert auch keine E-Mob-Ersparnis (E-15, E-19).
6. **Abgeleitet wird ein Anteil, nie eine kWh** (E-10); Tage und Monate ohne Ableitung werden nicht rückwirkend neu
   gerechnet (E-11).
7. **Drei Näherungen bleiben und sind gekennzeichnet** (E-18): Fahrverbrauch als Schätzung der Heimladung, wenn über sie
   nichts bekannt ist · Verbrauch je 100 km aus der Ladung · abgeleiteter PV-Anteil.
8. **In die Community geht kein geschätzter Wert** (E-12); «Ladung je 100 km» ist ein eigenes Feldpaar (E-20).
9. **Jede Prüfung am E-Auto fragt zuerst `ist_dienstlich`** (E-8) **und die Fahrzeugart** (E-15).
10. **Wortwahl** (E-3): über die Werte an «Heim: gesamt / PV / Netz» steht nie, das Auto erfasse oder kenne seine
    Heimladung. Die verbotenen Wendungen stehen in `docs/FACHREGELN.md` (Bereich «E-Mobilität», «Verbotene Wendungen»;
    Wächter `test_fachregeln_waechter.py`). Richtig ist etwa: «die Zahl je Auto an „Heim: gesamt“», «Autos mit Zahl je
    Auto», «die Zahl, die Wallbox oder evcc dem Auto zuordnen».

## 2. Geräte und Fahrzeugart

- **Wallbox** — führt Ladung und «Ladung PV», optional «Netzbezug zum Wallbox-Tarif», Zustand und Sitzung. In der
  Kapitalrechnung kein eigener Ertrag neben dem E-Auto (E-9).
- **E-Auto, Fahrzeugart «Elektroauto»** — km, Fahrverbrauch («Verbrauch»), externe Ladung, V2H, «Heim: gesamt» als Zahl
  je Auto, Live-Werte des Fahrzeugs.
- **E-Auto, «Plug-in-Hybrid»** — wie Elektroauto; das km-Feld heißt «Elektrisch gefahrene km». Kein Fahranteil, kein
  Kraftstoff-Posten (E-16).
- **E-Auto, «Gastfahrzeug»** — nur geladene kWh, wenn die Ladeseite sie ihm an «Heim: gesamt» zuordnet. Keine km, keine
  Ersparnis, keine Kosten, nicht in der Kapitalrechnung (E-15).
- **Dienstwagen** (Schalter am E-Auto) — Heim-Felder immer (E-6); keine E-Mob-Ersparnis, eigener Posten «Dienstliche
  Ladekosten», in Auswertungen → ROI «nicht bewertet» (E-7).

Die Fahrzeugart ist der Parameter `fahrzeugart` am E-Auto (`elektroauto` · `plug_in_hybrid` · `gastfahrzeug`), gelesen
über `core/investition_parameter.py::fahrzeugart`; einen eigenen Investitions-Typ gibt es nicht (E-15). Gast und
Dienstwagen zugleich gibt es nicht. Ein bestehender Hybrid (gepflegter «Eigener Verbrauch (L/100 km)») wird beim Start
und in POST/PUT der Investition umgestellt (`services/eauto_wirtschaftlichkeit.py::fahrzeugart_aus_altbestand`); seine km
zählen erst ab «Kilometer bestätigen» oder einer neuen km-Zuordnung (`km_bestaetigt_ab`, E-19 Satz 4).

## 3. Felder

Feldnamen, Einheiten, Code-Orte und Tests stehen nur in den erzeugten Übersichten — hier keine zweite Liste:

- [`docs/UEBERSICHT-GROESSEN.md`](UEBERSICHT-GROESSEN.md) — Eingabefelder, Monatsgrößen `EmobFakten`, Kennwerte,
  HA-Export-Sensoren.
- [`docs/SENSOR-REFERENZ.md`](SENSOR-REFERENZ.md) — Abschnitte «E-Auto» und «Wallbox»: Monatserfassung, Live-Felder.
- [`docs/MQTT_INBOUND.md`](MQTT_INBOUND.md) — Topics je Gerätetyp (E-Auto, Wallbox) sowie Zustand und Sitzung.

Was die Felder bedeuten:

- **Ladung / «Ladung PV» an der Wallbox** — was die Ladeseite gezählt hat; der Netz-Teil ist der Rest
  (`ladung_netz_kwh = max(0, Ladung − PV)`, BERECHNUNGEN «PV-Anteil der Heimladung», Nachtrag N8).
- **«Heim: gesamt»** (`ladung_kwh`) — die Zahl je Auto. Ohne Wallbox trägt es die Heimladung von Hand oder aus einem
  Sensor der Ladeseite. Ein Altwert ohne Herkunft («legacy:unknown») zählt nur ohne Wallbox in Betrieb.
- **«Heim: PV», «Heim: Netz»** (`ladung_pv_kwh`, `ladung_netz_kwh`) — Restant (E-2); gelesen werden gespeicherte Werte und
  bestehende Zuordnungen, beim Dienstwagen auch neue. Die eine Stelle der Regel:
  `core/field_definitions/heimladung.py::pv_netz_ohne_eingabe`.
- **«Verbrauch»** am E-Auto (`verbrauch_kwh`) — der Fahrverbrauch aus der Batterie, nicht die Heimladung.
- **Gefahrene km** (`km_gefahren`) — beim Plug-in-Hybrid nur die elektrisch gefahrenen (Text am Feld, §7).
- **Externe Ladung** (kWh, €) — am Auto; an der Wallbox-Zeile nur als Altbestand (BERECHNUNGEN, N-728).

## 4. Rechenregeln

Je Regel ein Absatz; die Formel steht in BERECHNUNGEN, der Code-Ort dahinter.

**4.1 Heimladung je Auto und Rest der Wallbox** (E-4b, E-17, E-19 Satz 1–2). Je Monat tragen Autos mit Zahl je Auto
diese («Heim: gesamt» geteilt mit dem PV-Anteil der Wallbox; gespeicherte «Heim: PV/Netz» gehen vor). Rest = Summe der
privaten Wallboxen − Summe dieser Zahlen, nie unter 0. Der Rest geht nach km an die privaten Autos ohne Zahl (bei 0 km zu
gleichen Teilen), sonst ist er «Nicht zugeordnet». Ein Gastfahrzeug mit Zahl wird vom Rest abgezogen und steht als
«Gastfahrzeuge» daneben; ohne Zahl ist es wirkungslos (E-4c). Ist kein Fahrzeug in Betrieb (ein Gast zählt nicht), ist die
Wallbox das private Auto. Ohne private Wallbox trägt jedes Auto seine Zahl, sonst gilt die Näherung 4.8 (a).
BERECHNUNGEN «Heimladung und Fahrverbrauch — zwei verschiedene Mengen (ab N-555)», Regeln 1–3. Code:
`services/eauto_wirtschaftlichkeit.py::entscheide_emob_heimladung` (die eine Funktion), Schritte in
`services/emob_heimladung_phasen.py` (`_rest_der_wallbox`, `_rest_an_die_autos`); Ergebnis in `EmobFakten`
(`je_auto`, `gast_je_auto`, `rest_*`); die Zeilen «Nicht zugeordnet» und «Gastfahrzeuge» aus
`services/monats_fakten/ableitungen.py::emob_nicht_zugeordnet_und_gast`.

**4.2 Ladevorgänge je Auto** (Regel 9). Liegt an «Heim: gesamt» ein Zähler, der am Ende eines Ladevorgangs springt
(evcc-Fahrzeug-Zähler), ordnet die Tagesberechnung jeden Sprung den Stunden der Wallbox zu; die Menge ist der Sprung.
BERECHNUNGEN «Ladevorgänge je Auto — Regel 9»; `services/emob_ladebloecke.py`.

**4.3 Tag und Stunde.** Ist eine Wallbox mit Zähler in Betrieb, zählt am Tag und in der Stunde die Wallbox; die Zähler an
«Heim: …» zählen nicht zusätzlich. BERECHNUNGEN, Absatz «Tag und Stunde» im Abschnitt von 4.1;
`services/snapshot/komponenten_beitraege.py`.

**4.4 PV-Anteil: erfasst, sonst abgeleitet** (E-10, E-11, E-18 c). Ein erfasster PV-Wert gewinnt, auch 0. Sonst leitet
eedc den Anteil je Stunde aus Ladung, Netzbezug und Einspeisung ab («Einspeise-Deckung»; die Speicherentladung zählt zur
PV-Deckung) und wendet ihn auf die Monatsladung an. BERECHNUNGEN «PV-Anteil der Heimladung: gemessen, sonst abgeleitet»;
`core/berechnungen/pv_anteil_ladung.py`, `services/emob_ladeanteil.py`.
**0 gegen «kein Wert»** (N-878, E-11b). Eine erfasste 0 an «Ladung PV» zeigt 0 %. Ein Monat ohne Wert (weder erfasst noch
abgeleitet) ist «keine Aussage»: über mehrere Monate zählen nur die Monate mit Wert, ohne einen solchen Monat zeigt eedc «—».
Die eine Frage «trägt die Zeile eine Aufteilung?» stellt `core/field_definitions/reader.py::hat_pv_aufteilung`; die Menge
heißt `EmobFakten.ladung_mit_pv_wert_kwh`. **Eine 0 aus Home Assistant an «Ladung PV» ist 0** (Grundregel Quellentreue, CLAUDE.md): der Monatsabschluss
schlägt sie als «0 — kein Zuwachs» vor (HA-Statistik und MQTT), Statistik-Import, Vorschau und «Aus HA laden» übernehmen
sie, eine gespeicherte 0 ersetzt der Import nur mit «überschreiben» (Regel 4; seit N-881 an jedem Zählerfeld, die Liste
`HEIMLADE_MENGEN_FELDER` ist entfallen — BERECHNUNGEN «Eine 0 aus Home Assistant ist 0»). Steht der PV-Zähler, obwohl mit PV geladen wurde, zeigt eedc 0 % — wie Home Assistant den Zähler
führt; den abgeleiteten Anteil gibt es erst, wenn der Anwender das Feld leert und so speichert. Die 0 aus Home Assistant
bleibt dabei ein Vorschlag: beim nächsten Öffnen des Monats setzt der Monatsabschluss sie wieder ins leere Feld (Vorgabe
N-843), und der Statistik-Import schreibt sie ohne «überschreiben» in das leere Feld (Vorschau «fehlt lokal»), außer der
Monat wird dort abgewählt (gemessen 21.12.2026 an einer Testwelt mit HA-Stub).

**4.5 Netzladung und Preis.** Vorrang der Netzladung für Geld: Zähler «Netzbezug zum Wallbox-Tarif» → evcc-Regel bzw.
Ladung − PV → Tagesquote. Die Netzladung kostet den Wallbox-Tarif des Monats, die PV-Ladung den Preis, zu dem der
Eigenverbrauch sie gutschreibt («Eine kWh ist einmal Geld», N-672). BERECHNUNGEN «E-Mob-Ersparnis im Cockpit» (Kästen
N-672, N-771, F11) und «Welcher Strompreis die Ladung bewertet»; `core/field_definitions/reader.py::netzladung_des_zaehlers`,
`core/berechnungen/heimladung_kosten.py`.

**4.6 Kilometer** (E-15, E-16, E-19). Die eine Stelle für «zählt dieser Monat mit seinen km»:
`core/investition_parameter.py::km_des_monats`; die Verteilung des Rests liest `km_der_verteilung`, der Tag
`km_des_tages`. Elektroauto: ein fehlender Wert zählt 0. Plug-in-Hybrid: ein fehlender Wert ist «nicht erfasst», eine
eingetragene 0 ist ein Wert; km zählen erst ab `km_bestaetigt_ab`. Gast: keine km. BERECHNUNGEN «Kilometer, V2H und
Ladevorgänge des Monats» und «Plug-in-Hybrid: elektrisch gefahrene Kilometer (ab E-16)».

**4.7 E-Mob-Ersparnis** (E-7, E-15, E-19 Satz 3). Benzinkosten des Vergleichs-Verbrenners über die km − Stromkosten der
ganzen Ladung (Netz, PV, extern), je Fahrzeug gerechnet und summiert (G20-2). Ein Elektroauto ohne km trägt seine
Stromkosten (Ersparnis negativ), ebenso ein Hybrid mit eingetragener 0. Ein Hybrid-Monat ohne km-Wert und ein Gast haben
keine Ersparnis; deren externe Ladekosten ziehen nichts ab. Der Dienstwagen zählt nicht mit. BERECHNUNGEN «E-Mob-Ersparnis
im Cockpit»; `services/eauto_wirtschaftlichkeit.py::berechne_eauto_ersparnis_periode`,
`services/monats_fakten/ableitungen.py::extern_euro_der_ersparnis`.

**4.8 Verbrauch je 100 km** (E-18 a/b, N-873). Je Auto und Monat: Fahrverbrauch ÷ km, sonst (Heimladung + Extern) ÷ km
(«Näherung über die Ladung»), sonst kein Wert; die Anlage summiert nur Autos mit km und Energie. (a) Ist über die
Heimladung nichts bekannt (kein Wert, keine Quelle, keine Wallbox mit Wert), zählt der Fahrverbrauch als Schätzung der
Heimladung (`quelle = "schaetzung"`, nie gespeichert). BERECHNUNGEN «Ø Verbrauch (kWh/100 km) — Quellen-Vorrang» und
«Anlage mit mehreren E-Autos — N-873»; `core/berechnungen/emob.py` (`eauto_effizienz_100km`, `eauto_effizienz_monat`),
`services/monats_fakten/ableitungen.py::eauto_effizienz_des_fakts`.

**4.9 CO₂** (E-19 Satz 3). `CO2_E-Mob` = Benzin-CO₂ der km − die ganze Heimladung × Strom-Faktor; die PV-Ladung gilt nicht
noch einmal als CO₂-frei (N-672). Ein Hybrid-Monat ohne km-Wert zählt nicht («CO₂ wie Geld»). BERECHNUNGEN «3.8
CO2-Bilanz», «Monatliche CO2-Berechnung»; `core/calculations.py::berechne_co2_bilanz` mit der Eingabe
`services/monats_fakten/ableitungen.py::emob_ladung_der_co2_bilanz`.

**4.10 ROI und Kapitalrechnung** (E-7, E-9, E-15, E-19 Satz 6). Die E-Auto-Zeile rechnet die Prognose aus der
Jahresfahrleistung (beim Hybrid die elektrische; leer ⇒ keine Prognose). Dienstwagen: «nicht bewertet», eingetragene
Kosten bleiben im Kapitaleinsatz. Gast: nicht in der Kapitalrechnung; Kosten weist das Speichern ab. Wallbox: ohne
gepflegtes «Ertrag/Jahr» «nicht bewertet». BERECHNUNGEN «3.4 E-Auto-Einsparung»;
`api/routes/investitionen/roi_standalone.py::_eauto_nicht_bewertbar`.

**4.11 Dienstliche Ladekosten** (E-7). Netz-Teil × Wallbox-Preis + PV-Teil × Netzbezugspreis (nicht
Einspeisevergütung), ein eigener Posten der Ergebnis-Leiter. BERECHNUNGEN «Die Ergebnis-Leiter» (Punkt «Dienstliche
Ladekosten sind ein eigener Posten», N-633) und §3.10; `core/berechnungen/dienstliche_ladekosten.py`.

**4.12 Community** (E-12, E-13, E-20). Die Sendung trägt Mengen ohne Schätzung (`eauto_summe_gemessen`,
`wallbox_summe_gemessen`) und das Feldpaar «Ladung je 100 km» (`eauto_verbrauch_basis_kwh` / `_km`): je privatem Auto mit
km und Energie die Zahl je Auto oder sein Teil vom Rest der Wallbox, nie die Schätzung, plus Extern. 0/0 heißt «kein
Wert», ohne privates E-Auto gibt es kein Paar. BERECHNUNGEN «Community: «Ladung je 100 km» — das Feldpaar der Sendung»;
`services/community_service.py::_feldpaar_ladung_je_100km`,
`services/monats_fakten/ableitungen.py::eauto_ladung_je_100km_des_fakts`; Handbuch Bedienung §5.2.

## 5. Situationen

Was eedc je Anlagen-Variante zeigt, woher die Zahl kommt und welcher Befund greift. Quellen (unter
`~/claude/eedc-werkzeug-daten/erhebungen/emob-abschluss-2026-12-15/`): **2a** = `stufe2/lagen-neu.json`
(Wallbox 200 kWh, davon 80 PV; Monats-Fakten und E-Auto-Hub) · **S4** = `stufe4/mess/tabelle-s4.txt` (Cockpit,
Verbrauch je 100 km) und `stufe4/sb/tabelle-sb.txt` (Feldpaar der Sendung) · **T** = Test in
`eedc/backend/tests/test_n555_stufe2_messung_je_auto.py` · **evcc** = `analyse-evcc-abgleich-2026-12-14.md`
(Kopie einer Anlage vom 6.12.2026) · **Lab** = Demo-Anlage im Test-Lab, Modell-Daten, über die Routen gelesen am
23.12.2026. «nicht gemessen» heißt: kein Beleg vorhanden.

| Nr | Situation | Was eedc zeigt | Woher die Zahl |
| --- | --- | --- | --- |
| 1 | Nur Wallbox, kein Fahrzeug | Wallbox = Heimladung; kein Feldpaar | Wallbox (sie ist das private Auto) |
| 2 | Wallbox + ein Auto mit km | 200 kWh, 20,0 kWh/100 km, Ersparnis 67,50 € | Rest der Wallbox |
| 3 | Wallbox + ein Auto ohne km | 200 kWh, Ersparnis −60,00 €, kein Verbrauch | Rest der Wallbox |
| 4 | Zwei Autos, B mit Zahl 50 ohne km | A 150, B 50; Anlage 15,0 kWh/100 km | Zahl je Auto, Rest an A |
| 5 | Gemischt: A Zahl, B, Hybrid, Gast | Paar 290/1200, Cockpit 24,2 kWh/100 km | Zahl, Rest nach km, Gast ab |
| 6 | Hybrid mit km neben Elektroauto | wie Elektroauto; Paar 200/1500 | Rest nach km |
| 7 | Hybrid ohne km-Wert, allein | 200 kWh, keine Ersparnis, kein Verbrauch | Rest der Wallbox |
| 8 | Auto ohne km neben Auto mit km | B 0, A 200 kWh | Rest nach km |
| 9 | Bestands-Hybrid, km nicht bestätigt | Ladung, keine Ersparnis, kein Verbrauch | Rest; seine km zählen nicht |
| 10 | Gast mit Zahl | Gast 50 als «Gastfahrzeuge», A 150 | Zahl je Auto |
| 11 | Gast ohne Zahl | ganze Wallbox bei den eigenen Autos (E-4c) | Rest der Wallbox |
| 12 | Nur Gast mit Zahl, kein eigenes Auto | Gast 50, Heimladung 150 | Wallbox − Gast |
| 13 | Gast mit Kosten (Import) | Befund, bis die Kosten entfernt sind | Investition |
| 14 | Dienstwagen mit Zahl | A 130 neben Gast 40 und Dienstwagen 30 | Zahl je Auto, fehlt im Rest |
| 15 | Dienstwagen ohne Zahl | A trägt die ganze Wallbox, 20,0 kWh/100 km | Fahrverbrauch (Schätzung) |
| 16 | Ohne Wallbox, Zahl am Auto | Paar 180/600, 30,0 kWh/100 km | «Heim: gesamt» + Extern |
| 17 | Ohne Wallbox, nur Fahrverbrauch | Cockpit 18,0; im Paar nur Extern 25/500 | Fahrverbrauch (Schätzung) |
| 18 | evcc: Wallbox-Zähler + PV aus evcc | Netz = Ladung − evcc-PV, siehe §7 | Wallbox, evcc |
| 19 | evcc-Fahrzeug-Zähler an «Heim: gesamt» | Ladevorgänge je Auto (Regel 9) | Sprünge des Zählers |
| 20 | Zahlen je Auto zusammen über der Wallbox | Autos tragen ihre Zahlen, Rest der Wallbox 0 | Zahl je Auto |

| Nr | Befund | Beleg |
| --- | --- | --- |
| 1 | — | T `test_s2_3_w1_nur_eine_wallbox_ist_das_private_auto`; S4 Lage w |
| 2 | — | 2a L2 (Auto A); S4 Lage h1 |
| 3 | `eauto_km_oder_ladung_fehlt` | 2a L1 E, L6 E; L6 H (Hybrid mit eingetragener 0: −60,00 €) |
| 4 | an B: `eauto_km_oder_ladung_fehlt` | 2a L3 E; S4 Lage h2 (Hybrid B mit Zahl 50: Paar 150/1000) |
| 5 | — | S4 Lage m |
| 6 | — | S4 Lage h4; 2a L4b (bestätigt, 1000 km, 20,0 kWh/100 km) |
| 7 | — | 2a L1 H; S4 Lagen h3, h5 (kein Paar-Wert) |
| 8 | Hybrid: `eauto_ladung_bei_anderem_auto` | 2a L2 E, L2 H; T `test_2b_befunde_fahrzeugart` |
| 9 | `eauto_hybrid_km_bestaetigen` | 2a L4, L5 (allein); S4 Lage h6 (neben Elektroauto: Paar 200/1000) |
| 10 | — | 2a L3 G; S4 Lage a3 (Gast 6: Paar 120/336) |
| 11 | `eauto_gast_ohne_zahl` | 2a L1 G, L2 G; S4 Lage g2; T `test_2b_befunde_fahrzeugart` |
| 12 | — | 2a L7; S4 Lage g3 (kein Paar) |
| 13 | `eauto_gast_mit_kosten` | T `test_2b_befunde_fahrzeugart` |
| 14 | — | 2a L8; S4 Lage g1 (Paar 130/1000) |
| 15 | `emob_dienstwagen_heimladung_fehlt` | T `test_s2_6_heimladung_am_dienstwagen_fehlt_hinweis`; S4 Lage d1 |
| 16 | — | S4 Lage o1 |
| 17 | — | S4 Lagen o2, o3 |
| 18 | `evcc_netzladung_abweichung` (nur mit Zähler des Versorgers) | evcc, Abweichung 3 (eine Anlage) |
| 19 | `emob_autos_mehr_als_wallbox` | nicht gemessen an echten Daten (evcc, «nicht geprüft») |
| 20 | `emob_autos_mehr_als_wallbox` | Lab, 04–06/2026 (z. B. 06/2026: Autos 435 kWh, Wallbox 130 kWh) |

**Zu Situation 20: zuerst die Wallbox prüfen.** Die Wallbox ist die Summe aller Ladungen an ihr (§1 Nr. 4). Liegen die
Zahlen je Auto zusammen über ihr, ist entweder der Wallbox-Wert unvollständig oder eine Zahl je Auto zu hoch. Am Lab
war es der Wallbox-Wert: ein zweites Auto war ergänzt worden, der von Hand erfasste Monatswert der Wallbox trug aber
nur die Ladung des ersten (208 / 39 / 130 kWh statt 438 / 307 / 435 kWh). Berichtigt wurde «Ladung gesamt» und
«Ladung PV» der Wallbox, nicht die Zahlen je Auto; danach ist der Befund weg. Befund-Text und Lösungsweg nennen die
Wallbox-Seite seit 4.4.4 als erste Ursache.

**Demo-Datensatz.** Der Demo-Datensatz des Produkts (`api/routes/import_export/demo_data.py`) ist Situation 2: eine
Wallbox, ein Elektroauto mit km. Die Heimladung samt PV-Teil steht an der Wallbox (`_demo_monat_wallbox`), das Auto
trägt keine Werte an «Heim: gesamt / PV / Netz» (E-14). Frisch geladen zeigt der Daten-Checker aus §6 nur `kein_ladetarif`,
`vergleichspreis_fehlt` und das bestandene `emob_doppelzaehlung_ok` (gemessen 23.12.2026 an einer leeren Datenbank über
die Routen).
Die Demo-Anlage im Test-Lab ist ein eigener Bestand mit zwei Autos; ihr Lieferant schickte bis 23.12.2026 Werte an
«Heim: PV» und «Heim: Netz» je Auto (Stand vor E-14) — die Zuordnungen sind gelöst («Bisherige Werte bleiben»), die
vier Topics gestrichen; seither tragen die Autos dort keine Zahl je Auto, der Rest der Wallbox geht nach km (4.1).
Ein Befund an der Lab-Demo-Anlage ist deshalb zuerst am frisch geladenen Demo-Datensatz gegenzuprüfen, bevor
`demo_data.py` geändert wird.

## 6. Daten-Checker

Die Befunde des Bereichs, abgelesen aus dem Katalog `eedc/backend/services/daten_checker/handgriffe.py` (Knopf in
Klammern, Abschnitt im Handbuch Daten-Checker davor); der Lösungsweg steht je Code in `docs/daten-checker/<code>.md`.

- Heimladung je Auto, §4.3.9: `emob_autos_mehr_als_wallbox` (Monat öffnen) · `emob_dienstwagen_heimladung_fehlt`
  (Monat öffnen) · `eauto_km_oder_ladung_fehlt` (Monat öffnen) · `emob_gleicher_sensor_wallbox_eauto` (Zuordnung prüfen)
  · `eauto_heim_pv_netz_zuordnung` (Zuordnung prüfen) · `eauto_ladung_bei_anderem_auto` (Zuordnung prüfen) ·
  `eauto_gast_ohne_zahl` (Zuordnung prüfen).
- E-Auto, §4.3.4: `eauto_hybrid_km_bestaetigen` · `eauto_gast_mit_kosten` (je Gerät bearbeiten).
- Stammdaten, §4.3: `eauto_fahrleistung_fehlt` · `eauto_alternativkosten_fehlen` · `wallbox_ladeleistung_fehlt` (je
  Gerät bearbeiten).
- Plausibilität, §4.5: `emob_pv_ladung_groesser_gesamt` (Monat öffnen) · `emob_wallbox_ladung_ungleich_pv_netz` (Monat
  öffnen).
- Tage, §4.19: `emob_doppelzaehlung_ok` (bestanden) · `emob_doppelzaehlung_tage` (Tage neu aufbauen).
- Benzinpreis, §4.24: `vergleichspreis_ok` (bestanden) · `vergleichspreis_fehlt` (Benzinpreise nachtragen).
- Strompreise, §4.2 und §4.2a: `kein_ladetarif` (Was gilt) · `wp_tarif_wallbox_netzbezug_zaehlt_nicht` (Tarif
  bearbeiten) · `evcc_netzladung_abweichung` und `wallbox_netzladung_groesser_gemeinsamer_netzbezug` (Zuordnung prüfen).
- Zustand und Sitzung, §4.26 und §4.27: `emob_zustand_wert_unbekannt` (Was gilt) · `emob_kennung_unbekannt` (Kennung
  eintragen).

Ein neuer Befund des Bereichs bekommt Code, Ziel oder Aktion, Lösungsweg-Datei und die Wächter W-1/W-2/W-13/W-14
(CLAUDE.md, Arbeitsmodus Nr. 2) und prüft zuerst `ist_dienstlich` und die Fahrzeugart (E-8, E-15).

## 7. Grenzen — was eedc nicht löst

Je Grenze: was der Anwender sieht · warum · wo es im Handbuch steht. Ohne anderen Verweis steht es in Handbuch Bedienung
§3.6a «Grenzen der E-Mobilität».

- **Gast ohne Zahl je Auto** (E-4c). Ohne Chips oder Fahrzeug-Zähler zählt die ganze Wallbox für die eigenen Autos, die
  Gast-Ladung auch. Warum: nur die Ladeseite kennt die Zuordnung. Der Daten-Checker nennt ein Gastfahrzeug ohne Zahl
  (`eauto_gast_ohne_zahl`). Damit ist der Ort der Grenze in der Doku benannt: dieser Absatz und Bedienung §3.6a.
- **Ladung ohne Ladevorgang in evcc.** Kommt die Menge vom Wallbox-Zähler und der PV-Teil von evcc, zählt eine Ladung, die
  evcc nicht als Ladevorgang erfasst hat, ganz als Netzstrom (11/2026 an einer Anlage: Netz 70,9 kWh in eedc gegen
  46,5 in evcc; 24,3 kWh ohne evcc-Ladevorgang). Mit einem Fahrzeug-Zähler an «Heim: gesamt» stünde sie in «Nicht
  zugeordnet» (nicht gerechnet).
- **Fahrzeug-Zähler an der Monatsgrenze** (ungeprüft). Fehlt der Fahrzeug-Zähler in Home Assistant über den Monatswechsel,
  steht ein Ladevorgang in der Monatsstatistik im Folgemonat (gemessen: Ladevorgang vom 28.10., 27,8 kWh, im November).
  Ob Regel 9 ihn dem Oktober zurückgibt, ist nicht gerechnet.
- **PV-Wert je Stunde bei evcc.** evccs PV-Wert springt nach dem Ende des Ladevorgangs; Stunde und Tag können PV ohne
  Ladung zeigen, der Monat stimmt (an einer Anlage: 30 von 99 PV-Stunden ohne Ladung in derselben Stunde).
- **Geld und CO₂ gegen evcc nicht vergleichbar.** evcc bewertet PV zur Einspeisevergütung und vergleicht mit Netzladen;
  eedc vergleicht mit einem Verbrenner und bewertet PV zum Preis der Eigenverbrauchs-Ersparnis (4.5).
- **Abgeleiteter PV-Anteil gegen evcc.** Er lag an einer Anlage 02–11/2026 um 2,5 Prozentpunkte über evcc (76,5 % gegen
  74,0 %), je Monat 0,0 bis 5,4 Punkte (Stundenmittelung, Speicherentladung als PV).
- **Kilometer aus evcc.** evcc führt Kilometerstände je Ladevorgang, keine gefahrenen km; km kommen aus einer anderen
  Quelle oder von Hand.
- **Plug-in-Hybrid.** eedc prüft nicht, ob ein Kilometer-Sensor nur elektrische Kilometer zählt (Text am Feld, E-19 Satz
  5), und erkennt keinen Hybrid, der als «Elektroauto» geführt wird (E-16).
- **«Nicht zugeordnet» bei einer Quelle, die 0 meldet.** Meldet die Ladeseite für ein Auto 0, ist das ein Wert: das Auto
  bekommt keinen Rest, die Ladung steht in «Nicht zugeordnet» (Regel 2: auch 0 ist ein Wert; E-17).
- **HA-Sensor «Ersparnis vs Benzin» bei 0 km.** Der Sensor entsteht nur mit km über 0; der E-Auto-Hub zeigt im selben
  Zeitraum die negative Ersparnis (Stromkosten). Gelesen am HEAD: `api/routes/ha_export/investition_sensoren.py`
  (`e_auto_ersparnis_vs_benzin_euro` nur bei `gesamt_km > 0`); 2a L1 E (Hub −60,00 €).
- **Community: «Ladung je 100 km» ist nicht der Fahrverbrauch** — sie enthält die Ladeverluste; ein gepflegter
  Fahrverbrauch ersetzt die Ladung nicht. Die Werte sind so gut wie die Eingaben; Gernot 16.12.2026: «Die Community Werte
  sind genauso gut oder schlecht, wie die Eingaben der Benutzer.» (E-20). Handbuch Bedienung §5.2.

## 8. Namen im Code

Einige Bezeichner tragen Wörter aus der Zeit vor der Korrektur (E-2). Sie werden nicht umbenannt (Schnittstellen,
gespeicherte Werte; über ein Umbenennen entscheidet Gernot). Was sie meinen:

- `eigene_messung_des_autos` (`services/eauto_wirtschaftlichkeit.py`) — die Zahl je Auto von der Ladeseite an «Heim:
  PV / Netz / gesamt» (Regel 2 Schritt 1).
- Art `gemessen` (`ART_GEMESSEN`, `AutoHeimladung.art`, Einträge in `EmobFakten.je_auto`) — Heimladung aus der Zahl je
  Auto; daneben `rest`, `schaetzung`, `null`.
- `_eigene_messungen_privat`, `_autos_ohne_messung`, `_bloecke_der_messungen` (`services/emob_heimladung_phasen.py`),
  `_erstes_gemessenes_auto` (`services/daten_checker/emob.py`) — private Autos mit bzw. ohne Zahl je Auto, Ladevorgänge
  der Autos mit Zahl, erstes Auto mit Zahl.
- `dienstwagen_gemessen` / `dienstwagen_ungemessen` (auch `dw_gemessen` / `dw_ungemessen`) — Dienstwagen mit bzw. ohne
  Zahl je Auto.
- `eauto_summe_gemessen`, `wallbox_summe_gemessen` (`EmobFakten`) — Summe der Zahlen je Auto bzw. der Wallbox-Werte,
  ohne Schätzung (E-12).
- `ungemessen`, `ungemessene` — ohne Zahl je Auto.
- `QUELLE_GEMESSEN`, `alle_gemessen` (`core/berechnungen/emob.py`) — der Verbrauch je 100 km kommt aus dem Fahrverbrauch
  («Verbrauch»), nicht aus der Ladung.

## 9. Geschichte in fünf Zeilen

- Juni 2026 (Phase 2a): die Wallbox wird Quelle der Heimladung, Migration der Bestandsdaten; August: abgeleiteter
  PV-Anteil (Phase 5, N-141, 8.8.).
- 21.8.2026 (N-305): Gernot — die Heimladung gibt es nur an der Wallbox; das Konzept vom 28.8. hält den Stand fest.
- 26.9.2026 (N-555 Stufe 2, v4.0.51): Heimladung je Auto — Wallbox als Summe, Zahl je Auto, Rest nach km.
- 13.–16.12.2026 (Vorhaben «E-Mobilität abschließen»): Heim-Felder (Stufe 1), Fahrzeugart in Rechnung und Oberfläche
  (Stufen 2a/2b), Feldpaar der Community (Stufe 4), dieses Dokument mit Sperre im Hook (Stufe 5).
- Wortlaut davor: `docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md`, `docs/archive/KONZEPT-WALLBOX-EAUTO-BAUVERTRAG.md`,
  Entwurf `docs/drafts/KONZEPT-HEIMLADUNG-FAHRVERBRAUCH.md`.
