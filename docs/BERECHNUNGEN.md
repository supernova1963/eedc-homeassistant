# eedc Berechnungsreferenz

Dieses Dokument beschreibt die **Regeln und Grenzen** der Berechnungen in eedc: wie eine Größe gebildet wird,
welche Quelle Vorrang hat und wo eine Zahl bewusst fehlt. Es dient als Referenz zur Fehlersuche und zum Verständnis der
Datenflüsse. **Welche Größen es gibt** — Bedeutung, Einheit, Herkunft, Code-Ort und der Test, der sie hält — steht je Größe
in einer Zeile in der aus dem Code erzeugten [Übersicht der Größen](UEBERSICHT-GROESSEN.md); deren Spalte «Regel» verweist
hierher. Fund- und Issue-Nummern im Text (N-…, F-…, #…) nennen die Herkunft einer Regel.

> **Fachliche Fassung für Anwender:** Die Wärmepumpen-, Klimaanlagen- und Heizstab-Formeln aus §3.5 sind in [Wärme & Klima](HANDBUCH_WAERME_KLIMA.md) ohne Formelzeichen beschrieben — samt der Frage, warum eine Arbeitszahl verschwindet.

---

## Inhaltsverzeichnis

1. [Datenmodell (3 Schichten)](#1-datenmodell-3-schichten)
2. [Konstanten](#2-konstanten)
3. [Berechnungsketten nach Thema](#3-berechnungsketten-nach-thema)
   - [3.1 Energie-Bilanz (Monatskennzahlen)](#31-energie-bilanz-monatskennzahlen)
   - [3.2 Finanzen (Cockpit)](#32-finanzen-cockpit)
   - [3.3 Speicher-Einsparung](#33-speicher-einsparung)
   - [3.4 E-Auto-Einsparung](#34-e-auto-einsparung)
   - [3.5 Wärmepumpe-Einsparung](#35-wärmepumpe-einsparung)
   - [3.6 ROI & Amortisation](#36-roi--amortisation)
   - [3.7 USt auf Eigenverbrauch](#37-ust-auf-eigenverbrauch)
   - [3.8 CO2-Bilanz](#38-co2-bilanz)
   - [3.9 PV-String SOLL-IST Vergleich](#39-pv-string-soll-ist-vergleich)
   - [3.10 Sonstige Positionen](#310-sonstige-positionen)
   - [3.11 Community-Datensatz: abgeleitete Stammdaten](#311-community-datensatz-abgeleitete-stammdaten)
4. [Prognosen (Aussichten)](#4-prognosen-aussichten)
   - [4.1 Kurzfrist-Prognose (7-16 Tage)](#41-kurzfrist-prognose-7-16-tage)
   - [4.1b Solar Forecast ML (SFML)](#41b-solar-forecast-ml-sfml)
   - [4.1c Prognose-Vergleich (Auswertungen → Prognose)](#41c-prognose-vergleich-auswertungen--prognose)
   - [4.1d Mitschrift der Prognose-Stände](#41d-mitschrift-der-prognose-stände)
   - [4.1e NoxCast als gewählte Quelle (Live-Sicht und Prognosen-Vergleich)](#41e-noxcast-als-gewählte-quelle-live-sicht-und-prognosen-vergleich)
   - [4.1f Güte in kWh, Regel F-21, Nutzen der Korrektur (Felder der Güte-Antwort)](#41f-güte-in-kwh-regel-f-21-nutzen-der-korrektur-felder-der-güte-antwort)
   - [4.1g Spanne und Lage-Satz (Felder der Live-Antwort)](#41g-spanne-und-lage-satz-felder-der-live-antwort)
   - [4.1h Überschuss vor dem Auto, «nichts zu verschieben», Rechengrundlage der Energieprofil-Tagesprognose](#41h-überschuss-vor-dem-auto-nichts-zu-verschieben-rechengrundlage-der-energieprofil-tagesprognose)
   - [4.1i Lese-Routen der Prognose-Seiten](#41i-lese-routen-der-prognose-seiten)
   - [4.1j Sonnenbahn und Korrekturprofil (Stufe und Faktor je Stunde)](#41j-sonnenbahn-und-korrekturprofil-stufe-und-faktor-je-stunde)
   - [4.2 Langfrist-Prognose (12 Monate)](#42-langfrist-prognose-12-monate)
   - [4.3 Trend-Analyse & Degradation](#43-trend-analyse--degradation)
   - [4.4 Finanz-Prognose & Amortisation](#44-finanz-prognose--amortisation)
5. [Tarif-System (Spezialtarife)](#5-tarif-system-spezialtarife)
6. [Investitionstyp-spezifische Berechnungen (ROI-Dashboard)](#6-investitionstyp-spezifische-berechnungen-roi-dashboard)
6b. [Energieprofil-Berechnungen (Tages-Aggregation)](#6b-energieprofil-berechnungen-tages-aggregation)
7. [Debugging-Leitfaden](#7-debugging-leitfaden)

---

## 1. Datenmodell (3 Schichten)

### Schicht 1: Rohdaten (Eingabe)

| Tabelle | Felder | Quelle | Beschreibung |
|---------|--------|--------|-------------|
| `Monatsdaten` | `einspeisung_kwh`, `netzbezug_kwh` | Zählerwerte (manuell/HA) | Anlagen-Energiebilanz |
| `InvestitionMonatsdaten` | `verbrauch_daten` (JSON) | Manuell/Wizard/HA | Pro Komponente: PV-Erzeugung, Speicher, WP, E-Auto, etc. |
| `Strompreis` | `netzbezug_arbeitspreis_cent_kwh`, `einspeiseverguetung_cent_kwh`, `grundpreis_euro_monat`, `verwendung` | Manuell | Tarife mit Gültigkeitszeitraum |
| `Investition` | `anschaffungskosten_gesamt`, `parameter` (JSON) | Manuell | Kosten, technische Parameter |
| `Anlage` | `leistung_kwp`, `steuerliche_behandlung`, `ust_satz_prozent` | Manuell | Anlage-Stammdaten |
| `PVGISPrognose` | `monatswerte`, `module_monatswerte`, `jahresertrag_kwh` | PVGIS API | SOLL-Werte pro Monat/Modul |
| `TagesEnergieProfil` | `pv_kw`, `verbrauch_kw`, `einspeisung_kw`, `netzbezug_kw`, `batterie_kw`, `soc_prozent`, `komponenten` (JSON) | Scheduler/Monatsabschluss | 24 Zeilen/Tag, stündliche kW-Werte + Wetter |
| `TagesZusammenfassung` | `ueberschuss_kwh`, `defizit_kwh`, `peak_pv_kw`, `batterie_vollzyklen`, `performance_ratio` | Aggregiert aus TagesEnergieProfil | 1 Zeile/Tag, Tagessummen + KPIs |

**Einspeisung und Netzbezug des Monats** (`ZaehlerFakten`, `services/monats_fakten/bau.py::_zaehler_fakten`): die Monatszeile
trägt beide Felder. Ein Netzfeld, das sie nicht erfasst (0 ohne Herkunftseintrag, `roh.netzfeld_ist_erfasst`, N-734), füllt die
Monatssumme der Tagesebene — nur dieses Feld und nur, wenn die Tagesebene es erfasst hat, also mindestens eine Stunde mit Wert trägt
(N-736). Ohne Monatszeile füllt die Tagesebene beide Felder; erfasst ist ein Feld dann ebenso nur mit mindestens einer Stunde mit Wert
(N-751). Die Tagesebene steht dafür bereit, wenn sie geladen ist (mit `inkl_nur_tageswerte` oder für den Ladeanteil,
`monats_fakten/laden.py`; an Monaten mit voller Kanal-Deckung kommt ihre Summe aus den Kanälen). Ein nicht erfasstes Feld bleibt 0,0
mit der Marke „nicht erfasst" und gilt den Sichten nicht als gemessene 0; `meta.netz_erfasst` verlangt Monatszeile **und** beide
Felder erfasst.

**Im PDF-Jahresbericht** (`services/pdf/builders/jahresbericht.py::_monats_tabelle`; N-650, N-736; Etappe 1, Lauf 12): ein Monat
ohne Zählerzeile steht in der Monatstabelle mit „–" und hat im Autarkie-Diagramm keinen Punkt — Linie und Fläche brechen dort ab
und setzen am nächsten Monat mit Wert wieder an (`charts.autarkie_chart`); eine gemessene 0 bleibt ein Punkt bei 0. Ein Monat mit
Zählerzeile, dessen Netz nicht erfasst ist, zählt mit seiner PV in PV-Erzeugung und spezifischen Ertrag, aber nicht in
Eigenverbrauch, Einspeisung, Netzbezug, Autarkie, Eigenverbrauchsquote und Netto-Ertrag; gibt es im Berichtszeitraum einen solchen
Monat (`kpis.monate_netz_offen` ab 1), tragen diese sechs Kacheln das Wort „unvollständig" (Harte Regel Nr. 6).

**In *Cockpit → Jahr*** (`v4/JahrVerlaufChart.tsx`, `v4/JahrCo2Chart.tsx`; Etappe 1, Lauf 12): die Linie „Autarkie" in „Verlauf"
und in „CO₂-Bilanz" überbrückt einen Monat ohne Autarkie-Wert nicht (kein `connectNulls`) — sie bricht dort ab, wie das
Liniendiagramm in Home Assistant bei einer fehlenden Statistik-Periode (HA-Frontend `statistics-chart-data.ts`, gelesen
21.12.2026); ein Punkt je Monat hält einen einzelnen Monat zwischen zwei Lücken sichtbar, eine 0 bleibt ein Punkt bei 0.

> **Grundsatz: ein Zeitraum ist die Differenz zweier Stände** (HA-Bauform S1/S2). Mit Home Assistant spiegelt eedc für jeden
> zugeordneten Zähler dessen Langzeitstatistik Stunde für Stunde (`kanal_statistik`; ohne HA die eigene Summe aus den
> MQTT-Rohständen nach HAs Reset-Regel). Die Menge eines Tages, Monats oder Jahres ist **Stand am Ende − Stand am Anfang** — wie
> im HA-Energie-Dashboard, ohne Deckel und ohne Rücksprung-Verwurf; eine fehlende Stunde im Inneren steckt in der Folgestunde.
>
> * **Abdeckung:** ein Kanal deckt einen Zeitraum voll, wenn er einen Stand vor dem Anfang hat, sein Stand das Ende
>   erreicht (im laufenden Zeitraum mit 70 Minuten Schreibverzug) und der Zeitraum nicht feiner ist als die Spanne
>   zweier Stände über einen Rand. Ohne volle Abdeckung gibt es keinen Kanal-Wert.
> * **Anfangsstand 0 am Beginn einer HA-Statistik** (Entscheid Gernot 21.11.2026): führt Home Assistant vor der ersten Zeile
>   eines Sensors keine Zeile, gilt davor der Stand 0 — wie in Home Assistant. Der Tag (und Monat), an dem die Statistik
>   beginnt, zählt damit ab ihrer ersten Stunde mit deren `sum` und ist für den Kanal gedeckt; vor der ersten Zeile hat das
>   Feld keinen Wert («—»). Eine Bedingung an allen Lesern, die eine Menge aus Ständen bilden: im Kanal die erste Zeile der
>   Spiegel-Quelle, deren Vorgeschichte das Nachfüllen ohne Grund abgeschlossen hat (`kanal/lesen._ha_beginn_sql`:
>   `zeitraum`/`reihe`, `stunden`, `deltas`, `zellen`), in «Aus HA laden», dem Monatsabschluss-Vorschlag und dem LTS-Tag
>   «HA führt keine Zeile davor» (`ha_statistics_service.get_sensor_fensterwert`, `get_hourly_slots_for_day`). Folgen: Tag,
>   Monatssicht, «Aus HA laden» und Vorschlag nennen dieselbe Zahl wie Home Assistant; eine erste Zeile mit großem `sum`
>   (importierte Statistik) zählt ganz — Home Assistant zeigt denselben Sprung; über der Grenze «mehr, als eine Anlage in einer
>   Stunde leisten kann» nennt ihn «Zählerstand springt» (Fall «Beginn nicht bei 0», Fund-Päckchen B), der Drift-Vergleich
>   nennt den Tag an PV (benannte Grenzen 1–3 im Abschnitt «Benannte Grenzen des Sensorwechsels»).
>   **Die Voraussetzung prüft der nächtliche Abgleich** (N-865, Melder #452, Entscheid Gernot 10.12.2026): ob Home Assistant
>   vor der ersten Zeile keine Zeile führt, entnimmt eedc der Nachfüll-Marke — sie entsteht einmal, beim ersten Füllen. Der
>   Konsistenzlauf (02:45, ebenso «Aus Home Assistant neu übernehmen») fragt deshalb je Mengen-Kanal, an dessen erster Zeile
>   die Regel gilt (`kanal/bilanz_leser.ha_statistik_beginn`) und dessen erste Quelle die Spiegel-Quelle der Marke ist, einmal
>   Home Assistant nach einer Zeile davor (`kanal/konsistenz.fruehere_zeilen_nachholen`). Führt Home Assistant inzwischen
>   Zeilen davor (importierte Historie, Folgesummen angehoben), holt eedc sie wie bei der ersten Zuordnung
>   (`nachfuellen._fuelle_kanal`): der Kanal beginnt an der ersten Zeile, die Home Assistant heute führt, die Stunde des alten
>   Beginns zählt ihren Zuwachs, die Tage mit Tageszeile ab dem neuen Beginn bis zum Tag des alten Beginns werden neu
>   gebildet, die abgeleiteten Kanäle folgen. Schließen die importierten Summen nicht an (sie enden unter der bisherigen ersten
>   Summe), zeigt eedc danach wie Home Assistant eine negative erste Stunde — benannte Grenze (10.12.2026): kein Befund nennt
>   diesen negativen Anfang; `ha_zaehler_rueckgang` sucht eine fallende Summe zwischen zwei Zeilen, «Beginn nicht bei 0»
>   (`ha_zaehlerstand_springt`) nur einen Anfang über der Grenze. Gespeicherte Monate bleiben; die Spur in der
>   Marke (`konsistenz.NACHGEHOLT`) lässt `monatswert_ueberholt` abgeschlossene Monate nennen (Anlass «Nachholen»), einen
>   gespeicherten laufenden Monat nicht. Nach einem Wechsel «Bisherige Werte bleiben» (erste Quelle eingefroren bzw. Beginn
>   in der Marke weitergetragen) fragt der Lauf nicht. Die Regel selbst bleibt: führt Home Assistant davor wirklich nichts
>   (N-812), zählt die erste Stunde wie in Home Assistant. Bis zum nächsten Abgleich zählt die alte erste Zeile ihr ganzes `sum`.
>   Sind an einem Tag **alle** Felder der Bilanz-Gruppe bewusst leer (vor ihrer ersten Zeile gelöscht), heißt die Wahl
>   `bewusst_leer` (`kanal/bilanz_leser`): Zahlen «—», kein Tag «ohne Kanal-Deckung». Benannte Grenzen: der Drift-Vergleich
>   der PV mit Home Assistant liest für den ersten Tag einer Statistik das Fenster `[Vortag 23:00, 23:00)` und kann den Tag
>   nennen, wenn dessen Stunde 23:00 mindestens 2 kWh und 5 % trägt (Lösungsweg `drift_tag`; eine Ausnahme je Feld unterdrückte
>   auch den echten Fall N-791 — Spiegel mit Erstwert-Sprung gegen die in HA berichtigte Statistik; die Geräte, Einspeisung und
>   Netzbezug vergleicht `drift_komponente` seit Fund-Päckchen E an Kanal-Tagen gegen HAs Kalendertag, N-815 — Grenze 1 im
>   Abschnitt «Benannte Grenzen des Sensorwechsels»); ein abgeleiteter Kanal
>   (PV-Anteil der Heimladung) beginnt ohne Anfangsstand 0 — beginnt er am selben Tag wie die Wallbox-Statistik, liest die
>   Gruppe E-Mobilität diesen Tag aus dem Bestand (Naht S4-R-3c). **Seit Nachtrag N10:** beginnt der Ladezähler desselben Geräts
>   in derselben Stunde bestätigt (bei MQTT eine Stunde davor), ist die erste Zeile des Anteils ein Anfang wie die einer
>   HA-Statistik (`kanal/lesen._abgeleitet_beginn_sql`) — der Tag des Beginns ist dann ein Tag aus der Statistik.
> * **Vor dem Beginn seiner Quelle trägt ein Feld nichts** (R-D1, Entscheid Gernot 22.11.2026, N-816 — wie Home Assistant):
>   beginnt die Quelle eines Felds erst bei oder nach dem Ende eines Zeitraums — die erste Zeile seines Kanals ist der Beginn
>   der HA-Statistik (dieselbe Bedingung wie «Anfangsstand 0») bzw. der erste MQTT-Stand seiner ersten Quelle
>   (`kanal/lesen._mqtt_beginn_sql`) —, oder hat das Feld noch keinen Kanal mit Zeile (zugeordnet, der nächste Stundenlauf hat
>   noch nicht geschrieben; nur in einer Anlage, die schon Kanäle führt), ist es in diesem Zeitraum nicht benötigt: es steht
>   dort ohne Wert («—», in Summen trägt es nichts bei, keine gemessene 0), die übrigen Felder behalten ihre Kanal-Deckung.
>   Home Assistant zeigt einen Sensor vor dem Beginn seiner Statistik ebenso nicht und die übrigen unverändert. Eine Stelle:
>   `kanal/bilanz_adapter.BewusstLeer` (`vor_beginn`), gerufen am Bedarf jeder Gruppenwahl (Bilanz, E-Mobilität, Sonstiges,
>   Wärmepumpe) — dieselbe Stelle wie «verworfen». Anders als «verworfen» ist «vor Beginn» kein bewusstes Leer: liegt an einem
>   Tag **jedes** Feld der Gruppe vor seinem Beginn, bleibt er ein Bestandstag (gespeicherte Werte, Befund
>   `tage_ohne_kanal_deckung`). Am **Tag des Beginns** einer MQTT-Quelle gilt ihr erster Stand als Anfangsstand (die Quelle
>   führt davor keinen Stand; die Stunde des ersten Stands trägt keine Menge) — der Zeitraum ist gedeckt, wie am ersten Tag
>   einer HA-Statistik. Nicht berührt: eine Lücke mitten in einer laufenden Quelle (Zählerlücke wie HA, die Menge steht in der
>   ersten Stunde danach) und eine Quelle, die endet (der Zeitraum nach ihrem letzten Stand bleibt ohne Kanal-Deckung, wie
>   bisher). Im Zweifel (erste Zeile nicht als Beginn bestätigt, etwa Nachfüllen mit Grund) gilt die Regel nicht.
> * **Quelle je Feld** (R-D2, Entscheid Gernot 22.11.2026, N-813): an Kanal-Tagen liest eedc jedes Feld aus der Quelle, der es
>   zugeordnet ist — ein HA-Feld aus dem HA-Spiegel, ein MQTT-Feld aus seiner Mitschrift. Die Kanäle tragen je Feld ihre
>   Quelle; die Auswahl der Felder (`kanal/bilanz_adapter.zaehler_eintraege`) ist die HA-Auswahl, solange kein Feld allein über
>   MQTT kommt, sonst die EINE Auswahl über beide Quellen (`snapshot/aggregator._snapshot_eintraege`: Entweder-oder,
>   Wallbox-Regel, K3 einmal). Ein Feld mit HA-Sensor und MQTT-Ständen steht einmal darin (ein Schlüssel, ein Kanal). Reine
>   HA- und reine MQTT-Anlagen wählen wie bisher; die MQTT-Schlüssel liest der Kanal-Leser einmal je Anfrage. **An Tagen ohne
>   Stundenwerte** (Bestandstage) gilt dieselbe Regel seit Fund-Päckchen F (Entscheid Gernot 23.11.2026): der Tagesschreiber
>   (`aggregate_day` → `lts_aggregator.lts_tagestabelle`, ebenso die Vorschau der Werkbank) nimmt bei einer Anlage mit
>   MQTT-Ständen (`mischform_kwargs`) die EINE Auswahl über beide Quellen (`_mqtt_neben_ha`), liest jedes HA-Feld aus HAs
>   Statistik und jedes Feld allein über MQTT aus seinen Ständen (`snapshot.aggregator.slots_aus_staenden`: Bündel nach einer
>   Lücke, R4, B-3; hat das Feld an dem Tag keinen Stand oder keinen Stand davor, bleibt es «—» — fehlt der Stand am
>   Fensterbeginn, verankert `letzter_stand_vor` beliebig weit zurück, und die Menge seit dem früheren Stand steht im ersten Slot). Reine HA- und reine MQTT-Anlagen bitgleich;
>   gespeicherte Tageszeilen ändern sich erst, wenn der Tag neu gebildet wird. Gemessen (`golden-master/funde-f-2026-11-23/
>   test_mess_f2_mischform.py`, PV über HA, Netzbezug und Wallbox über MQTT, alle Tage Bestandstage): Netzbezug «—» → 11,5/12,0/12,0,
>   Wallbox «—» → 30,36/31,68/31,68, Oktober Netzbezug 0,0 → 35,5, aktueller Monat Netzbezug «—» → 35,5. Die HA-Monatswerte
>   (`kanal/bilanz_leser._bilanz_sensoren` → `kanal_kalendermonate`, «Aus HA laden», laufender Monat) ersetzen nur Werte, die
>   HA führt (Schlüssel = HA-Entity) — ein MQTT-Feld kommt dort aus seinem MQTT-Weg; die Auswahl bleibt HA.
> * **Quellenwahl je Zeitraum** (ADR-002/**P14**): je Tag bzw. Monat und Gruppe EINE Wahl — die Kanäle nur, wenn
>   **jeder** Eingang der Formel deckt (in einer Entweder-oder-Gruppe der erste deckende); sonst rechnet der bisherige
>   Leser den **ganzen** Zeitraum aus Stunden-, Tages- und Monatszeilen (*Lesart 1*). Gruppen: Bilanz (Netz ·
>   PV/Balkonkraftwerk samt Anlagenzähler · Speicher · Erzeuger hinter dem Zähler), E-Mobilität, Sonstiges, Wärmepumpe,
>   Preis. *Gespeichert schlägt gerechnet* (P8): ein abgeschlossener Monat behält seine gespeicherten Mengen.
> * **Abgeleitete Kanäle** schreibt eedc im Stundenlauf aus den gespiegelten: den PV-Anteil der Heimladung je Gerät,
>   den Strom je Betriebsart der Wärmepumpe und die Kosten-Summen bei Stundenpreis. Sie beginnen mit dem Monat des
>   Updates; frühere Monate rechnet eedc nicht neu.
> * **Verweise je Größe:** Netz, PV, Balkonkraftwerk, Speicher, Erzeuger hinter dem Zähler — Kasten „PV je Gerät aus
>   Zeitraum-Differenzen — Regel W2" (unten) · Preis und Kosten — §3.1, Kasten „Der gemessene Ø aus Kosten-Kanälen" ·
>   E-Mobilität und Sonstiges — §3.4, Kasten „E-Mobilität und Sonstiges aus Zeitraum-Differenzen" · Wärmepumpe — §3.5,
>   Kasten „Strom je Betriebsart aus Zeitraum-Differenzen" und „Kein Betrieb ist eine Messung" · Zeitfenster-Tarif
>   (HT/NT) — §3.1 (das Gewicht ist der Netzbezug je Wochentag und Uhrstunde aus den Kanälen, eine Abfrage je Seite).
> * **Stunden (S3):** an einem Kanal-Tag kommen auch die **Stunden** aus den Kanälen — der Stunden-Verlauf von *Cockpit → Tag*,
>   die stundengepaarten Spalten (Direktverbrauch, Überschuss, Defizit, Zahl der Stunden, WP-Strom) in den Tageswerten und
>   *Energieprofil → Monat* und die Stundenform der Wärme-Sichten; Regeln in §6b, Kasten „Der Kanal-Stundentag".
> * **Kennzahlen und Analyse-Leser (S5):** an einem Kanal-Tag lesen auch die Kennzahl- und Prognose-Leser auf Stundenwerten
>   (Speicher-Simulation, Ladepreis, Grundlast, Lern- und Korrekturprofil), der Daten-Checker und die HA-Export-Steuerung die
>   Stunden aus den Kanälen; Performance Ratio, §51-Menge und Heimladungs-Anteil kommen dort aus den Kanal-Stunden, und die
>   Stunden- und Tageszeilen tragen an Kanal-Tagen keine Mengen der Kanal-Gruppen (§6b, Tabelle „Stand der HA-Bauform").
> * **Was nicht so rechnet (bleibt):** Spitzen und Vollzyklen (Tageszeile), Ladestand, Preise, Wetter, Zählwerke und die
>   Leistungswerte je Gerät der Stunde bleiben Bahnen der Stunden- und Tageszeilen (die Mittelwert-Kanäle — HA-Spiegel und
>   MQTT-Mitschrift — lesen nur der Temperatur-Verlauf der Wärmepumpe und der Stundenpreis); Tage und Monate ohne volle
>   Kanal-Deckung (Lesart 1) rechnen aus den Stunden- und Tageszeilen. Der Monatsabschluss-Nachlauf rechnet nur Tage, die fehlen
>   und die HA noch im Verlauf hat (§6b).

**Legacy-Felder (NICHT neu befüllen):**
- `Monatsdaten.batterie_*` — Speicherwerte gehören in `InvestitionMonatsdaten` (Speicher).
- `Monatsdaten.pv_erzeugung_kwh` — **kein Schreibziel** für neuen Code (Pro-Modul-Werte gehören in `InvestitionMonatsdaten`) und
  **keine allgemeine Lesequelle**: das Feld trägt den manuell erfassten oder importierten **PV-Gesamtwert** eines Monats und ist
  **ausschließlich Eingang** des Read-time-SoT `core/berechnungen/pv_verteilung.py` (`resolve_pv_je_modul`), der damit die Lücken
  der Module ohne eigenen Wert füllt und sie als gerechnet kennzeichnet. Der Gesamtwert steht für **alle** PV-Quellen: bevor er die
  Lücken füllt, geht der eigene Monatswert jedes Balkonkraftwerks ab, das im Monat selbst trägt (nicht an Modul-Kinder abgetreten) —
  es steht in `pv_erzeugung_kwh = pv_module_kwh + bkw_kwh` als eigener Summand. Ein selbst tragendes BKW **ohne** eigenen Wert ist
  eine Lücke wie ein Modul ohne Wert (N-621): es bekommt seinen kWp-Anteil am Rest (Gewicht `get_erzeuger_kwp`, auch
  `leistung_wp × anzahl`), geführt als `erzeugung.bkw_aus_anlagenwert_kwh` und additiv in `pv_kwh` — nicht in `bkw_kwh`, nicht in
  `pv_je_modul`, nicht in `BkwFakten`; ein BKW mit Anteil trägt im Monat keinen Ersatz-Eigenverbrauch (P9) und keinen Tageswert.
  Das gilt nur, wo der Gesamtwert **gespeichert** ist — von Hand, mit „Aus HA laden" (N-622) oder über den HA-Statistik-Import.
  Wer nur einen Gesamt-Sensor hat, pflegt ausschließlich hier. Jede Berechnung liest die Pro-Modul-Schicht bzw. deren Summe, nie
  das Feld selbst. Ladepfad: `services/pv_monatswerte.py`.

> **PV je Gerät aus Zeitraum-Differenzen — Regel W2 (HA-Bauform E4a-2).** Wo die Kanäle der Bilanz-Gruppe (Netz,
> PV/Balkonkraftwerk samt Anlagenzähler, Speicher, Erzeuger hinter dem Zähler) einen Zeitraum **voll decken**, rechnet eedc Tag,
> Monat und Jahr mit **einer** Regel aus den Differenzen der Zählerstände
> (`core/berechnungen/bilanz_zeitraum.py::komponiere_bilanz_zeitraum`, PV-Teil `pv_verteilung.py::loese_pv_zeitraum_auf`):
>
> 1. **Quelle je Gerät:** ein Gerät, dessen Kanal den Zeitraum voll deckt, trägt sein Δ — auch wenn im Inneren Stunden fehlen
>    (ihre Menge steht wie in HA in der Folgestunde). Gemessene Werte werden nie skaliert.
> 2. **Rest des Anlagenzählers:** `max(0, Δ Anlagenzähler − Σ Δ gemessene Geräte)` geht einmal je Zeitraum nach kWp auf die
>    Geräte ohne deckenden Kanal (Marke „geschätzt (kWp-Anteil)"); die Modul-Kinder eines Balkonkraftwerks sind dessen Lücke — am
>    Tag wie im Monat. Ein negatives Δ (HAs Summe fiel im Zeitraum, N-639) ist neben einem Anlagenzähler keine Messung für diese
>    Verteilung: das Gerät wird Lücke und bekommt seinen kWp-Anteil, wie im Bestandspfad ein Rücksprung (N-732). Ohne
>    Anlagenzähler bleibt das Δ stehen wie in HA.
> 3. **PV-Summe:** Σ der Geräte-Werte nach 1 und 2; der Anlagenzähler ist nur Füller, nie Ersatz der Geräte-Summe. Liegt Σ Geräte
>    über ihm, wird die Differenz als Wandlungsverluste geführt (`wandlungsverluste_kwh`) und — unter dem Messpunkt-Vertrag unten —
>    in Geld, USt und CO₂ abgezogen (N-588).
>
>    **Wandlungsverluste als geführte Größe (HA-Bauform E4b):** `wandlungsverluste_kwh = max(0, Σ Geräte − Δ Anlagenzähler)` je
>    Zeitraum, mit dem Bezug Σ Geräte (= Σ der String-Zähler vor dem Wechselrichter); Prozent = Verluste ÷ Σ Geräte × 100
>    (`pv_verteilung.wandlungsverluste_prozent`, Layer). Weg: Kanal-Leser (`services/kanal/bilanz_leser.als_monatssumme`) →
>    Monats-Fakten `ErzeugungFakten.wandlungsverluste_kwh` / `_bezug_kwh` — auch für abgeschlossene Monate, deren Mengen aus der
>    Zählerzeile kommen (die Fakten lesen den Kanal-Monat zusätzlich, wenn die Anlage einen Kanal `basis:pv_gesamt` hat) →
>    *Cockpit → Monat*, *Cockpit → Jahr* (Σ der Monate mit Wert, Prozent über die Monate, die Verluste UND Bezug tragen —
>    `quote_paarweise`), Übersicht und die Monatsreihe `/monatsdaten/aggregiert`. `None` ohne Anlagenzähler und ohne
>    Kanal-Deckung. **Bilanz und Bewertung (N-588, ADR-002/P15):** PV-Summe, Eigenverbrauch, Autarkie und Eigenverbrauchsquote
>    rechnen mit Σ Geräte — die Bilanz trägt die Verluste; **Ersparnis, Umsatzsteuer auf den Eigenverbrauch und CO₂** bewerten den
>    Eigenverbrauch **ohne** sie (`pv_verteilung.eigenverbrauch_ohne_verluste_kwh`) — eine im Wechselrichter verlorene kWh hätte
>    ohne PV-Anlage niemand gekauft (dieselbe Regel wie beim Speicher). Abgezogen wird nur unter dem **Messpunkt-Vertrag**
>    (`wandlungsverluste_grund`): (i) Anlagenzähler-Kanal mit voller Deckung; (iii) kein im Zeitraum aktiver DC-gekoppelter Speicher
>    (sonst misst der AC-Zähler Batterieflüsse mit; eine nicht gepflegte Kopplung gilt als DC, sobald der Speicher einem
>    Wechselrichter zugeordnet ist); (iv) Verluste ≤ 10 % der Σ Strings; (v) nicht ≥ 80 % der Erzeugung eines gemessenen
>    Balkonkraftwerks (dann misst der Anlagenzähler es offenbar nicht). Ein Gerät ohne eigenen Zähler braucht keinen eigenen Punkt:
>    bekommt es einen Rest des Anlagenzählers > 0, ist die Differenz 0; bei Rest 0 ist sie eine Untergrenze der echten Verluste.
>    Ohne gemessene Verluste kein Abzug — kein Verlustfaktor, keine Schätzung. Hält der Vertrag nicht, nennt `verluste_grund` den
>    Grund, und der Daten-Checker (Kategorie „Messpunkt") sagt, was zu tun ist. ⚠ Benannte Grenzen: die Schwellen 10 % und 80 %
>    sind konservativ gesetzt, nicht gemessen; bei einem sehr kleinen Balkonkraftwerk neben großen Strings kann (v) auch mit echten
>    Verlusten greifen — dann entfällt der Abzug. Die **Prognose** (Aussichten) nimmt ihre Eigenverbrauchsquote aus der Historie
>    inklusive Verluste.
> 4. **Entweder-oder:** je Zeitraum der erste Kanal einer Ersatzgruppe mit Deckung (voll, oder an einem abgeschlossenen
>    Zeitraum mit einer Lücke, die bis heute andauert, mit seinem Teilwert — `quellenwahl.deckt`).
> 5. **Untergrenze 0 einmal je Zeitraum:** die Klemme wirkt je Zeitraum, nicht je Tag — in der Aufteilung je Gerät und, wenn ein
>    Gerät ohne eigenen Kanal den Rest des Anlagenzählers trägt, auch in der **PV-Summe und den Wandlungsverlusten**; an Tagen, an
>    denen der Rest klemmt, ist deshalb Σ Tage ≠ Monat um genau die am Tag geklemmte Menge (benannte Grenze, N-760).
>
> **Kein Deckel, kein Rücksprung-Verwurf:** eedc nimmt je Sensor seine Messung wie das HA-Energie-Dashboard. Ein
> Zählersprung aus HA steht deshalb in Tag und Monat; der Daten-Checker benennt ihn (Kategorie „Zählerstände – Sprung
> in Home Assistant", Muster Reset und Rückkehr auf den alten Stand). **Lückentag wie HA (HP-1, docs/HA-PARITAET.md):** führt die Quelle
> für einen Tag keine Zeile, hat der Tag an dieser Achse keinen Wert («—», HP-1). Die Menge steht an der ersten Stunde mit Zeile
> danach; der Monat bleibt vollständig. Der Tag kommt trotzdem aus den Kanälen, nicht aus dem Bestand, und kein anderer Pfad
> (Leistung, Bestandszeile) füllt ihn; ein PV-Gerät mit Zähler ohne Zeile trägt an diesem Tag keinen Anteil des Anlagenzählers
> (`kanal/bilanz_leser._traeger_mit_zeile`). Dieselbe Regel an derselben Stelle (`kanal/bilanz_leser._gedeckt`) gilt seit
> Fund-Päckchen E (N-818) auch für die Tageswahl der Gerätegruppen E-Mobilität, Sonstiges und Wärmepumpe
> (`geraete_leser.gedeckt_delta`, `waehle_gruppe`/`waehle_wp` mit `lueckentag=True`); Monate wählen ohne sie.
> Seit Etappe 1, Lauf 2 füllt auch keine Lesestelle hinter der Tageswahl den Schlüssel eines Zählers ohne Zeile:
> die Tageszeile des Bestands nicht für einen Sonstiges- oder Wärmepumpen-Schlüssel (`kanal_stunden.mische_sonstiges`
> mit der Marke `stunden_leser.GeraeteTageswerte.ohne_wert`; Leser `komponenten_der_tage`, `waerme_verlauf`,
> `modus_split_monat`, `tages_eingaenge` der Wärmepumpe), die eigenen Zählerstände des Tagesdetails nicht
> (`kanal_tagesdetail.detail_aus_kanaelen`: der Schlüssel entfällt, Grund «keine Zählerstände»), am laufenden Tag die
> Live-Ladung nicht in der Karte «Heute» der E-Mobilität (`EmobHeuteZeile.zaehler_ohne_zeile`).
> **Andauernde Lücke wie HA (seit 19.12.2026, Etappe 1, Lauf 6):** liefert ein Zähler seit einem Zeitpunkt keine Zeile
> mehr, zeigt ein abgeschlossener Tag (und Monat) dasselbe wie in einer Lücke mit Rückkehr — mit Zeile den Teilwert bis zur
> letzten Zeile, ohne Zeile «—»; die Gruppe bleibt beim Kanal, ein anderer Zähler behält seinen Wert, nichts füllt
> (`quellenwahl.endet_mit_teilwert`/`deckt`, `bilanz_leser._gedeckt`, Grund `GRUND_ENDET_VOR_BIS`). Bis dahin fiel der
> ganze Tag auf die Tageszeile des Bestands zurück, bis der Zähler wieder lieferte. Der laufende Zeitraum bleibt, wie er
> war; der Monatsabschluss geht vor. Leser, die einen Zeitraum nur voll gedeckt nehmen (Schreiber ohne Bestätigung des
> Anwenders, Monatsabschluss-Vorschlag, Daten-Checker «Datenquelle Monatswert», Preis- und Netzanteil-Leser), bleiben
> dabei (HA-PARITAET §5). Für die Prognose ist ein solcher Tag kein Vergleichstag (§4.1f «Welche Tage», HP-3).
> **Zeile mit 0 ⇒ 0 (Harte Regel Nr. 2 c, Etappe 1, Lauf 2):** führt der Zähler am Tag eine Zeile, gilt ihr Wert, auch 0
> — am Speicher (`TagesBilanz.speicher_ladung_erfasst`/`speicher_entladung_erfasst`, gesetzt in
> `bilanz_zeitraum` aus den Kategorien der Komposition; `tage-werte` zeigt mit Marke den Wert, ohne Marke am Tag des
> Bestands wie bisher Σ 0 ⇒ kein Wert), an PV-Modulen und Balkonkraftwerk (`energie.pv_anlage_gemessen_kwh`,
> `bkw_gemessen_summe_kwh`: ohne Schlüssel kein Wert, mit Schlüssel 0 ⇒ 0) und je Erzeuger (`erzeuger_kwh_je_investition`
> behält die 0; der Rückfall auf die Leistung greift dann nicht). Der Monat aus Tagen trägt die Marken weiter
> (`TagesMonatsSumme.pv_erfasst`, `bkw_erfasst_ids`, `speicher_ladung_erfasst`/`speicher_entladung_erfasst`):
> *Cockpit → Monat* zeigt einen Monat, dessen Tage nur 0 tragen, als 0 (`aktueller_monat._collect_tagesebene_data`), die
> Monats-Fakten setzen `mengen_mit_wert` (`monats_fakten/bau._marken_aus_tagen`); trägt ein Modul im Monat einen
> gespeicherten Wert (Teilsumme), geht er der 0 der Tage vor (Nr. 7, `bau._pv_aus_tagen`). Monatssummen ändern sich
> dadurch nicht.
> **Quellenwahl:** je Tag und je Monat EINE Wahl für alle Eingänge der Gruppe — die Kanäle nur, wenn jeder benötigte
> Kanal den Zeitraum deckt (voll, oder mit dem Teilwert einer andauernden Lücke, oben); sonst rechnet der bisherige Leser den ganzen Zeitraum aus Tages- und Stundenzeilen
> mit den unten beschriebenen Regeln (**Bestandspfad**, Lesart 1 — für die Mengen nur Tage und Monate ohne volle Kanal-Deckung).
> Nicht umgestellt sind die E-Mobilitäts-Aufteilung derselben Monatszeile und die stundengepaarten Spalten (Direktverbrauch,
> Überschuss, Defizit) — sie bleiben aus den Stundenzeilen. Der Kalendermonat je Sensor („Aus HA laden", Import,
> Monatsabschluss-Vorschlag, HA-Weg von *Cockpit → Monat*) nimmt das Kanal-Δ, wenn die Spiegel aller Bilanz-Sensoren den
> Kalendermonat decken, sonst HAs Monatswert — auch dort ohne Deckel (§6b, „Wo der Plausibilitätsdeckel gilt").

> **Die PV-Achse über Tag, laufenden und abgeschlossenen Monat** (Richter ist die Abnahme-Matrix `backend/tests/test_pv_achse_matrix.py`):
>
> - **Tag, Anlagenzähler trägt ihn** (nicht jeder Erzeuger misst den ganzen Tag): ein Erzeuger mit eigenem Zähler behält seinen **Tageswert** (Σ seiner brauchbaren Stunden-Slots; ein Balkonkraftwerk mit Modul-Kindern den Rest nach ihnen, E4). Gemessen ist er, wenn kein Slot verworfen wurde, kein Tagesreset vorliegt und die Anlagen-Energie seiner Stunden ohne eigenen Slot plus seine Bündel-Energie höchstens **1 %** des Tages ist (`DAEMMERUNGSREST_ANTEIL`, eine Setzung). Die übrigen Träger teilen den Rest nach kWp (Marke `kwp_anteil`); übersteigen die Messungen den Anlagenzähler — oder misst jeder, aber mit anderer Summe —, werden sie gemeinsam auf ihn skaliert. Σ Tages-Keys = Σ Stunden. Layer: `core/berechnungen/pv_tages_praezedenz.py` (`gemessene_tageswerte`, `loese_aggregat_tag_auf`). Gespeicherte Tage nach älterer Regel heilen durch „Tag neu aggregieren" bzw. die Reparatur-Werkbank.
> - **Tag ohne HA-Stundenwerte:** liefert die Zählertabelle die PV-Achse, stehen in `komponenten_kwh` nur ihre PV-Keys — eine Leistungs-Summe der Kurve (`pv_gesamt`, `pv_<bkw>` neben `bkw_<bkw>`) steht nicht daneben (sie zählte doppelt).
> - **Monat ohne Abschluss = Summe der Tage (Cockpit → Monat, Nachtrag N5, 27.11.2026):** liest *Cockpit → Monat* die Tagesebene
>   (`lade_monats_summen`, dieselbe Summe wie *Energieprofil → Monat*; der heutige Tag steht darin, sobald der Heute-Lauf ihn
>   gebildet hat — alle 15 Minuten, dieselben Zeilen wie *Cockpit → Tag*), gilt sie für jedes Feld, dessen Tage am Monatsersten
>   beginnen (`aktueller_monat._tage_tragen`), gegen Connector, MQTT und HA-Statistik; nur ein gespeicherter Wert (der Abschluss)
>   geht vor (`datenquellen.gewinner_je_feld(tage_tragen=…)`). Bedingung ist nur der Beginn: fehlt danach ein Tag, fehlt er
>   auch im Monat (450 statt 468 in einer Prüfwelt, gleich *Energieprofil → Monat*); führt Home Assistant für ihn Werte, nennt
>   ihn der Daten-Checker (`tageswerte_fehlen_tage`, «Tage neu aufbauen»). **Nachtrag N6:** (1) Die Wärme/Klima-Felder eines Geräts tragen nur, wenn
>   seine Größen (Strom, Wärme, Heizung, Warmwasser, Strom je Funktion, Kälte) aus **denselben Tagen** stammen
>   (`tage_tragen._wp_tage_gleich`, Tage je Größe aus `waerme_verlauf.lade_waerme_monatsmengen_je_geraet`); sonst gilt für alle
>   der Weg davor (gemessen: 04.07. 12:20 Strom 25,5 / Wärme 64,8 → 25,2 / 75,6, Arbeitszahl 3,0). (2) Eine **gespeicherte
>   Monatszeile im laufenden Monat** ist ein Zwischenstand: für die Felder, die die Tage tragen und die eine frischere Quelle
>   ersetzen würde (`tage_tragen._zwischenstand`), gilt die Summe der Tage, nicht die HA-Monatsstatistik der Geräte
>   (`gewinner_je_feld(zwischenstand=…)`; gemessen 226,8 → 820,8 = Σ Tage); ohne frischere Quelle bleibt der gespeicherte
>   Wert. (3) Ein **vergangener** Monat ohne Abschluss folgt den Tagen unter derselben Bedingung wie der laufende
>   (`tage_tragen._summen_vergangen`; dort zählt die Tagesebene nur für die Felder, die sie trägt; die Wärmepumpe liest im
>   vergangenen Monat weiter die Monatsstatistik bzw. die Kanäle) — gemessen: MQTT-Modul neben HA-Modul, Oktober 75,0 → 255,0;
>   flacher String Juni 630,0 → 270,0; Tageslücke Juni 540,0 → 522,0. **Nachtrag N7 (Q1):** im vergangenen Monat trägt ein Feld
>   nur, wenn seine Tagesspur auch bis zum **Monatsletzten** reicht (`_tage_tragen(monat_ende=…)`, Ende der eigenen Abdeckung
>   `DatenquelleInfo.abdeckung_bis`); sonst gilt der Weg wie in 4.3.2 — gemessen vorher: Netz-Zähler ohne Statistik ab Juni
>   0,4 kWh (eine Stunde des Mai, Autarkie 99,9 %) statt «—»; eedc hat nur den 01.06.: PV 18 statt 540. Sie ist dann kein Teilzeitraum: die Modul-Felder aus der
>   HA-Monatsstatistik des heutigen Sensors ersetzen sie nicht mehr. **Entfallen** ist damit der zweite Rechenweg «Σ der
>   Modul-Monatsfelder ersetzt die Tage» (#361-Ersatz für die Tagesebene); er ließ behaltene Werte vor einem Sensorbeginn und
>   MQTT-Module weg (Lab Anl. 6 November 6 650,91 statt 9 886,07). Beginnen die Tage eines Felds erst nach dem Monatsersten,
>   bleibt die Regel davor. Ein **vergangener** Monat ohne Abschluss liest die Tagesebene ganz (auch für Felder, deren Tage
>   später beginnen), wenn behaltene Werte eines Felds in ihn reichen (Zeile «eingefroren → HA» mit Beginn nach dem Monatsersten, `_behaltene_werte_im_monat`) — die
>   HA-Statistik des zugeordneten Sensors kennt die Zeit davor nicht. *Cockpit → Jahr* (`jahres_aggregat.baue_jahr`), der
>   PDF-Monatsbericht und der Vorjahresmonat rufen dieselbe Rechnung. «Aus HA laden», Monatsabschluss-Vorschlag und Import
>   lesen weiter die HA-Monatsstatistik (unberührt).
> - **Laufender Monat (Cockpit → Monat):** die Quellen-Präzedenz steht in `core/berechnungen/datenquellen.py::gewinner_je_feld`; Merge und Teilzeitraum-Marke entstehen beide daraus. Ein Anlagenzähler aus der HA-Monatsstatistik oder MQTT ab Monatsbeginn misst den Monat bis jetzt und geht durch die P7-Auflösung: Quellen mit eigenem Wert gewinnen, er füllt den Rest (N-587). Grundgesamtheit sind die aktiven `pv-module` **und** Balkonkraftwerke (`erzeuger_traeger`, ein BKW mit Modul-Kindern tritt an sie ab); nur die Quellen HA-Statistik und MQTT, ein gespeicherter Wert (`gespeichert`) bleibt unberührt, ebenso der Connector mit Abdeckung (#361). Der abgeschlossene Monat liest den Zähler genauso (N-611, `pv_monatswerte.lade_pv_je_monat`). Code-Ort `aktueller_monat/aggregation.py::_anlagen_pv_zaehler` (Formel unten). Ersetzbar bleiben Tagesebene (nur ohne `tage_tragen`, siehe oben), MQTT-Rückfall, Connector ohne Abdeckung und im laufenden Monat auch der gespeicherte Zwischenstand (für Felder, die die Tage tragen, gilt dort seit N6 die Summe der Tage, siehe oben) und der Connector mit Abdeckung. Die eigene BKW-Zeile aus der Tagesebene nennt nur gemessene Tageswerte (`energie.bkw_gemessen_kwh_je_investition`).
>
>   ```
>   PV-Achse (Monat) = Σ gemessene Quellen + max(0, Anlagenzähler − Σ gemessene Quellen)   (Rest nach kWp auf die Quellen ohne Wert)
>   ```
>
> - **Gemessene 0 (Cockpit → Monat):** hat eine Quelle im Monat **gemessen**, gilt ihr Wert auch, wenn er 0 ist — für Einspeisung, Netzbezug und den Anlagen-PV-Zähler und, bei HA-Statistik und MQTT, für **jedes Zählerfeld jedes Geräts** (`quellen_leser._null_ist_messwert`: `ist_zaehler_differenz_feld`, jeder Typ — PV-String, Wechselrichter, Balkonkraftwerk, Speicher, Wärmepumpe, Wallbox, E-Auto, Sonstiges; Grundregel Quellentreue, N-881, 17.12.2026). Ein Feld, das kein Zählerfeld ist (eine Preis-Spreizung), kommt nur mit einem Wert über 0. Gemessen heißt bei der HA-Statistik mindestens **ein Intervall** (`SensorMonatswert.intervalle ≥ 1`: Anker + eine Zeile oder zwei Zeilen — eine einzelne Zeile misst nichts), bei MQTT beide Ränder der Standreihe (`mqtt_monats_mengen`; beim Rückfall auf den ersten Stand des Monats trägt auch die 0 den Teilzeitraum), bei der Tagesebene mindestens eine Stunde mit Wert (`TagesMonatsSumme.einspeisung_erfasst`/`netzbezug_erfasst`, nur diese zwei Felder, dazu Strom und Wärme der Wärmepumpe). Ein nicht zugeordneter Zähler und einer ohne Zeilen im Monat bleiben `None` mit Grund — außer im **abgeschlossenen** Monat bei zugeordnetem Zähler (HP-1, seit 20.12.2026): dort steht kein Grund-Text, sondern das Symbol «siehe Daten-Checker», wenn `zaehler_ohne_monatswert` oder `md_feld_nicht_erfasst` den Monat nennt (`kontext.deckung` → `MonatsDeckung.verweis`, Feld `datenlage_verweise`; vor dem ersten Wert des Zählers kein Symbol); *Cockpit → Jahr* bündelt dieselben Verweise über dem Vergleich (`services/daten_checker/zaehler_ohne_monatswert.jahres_datenlage`, aufgerufen in `jahres_aggregat.baue_jahr`; Felder `datenlage_verweise`/`datenlage_beschriftung` «Summe unvollständig»), der Satz `hinweis_ohne_wert` bleibt nur für Monate, die kein Befund nennt. **Gespeicherte 0 im abgeschlossenen Monat (N-881 Teil 2, 17.12.2026; Gernot: «Wenn der Monatsabschluss (manuell oder Import) = 0 ist, dann zeigt Monat und Jahr 0»):** trägt der Monatsabschluss für ein Feld eine 0, zeigt *Cockpit → Monat* 0 mit Herkunft «gespeichert», und keine andere Quelle füllt sie — `quellen_leser._collect_saved_data(…, null_ist_wert=True)` setzt das Feld bei `wert > 0` **oder** Marke: `MetaFakten.mengen_mit_wert` (`pv` — Anlagenwert gespeichert, ein Balkonkraftwerk oder ein Modul mit eigenem Wert; `speicher_ladung`/`speicher_entladung`, `bkw_erzeugung`/`bkw_eigenverbrauch`, `eauto_km`/`eauto_verbrauch`, `sonstiges_erzeugung`/`sonstiges_abgabe`; gesetzt in `imd_monatsaggregat.imd_typ_beitrag` und `monats_fakten/bau._mengen_mit_wert`), an der Wärmepumpe `WpFakten.strom_gemessen`/`waerme_gemessen`. *Cockpit → Jahr* faltet dieselben Monate und zeigt dieselbe 0. Im **laufenden** Monat bleibt die gespeicherte Zeile ein Zwischenstand: eine 0 dort setzt kein Feld, die frischere Quelle gewinnt (wie jede gespeicherte Zahl). Drei Größen laufen nicht über die Marke, und auch dort bleibt die gespeicherte 0 im abgeschlossenen Monat 0: die **Heimladung** (Wallbox, «Heim: gesamt/PV/Netz» am E-Auto) entscheidet der Pool (`aggregation.emob_heimladung_pool`, die gespeicherte Zeile je Gerät füllt dort eine andere Quelle nur, wo ein Feld fehlt; «Ladung PV» über `EmobFakten.ladung_mit_pv_wert_kwh`, N-878) — gemessen: «Ladung gesamt» der Wallbox 0 im Abschluss bei 100 kWh aus Home Assistant zeigt in *Cockpit → Monat*, *Cockpit → Jahr* und der Monatsdaten-Tabelle 0 (leeres Feld: 100). Den **Kühlanteil** und die **Kosten externer Ladung** eines abgeschlossenen Monats liest eedc nur aus dem Abschluss, keine andere Quelle füllt sie — gemessen: Kühl-Zähler 0 bzw. «Extern Kosten» 0 im Abschluss bei 80 kWh bzw. 50 € aus Home Assistant; die Werte aus Home Assistant stehen in keiner Zahl von *Cockpit → Monat*, auch nicht bei leerem Feld, der Kühlanteil zeigt 0 (leeres Feld: «—»). Sichtbare Folge: Speicher 0/0 im Abschluss bei 100/90 aus Home Assistant zeigt 0/0 statt 100/90; Module und Balkonkraftwerk 0 bei 1 200 kWh aus HA zeigen PV 0 statt 1 200 (Messung an Arbeitskopien, 17.12.2026). Liegt der gespeicherte Anlagenwert über der Summe der eigenen Werte aller PV-Quellen, nennt es der Daten-Checker (`md_anlagenwert_ueber_geraeten`, Schwelle 2 % wie `messpunkt_zaehler_mehr_als_strings`; Layer `pv_verteilung.anlagenwert_ueber_geraeten_kwh`) — eedc rechnet mit der Summe der Geräte. **Teil 3 (18.12.2026; Gernot: «Es ist richtig, dass „—“ angezeigt werden soll, wenn HA oder MQTT keinen Wert liefert.»):** weitere Marken — `eauto_v2h` (V2H-Rückspeisung, `imd_monatsaggregat.imd_typ_beitrag`) und aus dem Topf der Heimladung `emob_extern_kwh`, `emob_extern_euro`, `emob_ladevorgaenge` (`eauto_wirtschaftlichkeit.EmobLadungPool.mengen_mit_wert`, gesetzt in `summiere_emob_quelle` über `POOL_MENGEN`, im Topf `emob_heimladung_phasen._marken_des_topfs` von der Seite, deren externes Paar zählt; Ladevorgänge von beiden Seiten) — lesen *Cockpit → Monat* im abgeschlossenen Monat (`komponenten._emob_mengen`: V2H und externe Ladung in kWh), *Cockpit → Jahr* über die Faltung und *Auswertungen → Tabelle* (`monatsdaten_aggregiert._zeile_emob_zusatz`: Fahrverbrauch, V2H, externe Ladung kWh und €, Ladevorgänge): eine gespeicherte 0 steht als 0, ohne Marke «—». Unverändert: der Kühlanteil der Tabelle, die Effizienz-Rechnung des E-Autos (`core/berechnungen/emob.py`), die Community-Sendung, die Hubs und der Untertitel «davon extern» (nur über 0). **Abschluss gegen Home Assistant (`md_weicht_von_ha_ab`, Hinweis):** der gespeicherte Monatsabschluss geht vor; weicht er an einem Zählerfeld mit zugeordnetem Sensor um mindestens 2 kWh **und** 5 % des größeren Betrags vom Monatswert ab, den Home Assistant heute führt (bei km, Ladevorgängen, Starts, Betriebsstunden: 2 in der Einheit des Felds und 5 %; Layer `monatswert_vergleich.monatswert_weicht_von_ha_ab`, Toleranz wie die Drift der Tage), nennt der Daten-Checker das Feld mit der Zahl der Monate und dem Monat der größten Abweichung. Beide Werte liest er wie die Vorschau des Statistik-Imports (`ha_statistics.monatswerte_gegen_ha`: nur abgeschlossene Monate mit Monatsdaten-Zeile, HA-Wert nur mit mindestens einem Intervall, der PV-Gesamtzähler gegen die lokale Summe ohne Wandlungsverluste nach N-658); einen Monat, den `monatswert_ueberholt` oder `md_anlagenwert_ueber_geraeten` nennt, lässt er aus. **Folge an der PV-Achse:** steht der Zähler eines Strings, während der Anlagenzähler läuft, trägt der String 0, und die PV-Erzeugung ist die Summe der Strings — der Anlagenzähler füllt nur Quellen **ohne** Wert (Prüfwelt F02: 27 kWh, gleich *Energieprofil → Monat* und dem Weg, auf dem die Tage den Monat tragen; bis 17.12.2026 63 kWh — die String-0 galt als „kein Wert", der Anlagenzähler gab dem String seinen Rest). Den Fall nennt der Daten-Checker (`messpunkt_zaehler_mehr_als_strings`, wo der Kanal den Monat trägt, seit N6 auch im laufenden Monat — seit N7 dort nur über die abgeschlossenen Tage bis gestern, am Ersten des Monats nicht; in Monaten aus dem Abschluss seit N-881 Teil 2 `md_anlagenwert_ueber_geraeten`). Bis 17.12.2026 galt die gemessene 0 nur für Speicher, Balkonkraftwerk, Wallbox, E-Auto und (seit HA-Bauform E4d) Wärmepumpe; über MQTT galt sie für kein Feld. Benannt: ein eingefrorener Sensor mit weiterlaufenden Zeilen ist 0 (wie HA ihn zeigt); im laufenden Monat schlägt eine HA-0 den gespeicherten Zwischenstand wie jeder HA-Wert. Steht die einzige PV-Quelle ohne Anlagenzähler und ohne Einspeisung (Nulleinspeisung), erkennt eedc einen eingefrorenen Sensor nicht — es fehlt eine Gegengröße. Ein gespeicherter Wert aus der Zeit vor der Spur in Home Assistant (etwa eine alte Formular-0 vor der Anschaffung) bleibt stehen; eedc schreibt ihn nicht um. Dieselbe Regel gilt im Monatsabschluss-Vorschlag und im Statistik-Import (Absatz «Eine 0 aus Home Assistant ist 0» im Abschnitt zum PV-Anteil der Heimladung). Proben: `test_n585_gemessene_null.py`, `test_mqtt_zaehlerstand_ist_keine_monatsmenge.py::test_n881_gemessene_null_eines_strings_ist_ein_wert`, `test_c1c_aktueller_monat_monats_fakten.py::test_n881_gespeicherte_null_im_abgeschlossenen_monat_ist_null`, `test_daten_checker_pv_teilabdeckung.py::test_n881_anlagenwert_ueber_den_geraeten_ist_ein_befund`, `test_tabellen_spalten.py`, `test_n651_n658_matrix_checker_vorschau.py::test_n881_abschluss_weicht_von_ha_ab`.
> - **Balkonkraftwerk mit Modul-Kindern:** der Monat tritt ab, in jeder Form — laufend, ohne Abschluss, abgeschlossen und im Tageswert-Rückfall der Monats-Fakten (`pv_verteilung.bkw_kinder_luecken_kwh`, Stufe 2 von P7; N-627). Gezählt werden nur Kinder, die im Monat aktiv sind (ADR-002/P11); der BKW-Wert füllt ihre Lücken (`max(0, BKW − Σ gemessene Kinder)` nach kWp), gemessene Kinder gewinnen, und das BKW trägt danach weder die PV-Achse noch eine eigene Zeile. Code-Ort `aktueller_monat/aggregation.py::_bkw_abtretung`. Der Tag bleibt bei E4.
> - **Modul ohne Wert, kein Gesamtwert:** die **Anzeige-Summe** nimmt die vorhandenen Werte (`pv_monatswerte.pv_teilsumme_je_monat`, `pv_vollstaendig=False`, Hinweis „Teilsumme"; der Daten-Checker nennt den Monat). Die **Prüf-Summe** `pv_summe_je_monat` bleibt `None` — Daten-Checker-PV-Map, Import-Vorschau und `gesamt_pv_kwh` prüfen nur vollständige Monate (N42 gilt nur für die Prüf-Leser).
> - **Tageswert-Rückfall der Monats-Fakten** (`services/monats_fakten/bau.py`, Phasen von `_baue_fakt`; N-121/N-627/N-626/N-725): ergibt die P7-Auflösung für einen Monat **nichts** (`None` — kein Modulwert, kein Anlagenwert) und ist die Tagesebene geladen (mit `inkl_nur_tageswerte` oder für den Ladeanteil, `laden.py::_tagesebene`), trägt die **Modulsumme der Tage**: die Tages-Keys der Module plus die Tages-Keys der Balkonkraftwerke, die im Monat an aktive Modul-Kinder abgetreten haben (`abgetretene_bkw_ids` über die aktiven `pv-module`/`balkonkraftwerk`; N-627 — eine Umbuchung zwischen den beiden Gruppen, die Summe bleibt). Ein aufgelöster Wert, auch ein teilweise geschätzter, wird nie überschrieben; erst danach nimmt der Monat die Teilsumme der vorhandenen Modulwerte (N-626). Reihenfolge: **vollständige Summe → Tageswert → Teilsumme**. `pv_vollstaendig` folgt den Modulen auch im Rückfall (N-725): wahr nur, wenn die P7-Summe vollständig war oder der Monat gar keinen Modulwert trägt (der laufende Monat) — ein Monat mit Modul-Lücke bleibt „Teilsumme", auch wenn die Tagesebene die Zahl liefert. Code-Ort `_pv_aus_tagen`.
>
>   **BKW-Rest (N-640):** trägt der Monat weder eine BKW-Zeile noch einen BKW-Anteil am Anlagenwert (N-621), kommt die BKW-Erzeugung aus den Tagen (`Tages_BKW` = BKW-Tages-Keys ohne die abgetretenen). Ist ein Teil davon nur ein kWp-Anteil am Anlagenzähler der Tage (Balkonkraftwerk ohne eigenen kWh-Zähler, Tages-Key mit Marke `kwp_anteil`, N-628) und kommen die Module aus **gespeicherten, vollständigen** Monatswerten (nicht aus den Tagen), bekommt das Balkonkraftwerk den Rest des Anlagenzählers:
>
>   ```
>   BKW_Monat = Tageswert_BKW_gemessen + max(0, Σ Tages_Module + Σ Tages_BKW − Modulsumme_Monat − Tageswert_BKW_gemessen)
>     Tages_Module           = Tages-Keys der Module + abgetretene BKW-Tages-Keys (N-627)
>     Tageswert_BKW_gemessen = min(Tages_BKW, Σ BKW-Tages-Keys ohne kwp_anteil)
>   ```
>
>   Kommen die Module selbst aus den Tagen oder sind sie nur eine Teilsumme, bleibt der Tageswert (dann sind beide Seiten Anteile derselben Tage). Ein Ergebnis 0 setzt keine Tageswert-Marke. Code-Ort `_bkw_rest`; `pv_kwh = Modulsumme + BKW + BKW-Anteil am Anlagenwert` steht in `_erzeugung` (N-621), dort auch die Wandlungsverluste aus dem Kanal-Monat (N-588).

**Die übrigen BKW-Monatsgrößen** (`BkwFakten.eigenverbrauch_gemessen_kwh`, `.speicher_ladung_kwh`, `.speicher_entladung_kwh`) sind die
Summen der Felder `eigenverbrauch_kwh`, `speicher_ladung_kwh` und `speicher_entladung_kwh` aller BKW-Zeilen des Monats
(`imd_typ_beitrag` → `monats_fakten/roh.py::_falte_bkw` → `bau.py::_bkw_fakten`) — auch für ein Balkonkraftwerk, das an Modul-Kinder
abgetreten hat oder einen Anteil am Anlagenwert bekommt; dort fallen nur Erzeugung und Rest-Eigenverbrauch weg.
`eigenverbrauch_gemessen_kwh` ist der rohe Wert für die Anzeige; die Finanz-Zeile nimmt `rest_eigenverbrauch_kwh` (P9, §3.2 „Finanzielle
Kennzahlen").
Aus dem angezeigten Paar Erzeugung/Eigenverbrauch bildet die Cockpit-Antwort (Monat, Jahr-Kopf nach der Faltung, Jahr-Monate) **Einspeisung**
`bkw_einspeisung_kwh` = Erzeugung − Eigenverbrauch und **EV-Quote** `bkw_eigenverbrauch_quote_prozent` = Eigenverbrauch ÷ Erzeugung × 100
(`core/berechnungen/bkw_finanz.py`, `computed_field` am Antwortmodell; ohne Eigenverbrauch — etwa am Tag — fehlen beide). Seit Päckchen
Z-Client (9.11.2026); vorher rechnete der Block Balkonkraftwerk sie im Client.

> **Lesequelle der Monatsgrößen ist `services/monats_fakten/::lade_monats_fakten`** (ADR-002/**P10**, [Konzept](KONZEPT-MONATS-FAKTEN.md)).
> Sie liefert die **ganze** Monatszeile kanonisch aufgelöst — die PV ist darin ein Feld (`erzeugung.pv_module_kwh` bzw.
> `erzeugung.pv_kwh`), daneben stehen Zähler, Speicher, E-Mobilität, Wärmepumpe, Sonstiges, Tarif, §51 und die
> Verbrauchs-Kennzahlen. Sie **ruft** `lade_pv_je_monat` (die P7-Regel bleibt unverändert) und wendet **einmal** alle Zeitfilter
> (`aktiv` · Anschaffung · Stilllegung) und den Dienstwagen-Filter an. Wer eine abgeleitete Monatsgröße auswertet, nimmt sie von
> dort; `lade_pv_je_monat` direkt zu rufen bleibt richtig, wo **nur** die Pro-Modul-PV gebraucht wird (String-Vergleich,
> PV-Diagnose). Ausgenommen sind Schreib-, Import- und Checker-Pfade — die Schicht ist reines Lesen.

> **Ein Name, drei Größen:** `pv_erzeugung_kwh` ist die **DB-Spalte** `Monatsdaten.pv_erzeugung_kwh` (manuelles
> Gesamt-Aggregat, s. o.), der **Schlüssel in `InvestitionMonatsdaten.verbrauch_daten`** (Erzeugung *dieses einen* Moduls) und das
> **Response-Feld** von `/monatsdaten/aggregiert` (PV-Module **+** Balkonkraftwerk). Der Identifier bleibt, weil er zugleich
> MQTT-Topic-Segment, CSV-Spaltenname und Backup-Feld ist. Siehe [Glossar](GLOSSAR.md#energie--bilanzen).
>
> ⛔ **Der Wechselrichter ist kein PV-Erzeuger:** `PV_ERZEUGER_TYPEN = ("pv-module", "balkonkraftwerk")`, baumweit. Das Feld
> `wechselrichter/pv_erzeugung_kwh` liest niemand; es trägt `nur_bestand`, erscheint nur, solange eine alte Zuordnung daran hängt,
> und der Daten-Checker sagt, wohin sie gehört (#388). **Wer die Gruppe `pv_energie` erweitern will, liest zuerst den Wächter**
> `test_wechselrichter_kein_pv_erzeuger.py::test_es_gibt_genau_drei_pv_energie_quellen`: er hält Eingabe-Registry und Rechen-Kern
> gegeneinander.

### Schicht 2: Berechnungslogik

| Datei | Funktionen | Beschreibung |
|-------|-----------|-------------|
| `services/monats_fakten/` | `lade_monats_fakten()`, `finanz_zeile_eingabe()`, `kennzahlen_aus_fakten()` | **Eingabe-Aufbereitung, keine Formel** (ADR-002/P10): löst die Monatszeile einmal auf und ruft die SoT-Helfer. Vorschaltet jeder aggregierenden Lese-Sicht |
| `core/calculations.py` | `berechne_monatskennzahlen()`, `berechne_speicher_einsparung()`, `berechne_eauto_einsparung()`, `berechne_waermepumpe_einsparung()`, `berechne_roi()` | Reine Berechnungsfunktionen ohne DB-Zugriff |
| `core/berechnungen/ust_eigenverbrauch.py` | `berechne_ust_eigenverbrauch()` | USt auf den Eigenverbrauch (§3.7) |
| `api/routes/cockpit/` | Endpunkte `uebersicht`, `prognose-vs-ist`, `nachhaltigkeit`, `komponenten-zeitreihe`, `pv-strings` u. a. | Aggregation aller Daten für Dashboard |
| `api/routes/aussichten/` | 5 Endpunkte | Prognosen (`prognose.py`, `trend.py`, `wetter.py`) und Finanz-Prognose (`finanzen.py` als Orchestrator, Phasen in `finanz_eingaenge.py` · `finanz_rueckblick.py` · `finanz_prognose.py` · `finanz_zerlegung.py`) |
| `api/routes/investitionen/` | ROI-Dashboard (`roi.py::get_roi_dashboard`) | PV-System-Gruppierung und ROI pro Komponente |
| `api/routes/strompreise.py` | `lade_tarife_fuer_anlage()` | Multi-Tarif-Lookup mit Fallback |
| `utils/sonstige_positionen.py` | `berechne_sonstige_summen()` | Strukturierte Erträge/Ausgaben |
| `services/energie_profil/` (Fassade `services/energie_profil_service.py`) | `aggregate_day()`, `rollup_month()`, `backfill_range()` | Tages-Aggregation + Monats-Rollup |

### Schicht 3: Frontend-Anzeige

Die **Sicht** (Spalte „Wo in v4") folgt der Achsen-Navigation (Cockpit = Zeit-Achse, Komponenten = Was-Achse, Auswertungen = Wie-Achse — siehe [Bedienung](HANDBUCH_BEDIENUNG.md#1-navigation--grundprinzip)):

| Wo in v4 | API-Endpoint | Angezeigte Kennzahlen |
|-------|-------------|----------------------|
| [Cockpit → Monat/Jahr](HANDBUCH_BEDIENUNG.md#2-cockpit--die-zeit-achse) | `GET /api/cockpit/uebersicht/{id}?jahr=` | Autarkie, EV-Quote, Netto-Ertrag, Rendite, CO2 |
| [Auswertungen → Prognose](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist) | `GET /api/cockpit/prognose-vs-ist/{id}?jahr=` | Performance Ratio pro Monat |
| [Cockpit → Jahr/Gesamt](HANDBUCH_BEDIENUNG.md#24-jahrgesamt) · [Auswertungen → CO₂](HANDBUCH_BEDIENUNG.md#4-auswertungen--die-wie-achse) (§4.4) | `GET /api/cockpit/nachhaltigkeit/{id}` | CO2-Zeitreihe (Block „CO₂-Bilanz"), Äquivalente, Amortisation — **die eine CO₂-Quelle beider Sichten** ([§3.8](#38-co2-bilanz)) |
| [Komponenten](HANDBUCH_BEDIENUNG.md#3-komponenten--die-was-achse) (je Typ) | `GET /api/cockpit/komponenten-zeitreihe/{id}` | Speicher-Effizienz, WP-Arbeitszahl, E-Auto PV-Anteil |
| [Komponenten → PV-Anlage](HANDBUCH_BEDIENUNG.md#32-pv-anlage) | `GET /api/cockpit/pv-strings/{id}?jahr=` | SOLL vs IST pro String |
| [Auswertungen → ROI](HANDBUCH_BEDIENUNG.md#42-roi) | `GET /api/investitionen/roi/{id}` | ROI%, Amortisation pro System |
| [Auswertungen → Tabelle](HANDBUCH_BEDIENUNG.md#45-tabelle-werte-werkbank) | `GET /api/monatsdaten/aggregiert/{id}` | Spalten-Explorer, Vorjahres-Delta |
| — (nur API, ohne Aufrufer in der Oberfläche) | `GET /api/aussichten/kurzfristig/{id}` | 7-Tage PV-Prognose (**ohne** SFML — `api/routes/aussichten/` kennt die Quellenwahl nicht) |
| [Cockpit → Aussicht](HANDBUCH_BEDIENUNG.md#25-aussicht) | `GET /api/aussichten/langfristig/{id}` | 12-Monats-Prognose |
| [Cockpit → Aussicht](HANDBUCH_BEDIENUNG.md#25-aussicht) | `GET /api/aussichten/trend/{id}` | Degradation, Jahresvergleich |
| [Auswertungen → Finanzen](HANDBUCH_BEDIENUNG.md#41-finanzen) | `GET /api/aussichten/finanzen/{id}` | Amortisations-Fortschritt, Prognose |

**Anzeige-Ableitungen im Client (benannte Grenzen, Stand Päckchen Auswertungen 6.12.2026).** Der Client rechnet nichts (ADR-001) —
bis auf einen Kennwert der Werte-Tabelle, den er im Monat aus zwei Feldern der Antwort von `GET /api/monatsdaten/aggregiert`
bildet (`pages/auswertung/types.ts::createMonatsZeitreihe`, eine Summe); der Tag kommt fertig aus `services/energie_profil/tage_werte.py`.
Eine Backend-Größe des Monats gibt es für ihn nicht, eine neue braucht Regel-Abschnitt und Entscheid:

| Kennwert | Client-Bildung im Monat | Warum (noch) kein Backend-Feld |
| --- | --- | --- |
| `ev_ersparnis` (M2) | `ev_ersparnis_euro + bkw_ersparnis_euro` | Das Finanz-Aggregat weist beide Posten getrennt aus (§3.2); eine Summe beider gibt es im Backend nicht. |

Seit Päckchen Y nicht mehr darunter: die **CO₂-Äquivalente** (§3.8 «Äquivalente», Layer `co2_aequivalente`) und die
**Speicher-Effizienz** des Monats (`speicher_effizienz_prozent`, Layer `speicher_wirkungsgrad` auf Ladung und Entladung der Zeile, §3.3);
seit Päckchen Z-Client der **Wallbox-PV-Anteil** (`wallbox_pv_anteil_prozent`, Layer `pv_anteil_prozent` auf den zwei Feldern der Zeile,
ungerundet — die Tabelle rundet und mittelt, §3.4 «PV-Anteil der Heimladung»); seit Päckchen BB die **Speicher-Bilanz**
(Bilanz, Verlust, Wirkungsverluste, Netzlade-Kosten, PV-Ladung, Solar-Anteil, Jahresbilanz — Layer `speicher_bilanz`, §3.3
«Speicher-Bilanz») und die **SOLL-Erreichung des Tages** (`tag-detail.soll_erreichung_prozent`, §3.5d «Die Tageszahlen von *Cockpit → Tag*»);
im Nachlauf von Päckchen BB der **PV-Anteil (Heim) der E-Mobilität** (`emob_pv_anteil_prozent` an Monat/Jahr und am Tagesdetail,
Layer `pv_anteil_prozent`; am Tag samt der Ladung selbst, «Ladung des Tages» bei *Fahrt heute*) und der **spezifische Ertrag der
PV-Strings** (Jahr: `pv-strings.spezifischer_ertrag_kwh_kwp`, «alle Jahre»: die Laufzeit-Route, §3.9 «Alle Jahre»); seit Päckchen
Auswertungen (6.12.2026) der **spezifische Ertrag des Monats** der Werte-Tabelle (`spezifischer_ertrag_kwh_kwp` der Zeile, Layer
`kennzahlen.spezifischer_ertrag_kwh_kwp` auf `pv_erzeugung_kwh` und dem Nenner `anlagen_kwp` mit Rückfall `Anlage.leistung_kwp` —
derselbe Nenner wie `GET /monatsdaten/{id}`; ungerundet, **nicht** aufs Jahr normiert, anders als der Sensor
`spezifischer_ertrag_kwh_kwp` §3.1). Ein Monat ohne PV-Wert zeigt dort und in «PV-Erzeugung» «—» statt 0.

**Die übrigen Rechenstellen der Sichten** stehen in der Baseline des Wächters (`frontend/rechenstellen-baseline.txt`, Stand
Päckchen BB: 23) und haben einen dieser Gründe:

| Grund | Stellen |
| --- | --- |
| **Vorzeichen / Richtung** — kein Fachwert, nur «bezieht» oder «speist ein» | `EnergieFluss.tsx::netzRichtung`, `TagVerlaufChart.tsx::baueChartDaten` |
| **Hinweis-Delta / Bedingung** — die Differenz wird nicht als Zahl gezeigt, sie entscheidet nur, ob ein Satz erscheint (die Zahlen daneben kommen aus der Antwort) | `SolarAussicht3Tage.tsx` (2), `waermeVerteilung.ts::verteilungHinweise` (2), Wärmepumpe «Aufgeteilte Menge X von Y kWh» (`KomponentenSektionen.tsx` 2, `WaermepumpeModusSplit.tsx`; W-17b, §3.5e) |
| **Vergleichs-Delta / Sortierung** — Abstand zweier gelieferter Werte | Community (`CommunityPVErtragTeile.tsx` 3, `CommunityRegionalTeile.tsx` 4, `CommunityTrendsTeile.tsx`), `StrompreiseTeile.tsx` (Preis-Delta), `SpeicherSizingIST.tsx` (Delta zur Basis) |
| **Balkenbreite** — Geometrie | `AussichtTeile.tsx` (2) |
| **Live-Auslastung kW ÷ kWp** — die PV-Gruppe faltet der Client aus ihren Mitgliedern (`energieFlussLayout.ts`), ein Feld je Komponente deckte sie nicht | `EnergieFluss.tsx` (Kachel-Tooltip), `GruppenListeOverlay.tsx` |

**Eine Formel, ein Ort — gewächtert (Päckchen Z3, 9.11.2026):** eine neue Rechenstelle außerhalb des Layers (Quote oder
Differenz zweier Mengen, Menge × Preis oder × Literal, Preis ÷ Menge, im Client auch Menge ÷ Leistung) macht
`backend/tests/test_dezentrale_rechenstellen.py` bzw. `npm run check:rechenstellen` rot; der Bestand steht in einer Baseline,
die nur schrumpft (ADR-001).

---

## 2. Konstanten

Definiert in `core/calculations.py`:

| Konstante | Wert | Einheit | Verwendung |
|-----------|------|---------|-----------|
| `CO2_FAKTOR_STROM_KG_KWH` | 0.38 | kg CO2/kWh | Deutscher Strommix |
| `CO2_FAKTOR_BENZIN_KG_LITER` | 2.37 | kg CO2/L | Benzinverbrennung |
| `CO2_FAKTOR_GAS_KG_KWH` | 0.201 | kg CO2/kWh | Erdgasverbrennung |
| `CO2_FAKTOR_OEL_KG_KWH` | 0.266 | kg CO2/kWh | Heizölverbrennung |
| `SPEICHER_ZYKLEN_PRO_JAHR` | 250 | Vollzyklen | Für Speicher-Prognose |

Definiert in `core/berechnungen/heizgradtage.py`:

| Konstante | Wert | Einheit | Verwendung |
|-----------|------|---------|-----------|
| `HEIZGRENZE_C` | 15.0 | °C | Heizgradtage — Temperaturkorrektur der Verbrauchsprognose **und** wetternormierter Vergleich (§3.5f). Gradtag-Konvention, **keine** Innenraum-Temperatur. **Eine** Definitionsstelle, gewächtert von `test_berechnungs_layer_konformitaet.py::test_heizgrenze_nur_im_layer` |

Prognose-Konstanten:

| Konstante | Wert | Ort | Verwendung |
|-----------|------|-----|-----------|
| `DEFAULT_SYSTEM_LOSSES` | 0.14 (14%) | `services/pv_orientation.py` | Kurzfrist-PV-Prognose |
| `TEMP_COEFFICIENT` | 0.004 (0.4%/°C) | `api/routes/aussichten/basis.py` | Leistungsabnahme über 25°C |
| Konfidenz-Faktor | 0.15 (15%) | `api/routes/aussichten/prognose.py` (`konfidenz_faktor`) | Langfrist-Konfidenzband |

**Vorgabewerte, wenn nichts gepflegt ist** (Gaspreis, Wirkungsgrade des alten Energieträgers, Benzin-Verbrauch und -Preis,
Einspeisevergütung, Netzbezugspreis, externe Ladung), stehen in `core/wirtschaftlichkeit_defaults.py` — die Zahlen nur dort; gelesen
u. a. von `services/wp_wirtschaftlichkeit.py`, `services/eauto_wirtschaftlichkeit.py` und `core/calculations.py`.

---

## 3. Berechnungsketten nach Thema

### 3.1 Energie-Bilanz (Monatskennzahlen)

**Funktion:** `berechne_monatskennzahlen()` in `core/calculations.py`
**Verwendet in:** `GET /api/monatsdaten/{id}` (`api/routes/monatsdaten.py`, Antwortfeld `kennzahlen`); die übrigen Sichten rechnen
die Bilanz über die Layer-Funktion `berechne_verbrauchs_kennzahlen` (Kästen unten).

#### Eingabefelder

Felder, Einheiten und Quellen je Typ stehen in der [Übersicht der Größen §1](UEBERSICHT-GROESSEN.md#1-eingabefelder) und in der
[Sensor-Referenz](SENSOR-REFERENZ.md). Regeln an den Eingängen dieser Rechnung:

- **Erzeugung:** die PV-Achse des Monats aus den Monats-Fakten (`ErzeugungFakten.pv_kwh`, PV-Module + Balkonkraftwerk, P7).
- **Einspeisevergütung:** Tarif (`Strompreis.einspeiseverguetung_cent_kwh`); bei variabler Vergütung schlägt der Monatswert
  `Monatsdaten.einspeise_durchschnittspreis_cent` (#392, `resolve_einspeise_preis_cent`).
- **Netzbezugspreis:** Tarif-Arbeitspreis, ein gepflegter dynamischer Ø (`netzbezug_durchschnittspreis_cent`, HA-Sensor oder
  Monatsdaten) schlägt ihn (Kaskade im Kasten „Welcher Preis gilt").
- **Grundpreis:** Σ `Strompreis.grundpreis_euro_monat` aller im Monat gültigen Tarife — allgemein plus ein **eigener**
  Wärmepumpen-/Wallbox-Tarif (N-769, `monats_fakten.grundpreis_des_monats`).
- **Netzbezug zum WP- bzw. Wallbox-Tarif** (`netzbezug_eigener_tarif_kwh`, Typ waermepumpe bzw. wallbox, optional): die Menge, die
  der Versorger zum eigenen Komponenten-Tarif abrechnet (N-770/N-771). Wirkt nur mit eigenem Tarif dieser Verwendung; je Typ im
  Monat summiert; ohne Feld an einem Gerät mit Strom bzw. Ladung > 0 gilt der Monat als nicht gemessen (F3).
- **Leistung (kWp)** für den spezifischen Ertrag: Σ der am Monatsende aktiven Erzeuger, Module **und** Balkonkraftwerke (ein an
  Modul-Kinder abgetretenes Balkonkraftwerk zählt über seine Kinder, N-266); `Anlage.leistung_kwp` nur, wenn diese Summe 0 ist
  (`core/berechnungen/anlagen_kwp.py::anlagen_kwp`, `mit_bkw=True`). Zähler und Nenner dieselbe Grundgesamtheit (F-58, N-386).
  Die Monats-Antwort führt diese Leistung als `spez_ertrag_nenner_kwp`; Monatstext und Monatskarte nennen sie im Kopf.
  Dieselbe Leistung sendet eedc je Monat an die Community (`spez_ertrag_nenner_kwp`, §3.11, Fachregel C-8, N-877).
- **Spezifischer Ertrag und SOLL-Erreichung des Tages** (*Cockpit → Tag*, Spalte «Spez. Ertrag» der Tageswerte; N-854): der
  Zähler ist die PV des Tages, nicht `Erzeugung_gesamt`. Die Erzeugung der Tageszeile (`tage-werte.erzeugung`) ist die
  Bilanzgröße mit den sonstigen Erzeugern hinter dem Zähler (Kategorie `erzeugung_sonstiges`, etwa ein BHKW); PV-SOLL und kWp
  kennen nur die PV. Layer `energie.pv_erzeugung_ohne_sonstige_kwh`: hat ein sonstiger Erzeuger mit Zähler an dem Tag
  geliefert (Menge in den Komponenten des Tages ≠ 0 — nicht der Leistungspfad-Rückfall, aus dem `sonstiges_erzeugung` an
  Tagen ohne Zählerwert stammt; er steckt nicht in der Bilanz-Erzeugung), gilt Σ der PV-Komponenten
  (`summe_pv_anlage_kwh` + `summe_bkw_kwh` = `summe_pv_bkw_kwh`), sonst bleibt die Bilanz-Erzeugung — ohne sonstigen Erzeuger,
  mit einem ohne Zähler oder ohne Erzeugung bewegt sich keine Zahl, auch nicht durch die Rundung der Komponenten (dieselbe
  Regel wie N-852 am Bestandstag). Spez. Ertrag (Tag) = `kennzahlen.spezifischer_ertrag_kwh_kwp(PV des Tages, kWp
  des Tages)`, 2 Stellen (`services/energie_profil/tage_werte.py::_energie_spalten`); SOLL-Erreichung §3.5d. Monat, Jahr, PDF,
  HA-Export und Community lesen die PV-Größe der Monats-Fakten (`pv_erzeugung_kwh`, `erzeugung.pv_kwh`) und sind nicht betroffen.
  Grenze: ein Gerät «Sonstiges», dessen Feld `erzeugung_kwh` zugeordnet ist, dessen Kategorie aber nicht «Erzeuger» lautet,
  zählt die Bilanz als sonstigen Erzeuger, die Weiche aber nicht (sie liest die Kategorie) — an solchen Tagen bleibt die
  Bilanz-Erzeugung im Zähler (am Code gelesen, nicht gemessen).

#### Formeln

```
Erzeugung_gesamt    = PV_Erzeugung + BKW + sonstige_Erzeuger   (hinter dem Zähler)
Gesamtverbrauch     = max(0, Erzeugung_gesamt + Netzbezug + Batterie_Entladung + V2H_Entladung
                              − Einspeisung − Batterie_Ladung − Abgabe_an_Dritte)      (Regel 1, Teil 2u)

ohne Netzlade-Zähler (Regel 3):
Direktverbrauch     = max(0, Erzeugung_gesamt - Einspeisung - Batterie_Ladung)
Eigenverbrauch      = Direktverbrauch + Batterie_Entladung + V2H_Entladung − Abgabe_an_Dritte   (§9.2)
Autarkie (%)        = Eigenverbrauch / Gesamtverbrauch * 100              (wenn GV > 0; greift keine Kappung)
                    = max(0, (Gesamtverbrauch − Netzbezug) / Gesamtverbrauch * 100)   (wo die Kappung greift)

mit Netzlade-Zähler (Regel 2 — Netzstrom aus dem Speicher ist kein Eigenverbrauch):
PV_in_Speicher      = max(0, Batterie_Ladung − Netzladung)
Direktverbrauch     = max(0, Erzeugung_gesamt − Einspeisung − PV_in_Speicher)
Netzstrom_über_den_Speicher = min(Batterie_Entladung, Netzstrom_vom_Vortag + Netzladung × η)   (Netzstrom zuerst)
Eigenverbrauch      = Direktverbrauch + (Batterie_Entladung − Netzstrom_über_den_Speicher) + V2H_Entladung − Abgabe_an_Dritte
Netzbezug_direkt    = Netzbezug − Netzladung
                      Eigenverbrauch + Netzbezug_direkt + Netzstrom_über_den_Speicher = Gesamtverbrauch
Autarkie (%)        = Eigenverbrauch / Gesamtverbrauch * 100

Restverbrauch       = Gesamtverbrauch − Wärmepumpe − Wallbox/E-Auto − sonstige erfasste Verbraucher   (Stunde/Live; je Monat nur als Kategorie, s. u.)
EV-Quote (%)        = Eigenverbrauch / Erzeugung_gesamt * 100   (wenn Erzeugung > 0)
Spez. Ertrag        = PV_Erzeugung / Leistung_kWp              (kWh/kWp, NUR PV; zwei Varianten, s. u.)

Einspeise-Erlös (EUR)    = (Einspeisung - Einspeisung_neg_Preis) * Einspeisevergütung / 100
Netzbezug-Kosten (EUR)   = (Netzbezug − N_WP − N_WB) * Netzbezug_Preis / 100
                           + N_WP * WP_Tarif / 100 + N_WB * Wallbox_Tarif / 100 + Grundpreis   (N-770/N-771, s. Kasten)
                           gemeinsamer Zähler WP + Wallbox (F12): (Netzbezug − N_g) * Netzbezug_Preis / 100
                           + N_g * W_g / 100 + Grundpreis (W_g einmal)   (s. Kasten „Gemeinsamer Zähler")
Arbeitspreis-Kosten (EUR)= dieselbe Summe ohne Grundpreis                (reiner Ausweis)
EV-Ersparnis (EUR)       = (PV_Eigenverbrauch − P_WP) * EV_Preis / 100 + P_WP * WP_Tarif / 100
                                                                          (s. Hinweis; EV_Preis = EV-gewichteter Ø der Stundenpreise, sonst Netzbezug_Preis)
Netto-Ertrag (EUR)       = Einspeise-Erlös + EV-Ersparnis + BKW-Rest-Ersparnis + Erlös_eigener_Satz
                           + Sonstige_Netto − Dienstliche_Ladekosten − USt-Anteil_Eigenverbrauch
                                                                          (Stufe 1 der Ergebnis-Leiter, §3.2)
CO2-Einsparung (kg)      = Eigenverbrauch_ohne_Wandlungsverluste * 0.38   (berechne_co2_bilanz, nur PV-Anteil; N-647 — s. Kasten)
```

> **Eine Eigenverbrauchs-Formel auf jeder Zeitebene (N-635).** Die Formel oben gilt für Monat, Jahr, Live **und den Tag**:
> Cockpit → Tag (Kachel, Bilanz-Zeile, Tageswerte-Tabelle), die Tagessumme im Verlauf von Cockpit → Monat, der Monat aus
> Tageswerten (ohne Abschluss) und die Tagesprognose rechnen sie über dieselbe Layer-Funktion `berechne_verbrauchs_kennzahlen`
> (Tag: `core/berechnungen/tagesbilanz.py`) — die Formel des HA-Energie-Dashboards (`used_solar` + `used_battery`). Mit dem
> Tages-Eigenverbrauch rechnen EV-Quote, CO₂ (PV) und Eigenverbrauchs-Ersparnis des Tages (die Tagesfinanz bekommt Ladung und
> Entladung mit); der Tag zieht die Abgabe an Dritte als gemessene Tagesmenge ab. **V2H am Tag** (#110, Konzept
> `archive/KONZEPT-110-RESTPUNKTE.md` §2): die V2H-Rückspeisung ist eine Tagesgröße aus dem Zählerpfad (Snapshot/MQTT und
> HA-Langzeitstatistik über die Beitragsschicht, Tagesschlüssel `komponenten_kwh["v2h_<id>"]`); Stunden tragen sie nicht, einen
> Kanal hat sie nicht. Sie geht als eigener Summand in Eigenverbrauch und Gesamtverbrauch (`tagesbilanz.mit_v2h_entladung` →
> `gesamtverbrauch_ha_formel_kwh`, `berechne_verbrauchs_kennzahlen(v2h_entladung_kwh=…)`), an einem Kanal-Tag nach dem Mischen —
> genau einmal. Der laufende Monat aus Tagen trägt V2H nicht (bis zum Abschluss 0, §2.6). Der Verlauf in Cockpit → Monat stapelt die
> Erzeugung als **Direktverbrauch + Speicherladung + Einspeisung** (wie die Verwendung im PV-Hub).
>
> **Netzstrom über den Speicher (Teil 2u, Regel Gernot 26.11.2026: «Netzstrom aus dem Speicher ist für mich kein Beitrag zu
> Autarkie»).** Eine Formel, ein Ort: `core/berechnungen/verbrauch.py::berechne_verbrauchs_kennzahlen` mit
> `speicher_netzladung_kwh`; die Teilung der Entladung ist `speicher_wirtschaftlichkeit.teile_entladung_nach_herkunft` — dieselbe
> Regel wie die Speicher-Ersparnis (Netzstrom zuerst, η = gepflegter Wirkungsgrad des Speichers, sonst 95 %; bei mehreren Speichern
> je Speicher, siehe unten).
> * **Mit Netzlade-Zähler** (Feld «Netzladung» am Speicher; im Monat auch eine erfasste Netzladung der Monatszeile): der Netz-Anteil
>   der Entladung ist kein Eigenverbrauch und kein Beitrag zur Autarkie; *Cockpit → Tag* weist ihn in der Energie-Bilanz als
>   «Netzstrom über den Speicher» aus (nur > 0), daneben `netzbezug_direkt`. Die Geld-Seite rechnet auf demselben Eigenverbrauch
>   (Regel 5) — der Netz-Anteil wird nur in der Speicher-Ersparnis bewertet. Gemessen am gestellten Tag (PV 2,2 · Einspeisung 0,1 ·
>   Netzbezug 14,0 · Ladung 8,5 · Netzladung 8,3 · Entladung 4,9): Eigenverbrauch 1,9 · Netzstrom über den Speicher 4,9 · Netzbezug
>   direkt 5,7 · Gesamtverbrauch 12,5 · Autarkie 15,2 % (bis dahin 4,9 · −12 %).
> * **Über Mitternacht (Nachtrag N3, R3, Entscheid Master 27.11.2026):** der Netzstrom, der zu Beginn eines Tages D noch im
>   Speicher steht, ist der Rest einer Kette ``(Netzladung, Entladung)`` je Tag (`speicher_wirtschaftlichkeit.netzstrom_bestand`,
>   höchstens die nutzbare Kapazität), die mit 0 an dem Tag beginnt, **seit dem bis D so viel entladen wurde, wie der Speicher
>   nutzbar fasst** — ältere Netzladung kann dann nicht mehr im Speicher stehen (Netzstrom wird zuerst entladen); ohne gepflegte
>   Kapazität am ersten Tag mit Netzladung dieses Speichers (`services/energie_profil/netzstrom_im_speicher.py`, beim Lesen — kein
>   gespeicherter Wert). Der Beginn hängt nur an D, nicht am Fenster der Sicht: Tagesliste, Einzeltag, *Cockpit → Tag*, Live und der
>   Monat aus Tagen bekommen für denselben Tag dieselbe Zahl. **Ein Tag ohne Wert des Netzlade-Zählers zählt 0 Netzladung und lässt den
>   Bestand stehen** (seine Entladung nimmt zuerst den Netzstrom). Gemessen (Lage N2 der Nachmessung 6: 20.06. geladen, 29.06.
>   entladen): 29.06. in der Liste ab 01.06. und einzeln gelesen Eigenverbrauch 2,1 · 16,8 % · Netzstrom 4,9 (bis dahin einzeln 7,0 ·
>   56,0 %); 17.06. nach der Lücke am 16.06. 2,1 statt 7,0. Wird ein früherer Tag neu gebildet, folgen die Tage danach beim nächsten
>   Lesen von selbst. Wie weit zurück gelesen wird: zuerst 7 Tage vor dem ersten gezeigten Tag; reicht deren Entladung nicht an die
>   Kapazität jedes Speichers, verdoppelt sich der Rückblick, bis sie es tut oder der erste Tag mit Netzladung erreicht ist — ohne
>   gepflegte Kapazität gleich bis zum ersten Tag mit Netzladung, in einem Schritt. **Eine Kette je Speicher und Beginn je Aufruf
>   (Nachtrag N4):** die Kette eines Beginns wird einmal vorwärts gerechnet und für den nächsten Tag mit demselben Beginn
>   fortgesetzt (`netzstrom_bestand(…, anfang_kwh=…)`, dieselben Schritte, dieselbe Zahl); ohne Kapazität haben alle Tage denselben
>   Beginn. Eine einzige Kette ab dem frühesten Beginn aller gezeigten Tage wäre mit Kapazität nicht dieselbe Zahl (ein früherer
>   Beginn trägt einen älteren Bestand weiter; Probe über Zufallslagen `test_n4_kette_je_beginn_fortgesetzt_wie_ab_eigenem_beginn`).
> * **Monat, Jahr und Übersicht (Nachtrag N3, R2, Entscheid Master 27.11.2026):** ein Monat **ohne Abschluss** (aus Tagen:
>   *Cockpit → Monat*, `/monat`, Monats-Fakten in der Lesart «aus Tagen», der laufende Monat) nimmt den Netzstrom über den Speicher als
>   **Summe der Tages-Teilungen** (`netzstrom_im_speicher.netzstrom_der_tage`, dieselbe Kette wie die Tagesliste; im Layer
>   `berechne_verbrauchs_kennzahlen(netzstrom_ueber_speicher_kwh=…)` — die vorgegebene Teilung, `teilung_vorgegeben`), Eigenverbrauch
>   und Netzbezug als Summe der Tage; Autarkie und Quote daraus. Ein Monat **mit Abschluss** rechnet aus seinen abgeschlossenen
>   Monatssummen wie bisher (der Abschluss gilt vorrangig; eine Tagessicht, die davon abweicht, ist kein Umbau der Sicht). Jahr und
>   Übersicht sind die Summe ihrer Monate, jeder nach seiner Art (`monats_fakten.netzladung_der_fakten`: Σ der Teilungen der Monate).
>   Gemessen (Lage N9 der Nachmessung 6: 01.–20.06. PV-Zyklus, 25.06. 8,3 kWh aus dem Netz geladen, danach nichts entladen): Juni ohne
>   Abschluss Eigenverbrauch 61,0 · 16,3 % · Netzstrom 0 = Σ Tage (bis dahin 53,11 · 14,2 % · 7,89); mit Abschluss 53,11 · 14,2 % ·
>   7,89 (Monatssummen). Lage N2, Juli ohne Abschluss (30.06. 22–24 Uhr geladen, 01.07. entladen): 6,3 · Netzstrom 4,9 = Σ Tage
>   (bis dahin 11,2 · 29,9 %).
> * **Kopf-, Summen- und Übersichtszeilen (Nachtrag N3, R1):** Autarkie und Quote aus derselben Regel wie der Monat — der Zähler der
>   Autarkie je Monat ist `VerbrauchsKennzahlen.autarkie_zaehler_kwh` (der Eigenverbrauch; wo die Kappung greift und die Herkunft
>   nicht bekannt ist, Gesamt − Netzbezug, nicht unter 0), aus den Monatsantworten `verbrauch.autarkie_zaehler_kwh` (Rundungsfuge
>   0,011 bzw. 0,151 kWh); Kopf = Σ Zähler ÷ Σ Gesamtverbrauch (`autarkie_der_summen`, 0 … 100 %), Quote = Σ Eigenverbrauch ÷ Σ PV,
>   auf 100 % gekappt (`quote_der_summen`). Leser: Jahr-Kopf (`ergebnis.falte_zeitraum`), Vorjahr und Ø-Jahr (`jahr_vergleich_aus`,
>   `mittel_jahre`), PDF-Jahresbericht; Übersicht und HA-Export rechnen den Layer auf ihren Summen (seit R2 mit Σ der Teilungen der
>   Monate). Gemessen (Lage N0, ohne Zähler, Monate Juni/Juli 0,0 %): Kopf 39,7 % → **1,17 %** (der Rand-Monat Mai der Testwelt trägt
>   4,9 kWh bei 72,3 %; ohne ihn 0,0 %), EV-Quote 229 % → 100 %. Ein Tag mit Abgabe an Dritte, an dem die Kappung greift, rechnet die
>   Autarkie ebenso (`tage_werte._abgabe_und_quoten`).
> * **Ohne Netzlade-Zähler** schätzt eedc die Herkunft nicht: der Eigenverbrauch zählt die ganze Entladung (wie bisher), Gesamtverbrauch
>   und Autarkie folgen Home Assistant — die Autarkie (Gesamtverbrauch − Netzbezug) ÷ Gesamtverbrauch, **nicht unter 0** (bis dahin
>   negativ, an einem gemeldeten Tag «−13 %»). Lädt der Speicher erkennbar aus dem Netz, nennt der Daten-Checker den Befund
>   `speicher_netzladung_ohne_zaehler` (Auslöser: an ≥ 3 der letzten 60 Tage ≥ 1 kWh Ladung in Stunden, deren PV sie nicht deckte —
>   `TagesBilanz.netzladung_mindestens_kwh`; an den Kopien lab/nachbau 0 Tage im Fenster).
> * **Mehrere Speicher (Nachtrag N2, Gernot 26.11.2026): die Teilung gilt je Speicher** — Netzstrom kann nur aus dem Speicher
>   kommen, der aus dem Netz geladen wurde. Jeder Speicher mit Netzlade-Zähler teilt seine Entladung mit seiner Netzladung, seinem η,
>   seinem Bestand über Mitternacht und seiner Kapazität (`speicher_wirtschaftlichkeit.teile_je_speicher`, Eingänge
>   `SpeicherTeil`); ein Speicher ohne Zähler trägt nur PV-Strom; die Summe der Speicher geht in die Formel des Hauses. Die Werte je
>   Speicher kommen am Tag aus seinen Zählern (Netzladung und Entladung, dieselben Fenster wie die Netzladung,
>   `netzladung_tage.speicher_je_geraet_je_tag`), im Monat aus seiner Monatszeile bzw. Σ seiner Tage (`SpeicherFakten.teile`), in
>   Live aus `batterie_<id>_entladung`. Gemessen (gestellter Tag R3: Akku A mit Zähler wie oben, Akku B ohne Zähler 0,5 geladen,
>   0,4 entladen): Eigenverbrauch 1,4 → **1,8**, Netzstrom über den Speicher 5,3 → 4,9, Monat Juni 42 → 54 kWh. Trägt ein Speicher
>   mit Netzladung an einem Tag keine Entladung, teilt dieser Tag gemeinsam wie bei einem Speicher.
> * **Benannte Grenze:** ein Zähler, der am selben Tag zugeordnet wird, zählt für den heutigen Tag erst ab dem Folgetag. (Die Grenze
>   «Netzstrom, der länger als 7 Tage im Speicher stünde» und «eine Lücke setzt den Bestand auf 0» entfallen mit Nachtrag N3.)
>
> **Benannte Rest-Abweichung — Σ Tage ≠ Monat an Tagen mit Netzladung.** Ohne Netzlade-Zähler: lädt der Speicher an einem Tag mehr,
> als PV nach der Einspeisung übrig ist, klemmt der Tag den Direktverbrauch bei 0; der Monat rechnet aus den Summen und verrechnet die
> Netzladung mit dem PV-Überschuss anderer Tage. Mit Netzlade-Zähler ist der Monat ohne Abschluss die Summe der Tages-Teilungen (oben);
> nur ein Monat **mit Abschluss** teilt seine Monatssummen und kann sich darin von Σ seiner Tage unterscheiden — auch mitten im Monat
> (N9: 7,89 kWh Netzstrom im Monat, 0 in den Tagen), nicht nur um den Bestand an den Monatsrändern. Dieselbe Netzladung steht im Verlauf als Speicherladung — an solchen Tagen liegt der
> Stapel um sie über der PV. Ein Tag aus dem Altbestand (ohne Regelmarke) mit mehr Einspeisung als PV nennt den Eigenverbrauch 0 statt
> einer negativen Zahl (N-635) — dieselbe Klemme wie Tag und Monat nach R7 (Vorlage §10).

> **Gesamtverbrauch und Restverbrauch — zwei Wörter, zwei Zahlen (N-603).** Der **Gesamtverbrauch** ist alles, was das Haus
> verbraucht hat — PV + Netzbezug + Entladung (+ V2H) − Einspeisung − Ladung (− Abgabe), einmal bei 0 gekappt; ohne Netzladung und
> ohne Kappung ist das Eigenverbrauch + Netzbezug (Teil 2u: bis dahin rechneten Live und der Monat überall so — an einem Tag mit
> Netzladung über dem PV-Überschuss zählte die Netzladung doppelt, Live 19,3 statt 13,3 kWh) — Live-Kachel, Tag/Monat/Jahr-Bilanz.
> Die Stunde rechnet dieselbe Formel je Stunde (nicht unter 0). Der **Restverbrauch** ist der Teil davon, den
> kein einzeln erfasstes Gerät erklärt; er entsteht **je Stunde** im Client (`components/tag/TagWerteTabelle.tsx::berechneHausverbrauch`,
> dieselbe Differenz im Stundenverlauf) und **live** als Residual der Leistungen (`services/live_komponenten_builder.py`, Tagesverlauf
> `services/live_tagesverlauf_service.py`). **Je Monat oder Jahr gibt es ihn nicht als eigene Kennzahl** (nur als Kategorie
> „Restverbrauch" in der Monatsauswertung „Verbrauch nach Kategorie"). Diese Kategorie rechnet seit Etappe 1, Lauf 10 aus den
> Monats-Fakten des Monats (`core/berechnungen/kategorien.py::restverbrauch_kwh`, Leser `api/routes/energie_profil/monat_kategorien.py`):
> Gesamtverbrauch − Wärmepumpe − Wallbox/E-Auto − sonstige Verbraucher; fehlt einer dieser Eingänge, gibt es keinen Rest, ein negativer
> Rest steht nicht als Balken. Auch die übrigen Balken „Erzeugung & Verbrauch nach Kategorie" kommen aus den Monats-Fakten (PV-Module,
> Balkonkraftwerk, sonstige Erzeuger; Wärmepumpe, sonstige Verbraucher, „Abgabe an Dritte"; „Wallbox / E-Auto" ist die Ladung
> aller Wallboxen des Fakts (`EmobFakten.wallbox_ladung_alle_kwh`, im laufenden Monat auch aus den Tageswerten), ist weder eine
> private noch eine dienstliche Wallbox in Betrieb, die Heimladung des E-Autos; `monat_kategorien._mengen_verbrauch`). Ein Balken steht nur, wenn seine Menge aus derselben Quelle kommt wie die
> Kennzahl daneben: ein vergangener Monat ohne Abschluss hat Balken nur, wo seine Tage den Monat tragen (HA-PARITAET §5). Der Anteil
> der Erzeugung bezieht sich auf die Summe der Erzeugungs-Balken, der Anteil des Verbrauchs auf den Gesamtverbrauch
> (`kategorie_anteil_prozent`). Die Aufteilung je Gerät („komponenten") summiert weiter die Tageszeilen. Das Wort „Hausverbrauch" steht nur als Herstellerbegriff in
> Anführungszeichen (s. u.); Wächter `npm run check:begriffe` und `backend/tests/test_begriffe_anwendertexte.py`.

> **Hinweis „EV_Preis" (SOLL Flex-Tarife A-2).** Die Ersparnis bewertet **vermiedenen** Bezug, und der fällt zu anderen Zeiten an
> als der tatsächliche (Eigenverbrauch mittags, Netzbezug abends). Bei einem dynamischen Tarif wird die vermiedene Menge deshalb mit
> dem Ø der Stundenpreise **in den Stunden des vermiedenen Bezugs** bewertet (Gewicht je Stunde: max(0, PV − Einspeisung)), nicht mit
> dem bezugsgewichteten Ø. Tag: `SlotKosten.ev_mittel_cent`, Monat: `MonatsPreis.ev_cent` aus derselben Messung
> (`strompreis_aggregator`); `baue_finanz_zeile` reicht ihn an alle Sichten durch — auch an Cockpit → Monat samt Vorjahresmonat und
> Balkonkraftwerk-Zeile des T-Kontos (Antwortfeld `ev_preis_cent`, Herkunft `ev_preis_herkunft`: „ev_gemessen" oder die Herkunft des
> Bezugspreises; die Stromrechnung bleibt beim Bezugspreis). **P-1:** ein gepflegter (abgerechneter) Bezugs-Ø stellt den Bezugspreis,
> für die Ersparnis ist er nur der Rückfall — unterhalb der Abrechnung gilt die Messung. Ohne Stundenpreise (Festpreis) bleibt es beim
> Netzbezug_Preis. Der **Vorjahresmonat** löst seinen Bezugspreis über dieselbe Kaskade (`aufgeloester_monatspreis`).
>
> **Cockpit → Monat rechnet die Bilanz über den Layer.** Eigenverbrauch, Direktverbrauch, Gesamtverbrauch, Autarkie und EV-Quote des
> Monats kommen aus `berechne_verbrauchs_kennzahlen` — dieselbe Funktion wie Monats-Fakten, Übersicht, Monatsreihe, PDF und
> HA-Export —, mit der **V2H-Entladung** aus den gespeicherten Gerätewerten des Monats (im laufenden Monat ohne gespeicherten Wert 0).
> Der Vorjahres-Block wird aus der Monatsantwort des Vorjahresmonats gelesen, nicht eigens gerechnet; damit läuft der Vorjahresmonat
> durch dieselbe Quellen-Kaskade (gespeicherte Werte, Connector, Home-Assistant-Statistik — mit angebundenem HA fragt ein Aufruf die
> Statistik für zwei Monate ab). Schlägt die Berechnung des Vorjahresmonats fehl, antwortet der Monat ohne Vorjahresvergleich und nennt
> das in seinen Hinweisen.
>
> **Hinweis „Eigenverbrauch".** Der Eigenverbrauch, der zu **Geld** wird, ist derselbe wie der in der Mengen-Bilanz: die Erzeugung
> **hinter dem Zähler** — PV-Module, Balkonkraftwerk **und** ein Erzeuger unter *Sonstiges* (BHKW, Windrad, Wasserkraft). Der Zähler
> am einen Netzanschluss misst die Summe aller Erzeuger dahinter; Menge und Betrag meinen dieselbe Kilowattstunde.
>
> ⚑ **Nicht bewertet wird das GERÄT, nicht sein Strom.** Ein sonstiger Erzeuger bekommt keine eigene Ertrags-Zeile und keine
> Wirtschaftlichkeit — sein Ertrag wird am Gerät als `Investition.einsparung_prognose_jahr` („Ertrag/Jahr") gepflegt, weil eedc seinen
> Brennstoff nicht kennt. Beide Größen liegen in **derselben** Summe (`jahres_netto_ertrag` in
> `aussichten/finanz_prognose.py::jahres_alternativkosten`) — würde die Menge zusätzlich monetarisiert, stünde derselbe Nutzen zweimal darin.
>
> ⭐ **Ausnahme — die Kategorie *Abgabe an Dritte* (§9.2 Geldseite).** Dort ist der Ertrag **gemessen**: das Gerät führt je Monat ein
> Feld „Erlös (€)", und der Jahres-Ertrag der ROI-Zeile ist `Σ Monatserlöse ÷ Monate mit Wert × 12` — hochgerechnet **mit der eigenen
> Monatszahl** (F-20). **Vorrang: gemessen vor geschätzt** — liegt auch nur ein Monatswert vor, schweigt „Ertrag/Jahr" und wird nicht
> addiert (Bauform wie ADR-002/P7). Eine gepflegte **0** ist eine Aussage („unentgeltlich abgegeben") und macht die Zeile bewertet; ohne
> beides bleibt sie „nicht bewertet" — nie 0 € (N-87/N-258). **Die eine Quelle ist `core/berechnungen/investitions_jahresertrag.py`**,
> gelesen von ROI-Dashboard, Aussichten-Prognose und HA-Export.
>
> ⛔ **Die drei lesen sie mit VERSCHIEDENEN Laufzeit-Filtern, und das ist Absicht:** das ROI-Dashboard ohne Jahresfilter behält
> stillgelegte Geräte (#123 — „spätere Stilllegung darf Vergangenheit nicht löschen"), Aussichten und HA-Export filtern auf *heute
> aktiv*, weil sie Prognosen sind. Wächter: `test_abgabe_geldseite_drei_sichten.py::test_die_zwei_umfaenge_bleiben_verschieden`.
>
> ⚠ **Asymmetrie zwischen den beiden Prognosen:** im **HA-Export** steckt der gemessene Erlös bereits in der Anlagenbilanz
> (`netto_ertrag_euro`); dort zählt nur der *geschätzte* Posten zusätzlich (sonst stünde er in `jahres_ersparnis_euro` doppelt). In
> den **Aussichten** ist er in keiner anderen Prognose-Größe enthalten und wird voll addiert.

> ⚠ **Folge für die Anzeige:** bei einer Anlage mit sonstigem Erzeuger geht `Eigenverbrauch × Preis = EV-Ersparnis` **nicht** auf;
> das T-Konto beschriftet die Zeile dann als *PV-Eigenverbrauch-Ersparnis* und zeigt die Multiplikation nicht an (N-131).

> **Die CO₂-Zeile von `berechne_monatskennzahlen`** (`kennzahlen.co2_einsparung_kg` in `GET /api/monatsdaten/{id}`) rechnet über
> `berechne_co2_bilanz` auf dem Eigenverbrauch ohne Wandlungsverluste (`eigenverbrauch_ohne_verluste_kwh`; N-647, DI-2/P15) und trägt
> nur den PV-Anteil (`co2_pv_kg`), ohne Wärmepumpe und E-Mobilität; keine Sicht liest das Feld. Die CO₂-Bilanz der Anlage ist **§3.8**.

> **Die Stromrechnung mit Anteilen zum Komponenten-Tarif (N-770/N-771).** Gilt ein **eigener** Wärmepumpen- bzw. Wallbox-Tarif und
> ist an der Komponente das Feld **„Netzbezug zum WP-Tarif"** bzw. **„Netzbezug zum Wallbox-Tarif"** gemessen (N, die Menge, die der
> Versorger zu diesem Tarif abrechnet), rechnet die Stromrechnung zwei bzw. drei Arbeitspreise: der Rest des Netzbezugs zum
> Haushaltspreis, N zum Komponenten-Tarif (WP: `TarifFakten.wp_preis_cent`, Wallbox: `wallbox_preis_effektiv_cent` — derselbe Preis,
> zu dem die E-Mob-Ersparnis die Netzladung bewertet). Ohne Feld oder ohne eigenen Tarif fließt kein Anteil ein. Gemessen wird N z. B.
> in einer Zählerkaskade als *Z1-Bezug − Z2-Bezug*; ein eigener Zähler, der nicht hinter der PV hängt, ist N selbst. Mit N rechnet
> zusätzlich die EV-Ersparnis den PV-Anteil der Wärmepumpe P = S − N zum WP-Tarif (§3.5, N-767).
> **Klemme (F7):** N_WP auf `[0, min(WP-Strom, Netzbezug)]`, N_WB auf `[0, min(Ladung aller Wallboxen, Netzbezug − N_WP)]`; die
> Herleitung (`netzbezug_anteile[].geklemmt`, „gemessen … kWh, begrenzt") sagt, wenn begrenzt wurde. **Eine Bildungsstelle** (N-770
> E2): die Anteile entstehen in `services/monats_fakten/tarif.py::komponenten_anteile` (aus den Monats-Fakten
> `WpFakten.netz_eigener_tarif_kwh`, `EmobFakten.wallbox_netz_eigener_tarif_kwh`), die Formel im Layer
> (`core/berechnungen/netzbezug_kosten.py::berechne_netzbezug_kosten` mit `anteile`, Klemme `klemme_netzanteil`), und jede Sicht ruft
> `monats_fakten.stromrechnung_euro` — *Cockpit → Monat* (samt Vorjahr und Jahr, mit dem Monatstarif der Fakten), Übersicht,
> Komponenten-Zeitreihe, Auswertungen → Tabelle, `GET /monatsdaten/{id}`. Der **laufende Monat ohne Abschluss** (kein Monats-Fakt)
> nimmt N aus der Kanal-Zeile der WP-Gruppe (der Kanal des Felds zählt zu ihrem Kanal-Bedarf) und den Tarif über `tarif_des_monats`;
> die **Wallbox** (N-771) ebenso aus den Kanal-Zeilen der E-Mob-Gruppe — Ladung aller Wallboxen und N_WB über dieselbe Faltung wie der
> Fakt (`monats_fakten.wallbox_aus_zeilen`), nur wenn die Gruppe den Monat bis jetzt deckt (ein Zuordnungsmonat deckt also nicht);
> Klemme und F6 wie im Monat (`netzanteil_preise_des_monats(…, ["waermepumpe", "wallbox"])`). `GET /monatsdaten/{id}` behält seinen
> eigenen Haushaltspreis (gepflegt → Stamm, ohne die gemessene Stufe).

> **Gemeinsamer Zähler Wärmepumpe + Wallbox (F12; F12a = A, Entscheid Gernot).** Hängen Wärmepumpe **und** Wallbox hinter einem
> Unterzähler mit einem Tarif (§14a Modul 2, Wallbox am WP-Zähler), gilt die Tarif-Verwendung **„Wärmepumpe und Wallbox (gemeinsamer
> Zähler)"** (`waermepumpe_wallbox`). **Auflösung** (P8, die eine Regel `strompreise.tarife_zum_stichtag`): `waermepumpe` und
> `wallbox` zeigen auf **denselben** Datensatz; ein eigener WP- bzw. Wallbox-Tarif zum selben Stichtag hat Vorrang für seine
> Verwendung (dann ist es kein gemeinsamer Tarif mehr, der Daten-Checker sagt es). Damit tragen WP-Kosten S × W, der Wallbox-Preis,
> Heimladekosten und E-Mob-Ersparnis den gemeinsamen Tarif W_g ohne eigene Regel. Kennung `TarifFakten.komponenten_tarif_gemeinsam`
> (`tarife["waermepumpe"] is tarife["wallbox"] is not tarife["allgemein"]`); der **Grundpreis** des gemeinsamen Datensatzes zählt
> **einmal** (`grundpreis_des_monats`, Schlüssel `waermepumpe_wallbox` der Aufteilung). **Messgröße:** das Feld „Netzbezug zum
> WP-/Wallbox-Tarif (gemeinsamer Zähler)" **an der Wärmepumpe** trägt den gemeinsamen Netzbezug N_g (Zähler vor beiden Geräten minus
> Zähler danach; mehrere WPs: Σ der Felder, F3 bleibt); ein Feld an einer Wallbox zählt unter dem gemeinsamen Tarif nicht als N_g
> (sonst doppelt, Checker WARNING). **Formel** (`monats_fakten/tarif.py::_anteile_gemeinsam`): Stromrechnung = (Netzbezug − N_g) ×
> Haushalt + N_g × W_g + Grundpreise (allgemein + W_g einmal), N_g auf `[0, min(S_wp + L_wb, Netzbezug)]` (L_wb = Ladung aller
> Wallboxen). **Aufteilung nach F12a = A — wie zwei getrennte Zähler:** N_wb = die Netzladung der Wallbox-Zeilen nach der Regel der
> E-Mob-Zeile (gemessener Netzbezug zum Wallbox-Tarif an der Zeile außerhalb ihres Zuordnungsmonats, F11 — sonst evcc-Wert, sonst
> Ladung − PV nach der Tagesquote; `bau.wallbox_netzladung_der_zeilen` → `reader.get_emob_pv_netz_kwh`,
> `EmobFakten.wallbox_netzladung_kwh`) auf `[0, min(L_wb, N_g)]`; N_wp = N_g − N_wb auf `[0, S_wp]`; der PV-Anteil der WP
> P_wp = S_wp − N_wp wird in der Eigenverbrauchs-Ersparnis zum Tarif W_g bewertet (wie E2), die PV-Ladung der Wallbox wie bei
> getrennten Zählern. Folge: dieselbe Bewertung wie bei getrennten Zählern; Σ P_wp + PV_wb = S_wp + L_wb − N_g, solange nichts
> klemmt. Prognose/ROI (F4) nehmen P_wp/S_wp. (Verworfen, B: P = S_wp + L_wb − N_g als Ganzes zu W_g — dieselbe PV-Ladung hätte je
> nach Zählerbau zwei Bewertungen.) ⚑ **Benannte Grenzen:** die Netzladung der E-Mob-Zeile bleibt deren Regel (der gemeinsame Zähler
> teilt nicht je Gerät; der Checker nennt Monate, in denen N_wb > N_g geklemmt wird). **Tag:** die Stunde rechnet N_g,h × W_g,h +
> Rest × H_h (Stunden des Felds an der WP, Σ Tage = Monat in voll gedeckten Monaten); die **EV-Ersparnis des Tages teilt nicht** —
> ohne Stundenwerte der Wallbox ist N_wp des Tages unbekannt, der Monat trägt den Wert (Σ Tage ≠ Monat bei der Ersparnis, analog F9;
> Checker INFO mit den Monaten).

> **Tag und Stunde mit Netzbezug zum Komponenten-Tarif (N-770/N-771; F5, F6, F9 = A, F10).**
> Stündlich gibt es N **nur im Kanal des Felds** (`inv:<id>:netzbezug_eigener_tarif_kwh`, Spiegel der HA-Langzeitstatistik
> bzw. eigene Summe auf MQTT; `services/kanal/netzanteil_leser.py`) — die Stundentabelle trägt das Feld nicht. Setzt der
> Monat den Anteil an und decken die Kanäle aller Geräte der Verwendung den Kalendermonat voll, rechnet jede Stunde
> `(Netzbezug_h − N_h) × Slot-Preis_h + N_h × Komponenten-Preis_h` (`strompreis_aggregator.slot_kosten_aus_zeilen` mit
> `netzanteile`, Layer `berechne_netzbezug_kosten` je Stunde; der Rest wird je Stunde nicht geklemmt, damit Σ Stunden =
> Monat) und die EV-Ersparnis des Tages den PV-Anteil der WP P_d = WP-Strom_d − N_d zum WP-Tarif des Monats
> (`bewerte_eigenverbrauch`, `energie_profil/tage_netzanteil.py`). Hat der Monat geklemmt (F7), tragen die Stunden die
> Klemme im Verhältnis *angesetzt ÷ gemessen*. Damit gilt **Σ Tage = Monat** für Stromrechnung und EV-Ersparnis, auch mit
> HT/NT (Probe `test_n770_e3_tag_stunde.py`). Nichts wird geschrieben.
> **HT/NT (F6):** trägt der Haushaltstarif Zeitfenster, gewichtet sein Ø im Monat über **(Netzbezug − N)** statt über den
> ganzen Netzbezug (`gewichteter_arbeitspreis_netto_aus_zellen`, Antwortfeld `netzbezug_rest_preis_cent`; die Kopfzahl
> der Ø-Preis-Kachel bleibt der Haushaltspreis über den ganzen Netzbezug); ein Komponenten-Tarif mit Zeitfenstern über
> **N** statt über den Haus-Netzbezug (`TarifFakten.netzanteil_preise`, `NetzanteilZumTarif.zeitfenster`) — beides nur,
> wenn der Kanal den Monat deckt, sonst über den ganzen Netzbezug. Die WP-Kosten (S × W) und der Preis des PV-Anteils der WP bleiben
> der Preis des Geräteverbrauchs.
> **Zuordnungsmonat (F10):** beginnt der Kanal des Felds im Monat (er hat dort keinen Stand vor dem Monatsbeginn), ist
> der Monatswert eine Teilmenge ⇒ der Monat gilt als **nicht gemessen** (Monat und Tage ohne Anteil;
> `monats_fakten/laden.py::_zuordnungsmonate_nicht_gemessen`). ⚑ Benannte Grenze: ein **von Hand** eingetragener
> Monatswert im Zuordnungsmonat gilt nicht — der Monatsabschluss stempelt jedes gesendete Feld `manual:form`, den
> getippten Wert und den übernommenen HA-Vorschlag gleich; die Herkunft unterscheidet sie nicht. Ein nicht gemessener
> Vorschlag (Vormonat, Vorjahr, Durchschnitt, Schätzung) kommt seit 4.3.7 nicht mehr von selbst ins leere Feld, nur durch
> Auswählen (N-843, `services/vorschlag_vorgabe.py::VORGABE_IM_FELD`).
> **Benannte Grenze (F9):** ein Netzbezug zum WP-/Wallbox-Tarif, der nur als **Monatswert** vorliegt (Hand, CSV, Monate
> ohne Kanal), teilt den Tag nicht — der Monat rechnet mit ihm (E2), die Tage tragen den ganzen Netzbezug zum
> Haushaltspreis, Σ Tage ≠ Monat.
> **Prognose und ROI-Jahresformel (F4, E4):** mit dem **gemessenen** PV-Anteil der WP P/S der letzten 12 abgeschlossenen
> Monate (`monats_fakten.gemessener_wp_pv_anteil`): die Monatsprognose bewertet Anteil × prognostizierten WP-Strom zum
> heutigen WP-Tarif (`finanz_prognose._ev_ersparnis_prognose`, Antwortfeld `ev_wp_pv_anteil_gemessen_prozent`), die
> ROI-Jahresformel der PV den Jahreswert P_jahr (`roi_pv._ev_ersparnis_jahr`, Detail `ev_wp_pv_anteil_gemessen_prozent`).
> Ohne Messung rechnen beide ohne diesen Anteil. Nicht betroffen: die BKW-Pauschale (`roi.py::_bkw_pauschal_beitrag` — eine angenommene
> Eigenverbrauchsquote des Balkonkraftwerks, kein WP-Anteil) und die E-Auto-Prognose (Netzladung zum heutigen
> allgemeinen Tarif).

> **Zwei Kostenzahlen, eine Rechnung — `netzbezug_kosten_euro` vs. `netzbezug_arbeitspreis_kosten_euro`:** verrechnet wird immer die
> **Gesamtsumme inkl. Grundpreis** — das, was auf der Rechnung steht, an T-Konto, Netto-Ertrag und den Finanz-Sichten. Daneben steht
> der reine **Arbeitspreis-Anteil** als *Ausweis*, kein zweiter Kostenposten — überall dort, wo eine Sicht kWh und € so
> nebeneinanderstellt, dass ein Leser sie dividiert: dann muss der Ø-Preis herauskommen (Ø-Preis-Kachel in Cockpit → Monat, Forum
> simon42 #89667). **Faustregel:** neben einem **Preis** steht der Arbeitspreis-Anteil, in einer **Kostenaufstellung** die Gesamtsumme.
>
> **Welcher Preis gilt:** der **abgerechnete** Monatsdurchschnitt (`Monatsdaten.netzbezug_durchschnittspreis_cent`), sonst der aus den
> Stundenpreisen **gemessene** verbrauchsgewichtete Ø, sonst der Tarif-Arbeitspreis (die Kaskade weiter unten in diesem Dokument). Das
> gilt für Netzbezug-Kosten, EV-Ersparnis und — ohne eigenen WP-Tarif — auch für die WP-Ersparnis, in jeder Sicht und auch für den
> laufenden Monat.
>
> **Der gemessene Ø aus Kosten-Kanälen (HA-Bauform E4e).** Mit einem Preissensor, für den Home Assistant
> eine Langzeitstatistik führt, schreibt eedc stündlich dieselben Summen wie HAs Kostensensor:
>
> ```
> Kosten_Netzbezug (€)   += max(0, Δ Netzbezug_h) × Preis_h / 100       — nur Stunden mit Preis
> Netzbezug_bewertet     += max(0, Δ Netzbezug_h)                        — nur Stunden mit Preis
> Kosten_EV_vermieden (€)+= max(0, Δ PV_h − Δ Einspeisung_h) × Preis_h / 100
> EV_bewertet            += max(0, Δ PV_h − Δ Einspeisung_h)
> Preis_Summe (ct)       += Preis_h                                       — nur Stunden mit Preis
> Preis_Stunden (h)      += 1                                             — nur Stunden mit Preis
>
> Ø gemessen (Monat)     = Δ Kosten_Netzbezug × 100 / Δ Netzbezug_bewertet
> EV-Ø (Monat)           = Δ Kosten_EV_vermieden × 100 / Δ EV_bewertet
> Ø arithmetisch (Monat) = Δ Preis_Summe / Δ Preis_Stunden;  Stunden mit Preis = Δ Preis_Stunden
> ```
>
> Einen Kanal für den Einspeise-Erlös gibt es bewusst nicht: der Erlös rechnet weiter Einspeisung × Satz des Monats
> − §51; als Kanal käme er nur mit eigenem Leser und Neuaufbau bei einer Tarifänderung.
>
> Preis_h ist das Stundenmittel des Sensors (Einheit wie die Mitschrift: €/kWh × 100), PV_h die PV der Stunde samt
> Erzeugern hinter dem Zähler nach derselben Regel wie Tag und Monat (der Anlagenzähler füllt nur Geräte ohne eigenen
> Zähler). Ein Monat kommt aus den Kanälen nur, wenn **alle** diese Summen ihn ganz decken;
> sonst rechnet er aus den Stundenzeilen — mit denselben Zahlen (Monat für Monat zwei Stände statt aller Stunden). Der Kanal beginnt
> mit dem Monat des Updates; frühere Monate rechnet die Stundentabelle. Tag (Slot-Kosten) und §51 bleiben bei den Stundenzeilen.
>
> **Zeitfenster-Tarif (HT/NT, Stufe 3 der Kaskade).** Das Gewicht ist der gemessene Netzbezug je Stunde. Aus den Kanälen kommt er je
> **(Wochentag, Uhrstunde)** zusammengefasst — Σ der auf 0 geklemmten Stunden-Zuwächse — und der Preis je Zelle aus dem Fenster
> (`zeittarif.gewichteter_arbeitspreis_aus_zellen`; ein Fenster hängt nur an Wochentag und Uhrzeit, deshalb ist Σ Preis × kWh über die
> Zellen dieselbe Zahl wie über die Stunden). Alle Monate einer Seite, in denen ein Zeitfenster-Tarif gilt, kommen in EINER Abfrage.
> Deckt ein Netzbezugs-Zähler den Monat nicht, gewichten die Stundenzeilen. **Die Eigenverbrauchs-Ersparnis** bewertet den vermiedenen
> Bezug dagegen mit dem HT/NT-Preis **seiner** Stunde (A-2, N-669): Σ(max(0, PV − Einspeisung) × Fensterpreis) ÷ Σ max(0, PV −
> Einspeisung) über die Stundenzeilen des Monats — dieselben Zeilen und dieselbe Slot-Regel wie der Tag, deshalb ist die
> Monats-Ersparnis die Summe der Tage (`strompreis_aggregator.ev_preis_zeitfenster_cent`). Ohne Stundenzeilen bleibt der Bezugs-Ø der
> Rückfall.

**§51 EEG im Einspeise-Erlös:** `Einspeisung_neg_Preis` sind die kWh, die in Stunden mit negativem Börsenpreis eingespeist wurden —
für betroffene Anlagen entfällt dafür die Vergütung (Herleitung des Volumens: Abschnitt „§51 EEG (Negativpreis-Analyse)"). Ist die
Anlage nicht §51-pflichtig oder liegt keine Strompreis-Mitschrift vor, ist der Wert `null` und es wird nichts abgezogen. Der Abzug gilt
**überall** gleich, mit **einer** Implementierung: `core/berechnungen/einspeise_erloes.py`; einen Frontend-Spiegel gibt es nicht — die
Monats-Finanzzeile kommt fertig aus `/monatsdaten/aggregiert` (N-22).

**Netzpunkt-Bilanz (Erzeugung_gesamt):** Am EINEN Netzanschluss messen die Zähler (`Einspeisung`/`Netzbezug`) die Summe **aller**
dahinter liegenden Erzeuger. Deshalb geht in die Eigenverbrauchs-/Autarkie-Ableitung die **Gesamterzeugung** ein — PV-Module +
Balkonkraftwerk + **sonstige Erzeuger** (z. B. Mini-BHKW); würde ein Erzeuger ignoriert, drückte der gemessene Einspeise-Zähler
`Direktverbrauch` zu niedrig (auf 0 geklemmt), und Autarkie/EV-Quote würden unterschätzt. SoT-Helper:
`core/berechnungen/energie.erzeugung_hinter_zaehler_kwh` (ADR-001).

**Die Größe ist ein eigenes Response-Feld, kein Rechenschritt je Sicht.** `/monatsdaten/aggregiert` liefert sie als
`erzeugung_hinter_zaehler_kwh` mit — keine Sicht summiert die Einzelteile selbst. Die Felder derselben Antwort:

| Feld | Bedeutung |
|---|---|
| `pv_module_kwh` | nur die PV-Module |
| `bkw_kwh` | nur Balkonkraftwerk(e) |
| `sonstige_erzeugung_kwh` | „Sonstiges" mit Kategorie *Erzeuger* (z. B. Mini-BHKW) |
| `pv_erzeugung_kwh` | `pv_module_kwh + bkw_kwh` — **nicht** die gleichnamige DB-Spalte (s. [Schicht 1](#schicht-1-rohdaten-eingabe)) |
| **`erzeugung_hinter_zaehler_kwh`** | Σ **aller** drei Erzeuger-Felder = der Nenner der EV-Quote |

> ### Ein Balkonkraftwerk mit zugeordneten PV-Modulen (ADR-002/**P11**)
>
> Ein Balkonkraftwerk trägt **eine** Ausrichtung und **eine** Neigung. Wer seine Module über Eck
> hängen hat (Balkon und Terrasse, Ost und West), legt sie deshalb als **PV-Module** an und ordnet
> sie unter *Gehört zu* dem Balkonkraftwerk zu — jedes Modul trägt dann seine eigene Ausrichtung,
> und die Prognose rechnet sie getrennt.
>
> **Damit tritt das Balkonkraftwerk drei Größen an seine Module ab**, und zwar immer gemeinsam:
> die **Nennleistung** (die Anzeige am Gerät zeigt die Σ seiner Module), die **Ausrichtung/Neigung**
> und die **Erzeugung**. Für die Erzeugung gilt dieselbe Leserichtung wie beim Anlagen-Aggregat
> (**P7**), nur eine Ebene tiefer — **die Präzedenz hat damit drei Stufen**:
>
> 1. der **gemessene Wert des Moduls** gewinnt,
> 2. der **Monatswert des Balkonkraftwerks** füllt die Lücken *seiner* Module (nach kWp verteilt),
> 3. das **Anlagen-Aggregat** `Monatsdaten.pv_erzeugung_kwh` füllt, was danach noch offen ist —
>    gemindert um die eigenen Werte der Balkonkraftwerke, die in diesem Monat **selbst** tragen
>    (ein abtretendes BKW steckt schon in Stufe 2); ein selbst tragendes BKW **ohne** eigenen Wert
>    teilt sich den Rest nach kWp mit den Modul-Lücken (N-621).
>
> Der Monatswert am Balkonkraftwerk bleibt also voll erfassbar und zuordenbar — bei einem Set ist
> der Wechselrichter oft der einzige Zähler, und die Module darunter haben gar keinen eigenen. Er
> zählt dann aber **nicht mehr zusätzlich** in `bkw_kwh`: `pv_erzeugung_kwh` wäre sonst doppelt, mit
> Folgen für Autarkie, EV-Quote, CO₂, Finanzen, Community-Datensatz und HA-Sensoren.
>
> ⚠ **Nicht abgetreten wird die AC-Grenze.** Die *Wechselrichter-Leistung (W)* gehört dem Gerät und
> gilt weiter für die **Summe** seiner Module — sie ergibt sich gerade nicht aus ihnen. Das sind zwei
> unabhängige Grenzen: 800 VA am Wechselrichter-Ausgang und (regulatorisch) 2.000 Wp an den Modulen;
> nur die zweite wächst mit den Kindern. Für die Kappung wechselt das Balkonkraftwerk deshalb die
> Rolle vom Erzeuger zum **Träger** — genau die Rolle, die ein Wechselrichter für seine Strings hat.
>
> **Ein Balkonkraftwerk ohne zugeordnete Module rechnet unverändert.**
> SoT: `core/berechnungen/erzeuger_traeger.py`. Melder: Discussion #366, Forum T89667 #172.
>
> #### Dieselbe Abtretung gilt für die Wirtschaftlichkeit (ab v4.0.19, F-33/#381)
>
> Die ROI-Sicht fasst einen **Wechselrichter mit seinen Modulen und seinem DC-Speicher** zu **einer** Systemzeile zusammen: die drei
> Positionen teilen sich eine Energiemenge, ihre Ersparnisse sind deshalb **nicht addierbar**. **Trägergerät** ist die Rolle, nicht der
> Typ: ein Balkonkraftwerk mit Kindern ist Systemkopf wie ein Wechselrichter und tritt seine Ersparnis genauso an die Module ab, wie es
> oben seine Erzeugung abtritt — hat es **keine** Modul-Kinder (nur einen Speicher), trägt es sie selbst und steuert sie der
> Systemzeile bei. Die Zeile trägt Name und Typ ihres Kopfes (kein „PV-System" mit fremdem Namen), und ein zugeordnetes Modul-Kind
> trägt keine Aufforderung „(ohne WR) — bitte zuordnen".
>
> ⚠ **Die pauschale BKW-Schätzung bleibt eine Schätzung** (0,9 kWh/Wp, 80 % Eigenverbrauch / 20 % Einspeisung — Pauschale und Anzeige lesen
> das Paar `BKW_EIGENVERBRAUCH_ANTEIL_SCHAETZUNG`/`BKW_EINSPEISE_ANTEIL_SCHAETZUNG` aus `core/berechnungen/bkw_finanz.py`) und greift nur für ein Balkonkraftwerk
> ohne Modul-Kinder — dort, wo keine gemessenen Modulwerte existieren (#381). Ist gar keine Leistung gepflegt (weder `leistung_kwp`
> noch `parameter.kwp`/`leistung_kwp` noch `leistung_wp × anzahl`, `get_bkw_kwp` = 0), rechnet die Pauschale mit **800 Wp**, und die
> Zeile nennt diese Leistung im Hinweis („Balkonkraftwerk 800 Wp") — eine Annahme, keine Messung (N-273;
> `roi.py::_bkw_pauschal_beitrag`, Anzeige `roi_standalone.py::_bkw_bewertung`).
>
> **«Entgangener Erlös» im Balkonkraftwerk-Hub — Annahme 8 ct/kWh.** Ein Balkonkraftwerk ohne Anmeldung als EEG-Anlage bekommt für
> seine Einspeisung nichts; die Kachel «Entgangener Erlös» und der Hinweis unter der Wirtschaftlichkeit zeigen rechnerisch, was sie
> zum Satz einer kleinen Anlage wert wäre: `Einspeisung × 8 ct/kWh` (`BKW_UNVERGUETET_ANNAHME_CENT` in `core/berechnungen/bkw_finanz.py`,
> gerechnet über `einspeise_erloes_euro` in `dashboard_balkonkraftwerk.py`, Felder `entgangener_erloes_euro` und
> `entgangener_erloes_annahme_cent`; bis Päckchen Z2 rechnete der Client). Kein Posten der Wirtschaftlichkeit, nur ein Hinweis.
> Grenze: der Satz ist fest — er folgt weder dem gepflegten Tarif noch dem Jahr der Inbetriebnahme.

**Auch die PDF-Berichte rechnen so:** alle Bilanz-Pfade (Cockpit, Monatsbericht, Live, PDF-Jahresbericht, HA-Sensoren) nehmen für
Eigenverbrauch, Autarkie und EV-Quote dieselbe Gesamterzeugung hinter dem Zähler.

**Spezifischer Ertrag — zwei Größen, ein Formelname.** Die Roh-Division oben ist nur eine davon:

| Größe | Rechenweg | Wo |
|---|---|---|
| **Annualisiert** | saisonal gewichtet (PVGIS-Monatsverteilung) und mit der im jeweiligen Monat **tatsächlich installierten** Leistung — vergleichbar über verschieden lange Zeiträume | Cockpit, HA-Export, Community-Vergleich (SoT `core/berechnungen/spez_ertrag.py`; die Community teilt seit N-877 je Monat durch die Leistung, die eedc mit dem Monat sendet, §3.11) |
| **Zeitraum** | Erzeugung des Berichtszeitraums ÷ Anlagen-Nennleistung, ohne Normierung — summiert sich über mehrere Jahre auf | PDF-Jahresbericht (beschriftet **„Spez. Ertrag (Zeitraum)"**), Monatsbericht |

Beide Zahlen sind richtig, sie beantworten verschiedene Fragen; eine Angleichung steht aus, weil dieselbe Kennzahl im
Community-Vergleich steht. Welche Monate der annualisierte Wert zählt, entscheidet für Cockpit-Kachel und HA-Sensor **eine** Funktion
(`services/monats_fakten/ableitungen.py::pv_erzeugungs_monate`): ein Monat mit Modul-Eintrag, mit eigenem Balkonkraftwerk-Wert > 0
oder mit dem Anteil eines Balkonkraftwerks am gespeicherten Anlagenwert.

**Achsen-Trennung (bewusst):** PV-**eigene** Kennzahlen (spez. Ertrag, Performance-Ratio, SOLL/IST, kWp) nutzen **nur**
`PV_Erzeugung`, nicht `Erzeugung_gesamt` — ein sonstiger Erzeuger ist energetisch Erzeuger, aber kein PV-Modul. Ebenso bleibt **die
Geräte-Wirtschaftlichkeit quellenspezifisch**: ein Erzeuger unter *Sonstiges* bekommt keine eigene Wirtschaftlichkeit, weil eedc für
die ganze Kategorie (BHKW, Windrad, Wasserkraft) den Vergleichswert nicht kennt — er steht als „nicht bewertet" da, der Ertrag wird
am Gerät gepflegt. ⚑ **Sein Strom ist davon unberührt** — er zählt in Menge *und* Geldwert der Anlage voll mit (§3.2), und **CO₂ folgt
der Geldregel** (DI-2, P15: CO₂ auf den Eigenverbrauch): der selbst verbrauchte Strom eines sonstigen Erzeugers gilt wie PV-Strom als
vermiedener Netzstrom (0,38 kg/kWh); die Emission des Erzeugers selbst (etwa das Gas eines BHKW) zieht eedc **nicht** ab, und am
Hauszähler lässt sich der Eigenverbrauch nicht in PV- und BHKW-Anteil trennen — die CO₂-Gutschrift ist „vermiedener Netzstrom", keine
Klimabilanz des BHKW (§3.8). **Insel-Anlagen** (kein Netzanschluss) fallen nicht unter diese Bilanz — ein Anlagen-Merkmal (eigenes
KZ, geplant).

**Messpunkt der Sensoren (DC vs. AC):** die Bilanz rechnet mit den Werten, die die Geräte liefern, und kann nicht wissen, **wo**
gemessen wurde. Viele Hybrid-Wechselrichter (z. B. E3DC) melden PV-Erzeugung und Speicher-Ladung/-Entladung **DC-seitig**, Einspeisung
und Netzbezug **AC-seitig** (Zähler); dann stecken die Wandlungsverluste der PV- und Speicherstrecke im bilanzierten `Gesamtverbrauch`,
typisch **3–5 % der Erzeugung** über dem „Hausverbrauch" des Herstellerportals, das seine Verluste herausrechnet. eedc beantwortet „was
musste die Anlage liefern" (**inklusive** Verluste — die Basis für Autarkie und EV-Quote), das Portal „was zogen die Verbraucher".
**Für Ersparnis, USt und CO₂ gilt das Gegenteil (N-588):** kennt eedc die Wechselrichterverluste (String-Zähler und Anlagenzähler,
Messpunkt-Vertrag in §1), bewertet es den Eigenverbrauch **ohne** sie. Die DC-gemessene Speicherstrecke bleibt davon unberührt: mit
einem DC-gekoppelten Speicher zieht eedc nichts ab.

*Diagnose-Rezept* für einen abgeschlossenen Tag (Issues #200/#340):

```
Residuum = PV + Netzbezug + Entladung − Einspeisung − Ladung − Hausverbrauch(Portal)
```

Liegt das Residuum bei wenigen Prozent der Erzeugung, ist es der Verlustanteil und kein Rechenfehler (darin Batterie-Rundlauf (DC)
und DC→AC-Wandlung); da die Verluste mit dem Durchsatz skalieren, liegt ein ertragsstarker Tag über dem Monatsschnitt.

**Bewusst kein Hausverbrauchs-Sensor:** eedc bietet **kein** Mapping eines fremden Hausverbrauchs-Sensors an. „Hausverbrauch" ist je
Hersteller anders definiert (Verluste drin oder herausgerechnet, Wallbox enthalten oder nicht) — zwei Definitionen derselben Kennzahl
ließen Cockpit, Berichte und Community-Vergleich auseinanderlaufen. Die Bilanz aus Zähler- und Komponentenwerten bleibt die eine
Wahrheit; die Differenz wird erklärt, nicht durch eine zweite Datenquelle ersetzt.

**Wichtig:** `Netto_Ertrag` enthält NICHT den Abzug der Netzbezugskosten, da diese auch ohne PV angefallen wären.

### 3.2 Finanzen (Cockpit)

#### Die Ergebnis-Leiter — Monat, Jahr und Gesamt aus einer Rechnung (seit 03.10.2026)

**SoT:** `core/berechnungen/ergebnis.py` (`berechne_ergebnis`, `soll_erfuellung`, `falte_zeitraum`), der USt-Satz aus
`services/ust_satz.py`. Netto-Ertrag, Monats-/Jahresergebnis und SOLL-Erfüllung entstehen in jeder Sicht aus dieser
einen Rechnung (N-601).

```
Stufe 1  Netto-Ertrag (PV)           = Einspeise-Erlös + EV-Ersparnis + BKW-Rest-Ersparnis + Erlös eigener Satz
                                       + Sonstige Positionen (netto) − Dienstliche Ladekosten
                                       − USt-Anteil auf den Eigenverbrauch
Stufe 2  (Zwischenstand)             = Netto-Ertrag + WP-Ersparnis + E-Mob-Ersparnis − Stromrechnung (inkl. Grundgebühr)
Stufe 3  Monats-/Jahresergebnis      = Stufe 2 − Betriebskosten (anteilig, nur im Monat aktive Komponenten)
```

* **Mit gemessenem Netzbezug zum Komponenten-Tarif (N-770/N-771)** trägt die Stromrechnung zwei bzw. drei
  Arbeitspreise (§3.1, Kasten) und die EV-Ersparnis bewertet den PV-Anteil der Wärmepumpe zum WP-Tarif (§3.5, N-767).
  Die Posten der Leiter bleiben dieselben; Monats- und Jahresergebnis bewegen sich um `(N_WP − P_WP) × (Haushalt −
  WP-Tarif) + N_WB × (Haushalt − Wallbox-Tarif)`. Die Antwort nennt die Anteile (`netzbezug_anteile`,
  `ev_ersparnis_wp_tarif_kwh`/`_cent`, im Jahr Σ je Verwendung), der Tooltip der Ø-Preis-Kachel und des Netto-Ertrags
  ebenso.

* **Ein Name je Stufe.** Stufe 1 ist der „Netto-Ertrag" überall — Cockpit → Monat/Jahr, Komponenten → PV-Anlage,
  PDF-Jahresbericht, HA-Sensor `netto_ertrag_euro`. Stufe 2 hat im UI keinen eigenen Namen; sie steht nur als
  Zwischenstand in der Herleitung (Antwortfeld `ergebnis_vor_betriebskosten_euro`). Stufe 3 ist das
  **Monatsergebnis** bzw. **Jahresergebnis** (Feld `ergebnis_euro`).
* **Herleitung aus derselben Rechnung (A6).** Die Antwort trägt je Stufe Formel und eingesetzte Werte
  (`ergebnis_herleitung`); der Tooltip nennt jeden Summanden einzeln — WP-, E-Mob-, BKW-, Erzeuger-, Sonstige-,
  Dienstwagen- und USt-Posten nur, wenn sie etwas beitragen.
* **Dienstliche Ladekosten sind ein eigener Posten (N-633).** Die Monats-Fakten bilden ihn
  (`EmobFakten.dienstliche_ladekosten_euro`, Formel §3.10); Cockpit → Monat und → Jahr, Auswertungen → Tabelle und
  → Finanzen, Monats- und Jahresbericht führen ihn als Zeile bzw. Summanden „Dienstliche Ladekosten" (T-Konto SOLL,
  Komponenten-Finanztabelle als Aufwand, nur wenn ≠ 0). Übersicht, HA-Sensor und Aussichten lesen denselben Wert aus
  den Monats-Fakten und falten ihn in ihre Sonstigen Positionen (der Netto-Ertrag ist in beiden Formen derselbe). Er steht **nicht** in den Sonstigen
  Ausgaben des Monats — die sind Eingang des Kapitaleinsatzes (F-19), der Posten ist laufender Aufwand.
* **Fehlende Eingänge — eine Regel für Monat, Vorjahr und Jahr.** Eine Stufe gibt es nicht (`—`), wenn einer ihrer
  Pflichtposten fehlt: Stufe 1 braucht Einspeise-Erlös und EV-Ersparnis, Stufe 2 zusätzlich die Stromrechnung.
  Optionale Posten gehen als 0 ein und werden in `fehlende_posten` genannt, wenn die Komponente existiert, aber keinen
  Wert hat. Der **Vorjahresmonat** folgt derselben Regel; ein Vorjahresmonat mit 0 kWh Netzbezug trägt dabei die
  Grundgebühr als Stromrechnung, wie der laufende Monat auch.
* **Betriebskosten des Monats** zählen nur Komponenten, die im Monat aktiv waren (Anschaffungs- und
  Stilllegungsdatum) — dieselbe Filtermenge wie die T-Konto-Zeilen, gerechnet mit der Laufzeit-Regel
  (`core/berechnungen/betriebskosten.py`, s. Cockpit-Übersicht unten) und **ungerundet** ausgeliefert: so ist die Summe
  der Monate eines Jahres der Jahresbetrag (N-699).
* **USt-Anteil eines Monats** = Eigenverbrauch des Monats × USt je kWh **des Jahres** (§3.7). Σ der Monatsanteile
  eines Jahres = der Jahreswert der Übersicht. Im laufenden Jahr wandert der Satz mit jedem Abschluss um Cent-Beträge
  (eine Jahressteuer); die Herleitung nennt Satz und Grundlage. Hat das Jahr noch keinen Abschluss, gilt der Satz des
  Vorjahres; gibt es auch den nicht, wird kein USt-Anteil gerechnet, und die Herleitung sagt es.
* **SOLL-Erfüllung** (`soll_erfuellung_prozent`, `soll_erfuellung_monat_prozent`, `soll_fenster_text`) kommt ebenfalls
  fertig aus der Antwort — Cockpit und PDF-Monatsbericht rechnen sie nicht selbst.
* **Der Layer rundet nicht**; gerundet wird am Antwortrand (Cockpit → Monat je Posten auf Cent — außer den
  Betriebskosten, die erst die Darstellung rundet).

**Das Jahr (Cockpit → Jahr, Auswertungen → Finanzen im Jahr-Modus)** rechnet das Backend:
`GET /api/cockpit/jahr/{anlage_id}?jahr=` lädt die Monatsantworten des Jahres (jeder Monat zwischen Inbetriebnahme und
heute, der gemessene Mengen trägt — auch ohne Monatsabschluss) und faltet sie (`falte_zeitraum`):

* **Summen** (kWh, €) über alle Monate; **Quoten paarweise** — Autarkie, EV-Quote, Speicher-Auslastung, der
  Netzlade-Ø-Preis und der Solar-Anteil der Speicher-Ladung (Σ Ladung und Σ Netzladung, `speicher_solaranteil_ladung_kwh`/
  `…_netzladung_kwh`/`…_fenster`; Etappe 1, Lauf 11) entstehen aus Summen über genau die Monate, die **beide** Größen tragen. Ein Monat mit
  Eigenverbrauch, aber ohne Gesamtverbrauch, fällt aus Zähler und Nenner (#421). Zähler,
  Nenner und Fenster („aus 8 von 9 Monaten") stehen in der Antwort und im Tooltip.
* **Ergebnisgrößen über die Leiter** auf den Jahressummen ihrer Posten, mit derselben None-Regel: fehlt einem Monat die
  Stromrechnung, gibt es kein Jahresergebnis (`fehlende_posten` nennt den Monat). Der Netto-Ertrag hängt nicht an der
  Stromrechnung.
* **Vorjahr / Ø-Jahr** aus der Monatsreihe, beschnitten auf die gemeinsamen Monate (N-37); die Ø-Autarkie ist die Quote
  der gemittelten Mengen, nicht das Mittel der Prozente.
* Kopfzahl = das Jahr bis heute (inkl. laufendem Monat); Vergleich, Vorjahr, Ø-Jahr nur über abgeschlossene Monate.

Die übrigen Faltungsregeln, die eine eigene Formel tragen (M = Monate des Zeitraums):

```
η Speicher (Jahr)        = speicher_wirkungsgrad(Σ_M Ladung, Σ_M Entladung)      Quelle „fenster_lang"
                           (eine Quote der Jahressummen — kein Mittel der Monats-η)
Netzbezug-Preis (Ø)      = Σ(Preis_m × Netzbezug_m) ÷ Σ Netzbezug_m               Preis_m = Kaskaden-Preis des
                           über die Monate mit Preis UND Menge; Σ Menge = 0        Monats (N-680)
                           ⇒ ungewichtetes Mittel der Monatspreise
Einspeise-Preis (Ø)      = Σ(Preis_m × Einspeisung_m) ÷ Σ Einspeisung_m          dieselbe Regel
…_durchschnittspreis     = der gewichtete Ø oben, nur wenn ein Monat ihn trägt, sonst None
Grundlast-Anteil         = Σ Grundlast_kWh ÷ Σ Gesamtverbrauch_m × 100           Nenner NUR über Monate mit
                                                                                  Grundlast; Nenner 0 ⇒ None
Grundlast (kW)           = Mittel der Monate
WP nicht aufgeteilt      = Übersicht des Jahres (P12), sonst
                           max(0, Σ WP-Strom − Σ Modus Heizen − Σ Kühlen − Σ Warmwasser)
Quote paarweise          = Σ Zähler ÷ Σ Nenner × 100, Nenner 0 ⇒ None
```

Die WP-Kennzahlen (JAZ, Gründe, Geräte, Kälte) kommen aus der Übersicht des Jahres, ohne sie bleiben nur die Mengen.
Investitions-Finanzzeilen werden je Investition summiert (Identität vom ersten Vorkommen, die Monats-Formeln entfallen;
zwei fehlende Erlöse bleiben fehlend), sonstige Geräte je Kategorie und Bezeichnung (0 ⇒ kein Wert). **Code-Ort:**
`falte_zeitraum` setzt die Antwort aus den Teilstücken seiner Phasen zusammen (RF-52) — `_falte_kopf_und_bilanz` (Mengen,
Autarkie/EV-Quote/Wandlungsverluste paarweise) · `_falte_speicher` (η, Auslastung, Netzlade-Preis) · `_falte_wp` ·
`_falte_emob_bkw_sonstiges` · `_falte_leiter_und_soll` (Leiter, SOLL) · `_falte_preise` (gewichtete Preise, Grundgebühr) ·
`_falte_grundlast_und_details`; gerundet wird erst am Rand der Jahresroute (`services/jahres_aggregat.py::runde_rand`).


**Endpoint:** `GET /api/cockpit/uebersicht/{anlage_id}` in `api/routes/cockpit/uebersicht.py`

Die Cockpit-Übersicht aggregiert alle Monatsdaten für ein Jahr (oder alle Jahre) und berechnet:

#### Finanzielle Kennzahlen

```
Einspeise-Erlös     = Σ(Einspeisung) * Einspeisevergütung / 100
EV-Ersparnis        = Σ(PV_Eigenverbrauch * EV_Preis) / 100         (s. Hinweis; je Monat der EV-gewichtete Ø, sonst Netzbezug_Preis)
BKW-Ersparnis       = Σ(BKW_Rest_Eigenverbrauch * EV_Preis) / 100   (P9: nur BKW-Monate ohne erfasste Erzeugung; Preis wie EV-Ersparnis, A-2)
Sonstige-Netto      = Σ(sonstige_ertraege) - Σ(sonstige_ausgaben)
Netto-Ertrag        = Stufe 1 der Ergebnis-Leiter (berechne_ergebnis):
                      Einspeise-Erlös + EV-Ersparnis + BKW-Ersparnis + Erlös_eigener_Satz + Sonstige-Netto
                      [- USt_Eigenverbrauch]

Betriebskosten_Zeitraum = Σ_Komponente Betriebskosten_Jahr × aktive_Monate_im_Zeitraum / 12

Kumulative Ersparnis = Netto-Ertrag + WP-Ersparnis + E-Mob-Ersparnis
                       - Betriebskosten_Zeitraum
                       (BKW-Ersparnis und Sonstige-Netto stecken im Netto-Ertrag und zählen nicht ein zweites Mal; #326, P9)

Rendite (%)         = Kumulative_Ersparnis / Investition_gesamt * 100   (Antwortfeld jahres_rendite_prozent)
                      Investition_gesamt = relevante Kosten (Mehrkosten, N-137; s. „Investitionskosten" unten)
                      Investition_gesamt im Einzeljahr: nur Investitionen mit Anschaffung ≤ 31.12. (N-720)
```

**Netto-Bilanz der Werte-Tabelle** (Kennwert `netto_bilanz`; *Auswertungen → Tabelle* und *Cockpit → Tag*) = Netto-Ertrag −
Netzbezugskosten. Sie ist eine eigene Größe der Tabelle, **keine** Stufe der Ergebnis-Leiter: ohne WP- und E-Mob-Ersparnis und ohne
Betriebskosten (benannte Ausnahme im Wächter `test_ergebnis_leiter_nur_im_layer.py`). **Monat**
(`api/routes/monatsdaten_aggregiert.py::_zeile_bilanz_und_geld`, Feld `netto_bilanz_euro`): Netto-Ertrag = Stufe 1 der Leiter mit
Sonstigen Positionen (A1), Dienstlichen Ladekosten (N-633) und USt-Anteil (N-588); Netzbezugskosten = die Stromrechnung des Monats
samt Grundgebühr und Komponenten-Tarifen (`monats_fakten.stromrechnung_euro`, N-770); auf Cent gerundet. Sind Einspeisung oder
Netzbezug des Monats nicht erfasst, bleibt das Feld leer wie die Geldfelder der Zeile, die aus Einspeisung oder Netzbezug folgen
(`monatsdaten.py::_NETZ_ABHAENGIGE_FELDER`; Erlös eigener Satz, Dienstliche Ladekosten und USt bleiben stehen — N-736, §1 «Einspeisung
und Netzbezug des Monats»). **Tag** (`services/energie_profil/tage_werte.py::_geld_spalten`, Feld `netto_bilanz`): Netto-Ertrag ohne USt-Anteil und ohne
Dienstliche Ladekosten, Netzbezugskosten = Σ der Slot-Kosten des Tages (`strompreis_aggregator.slot_kosten_aus_zeilen` über
`tage_werte.py::_slot_kosten_der_bestandstage`/`_slot_kosten_der_kanal_tage`, ohne Grundgebühr) — Σ Tage ≠ Monat. Fehlt eine Seite (Netzbezug nicht erfasst, keine Stundenzeilen, kein Eigenverbrauch), ist der Wert
leer statt 0 (T89667 #162); gerundet wird erst in der Anzeige. Ohne erfasste Einspeisung hat auch der Einspeiseerlös des
Tages keinen Wert (Feld `einspeise_erloes`, «—» statt 0,00 €; HP-1/A1), Netto-Ertrag und Netto-Bilanz folgen. Die Spalte summiert über die gezeigten Monate bzw. Tage.

> **`BKW_Rest_Eigenverbrauch` entsteht in der Faltung der Monats-Fakten** (`monats_fakten/roh.py::_RohMonat._falte_bkw`,
> ADR-002/P9): je BKW-Zeile entscheidet `bkw_finanz_beitrag`, welcher Wert die Finanz-Zeile trägt — mit erfasster
> Erzeugung die Erzeugung (Rest 0, der selbst verbrauchte Teil steckt in `PV − Einspeisung − Speicherladung`), ohne sie
> der gemessene Eigenverbrauch. Für ein Balkonkraftwerk, das an Modul-Kinder abgetreten hat (N-266), und für eines mit
> Anteil am gespeicherten Anlagenwert (N-621) entfällt er ganz — seine Erzeugung steht über die Kinder bzw. den Anteil
> schon in der PV-Summe:
>
> ```
> BKW_Rest_Eigenverbrauch(Monat) = Σ_BKW-Zeilen  ( 0                     wenn abgetreten oder Anteil am Anlagenwert
>                                                 0                     wenn Erzeugung > 0
>                                                 Eigenverbrauch_gemessen sonst )
> ```

> **Betriebskosten des Zeitraums — die Laufzeit-Regel (N-228), eine Funktion.** Jede Komponente trägt ihre
> gepflegten Betriebskosten nur über **ihre** aktiven Monate des Zeitraums (Anschaffung bis Stilllegung), ungerundet:
> `core/berechnungen/betriebskosten.py::betriebskosten_im_zeitraum` (je Komponente `betriebskosten_je_investition`,
> ein Monat `betriebskosten_monatsanteil`). Die Monate des Zeitraums sind die der Monats-Fakten. Dieselben Funktionen
> rufen Cockpit → Übersicht, Cockpit → Monat (und über die Faltung Cockpit → Jahr samt T-Konto-Zeilen), die
> Aussichten (bisherige Erträge der ROI-Kachel) und der Jahresbericht-PDF (N-699).

> **Das Cockpit zeigt diese Rendite nicht an.** `jahres_rendite_prozent` steht in der Antwort von
> `/cockpit/uebersicht`; der **Jahresbericht-PDF** druckt sie als „Rendite" (Berichtsjahr bzw.
> Gesamtzeitraum, mit ihrem Nenner beschriftet, N-699). Die Rendite einer Anlage steht unter *Auswertungen → ROI*
> (ROI pro Jahr = jährliche Einsparung ÷ Kapitaleinsatz, s. „ROI & Amortisation“).
> **Im Einzeljahr** stehen im Nenner nur die Investitionen, die bis zum 31.12. des Jahres angeschafft waren (ohne
> Anschaffungsdatum: immer) — dieselbe Grenze wie der Kapitaleinsatz des Fortschritts „Stand 31.12." (N-720). Der
> Gesamtzeitraum kennt alle.

> **Die Einspeisevergütung ist ein flacher Satz — eedc kennt keine EEG-Leistungsstaffel.**
> `Einspeisevergütung` ist genau der Wert aus dem für den Monat gültigen Tarif
> (`Strompreis.einspeiseverguetung_cent_kwh`); es gibt keine Ableitung aus `leistung_kwp`, keine
> Stufengrenze und keine Aufteilung der eingespeisten Menge auf mehrere Sätze. Wer gestaffelt
> vergütet wird, trägt den nach kWp gewichteten **Mischsatz** ein — mathematisch identisch, weil
> das EEG nach *installierter Leistung* staffelt und nicht nach eingespeister Menge. Der einzige
> Automatismus ist der Fallback `EINSPEISEVERGUETUNG_DEFAULT_CENT`
> (`core/wirtschaftlichkeit_defaults.py`), der ausschließlich greift, wenn **gar kein** Tarif
> gepflegt ist — und genau das meldet der Daten-Checker. Anwendersicht:
> [Einstellungen §2.2](HANDBUCH_EINSTELLUNGEN.md#22-strompreise).
>
> **Variable Einspeisevergütung (#392):** Trägt der Tarif das Häkchen
> „Einspeisevergütung wechselt monatlich“ (`Strompreis.einspeisung_variabel`, z. B.
> OeMAG-Marktpreis in Österreich), bietet der Monatsabschluss das Feld
> `Monatsdaten.einspeise_durchschnittspreis_cent` an. Der gepflegte **Monatssatz schlägt den
> Stammwert** — aufgelöst ausschließlich über `resolve_einspeise_preis_cent`
> (`api/routes/strompreise.py`), mit `is not None`: **0 ct ist ein Wert**. Monate ohne
> Eintrag rechnen mit dem Stammwert. Die Hochrechnung nach vorn (Aussichten-Prognose) und
> die ROI-Rechnung über die Lebensdauer nehmen bewusst den heutigen Stammwert —
> künftige Monate haben keinen Monatswert (dieselbe Begründung wie beim Netzbezug, N-113).
> eedc holt den Satz **nicht** automatisch ab (keine länderspezifische Quelle); er wird
> eingetragen oder per CSV importiert (Spalte `Einspeiseverguetung_Cent`).

> **Kanonisches Finanz-Aggregat (SoT `core/berechnungen/finanz_aggregat.py`):** Netto-Ertrag,
> Einspeise-Erlös, EV-/BKW-Ersparnis und Sonstige-Netto werden **per-Monat** gerechnet und über die
> sichtbaren Monate summiert (nicht mit einem Ø-Preis) — bei Flex-Tarifen (Tibber/aWATTar/EPEX) laufen
> Monats-Preis und EV/Netzbezug-Split sonst auseinander (#326). Der **naive** `netto_ertrag_euro`
> = Σ der fünf Summanden (Einspeise-Erlös + EV-Ersparnis + BKW-Ersparnis + Sonstige-Netto + Erlös eigener Satz,
> nächster Kasten); Sichten mit USt-Abzug bilden den Netto-Ertrag über die Ergebnis-Leiter (`berechne_ergebnis`, oben).

> **Der fünfte Summand — Erlös mit eigenem Vergütungssatz (§9.2 Geldseite):** Ein
> Gerät der Kategorie *Abgabe an Dritte* oder ein *Sonstiges/Erzeuger* mit eigenem Einspeisetarif
> trägt einen **gepflegten** Monatsbetrag (`einspeise_erloes_euro`). Er ist Teil des Netto-Ertrags
> (`finanz_aggregat.erzeuger_erloes_euro`) und steht **neben** `Einspeise-Erlös`, nicht darin: Jener
> bewertet den **Anlagenzähler** mit dem EINEN Satz der Anlage, dieser trägt einen Satz, den eedc
> nicht kennt und **nicht nachrechnet**. Alle Sichten führen ihn — Cockpit → Monat/Jahr,
> Auswertungen → Finanzen, HA-Sensor `netto_ertrag_euro`, Jahresbericht-PDF und Aussichten.

> **G19-1 — Sonstige Positionen auf Anlage-Ebene:** `Sonstige-Netto` umfasst **auch**
> die auf **Anlage-Ebene** (nicht nur pro Komponente) erfassten Positionen — siehe [§3.10](#310-sonstige-positionen).
> Sie fließen als eigene T-Konto-Zeilen „Anlage — Sonstige Erträge/Ausgaben" in **fünf** Anlage-Finanz-
> Pfade (Cockpit-Monat/-Jahr, Übersichts-Netto, PDF-Jahresbericht, HA-Export-Netto-Sensor); die migrierten
> `Monatsdaten.sonderkosten_euro` rechnen dort mit. In den Aussichten- und ROI-Pfaden (investitions-zentrierte
> Amortisation, s. [§3.6](#36-roi--amortisation) / [§4.4](#44-finanz-prognose--amortisation)) wirken sie im
> **Kapitaleinsatz** — Ausgaben erhöhend, Erträge mindernd —, gelesen aus den Monats-Fakten; auf einer ROI-Zeile stehen
> sie nicht, weil sie keine Investition haben (Wirtschaftlichkeits-Konzept Bauschritt 4, §3.6 „Anlagenweite Positionen").

> **Grundgebühr / Zählergebühr (K3):** Die **Grundgebühr** (`Strompreis.grundpreis_euro_monat`)
> steckt bereits in den Netzbezugskosten (s. [§3.1](#31-energie-bilanz-monatskennzahlen)); der Cockpit-Finanz-Teaser
> (Monat + Jahr) weist sie zusätzlich **nachrichtlich** aus („davon Grundgebühr: … €"). Sie ist die **Summe der
> Grundpreise aller im Monat gültigen Tarife** (N-769): der allgemeine Tarif plus ein **eigener**
> Wärmepumpen- oder Wallbox-Tarif (zweiter Zähler). Ein Komponenten-Tarif zählt nur mit einem eigenen Datensatz dieser
> Verwendung — ohne ihn rechnet die Komponente mit dem allgemeinen Tarif, und dessen Grundpreis zählt nicht doppelt.
> Gebildet an **einer** Stelle (`services/monats_fakten/tarif.py::grundpreis_des_monats`): Tarif-Fakten
> (`TarifFakten.grundpreis_euro_monat` — Übersicht, Auswertungen → Tabelle, Komponenten-Zeitreihe), *Cockpit → Monat*
> samt Vorjahresmonat und Jahr, `GET /monatsdaten/{id}`. Trägt ein Komponenten-Tarif bei, nennen Herleitung, Teaser und
> PDF-Monatsbericht die Grundgebühr je Tarif (`grundgebuehr_aufteilung`, im Jahr Σ je Tarif; Monate ohne Aufteilung
> zählen als „Standard"). Der Grundpreis des Komponenten-Tarifs steht **nur** in der Stromrechnung — nicht zusätzlich in
> WP-Kosten, WP- oder E-Mobilitäts-Ersparnis (sonst stünde er im Ergebnis doppelt). Die **Zählergebühr**
> (optionales Tarif-Feld `Strompreis.zaehlergebuehr_euro_jahr`) wird im Jahr-Modus als „Zählergebühr:
> … €/Jahr (nachrichtlich)" gezeigt, aber **nicht** in Kosten/Netto verrechnet — eine Einrechnung wäre ein
> eigener Kennzahlen-Entscheid. Jahresfaltung (`falte_zeitraum`): Grundgebühr = Σ, Zählergebühr = letzter Wert.

> **Cockpit-Finanzen-Block = Komponenten-Finanz-Tabelle (G20-1):** Der
> Finanzen-Block in Cockpit-Monat/-Jahr zeigt **eine Zeile je Komponente** (Reihenfolge = Typ-SoT) mit den Spalten
> **Erträge** (tatsächliche Zahlungsflüsse) · **Einsparungen** (kalkulatorisch/vermiedene Kosten) · **Aufwand** (inkl.
> anteilig umgelegter Betriebskosten, PV-Zeile bei Regelbesteuerung inkl. USt auf den Eigenverbrauch; die
> Netzladung des Speichers steht an seiner Zeile nur als Ausweis — sie läuft über den Hauszähler und steckt in der
> Stromrechnung, wie im T-Konto) · **Saldo**; die **Summenzeile ist die Block-Kopf-Kennzahl** (Kopf == sichtbare Summe).
> Eine Attribution verteilt einen Betrag, sie vervielfacht ihn nicht (#402): die Tabelle verteilt dieselben Posten wie
> die **Ergebnis-Leiter** (oben) auf die Komponenten; ihre Zusatzzeile **„Monatsergebnis"/„Jahresergebnis"** **liest**
> `ergebnis_euro` (G20-4). Beide Wege führen auf dieselbe Zahl — die Probe P8 misst es an echten Antworten. Die
> **Wärmepumpen-Ersparnis** der Kachel ist die Σ der Gerätezeilen (Bauform wie die E-Mobilität, G20-2), und die
> **Speicher-Netzladung** steht nicht zusätzlich im Aufwand der Speicher-Zeile. Das Vorjahr folgt derselben Regel
> wie der Monat (Ergebnis-Leiter, „Fehlende Eingänge").

> **Die Zeile „Balkonkraftwerk" im T-Konto (Cockpit → Monat/Jahr, N-724/N-607).**
>
> ```
> BKW-Zeile (Ersparnis) = Anteil_bewertet × EV_Preis / 100      (EV_Preis: EV-gewichteter Ø des Monats, sonst Netzbezug_Preis)
> Anteil_bewertet       = bkw_beitrag_im_monat(…).anteil_bewertet (an Modul-Kinder abgetreten ⇒ 0; ohne Zählerzeile nicht bewertbar)
> BKW-Zeile (Erlös)     = Einspeisung_BKW × Einspeisevergütung / 100
> ```
>
> Die Ersparnis ist ein **Teil** der Eigenverbrauchs-Ersparnis — T-Konto und Komponenten-Tabelle schneiden sie dort
> heraus, sie ist kein zweiter Posten — und trägt deshalb deren Preis (N-607). Den bewerteten Anteil an der Hausbilanz
> rechnet dieselbe Stelle wie *Komponenten → Balkonkraftwerk* (`services/monats_fakten/ableitungen.py::bkw_beitrag_im_monat`
> ⇒ `core/berechnungen/bkw_finanz.py::bkw_eigenverbrauch_anteil`, ADR-002/P9, ohne bewertbare Wandlungsverluste N-588):
> ein an Modul-Kinder abgetretenes Gerät (ADR-002/P11) trägt 0, ohne Zählerzeile ist der Anteil nicht bewertbar (P4) —
> keine 0 und nie die ganze Erzeugung. Ohne Monats-Fakt (Einzelaufruf) trägt nur ein gemessener Eigenverbrauch der
> Zeile. Code-Ort
> `aktueller_monat/tkonto.py::_bkw_zeile`; Probe `test_n724_bkw_hub_gleich_tkonto.py`.

> **Anschaffungsdatum-Grenze auch im Vorjahres-Vergleich (DI-5/DI-2-C):** Der Trend-Pfeil zum Vorjahr
> zieht die Vorjahres-Werte **symmetrisch** zum laufenden Monat — WP- und E-Mob-Ersparnis fließen nur
> für im jeweiligen Vorjahresmonat **aktive** Komponenten ein (`ist_aktiv_im_monat`, also innerhalb
> Anschaffungs-→Stilllegungs-Fenster), und die energieseitige Vorjahres-Aggregation ist gleich gefiltert.
> Dienstwagen (`ist_dienstlich`) bleiben in beiden Jahren aus den E-Mob-Bilanzen. So vergleicht der
> Pfeil gleiche Komponenten-Mengen, statt Alt-Werte vor der Anschaffung mitzuzählen.

#### WP-Ersparnis im Cockpit — Σ der Gerätezeilen je Monat

```
Zeile(Gerät, Monat) = (Wärme / η × Gaspreis + Zusatzkosten / 12) − (Strom − Kühlstrom) × WP-Preis
                      — nur bei Wärme > 0 UND Strom > 0, je Zeile auf 2 Stellen gerundet
WP-Ersparnis        = Σ Monate Σ Geräte Zeile
```

Wobei:
- **Mengen je Gerät** — Monat mit Gerätezeile: Monats-Fakten `WpFakten.je_geraet` (Strom nach K3, Wärme nach D1,
  Kühlanteil nach der Betriebsart-Weiche, auch der nachgetragene Modus-Split eines Monats ohne Abschluss); Monat ohne
  Gerätezeile (laufend, bzw. abgeschlossen ohne Abschluss): die Quellen-Kaskade je Gerät
  (`inv_<id>__strom_k3_kwh` / `inv_<id>__waerme_d1_kwh`).
- **η, Gaspreis-Default, Zusatzkosten** aus den Parametern **des Geräts** (`berechne_wp_ersparnis`).
- **Gaspreis** des Monats (`Monatsdaten.gaspreis_cent_kwh`), sonst der des Geräts.
- **WP-Preis** des Monats (`TarifFakten.wp_preis_cent`, am Stichtag des Monats, ADR-002/P8): mit **eigenem**
  Wärmepumpen-Tarif dessen Kaskade (WP-Tarif, mit Zeitfenstern); **ohne** ihn hängt die Wärmepumpe am Hauszähler und
  trägt dessen Preis mit der ganzen Kaskade — abgerechneter Monats-Ø → gemessener Ø → Zeitfenster → Stammpreis (N-663).

**Eine Zeilenregel** (`services/wp_wirtschaftlichkeit.py::wp_ersparnis_zeile`, Monatssumme `wp_ersparnis_monat`) für
T-Konto und Kachel in *Cockpit → Monat* (auch ohne Gerätezeile), *Cockpit → Jahr* (Σ Monate), *Cockpit → Übersicht*
(Feld `wp_ersparnis_euro`, geht in `jahres_rendite_prozent`) und *Auswertungen → Komponenten* (N-605/N-609). Grund:
zwei Wärmepumpen haben keine gemeinsame Referenz-WP — kein Aggregat mit dem Parametersatz eines Geräts, kein heutiger
Tarif für vergangene Monate. Die Zeilenrundung hält Σ Zeilen = Sicht.

**Standby-Monat** (N-670): Ein Monat mit gemessenem WP-Strom und gemessener Wärme 0 ist eine Zeile
mit **0 €** (Etikett „Standby", Stromkosten echt, kein Vergleich gegen die Alternative). Dieselbe Regel gilt im
HA-Sensor je Wärmepumpe und in der Jahresformel `berechne_wp_alternativkosten_ersparnis` (Aussichten, ROI-Fortschritt,
Jahres-Ersparnis des HA-Exports): ein Monat mit Strom ohne Wärme trägt dort weder Stromkosten noch den Zwölftel
Zusatzkosten. Proben: `test_n605_wp_ersparnis_aus_geraetezeilen.py`, `test_n609_wp_ersparnis_je_geraet.py`,
`test_n670_wp_standby_zeile.py`.

**Monat ohne Zeile** (Etappe 1, Lauf 11, 20.12.2026; Harte Regel Nr. 2 b, Nr. 6): führt im Monat keine Wärmepumpe in
Betrieb eine Zeile (`WpFakten.je_geraet` ohne Eintrag), hat der Monat in *Cockpit → Übersicht* und in der
Komponenten-Zeitreihe keinen Wert (`wp_ersparnis_monat_mit_luecke` → `None`; `KomponentenMonat.wp_ersparnis_euro` `null`).
Die Übersicht summiert die Monate mit Wert (jeder Monat, in dem mindestens eine Wärmepumpe einen Wert trägt) und nennt die Monate ohne Wert (`wp_ersparnis_monate_ohne_wert`); ohne einen
Monat mit Wert kein Wert. Standby und 0/0 bleiben die 0-€-Zeile oben; ein Monat ohne Wärmepumpe in Betrieb trägt 0.
Die Jahresrendite (`jahres_rendite_prozent`) hat keinen Wert («—»), sobald ein Monat ohne Wert dabei ist (`cockpit/uebersicht.py`, `wp_ersparnis_monate_ohne_wert`; Harte Regel Nr. 6, 21.12.2026 — bis dahin ging die fehlende Ersparnis als 0 ein).

**Monat mit fehlendem Gerät** (Etappe 1, Lauf 13; Harte Regel Nr. 6): trägt im Monat mindestens eine Wärmepumpe eine Zeile,
eine andere in Betrieb aber weder Strom noch Wärme (keine Zeile; eine gemessene 0 ist ein Wert), ist die Summe der Zeilen
unvollständig. Der Vorbehalt der Ersparnis beginnt dann mit «unvollständig»
(`core/berechnungen/waermepumpe_kennzahl.py::vorbehalt_mit_luecke`): Kachel und Untertitel in *Cockpit → Monat*
(`aktueller_monat/waerme.py::_wp_ersparnis_des_monats`), *Cockpit → Übersicht* und *Cockpit → Jahr*, sobald ein Monat des
Jahres so ist (`cockpit/uebersicht.py`), PDF-Monatsbericht am Posten «Ersparnis», PDF-Jahresbericht an der Zeile «+ WP-Ersparnis» der Rendite
(`jahresbericht._RenditeFortschritt.wp_ersparnis_luecke`, Kontext `kpis.rendite_wp_ersparnis_luecke`). Ein Monat ganz ohne
Wert ist nicht so markiert (er hat keinen Wert, siehe oben). Mit einer Wärmepumpe ändert sich nichts. Im T-Konto
(`components/finanzen/TKonto.tsx`) trägt jede Zeile der Wärmepumpen-Ersparnis denselben Vorbehalt
(`wp_ersparnis_vorbehalt`): die Zeile je Wärmepumpe und die Rückfall-Zeile ohne Zeilen je Gerät (seit 21.12.2026; bis dahin
nur die Rückfall-Zeile).

#### E-Mob-Ersparnis im Cockpit

```
Benzin_Verbrauch    = Σ(km_gefahren) * Vergleichsverbrauch / 100   (Parameter des Autos, Default 7,5 L/100 km)
Benzin_Kosten       = Benzin_Verbrauch * Benzinpreis               (Kraftstoffpreis des Monats, sonst Parameter, sonst 1,65 €/L)
Strom_Kosten        = Ladung_Netz * Wallbox_Preis / 100
                    + Ladung_PV   * EV_Preis      / 100   (N-672: Preis der Eigenverbrauchs-Ersparnis des Monats)
                    + Kosten_externe_Ladung
E-Mob-Ersparnis     = Benzin_Kosten - Strom_Kosten
```

**Fahrzeugart (E-15, E-16, E-19; Stufe 2a, 15.12.2026):** gerechnet werden nur die Monate, deren Kilometer **erfasst**
sind (`investition_parameter.km_des_monats`, die eine Stelle). Beim **Elektroauto** ist ein fehlender Wert 0 (Ersparnis =
−Stromkosten, wie bisher). Beim **Plug-in-Hybrid** sind `km_gefahren` die elektrisch gefahrenen km; fehlt der Wert, hat
der Monat keine E-Mob-Ersparnis (die Ladung bleibt sichtbar), eine eingetragene 0 rechnet wie beim Elektroauto. Mit
der Ersparnis fällt auch die **Externe Ladung** dieses Autos in diesem Monat aus der Rechnung — in jeder Sicht dieselbe
Menge: *Cockpit → Monat*, *Cockpit → Jahr* und der E-Auto-Hub rechnen je Auto, die *Cockpit-Übersicht* zieht sie vom
Pool ab (`monats_fakten/ableitungen.py::extern_euro_der_ersparnis`; wirkt nur, wenn das Extern-Paar vom Auto kommt).
**CO₂ wie Geld (Gernot 15.12.2026):** derselbe Monat zählt auch nicht in der E-Mob-CO₂-Bilanz — seine Heimladung geht
nicht als Strom-CO₂ in `CO2_E-Mob` (Eingabe von `berechne_co2_bilanz` über
`monats_fakten/ableitungen.py::emob_ladung_der_co2_bilanz`; im HA-Export dieselbe Regel in der Schleife je Auto,
`ha_export/anlage_komponenten.py`). Eine eingetragene 0 km ist ein Wert und zählt. Ein
**Gastfahrzeug** hat keine km und keine Ersparnis und **trägt keine Kosten** (Gernot 15.12.2026): Anlegen und Ändern
eines Gastfahrzeugs mit «Anschaffungskosten (€)», «Alternative Kosten (€)» oder «Betriebskosten/Jahr (€)» über 0 lehnt
die Route mit 400 ab und nennt die zu leerenden Felder (`core/investition_parameter.py::gast_kosten_fehler`,
`investitionen/crud.py`; beim Ändern zählt der Stand nach der Änderung). Seine Ladung steht nicht in `CO2_E-Mob`; sie
ist Hausverbrauch und steckt, soweit PV, im Eigenverbrauch (`CO2_PV`). Einen Fahranteil, Kraftstoff-Kosten oder fossiles
CO₂ rechnet eedc nicht mehr ([Plug-in-Hybrid](#plug-in-hybrid-elektrisch-gefahrene-kilometer-ab-e-16)).

> ⭐ **Eine kWh ist einmal Geld (N-672).** Die PV-Ladung steckt im Eigenverbrauch der Anlage und ist
> dort schon zum Strompreis gutgeschrieben; „kostenlos" wäre sie zweimal Geld. Sie trägt genau den Preis, zu dem die Eigenverbrauchs-Ersparnis derselben
> Sicht sie gutschreibt (gepflegt · gemessen · Zeitfenster · Stamm, §3.1); die Netzladung behält den Wallbox-Tarif.
> „Davon aus PV" bleibt als Menge und Anteil sichtbar — als Information, nicht als eigener Geldposten. Eine Formel
> für alle Sichten: `core/berechnungen/heimladung_kosten.py`.

> **Wallbox-Tarif und Stromrechnung (N-771).** Die E-Mob-Ersparnis zieht die Netzladung zum Wallbox-Tarif ab; ohne
> Messung rechnet die Stromrechnung denselben Strom zum Haushaltstarif (mit einer Wallbox hinter dem Netzbezug-Messpunkt
> fehlt dem Ergebnis dann Netzladung × (Haushalt − Wallbox-Tarif)). eedcs Netzladung ist eine **Zuteilung** (N-569),
> keine Messung der abgerechneten Menge. Deshalb dieselbe Messgröße wie an der Wärmepumpe: das optionale Feld
> **„Netzbezug zum Wallbox-Tarif"** an der Wallbox — gemessen, rechnet die Stromrechnung diese Menge zum Wallbox-Tarif
> (`wallbox_preis_effektiv_cent`, §3.1, Kasten).
> **Die Netzladung aus dem Zähler (F11):** wo das Feld an einer Wallbox-Zeile steht, **ist** N_wb ihre
> Netzladung — auch gegen einen gepflegten evcc-Wert; PV-Ladung = Ladung − N_wb (Trias geschlossen), N_wb auf
> `[0, Ladung]` geklemmt (`core/field_definitions/reader.py::netzladung_des_zaehlers`, gelesen von
> `get_emob_pv_netz_kwh` und damit vom Pool der Monats-Fakten, T-Konto, Wallbox-Hub, HA-Export E-Mob; die Tagesquote
> überschreibt eine solche Zeile nicht). Vorrang der Netzladung für Geld: *Zähler des Versorgers* → *evcc-Regel* →
> *eedc-Tagesquote*. **Zuordnungsmonat (N-771 Rest 1, E6):** dieselbe F10-Regel wie die Stromrechnung, je Gerät — im
> Kalendermonat, in dem der Kanal des Felds dieser Wallbox beginnt, ist der Monatswert eine Teilmenge und gilt auch an der
> Wallbox-Zeile nicht; es greift die Regel ohne Feld (evcc-Wert bzw. Gesamt − PV, danach die Tagesquote). Die Zuordnungsmonate
> kennt eine Stelle (`kanal/netzanteil_leser.zuordnungsmonate_der_wallboxen`, je Anfrage gemerkt, eine Abfrage nur, wenn
> eine Zeile das Feld trägt); die Auskunft reist an der Zeile (`reader.ZeileImZuordnungsmonat`) zu
> `netzladung_des_zaehlers` (Parameter `zuordnungsmonat`). E-Mob-Ersparnis und Heimladekosten lesen diese Netzladung; die Herleitung der Wallbox-Zeile und
> eines E-Autos, dessen Heimladung aus der Wallbox kommt, nennt «Netzladung: Zähler des Versorgers». Wirkung: Netz und PV
> der Wallbox-Zeile tauschen (N_wb − Netz_vorher) kWh; die E-Mob-Ersparnis bewegt sich um den Teil davon, der beim Auto
> ankommt, × (Preis der Eigenverbrauchs-Ersparnis − Wallbox-Tarif). ⚑ Ein E-Auto **mit Zahl je Auto** an „Heim: …“
> behält sie (Regel 2 Schritt 1, N-555) — der Zähler teilt dann nur den Rest der Wallbox; neben einer Wallbox, die das
> Feld trägt, wird die Wallbox-Zeile zudem als PV-Ladung-Zeile im T-Konto sichtbar (Teil der Eigenverbrauchs-Ersparnis,
> kein Posten). Die zweite Klemme der Stromrechnung (N_wb ≤
> Netzbezug − N_WP) gilt nur dort; die E-Mob-Zeile behält N_wb bis zur Ladung (Daten-Checker nennt den Monat). Der
> Daten-Checker warnt, wenn ein gepflegter evcc-Anteil und N_wb abweichen.

**Hinweis:** Dienstliche E-Autos/Wallboxen (`ist_dienstlich = true`) werden NICHT in die E-Mob-Ersparnis eingerechnet. Deren Ladekosten sind ein eigener Posten der Ergebnis-Leiter („Dienstliche Ladekosten", §3.2, N-633) — Formel und Begründung stehen in §3.10 unter **Dienstliche Ladekosten** — der PV-Anteil zählt dort zum **Netzbezugspreis**, nicht zur Einspeisevergütung.

> **G20-2 — Aggregat bei mehreren E-Autos = Σ der Einzel-Fahrzeuge:** Die Gesamt-E-Mob-Ersparnis wird als **Summe der pro Fahrzeug** gerechneten Ersparnisse gebildet — jedes E-Auto mit seinem **eigenen** Vergleichsverbrauch (L/100 km) und Benzinpreis, wie die Per-Fahrzeug-Zeilen im T-Konto. Sie ist NICHT ein Einmal-Lauf über die Gesamt-Kilometer mit dem Parametersatz des ersten Fahrzeugs.

**Heimladung je Auto (N-555 Stufe 2):** Die Wallbox ist die **Summe** aller Ladungen an ihr; jedes Auto mit Zahl je Auto (die Zahl, die Wallbox oder evcc ihm an „Heim: gesamt“ zuordnen) trägt sie als seine Heimladung, die Wallbox den Rest (Regel 2 und 3 unten). Bei mehreren Wallboxen zählt ihre Summe. Die Netzladung **je Fahrzeug** in der Ersparnis ist die Summe seiner Monatsmengen aus dem Entscheid (`EmobFakten.je_auto`), kein km-Anteil an einem gemeinsamen Topf; ein Auto, das geladen hat, aber nicht gefahren ist, trägt seine Stromkosten (Ersparnis negativ statt 0). Zentraler Helper: `entscheide_emob_heimladung()` (`services/eauto_wirtschaftlichkeit.py`; `get_emob_heimladung_canonical()` ist seine Kurzform). **Monat des Beginns (Nachtrag N11):** beginnt die Quelle, die diese Funktion für den Monat wählt, erst im Monat (ohne Abschluss), ist der Monat die Summe der Tage — der Leser gibt ihr die Tage vor dem Beginn in der Aufteilung des Autos (`kanal/geraete_leser._netz_ab_dem_beginn`, Abschnitt «Ein Sensor je Feld»); die Funktion selbst ist unverändert. Unter einer zählenden Wallbox folgt der Monat der Zahl je Auto, die Tage der Wallbox.

#### Heimladung und Fahrverbrauch — zwei verschiedene Mengen (ab N-555)

Am E-Auto gibt es zwei Energiemengen, die leicht zu verwechseln sind:

- **Heimladung** — was zu Hause ins Auto geladen wird. Gezählt an der **Wallbox** („Ladung gesamt", „Ladung PV");
  am Auto steht, wo vorhanden, die Zahl, die Wallbox oder evcc ihm zuordnen („Heim: gesamt" `ladung_kwh`; „Heim: PV",
  „Heim: Netz" am privaten Auto nur noch als Bestand, E-14; der Dienstwagen behält sie, E-6). Das sind die
  **Heimlade-Felder** (`core/field_definitions/heimladung.py::HEIMLADE_FELDER`).
- **Fahrverbrauch** — das Feld **„Verbrauch"** am E-Auto (`verbrauch_kwh`): was das Auto beim Fahren aus seiner
  Batterie verbraucht. Daraus rechnet eedc die kWh/100 km (seit E-16 keinen elektrischen Anteil eines Plug-in-Hybrids).

**Monat des Beginns eines Heimlade-Felds (Nachtrag N11, Entscheid H-N11-2):** Die Tage vor dem Beginn zeigen die Schätzung aus
dem Fahrverbrauch, der Monat nicht — er zählt das Heimlade-Feld allein (Prüfwelt Fahrverbrauch 1,5 kWh/h, «Heim: Netz» 0,9 ab
02.11. 04:00: Tage 36,0 · 36,0 · 21,6, November 21,6;
`kanal/geraete_leser._summe_der_tagesgruppen` nimmt in den Anteil je Gerät nur Tage mit einem Ladefeld).

**Regel 1 — der Fahrverbrauch springt nur ein, wenn über die Heimladung nichts bekannt ist:** Er zählt nur dann als
Heimladung, wenn für die Heimladung **weder ein Wert erfasst** (auch **0** ist ein Wert) **noch** — im laufenden Monat,
am Tag, in der Stunde — **eine Quelle zugeordnet** ist (HA-Sensor oder angekommene MQTT-Zählerstände; eine Quelle
„keine" zählt nicht). Dann ist er eine **Schätzung**: ausdrücklich so gekennzeichnet (`quelle = "schaetzung"`), nie
gespeichert. Abgeschlossene Monate entscheiden nur nach dem gespeicherten Wert; ergänzt *Cockpit → Monat* einen Monat
ohne Monatsabschluss aus der HA-Statistik, zählt deren Wert wie ein gespeicherter, auch 0, sofern die Statistik Daten
hat. Die Entscheidung fällt **je Monat**; ein Jahr, eine Übersicht, ein Hub-Zeitraum ist die **Summe seiner Monate**.

**Regel 2 — wer welche Heimladung trägt** (je Monat):

```
Schritt 1  Jedes Auto mit ZAHL JE AUTO trägt sie — privat und Dienstwagen, auch neben
           einer Wallbox, unabhängig von den km. Zahl je Auto = „Heim: PV", „Heim: Netz"
           oder „Heim: gesamt" (`ladung_kwh`) mit Wert (auch 0) oder — laufend — Quelle.
             · „Heim: PV/Netz" gehen vor. Ist nur „Heim: PV" erfasst, ist Netz
               = „Heim: gesamt" − PV (nicht unter 0; ohne zählenden Gesamtwert 0);
               ist nur „Heim: Netz" erfasst, zählt PV als 0
               (`eauto_wirtschaftlichkeit.eigene_messung_des_autos`).
             · „Heim: gesamt" wird mit dem PV-Anteil der Wallbox im Monat geteilt
               (ohne Wallbox wie jede Heimladung abgeleitet).
             · `ladung_kwh` mit Herkunft „legacy:unknown" oder ohne Herkunft ist der ALTE
               Gesamtwert: er zählt nur ohne Wallbox in Betrieb.
Schritt 2  Rest = Σ private Wallboxen − Σ Zahlen je Auto, nie unter 0;
           Rest-PV = Wallbox-PV − Auto-PV, in [0, Rest]   ⇒  Autos + Rest = Wallbox
Schritt 3  Der Rest geht nach km an die privaten Autos in Betrieb OHNE Zahl je Auto
           (Elektroauto und Plug-in-Hybrid; auch ohne Monatszeile; bei 0 km zu gleichen Teilen).
           Die km sind die km des Monats (`investition_parameter.km_der_verteilung`, E-19 Satz 1):
           ein Plug-in-Hybrid ohne erfasste km (kein Wert, `km_bestaetigt_ab = "offen"` oder
           Monat vor der Schwelle) zählt 0 — neben einem Auto mit km bekommt er nichts, ohne
           km bei allen Empfängern teilen alle gleich. Er bleibt Empfänger.
           Gibt es keines, ist er NICHT ZUGEORDNET (E-17: Fahrzeuge ohne Eintrag, Verluste):
           nur Verbrauch, keine Ersparnis — außer es ist gar kein Fahrzeug (privat oder
           dienstlich; ein Gastfahrzeug zählt dafür nicht) in Betrieb: dann ist die Wallbox
           das private Auto und der Rest geht in die Heimladung (W-1).
Gastfahrzeug (E-15/E-19 Satz 2) nie Empfänger. Trägt es „Heim: gesamt", wird die Zahl in
           Schritt 2 vom Rest abgezogen wie beim Dienstwagen (PV/Netz nach dem Anteil der
           Wallbox) und steht als eigene Menge `EmobFakten.gast_je_auto`; ohne Zahl wirkungslos.
           Seine km und seine externe Ladung führt eedc nicht.
Wallbox leer (kein Wert, keine Quelle)  ⇒ Regel 1 für die Autos ohne Zahl (Schätzung)
Wallbox 0                               ⇒ Rest 0
Ohne private Wallbox in Betrieb         ⇒ jedes Auto seine Zahl (auch der alte Gesamtwert), sonst Regel 1
```

Beispiel: Wallbox 400 kWh (200 PV / 200 Netz). Auto A trägt die Zahl 100 (70/30), der Dienstwagen „Heim: gesamt" 150
(Wallbox-Anteil 50 % ⇒ 75/75), Auto B ohne Zahl ⇒ Rest 400 − 250 = 150, davon PV 200 − 145 = 55, Netz 95 an B.

Zählt die Wallbox 0, ist die Heimladung der Autos ohne Zahl je Auto **0** (Rest 0) — ihr „Verbrauch" zählt dann nur
für die kWh/100 km. Eine Schätzung bekommt denselben aus der Tagesebene abgeleiteten PV-Anteil wie jede andere
Heimladung (s. „PV-Anteil der Heimladung" unten).

**Regel 3 — wozu die Menge zählt, und was „die Heimladung" ist:** Die Heimladung (`EmobFakten.ladung_*`, gelesen von
Cockpit, CO₂-Bilanz, PV-Anteil der Heimladung, HA-Anlagen-Sensoren, Jahresbericht, Aussichten, Community E-Auto-Seite)
ist die **Summe der privaten Autos** — Zahlen je Auto, zugeordneter Rest, Schätzungen (`Σ je_auto`). Daneben stehen
mit eigenem Namen: die **Messung der Wallbox** (`wallbox_summe` — Energiebilanz, Tag, Stunde, Wallbox-Sichten), der
**nicht zugeordnete Rest** (`rest_*` bei `rest_zugeordnet = False`), die **Gastfahrzeuge** (`gast_je_auto`) und die
**dienstliche Ladung**. Trägt die Wallbox über 0, gilt `Wallbox = Heimladung + nicht zugeordnet + Gastfahrzeuge +
Dienstwagen mit Zahl`, solange die Autos die Wallbox nicht übersteigen
(sonst rechnen sie mit ihren Werten weiter und der Daten-Checker warnt). Die **Wallbox-Sicht** zeigt als kWh die
Messung der Wallbox, rechnet ihre „Ersparnis gegenüber externem Laden" und die Amortisation aber mit der Heimladung.
**«Nicht zugeordnet» und «Gastfahrzeuge» als fertige Zahlen (E-17):** *Cockpit → Monat*, *Cockpit → Jahr* und der
Wallbox-Hub tragen `emob_nicht_zugeordnet_kwh/_pv_kwh/_netz_kwh` und `emob_gast_kwh/_pv_kwh/_netz_kwh` — eine Stelle
`monats_fakten/ableitungen.py::emob_nicht_zugeordnet_und_gast`; ohne private Wallbox in Betrieb leer, das Jahr ist die
Summe der Monate, der Wallbox-Hub teilt die Summe der Anlage nach dem Anteil der Wallbox. Beides zählt als Verbrauch, nicht
in die E-Mob-Ersparnis. Die *Cockpit-Übersicht* trägt die sechs Felder nicht.

Der **Dienstwagen**: mit Zahl je Auto ist sie seine dienstliche Ladung und fehlt im Rest; an einer **dienstlichen
Wallbox in Betrieb** ist deren Menge die dienstliche Ladung, Felder und Schätzung des Dienstwagens zählen dann nicht;
ohne Zahl je Auto ist sein Fahrverbrauch die Schätzung (als Netzstrom, `EmobFakten.dienstlich_geschaetzt`) und wird
**nie** vom Rest abgezogen (sie enthält auch das Laden beim Arbeitgeber).

**Ladevorgänge je Auto — Regel 9 (N-555 Stufe 3):** Trägt ein Auto an „Heim: gesamt" einen **Zähler**, der
am Ende eines Ladevorgangs um dessen Menge springt (evcc-Fahrzeug-Sensor), und hat eine Wallbox in Betrieb einen
Ladezähler, ordnet die Tagesberechnung jeden Sprung den Stunden der Wallbox zu (`services/emob_ladebloecke.py`, Ablage
`emob_ladebloecke`, geschrieben aus `aggregate_day`):

```
Block    vom Sprung rückwärts über die Wallbox-Stunden; aus jeder Stunde, was frühere Blöcke nicht genommen
         haben — in der Sprungstunde höchstens den Bedarf, davor höchstens Bedarf + 0,05 kWh —, bis
         Σ ≥ Sprung − 0,05 kWh, höchstens bis zur Stunde des vorigen Sprungs IRGENDEINES Autos (einschließlich).
         Nullstunden werden übersprungen; eine gemeinsame Stunde wird nach Restmengen geteilt.
Menge    = der Sprung (des Fahrzeug-Zählers an „Heim: gesamt") — nie die Summe der Wallbox-Stunden.
PV       = Σ (Blockstunde × PV-Anteil dieser Stunde nach der Einspeise-Deckung) ÷ Σ ableitbare Blockstunden × Sprung
           (ableitbar = Anteil bekannt und keine gebündelte Stunde; davon aus dem Speicher ebenso, als Teilmenge,
           höchstens der PV-Teil);
           eine gebündelte Stunde (Zählerlücke, n > 1) zählt zur Blockenergie, liefert aber keinen Anteil —
           ohne ableitbare Stunde teilt der Wallbox-Monatsanteil. Der Anteil ist eine Schätzung derselben
           Regel wie der PV-Anteil der Heimladung.
Monat    Anteil eines Monats = Σ Blockstunden, die in ihm BEGINNEN, ÷ Σ Blockstunden, angewandt auf den Sprung.
           Ein Sprung ohne Blockstunde zählt im Monat des Sprungs.
Kennzeichen  stunden_gedeckt = Σ Blockstunden ÷ Sprung; unter 0,95 hat die Wallbox den Vorgang nicht voll gezählt.
           Mikrosprünge bis 0,05 kWh (Standby des Fahrzeug-Zählers) zählen als Menge, nicht als Ladevorgang.
```

Code-Orte (RF-80): `emob_ladebloecke.py::bilde_ladebloecke` sammelt die Blöcke über `_wallbox_achse` (mehrfach genannte
Stunden summiert, Stunden ≤ 0 fallen weg, Restmenge nach den schon gespeicherten Blöcken), `_spruenge_nach_zeit`
(Reihenfolge nach Zeit, dann Auto; ein Sprung ≤ 0 bildet keinen Block und setzt keine Schranke), `_block_rueckwaerts`
(Zeile «Block») und `_block_anteile` (Zeilen «Menge», «PV», «Kennzeichen»).

In Regel 2 Schritt 1 ist die Summe der monatsverteilten Sprünge dann die Zahl je Auto (Menge **und**
PV-Anteil) an der Stelle von „Heim: gesamt"; „Heim: PV/Netz" gehen weiter vor. Der Daten-Checker (Regel 7) vergleicht
dieselbe Größe mit dem Wallbox-Monatswert. **Bedingung:** die Blöcke eines Autos gelten für einen Monat nur, wenn jeder
Tag des Monats bis gestern, an dem das Auto in Betrieb war, nach dem Lückenhandling gerechnet ist (Tageszeile mit
Regelmarke); die Blöcke von heute zählen, sobald die heutige Tageszeile existiert. Sonst rechnet der Monat ohne sie. *Grund:* die Blöcke entstehen nur an so gerechneten Tagen; ein Monat mit
nur einem Teil davon hätte eine zu kleine Menge je Auto und einen zu großen Rest. **Zweite Bedingung (Nachtrag N9):** die
Quelle von „Heim: gesamt" führt ab dem ersten Tag Werte, an dem das Auto im Monat in Betrieb ist (bis gestern; Beginn = der
früheste Kanal-Stand des Felds oder sein frühester Zählerstand — nicht der erste Ladeblock, der eine Ladung markiert, nicht den ersten Wert; ohne beides gilt die Bedingung nicht (Nachtrag N10), `monats_aus_tagen._messung_beginnt`/`_deckt_ab`, die eine
Stelle `emob_je_auto_monate` für jeden Leser). Sonst rechnet der Monat nach Stufe 2 (Abschluss-Felder des Autos bzw. Rest der
Wallbox) — auch der laufende Monat. Beispiel (Kopie einer Anlage): Quelle ab 27.03.2026 ⇒ März nach Stufe 2 statt 41,35 kWh
aus den Blöcken ab dem 27. (5,2 kWh/100 km gegen 239,8 kWh der Wallbox-Zeile); April gilt mit den Blöcken. Im Monatsabschluss
trägt ein Vorschlag aus einer Messquelle, deren Werte im Monat erst später beginnen, das Datum («…, ab 27.03.») und die Warnung
«Die Quelle führt erst ab 27.03. Werte; der Vorschlag deckt nicht den ganzen Monat.» (`monatsabschluss/views._teilmonat_warnung`,
für jede Feldart; der Vorschlag bleibt wählbar).

**Tag und Stunde** wählen über **eine** Auswahl (`snapshot/komponenten_beitraege.py`): Ist eine Wallbox mit Zähler
**in Betrieb**, zählt die Wallbox, und die Heimlade-Zähler der Autos zählen nicht zusätzlich — auch nicht in der Stunde.
Sonst zählt je Auto „Heim: PV" + „Heim: Netz", sonst der alte Gesamtwert, sonst „Heim: PV" allein, und der
Fahrverbrauch nur, wenn keines davon eine Quelle hat. Gewählt wird nach der **Quelle**, nicht nach den Tagesdaten;
die Summe der Stunden ergibt den Tag.

**Ø Verbrauch (kWh/100 km) — Quellen-Vorrang:** Die Effizienz-KPI in E-Auto-Dashboard, Monatsbericht und Komponenten-Auswertung kommt aus **einem** Helper (`core/berechnungen/emob.py`, `eauto_effizienz_100km`):

```
1. gemessener Fahrverbrauch:  verbrauch_kwh ÷ km × 100                  (Vorrang, exakt)
2. sonst Näherung aus Ladung: (Heimladung + Extern) ÷ km × 100          (Fallback)
3. sonst:                     —   (nie 0,0 erfinden)
```

Die Ladungs-Näherung **überschätzt** den echten Fahrverbrauch (AC-Ladung an der Wallbox enthält Ladeverluste ~10–15 %, blendet SoC-Drift + nicht erfasste Fremdladung aus). Die Oberfläche beschriftet die Herkunft nicht; die Antworten tragen sie als `emob_verbrauch_quelle` («gemessen»/«ladung»), «Monat teilen» nennt die Zahl nur bei «gemessen». Vorteil: funktioniert auch ohne Verbrauchssensor (den die wenigsten Fahrzeuge liefern). Alle Read-Sites zeigen denselben Wert. Symmetrie abgesichert durch `test_emob_readsite_symmetrie.py` und `test_n555_fahrverbrauch_bleibt_fahrverbrauch.py`.

**Anlage mit mehreren E-Autos — N-873 (Issue #453):** Die Regel oben gilt **je Auto und Monat** (Fahrverbrauch des
Autos vor Heim + Extern des Autos, geteilt durch seine km). Die Anlage (*Cockpit → Monat/Jahr*, Block «E-Mobilität»,
Kachel «Verbrauch»; *Auswertungen → Tabelle*, Spalte «Verbrauch»; PDF-Monatsbericht; «Monat teilen») summiert Menge und
km **nur der Autos mit Basis** — km über 0 und eine Energiemenge (`eauto_effizienz_anlage` über `eauto_effizienz_monat`;
aus den Monats-Fakten `services/monats_fakten/ableitungen.py::eauto_effizienz_des_fakts`). Ein Auto, das lädt,
aber keine km hat, zählt weder im Zähler noch im Nenner — ebenso ein Plug-in-Hybrid ohne erfasste km
(`EmobFakten.km_nicht_erfasst`) und ein Gastfahrzeug (es steht nicht unter den privaten Autos, E-15); ebenso ein Auto mit km ohne jede Energiemenge. „gemessen" steht
nur, wenn jedes Auto mit Basis gemessen ist, sonst „Näherung über die Ladung". Dienstwagen zählen nicht (sie stehen in
den Monats-Fakten nicht unter den privaten Autos). **Extern je Auto:** Trägt die Auto-Seite das Extern-Paar (Topf-Regel
`waehle_extern_paar`, unten), gehört das Extern jeder Auto-Zeile zu ihrem Auto (`EmobFakten.extern_je_fahrzeug`);
trägt die Wallbox-Zeile (Altbestand) es, gehört es zu keinem Auto (`extern_ohne_auto_kwh`) und geht in den Zähler,
solange mindestens ein Auto mit Basis über die Ladung rechnet — nichts wird verteilt. Bis 13.12.2026 rechnete die Anlage
über die Summen aller Autos: die Ladung eines Autos ohne km stand im Zähler ohne seinen Nenner (gemeldet 37,5 statt 35,7),
der gemessene Fahrverbrauch eines Autos wurde durch die km beider geteilt (26,6 «gemessen» statt 28,2). Die Sichten je
Auto (E-Auto-Hub, HA-Sensor `e_auto_verbrauch_kwh_100km`) rechneten immer je Auto. Ein Auto ohne km bzw. ohne Energie
meldet der Daten-Checker (`eauto_km_oder_ladung_fehlt`, Hinweis ohne Sperre). Die Community-Sendung trägt dafür ein
eigenes Feldpaar, «Ladung je 100 km» (nächster Absatz); ihre bisherigen E-Auto-Felder bleiben unverändert.

**Community: «Ladung je 100 km» — das Feldpaar der Sendung (Fachregel E-20, Fund N-874).** Die Sendung an den
Community-Server trägt je Monat `eauto_verbrauch_basis_kwh` und `eauto_verbrauch_basis_km`
(`services/community_service.py::_feldpaar_ladung_je_100km` über
`services/monats_fakten/ableitungen.py::eauto_ladung_je_100km_des_fakts`, Layer `eauto_effizienz_monat` ohne
Fahrverbrauch). Je privatem Auto (`EmobFakten.je_auto`; Dienstwagen und Gastfahrzeug stehen dort nicht) mit km über 0
und Energie über 0 zählt seine Heimladung — die Zahl je Auto an «Heim: gesamt» oder sein Teil vom Rest der Wallbox,
**nie die Schätzung aus dem Fahrverbrauch** (dann 0) — plus sein Extern; dazu das Extern der Wallbox-Zeile
(Altbestand), sobald ein Auto zählt. Nenner sind die km dieser Autos. Gerundet auf 0,1. Das Paar geht in jedem Monat
hinaus, in dem die Anlage ein privates E-Auto hat; zählt kein Auto, geht **0 / 0** («kein Wert»). Ohne privates E-Auto
(nur Wallbox, nur Gastfahrzeug, nur Dienstwagen) kein Paar. Der Server teilt Σ kWh durch Σ km der Paare und rechnet nichts
nach; eine Zeile ohne Paar (ältere Fassung, noch nicht neu gesendet) rechnet er weiter nach der bisherigen Regel (E-13).
Gemessen (Lage des Melders #453): Seite vorher 37,5, mit dem Paar 35,7 wie *Cockpit → Monat*. **Grenzen:**
- Ladung je 100 km ist **nicht der Fahrverbrauch**: sie enthält die Ladeverluste, und ein gepflegter Fahrverbrauch ersetzt
  die Ladung nicht (Lage mit Fahrverbrauch 100 kWh: Paar 35,7, Kachel *Cockpit → Monat* 29,8).
- **Ohne Wallbox und ohne Wert an «Heim: gesamt»** zählt nur das Extern (500 km, Extern 25 kWh ⇒ 5,0) — eine Anlage, die
  zu Hause ungezählt lädt, ist nicht erkennbar; ebenso eine Wallbox ohne Wert im Monat.
- **Gastfahrzeug ohne Zahl je Auto:** seine Ladung steckt im Rest der Wallbox und zählt bei den eigenen Autos (E-4c).
- Kein Auto wird wegen unsicherer Zuordnung herausgenommen (Gernot 16.12.2026): die Werte sind so gut wie die Eingaben,
  grobe Ausreißer fängt der Median am Server.

**Zeitraum (Jahr, Übersicht, Hub, Auswertungen) — N-557:** Jeder Monat entscheidet für sich (Regel oben), der
Zeitraum ist die **Summe der Monatswerte geteilt durch die Summe der Kilometer**
(`eauto_effizienz_zeitraum`; *Cockpit → Jahr* ruft sie über die Jahresroute). Monate ohne jede
Energiemenge zählen weder im Zähler noch im Nenner. „gemessen" steht nur, wenn **jeder** Monat mit Kilometern gemessen
ist, sonst „Näherung über die Ladung". **N-873:** Die km eines Monats sind dabei die km der Autos mit Basis
(`emob_verbrauch_basis_km` der Monatsantwort, in der Tabelle `eauto_verbrauch_basis_km`; `emob_km` bleibt die Summe
aller privaten Autos). Der Fuß der Spalte «Verbrauch» in *Auswertungen → Tabelle* gewichtet mit diesen km.

**„Ladung gesamt" — N-557:** Heimladung **plus Extern**, soweit Extern bekannt ist (mit Sensor im laufenden Monat
sofort, bei Pflege von Hand ab dem Monatsabschluss); darunter „davon extern … kWh". Eine **eigene** Anzeige-Größe
(`emob_ladung_gesamt_kwh`): die Heimladung (`emob_ladung_kwh`) behält ihre Bedeutung, der **PV-Anteil** bleibt auf
die Heimladung bezogen, T-Konto, CO₂ und Community rechnen mit ihr. Extern liegt außerhalb der Hausbilanz.

**Externe Ladung je Monat — eine Quelle (N-728):** Externe Ladung kann am Auto stehen oder (Altbestand)
an der Wallbox-Zeile. Welches Paar (kWh, €) zählt, entscheidet die Topf-Regel `waehle_extern_paar` **je Monat** — ist die
Wallbox im Monat die Heimlade-Quelle, gewinnt das Paar mit den höheren Kosten aus dem km-Anteil am Extern der
Wallbox-Zeilen und dem Extern des Autos (`emob_extern_im_monat`, dieselbe Funktion wie HA-Export und Aussichten; Zähler
und Nenner des km-Anteils sind die km der Verteilung wie in Schritt 3, `km_der_verteilung`). Der
E-Auto-Hub summiert diese Monatswerte, und seine Monatszeilen (Verlauf, Tabelle, Jahresvergleich) tragen genau sie.
Bei **Kosten-Gleichstand** gewinnt die **größere Menge**, erst bei gleicher Menge die Wallbox — extern am Auto ohne
Euro neben einer Wallbox zählt damit in jeder Sicht.

**Hinweis Kraftstoffpreis:** Cockpit (#260), **Finanz-Prognose** ([Auswertungen → Finanzen](HANDBUCH_BEDIENUNG.md#41-finanzen)), **HA-Sensor-Export** und **PDF-Finanzbericht** nehmen je Monat den Kraftstoffpreis des Monats aus `Monatsdaten.kraftstoffpreis_euro` (Quelle: EU Weekly Oil Bulletin), ohne Monatswert den `benzinpreis_euro`-Parameter der Komponente, sonst 1,65 €/L. Das Formularfeld *Benzinpreis (€/L)* ist nicht vorbelegt (N-572): ein geleertes Feld bleibt leer, und die Kette fällt dann auf 1,65 €/L zurück.

#### Investitionskosten (Mehrkosten-Ansatz)

```
Investition_gesamt   = relevante Kosten = Σ_Investitionen max(0, anschaffungskosten_gesamt − anschaffungskosten_alternativ)
                       Einzeljahr: nur Investitionen mit Anschaffung ≤ 31.12. (ohne Datum: immer; N-720)
```

Eine Definition für Rendite, ROI, Amortisation und USt-Bemessung (N-137, SoT
`core/berechnungen/investitionskosten.py::relevante_kosten_aus_investitionen`): ohne gepflegte Alternativkosten zählen die
Vollkosten, Festannahmen setzt eedc nicht ein (§3.6).

### 3.3 Speicher-Einsparung

**Funktion:** `berechne_speicher_einsparung()` in `core/calculations.py`
**Verwendet in:** ROI-Dashboard (`GET /api/investitionen/roi/{anlage_id}`, Paket `api/routes/investitionen/`; Aufruf in
`roi.py::_speicher_roi`)

#### Eingabefelder

Die Monats-Messgrößen des Speichers (Ladung, Entladung, Netzladung, Ladepreis) stehen in der
[Übersicht der Größen §1](UEBERSICHT-GROESSEN.md#1-eingabefelder) und in der
[Sensor-Referenz §3](SENSOR-REFERENZ.md#3-speicher-batterie); ihre Monatsregel steht unten unter „Ladung, Entladung und
Netzladung des Monats". Diese Rechnung liest die Investitions-Parameter (`core/investition_parameter.py`,
`PARAM_SPEICHER_DEFAULTS`); gemessener Wirkungsgrad und gemessener Ladepreis gehen den Parametern vor
(`roi.py::_aufloesen_wirkungsgrad`, `_aufloesen_ladepreis`):

| Feld | Quelle |
|------|--------|
| `kapazitaet_kwh` | `get_speicher_nutzbare_kapazitaet_kwh(inv)` — **netto**, still auf brutto zurückfallend (A31-2/E17, s. u.). Greift nur im Prognose-Modus; mit gemessener Entladung übernimmt der Spread-Service und liest gar keine Kapazität. |
| `wirkungsgrad_prozent` | `Investition.parameter["wirkungsgrad_prozent"]` (Default: 95) |
| `arbitrage_faehig` | `Investition.parameter["arbitrage_faehig"]` (Default: false) — der Kanon; den Altnamen `nutzt_arbitrage` übersetzt `LEGACY_PARAM_KEYS` |
| `lade_preis_cent` | `Investition.parameter["lade_durchschnittspreis_cent"]` (Default: 12) |
| `entlade_preis_cent` | `Investition.parameter["entlade_vermiedener_preis_cent"]` (Default: 35) |

#### Formeln

Prognose-Modus — ohne gemessene Jahres-Entladung; mit ihr rechnet die Funktion den Spread
([Der Nutzen in Euro](#der-nutzen-in-euro--spread-nicht-voll-strompreis)). `250 Zyklen` = `SPEICHER_ZYKLEN_PRO_JAHR`.

**Ohne Arbitrage (Eigenverbrauchsoptimierung):**
```
Wirkungsgrad         = wirkungsgrad_prozent / 100
Nutzbare_Speicherung = Kapazität * 250 Zyklen * Wirkungsgrad
Standard_Spread      = Netzbezug_Preis - Einspeisevergütung
Jahres-Einsparung    = Nutzbare_Speicherung * Standard_Spread / 100
```

**Mit Arbitrage (70/30-Modell):**
```
PV-Anteil (70%)      = Nutzbare_Speicherung * 0.70
Arbitrage-Anteil (30%) = Nutzbare_Speicherung * 0.30

PV-Einsparung        = PV-Anteil * Standard_Spread / 100
Arbitrage-Spread      = Entlade_Preis - Lade_Preis
Arbitrage-Einsparung  = Arbitrage-Anteil * Arbitrage_Spread / 100
Jahres-Einsparung     = PV-Einsparung + Arbitrage-Einsparung
```

#### Ladung, Entladung und Netzladung des Monats

`SpeicherFakten.ladung_kwh`, `.entladung_kwh` und `.netzladung_kwh` sind Summen über die Monatszeilen aller Geräte vom Typ
Speicher (`monats_fakten/roh.py::_RohMonat._falte_speicher`): Ladung aus `ladung_kwh`, Entladung aus `entladung_kwh`,
Netzladung (Arbitrage) aus `ladung_netz_kwh` (Lesetür `get_speicher_netzladung_kwh`, Rückfall auf den Altnamen
`speicher_ladung_netz_kwh`). Dieselbe Faltung bildet den mengengewichteten Ladepreis
([Der Nutzen in Euro](#der-nutzen-in-euro--spread-nicht-voll-strompreis)). Die Akku-Felder eines Balkonkraftwerks zählen
hier nicht mit (`BkwFakten.speicher_*`).

**Monat ohne Speicher-Zeile:** trägt kein Gerät vom Typ Speicher eine Zeile, die Tagessumme des Monats aber Ladung oder
Entladung > 0, kommen alle drei aus den Tagen (`monats_fakten/bau.py::_speicher_aus_tagen`, #427, Entscheid Gernot
13.10.2026) — Ladung und Entladung aus der Tagessumme, die Netzladung samt Preis aus `monats_fakten/netzladung_tage.py`
(`netzladung_aus_tagen`; die Menge über `speicher_netzladung_aus_tagen`, die auch *Cockpit → Monat* ruft); ohne
Netzlade-Zähler ist sie 0. Der Fakt trägt dann die Marke der Tageswert-Gruppe Speicher (`TAGESWERT_SPEICHER`). Eine
Speicher-Zeile ersetzt die Tageswerte (P8). Dazu trägt der Fakt ohne Speicher-Zeile `SpeicherFakten.netzstrom_aus_tagen_kwh` —
den Netzstrom über den Speicher als Σ der Tages-Teilungen (`netzstrom_im_speicher.netzstrom_der_tage`, Nachtrag N3, R2); die
Kennzahlen des Monats teilen dann nicht die Monatssummen (`berechne_verbrauchs_kennzahlen(netzstrom_ueber_speicher_kwh=…)`).
Fenster und Grenzen des Rückfalls:
[§6b „Tageswerte: Zähler und Bezug aus einem Fenster"](#tageswerte-zähler-und-bezug-aus-einem-fenster).

Die Werte-Tabelle zeigt die Netzladung im Monat als `speicher_netzladung_kwh` = `SpeicherFakten.netzladung_kwh`
(`monatsdaten_aggregiert.py::_zeile_komponenten`), sobald der Monat eine Speicher- oder BKW-Zeile oder Speicher-Tageswerte
trägt (`monatsdaten.py`, `hat_speicher_imd`).

**Kosten der Netzladung am Tag** (Kachel «Batterieladung Netz», Cockpit → Tag): `speicher_ladung_netz_kosten_euro` des Tagesdetails =
`speicher_ladung_netz_kwh × speicher_effektiver_ladepreis_cent ÷ 100` — genau die zwei Faktoren, die die Kachel nennt
(`core/berechnungen/speicher_wirtschaftlichkeit.py::netzladung_kosten_euro`, ungerundet; ohne Preis `None`, auch bei 0 kWh). Anders als die
Monats-Kette `berechne_netzladung_kosten` (TEP → IMD → Bezugspreis, 0 kWh ⇒ 0 €). Seit Päckchen Z-Client; vorher im Client.

#### Vollzyklen — eine Definition für alle Sichten

```
Vollzyklen = Entladung_kWh ÷ Kapazität_brutto_kWh
```

**SoT:** `core/berechnungen/speicher.py::vollzyklen`. Alle Sichten rufen ihn auf —
Komponenten-Hub (`investitionen/dashboard_*.py`), Cockpit Tag (`energie_profil/tage_werte.py`),
Monat/Jahr (`aktueller_monat/komponenten.py::_speicher_detail`), **Cockpit-Übersicht (`cockpit/uebersicht.py`)**,
PDF-Jahresbericht, HA-Sensor `speicher_zyklen` (`ha_export/anlage_komponenten.py`) und die Speicher-Potential-Monate
(`services/speicher_potential_service.py`).
Gewächtert von `backend/tests/test_speicher_zyklen_kapazitaets_basis.py` (inkl. Drei-Pfad-Symmetrie),
`test_tage_werte_symmetrie.py` und `test_speicher_kanon_symmetrie.py`.

> ⚠ **Eine Liste von Aufrufern ist eine Behauptung über den Code** — sie ist am baumweiten Grep (`vollzyklen(`)
> belegt, sonst dokumentiert sie den Soll- statt den Ist-Zustand.

**0 und «kein Wert» (Harte Regel «Zähler und HA-Parität» Nr. 2 c und Nr. 6, seit 18.12.2026):** eine Entladung von 0 mit
Wert ergibt 0 Vollzyklen, eine Entladung ohne Wert (`None`) keine Zahl; eine negative Entladung keine Zahl. Bis dahin gab
der Layer für 0 `None` zurück, und mehrere Aufrufer gaben ihm `entladung or 0`. Jetzt reicht jeder Aufrufer «kein Wert»
als `None` durch: Cockpit → Monat die Entladung, die die Antwort zeigt (`speicher_entladung_kwh`); Cockpit → Tag die
Entladung mit Marke der Kanal-Komposition (`_mit_marke`, Bestandstag ohne Marke wie bisher Σ 0 ⇒ kein Wert); die
Cockpit-Übersicht, der PDF-Jahresbericht, der HA-Sensor und die Speicher-Potential-Monate die Entladung der Monate mit Wert
(`services/monats_fakten/ableitungen.py::speicher_entladung_mit_wert` bzw. `speicher_entladung_der_fakten`: Marke
`MetaFakten.mengen_mit_wert` «speicher_entladung» oder Entladung über 0 — der Monatsabschluss geht vor, Nr. 7, weil die
Marke mit dem gespeicherten Wert entsteht); ohne einen Monat mit Wert keine Zahl. Der HA-Sensor rechnet mit der Summe über
die Laufzeit (`anlage_energie`) und zeigt 0, sobald ein Monat eine Entladung mit Wert trägt. Der Komponenten-Hub gibt dem
Layer seine Monatsreihe unverändert (ohne `or 0`); ohne gepflegte Kapazität bleibt es «—» (N127). Die Monatsreihe des Hubs
trägt für einen Monat ohne Entladungswert keinen Wert, eine gespeicherte 0 bleibt 0 (`dashboard_speicher::_speicher_summen`, ein
Schlüssel mit Wert gilt wie in `imd_monatsaggregat`); die Kopfzahlen (Entladung, Vollzyklen, Verlust) und die Jahresbilanz sind die
Summe über die Monate mit Wert, ohne einen solchen Monat «—» (seit 19.12.2026). Die Ladung folgt derselben Regel (Kopf «Ladung
gesamt», Monatsreihe). Trägt eine Zeile des Zeitraums keine Ladung oder keine Entladung, rechnet der Kopf Wirkungsgrad und
Verlust über genau die Monate mit Ladung UND Entladung (R-Q, Entscheid 22.12.2026: `core/berechnungen/speicher_bilanz.py::
speicher_paar_summen`, «—» nur ohne einen solchen Monat), die Zyklen je Monat als Vollzyklen ÷ Monate mit Entladungswert
(`zusammenfassung.zyklen_monate`); die PV-Ladung hat ohne Wert, wenn eine Ladung fehlt, und die Jahresbilanz für das Jahr
keinen Verlust (HA-PARITAET HP-2; `_SpeicherSummen.zeile_ohne_ladung`/`zeile_ohne_entladung`, `_hub_kacheln`). Ein Fenster des Effizienz-Verlaufs mit einem Monat ohne Wert hat keinen Wert
(`core/berechnungen/speicher.py::gleitende_effizienz`). Die Ersparnis in Euro rechnet unverändert mit den Teilsummen (offen,
HA-PARITAET §5).

**Warum die Entladung:** Ein Vollzyklus meint die einmal *entnommene* Kapazität — die Größe, auf die
sich Hersteller-Garantien beziehen, und unabhängig von den Wandlungsverlusten des Ladepfads. Sie ist
außerdem ein Energiedurchsatz und damit über Tag → Monat → Jahr additiv.

**Warum Brutto im Nenner:** `nutzbare_kapazitaet_kwh` ist optional und meist nicht gepflegt; ein
Nenner, der je nach Pflegezustand wechselt, wäre schlimmer als ein durchgehend leicht konservativer
Wert. Im HA-Export ist das Netto-Feld reiner **Fallback**, falls die Brutto-Kapazität fehlt — die
Lese-Reihenfolge dort ist bewusst brutto → netto (A31-2).

#### Auslastung — zeitraum-normierte Nutzung (#358 Phase 1)

```
Auslastungs-Basis  = Kapazität_brutto_kWh × Tage_im_Zeitraum
Auslastung [%]     = Entladung_kWh ÷ Auslastungs-Basis × 100
```

**SoT:** `core/berechnungen/speicher.py::auslastungs_basis_kwh` + `auslastung_prozent`.
Geliefert von `aktueller_monat/komponenten.py::_speicher_detail` (Felder `speicher_auslastungs_basis_kwh` /
`speicher_auslastung_prozent`), angezeigt in *Cockpit → Monat* und *→ Jahr*.

**Warum die Basis ein eigenes Feld ist:** Auslastungen mehrerer Monate lassen sich **nicht
mitteln** — ein Februar wiegt weniger als ein Juli, ein angefangener Monat noch weniger. Wer ein
Jahr bildet, summiert **Entladung und Basis** und teilt einmal. Ein Prozent-Mittelwert wäre die
Drift-Klasse, die diese Trennung von vornherein ausschließt (Beleg:
`test_speicher_kanon_symmetrie.py::test_auslastungs_basis_ist_additiv_ueber_monate` — 40 % und
61 % ergeben zusammen 50 %, nicht 50,5 %).

**Im laufenden Monat zählen nur die abgelaufenen Tage.** Sonst stünde am 3. eines Monats eine
Auslastung von 10 %, die nichts über den Speicher aussagt, sondern über das Datum — ein voller
Nenner gegen einen angefangenen Zähler, genau der Fall aus
[KONZEPT-UNVOLLSTAENDIGE-WERTE](KONZEPT-UNVOLLSTAENDIGE-WERTE.md) §3.

**Kein Deckel bei 100 %:** zwei Zyklen an einem Tag sind real, und die Zahl soll das sagen dürfen.
Ohne gepflegte Kapazität liefern beide Funktionen `None` — „unbekannt", nicht 0. Eine Entladung von 0 mit Wert ergibt
0 %, eine Entladung ohne Wert `None` (Harte Regel «Zähler und HA-Parität» Nr. 2 c, Nr. 6; bis 18.12.2026 0 ⇒ `None`).
Die Speicher-Tabelle von *Cockpit → Jahr* (`v4/JahrSpeicherTabelle.tsx::auslastungAus`) folgt derselben Regel für Zeile,
Gesamtzeile und Saison-Fenster; ihre Summen über Ladung, Entladung und Netzladung sind ohne einen Monat mit Wert leer.

#### Der Nutzen in Euro — Spread, nicht Voll-Strompreis

```
PV-Anteil der Entladung   = Entladung − min(Entladung, Netzladung × η)
Netz-Anteil der Entladung = min(Entladung, Netzladung × η)        (teile_entladung_nach_herkunft — dieselbe Teilung
                                                                   wie Eigenverbrauch und Autarkie, Teil 2u)

Ersparnis = PV-Anteil   × (Netzbezug − Einspeisevergütung) / 100
          + Netz-Anteil × (Netzbezug − Ladepreis)          / 100
```

**SoT:** `core/berechnungen/speicher_wirtschaftlichkeit.py::berechne_speicher_ersparnis`.
Aufrufer: T-Konto (`aktueller_monat/tkonto.py::_speicher_zeile`), Speicher-Dashboard und
Sonstiges-Speicher (`investitionen/dashboard_sonstiges.py`), Aussichten, ROI im IST-Modus (`berechne_speicher_einsparung`).
**Beide Preise je Monat aus den Monats-Fakten** (`TarifFakten.netzbezug_preis_cent` und `einspeiseverguetung_cent`:
#392-Monatssatz → Tarif des Monats → Vorbelegung 8,2 ct), in T-Konto und Hubs dieselben — auch für V2H und den
Erlös eines sonstigen Erzeugers (`investitionen/dashboard_basis.py::_gewichtete_monatspreise`; N-715/N-716: auch vor dem
ersten Tarif nie die heutige Vergütung). Gewächtert von
`test_speicher_kanon_symmetrie.py` (drei Achsen, mit **absoluten** Erwartungen — Symmetrie allein
ließe auch drei gleich falsche Zahlen durch, Lehre aus N-130).

**Warum der Spread:** die entladene kWh ersetzt Netzbezug, hätte aber sonst Einspeisevergütung
erbracht. Die entgangene Vergütung ist eine reale Gegenposition (Drift-Audit A3, #358).

**Warum die Netzladung ausgenommen ist:** sie hätte nie eingespeist werden können, der PV-Spread
gilt für sie nicht. Ihr Vorteil ist `Netzbezug − Ladepreis`; ohne gepflegten Ladepreis ist sie
kostenneutrale Durchleitung (z. B. Backup-Vorhaltung).

**Der Ladepreis eines Monats ist verbrauchsgewichtet** — die Faltung der Monats-Fakten
(`monats_fakten/roh.py::_RohMonat._falte_speicher`) summiert je Speicher-Zeile Preis × Menge und Menge, der Ø entsteht
erst beim Lesen (`SpeicherFakten.netzladung_preis_cent`):

```
Ladepreis_Monat = Σ (Ladepreis_Zeile × Netzladung_Zeile) / Σ Netzladung_Zeile
                  nur Zeilen mit Ladepreis > 0 und Netzladung > 0; Σ Gewicht = 0 ⇒ None (Leser fallen auf den Bezugspreis)
```

Gewichtet wird nach Menge, nicht über das Mittel der Preise. Ohne Speicher-Zeile trägt der Tageswert-Rückfall dieselben
zwei Felder TEP-gewichtet aus den Tagen (#427, §6b).

> ⚠ **Keine Sicht rechnet die Entladung zum vollen Bezugspreis oder den Spread inline**, und keine weist den
> Netz-Anteil zusätzlich als Arbitrage-Gewinn aus — sonst zählte netzgeladene Energie doppelt. Die Formel im Layer zu
> haben genügt nicht; sie ist erst durchgesetzt, wenn keine Inline-Kopie mehr danebensteht (ADR-001).

#### Preis- und Speicher-Sensoren des HA-Exports (Stufe 3b)

Neun anlagenweite Sensoren für Automationen in Home Assistant — **Momentwerte je kWh** der laufenden Stunde, keine
Monats- oder Jahresgröße. Rechenort `api/routes/ha_export/anlage_preise_speicher.py::preise_speicher_sensoren` (eine
Phase von `calculate_anlage_sensors`; sie lädt nichts — Bezugspreis-Reihen und Wirkungsgrade je Speicher holt der
Orchestrator vorher, weil die Steuerungs-Sensoren dieselben brauchen). Die Formeln darunter liegen im Layer
(`core/berechnungen/preis_reihe.py`, `speicher_kosten.py`). `Slot` = die laufende Stunde in Backward-Konvention
(`jetzt_stunde + 1`).

```
Bezugspreis jetzt     = (1 + USt) × Börsenpreis_Slot + Aufschlag     dynamischer Tarif mit ableitbarem Aufschlag
                      = Börsenpreis_Slot                              dynamisch ohne Aufschlag (Näherung, „unvollständig")
                      = Arbeitspreis des Zeitfensters / des Tarifs    Zeitfenster / Festpreis
Einspeisevergütung    = Vergütung des Tarifs bzw. gepflegter Monatswert
Eigenverbrauch-Wert   = Bezugspreis jetzt − Einspeisevergütung        NUR bei vollständigem Bezugspreis (Flex P-5)
η Anlage              = min(η je Speicher)                            None, sobald EIN Speicher weder gemessenen noch
                                                                      gepflegten Wirkungsgrad hat (kein Vorgabewert)
Speicherstrom-Kosten  = Einspeisevergütung ÷ η Anlage                 entgangene Vergütung je entnommener kWh
Netzladekosten        = Bezugspreis jetzt ÷ η Anlage                  nur wenn ein Speicher „lädt aus dem Netz" hat
Leer um               = Ende des ersten Slots NACH dem Sim-Start mit SoC_vorher > 2 % und SoC ≤ 2 %
Reicht bis Mitternacht= kein solcher Übergang UND End-SoC (letzter Slot des Tages) > 2 %
Abregelung heute      = Σ_Stunden (Rohprognose − an der Wechselrichter-Grenze gekappt)   Skala der Rohprognose
Einspeisung unerwünscht (§51) = Börsenpreis_Stunde < 0  UND  PV-Prognose_Slot > 0
```

* **Kein Wert ⇒ kein Sensor** (ADR-002/P4): fehlt ein Eingang (Vergütung, η, Bezugspreise, SoC-Reihe, AC-Grenze,
  Börsenpreis der Stunde), entsteht der Sensor nicht — eine 0 wäre in HA eine Messung. Ausnahme in die andere Richtung:
  Abregelung **0** ist ein Wert („heute wird nichts abgeregelt").
* Die beiden Speicher-Sensoren und die Abregelung/§51 laufen auch ohne Bezugspreise; Bezugspreis, Vergütung und
  Eigenverbrauch-Wert nur mit ihnen. «Leer um» und «reicht» kommen aus **einem** Simulationslauf
  (`_leer_um_und_reicht`, Start beim zuletzt gemessenen Ladestand, V1) — «leer um» darf deshalb in der Vergangenheit
  liegen. §51 ist **nicht tarifgebunden**: es zählt die Börse, nicht der eigene Bezugspreis.
* **Abgrenzung zum Spread oben:** der Spread bewertet die **Ersparnis** einer entladenen kWh über einen Monat
  (Bezug − Vergütung bzw. Bezug − Ladepreis). Die Speicherstrom-Kosten sind der **Preis** einer entnommenen kWh jetzt
  (Vergütung ÷ η) — eine andere Größe für eine andere Frage (lohnt es, jetzt aus dem Speicher zu verbrauchen?).
* **Nachbar: der Arbitrage-Vorschlag** (`eedc_arbitrage_vorschlag_kwh`, Steuerungs-Phase
  `api/routes/ha_export/anlage_steuerung.py::_arbitrage_sensor`, Formel `core/berechnungen/fenster.py::arbitrage_vorschlag`)
  nimmt dasselbe Gate («lädt aus dem Netz») und dasselbe η Anlage, rechnet aber auf der Achse des Fenster-Kontexts. Sein
  Defizit je Slot ist `max(0, Verbrauch_Slot − PV-Prognose_Slot)` mit dem Verbrauch des Fenster-Kontexts (**Modell A**, dieselbe
  Reihe wie «Überschuss-Prognose heute»; für morgen 0 — der Kontext führt den Verbrauch nur für heute, die
  Verbrauchsprognose von morgen nimmt allein der Überschuss für morgen, s. §3.5g). Die Attribute `profil_typ`/`profil_tage`
  nennen Modell A (bis 4.3.7 stand dort die Annahme der Speicher-Simulation, Modell B, samt `verbrauch_annahme_kwh`; N-856).
  ```
  Ladestunden  = Slots ab jetzt mit ctx.guenstig, Kosten = Bezugspreis-Reihe (kosten_profil)
  je Defizit-Slot h:  Ladestunde = die billigste Ladestunde VOR h (gleich teure: die frühere)          # N-860, Regel C
                      Spanne_h   = Kosten_h − Kosten_Lade ÷ η                 Paar nur, wenn Spanne_h > 0
  Paare absteigend nach Spanne (gleiche Spanne: früherer Defizit-Slot zuerst), bis der freie Platz erschöpft ist:
                      Menge_h    = min(Defizit_h, frei − schon geladen)
  Vorschlag = Σ Menge_h (kWh, 2 Stellen) · Ersparnis = Σ Menge_h × Spanne_h     ohne Paar kein Sensor (keine 0)
  ```
  **Welche Slots günstig sind** (`ctx.guenstig`, gebildet in `preis_reihe.bezugspreis_reihe` bzw. ohne Tarif im Fenster-Kontext):
  ohne Tarif und bei **dynamischem** Tarif die Börsen-Markierung von `eedc_preis_rang` (bei dynamischem Tarif seit N-862 —
  vorher keiner, der Vorschlag entstand nie), bei einem Zeitfenster-Tarif die Slots unter dem Stammpreis, bei einem
  **Festpreis** keiner — dort entsteht kein Vorschlag. Die Kosten sind immer die der Bezugspreis-Reihe (dynamisch: Börse plus
  Aufschlag). Bis 4.3.7 übersprang die Paarung einen Bedarf, sobald die billigste günstige Stunde — etwa morgen früh — nach
  ihm lag (N-860). **Benannte Grenze:** der freie Platz zählt als eine Summe über den ganzen Horizont; Laden, Entladen und
  erneutes Laden im Verlauf werden nicht nachgerechnet.
* **Code-Ort je Phase (RF-51):** `_bezugspreis_jetzt` (Bezugspreis, Vergütung; Formeltext `_bezug_berechnung`) ·
  `_eigenverbrauchswert` · `_speicher_kosten` (η Anlage, Speicherstrom, Netzladen) · `_speicher_reichweite` (leer um,
  reicht bis Mitternacht) · `_abregelung_und_51`. Anwender-Wortlaut und Attribute:
  [SENSOR-REFERENZ §11](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha).

#### Überschuss-Sensoren und Netzbezugs-Spitze des HA-Exports am Tageswechsel (E1/E2/E5, N-864, 11.12.2026)

Rechenort `api/routes/ha_export/anlage_steuerung.py` (`_ueberschuss_heute`, `_letzte_stunde_ueber_mitternacht`,
`steuerungs_sensoren`). **Eine Lesestelle für Sicht und Sensor (R-T2):** «Überschuss heute» (`eedc_ueberschuss_heute_kwh`,
Attribut `defizit_heute_kwh`) ist die Zahl von *Cockpit → Tag* — `services/energie_profil/tage_werte.py::
ueberschuss_defizit_der_tage_werte` bildet dieselbe Tagesbilanz wie `baue_tage_werte` (ohne Tarife, Geld- und
Zusatzspalten, die Überschuss und Defizit nicht berühren) und wendet dieselbe Spalten-Regel an
(`ueberschuss_defizit_der_bilanz`: nur mit PV **und** Verbrauch und rechenbarer Stundenpaarung). Bis 11.12.2026 las der
Sensor vor dem Kanal-Tag die Tageszeile (`kanal_stunden.ueberschuss_defizit_der_tage`), und die speicherte bis 18.12.2026 einen
Tagesüberschuss von 0 als leer (`aggregator.nur_positiv`; seitdem 0, Abschnitt «Eine gerechnete 0 ist 0» bei den Tageswerten): nachts fehlte der Sensor bis 02:10 (70 Minuten Schreibverzug),
an einem Tag, der den ganzen Tag nach der älteren Tagesart gelesen wird, den ganzen Tag (Kopie r28: fehlte bei 58,2 kWh in
der Sicht). Die Regel der HA-Bauform S5 «an einem Bestandstag die Tageszeile» gilt für den Sensor nicht mehr; wo eine
Tageszeile einen anderen Überschuss trägt als die Summe der Stunden, zeigt der Sensor die Summe wie die Sicht.

**Der Tageswechsel ist kein Grund für «unbekannt» (R-T1):**
```
Überschuss heute    = 0, Defizit 0, stand «00:00»   wenn keine Stunde von heute eine Bilanz-Menge trägt UND
                                                    die Vortagszeile der Sicht einen Überschuss-Wert hat
                    = Zahl von Cockpit → Tag        sonst (ohne Wert kein Sensor)
Überschuss jetzt    = letzte Stunde von heute mit Überschuss oder Defizit;
  und «verfügbar»     ohne sie die letzte solche Stunde des Vortags (Lesestelle stunden_der_tage)
                      — an einem Kanal-Tag um 00:00:05 die Stunde 22–23, ab dem Stundenlauf 00:05 die Stunde 23–24;
                      an einem Bestandstag 23–24, sobald ihre Stundenzeile einen Wert trägt (15-Minuten-Lauf
                      bzw. Vortags-Abschluss 00:15)
```
```
Netzbezugs-Spitze   = 0                             wenn die Tageszeile von heute keine Spitze trägt UND die des
  heute                                             Vortags eine (Abfrage beider Tageszeilen in _lade_tagesprofil)
                    = Spitze der Tageszeile         sonst (ohne Wert kein Sensor)
```
Die 0 der Spitze entsteht nur im Sensor; die Tageszeile speichert weiter keine 0 als Spitze (`aggregator.py`: dort wäre sie
eine Behauptung). **Benannte Grenze:** liefert die Leistungsmessung an einem Tag keinen Wert, bleibt die 0 den ganzen Tag
stehen (wie «Überschuss heute» bei stillstehenden Zählern). Eine Anlage ohne Messung am Vortag bekommt keine 0 und kein
«jetzt». Fehlen am Vorabend Stunden (Ausfall), zeigt «jetzt» über Mitternacht die letzte gemessene Stunde, auch wenn sie
mehrere Stunden alt ist (Attribute `stunde_von`/`stunde_bis` nennen sie). **Bleiben leer bis zum ersten Wert (R-T3, am Code
begründet):** Prognose-Abweichung heute (bis zur ersten gemessenen Stunde mit Sonnenprognose ist das Soll 0; ohne PV-Wert
von heute gibt es kein IST und keine Abweichung, Etappe 1, Lauf 9), PV-Prognose
in 3 Tagen (bis die Prognose den Tag enthält). **Prognose-Abweichung auffällig** steht in der Zeit mit Soll 0 auf AUS mit
`grund` und `sonnenstunden_bisher` 0 — dieselbe Regel wie bis zur dritten Sonnenstunde (Entscheid Gernot 11.12.2026;
`anlage_steuerung._abweichungs_ampel` → `_auffaellig_anhaengen`); nur mit Schwelle (aus den Day-Ahead-Profilen, Stand «Vortag») und nur, wenn
das Stundenprofil für heute eine Stunde über 0 trägt — ohne Stundenprofil (alle Slots 0) fehlen beide Sensoren. Anwender-Wortlaut:
[SENSOR-REFERENZ, Steuerungshilfen](SENSOR-REFERENZ.md#steuerungshilfen--die-gruppe-für-automationen-neu).

#### Welche Stunde gilt — Ladestand, Preis und Menge (N-387, 2026-09-23)

Eine Stundenzeile trägt **zwei Uhren** (SoT `core/berechnungen/slot_konvention.py`): die
`*_kw`-Spalten meinen das Intervall **vor** ihrer Stunde (`[s-1, s)`, Backward-Konvention #144),
`soc_prozent`, `strompreis_cent` und `boersenpreis_cent` dagegen das Intervall **ab** ihrer Stunde
(`[s, s+1)`) — so liefert Home Assistant sie. **Wer beide Hälften verrechnet, nimmt den
Ladestand bzw. Preis deshalb aus der Zeile davor** (über die Tagesgrenze: aus der Zeile 23 des
Vortags). Der eine Ort dafür ist `slot_konvention.forward_werte_je_backward_zeile`.

Das betrifft sichtbar:

* **Speicher-Potential** — „Überschuss bei vollem Speicher" und „Fehlmenge bei leerem Speicher" paaren den
  Ladestand der Zeile davor mit der Menge der Stunde; ohne die Umkehr läge das Fenster eine Stunde zu früh (es zählte
  die Einspeisung der Stunde **vor** dem Vollwerden und den Netzbezug der Stunde, in der er erst leerlief).
* **Effektiver Ladepreis und Entladewert** — die Netzladung einer Stunde zahlt den Preis ihrer eigenen Stunde, nicht den
  der Nachbarstunde. Bei einem **Festpreis** ändert das nichts (jede Stunde derselbe Preis); bei einem
  dynamischen Tarif ist es die volle Differenz zweier Nachbarstunden.
* **Tageskosten, Monats-Ø-Preis und Eigenverbrauchs-Ersparnis** der Flex-Kaskade
  ([KONZEPT-FLEX-TARIFE §2](KONZEPT-FLEX-TARIFE.md)) sowie der **§51-Einspeiseerlös**.
* **Die Stundenliste des Tagesdetails** (`GET /energie-profil/{id}/stunden`, N-553): Sie zeigt
  keine Rechnung, aber dieselbe Zeile — sie trägt den Ladestand zur Stunde ihrer Zeile, die Spalte „SoC" in
  *Cockpit → Tag → Stundenwerte* steht also neben dem Batteriefluss derselben Stunde.

> ⭐ **„Stand am Tagesende" ist eine andere Frage und hat deshalb eine eigene Größe** (N-553).
> Die Kachel *Ladestand* im Speicher-Block fragt „wie voll war der Speicher **zuletzt**", nicht
> „welcher Stand gehört zu dieser Stunde". Der jüngste Messwert wandert durch die Paarung aus dem
> Tagesraster (sein Intervall `[23, 24)` liegt backward schon im Folgetag), und am **laufenden**
> Tag wäre die Kachel damit eine Stunde älter geworden. Die Antwort führt ihn deshalb ungepaart
> als `soc_zuletzt_prozent` mit. **Spanne** (min/max) ist gegen die Zuordnung unempfindlich und
> kommt aus der Liste.

> ⛔ **Zwei Stellen paaren bewusst OHNE diese Umkehr, beide gemessen.**
> (1) Der **Wirkungsgrad am Periodenrand** (`speicher_wirtschaftlichkeit._lese_soc_am_periodenrand`)
> stellt SoC-Randzeilen gegen **Monatsintegrale**: Zeile 0 liegt ½ h nach dem Periodenbeginn,
> Zeile 23 ½ h vor dem Ende — symmetrisch; die Vorzeile machte daraus 1½ h und wäre schlechter.
> (2) Die **Sizing-Kalibrierung** (`speicher_sizing_service._als_sizing_stunde`) bildet eine
> *Differenz zweier Stundenmittel*, keine Paarung: sie stellt den Hub dem *Mittel der zwei angrenzenden
> Stundenmengen* gegenüber (N-552, nächster Abschnitt) — eine Verschiebung des Ladestands bräche das.

#### Wie die Sizing-Kalibrierung Kapazität und Wirkungsgrad misst (N-552, 23.09.2026)

Der *Größerer Speicher?*-Simulator braucht die **tatsächlich nutzbare** Kapazität und den
Roundtrip-Wirkungsgrad. eedc misst beides aus der Bewegung des Ladestands: Wo der Speicher in einer
Stunde deutlich lädt oder entlädt, wird der Hub des Ladestands gegen die bewegte Energie gestellt.

Beide Ladestände sind **Stundenmittel**. Ihre Differenz beschreibt deshalb den Fluss zwischen den
**Mitten** der beiden Stunden, also je zur Hälfte zwei Wanduhr-Stunden — und genau diese zwei
halben Stunden stellt eedc dem Hub gegenüber (N-552: `½ (b_s + b_{s+1})` bei heutigen Zeilen,
`½ (b_{s−1} + b_s)` bei Altbestand vor dem 04.06.2026, entschieden je Zeile an ihrer
Aggregationszeit). Läuft die eine Hälfte in die andere Richtung als die zweite, zählt der Hub nicht:
dann mischt er zwei Wirkungsgrade.

Die Formel ist an einem echten Jahr gemessen (Korrelation des Hubs 0,98 gegen 0,95 der Einzelstunde). Die
nutzbare Kapazität hängt am Median der selteneren Entladestunden und kann zwischen Zeiträumen
um einige Zehntel Kilowattstunden schwanken. Die Mindestschwelle ist 10 Prozentpunkte Hub
(`MIN_SOC_HUB_PROZENTPUNKTE`): eine höhere halbierte die Entladestunden und ließe Anlagen mit weniger Daten auf die
gepflegten Werte zurückfallen.

> ⛔ **Die Umkehr gilt nicht rückwirkend für jede gespeicherte Zeile.** Zeilen, die der HA-Stundenpfad vor dem
> **04.06.2026** aggregiert hat, tragen ihre Energiemengen *forward* beschriftet — auf ihnen ist die Paarung innerhalb
> **derselben** Zeile die richtige. eedc
> entscheidet das je Zeile an ihrer **Aggregationszeit** (`created_at`, Grenze
> `slot_konvention.SLOT_PAARUNG_VORZEILE_AB`), nicht an ihrem Datum. **Reparaturweg: neu
> aggregieren stellt einen alten Tag um** — `aggregate_day` löscht den Tag und schreibt ihn neu,
> die Zeilen tragen danach die heutige Konvention und werden auch so gepaart.

#### Brutto oder netto — wann welche Kapazität gilt

Ein Speicher trägt zwei Kapazitäten, beide im Formular. Die Trennlinie läuft **nicht** zwischen
„genau" und „ungefähr", sondern zwischen zwei Fragen:

| Frage | Kapazität | Warum | Stellen |
| --- | --- | --- | --- |
| **Wie oft wurde der Speicher umgeschlagen?** | **brutto** (`kapazitaet_kwh`) | Bezugsgröße der Hersteller-Garantie; ein Nenner, der am Pflegezustand hängt, macht dieselbe Anlage unvergleichbar | Vollzyklen (alle Sichten), graue Last, Community-Datensatz, Anzeige/Beschreibung der Komponente |
| **Wie viel Energie geht durch den Speicher?** | **netto** (`nutzbare_kapazitaet_kwh`, still auf brutto zurückfallend) | Simuliert bzw. prognostiziert wird eine *durchgefahrene Menge* — und durch den Speicher geht nur der nutzbare Hub | Tages-Vorschau „Speicher voll um …" (Planungs-Tab **und** HA-Sensor `eedc_speicher_voll_um`), Wirtschaftlichkeits-**Prognose** ohne IST-Aggregat, η-SoC-Delta |

> ⚑ **Der Wirkungsgrad gehört dazu (N-238).** Die Tages-Vorschau rechnet den Ladeweg mit Verlust — verlustfrei
> läge „Speicher voll um" systematisch **vor** der tatsächlichen Uhrzeit. Kapazität **und** Wirkungsgrad kommen aus
> **einem** Helper (`aggregiere_speicher_basis`: Kapazität summiert, Wirkungsgrad als **Minimum** —
> eine Kette ist nicht besser als ihr schwächstes Glied); der HA-Sensor und die Kachel lesen
> dieselbe Regel, statt sie zweimal zu bilden. Die Verluste sitzen ganz auf der **Ladeseite**, weil
> die übergebene Kapazität die abgabefähige Menge ist — sie zusätzlich beim Entladen anzusetzen wäre
> Doppelzählung (dieselbe Konvention wie `core/berechnungen/speicher_sizing.py`).
>
> ⚑ **Welche Geräte in den Helper gehen, entscheidet der Aufrufer — und für die beiden
> Planungs-Sichten sind es nur die HEUTE laufenden (N-546).** `Sizing` und `Speicher-Potential` nehmen die
> Investitionen vom Typ Speicher mit `aktiv` und ohne Stilllegung vor heute; ein abgelöstes Gerät höbe sonst die
> Kapazität, senkte über das **Minimum** den Wirkungsgrad und verschöbe die Leer-Schwelle (beide Summen gehen ein).
> Stichtag ist `date.today()` und nicht das Fenster-Ende: beide Sichten fragen nach vorn, wie
> der Tarif im Docstring von `speicher_sizing_service.py`.
>
> ⚠ **Die gepflegte Kapazität bleibt maßgeblich und wird NICHT durch die gemessene ersetzt**
> (Entscheid Gernot). Sie trägt eine **Absicht**: es gibt Anwender, die ihren Speicher
> bewusst nicht auf 100 % laden, und für die wäre eine Korrektur nach unten falsch — sie wollen
> wissen, wann *ihr* Ziel erreicht ist. Der Sizing-Block weist die gemessene Größe stattdessen
> **daneben** aus und trennt die zwei Ursachen einer Lücke (Ladegrenze ⟷ Ladeverlust) über den
> tatsächlich genutzten Ladestands-Bereich (`messe_soc_nutzung`).

> ⚑ **Das Netto-Feld trägt eine dritte Aussage: die Entlade-Untergrenze (#379).**
> Aus dem Verhältnis beider Kapazitäten leitet `core/berechnungen/speicher_potential.py::
> leer_schwelle_prozent` ab, ab welchem Ladestand *dieser* Speicher nichts mehr abgibt —
> `(1 − netto ÷ brutto) × 100`, bei 24 von 30 kWh also 20 %. Eine feste Schwelle verfehlt jede eigene Untergrenze:
> ein Speicher, der sie nie erreicht, liefe nie „leer", und das *Nutzbare Zusatzpotential* wäre **strukturell 0** —
> die Sicht behauptete „ein größerer Speicher hätte nichts gebracht", ohne es messen zu können.
>
> Drei Festlegungen gehören dazu, jede aus einer Messung:
>
> * **Aufschlag von 3 Prozentpunkten** (`SOC_LEER_TOLERANZ_PP`): Wechselrichter schalten mit Puffer ab, der SoC kommt
>   in ganzen Prozent, und diese Auswertung liest Stundenmittel — ohne Aufschlag träfe die Schwelle die eingestellte
>   Untergrenze knapp nicht.
> * **Deckel bei 50 %** (`SOC_LEER_MAX_PROZENT`) gegen die N-235-Klasse: „1 kWh nutzbar von 30"
>   ergäbe sonst 96,7 % und ließe den Speicher fast immer als leer gelten — die Kennzahl fiele zu
>   **hoch** aus, also in die Gegenrichtung der Deckelung.
> * **Die Reserve sitzt unten.** Bei Heimspeichern der Normalfall; die Oberseite deckt
>   `SOC_VOLL_PROZENT` ab, und eine gewollte *Lade*-Grenze erkennt `messe_soc_nutzung` an den Daten.
>   ⛔ **Die Annahme hat einen Preis:** trifft sie nicht zu, fällt die Schwelle zu hoch aus — und die Kennzahl damit
>   zu **hoch**, nicht konservativ; `berechne_zusatzpotential` zählt dann mehr Netzbezug in die Fehlmenge. Das trifft
>   jede obere Ladegrenze (Fahrweise 10/90): `nutzbare_kapazitaet_kwh` meint vertraglich den **ganzen** fahrbaren
>   SoC-Hub, wer so pflegt, pflegt korrekt und bekommt trotzdem die zu hohe Untergrenze. **Gebaut ist kein zweites
>   Feld** (Entscheid Gernot 15.08.), sondern der Hinweis auf die Annahme an beiden Anzeigen: im Speicher-Formular beim
>   Eintippen und im Block *Größerer Speicher?* (#379).
>
> ⚠ **Ohne gepflegte nutzbare Kapazität gilt die feste Schwelle 5 %** (`SOC_LEER_PROZENT`) — die abgeleitete Schwelle
> erreicht nur Anlagen mit gepflegtem Netto-Feld.
>
> ⚑ **Und die Umkehrung gehört dazu (N-254):** Ohne gepflegte nutzbare Kapazität ist „der Speicher
> wurde nie leer" **zweideutig** — er kann groß genug sein (dann hätte mehr Kapazität nichts
> gebracht) oder an einer Untergrenze hängen (dann hätte sie geholfen). Zwei Ursachen,
> **entgegengesetzte** Antworten, und eedc kann sie ohne die Pflege nicht trennen.
> `boden_nie_erreicht(soc_min, schwelle, schwelle_ist_abgeleitet)` erkennt genau diesen Zustand;
> die Sicht sagt dann „nicht beurteilbar" und die Kachel zeigt **„—" statt 0** — dieselbe Doktrin
> wie „nicht gemessen statt 0".
>
> ⚠ **Die Regel hängt an der Pflege, nicht am Abstand allein** — sonst verlöre auch der Fall seine
> Aussage, für den die Kennzahl gebaut wurde. Ist die Schwelle abgeleitet, kennt eedc die Untergrenze, und ein
> Speicher, der sie nicht erreicht, war wirklich groß genug. Wer seinen Boden real berührt, bekommt die klare
> Aussage ebenfalls.
>
> ⚠ **Die Schwelle gilt im ganzen Speicher-Hub, nicht nur in Phase 2.** `speicher_sizing.py` importiert
> `SOC_VOLL_PROZENT`/`SOC_LEER_PROZENT` aus `speicher_potential.py` — Import statt Kopie: bei einer Kopie hätte ein
> `==`-Test nie angeschlagen, solange beide Werte gleich sind.

**SoT netto (A31-2):** `core/investition_kennwerte.py::get_speicher_nutzbare_kapazitaet_kwh` —
netto, sonst brutto, sonst `None`. Der Brutto-Fallback ist **still** (Entscheidung **E17**): kein
Hinweis, keine Kennzeichnung, **kein P4-Fall**. Der Brutto-Wert ist nicht *unvollständig*, er ist die
andere gültige Lesart derselben Größe; netto wirkt deshalb nur, wo das optionale Feld gepflegt ist.
Die Leserichtung geht nur netto → brutto und
**nie** zurück — ein Brutto-Helper mit Netto-Fallback wäre genau die Verwechslung, die die Vollzyklen
wieder vom Pflegezustand abhängig machte.

**Nebenwirkung der Vorschau, die dazugehört:** dieselbe Simulation liefert auch Einspeisung,
Eigenverbrauch und Autarkie des Vorschautags (die Σ-Zeile «Netto» der Tabelle ist `netto_summe_kwh` = PV-Summe − Verbrauchssumme der
Antwort, `kennzahlen.netto_kwh` — Überschuss +, Defizit −, vor dem Speicher; seit Päckchen Z-Client, vorher im Client). Ein kleinerer Puffer nimmt weniger Überschuss auf —
mehr geht ins Netz, die Autarkie sinkt, „Speicher voll" kommt früher (in Stundenauflösung nicht an jedem Tag
sichtbar). Der **Eigenverbrauch** (Direktverbrauch + Entladung, N-635) sinkt nur, wenn der kleinere Speicher den Abend
nicht mehr trägt; trägt er ihn, bleibt er gleich.

**Woher die Kapazität kommt (SoT A31-1):** `core/investition_kennwerte.py::get_speicher_kapazitaet_kwh`
— brutto (`kapazitaet_kwh`), nur aus dem `parameter`-JSON, **ohne Default**. Ist nichts gepflegt,
liefert er `None`, und der Aufrufer entscheidet (summieren mit `or 0`, Zahl unterdrücken, Rechnung
auslassen); eine Zahl erfindet er nicht — kein stilles „10 kWh" mit Vollzyklen und Jahres-Ersparnis daraus
(Entscheidung **E16**, ADR-002/P3-a, **N127**). Der fehlende Wert wird stattdessen ausgewiesen —
Daten-Checker („Kapazität (kWh) fehlt") und die Antwort selbst (`kapazitaet_fehlt` + Hinweis, P4).

> **Abgrenzung „SoC-Hübe"** (`TagesZusammenfassung.batterie_vollzyklen` = ΣΔSoC ÷ 200): eine andere
> Kennzahl, die reale Lade-Hübe misst und damit als einzige eine 10/90-Fahrweise abbildet (ein voller
> Hub = 160 pp = 0,8). Sie ist ein Bestandsmaß, hängt an einem SoC-Sensor und ist **kein** Ersatz für
> die Vollzyklen. Sichtbar in der Energieprofil-Tagestabelle unter diesem Namen.

> eedc kennt und braucht keinen Ziel-SOC: Vollzyklen und Wirkungsgrad kommen aus **gemessenen**
> Lade-/Entlademengen. Eine Annahme steckt nur in der Wirtschaftlichkeits-**Prognose**
> (250 Vollzyklen × nutzbare Kapazität, `SPEICHER_ZYKLEN_PRO_JAHR`), die vor dem Vorliegen von
> Messdaten greift, sowie in der Tages-**Vorschau** („Speicher voll um …",
> `core/berechnungen/speicher_simulation.py`) über die nutzbare Kapazität — beide netto mit Brutto-Rückfall
> (`get_speicher_nutzbare_kapazitaet_kwh`, Tabelle oben; ADR-002 P3-a). **Die Vollzyklen bleiben bewusst brutto.**

#### Round-Trip-Wirkungsgrad (η) — SoC-korrigiert, nicht roh

**Funktion:** `services/speicher_wirtschaftlichkeit.py::berechne_ist_wirkungsgrad`
**Verwendet in:** Cockpit → Monat, Komponenten-Hub, ROI-Analyse

η ist **kein** einfacher Quotient über einen Zeitraum. Ladung und Entladung sind
*Flüsse*, der Speicher ist ein *Bestand*: Was am Periodenende im Akku steht, wird
erst danach entladen. Über eine Monatsgrenze verrutscht dadurch Energie, und der
rohe Quotient zappelt — er kann 100 % überschreiten oder zu niedrig ausfallen.

Zwei Pfade, in dieser Reihenfolge:

| Lage | Rechnung | `quelle` |
| --- | --- | --- |
| Fenster ≥ `WIRKUNGSGRAD_FENSTER_MONATE_MIN` (6) | `entladung ÷ ladung` — ΔSoC mittelt sich aus | `fenster_lang` |
| Kurzes Fenster, SoC am Rand bekannt | `(entladung + ΔSoC_kwh) ÷ ladung`, geklemmt auf 0…100 % | `soc_korrigiert` |
| Kurzes Fenster, **kein** SoC | roher Quotient, **nur wenn ≤ 100 %** | `roh-unkorrigiert` |
| sonst | kein Wert, Grund steht an der Kachel (P4) | `fenster-zu-kurz` |

> **Warum der rohe Wert nicht einfach verworfen wird:** Die meisten Anlagen haben
> keinen SoC-Sensor. Ihn zu unterdrücken hieße, für sie **dauerhaft** „—"
> anzuzeigen — P4 verlangt „sagen, was man weiß und wie sicher", nicht Schweigen.
> Deshalb wird er ausgewiesen **und gekennzeichnet**. Unterdrückt wird nur, was
> nachweislich falsch ist: über 100 % kann kein Speicher.

> **In *Cockpit → Monat*** (`aktueller_monat/komponenten.py::_speicher_detail`) wird die Funktion für den Kalendermonat
> gerufen (`fenster_monate=1`, nie das lange Fenster), nur mit Ladung **und** Entladung > 0. Liefert sie keinen Wert
> (kein SoC am Rand), steht der rohe Quotient, wenn er ≤ 100 % ist (`roh-unkorrigiert`); schlägt die Ermittlung fehl,
> gibt es **keinen** rohen Rückfall, sondern den Grund `nicht-ermittelbar`. `speicher_soc_drift_flag` heißt
> „kein belastbarer η" (F-22, Probe `test_rf47_aktueller_monat_phasen.py`).

> **IST-Aggregat über Monate mit Wert (21.12.2026, Harte Regel «Zähler und HA-Parität» Nr. 6).** Die Faltung
> `core/berechnungen/speicher_wirtschaftlichkeit.py::_aggregiere` (hinter `aggregiere_speicher_ist` und
> `speicher_ist_mit_grund`) rechnet Entladung und Netzladung über die Monate hoch, deren Zeile eine Entladung trägt
> (auch 0: `jahres_faktor = 12 ÷ Monate mit Entladung`), die Ladung über die Monate mit Ladung (eigener Faktor). Unter
> `SPEICHER_IST_MIN_MONATE` Monaten mit Entladung gilt `keine-entladung`. Trägt eine Zeile keine Ladung oder keine
> Entladung, ist `SpeicherIstAggregat.unvollstaendig` gesetzt, und `wirkungsgrad_ist_fuer_speicher_mit_grund` gibt
> `(None, "monat-ohne-wert")` — eine Quote aus Summen über verschiedene Monate hat keinen Wert. Trägt jede Zeile beide,
> ist das Ergebnis bitgleich zur Faltung davor (bis dahin zählte ein Monat ohne Wert mit `or 0` als 0). Im
> **Speicher-Hub** (`investitionen/dashboard_speicher.py::_speicher_dashboard`) rechnen bei einer solchen Zeile
> `ersparnis_euro`, `pv_anteil_euro` und `arbitrage_gewinn_euro` mit Entladung, Netzladung und Wirkungsgrad der Monate
> mit Ladung UND Entladung (`speicher_paar_summen`, seit 22.12.2026; vorher ohne Wert), `ist_wirkungsgrad_prozent` wie
> der HA-Sensor über `wirkungsgrad_ist_fuer_speicher`; ohne einen Paar-Monat haben die Euro keinen Wert; die Mengen
> bleiben Summen der vorhandenen Werte, `zusammenfassung.unvollstaendig` und `jahresbilanz[].unvollstaendig` sagen es,
> `datenlage_verweise` bzw. `jahresbilanz[].verweise` tragen das Symbol «siehe Daten-Checker», wo
> `geraet_feld_fehlt_monate` (Ladung) oder `md_geraet_entladung_fehlt` (Entladung bei Ladung > 0) den Monat nennt.
> Ein Monat, für den der Checker eine Zeile des Speichers erwartet (`daten_checker/_helpers.py::erwartete_monate`: jede
> Monatszeile der Anlage ab der Anschaffung, nur für heute aktive Geräte) und keine findet, zählt im Hub als Monat ohne
> Ladung und ohne Entladung (`_monate_ohne_zeile`): `unvollstaendig`, er zählt in Euro und Wirkungsgrad nicht, der gleitende
> Wirkungsgrad hat für jedes Fenster mit ihm keinen Wert; `monatsreihe` trägt ihn nicht (keine Zeile mit 0),
> `jahresbilanz[]` markiert sein Jahr. Die Monate des Symbols zur Ladung sind dieselbe Menge wie die des Befunds.
> `_aggregiere` bekommt weiter nur die vorhandenen Zeilen: für den HA-Sensor (`wirkungsgrad_messung`) setzt ein solcher
> Monat `unvollstaendig` nicht (siehe docs/HA-PARITAET.md, Zeile «Speicher-Hub, Ersparnis in Euro»). Der
> **PDF-Jahresbericht** rechnet den Wirkungsgrad seines Abschnitts Batteriespeicher über dieselben Paar-Monate der
> Monats-Fakten (`monats_fakten/ableitungen.py::speicher_paar_der_fakten`, Marken «speicher_ladung»/«speicher_entladung»)
> und trägt `speicher.unvollstaendig`, wenn ein Monat eines aktiven Speichers nicht zählt.

> **Der Layer-SoT `speicher_effizienz_prozent` klemmt bewusst NICHT**
> („Diagnose statt stillem Cap"). Die Diagnose ist der Daten-Checker: meldet ein
> Speicher **kumulativ** mehr Entladung als Ladung, ist das kein Carry-over mehr,
> sondern ein Erfassungsfehler — meist `ladung_kwh` als reine PV-Ladung gepflegt
> (#281). `ladung_netz_kwh` ⊆ `ladung_kwh` ist Vertrag, kein zweiter Posten.

**Speicher-Bilanz (Päckchen BB, 9.11.2026)** — Layer `core/berechnungen/speicher_bilanz.py`; bis dahin rechnete der Client sie
an acht Stellen. Die Antworten tragen das Ergebnis als Feld, der Client zeigt:

| Größe | Formel | Feld (Antwort) |
| --- | --- | --- |
| Bilanz | Entladung − Ladung (negativ ist der Normalfall) | `speicher_bilanz_kwh` — *Cockpit → Monat/Jahr* (`computed_field` an `AktuellerMonatResponse`: Monat, Jahr-Kopf, Jahr-Monate), *Cockpit → Tag* (`tag-detail`) |
| Wirkungsverluste € | Verlust × PV-Anteil × Einspeisepreis ÷ 100 + Verlust × Netz-Anteil × Bezugspreis ÷ 100; nur bei Ladung > Entladung und mit Einspeise- oder Tarif-Bezugspreis; Bezugspreis = Ø-Bezugspreis des Monats, sonst Tarif (am Tag: Preis des Tages); Netz-Anteil = Netzladung ÷ Ladung, auf 1 gekappt (`speicher_netzladung_anteil_gekappt`, N-444/K2) | `speicher_wirkungsverluste_euro` mit den Teilen `speicher_verlust_pv_kwh` / `speicher_verlust_netz_kwh`, `speicher_netzladung_anteil_prozent` — dieselben Antworten |
| Verlust | Ladung − Entladung, nie < 0 | `speicher_verlust_kwh` (Monat/Jahr), `jahresbilanz[].verlust_kwh` (Speicher-Hub, Σ der `monatsreihe` je Jahr; trägt ein Monat des Jahres keine Ladung oder keine Entladung, kein Wert — Differenz mit fehlendem Eingang, HA-PARITAET HP-2) |
| Verlust (Hub-Kachel) | Ladung − Entladung **ungeklemmt** aus den gerundeten Summen (bei vertauschten Zählern negativ, daneben der Hinweis «Durchsatz inkonsistent») | `dashboard/speicher.zusammenfassung.verlust_kwh` |
| PV-Ladung (Hub) | Ladung − Netzladung | `zusammenfassung.pv_ladung_kwh` (die Monatsreihe klemmt je Monat auf 0) |
| Netzladung-Kosten (Hub) | Netzladung × Ø-Ladepreis ÷ 100 (`effektiver_ladepreis_cent`, sonst `arbitrage_avg_preis_cent`; ohne Preis kein Wert) | `zusammenfassung.netzladung_kosten_euro` (Layer `speicher_wirtschaftlichkeit.netzladung_kosten_euro`) |
| Solar-Anteil der Ladung | max(0, Ladung − Netzladung) ÷ Ladung × 100; ohne erfasste Netzladung kein Wert (P4) | `speicher_solaranteil_prozent` — Speicher-Tabelle in *Cockpit → Jahr*; die Fußzeile liest den Jahr-Kopf und zeigt «—», solange im Jahr keine Netzladung erfasst ist; im Jahr paarweise über die Monate, die Ladung **und** Netzladung tragen (`speicher_solaranteil_ladung_kwh`/`…_netzladung_kwh`/`…_fenster` aus `ergebnis._falte_speicher`, Etappe 1, Lauf 11), kein Monat mit beiden ⇒ «—» |
| Monate ohne Wert (Jahr) | Monate des Jahres mit Speicher in Betrieb, die weder Ladung noch Entladung tragen | `speicher_monate_ohne_wert` (Jahr-Kopf, `jahres_aggregat.baue_jahr`); über 0 heißen Ladung, Entladung, Vollzyklen und Ersparnis der Fußzeile «unvollständig» (Etappe 1, Lauf 11) |

Am Tag kommen Ladung und Entladung aus der Tag-Zeile von `tage-werte` (`baue_tage_werte` für genau diesen Tag, Phase
`tag.py::_speicher_und_soll`) — dieselbe Zeile, die die Sicht anzeigt. Proben: `test_bb_speicher_tag_felder.py` (Layer bitgleich
zur früheren Client-Formel), Vitest `bbSpeicherBackendFelder.test.tsx`.

### 3.4 E-Auto-Einsparung

**Funktion:** `berechne_eauto_einsparung()` in `core/calculations.py`
**Verwendet in:** ROI-Dashboard (`GET /api/investitionen/roi/{anlage_id}`, Paket `api/routes/investitionen/`; Aufruf in
`roi_standalone.py::_eauto_bewertung`)

#### Eingabefelder

Die Monats-Messgrößen des E-Autos (Kilometer, Ladung, Fahrverbrauch, V2H) stehen in der
[Übersicht der Größen §1](UEBERSICHT-GROESSEN.md#1-eingabefelder) und in der
[Sensor-Referenz §5](SENSOR-REFERENZ.md#5-e-auto); Kilometer, V2H und Ladevorgänge des Monats stehen unten. Diese
Prognose liest die Investitions-Parameter (`core/investition_parameter.py`, `PARAM_E_AUTO_DEFAULTS`):

| Feld | Quelle |
|------|--------|
| `jahresfahrleistung_km` | `Investition.parameter` (Default: 15000) |
| `verbrauch_kwh_100km` | `Investition.parameter` (Default: 18) |
| `pv_ladeanteil_prozent` | `Investition.parameter` (Default: 60) — im Formular **nicht vorbelegt** (N-572): ein geleertes Feld bleibt leer, dann gilt der gemessene IST-Anteil (nur Monate mit PV-Wert, N-878), ohne einen solchen Monat 60 (s. N-188 unten) |
| `benzinpreis_euro` | `Investition.parameter` (Default: 1,65) — im Formular **nicht vorbelegt** (N-572): ein geleertes Feld bleibt leer, dann gilt der Kraftstoffpreis der Monatsdaten, ohne ihn 1,65 |
| `vergleich_verbrauch_l_100km` | `Investition.parameter` (Default: 7,5) — der **fiktive** Vergleichs-Benziner |
| `v2h_faehig` | `Investition.parameter` (Default: false) |
| `v2h_entladung_kwh_jahr` | `Investition.parameter` — ohne Wert rechnet die ROI-Prognose mit 0 (`roi_standalone.py::_eauto_bewertung`) |
| `v2h_entlade_preis_cent` | `Investition.parameter` — **kein Default**; der Override zu `V2H_Preis` (Formeln unten) |
| `fahrzeugart` | `Investition.parameter` — `elektroauto` (Vorgabe, auch ohne Schlüssel) · `plug_in_hybrid` · `gastfahrzeug` (E-15); Lese-Funktion `investition_parameter.fahrzeugart` |
| `km_bestaetigt_ab` | `Investition.parameter` — nur am bestehenden Plug-in-Hybrid: `"offen"` oder `"JJJJ-MM"` (E-19 Satz 4, s. „Plug-in-Hybrid" unten) |
| `eigener_verbrauch_l_100km` | `Investition.parameter` — rechnet seit E-16 nicht mehr; erkennt beim Start einen bestehenden Plug-in-Hybrid |
| `elektrischer_fahranteil_prozent` | `Investition.parameter` — rechnet seit E-16 nicht mehr; bleibt gespeichert |

> Die Altnamen `km_jahr`, `pv_anteil_prozent`, `benzin_verbrauch_liter_100km` und `nutzt_v2h` übersetzt
> `LEGACY_PARAM_KEYS` in `core/investition_parameter.py` auf die Schlüssel der Tabelle.

#### Formeln

```
km                   = jahresfahrleistung_km   (beim Plug-in-Hybrid die elektrische Fahrleistung; leer ⇒ keine Prognose
                                                und keine ROI-Zahl für dieses Auto, E-19 Satz 6; Gastfahrzeug: keine)

Strom_Bedarf         = km * Verbrauch_kWh_100km / 100
PV_Anteil            = pv_ladeanteil_prozent / 100
Netz_Anteil          = 1 - PV_Anteil

Strom_Kosten         = Strom_Bedarf * Netz_Anteil * Strompreis / 100
                     + Strom_Bedarf * PV_Anteil   * EV_Preis   / 100   ← N-672: PV-Ladung ist nicht kostenlos
                       (EV_Preis = der Strompreis, mit dem die ROI-Prognose den Eigenverbrauch bewertet)
Benzin_Verbrauch     = km * Vergleich_L_100km / 100
Benzin_Kosten        = Benzin_Verbrauch * Benzinpreis_EUR

V2H_Einsparung       = V2H_Entladung_kWh * V2H_Preis / 100    (wenn V2H aktiv)
    V2H_Preis        = v2h_entlade_preis_cent                 (Override, optional)
                     = Bezugspreis - Einspeisevergütung       (Normalfall, aus den gepflegten Tarifen)

Jahres-Einsparung    = Benzin_Kosten - Strom_Kosten + V2H_Einsparung

CO2_Verbrenner       = Benzin_Verbrauch * 2.37
CO2_E-Auto           = Strom_Bedarf * 0.38        ← N-672: die GANZE Ladung (die PV-CO₂ schreibt den Eigenverbrauch schon gut)
CO2-Einsparung       = CO2_Verbrenner - CO2_E-Auto
```

#### Kilometer, V2H und Ladevorgänge des Monats

Die IST-Achse liest diese Mengen aus den Monats-Fakten (`EmobFakten`, ohne Dienstwagen):

- **Kilometer** (`EmobFakten.km`): Σ `km_gefahren` der E-Auto-Zeilen des Monats (`monats_fakten/roh.py::_RohMonat._falte_emob`),
  beim Plug-in-Hybrid nur die erfassten (`investition_parameter.km_des_monats`, `monats_fakten/bau.py::_emob_km_der_hybride`;
  nicht erfasst ⇒ `EmobFakten.km_nicht_erfasst`). Ein Gastfahrzeug trägt keine km. Ein Dienstwagen (`ist_dienstlich`) zählt nicht mit — seine Zeile geht in den dienstlichen Zweig (`dienstlich_je_inv`, F-7).
  `EmobFakten.km_je_fahrzeug` ist dieselbe Summe je Fahrzeug (`Investition.id`, nur Zeilen mit km): die Ersparnis je
  Fahrzeug rechnet mit dessen Verbrauchs-Parametern (G20-2). Der HA-Sensor `e_auto_km_gesamt` eines Fahrzeugs summiert
  `km_gefahren` seiner Monatszeilen über die Monate, in denen es aktiv ist (`ha_export/investition_sensoren.py::_emob_summen`).
- **V2H-Entladung** (`EmobFakten.v2h_entladung_kwh`): Σ `v2h_entladung_kwh` der E-Auto-Zeilen ohne Dienstwagen — die
  V2H eines Dienstwagens ist keine eigene Bilanz.
- **Ladevorgänge** (`EmobFakten.ladevorgaenge`): das **Maximum** aus der Summe der privaten Wallbox-Zeilen und der Summe
  der privaten E-Auto-Zeilen (`services/emob_heimladung_phasen.py::_topf_des_monats`, Topf der einen Funktion
  `entscheide_emob_heimladung`), nicht die Summe beider — dieselbe Ladung, an Wallbox und Auto gezählt, wäre sonst doppelt.

Die Werte-Tabelle zeigt beide Zählgrößen im Monat aus diesen Fakten (`monatsdaten_aggregiert.py`: `eauto_km` in
`_zeile_komponenten`, `emob_ladevorgaenge` in `_zeile_emob_zusatz`, dort 0 ⇒ leer); am Tag summiert sie über die privaten,
am Tag aktiven Geräte (`energie_profil/tage_werte_zusatz.py::_emob`): Kilometer aus der Fahrt der E-Autos, Ladevorgänge
als Wechsel des Ladezustands der Wallboxen nach „lädt".

#### Plug-in-Hybrid: elektrisch gefahrene Kilometer (ab E-16)

**Fahrzeugart statt Schätzung (Entscheid Gernot 14./15.12.2026, Fachregeln E-15, E-16, E-19):** Am E-Auto steht der
Parameter `fahrzeugart` (`elektroauto` · `plug_in_hybrid` · `gastfahrzeug`). eedc schätzt beim Plug-in-Hybrid keinen
Fahranteil: `elektrischer_fahranteil_prozent`, der Rückfall «100 % elektrisch», die Ableitung elektrischer km aus
Fahrverbrauch ÷ Verbrauch je 100 km (früher `core/berechnungen/phev_anteil.py`, mit Stufe 2a entfernt), Kraftstoff-
Kosten und fossiles CO₂ des E-Autos sind entfallen. Gespeicherte Parameter bleiben im JSON.

| Lage im Monat | Rechnung |
| --- | --- |
| `km_gefahren` mit Wert (auch 0) | die elektrisch gefahrenen km — Ersparnis, CO₂ und Verbrauch je 100 km wie beim Elektroauto |
| `km_gefahren` fehlt (kein Schlüssel, `None`) | **nicht erfasst**: keine E-Mob-Ersparnis, kein Verbrauch je 100 km; die Ladung bleibt (Heimladung, Strom-CO₂) |
| laufender Monat, Quelle für `km_gefahren` zugeordnet | zählt als Wert (`km_des_monats(..., quelle_zugeordnet=True)`) |
| bestehender Hybrid, `km_bestaetigt_ab = "offen"` | kein Monat erfasst — die alten km stammen vom Gesamt-Kilometerstand |
| `km_bestaetigt_ab = "JJJJ-MM"` | ab diesem Monat erfasst, davor nicht |

Der Rest der Wallbox geht an den Hybrid wie an jedes private Auto (Regel 2 Schritt 3); verteilt wird nach denselben
erfassten km wie oben (`km_der_verteilung`) — ein Monat ohne erfasste km zählt dort 0, die rohen Gesamt-km eines
bestehenden Hybrids zählen auch hier erst ab `km_bestaetigt_ab`. `jahresfahrleistung_km` meint die elektrische Fahrleistung; leer ⇒ keine Prognose und keine ROI-Zahl.
Beim **bestehenden** Hybrid gilt die gespeicherte Jahresfahrleistung ab der Umstellung als elektrische Fahrleistung — ROI
und Prognose rechnen mit ihr sofort weiter (Gernot 15.12.2026: «Sofort weiterrechnen»); passt sie nicht, ändert der
Anwender sie am E-Auto.

**Umstellung beim Start (E-19 Satz 4):** ein E-Auto mit gepflegtem `eigener_verbrauch_l_100km` und ohne `fahrzeugart`
bekommt `fahrzeugart = plug_in_hybrid` und `km_bestaetigt_ab = "offen"` (`core/database.py::_migrate_eauto_fahrzeugart_backfill`,
idempotent). Bestätigt der Anwender die Kilometer (Route `POST /api/investitionen/{id}/km-bestaetigen`) oder ändert er bei
`km_bestaetigt_ab = "offen"` die Zuordnung von «Gefahrene km» (neue oder andere Quelle, «Keine»; Route
`POST /api/datenquellen/{anlage_id}/felder/{field_id}/quelle` und die Übernahme der Energie-Vorschläge,
`datenquellen.py::_km_schwelle_bei_neuer_zuordnung`), zählen sie ab dem laufenden Monat. Eine Schwelle mit Monat ändert
eine neue Zuordnung nicht.

#### Dynamischer Kraftstoffpreis (ab v3.17.0)

In der **Finanz-Prognose** ([Auswertungen → Finanzen](HANDBUCH_BEDIENUNG.md#41-finanzen), Backend `aussichten/finanz_rueckblick.py`) wird die E-Auto-Ersparnis **pro Monat** mit dem echten Kraftstoffpreis berechnet:

```
Für jeden historischen Monat:
  Benzinpreis = Monatsdaten.kraftstoffpreis_euro       (wenn vorhanden)
              ∨ Investition.parameter.benzinpreis_euro  (Fallback statisch)
  Benzin_Kosten_Monat = km_gefahren / 100 * Vergleich_L_100km * Benzinpreis
  Strom_Kosten_Monat  = ladung_netz_kwh * Netzbezug_Preis / 100   # kanonische Heimladungs-Quelle (Wallbox bzw. E-Auto), s. §3.2
                      + ladung_pv_kwh   * EV_Preis        / 100   # N-672: Preis der Eigenverbrauchs-Ersparnis des Monats

Für Jahresprognose (aussichten/finanz_prognose.py):
  Prognose_Benzinpreis = Ø(Monatsdaten.kraftstoffpreis_euro)  (historischer Durchschnitt)
                       ∨ Investition.parameter.benzinpreis_euro  (Fallback)
```

In der **ROI-Sicht** ([Auswertungen → ROI](HANDBUCH_BEDIENUNG.md#42-roi)) rechnet die E-Auto-Zeile mit **einem**
Preis für die Jahres-Prognose, aufgelöst in dieser Rangfolge (`services/eauto_wirtschaftlichkeit.py::resolve_eauto_benzinpreis`,
die Quelle steht im Detail als `benzinpreis_quelle`):

```
Benzinpreis_ROI = Query benzinpreis_euro (Slider)                         → "slider"
                ∨ Investition.parameter.benzinpreis_euro (gepflegt)        → "parameter"
                ∨ letzter Monatsdaten.kraftstoffpreis_euro der Anlage     → "monatsdaten"
                ∨ 1,65 €/L                                                → "default"
```

Die Antwort nennt daneben `benzinpreis_hinweis_euro` = letzter Monatspreis; fehlt er, 1,65 €/L
(`roi_eingaenge.py::_kraftstoffpreise`).

**Datenquelle:** EU Weekly Oil Bulletin (Euro-Super 95, inkl. Steuern, wöchentlich, History seit 2005). Befüllung durch den Scheduler-Job (**täglich 06:00 + Startlauf**), den Reparatur-Pfad „Kraftstoffpreise nachpflegen" oder den Backfill-Endpoint. Fehlt der Monatswert, rechnet die Kette mit dem Investitions-Parameter bzw. 1,65 €/L weiter — der Daten-Checker meldet offene Monate deshalb als eigene Kategorie. Das Feld *Benzinpreis (€/L)* am E-Auto ist nicht vorbelegt (N-572): ein geleertes Feld bleibt beim nächsten Speichern leer, und es gilt der Monatspreis bzw. 1,65 €/L. Wer dort eine Zahl einträgt, legt den Preis fest — in der ROI-Sicht (`resolve_eauto_benzinpreis`) hat sie Vorrang vor dem jüngsten Monatspreis.

**Leser des Monatspreises:** Aussichten (`aussichten/finanz_rueckblick.py`, `finanz_prognose.py`, `finanz_eingaenge.py`), Cockpit
(`cockpit/uebersicht.py`, #260; *Cockpit → Monat* `aktueller_monat/finanzen.py`), Komponenten-Hub (`investitionen/dashboard_eauto.py`), HA-Sensor-Export
(`ha_export/anlage_komponenten.py`, `investition_sensoren.py`), ROI (Rangfolge oben, `investitionen/roi_eingaenge.py`) und
über das ROI-Dashboard der PDF-Finanzbericht (`services/pdf/builders/finanzbericht.py`).

#### PV-Anteil der Heimladung: gemessen, sonst abgeleitet (ab 2026-08-08, N-141)

Die Formeln oben beschreiben die **Prognose**-Achse, die den von Hand gepflegten
`pv_ladeanteil_prozent` liest — und, wo er fehlt oder leer ist, den IST-Anteil (N-188, unten;
das Formularfeld ist nicht vorbelegt, N-572).
Auf der **IST**-Achse gibt es diesen Parameter nicht — dort steht
je Monat das erfasste Paar `ladung_pv_kwh` / `ladung_netz_kwh`. **Eine Wallbox misst ihren PV-Anteil meist nicht**,
sie zählt nur Kilowattstunden; ohne Messung (evcc, eigener Zähler) leitet eedc den Anteil ab, statt die gesamte
Heimladung als Netzstrom zu zählen.

**Netz-Ladung einer Wallbox-Zeile ist der Rest (Nachtrag N8, 28.11.2026).** Das Formular der Wallbox kennt «Ladung» und
«Ladung PV», kein Netz-Feld. Trägt die Zeile eine gespeicherte `ladung_netz_kwh` und schreibt ein Speichern `ladung_kwh` oder
`ladung_pv_kwh` ohne eigene Netz-Zahl, setzt eedc `ladung_netz_kwh = max(0, Ladung − PV)` (`netzladung_als_rest_kwh`,
angewandt in `services/emob_netz_rest.py` an Monatsabschluss, Formular «Monatsdaten», Statistik-Import und Import-Schreiber);
ist «Ladung PV» leer, wird die Netz-Zahl geleert. Beispiel: Ladung 164,9, PV 40 ⇒ Netz 124,9 — *Cockpit → Monat* liest
40 + 124,9 = 164,9 wie das Wallbox-Dashboard. Bestandszeilen heilen beim nächsten Speichern; E-Auto-Zeilen («Heim: Netz» ist
dort ein Formularfeld) und `netzbezug_eigener_tarif_kwh` bleiben unberührt. Probe: `test_n8_wallbox_netz_rest.py`.

**Reihenfolge (SoT `core/berechnungen/pv_anteil_ladung.py`):**

1. **Ein erfasster Wert gewinnt immer** — auch eine gepflegte **0**. Geprüft wird die Anwesenheit
   des Schlüssels `ladung_pv_kwh`, nicht seine Größe: „diesen Monat kam nichts aus der Sonne" ist
   eine Aussage, keine Lücke.
2. **Sonst leitet eedc den Anteil aus den eigenen Stundenwerten ab**, Regel **Einspeise-Deckung**:

   ```
   je Stunde:  ungedeckt = max(0, Ladung − Netzbezug)          (N-569)
               PV        = min(Ladung, ungedeckt + Einspeisung)
               Netz      = Ladung − PV
               davon aus dem Speicher = min(Speicherentladung, PV)   (nur Ausweis)
   ```
   Der Speicheranteil rechnet mit dem **Stunden-Netto** der Batterie (Entladung − Ladung derselben Stunde): lädt und entlädt der
   Speicher in einer Stunde, untertreibt er; der PV-Anteil ist davon unberührt.

   Der zweite Summand fängt die Unschärfe der Stundenmittelung auf: Was in derselben Stunde
   eingespeist wurde, hätte stattdessen laden können. **Die Speicherentladung zählt zur PV-Deckung**
   (N-569): der PV-Anteil sagt, wie viel der Ladung nicht aus dem Netz kam,
   und gespeicherter Eigenstrom ist Eigenstrom. „Davon aus dem Speicher" ist eine **Teilmenge** des
   PV-Anteils (PV = Direkt + Speicher), gezeigt als Unterzeile im E-Auto-Hub; ohne Speicherzähler gibt
   es sie nicht, und keine Kosten-, Ersparnis-, CO₂- oder Community-Rechnung liest sie.
3. **Angewandt wird der Anteil, nicht die Kilowattstunde.** Der abgeleitete Prozentsatz geht auf
   die kanonische Monatsladung — nur so bleibt `Ladung == PV + Netz` exakt geschlossen, auch wenn
   die Tagesspur eine andere Menge kennt als die Monatszeile.

**Wo die Regel angewandt wird — eine Schicht unter dem Pool** (`services/emob_ladeanteil.py`, Fund **F-16**): die
Monatszeilen werden angereichert, **bevor** irgendjemand sie zu einer Heimladung poolt. Läge die Ableitung *über*
`get_emob_heimladung_canonical`, träfe sie nur die Felder `EmobFakten.ladung_pv_kwh`/`ladung_netz_kwh` — jede Sicht,
die die mitgereichten Rohzeilen selbst poolt (Cockpit → Jahr, Jahresbericht-PDF) oder `InvestitionMonatsdaten` direkt
liest (Komponenten-Hub, Aussichten, HA-Export), zeigte daneben 0 %. Sichten der zweiten Gruppe
holen dieselbe Anreicherung über `reichere_monatszeilen_an`.

**Zwei Ausnahmen, beide bewusst:**

- Der **Community-Payload** liest `eauto_summe_gemessen`/`wallbox_summe_gemessen` — der Server hat
  die Rohdaten nie gesehen und rechnet nichts nach; eine Schätzung wäre in einem Benchmark nicht
  mehr als solche erkennbar (dieselbe Linie wie beim BKW-Eigenverbrauch). Das Feldpaar «Ladung je 100 km»
  (`eauto_verbrauch_basis_kwh`/`_km`, Abschnitt «Heimladung und Fahrverbrauch» oben) nimmt die Heimladung je Auto aus `je_auto` — die Zahl
  je Auto oder den Teil vom Rest der Wallbox, die Differenz zweier Messwerte; die Schätzung aus dem Fahrverbrauch nie. Es
  trägt keinen PV-Teil, der abgeleitete Anteil ändert es nicht.
- **Schreib-, Import- und Checker-Pfade** bleiben außen vor. Die Anreicherung geschieht zur
  **Lesezeit** auf Kopien; programmatisch in `verbrauch_daten` zu schreiben bleibt verboten.

**Die Prognose-Achse rechnet mit derselben Zahl** (N-188): fehlt am Fahrzeug der
gepflegte `pv_ladeanteil_prozent`, nimmt die ROI-Prognose den IST-Anteil über
`monats_fakten.ist_pv_ladeanteil_prozent` (Σ PV ÷ Σ Ladung mit PV-Wert, ladungsgewichtet; seit N-878 nur Monate mit
Wert, Absatz «Mehrere Monate» unten); der Vorgabewert 60 % greift nur, wenn das IST keine Heimladung mit PV-Wert kennt. **Das Formular belegt das Feld nicht mit 60 vor** (N-572): ein geleertes Feld
bleibt beim nächsten Speichern leer, und es gilt der IST-Anteil. Eine gespeicherte 60 bleibt stehen — eedc kann sie
nicht von einer Eingabe unterscheiden; wer den gemessenen Anteil will, leert das Feld. Die
zweite Prognose-Quelle (`aussichten/finanz_prognose.py`, leitet ihre Quote aus der Historie ab) zieht über dieselbe
Anreicherung mit.

**Herkunft:** `EmobFakten.ladung_anteil_abgeleitet` sagt, ob die Aufteilung gerechnet ist; auf der
Tagesebene trägt `source_provenance` die Marke `einspeise_deckung` bzw.
`einspeise_deckung_teilweise` (letztere, wenn nicht jede Ladestunde auswertbar war — dann ist der
Wert eine Teilsumme, P4).

**Gegen evcc vermessen:** die Einspeise-Deckung lag näher an evccs PV-Anteil als die netzbasierte Regel
`min(Ladung, Netzbezug)` und „Netz + Speicherentladung"; mit Abzug der Speicherentladung lag sie deutlich darunter — im
Sommer lädt das Auto oft aus dem Hausakku. **Messung vom 14.12.2026** (Kopie einer Anlage mit evcc, Tageswerte der
Einspeise-Deckung gegen evccs Statistik): ohne Speicherabzug (N-569) liegt sie **über** evcc — gewichtet 02–11/2026
76,5 % gegen 74,0 % (+2,5 Prozentpunkte), 02–08/2026 76,3 % gegen 73,8 %, je Monat +0,0 bis +5,4 Prozentpunkte.
Gründe: die Stundenmittelung schreibt der Ladung die Einspeisung derselben Stunde gut, und die Speicherentladung zählt
voll als PV, während evcc den PV-Anteil des Akkubestands nimmt. Die frühere Angabe «auf rund einen Prozentpunkt» ist
damit überholt.

⚠ **Keine rückwirkende Berechnung.** Der Wert entsteht beim Aggregieren eines Tages; Tage, die ohne diese Ableitung
aggregiert wurden, tragen `NULL`, und `NULL` heißt „keine Aussage", nicht „keine Sonne".

**Mehrere Monate: nur Monate mit Wert (N-878, Fachregel E-11b, 17.12.2026).** Eine erfasste 0 an «Ladung PV» ist ein Wert
(Punkt 1) und zeigt 0 %; ein Monat ohne Wert (weder erfasst noch abgeleitet) ist «keine Aussage» und zählt im Anteil weder im
Zähler noch im Nenner:

```
PV-Anteil (Zeitraum) = Σ PV ÷ Σ Ladung mit PV-Wert          über die Monate (Geräte, Autos) mit Wert
Ladung mit PV-Wert   = Σ Ladung der Zeilen mit Aufteilung   (EmobLadungPool.ladung_mit_pv_wert_kwh; = Ladung, wenn jede Zeile eine trägt)
kein Monat mit Wert  ⇒ «—», HA-Sensor e_auto_pv_anteil_prozent nicht verfügbar
```

«Mit Aufteilung» heißt: die Zeile trägt `ladung_pv_kwh` oder `ladung_netz_kwh` (auch 0) oder einen Netzbezug-Zähler zum
Wallbox-Tarif, roh oder nach der Anreicherung (`core/field_definitions/reader.py::hat_pv_aufteilung`). Die Monats-Fakten
führen die Menge als `EmobFakten.ladung_mit_pv_wert_kwh` (Pool: `eauto_wirtschaftlichkeit.summiere_emob_quelle`; Topf der
Heimladung: `emob_heimladung_phasen._ladung_mit_pv_wert`; je Auto `AutoHeimladung.pv_hat_wert`). Leser: *Cockpit → Monat*
und *Jahr* (`emob_ladung_mit_pv_wert_kwh`, Faltung `ergebnis.falte_zeitraum`), Übersicht und Komponenten-Kachel des
Cockpits, Wallbox- und E-Auto-Hub (`pv_anteil_prozent`, `pv_anteil_heim_prozent`/`_gesamt_prozent` jetzt `null` statt 0),
HA-Sensor «PV-Anteil» je Gerät, PDF-Jahresbericht, die Spalte «Wallbox PV-Anteil» der Monatsdaten-Tabelle
(`monatsdaten_aggregiert.py`, Feld `wallbox_ladung_mit_pv_wert_kwh`) und der IST-Anteil der ROI-Prognose
(`monats_fakten.ist_pv_ladeanteil_prozent`; ohne Monat mit Wert gilt der Vorgabewert 60 %); Formel `pv_anteil_ladung.pv_anteil_prozent`. Ein Dienstwagen zählt im
E-Auto-Hub und im HA-Sensor weiter jeden Monat. Die Community-Sendung trägt «Ladung PV» der Wallbox und «Heim: PV» des Autos
nur mit Wert — eine erfasste 0 geht als 0 mit, «kein Wert» fehlt (E-12). Bis 4.4.2 zählte ein Monat ohne Wert mit 0 im Zähler
und seiner Ladung im Nenner (Beispiel: August 40 von 100, September 100 ohne Wert ⇒ 20 % statt 40 %).

**Eine 0 aus Home Assistant ist 0 — an «Ladung PV» und an jedem anderen Zählerfeld (Grundregel Quellentreue, 17.12.2026).**
Liefert die HA-Statistik, die MQTT-Standreihe oder der Geräte-Connector im Monat 0, ist das ein erfasster Wert (Punkt 1):
der Monatsabschluss schlägt ihn als «0 — kein Zuwachs» vor (`monatsabschluss/views.py`, Kasten an
`NULL_VORSCHLAG_BESCHREIBUNG`; ein auf mehrere Geräte zerlegter Connector-Gesamtwert 0 trägt wie jeder zerlegte Wert den
Hinweis «Vom Wechselrichter — Gesamtwert, …», die Konfidenz «verteilt» und die Marke — gemessen ist der Gesamtwert, nicht
das Gerät), Statistik-Import, Import-Vorschau und «Aus HA laden» übernehmen ihn, und eine gespeicherte 0
ersetzt der Import nur mit «überschreiben» (`ha_statistics_import.py::_schreibe_geraetewerte`; Einspeisung und Netzbezug
zählen als Vorbestand, wenn sie erfasst sind — `netzfeld_ist_erfasst`, N-734; der Anlagenwert, wenn er nicht `None` ist).
Die Import-Vorschau meldet dasselbe: eine gespeicherte 0 gegen einen HA-Wert ist eine Abweichung («Konflikt», der Import
ersetzt sie nur mit «überschreiben»), ein leeres Feld gegen einen HA-Wert, auch 0, ist «fehlt lokal» (der Import schreibt
ihn). Ohne Daten im Monat (keine Statistik-Zeile, kein Rand der Standreihe, nur ein Snapshot des Connectors) gibt es keinen
Vorschlag. Ein Monatsabschluss, importiert oder von Hand erfasst, hat Vorrang. **Folge:** steht der PV-Zähler der Wallbox
im Monat, obwohl mit PV geladen wurde, zeigt eedc 0 % statt des abgeleiteten Anteils (Punkt 2) — so, wie Home Assistant den
Zähler führt; abgeleitet wird erst, wenn der Anwender das Feld leert. Steht der Zähler eines PV-Strings, schlägt der
Monatsabschluss 0 vor; steht die 0 im Abschluss, ist die PV-Erzeugung die Summe der Strings, und der Anlagenwert füllt nur
Quellen ohne Wert. Entscheid Gernot 17.12.2026: «HA - Kompatibel soll es sein. […] Ein Monatsabschluss, ob importiert oder
sogar manuell erfaßt gilt als vorrangig. Wenn HA als Ergebnis der Abfrage 0 für den Vorschlag ausgibt ist es 0.» Bis
17.12.2026 schlug der Monatsabschluss die 0 an «Ladung PV» und an der PV-Erzeugung (PV-Modul, Wechselrichter,
Balkonkraftwerk) nicht vor (Ausnahme N-721, «eine eingefrorene Integration ergäbe dort ebenfalls 0»), der Connector keine
0 überhaupt; der Statistik-Import zählte eine gespeicherte 0 außerhalb der Heimlade-Mengenfelder (N-555 Regel 4, Liste
`HEIMLADE_MENGEN_FELDER`, entfallen) als leer, Einspeisung, Netzbezug und Anlagenwert bis 0,1 kWh ebenso; die Vorschau
zählte ein leeres Gerätefeld als 0 (N-881). Proben: `test_n555_fahrverbrauch_bleibt_fahrverbrauch.py`
(`::test_ha_null_an_ladung_pv_ist_ein_wert`, `::test_statistik_import_laesst_eine_0_an_jedem_feld_stehen`),
`test_n721_abschluss_vorschlag_null.py` (HA und MQTT, Gegenprobe ohne Statistik-Zeile bzw. ohne Rand),
`test_monatsabschluss_connector_verteilt_label.py::test_delta_null_ist_der_vorschlag_je_geraet_und_am_basisfeld`,
`test_n740_stempel_nur_bei_lieferung.py`, `test_n533_ha_import_anlagen_pv_zaehler.py::test_n881_vorschau_meldet_was_der_import_tut`.

> **E-Mobilität und Sonstiges aus Zeitraum-Differenzen (HA-Bauform E4c).** Mit Home Assistant (bzw.
> der eigenen Summe aus MQTT) führt eedc die Aufteilung der Heimladung als **abgeleiteten Kanal** je Gerät:
> `abgeleitet:inv:<id>:ladung_pv_kwh` (`services/kanal/abgeleitet.py`). Der Stundenlauf schreibt ihn nach dem Spiegel
> fort — je Stunde dieselbe Regel wie oben (`pv_anteil_ladung.pv_der_stunde`, Einspeise-Deckung) auf die Δ der Stunde:
> `L` = Σ Ladung der Wallbox-Achse (Auswahl des Tagespfads, also mit Wallbox-Regel und Heimlade-Kaskade),
> `PV = pv_der_stunde(L, Netzbezug, Einspeisung)`, je Gerät **ohne** gemessene Aufteilung `Ladung_Gerät × PV / L`. Ein
> Gerät mit eigenem „Heim: PV"/„Heim: Netz"-Zähler bekommt keinen Kanal (der gepflegte bzw. gemessene Wert gewinnt).
> Ein Zeitraum — Tag, Monat, Kalendermonat — nennt seinen Anteil damit als **ein Δ**: `Σ Δ abgeleitet / Σ Δ Ladung`.
>
> * **Derselbe Anteil mit und ohne Abschluss** (N-631): deckt die E-Mob-Gruppe den Monat, nehmen die Monats-Fakten,
>   *Cockpit → Monat* und die Sichten außerhalb der Fakten (`lade_abgeleitete_ladeanteile`: Komponenten-Hub, Aussichten,
>   HA-Export) diesen Anteil; sonst die Quote der Tagesebene (`TagesMonatsSumme.abgeleiteter_pv_anteil` aus
>   `kanal/bilanz_leser.lade_monats_summen`) — seit Fund-Päckchen H (H3) auch *Cockpit → Monat*, wenn keine gespeicherte
>   Schätzung den Monat trägt (bis dahin zählte die Route die Heimladung ohne Wallbox-Anteil dort ganz zum Netz). Angewandt
>   wird er auf die Ladung der Zeilen ohne eigene Aufteilung (Punkt 3).
> * **Die Lademengen eines Monats ohne Abschluss** kommen aus den Kanälen der E-Mob-Gruppe (je Gerät jedes Energiefeld
>   mit Zähler — die Felder, die ein Abschluss schriebe) und laufen durch dieselbe Faltung und dieselbe eine Funktion wie
>   eine gespeicherte Monatszeile: Wallbox-Regel, Pool, Rest nach km, Dienstwagen getrennt. Ein Monat mit Zeile behält
>   sie (gespeichert schlägt gerechnet).
> * **Quellenwahl je Monat und Gruppe**, getrennt von der Bilanz-Gruppe: `kanal` nur, wenn jeder Kanal der Gruppe
>   (auch der abgeleitete) den Monat voll deckt — sonst rechnet der Monat aus Zeilen und Tagesebene.
> * **Grenze — eine Stunde ohne Aussage** (fehlende Netzbezugs- oder Einspeisezeile, Zählerlücke über mehr als eine
>   Stunde) trägt im Kanal keinen PV-Teil — ihre Ladung zählt im Anteil zum Netz. Die Tagesebene lässt eine solche Stunde
>   ganz aus (Entscheid: so belassen; die Abweichung irrt zur kleineren Ersparnis).
> * **Erfassungs-Stillstand** (N-799; Fund-Päckchen G und sein Nachtrag): eine Stunde mit der Marke des Stillstands — die
>   **Nachtragsstunde**, die die Ladung der stehenden Stunden nachträgt (n = k + 1), und die Nullstunden davor (n = 0) —
>   ist eine Stunde ohne Aussage, an **allen** Schreibern des Anteils über die eine Regel
>   `spannen.stillstand_ohne_ladeanteil` (Marke auf einer der Achsen Ladung, PV, Netzbezug): der abgeleitete Kanal
>   (`kanal/abgeleitet.py`) schreibt dort keinen PV-Teil (ihre Ladung zählt im Monatsanteil zum Netz, wie oben); die
>   Tageszeile lässt sie aus, am Kanal-Tag (`kanal_stunden.ladeanteil_der_kanal_stunden`) wie im Bestandsweg des Aggregators
>   (`aggregator.verrechne_stunde`; die echten Stunden eines Bestandsslots über
>   `slot_konvention.echte_stunden_des_slots`, auch an den Umstellungstagen) — wie der Ladeblock-Eingang. Trägt der Tag
>   keine gedeckte Ladestunde, bleibt sein Anteil leer («keine Aussage»). Die Fenster liest die Mengen-Weiche des Tages
>   (`kanal/stillstand.fenster_im_bereich`, nur markierbare Fenster); ein Tag ohne Bilanz aus den Kanälen trägt keine Marke
>   (Grenze G-4), der abgeleitete Kanal rechnet ohnehin nur aus Kanälen. **Bestand:** die vor dieser Regel geschriebenen
>   Zeilen des abgeleiteten Kanals verwirft ein Einmal-Lauf beim Start ab dem ersten markierten Fenster in seinem Bereich
>   (`services/migrations/migrate_heimladung_stillstand.py`, `verwerfe_ab` nur dieses Kanals; Anlagen ohne solchen Kanal
>   oder ohne Fenster bleiben unberührt), der nächste Stundenlauf schreibt sie mit der Regel neu (Fund-Päckchen H, H2);
>   gespeicherte Monatswerte bleiben. Eine gespeicherte Tageszeile ändert sich mit «Tag neu aggregieren».
> * **Rückwirkung nur für den laufenden Monat:** ein neuer Kanal beginnt beim ersten Lauf mit dem laufenden Monat
>   (`aufbaubar_ab` eine Stunde vor dem Monatsfenster), sobald der Spiegel die Stunden trägt; kein abgeschlossener Monat
>   wird aus ihm neu gerechnet. Korrigiert der Konsistenzlauf den Spiegel, wird der Kanal ab der korrigierten Stunde neu
>   geschrieben, nie davor.
> * **„Davon aus dem Speicher"** (Ausweis) und die **Ladeblöcke je Auto** bleiben bei der Tagesebene.
>
> **Sonstiges** genauso: die Verbraucher (und die Abgabe an Dritte) eines Monats ohne Abschluss aus ihrer Gruppe — je
> Gerät die Energiefelder in der Reihenfolge seiner Kategorie, der erste mit voller Deckung trägt (Entweder-oder) —, die
> **Erzeuger hinter dem Zähler** aus dem Kanal-Monat der Bilanz-Gruppe (§3.1). Damit rechnen Eigenverbrauch, Autarkie
> und „Erzeugung hinter dem Zähler" eines Monats ohne Abschluss mit dem BHKW, wie nach dem Abschluss.

⚠ **Die Auflösung begrenzt die Genauigkeit.** Meldet ein Wallbox-Zähler nur ganze Kilowattstunden, trifft keine
Rechnung die einzelne Stunde — über den Monat ist die Ableitung brauchbar, über die Stunde nicht.

**Werte-Tabelle (Spalte «Wallbox PV-Anteil», Monat):** `wallbox_pv_anteil_prozent` der Zeile von `GET /monatsdaten/aggregiert` =
`wallbox_ladung_pv_kwh ÷ wallbox_ladung_kwh × 100` auf den zwei (auf 0,1 kWh gerundeten) Feldern der Zeile, über
`pv_anteil_prozent` ungerundet — die Tabelle rundet auf eine Stelle und mittelt über Jahre (`aggregation: 'avg'`). Seit Päckchen Z-Client.

#### Welcher Strompreis die Ladung bewertet (F-18 · ADR-002/P8)

Die Netzladung eines E-Autos wird mit dem Tarif bewertet, der **im jeweiligen Monat galt** — nicht
mit dem heutigen. SoT ist `services/eauto_wirtschaftlichkeit.aufgeloester_strompreis_cent`, gerufen
aus `berechne_eauto_ersparnis_periode`.

Cockpit → Jahr, HA-Export (Anlagen- und Fahrzeug-Sensoren), Komponenten-Hub und Auswertungen → Aussichten lösen diese
eine Größe nicht selbst auf, sondern über diese Funktion — Monats-Wallbox-Tarif inkl. Flex-Ø, nie der heutige Tarif und
nie der allgemeine statt eines eigenen Wallbox-Tarifs (F-18).

**Gewichtet wird nach der Netzladung je Monat**, nicht nach Kilometern: der Preis bepreist
Kilowattstunden. Nur wo eine Monatsaufteilung der Netzladung nicht existiert — bei reinem PV-Laden
— fällt die Mittelung auf die km zurück, den Schlüssel, nach dem der Wallbox-Pool ohnehin
attribuiert.

> **Der Monatspreis der Netzladung kommt aus den Monats-Fakten** (`TarifFakten.wallbox_preis_effektiv_cent`, in allen
> Sichten einschließlich Fahrzeug-Sensor, N-712/N-717): gepflegter Monats-Ø → gemessener Ø → Zeitfenster →
> Arbeitspreis — **Zeitfenster und Arbeitspreis vom Tarif derselben Verwendung** (eigener Wallbox-Tarif, sonst der
> allgemeine; N-717: nie die HT/NT-Fenster des allgemeinen Tarifs für einen eigenen Wallbox-Tarif). N-433: der
> Komponenten-Tarif ist Stufe 4 und geht nicht verloren.

> ⚠ **Ein einziger Tarif bleibt ein einziger Preis.** Der mengengewichtete Ø eines
> einzigen Tarifs *ist* dieser Tarif.

> ⚠ **Der P8-Wächter deckt diese Fläche nicht ab.** Alle vier beteiligten Dateien stehen in
> `P8_BASELINE_AUSNAHMEN`, weil sie den heutigen Tarif für die Hochrechnung nach vorn auch
> brauchen. Gesichert wird die Preisachse deshalb durch einen eigenen Wächter
> (`test_wurzelmuster_konformitaet.py::test_p8_emob_ersparnis_bekommt_die_monatspreise`, baumweit)
> und den Sichten-Vergleich `test_emob_preisachse_sichten_symmetrie.py`.

#### Wo die Wallbox die Quelle ist (F-14 · N-196)

Trägt eine Wallbox die Ladeenergie, ist **sie** die Quelle — auch ohne gesetzte Zuordnung
(`parent_investition_id`). Die Regel gilt in allen drei Pfaden: Monatsebene
`eauto_wirtschaftlichkeit.entscheide_emob_heimladung` (die eine Funktion, N-555; Kurzform `get_emob_heimladung_canonical`),
Tages-**Leistungs**pfad `services/live_sensor_config.py::emob_auto_verdraengt` (#356; HA- und MQTT-Weg, N-779),
Tages-**Zähler**pfad `snapshot/komponenten_beitraege.wallbox_deckt_ladung_ab` — sonst stünde ein E-Auto mit zugeordnetem
kWh-Zähler **ohne** Parent mit demselben Ladevorgang zweimal im Tagesverlauf. Tage, die vor der Regel gespeichert
wurden, meldet der Daten-Checker (Kategorie `emob_doppelzaehlung_tage`) und bietet „Zeitraum neu aggregieren" an.
**Bewusst kein Start-Migrationslauf:** die Heilung überschreibt Messwerte und bleibt eine Entscheidung des
Anwenders.

**Auch in der Live-Bilanz bucht die Wallbox (Cockpit → Live, N-575).** Ist eine Wallbox erfasst,
ist die Heimladung eines E-Autos Gesamtverbrauch — auch beim V2H-fähigen Auto, nie Batterie-Ladung.
Liefert die Wallbox einen Wert, bucht sie, und das Auto steht nur als ihr Kind daneben; liefert sie
gerade keinen, zählt das Auto selbst als Verbraucher. Eine gemessene V2H-**Entladung** zählt wie
eine Speicher-Entladung zum Eigenverbrauch, und zwar einmal: Meldet die Wallbox den negativen Wert,
ist **sie** die Quelle und das Auto zeigt nur seine Richtung; liefert nur das Auto einen Wert, bucht das Auto.
Ohne erfasste Wallbox bleibt das V2H-Auto ein Speicher am Hausanschluss (F-69). Vorzeichentreu
liest eedc die Wallbox nur, wenn ein V2H-fähiges Auto erfasst ist — sonst den Betrag. Ein
invertiert angeschlossener Wallbox-Sensor im V2H-Haushalt gehört deshalb über „Vorzeichen umkehren
(⇅)" an seiner Datenquelle korrigiert. Ort: `services/live_komponenten_builder.py`, Proben
`test_n575_v2h_hinter_wallbox.py`.

### 3.5 Wärmepumpe-Einsparung

**Funktion:** `berechne_waermepumpe_einsparung()` in `core/calculations.py`
**Verwendet in:** ROI-Dashboard (`GET /api/investitionen/roi/{anlage_id}`, Paket `api/routes/investitionen/`; Aufruf in
`roi_standalone.py::_wp_bewertung`)

> #### Die Strommenge eines Geräts — **der Gesamtzähler ist die Menge** (K1/K3)
>
> **SoT:** `core/field_definitions/wp_strom.py::wp_strom_aufteilung`; die Lesetür für die reine Menge heißt
> weiterhin `get_wp_strom_kwh`. Jede Sicht, die einen WP-Stromverbrauch auswertet, bekommt ihn von
> dort — Monats-Fakten, Komponenten-Hub, Cockpit, HA-Export, Community-Payload, Alternativkosten,
> Daten-Checker und der laufende Monat aus Nicht-DB-Quellen.
>
> ```
> Menge_kWh = stromverbrauch_kwh                          , wenn gepflegt          (K1)
>           = Strom Heizen + Strom Warmwasser
>             + gemessene funktionsfremde Teilmengen       , sonst — oder wenn der
>                                                           Gesamtzähler darunter liegt
> Rest_kWh  = Menge − (Strom Heizen + Strom Warmwasser + gemessene Teilmengen) ≥ 0
> ```
>
> Der **Rest** heißt *nicht aufgeteilt* (K5) und steht als `WpFakten.strom_nicht_aufgeteilt_kwh`
> neben der Menge: Standby, Steuerung, Umwälzpumpen. ⚠ **Nicht zu verwechseln mit**
> `modus_nicht_aufgeteilt_kwh` — das ist der Rest der **Betriebsart**-Aufteilung (Stunden ohne
> Modus-Signal). Zwei Aufteilungen derselben Menge, zwei Reste, nie addiert.
>
> **Die Toleranz steht an einer Stelle** (`wp_strom_toleranz_kwh`): 1 % der Summe, mindestens
> 0,5 kWh im Monat bzw. 0,05 kWh im Tag. Liegt der Gesamtzähler weiter darunter, tragen die Achsen
> und der Daten-Checker meldet den Widerspruch.
>
> **Was der Daten-Checker aus derselben Auflösung fragt** (`services/daten_checker/monatsdaten.py`,
> Phasen von `MonatsdatenChecks._check_wp_monatsdaten`, RF-50):
>
> ```
> Widerspruch   (Warnung) : gesamtzaehler_zu_klein                         — Toleranz wie oben
> Rest-Frage    (INFO)    : Rest_kWh > 0,25 × Menge_kWh, nur wenn Σ Achsen > 0  (_REST_AUFFAELLIG_ANTEIL;
>                                                                            genau 25 % fragt nicht)
> Modus-Teilmengen (Warnung): Σ modus_strom_* > get_wp_strom_kwh + 0,5 kWh (#263 K-2)
> Wärme-Teile   (Warnung) : Heizwärme (D1-Weiche) + Warmwasser-Wärme > waerme_kwh + 0,5 kWh (N-391)
> Wärme 0 neben Achsen (Warnung): waerme_kwh = 0 (gemessen) und Heizwärme (D1-Weiche) + Warmwasser-Wärme > 0,5 kWh
> ```
>
> Die Rest-Frage ist **kein Fehler** — Standby, Steuerung und Umwälzpumpen laufen auf keiner Achse;
> ein Viertel trennt „Systemverbrauch" von „da hängt vermutlich noch etwas anderes am Zähler". Eine
> Zeile, deren Achsen nichts tragen (nur Gesamtzähler, oder nur eine gemessene 0), hat keine
> Aufteilung und deshalb keine Frage. **Fehlende Monate je Messmodus** (`_wp_fehlende_monate`): ohne
> getrennte Strommessung fehlt `stromverbrauch_kwh`; mit getrennter Strommessung fehlen beide Achsen
> ⇒ **eine** Meldung („Strom Heizen/Warmwasser", an einer Klimaanlage ohne Warmwasser-Seite „Strom
> Heizen"), fehlt nur **eine** Achse ⇒ je Seite eine Meldung, aber nur, wenn die Wärme dieser Seite
> erfasst ist (sonst zählte jede reine Heiz-Anlage zwölf Lücken im Jahr). Heizwärme fehlt nur, wenn
> weder `heizenergie_kwh` noch `waerme_kwh` steht (Gruppe `wp_waerme`). Wortlaut und Handgriffe:
> [HANDBUCH_DATEN_CHECKER §4.3.7](HANDBUCH_DATEN_CHECKER.md#437-wärmepumpe).
>
> ⛔ **Eine vollständige feine Aufteilung verwirft den Gesamtzähler nicht** (K1): was er **mehr** misst, gehört zu Strom,
> Kosten, CO₂ und Arbeitszahl-Nenner. *Doppelzählung entsteht beim **Addieren**, nicht beim **Ersetzen**.*

#### Die Achsen Strom Heizen und Strom Warmwasser des Monats

`WpFakten.strom_heizen_kwh` und `.strom_warmwasser_kwh` sind die Summe der Zeilenfelder `strom_heizen_kwh` bzw.
`strom_warmwasser_kwh` über die Wärmepumpen-Zeilen des Monats (`imd_monatsaggregat.py::imd_typ_beitrag` →
`monats_fakten/roh.py::_RohMonat._falte_wp`). Die Summe filtert nicht: auch ein Warmwasser-Strom an einem Gerät ohne
Warmwasser-Achse ist über den Zähler geflossen — gefiltert wird die Wärme (N-379), nicht der Strom. **Summanden der Menge**
sind die Felder nur mit dem Kennzeichen *Getrennte Strommessung* (`summanden_gelten`): ohne Gesamtzähler ist die Menge ihre
Summe plus die gemessenen **funktionsfremden** Teilmengen (Kühlen, Lüften, Entfeuchten — W-16; ein gemessener Heiz-Betriebsart-Zähler
stünde doppelt zu `strom_heizen_kwh`; `wp_strom.py::wp_feine_summe_kwh`), mit Gesamtzähler stehen sie unter ihm, und der Rest heißt *nicht
aufgeteilt* (K5, Kasten oben). `WpFakten.hat_split` sagt, ob ein Gerät des Monats das Kennzeichen trägt; nur dann zeigt die
Monatstabelle Strom Heizen und Strom Warmwasser (`monatsdaten_aggregiert.py`). Ein fehlender Wert zählt 0; ob eine Achse
gemessen ist (auch als 0), sagen `strom_heizen_gemessen`/`strom_warmwasser_gemessen` — ein ODER über die Geräte (N-479).

> #### Die gemessene Wärme eines Geräts — **Gesamtwert vor Summanden** (Regel D1)
>
> **SoT:** `core/berechnungen/waermepumpe_kennzahl.py::waerme_gesamt_kwh`. Jede Sicht, die eine
> Wärmemenge auswertet, bekommt sie von dort — Monats-Fakten, Komponenten-Hub, HA-Export,
> Community-Payload, der Tag, die anlagenweiten Alternativkosten
> (`core/berechnungen/alternativkosten.py` ⇒ Aussichten · ROI · Jahres-Ersparnis des HA-Exports),
> die thermische Gewichtung der WP-Prognose (gebildet in `api/routes/aussichten/finanz_rueckblick.py`, gelesen von
> `finanz_prognose.py`), die Komponenten-Zeile „Ersparnis vs. Alternative“ in *Cockpit → Monat*, die Monatsspalte „WP Wärme“
> in *Auswertungen → Tabelle* (`monatsdaten_aggregiert._zeile_komponenten` ⇒ `wp_waerme_kwh`, N-778), die Zahlen je Gerät
> (`services/waermepumpe_kennzahlen_je_geraet.py`), der Wärme/Klima-Block in *Cockpit → Monat* (`aktueller_monat/waerme.py`),
> der Daten-Checker (`daten_checker/waermepumpe.py`) und die Nicht-DB-Quellen des laufenden Monats (MQTT · Connector ·
> HA-Statistik) — belegt am Grep `waerme_gesamt_kwh(`.
>
> ```
> Wärme_kWh = waerme_kwh            , wenn gepflegt        (EIN gemeinsamer Wärmemengenzähler)
>           = heizenergie_kwh + warmwasser_kwh, sonst      (getrennte Zähler)
> ```
>
> **„Gepflegt" heißt > 0** (Entscheid 8.11.2026, bewusste Ausnahme von der 0-Regel): Eine gemessene 0 des Gesamtzählers
> gilt nicht als Gesamtwert, die Achsen zählen — ein Zähler ohne neuen Stand im Zeitraum (eingefroren, Statistik-Lücke, erst
> seit kurzem zugeordnet) ergibt Δ = 0, und die Achsen tragen dann die bessere Zahl. Dieselbe Weiche in Monat, Tag, Stunde
> (`geraete_mit_gesamtwaerme`) und laufendem Monat; der Daten-Checker meldet den Fall (Meldung „‚Wärme gesamt‘ ist 0, Heizwärme +
> Warmwasser-Wärme sind größer“, Warnung). Festgeschrieben in `test_n391_gesamtwaerme.py::test_k13_gemessene_null_ist_kein_gesamtwert`.
>
> ⚠ **Diese Liste ist Teil der Regel, nicht ihre Illustration** (N-391c): Wer eine Wärmemenge liest, steht hier — oder er
> liest falsch; eine Sicht ohne D1 sieht an einem Gerät mit gemeinsamem Wärmemengenzähler die Wärme 0.
>
> ⛔ **`waerme_kwh` ist nie ein dritter Summand.** Wer Gesamtzähler **und** Aufteilung pflegt, zählte
> sonst Gesamtwert und Aufteilung zusammen. Und die Regel fällt **je Gerät vor** dem Summieren: auf Anlagensummen
> angewandt verschwände die Aufteilung des zweiten Geräts hinter dem Gesamtwert des ersten
> (N-391b, ADR-002/P4).
>
> **Warum der Gesamtwert gewinnt (K1):** Die Gesamtmenge ist die Messung; jede Aufteilung steht
> daneben, nie an ihrer Stelle. **Dieselbe Richtung wie auf der Stromseite** (K1/K3, `wp_strom_stufe` Regel 1): auch dort
> ist der Gesamtzähler die Menge und die Aufteilung steht darunter. Nur dort tritt die Aufteilung an seine Stelle, wenn er mehr
> als die Toleranz unter ihr liegt; auf der Wärmeseite gilt der Gesamtwert auch dann, und der Daten-Checker meldet den
> Widerspruch (N-391, Kasten oben).
>
> **Folge für die Kennzahlen je Funktion (N-391):** Trägt `waerme_kwh` die Wärme, gibt es für die Funktionen ohne eigenen
> Wärmewert **keine** Arbeitszahl, sondern den Grund *„Wärme nicht je Funktion gemessen"* — ein gemeinsamer Zähler ist keine
> Heizwärme, und `Gesamtwärme ÷ Heizstrom` wäre keine Kennzahl. Wer Gesamtwert **und** Aufteilung pflegt, behält seine
> Funktions-Zahlen: sie sind gemessen und tragen dieselbe Abgrenzung.

#### Die Achsen Heizwärme und Warmwasser des Monats

Die **Heizwärme** einer Zeile liest `core/berechnungen/waermepumpe_kennzahl.py::heizwaerme_kwh` (N-398): `heizenergie_kwh`,
sonst der Legacy-Name `heizung_kwh` (der erste Wert > 0, bitgleich zu `get_wp_heizenergie_kwh`), sonst die gemessene
*Nutzenergie Heizbetrieb* (`betriebsart_nutzenergie_heizen_kwh`, Gerätefeld vor Σ Innengeräte), sonst keine Angabe. Eine
gepflegte 0 in einem der ersten beiden Felder ist eine Messung und verdrängt die Nutzenergie (F-42); addiert wird nichts. Die
**Warmwasser-Wärme** liest `core/field_definitions/reader.py::get_wp_warmwasser_kwh` (N-379): `warmwasser_kwh`, aber nur, wenn
das Gerät die Größe laut Registry hat (`groesse_gibt_es_am_geraet`) — eine Split-Klimaanlage hat keinen Warmwasserkreis, ein
dort gespeicherter Wert zählt 0 und bleibt stehen (der Daten-Checker benennt ihn).

`WpFakten.heizung_kwh` und `.warmwasser_kwh` sind die Summe dieser Werte über die Wärmepumpen-Zeilen des Monats
(`imd_typ_beitrag` → `roh.py::_RohMonat._falte_wp`). **Ohne gemessene Achse keine Angabe** (N-673, `bau.py::_wp_fakten`): misst
kein Gerät des Monats die Achse, ist der Wert `None` — eine Wärmepumpe nur mit Gesamtwärme hat keine Heizwärme 0, sondern eine
unbekannte Aufteilung; eine gemessene 0 bleibt 0. Gemessen heißt: eine Stufe der Lesetür trägt einen Wert bzw. die Zeile trägt
einen Warmwasser-Wert an einem Gerät mit dieser Achse (`hat_wp_warmwasser_wert`); die Marke ist ein ODER über die Geräte
(N-479). Wer summiert, liest `or 0.0` und fragt die Marke. Beide Achsen sind die Summanden der Wärme nach D1, nie neben
`waerme_kwh` addiert (Kasten oben).

#### 3 Effizienz-Modi

**Modus A: `gesamt_jaz` (Standard - gemessene Jahresarbeitszahl)**
```
WP_Strom_kWh         = Gesamtwärmebedarf / JAZ
```

**Modus B: `scop` (EU-Label SCOP-Werte)**
```
Strom_Heizung        = Heizwärmebedarf / SCOP_Heizung
Strom_Warmwasser     = Warmwasserbedarf / SCOP_Warmwasser
WP_Strom_kWh         = Strom_Heizung + Strom_Warmwasser
```

**Modus C: `getrennte_cops` (präzise Betriebspunkte)**
```
Strom_Heizung        = Heizwärmebedarf / COP_Heizung
Strom_Warmwasser     = Warmwasserbedarf / COP_Warmwasser
WP_Strom_kWh         = Strom_Heizung + Strom_Warmwasser
```

#### Gemeinsame Formeln (alle Modi)

```
η_alt                = alter_wirkungsgrad(Energieträger)   # 0,90 Gas · 0,85 Öl · 1,0 Strom

WP_Kosten            = WP_Strom * Strompreis / 100
Alte_Kosten          = Gesamtwärmebedarf / η_alt * Alter_Preis / 100
                     + alternativ_zusatzkosten_jahr        # Schornsteinfeger / Wartung / Grundpreis Gaszähler

Jahres-Einsparung    = Alte_Kosten - WP_Kosten

CO2_alt               = Gesamtwärmebedarf / η_alt * CO2_Faktor[gas|oel|strom]
CO2_WP                = WP_Strom * 0.38
CO2-Einsparung        = CO2_alt - CO2_WP
```

> ### ⛔ Der WP-Strom trägt den vollen Netztarif — auch der Teil aus der eigenen PV
>
> **Kein `Netz_Anteil`-Abschlag** in Kosten oder CO₂ und keine PV-Anteil-Konstante (S1b, `core/calculations.py`): der
> ganze WP-Strom trägt den Strompreis und den CO₂-Faktor.
>
> **Der Grund ist keine Vereinfachung, sondern ADR-002/P9:** Der PV-Strom, den die
> Wärmepumpe verbraucht, ist auf der **PV-Seite** bereits gutgeschrieben — im Geld als
> **Eigenverbrauch** (er wird dort mit dem Netzbezugspreis bewertet), im CO₂ als
> **vermiedener Netzstrom**. Ihn in der Wärmepumpen-Rechnung ein zweites Mal abzuziehen,
> zählte dieselbe Kilowattstunde doppelt.
>
> Das Feld **„PV-Anteil (%)"** am Gerät bleibt und beantwortet eine **Mengenfrage**
> („wie viel des WP-Stroms kam aus der eigenen Anlage?"). Es speist genau zwei Stellen:
> den Eigenverbrauchs-Fallback der Prognose und die Zuordnung des Eigenverbrauchs auf das
> einzelne Gerät. Es beantwortet **keine Preisfrage**.
>
> **Mit eigenem WP-Tarif gilt der Satz genau, wenn N gemessen ist (N-770):** misst die Anlage den Netzbezug zum
> WP-Tarif, wird der PV-Strom der Wärmepumpe auf der PV-Seite zum **WP-Tarif** gutgeschrieben (Abschnitt N-767 unten) —
> die WP-Kosten bleiben WP-Strom × WP-Tarif, und die kWh ist weiter einmal Geld.
>
> Damit rechnen alle vier Ersparnis-Pfade derselben Wärmepumpe nach **einer** Regel:
> Monats-Layer (`services/wp_wirtschaftlichkeit.py` — Komponenten-Hub, *Cockpit → Monat/
> Jahr*, HA-Sensor je Gerät), anlagenweite Alternativkosten
> (`core/berechnungen/alternativkosten.py`), die Jahresformel der Prognose
> (`api/routes/aussichten/finanz_prognose.py`) und diese Planungsformel hier. Die CO₂-Zeile trifft sich
> dabei mit dem gemessenen Pfad `co2_wp_ersparnis_kg`, der den vollen Strom
> belastet (ADR-001/DI-1).
>
> #### Mit eigenem Wärmepumpen-Tarif — Netzbezug zum WP-Tarif oder Grenze (N-767, N-770)
>
> Die Regel oben setzt voraus, dass PV-Seite und Geräteseite **denselben** Preis tragen. Mit einem Tarif *Verwendung
> Wärmepumpe*, dessen Arbeitspreis vom allgemeinen abweicht, tun sie das nicht mehr. Je Monat ist der WP-Strom
> **S = P + N** — P aus der PV, N aus dem Netz; Haushaltstarif H, WP-Tarif W:
>
> | Größe | ohne Messung von N | mit gemessenem N (N-770) |
> | --- | --- | --- |
> | Stromrechnung | Netzbezug × H — zu hoch um N·(H−W) | (Netzbezug − N) × H + N × W |
> | EV-Ersparnis | EV × H — zu hoch um P·(H−W) | (EV − P) × H + P × W, P = S − N |
> | WP-Kosten / WP-Ersparnis | S × W | S × W (unverändert, P9) |
> | Monats-/Jahresergebnis | zusammen (P − N)·(H−W) daneben | exakt |
>
> **Die Messgröße** ist das optionale Feld **„Netzbezug zum WP-Tarif"** an der Wärmepumpe (`netzbezug_eigener_tarif_kwh`,
> kWh, kumulativ): die Menge, die der Versorger zum WP-Tarif abrechnet. In einer **Zählerkaskade** (Z1 am Netzanschluss,
> Z2 für Haus und PV, die Wärmepumpe dazwischen) ist sie *Z1-Bezug − Z2-Bezug* — die PV deckt hinter Z2 zuerst das Haus,
> nur der Überschuss erreicht die Wärmepumpe, und was sie darüber hinaus braucht, zieht sie durch Z1 aus dem Netz. Ein
> **eigener WP-Zähler, der nicht hinter der PV hängt**, ist N selbst (derselbe Sensor wie „Stromverbrauch", P = 0).
> Mehrere Wärmepumpen: N je Gerät, im Monat summiert; fehlt N an einem Gerät mit Strom > 0, gilt der Monat als nicht
> gemessen (keine Mischung aus gemessen und geschätzt). Klemme: N auf `[0, min(S, Netzbezug)]` (§3.1). Bildungsstelle
> `monats_fakten/tarif.py::komponenten_anteile`, Formel `finanz_aggregat.bewerte_eigenverbrauch` (P auf den bewerteten
> Eigenverbrauch begrenzt, P15-Grundmenge unverändert).
>
> **Ohne Messung bleibt es bei der Grenze** — sie hängt dann am Messpunkt. Sitzt die Wärmepumpe hinter dem Messpunkt, an
> dem eedc Netzbezug und Einspeisung liest (Netzanschluss), stehen die Ersparnis um P·(H−W) und die Stromrechnung um
> N·(H−W) zu hoch, zusammen höchstens S·|H−W|; liest eedc am Hauszähler einer Kaskade, steckt der PV-Anteil der
> Wärmepumpe in der „Einspeisung". Eine Zuteilung (etwa WP-Strom × Eigenverbrauchsquote) wäre erfundene Genauigkeit —
> deshalb die Messgröße statt einer Schätzung (Entscheid Gernot, N-767). Der **Daten-Checker** (Kategorie *Strompreise – eigener
> WP-/Wallbox-Tarif*, E4) nennt Monate ohne das Feld mit der Obergrenze für Ersparnis UND Stromrechnung
> zusammen (S × |H − W| der ungemessenen Monate der letzten zwölf) und dem Rat «Netzbezug zum WP-Tarif zuordnen»; still,
> wenn jeder Monat mit WP-Strom gemessen ist. Dazu WARNING bei N > S (2 %) bzw. N > Netzbezug (geklemmte Monate) und INFO,
> wenn derselbe Sensor in «Stromverbrauch» und im Feld steht (paralleler Zähler: der Netzbezug der Anlage muss ihn
> enthalten, Summe beider Zähler). Tag/Stunde (E3) und Prognose/ROI (E4) folgen der Messung (§3.1). Eine **Wallbox** mit
> eigenem Tarif hat dieselbe Messgröße („Netzbezug zum Wallbox-Tarif", N-771); sie ist dort zugleich die Netzladung
> (F11, E-Mob-Abschnitt).

> **Wirkungsgrad der Vergleichsheizung (η_alt):** verglichen wird mit der Heizung, die statt der Wärmepumpe angeschafft worden wäre — bei einem Tausch dem neuen Kessel, nicht dem alten; η ist je Energieträger fest (Gas 0,90 · Öl 0,85 · Strom-Direktheizung 1,00, `core/wirtschaftlichkeit_defaults.py`). `Gesamtwärmebedarf` ist **abgegebene Wärme**, nicht Brennstoff — das Eingabefeld heißt „Heizwärmebedarf (kWh/Jahr) — aus Energieausweis", und derselbe Wert wird oben durch die JAZ geteilt (JAZ = Wärme/Strom). Ein Kessel muss dafür `Wärme / η` verfeuern; `Alter_Preis` ist der Preis je kWh **Brennstoff** (so steht er auf der Rechnung). Die Umrechnung macht der Layer-SoT `gas_kosten_altanlage`, die η-Wahl der Resolver `alter_wirkungsgrad` — beide in `core/berechnungen/alternativkosten.py`.
>
> Dieselbe Rückrechnung gilt für die CO₂-Zeile und in Aussichten, HA-Export und WP-Dashboard (alle über `gas_kosten_altanlage`). **Die fixen Zusatzkosten werden nicht durch η geteilt** — sie sind keine Energie.
>
> **Strom-Direktheizung:** η = 1,0. Eine Widerstandsheizung (Nachtspeicher, Infrarot) setzt Strom verlustfrei in Wärme um; ihr einen Kesselverlust anzurechnen, würde die WP-Ersparnis überhöhen.

> **Diese Rechnung braucht zwei gepflegte Angaben — sonst läuft sie nicht.** Die Bauart entscheidet das nicht: auch eine Luft-Luft-Wärmepumpe kann eine Gasheizung ersetzen; ausgeschlossen wird allein eine **erfundene Eingabe**. (1) Ist beim **Energieträger der Vergleichsheizung** „Kein Vergleich" gewählt, wird **weder Ersparnis noch CO₂-Ersparnis** konstruiert — für **jede** Wärmepumpenart (N-88). (2) Ist **kein Wärmebedarf gepflegt**, gibt es keinen Default; die ROI-Zeile trägt „—" und `nicht_bewertet` samt Begründung. Eine halb gepflegte Angabe zählt entsprechend halb (nur Warmwasser gepflegt ⇒ Heizwärme 0). (3) **Bestandsschutz ohne Migration:** Steht an einer Luft-Luft-WP noch **exakt** die alte Vorbelegung 12.000/3.000, zählt sie als offene Frage statt als Antwort — sie war im Formular unsichtbar und damit nicht korrigierbar. Bei klassischen Wärmepumpen bleibt sie eine Schätzung und wird gerechnet. Die **gemessenen** Pfade (`services/wp_wirtschaftlichkeit.py`, `co2_wp_ersparnis_kg`, Aussichten, JAZ/COP) haben zusätzlich ihren `wp_waerme_kwh <= 0`-Wächter. (4) **Eine Achse, die es am Gerät nicht gibt, geht mit 0 ein** (WK-15c): Eine **Brauchwasser**-Wärmepumpe gibt keine Heizwärme ab, eine **Split-Klimaanlage** hat keinen Warmwasserkreis (N-304) — der jeweils andere Bedarf wird vor der Formel auf 0 gesetzt, auch wenn eine Zahl im Feld steht. Steht auf den geltenden Achsen **nur** die Vorbelegung, greift (3); steht dort gar nichts, greift (2). SoT der Unterscheidung: `core/berechnungen/alternativkosten.py::ersetzt_keine_heizung` für (1) und `field_definitions/bedingungen.py::feld_urteil` für (3) und (4) — **die Registry entscheidet je Achse, nicht die Bauart** (ADR-002/P13). Die Layer-Formel `berechne_waermepumpe_einsparung` bleibt davon unberührt: Sie rechnet, was der Aufrufer ihr gibt.

> **Punkt (1) gilt auch in den anlagenweiten Sichten — eine Regel für alle (N-885):** Die CO₂-Ersparnis der Wärmepumpe in *Auswertungen → CO₂* und *Cockpit → Jahr*, in der Antwort der Cockpit-Übersicht (`/cockpit/uebersicht`), im PDF-Jahres- und -Monatsbericht, im HA-Sensor „CO₂ Einsparung" und im Community-Monatswert sowie die Alternativkosten-Ersparnis der Jahresprognose unter *Auswertungen → Aussichten* rechnen auf beiden Seiten mit **den Geräten, die etwas ersetzt haben** — dieselbe Grundmenge im Zähler wie im Abzug: deren Wärme gegen deren Strom, abzüglich des **Kühlstroms derselben Geräte** (#263 K-2, E-B). Eine Split-Klimaanlage mit „Kein Vergleich" neben einer Wärmepumpe, die eine Gasheizung ersetzt hat, bekommt keine vermiedene Gas-Wärme gutgeschrieben, ihr Strom mindert die Ersparnis der anderen nicht, und ihr Kühlstrom wird dort nicht abgezogen; ihr Strom zählt über den Eigenverbrauch in der PV-Zeile. Ersetzt kein Gerät eine Heizung, ist der WP-Anteil 0. Die Mengen der Anlage (Stromverbrauch, gelieferte Wärme, Kühlstrom) bleiben davon unberührt; kleiner wird allein die **Grundmenge des Vergleichs**. SoT sind die drei Teilmengen `WpFakten.waerme_mit_ersatz_kwh` / `strom_mit_ersatz_kwh` / `strom_kuehlen_mit_ersatz_kwh` aus der Monats-Fakten-Schicht (ADR-002/P10); der HA-Export faltet seine Monatszeilen je Gerät und nimmt dieselben Geräte (`ersetzt_keine_heizung`). Bis 4.4.2 rechneten Übersicht, HA-Sensor, Auswertungen → CO₂ und Community mit den Mengen der Anlage, der PDF-Jahresbericht mit den Teilmengen ohne Kühlstrom.
>
> **Faltung der Teilmengen** (`monats_fakten/roh.py::_RohMonat._falte_wp`, N-256): je WP-Zeile gehen Strom und Wärme
> zusätzlich in die `*_mit_ersatz`-Summen, wenn das Gerät eine Heizung ersetzt hat (`not ersetzt_keine_heizung(ersetzter
> Energieträger)`; ein ungesetztes Feld zählt wie bisher als ersetzt) — keine Aufteilung je Gerät, Summen neben den
> Anlagenmengen: `strom_mit_ersatz = Σ_{Geräte mit Ersatz} Strom`, `waerme_mit_ersatz = Σ_{Geräte mit Ersatz} Wärme`,
> `strom_kuehlen_mit_ersatz = Σ_{Geräte mit Ersatz} Kühlstrom` (N-885, `bau._wp_fakten` aus den Mengen je Gerät, damit der
> Nachtrag des Modus-Splits für Monate ohne Abschluss mitzählt).
>
> ⭐ **Warum Teilsummen und keine Sperre.** Die *Arbeitszahl* wird bei gemischten Bauarten gesperrt, weil ein Quotient über zwei Maßstäbe keine Aussage hat. Eine *CO₂-Menge* dagegen ist additiv — für sie genügt die Teilsumme. **Kennzahlen trennen wir je Bauart, Mengen summieren wir.**


> **Alternativ-Zusatzkosten (#141):** `alternativ_zusatzkosten_jahr` (€/Jahr) deckt laufende Fixkosten der Vergleichsheizung (Schornsteinfeger, Wartung, Gaszähler-Grundpreis) ab. Berücksichtigt in Aussichten (historisch und Prognose), im HA-Sensor-Export inkl. WP-Sensor, im PDF-Jahresbericht, in der Investitions-Vorschau und im Monats-Layer (`berechne_wp_ersparnis`: Komponenten-Hub, Cockpit → Monat/Jahr, Vorjahresvergleich, Komponenten-Zeitreihe) — überall dieselbe Ersparnis. In historischen Aggregaten anteilig `alternativ_zusatzkosten_jahr / 12` **je Wärmepumpe über ihre eigenen Monate mit Wärme** — die Summe über mehrere Geräte ist die Summe der Gerätezeilen (N-806; bis 21.11.2026 rechnete die Jahresformel in Aussichten die Zusatzkosten aller Geräte über die Vereinigung ihrer Monate). Ein Monat ohne Wärme (Strom und Wärme 0, nicht erfasst oder Standby nach N-670) trägt kein Zwölftel, ebenso ein Monat mit Wärme, aber ohne gemessenen Strom (0 oder nicht erfasst; Fund-Päckchen A, 22.11.2026 — die Gerätezeile hat dort keine Zeile). **In der Prognose** (Aussichten, Jahres-Netto-Ertrag) zählen die Zusatzkosten nur der Wärmepumpen, die **heute** aktiv sind (`alternativkosten.wp_zusatzkosten_jahr_heute`, Regel N-228; bis 22.11.2026 auch stillgelegte: 1 507,85 statt 907,85 € im Beispiel A bis 06/2025, B ab 07/2025, je 600 €/Jahr). **Anschaffungs- und Stilllegungsmonat zählen als volles Zwölftel** (keine Rechnung nach Tagen); eine tatsächliche Abweichung trägt der Anwender als Ausgabe an der Wärmepumpe ein (*Einstellungen → Daten → Monatsdaten*, *+ Sonstige Erträge & Ausgaben erfassen*, Typ *Ausgabe*; #447).

#### Eingabefelder

Die Monats-Messgrößen der Wärmepumpe (Strom, Wärme, Achsen, Betriebsarten) stehen in der
[Übersicht der Größen §1](UEBERSICHT-GROESSEN.md#1-eingabefelder) und in der [Sensor-Referenz §4](SENSOR-REFERENZ.md#4-wärmepumpe);
ihre Monatsregeln stehen oben. Diese Planungsrechnung liest die Investitions-Parameter (`core/investition_parameter.py`,
`PARAM_WAERMEPUMPE_DEFAULTS`):

| Feld | Parameter-Key | Default |
|------|--------------|---------|
| Effizienz-Modus | `effizienz_modus` | `gesamt_jaz` |
| JAZ | `jaz` | 3.5 |
| SCOP Heizung | `scop_heizung` | 4.5 |
| SCOP Warmwasser | `scop_warmwasser` | 3.2 |
| COP Heizung | `cop_heizung` | 3.9 |
| COP Warmwasser | `cop_warmwasser` | 3.0 |
| Heizwärmebedarf | `heizwaermebedarf_kwh` | **kein Default mehr** in der ROI-Rechnung; im Formular Vorbelegung 12000 — **nicht** vorbelegt, wo dem Gerät eine der beiden Wärme-Achsen fehlt (`luft_luft`, `brauchwasser`). Zählt nur auf einer Achse, die es am Gerät gibt, s. (4) oben |
| Warmwasserbedarf | `warmwasserbedarf_kwh` | **kein Default mehr** in der ROI-Rechnung; im Formular Vorbelegung 3000 — **nicht** vorbelegt, wo dem Gerät eine der beiden Wärme-Achsen fehlt (`luft_luft`, `brauchwasser`). Zählt nur auf einer Achse, die es am Gerät gibt, s. (4) oben |
| PV-Anteil | `pv_anteil_prozent` | 30, wenn nie eingetragen — im Formular **nicht vorbelegt** (N-572); ein geleertes Feld bleibt leer und nimmt das Gerät aus dem Prognose-Mittel (s. „`WP_PV_Anteil`" in §4.4) |
| Energieträger der Vergleichsheizung | `alter_energietraeger` | `gas` |
| Preis der Vergleichsheizung | `alter_preis_cent_kwh` | 12 (Fallback wenn `Monatsdaten.gaspreis_cent_kwh` leer) |
| Alternativ-Zusatzkosten | `alternativ_zusatzkosten_jahr` | 0 (€/Jahr) |
| WP-Strompreis | Spezialtarif `waermepumpe` | Fallback: allgemein |

#### 3.5b Modus-Split: Heizen und Kühlen trennen (#263 K-2)

Eine Split-Klimaanlage heizt und kühlt über **denselben** Zähler. Die Aufteilung ist aus keinem
gespeicherten Wert rekonstruierbar — sie entsteht nur, wenn eedc den Betriebsmodus **zur Messzeit**
mitschreibt (`TagesEnergieProfil.betriebsmodus_je_wp`, seit S2).

> **Welcher Wert die Stunde bestimmt** (`core/betriebsmodus.py::normalisiere_betriebsmodus`):
> der eingestellte Modus (`hvac_mode`), **verfeinert** durch den Ist-Betrieb (`hvac_action`),
> wo die Integration ihn liefert (D2). ⚠ **Verfeinern heißt nicht verwerfen** — der Ist-Betrieb
> schlägt den Modus nur, wo er eine **Richtung** nennt (`heating`/`cooling`/`drying`/`fan`) oder
> `off`. **`idle` (Leerlauf) nennt keine und fällt deshalb auf den eingestellten Modus zurück**
> (#399 — sonst fiele bei einem taktenden Inverter-Gerät der Großteil des Stroms in *nicht aufgeteilt*). Ohne Richtung im Modus — Automatik
> (`heat_cool`/`auto`) oder gar kein Modus — bleibt es `unbestimmt`; geraten wird nicht.

```text
je Tag d, je Gerät i:
  roh_h       = Σ |komponenten["waermepumpe_<i>…"]|        # Leistungspfad, NEGATIV gespeichert; Gesamt- und Funktions-Schlüssel
  getragen_h  = Stunde mit Modus m UND gespeichertem Wert von «Leistung gesamt» (waermepumpe_<i>)
                oder der Leistung genau dieser Betriebsart (waermepumpe_<i>_<m>); 0,0 ist eine Messung     # N-846, E1
  N_d         = Σ roh_h über getragene Stunden + Stunden OHNE Modus                                     # E2, U1
  voll_d      = jede Stunde mit Modus ist getragen
  faktor_d    = zaehler_kwh_d / N_d,  wenn voll_d;  sonst min(1; zaehler_kwh_d / N_d)                  # E3, nur mit Zählersumme
  kwh[modus] += roh_h × faktor_d      nur über getragene Stunden                                       # E2
  bezug_d     = zaehler_kwh_d (sonst N_d)                                                               # E4, U6
  keine getragene Stunde ⇒ keine Teilmenge, Abdeckung 0, der Tag zeigt keine Aufteilung;
                im Monat zählt bezug_d zu „nicht aufgeteilt“, wenn der Monat eine getragene Stunde hat    # E5, U5
                — ein Monat ganz ohne getragene Stunde zeigt keine Aufteilung und zählt im Jahr wie ein Monat
                ohne Betriebsmodus-Spur (sein Strom fehlt im Bezug der Aufteilung, nicht unter „nicht aufgeteilt“)

je Stunde h (Stundenverteilung, tages_stapel.verteile_tages_stapel_auf_stunden):                       # E4, NM-3
  Form je Betriebsart = getragene Stunden dieser Betriebsart; Rest-Form = getragene Stunden ohne aufgeteilte
  Betriebsart und Stunden ohne Modus
  voll_d:      Segment und Rest ganz nach ihrer Form verteilt (wie bis 4.3.6)
  sonst:       je Stunde höchstens roh_h × faktor_d (≤ 1); was keine Stunde trägt → ohne_stundenform_kwh
               («Strom ohne Stundenzuordnung»); dasselbe für den Rest von Zweig 1, wenn seine Gesamt-Form aus dem
               Leistungspfad kommt

je Monat (ein Gerät):
  modus_strom_heizen_kwh     = Σ_d kwh[heizen]
  modus_strom_warmwasser_kwh = Σ_d kwh[warmwasser]                 # N-336
  modus_strom_kuehlen_kwh    = Σ_d kwh[kuehlen]
  modus_abdeckung_h          = Σ_d getragene Stunden mit Modus-Signal
  modus_nicht_aufgeteilt_kwh = max(0; modus_strom_bezug_kwh − heizen − warmwasser − kuehlen
                                      − lueften − entfeuchten)     # Property, NIE gespeichert

anlagenweit (mehrere Geräte, gleicher Zeitraum):
  modus_strom_*_kwh       = Σ_i  je Gerät                 # Mengen: addieren
  modus_abdeckung_h       = max_i je Gerät                # Zeit: NICHT addieren
```

SoT: `core/berechnungen/modus_split.py` (rein) · `services/energie_profil/modus_split_monat.py`
(Lader) · `…/modus_split_schreiben.py` (Schreiber, Schritt 4 des Monatsabschlusses).

**Die Teilmengen der Monatszeile** liest `core/berechnungen/betriebsart_gemessen.py::modus_strom_zeile` — **der Zähler ersetzt
seine Betriebsart, die Ableitung bleibt** (N-845, 7.12.2026; bis 4.3.6 «gemessen schlägt abgeleitet, ganz oder gar nicht je
Zeile», F-56). Je Gerät und Zeile (Tag, Monat ohne Abschluss, gespeicherte Monatszeile):

```text
Zähler Z_m   = Betriebsart-Zähler je Betriebsart m (Heizen · Kühlen · Lüften · Entfeuchten; Gerätefeld vor Σ Innengeräte;
               is not None — 0,0 ist eine Messung); mit Kennzeichen «Getrennte Strommessung» UND mindestens einem
               Betriebsart-Zählerwert zusätzlich Heizen = strom_heizen_kwh (ohne Heizen-Zähler), Warmwasser = strom_warmwasser_kwh (N-766)
abgeleitet A_m = modus_strom_<m>_kwh der Zeile für m ∈ {Heizen, Warmwasser, Kühlen} ohne Z_m (Lüften/Entfeuchten nie abgeleitet)
S            = Strom der Zeile (Tag: Tagesstrom des Geräts; Monat: K3-Menge, wp_strom_aufteilung)
frei         = max(0; S − Σ Z)
A'_m         = A_m · min(1; frei / Σ A)                                 # Deckel: anteilig kürzen, nie die Zähler
Teilmenge_m  = Z_m, sonst A'_m
nicht aufgeteilt = S − Σ Z − Σ A'
Sonderfall:  Σ Z > S ⇒ frei = 0 ⇒ A' = 0, die Zeile trägt nur die Zähler (ein eigener Zweig «Σ Z > S + 0,5 kWh»
             war wirkungslos und ist seit N-845 Schnitt 2 entfernt, bitgleich an 100 000 Zeilen); am Tag fällt der Beitrag mit Zähler bei Σ > Tagesstrom + 0,5 kWh
             ganz weg (tages_stapel._beitrag_mit_zaehler) und der Tag zeigt den abgeleiteten Split — wie bis 4.3.6
ohne jeden Z: unverändert der abgeleitete Zweig (A_m, gemessen = False)
```

`ModusStromZeile.gemessen` heißt weiter «mindestens ein Betriebsart-Zähler» (Tore, K3-Stufe unverändert); welche Betriebsart
gemessen ist, nennt `gemessene_modi`. **Herkunft je Betriebsart** (N-845 Schnitt 2, `betriebsart_gemessen.herkunft_je_betriebsart`):
`gemessen` für jede Betriebsart mit Zählerwert (auch 0,0), `abgeleitet` für jede aus dem Betriebsmodus mit Menge > 0; Faltung
über Geräte, Monate, Jahr mit `waerme_verteilung.falte_herkunft` — gleich bleibt gleich, verschieden wird `beides`. Sie reist als
`wp_modus_herkunft` (Cockpit Tag/Monat/Jahr, Wärme-Verlauf) bzw. `modus_herkunft` (Komponenten-Hub), als Satz im Monatsbericht
(`herkunft_satz`, nur bei gemischter Herkunft) und als HA-Attribut `herkunft` der drei Betriebsart-Sensoren (`HERKUNFT_KLARTEXT`).
Eine gemischte Aufteilung heißt nirgends «gemessen». **Menge und feine Summe** (`wp_strom_aufteilung`) lesen nur die Zähler
(`gemessene_teile`, W7) — eine abgeleitete Betriebsart daneben ist eine Verteilung, keine Menge. Rechenbeispiel (Fall des
Melders, Luft-Wasser, ein Stromzähler): S 1000, Modus Heizen 700 / Warmwasser 200 / Kühlen 5, Kühl-Zähler 4 ⇒ Heizen 700,
Warmwasser 200, Kühlen 4, nicht aufgeteilt 96 (bis 4.3.6: 0 / 0 / 4 / 996). Deckel: S 1000, Heizen 800 / Warmwasser 150,
Kühl-Zähler 100 ⇒ Heizen 757,9, Warmwasser 142,1. **Benannte Grenzen:** in einer Stunde, in der Modus und Zähler verschiedene
Betriebsarten melden (Abtauung als Kühlen gebucht), steht die Energie in beiden, solange der Tag Rest hat (der Tag übersteigt S
nie); greift der Deckel nur an einzelnen Tagen, kann der Monat um die gekürzte Menge über Σ Tage liegen; im Monat des
Zähler-Beginns (oder -Endes mit «Bisherige Werte bleiben») zeigt der Monat für diese Betriebsart nur den Zähler; fehlt einem Innengerät der Zähler einer Betriebsart, fehlt
sein Anteil dort. **Ab wann ein Zähler zählt:** ab dem ersten Tag, den er ganz deckt (N10 Regel 4 als Tagesregel des Lesers);
ein Zähler, der den ganzen Zeitraum nach seiner Grenze «Keine» mit «Bisherige Werte bleiben» steht, gehört dort nicht in die
Zeile (`kanal/wp_leser._betriebsart_in_regel_null`) — seine gedachte 0 der Regel-Null verdrängt nichts. **Abgeschlossene Monate**
(G1): eine Zeile nur mit Zählern trägt keine gespeicherte Aufteilung (`aufteilung_gespeichert`); eedc trägt ihr den Split beim
Lesen nach wie jeder Zeile ohne Zähler, nach derselben Regel (`ableitung_neben_zaehlern` → `modus_split_monat.
nachtrag_neben_zaehlern`, Monats-Fakten und HA-Export); gespeicherte Werte ändern sich nicht. Dasselbe gilt seit N-846 (B4)
für einen vergangenen Monat ohne Abschluss, dessen Kanal-Zeile nur Zähler trägt (`laden._falte_wp_kanal`, *Cockpit → Monat*
über `modus_split_monat.zeilen_mit_split_der_stundenzeilen`) — der Monat zeigt wie seine Tage. Der Abschluss schreibt den Split
auch neben Zählern (auf dem ganzen Strom), im gedeckten Monat für ein Gerät ohne abgeleiteten Kanal den Split seiner
Stundenzeilen (`modus_split_schreiben._mit_stundenzeilen_ohne_kanal`, N-846 — er speichert, was der Monat vorher zeigte);
die abgeleitete Heizwärme entsteht nur ohne Heizen-Zähler (`abgeleiteter_heizstrom_kwh`). Lüften und Entfeuchten gibt es nur mit Zähler.
`WpFakten.modus_strom_warmwasser_kwh`, `.modus_strom_lueften_kwh` und `.modus_strom_entfeuchten_kwh` sind wie Heizen und Kühlen
die Summe je Zeile über die Geräte (`imd_typ_beitrag` → `roh.py::_RohMonat._falte_wp`). Altmonate ohne das Warmwasser-Feld
behalten den Anteil im Rest — eedc rechnet die Historie nicht nach.

> **Teilmengen, keine Summanden.** `stromverbrauch_kwh` bleibt die einzige Bilanzgröße; die zwei
> Anteile werden **ausgewiesen und nie addiert** (Präzedenz `ladung_pv_kwh` bei der Wallbox).
> Wächter: `test_263_k2_modus_split.py::test_teilmengen_werden_nirgends_addiert`.

> **Zwei Vorzeichen-Welten.** `TagesEnergieProfil.komponenten` führt die Wärmepumpe **negativ**
> (Leistungspfad, `seite: "senke"` ⇒ `-abs(...)`), `TagesZusammenfassung.komponenten_kwh`
> **positiv** (Zählerpfad). `waermepumpe_kwh_je_investition` liefert für beide Beträge — und ist
> zugleich die Stelle, die `waermepumpe_1` von `waermepumpe_12` unterscheidet (die ID ist **kein**
> Präfix) und Suffix-Keys (`…_heizen`) demselben Gerät zuschlägt. Ob die Leistung eine Stunde **trägt**, sagt die Art des
> Schlüssels (`modus_split.leistung_traegt_stunde`, N-846) — der Helfer verwirft den Suffix und kann es nicht.
>
> **Eine Schreibweise je Schlüssel über die Tage (Fund-Päckchen F, F3, 23.11.2026).** Ein Tag ohne Zähler kann in
> `TagesZusammenfassung.komponenten_kwh` den Wert der Live-Σ tragen (`aggregate_day`: «Live-Σ bleibt nur für Keys, die weder
> LTS noch Snapshot abdecken»; Senke ⇒ negativ), ein Tag aus dem Zähler oder dem Kanal den Betrag. Die eine Mischung
> `kanal_stunden.komponenten_der_tage` liest deshalb die Verbraucher-Schlüssel `wallbox_*`, `eauto_*`, `waermepumpe_*` jeder
> Tageszeile als Betrag (`energie.verbraucher_als_betrag`, die Schreibweise der Beitragsschicht); die gespeicherte Zeile bleibt.
> Batterie (Ladung −, Entladung +), `sonstige_*` (Verbraucher in beiden Pfaden −) und `haushalt` bleiben, wie sie sind. Ohne
> das summierte *Energieprofil → Monat* (`monat._komponenten_summen`) beide Sorten Tage gegeneinander (gemessen Lab-Kopie rc47,
> Winterborn November 2026: Wallbox 108,8 statt 214,84 kWh; Oktober Kategorie Wärmepumpe 46,72 statt 98,88 kWh, so in der
> Oberfläche (die Antwort trägt −108,8 bzw. −46,72, die Oberfläche zeigt den Betrag) — eine
> Wärmepumpe aus dem Zähler +, eine aus der Live-Σ −). Leser über `komponenten_der_tage`: Monat, `/tage`, `tage-werte`,
> E-Mob-Zusatz, Modus-Split-Bezug, Komponenten-Serien, Daten-Checker (Drift, Speicher, E-Mob, Quellen). Ohne die Mischung lesen
> nur Leser, die je Tag den Betrag nehmen (`waermepumpe_kwh_je_investition`, «Ladung heute») oder keine Verbraucher-Schlüssel
> summieren (`monats_aus_tagen`: PV/BKW), dazu die Invarianten des Schreibers (je Tag, Stunde gegen Tag).

> **Die Leistung teilt nur auf, was sie trägt (N-846, Entscheide der Fachverantwortung Wärme/Klima 8.12.2026).** Wo der
> Zählerpfad eine Tagesmenge kennt, ist sie der Bezug des Tages. Hochgezogen auf sie wird die Stundenform nur an einem Tag,
> an dem die gespeicherte Leistung **jede** Stunde mit Betriebsart trägt (Präzedenz v3.45.5) — dort verteilt die Normierung
> die gemessene Tagesmenge nach der gemessenen Form. Fehlt eine Stunde (kein Wert, oder nur die Leistung einer anderen
> Betriebsart — «Leistung Kühlen» sagt nichts über eine Warmwasser-Stunde), wird nach unten normiert, nie nach oben; der
> Strom, den die Teilmengen nicht erreichen, steht unter „nicht aufgeteilt“. Betriebsarten ohne eigenes Leistungsfeld (Aus,
> Unbestimmt, Lüften, Entfeuchten) trägt nur «Leistung gesamt». Kennt der Zählerpfad keine Tagesmenge, gilt die Summe der
> gezählten Stunden. **Zusicherung (HA-Nachvollziehbarkeit, E8):** jede Teilmenge ist an einem voll getragenen Tag
> «Tagesstrom des Zählers, verteilt nach der gespeicherten Leistung je Stunde und Betriebsart», an jedem anderen Tag höchstens
> «gespeicherte Leistung der Stunden dieser Betriebsart». Bis 4.3.6 normierte eedc jeden Tag auf die Tagesmenge — eine
> einzige Warmwasser-Stunde mit 0,012 kWh trug dann den ganzen Tag (Melder 5.12.2026: 31,40 statt 3,39 kWh Warmwasser).
> Stunden mit Betriebsart ohne gespeicherte Leistung nennt der Daten-Checker (`klima_modus_ohne_leistung`, «Sensor
> zuordnen») — in den letzten 30 Tagen (`PRUEF_TAGE`) und nur an Tagen, deren Aufteilung die Sichten aus den Stundenzeilen nehmen: an einem WP-Kanal-Tag mit Zeilen im
> abgeleiteten Kanal «Strom je Betriebsart» trägt der Kanal die Aufteilung (`kanal_stunden.wp_modus_der_kanal_tage`, dieselbe
> Auswahl wie *Cockpit → Tag*, V-1), dort zählt die Leistung nicht. **U2-Folge:** ein Gerät mit getrennten Leistungen je
> Betriebsart ohne «Leistung gesamt» zeigt den Strom der Stunden ohne Betrieb (Aus, Unbestimmt) unter „nicht aufgeteilt“, und
> Heizen/Warmwasser werden an solchen Tagen nicht mehr hochgezogen (Beispiel: 12 h Aus, Zähler 14,0 ⇒ Heizen 11,67 → 10,00,
> Warmwasser 2,33 → 2,00, nicht aufgeteilt 0 → 2,00) — kein Befund. Der Abschluss schreibt ohne Aufteilung nichts; eine
> gespeicherte bleibt (E6). Was `Σ Teilmengen ≤ Gesamt` am Monat hält, ist die Regel im Schreibpfad: **größer ⇒ gar nicht schreiben**,
> vorhandene Werte entfernen, Daten-Checker meldet die Monate.

> **Der Bezug von „nicht aufgeteilt" ist nicht der Gesamtstrom.** Anlagenweit trägt `strom_kwh`
> auch Wärmepumpen **ohne** Modus-Sensor; ihr Verbrauch erschiene sonst als unbeobachtete Zeit der
> Klimaanlage. Bezug ist `WpFakten.modus_strom_bezug_kwh` — der Strom nur der Geräte mit Split.
>
> ⭐ **Und genau deshalb nennt die Anzeige diesen Bezug (W-17b).** Die Kachel „Strom verbraucht" zeigt `strom_kwh`, der Balken
> darunter beschreibt `modus_strom_bezug_kwh` — zwei verschiedene Grundmengen. Die Zeile „Aufgeteilte Menge" erscheint, sobald sie abweichen.

> **Eine Menge ist additiv, ein Zeitraum nicht (W-17).** `modus_abdeckung_h` wird über **Tage**
> summiert und über **Geräte** maximiert. Zwei Wärmepumpen, die dieselben 18 Stunden liefen,
> ergeben 18 Stunden Beobachtung, nicht 36 — im Tag sofort sichtbar, im Monat jahrelang plausibel.
> SoT der Regel: `core/berechnungen/modus_split.py::abdeckung_ueber_geraete`.
>
> ⚠ **Das Maximum ist eine Untergrenze der exakten Vereinigung**, die aus verdichteten Summen
> nicht mehr rekonstruierbar ist (`abdeckung_h` ist eine Anzahl, keine Stundenliste). Zwischen
> einer Zahl, die zu klein sein kann, und einer, die einen Tag mit 36 Stunden behauptet, ist die
> Wahl keine Geschmacksfrage.

> **Strom je Betriebsart aus Zeitraum-Differenzen (HA-Bauform E4d).** Mit Home Assistant (bzw. der
> eigenen Summe aus MQTT) führt eedc für jede Wärmepumpe mit Betriebsart-Signal und **ohne** eigene Betriebsart-Zähler
> einen **abgeleiteten Kanal** je Betriebsart (`services/kanal/modus_strom.py`):
>
> ```text
> je Stunde h, je Gerät i (nur ohne gemessene Betriebsart-Zähler — K2):
>   strom_h       = K3-Menge der Stunde (wp_strom_aufteilung auf die Δ von Gesamtzähler / Strom Heizen + Warmwasser)
>   anteil_h[m]   = Verweildauer der Betriebsart m in der Stunde / 3600   # Mitschrift aus dem Betriebsmodus
>   strom[m]     += strom_h × anteil_h[m]        # m ∈ heizen · warmwasser · kuehlen · lueften · entfeuchten
>   rest         += strom_h − Σ_m …              # ohne Signal, „aus", „unbestimmt", Zählerlücke
>   abdeckung    += 1, wenn die Stunde ein Signal hat
> ```
>
> Ein Zeitraum nennt die Aufteilung damit als **ein Δ** je Kanal, wie jede andere Menge. Die Regel der Stunde steht im
> Layer (`modus_split.modus_strom_der_stunde`). Wechselt die Betriebsart innerhalb einer Stunde, teilt der Kanal nach der
> Verweildauer; die Tagesebene oben gibt die ganze Stunde dem länger gelaufenen Modus.
>
> **Lüften und Entfeuchten sind erfasst, nicht bewertet** (Konzept Wärme/Klima §5.4, D11; `modus_split.py::MODUS_STROM_ERFASST`):
> der Kanal führt alle fünf Betriebsarten, in die Monatszeile überträgt die WP-Gruppe aber nur Heizen, Warmwasser und Kühlen
> (`MODUS_STROM_FELD`, `kanal/wp_leser.py`). Kein Leser faltet den abgeleiteten Lüftungs- oder Entfeuchtungsstrom in eine Zahl;
> er bleibt im Rest des Monats. `modus_strom_lueften_kwh`/`_entfeuchten_kwh` der Monats-Fakten kommen nur aus gemessenen
> Betriebsart-Zählern (Teilmengen der Monatszeile, oben).
>
> * **Monat ohne Abschluss:** deckt die **WP-Gruppe** (alle Strom-, Wärme- und Betriebsart-Zähler der aktiven
>   Wärmepumpen und die abgeleiteten Kanäle, `kanal/wp_leser.py`) den Monat, nehmen die Monats-Fakten und *Cockpit →
>   Monat* Strom, Wärme je Feld, Betriebsart-Strom, Kälte, Strom je Betriebsart und Abdeckung aus den Kanälen — in der
>   Form, die der Abschluss in die Monatszeile schriebe, durch dieselbe Faltung. Die Wärme wird dabei **nicht** nach der
>   Betriebsart geteilt: ein Wärmezähler ohne Funktionstrennung bleibt Gesamtwärme. Wie beim Abschluss entsteht aus dem
>   abgeleiteten Heizstrom eine **geschätzte** Heizwärme (`Heizstrom × gepflegte JAZ`, gekennzeichnet, nie
>   Kennzahl-Basis, §3.5c), wenn kein Heizwärme-Zähler da ist.
> * **Was die Wahl bedingt (docs/HA-PARITAET.md §5, Etappe 1, Lauf 14, 21.12.2026):** Bedingung sind nur die Felder mit
>   Zähler. Der abgeleitete Strom je Betriebsart ist es für kein Gerät (bis dahin nur für Geräte mit Betriebsart-Zähler
>   nicht, N-845): führt er im Zeitraum keine Zeile oder beginnt er erst darin, bleibt die Gruppe beim Kanal, die
>   Gerätezeile trägt nur die gemessenen Werte, und die Aufteilung je Betriebsart kommt für dieses Gerät, wo der Bestand
>   sie holt — die Tagesebene (`energie_profil/modus_split_monat.py`); was die Stunden nicht tragen, ist «nicht
>   aufgeteilt», nie 0. Das gilt auch am Tag, an dem ein Betriebsart-Zähler beginnt (Tagesregel, Nachtrag N10): der
>   bisherige Wert zählt den ganzen Tag, die Aufteilung kommt aus der Tagesebene, der Zähler zählt ab dem Folgetag.
>   Bis dahin fiel die ganze Gruppe auf den Bestand zurück, auch die Zähler mit Zeile. Ein Zeitraum
>   ganz ohne Feld mit Zähler und ohne deckenden abgeleiteten Kanal bleibt beim Bestand (`wp_leser.waehle_wp`). Der Tag
>   folgt derselben Wahl (`stunden_leser._wp`, Lückentag-Regel).
> * **Abgeschlossene Monate bleiben**, wie sie sind (gespeichert schlägt gerechnet). Trägt eine Monatszeile keine
>   gespeicherte Aufteilung, kommt die Ergänzung im gedeckten Monat aus dem Kanal (dieselben Regeln wie oben), sonst aus
>   der Tagesebene — und die Tagesebene lädt gedeckte Monate gar nicht mehr.
> * **Beginn:** ein neuer Kanal beginnt beim ersten Lauf mit dem laufenden Monat, frühestens mit der Betriebsart-
>   Mitschrift; frühere Monate rechnet eedc nicht neu. Geschrieben wird eine Stunde erst, wenn die Mitschrift **und jeder
>   Strom-Kanal des Geräts** sie erreicht haben (ein neuer Kanal zudem erst ab einer Stunde, in der jeder Strom-Kanal einen
>   Vorstand hat); hört die Mitschrift auf, bleibt der Kanal stehen und der Monat rechnet wie bisher.
> * **Code-Orte (RF-56):** `schreibe_modus_strom` ist der eine Schreibweg (beide Einstiege, Rückgabe = geschriebene
>   Zeilen) und ruft die Phasen `_modus_strom_kontext` (Geräte mit Mitschrift ohne Betriebsart-Zähler, Fenster bis zur
>   Stunde vor dem Lauf) · `_modus_strom_eingaenge` (Stand je Gerät, Beginn/`aufbaubar_ab`, Strom-Kanäle) ·
>   `_modus_strom_stunden` (die Schreibbedingungen oben) · `_modus_strom_stunde` (der Formelblock oben je Stunde) ·
>   `_modus_strom_schreiben` (Kanäle, `aufbaubar_ab` = erste Stunde, Quelle `modus_anteil_je_stunde`).
> * **Der Monatsabschluss schreibt im gedeckten Monat dieselbe Aufteilung** (`modus_split_schreiben.kanal_split_des_monats`):
>   Strom je Betriebsart und Abdeckung kommen aus dem abgeleiteten Kanal, derselbe Monat nennt vor und nach dem
>   Abschluss dieselben Zahlen. Deckt die WP-Gruppe den Monat nicht, schreibt er die Aufteilung der Tagesebene
>   (Leistungspfad) wie bisher.

> **Kein Betrieb ist eine Messung (HA-Bauform E4d, Rest N-585).** Eine **gemessene 0** beim Strom ist erfasst: Sind
> Strom **und** Wärme einer Wärmepumpe im Zeitraum gemessen 0, zeigen Monat, Jahr, Tag, Community-Meldung und PDF die
> Mengen mit 0 (nicht leer), die Arbeitszahl steht als „—" mit dem Zeitraum-Grund *„kein Heizbetrieb in diesem
> Zeitraum"* (eine Brauchwasser-WP: *„keine Warmwasserbereitung in diesem Zeitraum"*; im Jahr und in der Übersicht, wenn
> jede Messung des Zeitraums 0 ist und eine Strom- und eine Wärmemessung darunter sind), die Ersparnis ist 0 € und die
> Ergebnis-Leiter führt die Zeile nicht als fehlend. Ohne Messung bleibt es bei „kein Stromverbrauch erfasst". Strom 0
> bei gemessener Wärme hat keine eigene Regel (keine Ersparnis-Zeile). Strom gemessen 0 **ohne** Wärmemessung nennt
> „kein Wärmemengenzähler zugeordnet" — der Strom ist erfasst, es fehlt die Wärme.
> Liegt eine **Gesamtwärme** vor (ein Wärmezähler ohne Funktionstrennung) und ist der gemessene Strom der Funktion im
> Zeitraum 0, gilt der Zeitraum-Grund *„kein Heizbetrieb in diesem Zeitraum"* vor dem Ausstattungs-Grund *„Wärme nicht je
> Funktion gemessen"* (Konzept §4.3 Zeile 3′): ein Zeitraum ohne Betrieb hat keinen Handgriff.

#### 3.5b-E1b Die **Systemarbeitszahl der Wärmeerzeugung** — die Zahl der ANLAGE (14.09.2026)

Neben der Arbeitszahl **eines Geräts** gibt es eine zweite, anders
benannte Größe für die **Anlage**:

```text
Systemarbeitszahl = Σ gemessene Wärme aller Wärmeerzeuger
                  ÷ (Σ Strom aller Wärmeerzeuger − Kühlstrom)
```

SoT: `core/berechnungen/waermepumpe_kennzahl.py::systemarbeitszahl`, unmittelbar
neben `arbeitszahl` und mit **denselben** Wortlauten für ihre Sperren (zwei
Sprachen für einen Sachverhalt wären die N-327-Klasse). Der Kühlstrom-Abzug ist
derselbe wie dort — **E7/Option A**, also der **Abzug** und nicht die Menge.

> ⭐ **Warum es sie gibt, und warum sie ein „≥" tragen darf.** Trägt ein Gerät
> Strom bei, dem **keine** gemessene Wärme gegenübersteht (Split-Klimaanlage
> ohne Wärmemengenzähler, Heizstab auf eigenem Zähler), steht im Nenner mehr,
> als der Zähler abdeckt — der Quotient kann dann nur **zu klein** sein. Das
> Ergebnis ist eine **untere Schranke** und wird so gezeigt: **„≥ 3,25"**, mit
> dem Satz *„<Gerät>: Strom ohne Wärmemessung enthalten"*. ADR-002/**P4**
> verbietet eine *falsche* Zahl, nicht eine *wahre Schranke*.
>
> ⛔ **In der Gegenrichtung gibt es keine Schranke.** Steht im **Zähler** Wärme,
> deren Strom fehlt, kippt die Zahl nach **oben**; dort sperren
> `GRUND_GERAETE_VERSCHIEDEN`, `GRUND_FREMDWAERME` und
> `GRUND_GERAETE_VERSCHIEDENE_MONATE` unverändert. Ebenso `GRUND_ZEITRAUM`: Die
> Richtung ist unbekannt, und eine Schranke ohne bekannte Richtung ist keine.
>
> ⛔ **Der PDF-Jahresbericht liest weiterhin `arbeitszahl`** — eine Zahl ohne
> sichtbares „≥" im Druck wäre genau das, was P4 verbietet.
>
> ⚠ **E1 ist damit nicht aufgeweicht:** Eine Kennzahl **eines Geräts** entsteht
> unverändert nur, wo Zähler und Nenner dasselbe Gerät und dieselbe Funktion
> meinen. Die Systemzahl ist eine dritte Größe mit eigenem Namen, und im Block
> steht die Zahl **je Gerät** direkt daneben.

**In *Cockpit → Monat*** (`api/routes/aktueller_monat/waerme.py::waerme_klima_monat`) gelten drei Regeln, die nur
diese Sicht braucht — sie ist die einzige mit Vier-Quellen-Auflösung und laufendem Monat zugleich:

```text
Zeitraum versetzt   ⇔ genau EINE von {wp_waerme_kwh, wp_strom_kwh} misst nur einen Ausschnitt des Monats (Teilzeitraum)
Kennzahl je Gerät   = Zeile des Geräts, wenn sie eine Menge trägt (Strom > 0 oder Wärme > 0)
                      sonst Kanal-Zeile des Geräts (Faltung wie eine Monatszeile)
                      sonst Tagesmengen des Geräts im Monat
Funktions-Eingänge  = Monatszeile, wenn sie eine Menge trägt — sonst Faltung derselben Geräte-Mengen (S5)
```

* **Zeitraum-Versatz** (SOLL §4.2 Fall 3, #361): Der Quotient wäre einer aus zwei Zeiträumen — `GRUND_ZEITRAUM`
  sperrt die Systemzahl (keine Schranke, die Richtung ist unbekannt) und jede Funktion (§3.5d). Messen beide Seiten
  denselben Ausschnitt, gibt es keinen Versatz. Bewusst **nicht** aus „Tagen mit Wert" erkannt: das kann „das Gerät
  stand" nicht von „der Sensor fehlte" unterscheiden.
* **Ersatz leerer Gerätekennzahlen** (HA-Bauform E4d, N-472/A-5): Den Dienst `lade_kennzahlen_je_geraet` speisen die
  Monatszeilen, die es im laufenden Monat nicht gibt; ersetzt wird nur, was leer ist, und die Kanal-Zeile geht der Tagesebene vor.
* **S5 anlagenweit** (WK-16i, N-503): Die Eingänge der Funktions-Arbeitszahlen und die Deckung je Funktion kommen aus der
  Monatszeile, wenn sie eine Menge trägt, sonst aus der Faltung der Geräte-Mengen — sie steht an einer Stelle
  (`services/waerme_klima_block.py::funktions_eingaenge_der_anlage`).

Die Systemarbeitszahl bekommt die **sperrende** Kette ohne die beiden Schranken-Glieder (Bauarten gemischt, Geräte
ohne Wärme): Anwender-Angabe, Zeitraum-Versatz, verschiedene Geräte. Code-Orte (RF-67): die
Phase `_wp_abgrenzung` (R2-Lagen, S5, SOLL §3.2b, Schranken-Eingang, sperrende Kette), `_kennzahlen_aus_kanal_zeilen`
und `_kennzahlen_aus_tagesebene`; Proben `test_rf67_aktueller_monat_pv_strings_phasen.py`.

#### 3.5b-H Die **Arbeitszahl ohne Zusatzheizung** — Ausweis-Zahl neben der Hauptzahl (P-433-3, 25.10.2026)

Wer den Heizstab-Strom als kumulativen Zähler erfasst (*Strom Zusatzheizung*, `heizstab_strom_kwh`; Fall **H-B**:
Heizstab hinter dem WP-Zähler), bekommt neben der Arbeitszahl eine zweite, gerechnete Zahl:

```text
Arbeitszahl ohne Zusatzheizung = (Zähler der Hauptzahl − Heizstab-Strom)
                               ÷ (Nenner der Hauptzahl − Heizstab-Strom)      Heizstab mit Wirkungsgrad 1
```

SoT: `core/berechnungen/waermepumpe_kennzahl.py::arbeitszahl_ohne_zusatzheizung(system, heizstab_kwh)`. Eingang ist
die **fertige Hauptzahl** der Sicht — am Tag die Systemarbeitszahl, im Komponenten-Hub und je Monatszeile die
Arbeitszahl des Geräts. Damit sind der Kühlstrom-Abzug (E7/Option A) und die Sperren **geerbt**: ohne Hauptzahl
keine zweite, mit demselben Grund; eine Schranke (≥) wird keine zweite Zahl. Eigene Gründe: *„Zusatzheizung größer
als der Gerätestrom"* (Nenner ≤ 0), *„Wärme nicht größer als die Zusatzheizung"* (Zähler ≤ 0); Herkunft
*„gerechnet: Heizstab mit Wirkungsgrad 1 abgezogen"*. Mengen: Tag `TAGESDETAIL_AUSGABE` → `wp_heizstab_kwh`;
Monat `imd_typ_beitrag` (`wp_heizstab`) → Hub und `WpFakten.heizstab_kwh` → Cockpit → Monat; Jahr = Σ der Monate
(Übersicht → Jahreskopf). **Geräte-Regel der anlagenweiten Sichten** (Tag, Monat, Jahr;
`waerme_klima_block.ohne_zusatzheizung_felder`): die Zahl nur, wenn jede Wärmepumpe mit Strom-Beitrag einen
Heizstab-Zähler trägt (`WpFakten.geraete_mit_strom ⊆ geraete_mit_heizstab`, im Jahr die Vereinigung über die Monate),
sonst *„nicht alle Geräte melden Zusatzheizung"*; der Hub rechnet je Gerät.

> ⛔ **Keine Wirkung auf Mengen, Ersparnis, CO₂, Community oder HA-Sensoren.** Der Heizstab-Strom ist eine Teilmenge
> des Gerätestroms (kein Komponenten-Beitrag, keine Bilanz-Kategorie); die Hauptzahl bleibt die Zahl, die eedc
> bewertet (#432).

#### 3.5b-A Die **Achsen des Geräts** entscheiden über die Funktions-Arbeitszahl (WK-16h, 15.09.2026)

**Die Frage:** *„Für welche Funktion darf es überhaupt eine eigene Arbeitszahl geben?"*

| | |
| --- | --- |
| **Wer antwortet** | die **Registry** — `core/field_definitions/bedingungen.py::wp_waerme_achsen`, über `feld_urteil(...) == URTEIL_GILT` auf `heizenergie_kwh` bzw. `warmwasser_kwh` |
| **Wer sie auswertet** | `core/berechnungen/waermepumpe_kennzahl.py::arbeitszahl_je_funktion(achsen=…, gesamt=…)` — **eine** Stelle für alle fünf Aufrufer |
| **Anlagenweit** | `services/waerme_klima_block.py::achsen_der_anlage` — Vereinigung über die Geräte, die im Zeitraum **Strom beitragen** |
| **Ergebnis je Bauart** | `brauchwasser` ⇒ {Warmwasser} · `luft_luft` ⇒ {Heizen} · sonst beide |

**Die Regel in drei Zeilen:**

1. Eine Achse, die nicht gilt, bekommt `ARBEITSZAHL_GILT_NICHT` — **weder Wert noch Grund**.
2. Gilt genau **eine** Achse und hat die eigene Rechnung keinen Wert, tritt die
   **Gesamt-Arbeitszahl** an ihre Stelle: Strom und Wärme sind per Bauart dieser
   Funktion zugeordnet.
3. Sonst gilt die eigene Rechnung der Funktion (§3.5d).

> ⭐ **Die Grund-Rangfolge fällt daraus heraus, ohne zweite Regel.** An einem
> Ein-Achsen-Gerät ohne Wärmemengenzähler sagt die Gesamtzahl *„kein
> Wärmemengenzähler zugeordnet"* — und das ist der zutreffende Grund; *„Strom
> nicht getrennt je Funktion gemessen"* nannte die falsche Seite, denn getrennte
> Stromzähler brächten ohne Wärmemessung keine einzige Kennzahl.
>
> ⛔ **Eine Schranke wird nie zur Funktions-Arbeitszahl** (`als_arbeitszahl`
> liefert dort `None`): Die Funktions-Zeilen haben keine Bauform für ein „≥",
> und eine Schranke ohne ihr Zeichen behauptete mehr, als sie weiß (**P4**).
>
> ⛔ **Sie ersetzt einen Grund, nie eine Zahl.** Wo die feinen Zähler eine
> Funktions-Arbeitszahl hergeben, bleibt sie stehen — sie ist eine Messung
> *dieser* Funktion, und der Gesamtzähler wäre der gröbere Nenner (K1: er misst
> Standby und Steuerung mit).
>
> ⚠ **`feld_urteil` und nicht `groesse_gibt_es_am_geraet`** — dieselbe Trennlinie
> wie in WK-15c: Jenes prüft `!= URTEIL_NEIN` und liefert an der Brauchwasser-WP
> für die Heiz-Achse `True`, weil die Bedingung dort **weich** ist. Für eine
> gemessene **Menge** ist das richtig, für eine **Kennzahl** zu weit.

#### 3.5b-V Verteilung des Wärme/Klima-Stroms und **Kosten je Funktion** (WK-16c, 14.09.2026)

**Die Frage:** *„Wohin ist der Strom dieses Geräts gegangen — und was hat es gekostet?"*
SoT der Aufteilung: `core/berechnungen/waerme_verteilung.py::verteile_geraet_strom`;
SoT der Eingänge, Preise und Perioden: `services/waerme_verteilung.py`.

**Die Segmente je Gerät** (Konzept Wärme/Klima Kap. 3 — der Erfassungs-Kanon entscheidet
je Gerät, welche **Familie** gilt; addiert wird erst danach, Kap. 7/E1):

```text
Summanden-Familie (getrennte Strommessung, mindestens eine gepflegte Achse):
    heizen      = strom_heizen_kwh                     (gemessen)
    warmwasser  = strom_warmwasser_kwh                 (gemessen)
    kuehlen/lueften/entfeuchten = die Betriebsart-Zähler, NUR wenn gemessen  (K4/W-16; je Betriebsart, N-845 —
                                  eine abgeleitete Betriebsart daneben bleibt im Rest system)
    system      = wp_strom_aufteilung(...).nicht_aufgeteilt_kwh              (K5)
  ⇒ Σ Segmente = Menge des Geräts

Teilmengen-Familie (sonst, wenn eine Betriebsart-Aufteilung vorliegt):
    heizen … entfeuchten = modus_strom_zeile(...)      (je Betriebsart Zähler, sonst abgeleitet — N-845;
                                                        Marke je Segment aus herkunft_je_betriebsart, Schnitt 2;
                                                        über Perioden gefaltet: verschieden ⇒ beides)
    ohne_modus  = max(0; modus_bezug − Σ Teilmengen)                          (K5)
  ⇒ Σ Segmente = Bezugsmenge der Aufteilung

sonst: keine Segmente — die Menge bleibt, die Differenz wird GENANNT (W-17b).
```

⛔ **Nie beide Familien für dasselbe Gerät.** Ein **abgeleiteter** Modus-Split verteilt
die Menge, die die Summanden schon tragen — ihn danebenzustellen zählte denselben Strom
zweimal (W-16b). Die Weiche ist dieselbe, die `wp_strom_aufteilung` für die **Menge**
stellt; sie steht an **einer** Stelle.

⚠ **Zwei Reste, nie addiert:** `system` (*System/Standby*) ist der **Zähler**-Rest —
Gesamtzähler minus Summanden-Achsen, also Steuerung, Umwälzpumpen, Standby (WK-16d).
`ohne_modus` ist der **Modus**-Rest — Stunden ohne Signal, nicht gemessene Betriebsarten.
Sie beschreiben zwei **verschiedene** Aufteilungen derselben Menge; ein Gerät trägt immer
nur einen von beiden.

**Die Kosten je Funktion:**

```text
Kosten(Segment, Monat) = kWh(Segment, Monat) × TarifFakten.wp_preis_cent(Monat) / 100
Kosten(Segment, Zeitraum) = Σ über die Monate
Preis(Segment, Zeitraum)  = Kosten × 100 / kWh      (mengengewichtet)
```

⭐ **Der Preis kommt aus den Monats-Fakten und wird nicht selbst aufgelöst**
(ADR-002/**P8**): `TarifFakten.wp_preis_cent` mit den Tarifen zum **Monatsersten** — mit **eigenem** Wärmepumpen-Tarif
dessen Kaskade (WP-Tarif, mit Zeitfenstern über den Netzbezug des Hauses gewichtet, `monats_fakten/tarif.py::_komponenten_preis`);
**ohne** ihn hängt die Wärmepumpe am Hauszähler und trägt dessen Preis mit der ganzen Kaskade — abgerechneter Monats-Ø →
gemessener Ø → Zeitfenster → Stammpreis (N-663). Der Tagespfad rechnet
(*„Tagestarif = Monatstarif je Tag"*), und genau deshalb steht hier eine Quelle statt
zweier. Über ein Jahr wird **je Monat** gerechnet; der gezeigte Preis ist der
mengengewichtete Mittelwert, damit `kWh × Preis = Kosten` aufgeht (**A6**).

⛔ **Es sind die Kosten des VERBRAUCHTEN Stroms, nicht des Netzbezugs.** Welcher Anteil
einer Gerätestunde aus der PV kam, ist ohne eine Zuteilungsannahme nicht bekannt —
dieselbe Begründung, mit der `monats_fakten/tarif.py::_komponenten_preis` den Zeittarif über
den **Haus**-Netzbezug gewichtet.

⚠ **Ein Segment unterhalb der Anzeigegenauigkeit erscheint nicht** (0,02 kWh). Steht ein
Gesamtzähler exakt auf der Summe seiner Achsen, ist der Rest ein Fließkomma-Wert; als
Zeile *„System/Standby 0,0 kWh"* stünde eine Größe im Bild, die es nicht gibt. **Die
Menge bleibt unberührt** (K1).

#### 3.5c Abgeleitete Heizwärme und die JAZ-Sperre (#263 K-2, Konzept §3.4/§3.5)

Ohne Wärmemengenzähler wird die Heizwärme aus dem modus-aufgeteilten Strom gerechnet:

```text
heizenergie_kwh = modus_strom_heizen_kwh × Heiz-Effizienz     # NUR wenn gepflegt
```

Die Heiz-Effizienz kommt je nach `effizienz_modus` aus `jaz` / `scop_heizung` / `cop_heizung`
(`heiz_effizienz_gepflegt`). ⚠ **Nie aus einem Default** — `PARAM_WAERMEPUMPE_DEFAULTS` trägt
`jaz: 3.5`, und wer den anwendet, erfindet für jede ungepflegte Wärmepumpe eine Wärmemenge und
damit eine Ersparnis, eine CO₂-Zahl und einen Kostenvergleich.

Geschrieben wird mit Quelle `auto:monatsabschluss` (`AUTO_AGGREGATION`, Priorität 3) und der
Provenance-Marke `jaz_modus_split`. **„Gemessen schlägt abgeleitet" folgt daraus per
Konstruktion:** `MANUAL` ist 1, `EXTERNAL_AUTHORITATIVE` 2 — beide gewinnen.

**Die eine Regel, die daraus folgt** — sie trennt *teilen* von *multiplizieren*:

| | darf abgeleitete Wärme verwenden? | warum |
|---|---|---|
| **teilt** Wärme durch Strom → JAZ/COP | **nein** | heraus käme exakt die gepflegte JAZ — eine Zahl, die nichts misst |
| **multipliziert** Wärme mit Preis / η / CO₂-Faktor | **ja**, mit Kennzeichnung | die Wärmemenge ist die beste verfügbare Schätzung |

Getragen wird die Sperre von `WpFakten.jaz_belastbar` (Fakten-Leser) bzw.
`heizwaerme_ist_abgeleitet(source_provenance)` (Direktleser). Sie hängt am **Wert**, nicht an der
Bauart: eine Luft-Wasser-WP ohne Wärmemengenzähler fällt unter dieselbe Regel, eine Klimaanlage
**mit** Zähler ist gemessen wie jede andere. Wächter:
`test_263_k2_modus_split.py::test_keine_jaz_stelle_rechnet_mit_abgeleiteter_waerme` (fünf Dateien,
sieben Formeln).

> ⚠ **Kühlen ersetzt keine Heizung (Konzept E-B).** `berechne_wp_ersparnis` und
> `co2_wp_ersparnis_kg` nehmen `strom_kuehlen_kwh` aus dem Vergleich heraus; die Kosten bleiben in
> `wp_kosten_euro` und werden als `kuehl_kosten_euro` eigens ausgewiesen. Default 0.0 ⇒ ohne Split unverändert.
>
> ⭐ **Dieselbe Abgrenzung gilt für die Arbeitszahl (W-14)** — sonst sähe ein Gerät, das im Sommer kühlt, aus wie eine
> schlechte Heizung.
>
> ⭐ **Und sie gilt für alle Funktionen ohne bewertete Nutzenergie (E4).**
> `arbeitszahl(..., strom_funktionsfremd_kwh=…)` bekommt heute **Kühlen + Lüften + Entfeuchten**
> aus einer einzigen Größe: `WpFakten.modus_strom_funktionsfremd_kwh` bzw.
> `ModusStromZeile.funktionsfremd_kwh` — eine Größe statt drei Summanden an jedem Aufrufer. **Abgezogen, nicht gesperrt:** die
> Mengen bleiben in jeder Bilanz, es ändert sich allein der Nenner.
>
> ⭐ **Und abgezogen wird nur, was im Nenner steht — SOLL §4.1, „Ergänzung zu E7"
> (Option A, Entscheid Gernot 12.09.2026).** Ein Abzug ist nur dann eine *Abgrenzung*, wenn die
> abgezogene Menge im Nenner **enthalten** ist. Die Bedingung steht als eigene Layer-Regel in
> `core/berechnungen/betriebsart_gemessen.py::funktionsfremd_abzug_kwh`:
>
> | Zweig | im Nenner enthalten? | Abzug |
> | --- | --- | --- |
> | **ohne** getrennte Strommessung | ja — `stromverbrauch_kwh` ist der Zählerstand des ganzen Geräts | ganz (**W-14**) |
> | F5, ein **Gesamtzähler** ist zugeordnet bzw. gepflegt | ja — der Nenner **ist** der Gesamtzähler (K1), und der trägt den Kühlstrom wie in Zeile 1 | **ganz** |
> | F5 ohne Gesamtzähler, **mit gemessenem** Betriebsart-Zähler | ja — die Menge addiert ihn zu den Achsen (**W-16**) | der **gemessene** Teil (**W-16b**) |
> | F5 ohne Gesamtzähler, **abgeleiteter** Modus-Split | **nein** — der Split *verteilt* `strom_heizen_kwh + strom_warmwasser_kwh` | **0** |
>
> ⭐ **N-845 (F9):** in der Stufe «fein» wird nur der **gemessene** Teil von Kühlen · Lüften · Entfeuchten abgezogen
> (`ModusStromZeile.funktionsfremd_gemessen_kwh`), sonst die ganze funktionsfremde Menge. Ohne Zähler ist das 0, mit lauter
> Zählern die ganze Menge — für Geräte, die nur eins von beiden tragen, ändern sich Arbeitszahl und Community-Werte nicht.
>
> ⭐ **Es entscheidet, ob es einen Gesamtzähler gibt, nicht die Vollständigkeit der Achse** (WK-16d) — er ist dann die Menge
> (K1), auch neben zwei gepflegten Achsen.
>
> **Warum das keine Ausnahme, sondern derselbe Grundsatz ist:** SOLL-§9-**E7** begründet an der
> Kategorie, dass eine *Verteilung* kein Nenner sein darf — *„eine Verteilung erbt jede Unschärfe
> ihres Schlüssels, eine Messung nicht."* Das gilt genauso, wenn eine Verteilung einen gemessenen
> Nenner **kürzt**: Aus `Messung − Verteilung` wird keine Messung. eedc trifft die Unterscheidung
> auf der **Additionsseite** bereits (`get_wp_strom_kwh` addiert nur den *gemessenen* Anteil) —
> Option A stellt die Symmetrie her, die dort schon stand.
>
> ⚠ **Zwei Namen für zwei Fragen.** `ModusStromZeile.funktionsfremd_kwh` bleibt die **Definition**
> („welche Betriebsarten haben keine bewertete Nutzenergie?") und trägt weiter Aufteilung, Balken
> und Restmenge (**K1**: die Mengen ändern sich nicht). `funktionsfremd_abzug_kwh` ist die
> **Abzugsregel**. Der Nenner liest `WpFakten.modus_strom_funktionsfremd_abzug_kwh` bzw.
> `TagesStapel.funktionsfremd_abzug_kwh`.
>
> ⛔ **Die Entscheidung fällt je GERÄT, nie anlagenweit** (K2). Eine Anlage darf ein F5-Gerät neben
> einem nicht-F5-Gerät haben; `WpFakten.hat_split` ist dort schon `any(...)`. Deshalb ist der Abzug
> ein aufsummiertes **Feld** und keine Property über den Anlagen-Summen.
>
> ⚠ **Die Funktions-Arbeitszahlen sind unberührt** (E7): Ihr Nenner ist der gemessene F5-Zähler,
> dort wird nichts abgezogen.
>
> ✅ **Der Community-Vergleich rechnet denselben Nenner:** eedc schickt `wp_strom_funktionsfremd_abzug_kwh` — die volle
> Definition (Kühlen · Lüften · Entfeuchten) **und** die Bedingung, also den fertigen **Abzug** statt einer Menge, aus der der
> Server einen bilden müsste.
>
> ⚠ **`wp_strom_kuehlen_kwh` bleibt unverändert die Menge** und wird weiter gesendet — sie ist die
> Auskunft über den Kühlbetrieb des Monats, und der Server wertet Mengen getrennt von Kennzahlen
> aus. Abgezogen wird sie dort nur, wenn `wp_strom_funktionsfremd_abzug_kwh` fehlt (ältere eedc-Version).
>
> ⚠ Monate, die ohne das Feld übertragen wurden, rechnen dort mit dem Kühlstrom-Abzug, bis sie erneut vollständig geteilt
> werden.



#### 3.5d Der Wärme-Vorschlag im Monatsabschluss: Strom derselben Funktion × JAZ, gekennzeichnet (B1, 05.09.2026)

Neben dem Modus-Split gibt es einen zweiten Weg zu einer **abgeleiteten** Wärme: der Vorschlag im
Monatsabschluss (`vorschlag_service`), der für *Heizwärme* und *Warmwasser-Wärme* `Strom × gepflegte
JAZ` anbietet (bzw. SCOP/COP je Funktion nach `effizienz_modus`). Es gilt die Regel aus
`core/berechnungen/waerme_vorschlag.py` (B1) — SOLL Wärme/Klima §6, Präzisierung F2–F5:

| Feld | Basis-Strom | Sprosse | wenn nicht … |
| --- | --- | --- | --- |
| **Heizwärme** | gemessener Heizbetrieb `betriebsart_strom_heizen_kwh` | F4 | … dann `strom_heizen_kwh` (getrennte Messung, F5), sonst **kein Vorschlag** |
| **Warmwasser-Wärme** | `strom_warmwasser_kwh` (getrennte Messung, F5) | F5 | ohne getrennte Strommessung **kein Vorschlag** — die Menge steckt im Vorschlag *Wärme gesamt* |
| **Wärme gesamt** (`waerme_kwh`) | `stromverbrauch_kwh` (F2) — **nur ohne getrennte Strommessung und ohne fremde Spur** in der Zeile: kein gemessener Kühl-/Lüft-/Entfeucht-Strom, keine Kältemenge, kein getrennter Warmwasser-Strom | F2 | sonst **kein Vorschlag**. Der F2-Zweig steht hier, nicht unter *Heizwärme* (N-391), und er braucht die gepflegte **JAZ** — eine Funktions-Arbeitszahl (SCOP/COP) auf dem Gesamtstrom ergäbe eine Menge, die keine Funktion beschreibt |

**Der Vorschlag trägt die Marke `jaz_vorschlag`** (`REGEL_JAZ_VORSCHLAG`, zweite Regel neben
`jaz_modus_split`): der Client meldet sie beim Übernehmen zurück (`abgeleitet_felder`), die
Provenance behält sie, und `heizwaerme_ist_abgeleitet` / `warmwasser_ist_abgeleitet` sperren die
Arbeitszahl (`wp_waerme_abgeleitet` zählt **beide** Funktionen, B1). Multiplizieren (Ersparnis,
CO₂) bleibt erlaubt — mit Kennzeichnung. Die Beschreibung des Vorschlags sagt es dem Anwender:
*„Geschätzt: 254 kWh (Strom Heizbetrieb) × JAZ 3,5 — keine Messung"*.

⚠ **Die Bauart entscheidet hier nichts** (R1, ADR-002/P13): ob der
Gesamtstrom der Heizstrom ist, sagt die Beleglage der Zeile, nicht `wp_art`. Proben:
`test_waerme_vorschlag_b1.py`.

**Alle berechneten Vorschläge des Monatsabschlusses** (`vorschlag_service.py::VorschlagService._get_berechnete_werte`,
nur an einem Gerätefeld, `investition_id` gesetzt; die Liste sortiert `get_vorschlaege` nach Konfidenz — Vormonat 80,
Vorjahr 70, Ø 12 Monate 50):

```
Wärme (Heiz-/WW-/Gesamt) = round(Basis-Strom × Arbeitszahl, 1)          Konfidenz 60 · berechnung · Marke jaz_vorschlag
    Arbeitszahl:  Wärme gesamt → jaz (N-391)
                  Heiz/WW: effizienz_modus gesamt_jaz (Default) → jaz · scop → scop_heizung | scop_warmwasser
                           getrennte_cops → cop_heizung | cop_warmwasser · anderer Modus → keine
                  keine oder 0 ⇒ kein Vorschlag
Gesamtstrom (stromverbrauch_kwh) = round(strom_heizen_kwh + strom_warmwasser_kwh, 1)
                                   nur bei getrennter Strommessung und beiden Werten   Konfidenz 95 · berechnung
Speicher-Ladepreis (speicher_ladepreis_cent) = round(effektiver Ladepreis des Monats, 2)   (#264, R15-2)
    stundengewichtet aus Netzladung × Strompreis-Mitschrift, Fenster Monatserster … Monatsletzter (`speicher_wirtschaftlichkeit.berechne_effektiver_ladepreis`)
    Konfidenz 90 bei Quelle dyn-tarif | boersenpreis, sonst 55 (Text nennt dann die Abdeckung in %)
    ohne Preis oder bei einem Fehler im Lesen: kein Vorschlag (der Abschluss stirbt nie daran)
km aus Tachostand (km_gefahren) = round(km_stand − km_stand des Vormonats, 0)        Konfidenz 95 · berechnung
    nur mit beiden Ständen und Ende ≥ Anfang — ein rückwärts laufender Stand gibt keinen Vorschlag (#407, #396)
km aus Jahresfahrleistung       = round(jahresfahrleistung_km / 12, 0)                Konfidenz 30 · parameter
    nur bei gepflegter Jahresfahrleistung > 0
```

Code-Orte (RF-84): `_wp_vorschlaege` (Wärme mit `_arbeitszahl`, Gesamtstrom) · `_speicher_ladepreis` ·
`_eauto_km` (Tachostand, Jahresfahrleistung). Proben: `test_vorschlag_ladepreis_r15_2.py`, `test_407_tachostand.py`,
`test_rf83_community_vorschlag_korrektur_phasen.py`.

#### 3.5d Arbeitszahl je Funktion und die Arbeitszahl Kühlen (W-4 · W-5)

**Alle vier Arbeitszahlen kommen aus derselben Funktion** (`core/berechnungen/waermepumpe_kennzahl.py`),
und das ist der Punkt: Was für eine gilt, gilt für alle.

```text
Arbeitszahl gesamt     = waerme_kwh              ÷ (strom_kwh − funktionsfremd_ABZUG_kwh)
Arbeitszahl Heizen     = heizenergie_kwh         ÷ strom_heizen_kwh
Arbeitszahl Warmwasser = warmwasser_kwh          ÷ strom_warmwasser_kwh
Arbeitszahl Kühlen     = nutzenergie_kuehlen_kwh ÷ betriebsart_strom_kuehlen_kwh
```

| | Voraussetzung | Grund, wenn sie fehlt |
|---|---|---|
| **je Funktion** (W-4) | `getrennte_strommessung` **und** die zugehörige Wärmemenge | `GRUND_STROM_NICHT_JE_FUNKTION` |
| **Kühlen** (W-5) | Kühlstrom **und** Kältemengenzähler | `GRUND_KEINE_KAELTEMENGE` · `"kein Kühlbetrieb in diesem Zeitraum"` · nur Tag: `GRUND_KEINE_KAELTE_ABGEGEBEN` (Zähler meldet 0 bei Kühlstrom > 0) |

> **Kühlen am Tag (Bauschnitt 6).** Die Kältemenge eines Tages kommt aus
> `get_tagesdetail_kwh` (`wp_kaelte_kwh`) — **Gerätefeld, sonst Σ Innengeräte, nie addiert**
> (`geraetefeld_oder_innengeraete`, dieselbe Regel wie der Monat), im **Fenster der Tageszeile**
> wie der Kühlstrom (N-435). Der Kühlstrom ist der des Tages-Stapels. ⚠ **Die Geräte-Deckung
> prüft der Tag selbst:** Kälte trägt jedes Gerät mit Zähler bei, Kühlstrom nur, wer den Stapel
> besteht; deshalb vergleicht er beide Geräte-Mengen (`deckung_aus_geraeten`, die seit N-441
> die **Identität** prüft statt der Anzahl) statt die Deckung aus dem Monat zu übernehmen — sonst stünde die Kälte
> eines herausgefallenen Geräts im Zähler und sein Strom nirgends.

⚠ **Die R2-Sperren gelten für alle vier** — Anwender-Angabe `abgrenzung`, abgeleitete Wärme,
**gemischte Bauarten**, Geräte ohne Wärme, Zeitraum-Versatz, **verschiedene Geräte** und
**verschiedene Monate** (die letzten beiden seit N-441; die Kette steht in `abgrenzungs_grund`).
Die Kette `abgrenzungs_grund` sperrt dabei die **anlagenweite** Zahl. Die zwei Funktions-Kennzahlen und Kühlen
bekommen in Monat, Jahr und Tag ihren Grund **je Funktion** aus `abgrenzung_je_funktion` (SOLL §3.2b), und dann gilt
nur er — `arbeitszahl_je_funktion` liest `abgrenzung_verletzt` allein ohne dieses Dict (Hub je Gerät). «Verschiedene
Geräte» erreicht die Funktionen dort als Deckung je Funktion (beidseitig gezählt), «verschiedene Monate» im Jahr als
Perioden je Funktion — nicht über die N-441-Glieder der Kette.

> **R2/Bauart** (`GRUND_BAUARTEN_GEMISCHT`, SOLL §5): Trägt ein Block eine
> Luft-Wasser-Wärmepumpe **und** eine Luft-Luft-Split-Klimaanlage, gibt es **keine gemeinsame
> Kennzahl** — verschiedene Nutzenergie, verschiedene Vergleichsmaßstäbe. Die **Mengen** bleiben
> summiert (§5: *„Mengen dürfen nebeneinander stehen, eine gemeinsame JAZ nicht"*), und im
> Komponenten-Hub behält jedes Gerät seine eigene Zahl. ⭐ Erkannt aus den **Stammdaten**
> (`ist_luft_luft_waermepumpe`), nicht aus einer Messreihe — damit ist es nach
> `waerme_deckt_nicht_alle_geraete` die **zweite** Lage, die eedc selbst erkennt. Sie steht
> **vor** ihr in der Reihenfolge: Der allgemeinere Grund riete zu einem Wärmemengenzähler, den
> eine Split-Klimaanlage bauartbedingt nicht haben kann.

> **Die Bauart-Zählung der Monats-Fakten** (`monats_fakten/roh.py::_RohMonat._falte_wp`): je WP-Zeile mit
> Strom > 0 zählt das Gerät als Split-Klimaanlage (`ist_luft_luft_waermepumpe`) **oder** als klassische Wärmepumpe —
> `WpFakten.geraete_luft_luft` / `geraete_luft_wasser`; beide > 0 ⇒ `bauarten_gemischt`. Gezählt wird je Zeile, also je
> Gerät und Monat; ein stillstehendes Zweitgerät sperrt nichts. Der Zähler bleibt bewusst bei „Strom > 0" und nicht bei
> der Geräte-Regel des Nenners (`zaehlt_fuer_geraete_regel`, nach Abzug des funktionsfremden Stroms): er zählt
> Stammdaten, nicht den Nenner — ein reines Kühlgerät bleibt ein Gerät der Anlage.

> **Warum die Arbeitszahl Kühlen nicht „SEER" heißt** (Entscheid, 26.08.2026): SEER ist eine
> genormte Größe aus definierten Prüfstandsbedingungen. Was eedc bildet, ist der Quotient zweier
> Zähler über einen Zeitraum. Sie „SEER" zu nennen behauptete eine Vergleichbarkeit mit
> Datenblatt-Werten, die sie nicht hat. Anwender-Fassung:
> [Wärme & Klima §3](HANDBUCH_WAERME_KLIMA.md#3-was-eedc-bewusst-nicht-sagt).

> **Warum keine geschätzte Kältemenge:** Aus einem angenommenen Wirkungsgrad käme genau der
> Faktor zurück, mit dem gerechnet wurde — dieselbe Zirkularität, die §3.5c für die abgeleitete
> Heizwärme beschreibt, nur auf der Kälte-Achse.

**Nutzenergie Lüften und Entfeuchten** (`WpFakten.nutzenergie_lueften_kwh`, `.nutzenergie_entfeuchten_kwh`; E4, N-398): je
Zeile `core/berechnungen/betriebsart_gemessen.py::nutzenergie_ohne_kennzahl_kwh` — Gerätefeld `betriebsart_nutzenergie_lueften_kwh`
bzw. `…_entfeuchten_kwh`, sonst Σ Innengeräte, nie addiert (`_aufgeloest`); der Monat ist die Summe je Zeile über die Geräte
(`roh.py::_RohMonat._falte_wp`), ohne Zähler 0. Es sind **Mengen ohne Kennzahl** — die Nutzenergie Heizen trägt die Heizwärme
nach D1, die Kältemenge die Arbeitszahl Kühlen, Lüften und Entfeuchten keine: eedc kennt ihren Nutzen nicht (erfasst, nicht
bewertet). Die Mengenzeile erscheint nur mit Zahl (*Cockpit → Monat/Jahr*, Komponenten-Hub).

> **Die Tageszahlen von *Cockpit → Tag*** (`api/routes/energie_profil/tag.py::get_tag_detail`, Phasen RF-71). Neben
> den vier Arbeitszahlen trägt die Tag-Antwort drei Größen, deren Regel nur dort steht:
>
> ```text
> Tages-SOLL PV         = round(pv_prognose_kwh × Lernfaktor(openmeteo), 1); ohne Prognose oder ohne Lernfaktor die
>                         Prognose selbst (None bleibt None)                                  — Phase _tages_soll_pv
> Netzbezugspreis (Tag) = Slot-Ø des Tages (lade_slot_kosten_je_tag → mittel_cent), sonst der Arbeitspreis des Monats
>                         (baue_finanz_zeile mit der Monatsdaten-Zeile; bei dynamischem Tarif ihr abgerechneter Monats-Ø);
>                         Herkunft = die des Slot-Tags, ohne Slot-Tag None (SOLL P-2; dieselbe Quelle wie die
>                         Tages-Tabelle, sonst die F-18-Klasse)                                — Phase _tag_preis
> SOLL-Erreichung (Tag) = PV des Tages ÷ Tages-SOLL PV × 100 (ergebnis.quote, nur mit SOLL > 0 und Erzeugung; Päckchen BB —
>                         bis dahin teilte der Client zwei Antworten); PV des Tages = Layer pv_erzeugung_ohne_sonstige_kwh
>                         auf der Tag-Zeile von tage-werte: «erzeugung», an einem Tag mit lieferndem sonstigem Erzeuger
>                         mit Zähler «pv_anlage» + «bkw» (N-854; Weiche der Zeile, nicht in der Antwort)
>                                                                                            — Phase _speicher_und_soll
> Nenner je Funktion    = Strom Heizen bzw. Warmwasser aus der Faltung funktions_eingaenge_der_anlage, wo sie > 0 trägt,
>                         sonst der Tageswert samt seiner None-heit (_nenner_der_funktion — nur die Faltung kennt die
>                         Ein-Achsen-Regel R-4); Zähler = die Tagessumme (aufgelöste Heizwärme D1, Warmwasser)
>                                                                                            — Phase _funktions_deckung
> ```
>
> Code-Orte je Phase: `_tag_laden` (Tageseingänge `tages_eingaenge`, W-18-Grund, Ladepreis) · `_wp_strom_je_geraet`
> (R-4/N-482/N-491, Tages-Stapel) · `_waerme_tag` (D1 je Gerät, N-391b) · `_geraete_mengen` (D-Sicht 3, Schranken-Eingang) ·
> `_funktions_deckung` (§3.2b, Kühlen beidseitig) · `_abgrenzung_tag` (R2/Bauart nur über Geräte mit Strom des Tages, §4.2 Fall 1
> und N-441 aus den Monats-Fakten des Monats für die anlagenweite Zahl; je Funktion der Grund aus der Tages-Deckung
> von `_funktions_deckung` — N-441 wirkt dort nicht) · `_schranke_und_kasten` (E1b: die Gegenrichtung am Tag gezählt,
> W-18-Kurzformen, Systemarbeitszahl) · `_arbeitszahl_je_funktion` (N-348, Kühlen) · `_antwort`. Proben: `test_rf71_tag_phasen.py`.

#### 3.5e Anzeige-Regeln der Betriebsart-Aufteilung (W-17 · W-17b · W-18)

Drei Regeln, die keine Formel sind und trotzdem in jede Sicht gehören:

| Regel | Kurz |
|---|---|
| **Zeit ist nicht additiv** (W-17) | `modus_abdeckung_h` wird über **Tage** summiert, über **Geräte** maximiert (`abdeckung_ueber_geraete`). Zwei Geräte mit je 18 h ergeben 18, nicht 36. |
| **Eine Aufteilung nennt ihre Grundmenge** (W-17b) | Der Balken bezieht sich auf `modus_strom_bezug_kwh`, die Kachel darüber auf `strom_kwh`. Weichen sie ab, steht die Zeile *„Aufgeteilte Menge"* darunter. |
| **Ein fehlender Wert nennt seinen Grund** (W-18) | Drei unterscheidbare Zustände (`core/tageswert_grund.py`): kein Zähler · zugeordnet, aber für diesen Tag ohne Zählerstände · Zählerrücksprung. **Der Grund wird hergeleitet, nie behauptet** — `arbeitszahl(waerme_fehlt_grund=…)` nimmt ihn entgegen, weil der Layer ihn nicht kennen kann. |

#### 3.5f Wetternormierung — Strom je Heizgradtag (SOLL §4.1, 12.09.2026)

**Layer:** `core/berechnungen/heizgradtage.py` · **Eingabe-Builder:**
`services/mitteltemperatur.py::lade_heizgradtage_je_monat` · **Anzeige:** Komponenten-Hub →
Wärme/Klima → Vergleich, Achse *Saison*.

```
HDD_Tag   = max(0; 15 °C − Tagesmittel der Außentemperatur)     # Heizgrenze = HEIZGRENZE_C
Kd_Monat  = Σ HDD_Tag über die Tage MIT Temperatur
kWh/Kd    = Σ Heizstrom (F5) ÷ Σ Kd   über ein Saison-Fenster
```

**Der Zähler ist der getrennt gemessene Heizstrom** (`strom_heizen_kwh`, im Hub als
`jaz_je_monat[].heizen_nenner_kwh`). Warmwasser geht nie ein — es hängt nicht vom Wetter ab —, der
Gesamtstrom nie, weil er es enthält. Ein aus dem Betriebsmodus abgeleiteter Heizstrom ist eine
**Verteilung** und kein Zähler (dieselbe Kategorie wie SOLL-§9-E7); ein *gemessener*
Betriebsart-Zähler *Heizen* scheidet zusätzlich aus, weil er den Warmwasser-Strom enthält
(`MESSBARE_MODI`, N-336).

**Die Vorrangkette des Nenners ist KÜRZER als die der Ø-Anzeige** (Entscheid K-2): Stufe 1
(Stundenmittel) und Stufe 2 (Tages-Min/Max) ja, **Stufe 3 (gepflegter
`Monatsdaten.durchschnittstemperatur`) nein**. `max(0; 15 − T)` ist **konvex** — in einem
Übergangsmonat mit Tagen beidseits der Heizgrenze unterschätzt der Weg über den Monatsmittelwert die
Summe. Ein Monat, der nur einen gepflegten Ø trägt, bekommt deshalb keine Kd, sondern den Grund.

**Die Zahl ist eine SAISON-Größe, nie ein Monatsquotient** (Entscheid K-3): Grundlast,
Warmwasser-Beimischung und Takt-Verluste skalieren nicht mit den Heizgradtagen und dominieren den
Übergangsmonat; im Sommer gibt es gar keinen Nenner (0 Kd). Über ein Saison-Fenster verschwindet der Effekt. Die
Fenster-Summe wird **neu gerechnet, nie gemittelt** (SOLL §5), und ein Monat geht nur ein, wenn er
**Heizgradtage und Heizstrom** trägt.

**Wo nichts steht, steht der Grund** (SOLL §3.3/S3): keine Temperaturreihe · Reihe jünger als die
Verbrauchshistorie (mit dem Monat ihres Beginns) · kein getrennt gemessener Heizstrom · Fenster ohne
Heizgradtage. **Eine normierte Arbeitszahl gibt es nicht** — sie ist bereits ein Quotient.

#### 3.5g Steuerungs-Sensoren der Wärmepumpe (HA-Export E2/P4/P7/P8)

**Orchestrator:** `api/routes/ha_export/geraete_fenster.py::_wp_steuerung_und_plan` (je Wärmepumpe, gerufen von
`investition_sensoren.py::_wp_sensoren`; Phasen RF-76) · **gemeinsamer Eingang:** der Fenster-Kontext
`services/ha_export_fenster.py::FensterKontext` (einmal je Anlage aus Prognose, Preis und Bezugspreisen) · **Formeln:**
`core/berechnungen/fenster.py` (`bestes_fenster`, `kosten_profil`, `verteile_auf_guenstigste`) über
`ha_export_fenster.fenster_fuer_menge` · **Anwender-Referenz:** `docs/SENSOR-REFERENZ.md`, «Stufe 3 je Gerät — Fenster mit
Betrag». Hier wird **kein** Fenster gerechnet — die Phasen sagen nur, welche Menge, welche Dauer und welche Frist für
dieses Gerät gilt. Slots liegen auf der backward-Achse (Slot `h` deckt `[h−1, h)`, s. «Backward-Slot-Konvention»).
**Verteilung (seit 10.12.2026):** die Geräte-Fenster einer Anlage teilen sich den Überschuss —
`services/ha_export_fenster.py::FensterVerteilung` (Träger des Rests, je Anlage und Rechenlauf), Abzüge im Layer
`fenster.py::ueberschuss_nach_fenster` / `ueberschuss_nach_verteilung`; Regel im Block «Verteilung» unten.

| Phase (Code-Ort) | Sensor | Regel |
|---|---|---|
| E2 `_warmwasser_betrieb` | `wp_warmwasserbetrieb` | an, wenn der live gelesene Betriebsmodus (`modus_map`, #398) Warmwasser ist; ohne Modus-Zuordnung **kein** Sensor |
| P4 `_warmwasser_fenster` | `wp_warmwasser_fenster_ab` | s. Formelblock; ohne Menge oder ohne Fenster kein Sensor |
| P7 `_heizfenster` | `wp_heizfenster_stunden` | günstigste Stunden der erwarteten Heizzeit; ohne WP-Stundenprofil (N-332) oder ohne Verteilung kein Sensor |
| P8 `_kuehlfenster` | `wp_kuehlfenster_ab` | Kühl-Zähler **und** Kühlstrom-Menge; Frist = Spitzen-Slot der Temperatur |

Ohne Fenster-Kontext (kein Preis **und** kein Überschuss) entsteht nur E2.

```
P4  Monate     = die letzten 3 abgeschlossenen Monate (_MENGE_MONATE)
    Menge      = Σ wp_strom_warmwasser (imd_typ_beitrag, gemessen)        wenn ein Monat gemessen ist UND Σ > 0
               = Σ modus_strom_zeile(…).warmwasser_kwh (abgeleitet)       sonst                        # F-56
    je_Tag     = Menge ÷ Σ Kalendertage dieser Monate (nur Monate mit Zeile)
    Fenster    = fenster_fuer_menge(ctx, je_Tag, dauer_h = 2, verwendung = "waermepumpe",            # N-851
                                    frist_slot = min(24, ctx.frist_slot oder 24))                     # N-544
    kosten_cent             = round(Fenster.kosten_cent_kwh × je_Tag)
    ersparnis_cent_vs_jetzt = round(−Fenster.delta_vs_jetzt × je_Tag)      (None ohne Vergleich)

P7  Heizzeit   = Slots i mit WP-Profil[i] > 0 und i ≥ ctx.jetzt_slot
    Verteilung = verteile_auf_guenstigste(ctx.kosten_fuer("waermepumpe"), WP-Profil, Heizzeit)  # gleiche Menge, günstigere Stunden; N-851
    Wert       = Anzahl der gewählten Slots;  guenstige_heizstunden = "(h−1) % 24 : 00" je Slot h  # N-544: Beginn
    ersparnis_cent_vs_profil = round(Verteilung.ersparnis_cent);  heizzeit_stunden = |Heizzeit|

P8  Bedingung  = kuehl_je_monat nicht leer  ∧  hat_kuehl_zaehler(Gerät, Zeilen, Mapping, Quellen)   # Zähler, keine Kältemenge
    je_Tag     = Σ Kühlstrom der letzten 3 abgeschlossenen Monate ÷ Σ Kalendertage derer davon mit Kühlstrom-Eintrag
    Spitze     = Slot der höchsten Temperatur in ctx.temperatur_c[0 … 24]
    Fenster    = fenster_fuer_menge(ctx, je_Tag, dauer_h = 2, frist_slot = Spitze, verwendung = "waermepumpe")  # N-851
                 nur wenn je_Tag > 0 und Spitze ≥ ctx.jetzt_slot                                    # N-544: Frist = Spitze
    temperatur_max_um = "Spitze % 24 : 00" (Zeitpunkt, kein Slot-Beginn); ueberschuss_kwh_im_fenster = Σ Rest[ab … bis)
                 (Rest vor dem eigenen Abzug, s. «Verteilung»)

Verteilung  (je Anlage und Rechenlauf, REST get_all_sensors und MQTT publish_anlage_sensors gleich; seit 10.12.2026)
    Reihenfolge = Wärmepumpen nach id (je Gerät P4, P7, P8), dann sonstige Verbraucher (P9) nach id
                  — die Antwort behält ihre Reihenfolge (Platzhalter, aufgelöst nach allen Geräten)
    Rest        = Kopie von ctx.ueberschuss_kwh (bei 48 Slots ab Slot 25 der Überschuss für morgen, s. unten);
                  jedes Fenster rechnet auf dem Kontext mit Rest
                  (kontext_mit_rest: Kostenreihen aus dem Rest, Preise, Frist und Achse wie ctx)
    P4/P8/P9    Abzug je Slot des Fensters = min(Rest; Menge ÷ Dauer)                 # ueberschuss_nach_fenster
    P7          einmal je Anlage, bei der ersten Wärmepumpe der Reihenfolge (nach ihrem Warmwasser);
                jede weitere trägt dasselbe Fenster, ohne Abzug
                Abzug je gewählter Stunde = min(Rest; max(0; zugeteilt − WP-Profil der Stunde))   # nur die Mehrmenge
                (zugeteilt = Verteilung.mengen; das Profil steckt schon im Verbrauch, aus dem der Überschuss entsteht)
    Schwelle    Rest < 0,00005 kWh nach einem Abzug ⇒ 0; sonst ungerundet; unberührte Slots bleiben, wie sie sind
    nicht aktiv Gerät mit ist_aktiv_an(heute) = falsch ⇒ kein Fenster, kein Abzug
    Abwahl      wirkt nicht auf die Verteilung (MQTT wählt nach der Rechnung ab)
```

Der Kontext selbst bleibt unverändert: «bestes Fenster», Arbitrage-Vorschlag, «Überschuss-Prognose heute» und
«Einspeisung unerwünscht» rechnen auf dem ganzen Überschuss. Eine Anlage mit höchstens einem Fenster rechnet wie vorher;
ein allein gerechnetes Gerät teilt den Überschuss zwischen seinen eigenen Fenstern. **Benannte Grenzen:** Speicher und
Wallbox nehmen nicht teil · bei mehreren Wärmepumpen gibt es ein gemeinsames Heizfenster aus der gemeinsamen Reihe · die
Reihenfolge ist fest (keine Rangfolge an der Anlage) · jedes Fenster wird bei jedem Lauf ab jetzt neu gesucht, verteilt
wird der Rest der Achse (heute; liegt die Börse für morgen vor, auch morgen) · die Menge eines Geräts steckt weiter auch im Verbrauchsprofil · ein sonstiger Erzeuger ist im
Überschuss nicht enthalten.

**Überschuss für morgen (seit 10.12.2026).** Hat die Achse 48 Slots (die Börsenreihe für morgen liegt vor, ab etwa 13 Uhr;
der Tarif kommt in der Bedingung nicht vor), rechnet der Kontext-Bau (`ha_export_fenster.py::baue_fenster_kontext`, Reihen
aus `_reihen_von_morgen`) für die Slots 25 … 47 dieselbe Formel wie für heute:

```
Überschuss[24 + i] = max(0; PV_morgen[i] − Verbrauch_morgen[i])        für i = 1 … 23
    PV_morgen         = stundenprofil_day_plus_1 (24 Backward-Slots von morgen, nach Position)
    Verbrauch_morgen  = verbrauch_morgen_stundenprofil_kwh nach verbrauch_morgen_stunden_label (wie heute nach Label)
    nur wenn  (a) für heute ein Verbrauchsprofil vorliegt (derselbe Zweig, in dem der Überschuss von heute entsteht)
              (b) beide Reihen für morgen vorliegen
              (c) verbrauch_morgen_datum = Tag der Achse + 1 (Achse: Uhr des Prozesses; Verbrauchsreihe: Berliner Uhr)
    sonst     Überschuss[25 … 47] = 0 (volle Slot-Preise für morgen)
    Slot 24   bleibt die letzte Stunde von heute; Slot 48 (morgen 23–24 Uhr) liegt nicht auf der Achse
    ctx.verbrauch_kwh bleibt ab Slot 25 leer
```

Die Kostenreihen (`kosten`, `kosten_je_verwendung`) und der Rest der Verteilung folgen ohne eigene Änderung. *Folge:*
`sonstiges_fenster_ab` (das einzige Geräte-Fenster ohne Frist) und `eedc_bestes_fenster_ab` können am Nachmittag morgen
liegen; ein nach morgen gewandertes Fenster nimmt vom Überschuss von morgen. **Bewegt sich nicht:** die Fenster der
Wärmepumpe (P4/P8 enden mit Slot 24 bzw. der Temperatur-Spitze von heute, P7 liegt in der Heizzeit von heute) · «Überschuss-Prognose
heute» · der Arbitrage-Vorschlag — er paart je Defizitstunde nur günstige Stunden davor (N-860), und für morgen führt
der Kontext kein Defizit; der Überschuss von morgen senkt nur Kosten ab Slot 25, die er dann nicht liest. *Grund für (a):*
ohne Profil für heute ist der Überschuss von heute unbekannt und als 0 geführt (N-332); füllte eedc morgen trotzdem, läge
das «beste Fenster» an einem solchen Tag immer morgen. **Benannte Grenzen:** ohne Börsenpreise für morgen bleibt die Achse
bei heute · ohne gelerntes Verbrauchsprofil für heute oder für den Tagestyp von morgen bleibt der Überschuss morgen 0 · die
letzte Stunde von morgen liegt nicht auf der Achse · die Fenster der Wärmepumpe planen nicht nach morgen · der
Arbitrage-Vorschlag kennt für morgen keinen Bedarf.

**Warum je Gerät und nicht aus den Monats-Fakten:** `WpFakten.strom_warmwasser_kwh` ist eine anlagenweite Summe über
alle Wärmepumpen; P4 liest deshalb die Gerätezeilen über `imd_typ_beitrag`, dieselbe Lesetür, die die Monats-Fakten
benutzen (P10-Eintrag `_warmwasser_fenster` in `P10_PER_INVESTITION_PHASE`, Lader `calculate_investition_sensors`).
`herkunft` sagt dem Anwender, ob die Menge gemessen oder abgeleitet ist — beides trägt das Fenster. **Preis der Verwendung:**
P4, P7 und P8 lesen die Preis- und Kostenreihe der Verwendung `waermepumpe` (`FensterKontext.kosten_fuer`/`preis_fuer`,
`preisquelle_fuer`) — mit eigenem Wärmepumpen-Tarif dessen Reihe, ohne ihn die allgemeine (N-851; bis 4.3.7 die
anlagenweite Reihe auch mit eigenem WP-Tarif). Kühlstrom kostet den WP-Preis wie in `wp_wirtschaftlichkeit.py`. **Benannte
Grenze:** die Frist von P4 (`ctx.frist_slot`) ist der letzte Slot mit anlagenweiten Kosten — ohne allgemeinen Tarif die Börse, ohne
beide nur die Überschuss-Slots; ein WP-Tarif ohne allgemeinen Tarif und ohne Börsenpreis begrenzt das Fenster deshalb auf die letzte
Überschuss-Stunde. **Kosten** sind der
effektive Ø-Preis des Fensters (Überschuss eingerechnet, Preis der Verwendung) × Menge, **Ersparnis** der Abstand zum
Kostenwert des laufenden Slots (`ctx.jetzt_slot`) × Menge. P7 ist eine Obergrenze: wie weit eine Verschiebung trägt, entscheidet die Regelung
der Wärmepumpe (`verteile_auf_guenstigste`, Docstring).

### 3.6 ROI & Amortisation

**Funktion:** `berechne_roi()` in `core/calculations.py`
**Nenner-SoT:** `core/berechnungen/kapitalrechnung.py`

> **Warum eine Zahl dort steht, wo sie steht:**
> [`docs/KONZEPT-WIRTSCHAFTLICHKEITSRECHNUNG.md`](KONZEPT-WIRTSCHAFTLICHKEITSRECHNUNG.md) — die Entscheidungen samt
> den **verworfenen** Alternativen und den häufigen Einwänden mit Antwort. Dieses Kapitel nennt die Formeln, jenes die
> Begründung.

```
Relevante_Kosten     = Anschaffungskosten - Alternativkosten
Netto_Einsparung     = Jahres-Einsparung - Betriebskosten_Jahr
ROI (%)              = Netto_Einsparung / Relevante_Kosten * 100
Amortisation (Jahre) = Relevante_Kosten / Netto_Einsparung
```

Wobei `Betriebskosten_Jahr` = `Investition.betriebskosten_jahr` (Wartung, Versicherung etc., Default: 0).

**Gesamt-Zeile** (Auswertungen → ROI, `investitionen/roi.py::_gesamt_zeile`, N-774):

```
Gesamt_Einsparung          = Σ angezeigte Jahres-Einsparung der Zeilen (− USt bei Regelbesteuerung, §3.7)
Betriebskosten_unbewertet  = Σ Betriebskosten_Jahr der Zeilen mit detail.nicht_bewertet
Gesamt-ROI (%)             = (Gesamt_Einsparung − Betriebskosten_unbewertet) / Gesamt_Kapitaleinsatz * 100
Gesamt-Amortisation (J.)   = Gesamt_Kapitaleinsatz / (Gesamt_Einsparung − Betriebskosten_unbewertet)
```

Eine **nicht bewertete** Zeile (Wärmepumpe ohne Wärmebedarf, Wallbox/Sonstiges ohne „Ertrag/Jahr", Plug-in-Hybrid ohne
Jahresfahrleistung, Gastfahrzeug, **Dienstwagen** — E-7/E-8, Gernot 15.12.2026: «ROI „nicht bewertet", Kosten bleiben»,
`services/roi_bewertung.py::nicht_bewertet`) zeigt in der Spalte
*Jahres-Einsparung* „—" mit dem Symbol «siehe Daten-Checker» (den Grund nennt der Befund, aus derselben Funktion) und trägt **0** zur Spaltensumme `gesamt_jahres_einsparung` bei — nicht `0 − Betriebskosten` (N-258:
eine Zahl in der Einsparungs-Spalte behauptete sonst eine negative Ersparnis eines Geräts, das eedc gar nicht bewertet). Ihre
Betriebskosten fallen trotzdem an (beim Dienstwagen bleiben auch seine Mehrkosten in der Zeile und im Kapitaleinsatz): sie gehen als eigenes Argument `betriebskosten_jahr` in den Gesamt-`berechne_roi` und als
negative Zeile `ErsparnisZeile(Zeilenjahr, −Betriebskosten)` in die Kalender-Treppe, damit Dauer und Break-Even-Jahr dieselbe
Rechnung meinen. Bewertete Zeilen tragen ihre Betriebskosten schon in ihrer Netto-Einsparung und werden **nicht** noch einmal
abgezogen. Die Annahme-Zeile `amortisation_annahme` („inkl. N €/Jahr Betriebskosten") nennt die Summe **aller** Zeilen
(`gesamt_betriebskosten`) und stimmt damit mit der Zahl überein. PV-System- und Orphan-Zeilen (`roi_pv.py`) kennen kein `nicht_bewertet`. Gesichert durch
`test_n774_gesamt_roi_betriebskosten_unbewertet.py` (**Probe**, mit Gegenfall ohne unbewertete Zeilen).

**WICHTIG - Zwei verschiedene ROI-Metriken:**

| Metrik | Wo angezeigt | Formel | Bedeutung |
|--------|-------------|--------|-----------|
| **Rendite** (`jahres_rendite_prozent`) | Antwortfeld von `/cockpit/uebersicht`; angezeigt nur im Jahresbericht-PDF („Rendite") | Kumul. Ersparnis / Relevante Kosten * 100 (Einzeljahr: Investitionen bis 31.12., auch vorher stillgelegte; das PDF druckt genau diesen Nenner als Zeile „Investition Mehrkosten", N-731) | Wie viel % bereits amortisiert (kumuliert) |
| **ROI p.a.** | Auswertungen → ROI (pro Komponente) | Jahres-Einsparung / Relevante Kosten * 100 | Rendite pro Jahr |
| **Amortisations-Fortschritt** | Auswertungen → ROI (Kachel), Jahresbericht-PDF (Einzeljahr: Stand 31.12.) | Bisherige Erträge / Kapitaleinsatz * 100 | Kumulierter Fortschritt |

> **Ein Nenner für alle drei (N-137).** „Relevante Kosten" sind die **Mehrkosten**
> `Σ max(0, anschaffungskosten_gesamt − anschaffungskosten_alternativ)` — SoT
> `core/berechnungen/investitionskosten.py::relevante_kosten_aus_investitionen`, identisch mit der
> USt-Bemessungsgrundlage (§3.7), in ROI-Sicht, Aussichten und Cockpit dieselbe Summe. Gepflegt wird die Spalte
> `anschaffungskosten_alternativ`, die der Daten-Checker mit WARNING einfordert.
>
> **Ohne gepflegte Alternativkosten zählen die Vollkosten.** eedc setzt keine Annahme (Festbetrag) ein — die
> Amortisation entspricht den Daten, die tatsächlich da sind. Gesichert durch `test_amortisation_nenner_symmetrie.py`
> (**Regression**, drei Sichten auf einer Fixture mit Alternativkosten ≠ Festannahme).

> **Sonstige Positionen: Zeitraum-Bilanz ↔ Kapitalrechnung (F-19).**
> Eine Reparatur ist zweierlei, je nach Frage — und dasselbe gilt für eine Förderung:
>
> | Frage | Sicht | Wo die Position steht |
> | --- | --- | --- |
> | „Was hat der Monat gekostet und eingebracht?" | Cockpit, Monatsbericht, Jahresbericht-PDF, CSV-Export, Sensor `netto_ertrag_euro` | **Ertragsseite** — Aufwand bzw. Ertrag des Zeitraums, unverändert |
> | „Wie lange dauert es, bis sich das rechnet?" | ROI, Amortisation, HA-Sensoren, Finanzbericht-PDF | **Kapitaleinsatz** (Nenner): Ausgabe **+**, Ertrag **−** |
>
> **Warum:** eine einmalige Ausgabe, im Zähler über die Laufzeit **annualisiert**, verlängert die Amortisation
> unverhältnismäßig und lässt die Zahl jedes Folgejahr weiterdriften, ohne dass etwas passiert; im **Nenner** zählt sie
> einmal. Bei laufenden Kosten (Wartung) liefern beide Rechnungen dasselbe Ergebnis.
>
> **Sonstige *Erträge* stehen ebenfalls im Nenner** (Bauschritt 7 —
> die Vollkostenrechnung ist damit vollständig). Eine Position im
> Monatsabschluss ist per Form **einmal** geflossen; sie zu mitteln und in
> jedes künftige Jahr zu verlängern unterstellt eine Wiederholung, die niemand
> behauptet hat (spiegelbildlich zur Ausgabenseite). Eine
> THG-Quote oder eine Förderung **mindert deshalb das eingesetzte Kapital**,
> statt eine künftige Jahres-Ersparnis zu erhöhen. In der **Zeitraum-Bilanz**
> bleibt sie unverändert stehen — dort ist sie ein Ertrag des Zeitraums.
>
> **Warum nicht schon mit F-19:** ein *wiederkehrender* Ertrag `E` im Nenner
> ergibt `(K − E·n) ÷ Z`, eine Zahl, die jedes Jahr schrumpft und irgendwann
> negativ wird. Wiederkehrende Erträge haben deshalb einen eigenen **Ort im
> Zähler**, zweimal: **„Ertrag/Jahr
> (€)"** an der Investition (Wallbox/Sonstiges) und **„Einspeise-Erlös (€)"**
> bei *Sonstiges/Erzeuger*, per HA-Sensor monatsgenau befüllbar. Praktischer
> Fall: wer zwei Wechselrichter mit **verschiedenen Einspeisetarifen** betreibt
> (eedc kennt genau **einen** Einspeisesatz je Anlage), pflegt den zweiten
> Erlös dort — beide Felder sind wiederkehrend gemeint und wirken im **Zähler**.
> Die monatliche Handpflege bleibt möglich, beschreibt aber die Vergangenheit
> und mindert den Kapitaleinsatz; der Daten-Checker weist auf den
> besseren Ort hin, wenn derselbe Posten mehrfach auftaucht.
>
> ⚠ **Der Nenner kann dadurch unter die Anschaffungskosten fallen** — das ist
> die Aussage: eine Förderung ist Geld, das nie eingesetzt wurde. Fällt er auf
> ≤ 0, zeigt eedc **keine** Amortisationsdauer und keinen ROI statt einer
> negativen Zahl.
>
> Die Unterscheidung kostet **keine zusätzliche Pflege**: `typ: ertrag|ausgabe`
> wird beim Erfassen ohnehin gewählt, und der Ort sagt die Häufigkeit.
>
> **Anlagenweite Positionen** (Monatsabschluss ohne Komponente) haben **keine** Investition und stehen
> deshalb auf keiner ROI-Zeile: sie wirken nur auf die Gesamt-Zahlen — `gesamt_sonstige_ausgaben_euro`/
> `gesamt_sonstige_ertraege_euro`, Gesamt-Kapitaleinsatz, Gesamt-ROI und die Kalender-Treppe im Jahr
> ihres Monats (Bauschritt 4). Gelesen über die Monats-Fakten (`sonstiges.anlage_ausgaben_euro`/
> `anlage_ertraege_euro`, ohne die schon gezählten Beträge der Komponenten); Code
> `investitionen/roi_eingaenge.py::_anlagenweite_positionen` und `roi.py::_gesamt_zeile`.
>
> **Und der Kapitaleinsatz ist nicht die USt-Bemessungsgrundlage.** Die bleibt
> bei den reinen Mehrkosten (§ 3 Abs. 1b UStG, [§3.7](#37-ust-auf-eigenverbrauch)) —
> weder eine Reparatur noch eine Förderung gehört dort hinein. Gesichert durch
> `test_kapitaleinsatz_vier_sichten_symmetrie.py` (**Regression**, vier Sichten +
> beide Seiten des Bruchs, **beide Erfassungsorte** — an der Investition und auf
> der Monatsdaten-Zeile).

> **Jede Ersparnis wird mit IHRER eigenen Laufzeit hochgerechnet.** Die
> HA-Sensoren `jahres_ersparnis_euro`, `roi_prozent` und `amortisation_jahre`
> teilen nicht alles durch die Monatszahl der *Anlage*: jeder Posten (auch Wärmepumpen- und E-Auto-Ersparnis)
> bringt seine eigene Monatszahl mit — eine nachgerüstete Komponente wird nicht verdünnt, während ihre Kosten voll im
> Nenner stehen —, und der Sensor-Rechenweg schreibt sie aus. Der Posten der Anlage (Netto-Ertrag aus Einspeisung
> und Eigenverbrauch) zählt als Monatszahl die Monate der Anlagenbilanz — Zählerzeile, Netz erfasst, Erzeuger in
> Betrieb (N-659) —, also genau die Monate, deren Ertrag in seiner Summe steht; ein Monat mit Monatsabschluss
> außerhalb der Bilanz verdünnt ihn nicht (Harte Regel Nr. 6; seit 22.12.2026, Code
> `ha_export/anlage_energie.py::monatsfakten_und_energie` → `_bilanz_monate`,
> `anlage_komponenten.py::ertrag_und_amortisation`). Der Sensor `anzahl_monate_erfasst` zählt weiter alle Monate
> mit Abschluss.

**Und zwei verschiedene Amortisations-Angaben — Modell neben Messung:**

| Angabe | Wo | Grundlage |
|---|---|---|
| **Amortisationsdauer** — Jahre **und Break-Even-Jahr** | Auswertungen → ROI | **MODELL:** `Relevante Kosten ÷ prognostizierte Jahres-Einsparung`, konstant hochgerechnet. Anker des Kalenderjahres ist das **früheste Anschaffungsjahr** der Investitionen; ohne gepflegtes Anschaffungsdatum bleibt es beim Jahres-Index ohne Jahreszahl. |
| **Amortisations-Fortschritt** | Auswertungen → ROI (Kachel daneben), Jahresbericht-PDF | **MESSUNG:** die tatsächlich erzielten Netto-Erträge seit Inbetriebnahme, geteilt durch dieselben relevanten Kosten. Formel-SoT `core/berechnungen/amortisation.py`; der Jahresbericht-PDF übernimmt die Zahl der Kachel (`get_finanz_prognose`, N-699): im Gesamtzeitraum bis heute, im **Einzeljahr kumuliert bis zum 31.12. des Berichtsjahres** (`stichtag`: Investitionen mit Anschaffung bis zum Stichtag, Monatswerte und Monats-Fakten bis zu seinem Monat — ein Stand 31.12.2024 kennt kein 2025 gekauftes Auto). |
| **Amortisation (Prognose)** | PDF-Finanzbericht | **Dieselbe Zahl wie *Auswertungen → ROI*** — sie kommt aus dem ROI-Dashboard, damit alle vier Sichten dieselbe Zahl nennen (auch neben dem pflegbaren **„Ertrag/Jahr"** an Wallbox/Sonstiges). |
| **Amortisation (HA-Sensor)** | `sensor.*_amortisation_jahre` | `Kapitaleinsatz ÷ Jahres-Ersparnis`, wobei die Jahres-Ersparnis aus der **gemessenen Historie** annualisiert wird — je Posten mit seiner eigenen Laufzeit. Trägt denselben Nenner wie die drei anderen, aber einen Ist- statt Modell-Zähler; die Zahl liegt deshalb je nach Anlage über oder unter der Modell-Sicht. Beide rechnen die gemessenen Monate auf zwölf Monate hoch; *Auswertungen → ROI* bewertet sie mit dem heute gültigen Tarif, der Sensor mit den Preisen der jeweiligen Monate — sein Wert ist der bisherige Schnitt, der Abstand zeigt die Wirkung der Preisänderungen. Die Seite nennt beides: unter den Kacheln zum heutigen Tarif steht die Zeile „bisher im Schnitt" mit ROI, Amortisation und €/Jahr aus derselben Rechenstelle wie die Sensoren (`ha_export/anlage_sensoren.py::ertrag_bisher_im_schnitt`, Feld `bisher_im_schnitt` der Route `GET /api/investitionen/roi/{id}`; gerundet wie die Sensoren, ohne Wert „—"; nicht bei gewähltem Jahr und nicht im PDF). |

> Die beiden ersten beantworten dieselbe Frage verschieden — „laut Rechnung in 9,2 Jahren" gegen
> „4.800 € von 12.000 € sind drin". Das ist gewollt und in beiden Tooltips ausgeschrieben; Bedingung
> ist der **gemeinsame Nenner**, sonst ließen sich die Zahlen nicht ineinander überführen.

> **Die Break-Even-Kurve ist eine Kalender-Treppe (N-525).** Jede ROI-Zeile
> zählt ihre Mehrkosten und ihre Netto-Jahres-Einsparung ab ihrem eigenen Anschaffungsjahr (ein
> PV-System ab seiner ersten Komponente, seine Kosten je Komponente gestuft), sonstige Ausgaben
> erhöhen und sonstige Erträge mindern den Kapitaleinsatz im Jahr ihrer Buchung. Das
> **Break-Even-Jahr** ist das erste Jahr, ab dem die kumulierte Einsparung den kumulierten
> Kapitaleinsatz dauerhaft nicht mehr unterschreitet — eine spätere Anschaffung kann eine schon
> amortisierte Anlage wieder unter die Linie drücken. Formel-SoT
> `core/berechnungen/kapitalrechnung.py::amortisations_verlauf`; der Client zeichnet die Reihe.
> Die **Dauer** in Jahren bleibt Modell A (Kapitaleinsatz ÷ heutige Jahres-Einsparung); Dauer und
> Jahr fallen nur bei einer Anlage zusammen, die auf einmal gebaut wurde.

> **Jede Dauer nennt ihre Annahme.** Der Fortschritt unterstellt
> nichts, die Dauer **muss** etwas unterstellen — gewählt ist **Modell A**
> („es geht nie wieder etwas kaputt", Begründung und die verworfenen Modelle B/C
> in [`KONZEPT-WIRTSCHAFTLICHKEITSRECHNUNG.md`](KONZEPT-WIRTSCHAFTLICHKEITSRECHNUNG.md) §5).
> Formuliert wird der Satz **einmal**, im Layer-SoT
> `core/berechnungen/kapitalrechnung.py::annahme_dauer_text`, und von allen
> Ausgabewegen abgeholt: ROI-Dashboard (gesamt **und** je Zeile), PDF-Finanzbericht,
> HA-Sensor `amortisation_jahre` (dort im Rechenweg-Attribut — ein Sensor hat
> keinen Tooltip) und die **Restlaufzeit** der Finanz-Prognose
> (`amortisation_prognose_jahr`): sie steht zwar in der *gemessenen* Kachel,
> rechnet aber den offenen Rest mit der Jahres-Prognose hoch und ist damit selbst
> eine Dauer-Aussage. Das Client-Pendant `lib/amortisationAnnahme.ts` trägt nur den
> einen Fall, für den es keine Backend-Zahl gibt: die Wallbox-Dauer im
> Komponenten-Hub, die aus `Anschaffung ÷ Ersparnis` im Client entsteht.
>
> ⚠ **Der Satz richtet sich nach den Daten, nicht nach dem Modellnamen.** Sobald
> `betriebskosten_jahr` gepflegt ist, rechnet eedc **Modell C** — der Betrag steht
> als Abzug im Zähler, und „ohne künftige Instandhaltung" wäre dann eine falsche
> Aussage über die eigene Rechnung. Gesichert durch
> `test_konzept_wirtschaftlichkeit_konformitaet.py::test_schritt6_*`
> (**Regression** — die vier Quellen werden namentlich aufgerufen).

### 3.7 USt auf Eigenverbrauch

**SoT:** `core/berechnungen/ust_eigenverbrauch.py` (Berechnungs-Layer, ADR-001); welche Investitionen, Monate und
Mengen eingehen, wählt **ein** Eingang für alle Sichten: `services/ust_satz.py` (N-601)
**Bedingung:** Nur wenn `Anlage.steuerliche_behandlung == "regelbesteuerung"`

Die Selbstkosten je kWh sind eine **Jahresgröße**. Gerechnet wird deshalb **je
Kalenderjahr** und summiert — auch wenn die Sicht einen mehrjährigen Zeitraum zeigt (N-130):

```
Bemessungsgrundlage  = Σ max(0, anschaffungskosten_gesamt − anschaffungskosten_alternativ)
Abschreibung_Jahr    = Bemessungsgrundlage / 20        (20 Jahre lineare AfA)

je Kalenderjahr j:
  Jahreskosten_j     = Σ je Investition i (Mehrkosten_i / 20 + Betriebskosten_i) × Monate_i,j / 12
                       (Monate_i,j = Monate_j, in denen i aktiv war; alle Investitionen ganzjährig ⇒
                        (Abschreibung_Jahr + Betriebskosten_Jahr) × Monate_j / 12)
  Selbstkosten_kWh_j = Jahreskosten_j / PV_Erzeugung_j
  USt_j              = Eigenverbrauch_j × Selbstkosten_kWh_j × USt_Satz / 100

USt_Eigenverbrauch   = Σ USt_j
```

| Feld | Quelle |
|------|--------|
| `Bemessungsgrundlage` | **Mehrkosten** je Investition, geklemmt bei 0 — nicht die Vollkosten (N-129). Der volle Kaufpreis eines E-Autos gehört nicht in die Selbstkosten des PV-Stroms; maßgeblich ist, was er gegenüber der Alternative gekostet hat. Es zählen die im Jahr `j` aktiven Investitionen (`ist_aktiv_im_zeitraum`, N-601) |
| `Betriebskosten_Jahr` | Σ(Investition.betriebskosten_jahr) derselben im Jahr `j` aktiven Investitionen (N-601) |
| `Monate_j` | Monate des Jahres `j` im ausgewerteten Zeitraum, die eine Zählerzeile mit erfassten Netzfeldern (N-736) und einen aktiven Erzeuger tragen (1–12). Ein angeschnittenes Jahr trägt anteilig AfA — sonst stünden zwölf Monate Abschreibung gegen sieben Monate Ertrag |
| `Monate_i,j` | Die Monate unter `Monate_j`, in denen Investition `i` aktiv war (`ist_aktiv_im_zeitraum` des Kalendermonats; Anschaffungs- und Stilllegungsmonat zählen ganz). Code: `ust_satz.kosten_je_komponente` → `ust_eigenverbrauch.anteilige_jahreskosten`. **Fund-Päckchen A (A3, 22.11.2026):** bis dahin trug jede im Jahr aktive Investition ihre Kosten über alle `Monate_j` — PV 20 000 € ganzjährig, Speicher 6 000 € + 120 €/Jahr ab Juli, EV 3 000 / PV 10 000 kWh: 80,94 € statt 68,97 €. Die Hochrechnung auf zwölf Monate (`ust_hochrechnung`: ROI, Aussichten-Prognose) zählt weiter jede im Jahr aktive Investition ganz |
| `PV_Erzeugung_j` | PV-Erzeugung derselben Monate aus den Monats-Fakten |
| `Eigenverbrauch_j` | Σ der Monats-Eigenverbräuche derselben Monate, ohne bewertbare Wandlungsverluste (N-588) |
| `USt_Satz` | `Anlage.ust_satz_prozent` (DE: 19, AT: 20, CH: 8.1) |

**Auswirkung:** USt wird vom `Netto_Ertrag` abgezogen — Cockpit, Jahresbericht-PDF,
HA-Export, Aussichten und *Auswertungen → Finanzen* + *Tabelle* (N-22).

> **Je Monat verteilt (Auswertungen):** die Formel ist linear im Eigenverbrauch,
> deshalb trägt jeder Monat `EV_m × Selbstkosten_je_kWh × USt_Satz`. Der Nenner der
> Selbstkosten ist die **Jahres**-PV, damit Σ der Monatsbeträge exakt der
> Jahresbetrag bleibt. **Auf Tagesebene gibt es die Größe nicht** — Investitionssumme
> und Jahresertrag lassen sich keinem Tag zuordnen; bei Regelbesteuerung gilt daher
> Σ Tage ≠ Monat beim Netto-Ertrag (dieselbe bewusste Asymmetrie wie bei CO₂).
>
> **Ein Eigenverbrauch für alle Sichten (N-131/N-375):** der **Netzpunkt**-Eigenverbrauch — `finanz_zeile_eingabe`
> rechnet ihn aus `erzeugung.hinter_zaehler_kwh`, also inklusive eines sonstigen Erzeugers (Mini-BHKW).
>
> ⚠ **Benannte Grenze (N-376):** Die Selbstkosten je kWh teilen die
> Kosten **aller** Investitionen durch die Erzeugung der **PV allein** — Zähler und Nenner
> zählen verschiedene Grundgesamtheiten.

### 3.8 CO2-Bilanz

**Endpoint:** `GET /api/cockpit/nachhaltigkeit/{anlage_id}`
**Sichten:** Cockpit → Jahr/Gesamt, Block „CO₂-Bilanz" ·
Auswertungen → CO₂, Blöcke „CO₂-Bilanz & Wirkung" und „CO₂-Amortisation".

#### Eine Definition — wer sie bildet und wer sie liest

| Rolle | Ort |
| --- | --- |
| **Bildet** die Zahl (einzige erlaubte Stelle) | `core/calculations.py::berechne_co2_bilanz` (ADR-001, DI-2) |
| **Liefert** sie je Monat aus | `GET /api/cockpit/nachhaltigkeit/{id}` (`co2_pv_kg` · `co2_wp_kg` · `co2_emob_kg` · `co2_gesamt_kg` · `co2_kumuliert_kg`) |
| **Zeigt** sie | Cockpit → Jahr (`v4/JahrCo2Chart.tsx`) · Auswertungen → CO₂ (`v4/AuswertungenCo2V4.tsx`, über `useAuswertungBasis().co2`) · HA-Sensor „CO₂ Einsparung" · PDF-Jahresbericht · WP-Dashboard |
| **Rechnet nicht** | der Client. `CO2_FAKTOR_KG_KWH` darf dort nur *angezeigt* werden (`× 1000` → g/kWh); gewächtert von `npm run check:co2-roh` (Baseline 0) |

> **Keine Sicht rechnet `Erzeugung × 0,38` (N-21, N-647).** Das schriebe auch der **eingespeisten** kWh die volle
> Netzstrom-Vermeidung gut und kennte weder Wärmepumpe noch E-Mobilität. Die Tagestabelle
> (`services/energie_profil/tage_werte.py`), die PV-Zeile in **Auswertungen → ROI** (`investitionen/roi_pv.py`) und die
> Monatskennzahlen von `GET /monatsdaten/{id}` (`core/calculations.py::berechne_monatskennzahlen`) nehmen
> `berechne_co2_bilanz(...).co2_pv_kg` auf dem Eigenverbrauch ohne Wandlungsverluste (§1); die Monatstabelle
> (`pages/auswertung/types.ts`) liest `co2_pv_kg` aus diesem Endpoint. Die ROI-Zeile rechnet die **Module** (das Balkonkraftwerk hat eine
> eigene Zeile), hochgerechnet auf zwölf Monate wie ihre Ersparnis. Gewächtert von ADR-002/P15: jede
> `× CO2_FAKTOR_STROM_KG_KWH` in Routen und Services trägt den Beleg oder steht klassifiziert (Komponenten-Bilanzen
> DI-1, die synthetische BKW-Pauschale).

> **Jahres-Scope:** Der Endpoint kennt **kein** `?jahr=` und liefert die gesamte Historie —
> der Jahresfilter sitzt in der Sicht (`v4/JahrCo2Chart.tsx::baueJahrCo2ChartDaten` bzw.
> `v4/AuswertungenCo2V4.tsx::baueCo2Monatsreihe`) und greift auf die ganze Monatszeile,
> nicht auf einzelne Serien. **Nicht jahresgebunden** ist
> `co2_kumuliert_kg`: eine Lebensdauer-Größe, die deshalb als eigener Kennwert („CO₂ kumuliert")
> steht und **nicht** als Linie im Jahres-Chart — eine kumulierte Kurve, die im Januar auf halber
> Höhe beginnt, erklärt sich nicht selbst. Aus demselben Grund rechnet die
> **CO₂-Amortisation** (Auswertungen → CO₂, Block ②) immer gegen `co2_kumuliert_kg` der
> gesamten Historie, auch wenn ein Einzeljahr gefiltert ist — sichtbar gekennzeichnet.

#### Der Tageswert trägt nur den PV-Anteil

Die Spalte **„CO₂-Einsparung (PV)"** der Werte-Tabelle (Auswertungen → Tabelle,
Monats- **und** Tages-Granularität) zeigt bewusst nur `co2_pv_kg`:

```
CO2-Einsparung (PV) = Eigenverbrauch * 0.38
```

**Warum nicht die volle Bilanz:** WP-**Wärme** und E-Mobilitäts-**Kilometer** sind
Monatsgrößen (`InvestitionMonatsdaten`). Stündlich liegt von der Wärmepumpe nur die
Stromaufnahme vor (`TagesEnergieProfil.waermepumpe_kw`) — ohne Wärmemenge ist die
WP-Ersparnis nicht bestimmbar, und eine allein aus dem Stromverbrauch gebildete
Komponente wäre rein negativ. Eine Spalte, die im Monat drei Quellen und am Tag eine
addiert, wäre über die Granularitäten nicht summierbar.

> **Folge, die nicht stillschweigend bleiben darf: Σ Tage ≠ CO₂-Monatswert**, sobald die
> Anlage eine Wärmepumpe oder ein E-Auto hat. Die Differenz ist genau
> `max(0, CO2_WP) + max(0, CO2_E-Mob)`. Die vollständige Bilanz zeigen Cockpit → Jahr
> und Auswertungen → CO₂.

#### Monatliche CO2-Berechnung

```
CO2_PV    = Eigenverbrauch * 0.38                    (vermiedener Netzstrom)
CO2_WP    = (WP_Wärme / 0.9 * 0.201) - ((WP_Strom - Kühlstrom) * 0.38)  (vs. Gasheizung; Kühlstrom ersetzt keine Heizung, #263 K-2;
                                                                     Wärme, Strom und Kühlstrom nur der Geräte, die eine
                                                                     Heizung ersetzen — *_mit_ersatz, N-885)
CO2_E-Mob = (Benzin_L * 2.37) - ((Netz_Ladung + PV_Ladung) * 0.38)  (vs. Benziner — die ganze Heimladung, N-672;
                                                                     Benzin_L nur über erfasste km, E-16;
                                                                     CO₂ wie Geld: ohne die Heimladung eines Autos im
                                                                     Monat ohne erfasste km, emob_ladung_der_co2_bilanz)
CO2_gesamt = CO2_PV + max(0, CO2_WP) + max(0, CO2_E-Mob)
```

> ⭐ **Eine kWh ist einmal CO₂ (N-672).** `CO2_PV` schreibt den ganzen Eigenverbrauch als vermiedenen
> Netzstrom gut — die PV-Ladung des E-Autos steckt darin und gilt in `CO2_E-Mob` nicht noch einmal als CO₂-frei.
> Dieselbe Regel wie beim Geld (§3.2) und bei der Wärmepumpe (ganzer WP-Strom, N-459).

> **Kanonische CO₂-Helfer (SoT `core/calculations.py`, DI-1/DI-2):** Diese Bilanz läuft über **genau eine**
> Helfer-Familie — `berechne_co2_bilanz` (setzt PV + WP + E-Mob zusammen), intern `co2_wp_ersparnis_kg`
> (WP: vermiedenes Gas MINUS WP-Strom-CO₂; der **Gas-Wirkungsgrad η_gas = 0,90** kommt aus
> `WP_WIRKUNGSGRAD_GAS_DEFAULT`) und `co2_emob_ersparnis_kg`. **Cockpit-CO₂-Kachel, Auswertungen → CO₂, HA-Export-Sensor
> „CO₂ Einsparung", WP-Dashboard, Community-Monatswert und der PDF-Jahresbericht** rufen dieselben Helfer mit denselben
> WP-Eingaben (Teilmengen der ersetzenden Geräte, s. o. N-885) auf und zeigen daher **denselben Wert** — bis auf die
> Klammer: *Auswertungen → CO₂* klammert den WP-Anteil je Monat bei 0 und summiert, die Übersicht rechnet einmal über den
> Zeitraum; das WP-Dashboard rechnet je Gerät über dessen ganzen Zeitraum. Und bis auf einen
> **Monat ohne Monatsabschluss**: der HA-Export-Sensor zählt ihn erst mit dem Abschluss, die Cockpit-Kachel kann aus ihm schon
> Mengen aus den Stundenwerten zählen (Heimladung, Wärmepumpe); der Daten-Checker nennt den Monat („MM/JJJJ fehlt“). Die WP- und E-Mob-Komponente werden für die Summe bei 0 geklammert (negative Einzelwerte
> kürzen die Gesamtbilanz nicht). Erzeuger unter **„Sonstiges"** (BHKW, Windrad, Wasserkraft) speisen hinter
> denselben Zähler: ihr selbst verbrauchter Strom steckt im Eigenverbrauch und zählt deshalb — wie im Geldwert
> (§3.2) — auch im CO₂-PV-Anteil als **vermiedener Netzstrom** (0,38 kg/kWh); CO₂ folgt der Geldregel (P15).
> Die Emission des Erzeugers selbst (z. B. das Gas eines BHKW) zieht eedc **nicht** ab, weil es sie nicht kennt,
> und am Hauszähler lässt sich der Eigenverbrauch nicht in PV- und BHKW-Anteil trennen. Für ein BHKW ist die
> Zahl deshalb „vermiedener Netzstrom", keine Klimabilanz des BHKW.

#### Äquivalente

**Eine Formel, ein Ort (DI-2, Päckchen Y 9.11.2026):** `core/berechnungen/co2_aequivalente.py::co2_aequivalente(co2_kg)` bildet
aus einer CO₂-Menge vier Anschauungsgrößen; `None` und negative Mengen ergeben 0.

```
Bäume          = CO2 / KG_CO2_JE_BAUM_JAHR                         (12,5 kg je Baum und Jahr)
Auto-km        = CO2 / KG_CO2_JE_AUTO_KM                           (0,12 kg je km = 120 g/km)
Flug-km        = CO2 / KG_CO2_JE_FLUG_KM                           (0,23 kg je Flug-km)
Flüge          = CO2 / (KG_CO2_JE_FLUG_KM × KM_JE_KURZSTRECKENFLUG) (0,23 kg/km × 1000 km = 230 kg je Kurzstreckenflug)
```

Flug und Flug-km hängen an denselben zwei Konstanten; die 1000 km sind die der Kachel-Unterzeile «à 1000 km». **Herkunft der
Faktoren — eine Annahme:** die Anschauungswerte der Auswertung seit dem 3.2.2026 (Commit `a3884af5c`: «Ein Baum bindet ca.
12.5 kg CO2/Jahr», «ca. 120g CO2/km»); eine Literaturquelle nennt weder der Code noch die Historie. Es sind Größenordnungen zum
Veranschaulichen, keine Bilanzgrößen.

`GET /api/cockpit/nachhaltigkeit` liefert je Monat `co2_aequivalente` (`baeume`, `auto_km`, `fluege`, `fluege_km`, ungerundet,
aus dem angezeigten Monatswert `co2_gesamt_kg`), gesamt `aequivalent_baeume`, `aequivalent_auto_km`, `aequivalent_fluege_km`
(ganzzahlig abgeschnitten) und `aequivalent_fluege` (eine Stelle) sowie einmal `co2_faktoren` (die fünf Faktoren für
Methodik-Texte). Das Feld `autarkie_durchschnitt_prozent` (Ø der Monats-Autarkie) ist ohne einen Monat mit Autarkie-Wert
`None`, nicht 0 (Harte Regel «Zähler und HA-Parität» Nr. 6, seit 18.12.2026); keine Sicht zeigt es heute. *Auswertungen → CO₂* summiert die Monats-Äquivalente des gewählten Zeitraums — alle vier Größen sind
linear, die Summe der Monate ist das Äquivalent der Summe — und nimmt die Zahlen der Methodik-Texte aus `co2_faktoren`.
Bis Päckchen Y rechnete die Sicht mit eigenen Konstanten im Client und die Route mit ÷ 20 (Bäume) und ÷ 0,25 (Flug-km) —
zwei Faktorensätze; `aequivalent_baeume` und `aequivalent_fluege_km` rechnen seitdem mit den Faktoren der Auswertung. Gewächtert: `npm run check:co2-roh` Regel 2 (keine
Faktor-Konstante, keine CO₂-Größe × | ÷ Zahl außer `× 1000`, keine Literale 12,5/230 in CO₂-Dateien) und
`test_wurzelmuster_konformitaet.py::test_p15_co2_faktor_in_routen_und_services_nur_mit_beleg` (CO₂-Größe × | ÷ Zahl in
`api/routes/`).

### 3.9 PV-String SOLL-IST Vergleich

**Endpoint:** `GET /api/cockpit/pv-strings/{anlage_id}?jahr=`

#### Was eine „String"-Zeile ist — die Erzeuger-Abgrenzung (F-10)

> **Die Zeilen dieser Sicht sind PV-*Erzeuger*, nicht PV-*Module*.** Maßgeblich ist `PV_ERZEUGER_TYPEN` (SoT
> `core/berechnungen/spez_ertrag.py`) = `pv-module` **+** `balkonkraftwerk`. Ein Balkonkraftwerk trägt alles, was die Sicht braucht:
> kWp über `get_erzeuger_kwp` (beim BKW `leistung_wp × anzahl`), Ausrichtung und Neigung als eigene Formularfelder und ein eigenes
> PVGIS-SOLL (#367). Das gilt für alle Ausgaben der Sicht — `GET /pv-strings`, `GET /pv-strings-gesamtlaufzeit`, Abschnitt 10 des
> Jahresbericht-PDF und die Leertexte im Client (Klasse #236 — *ein Filter auf einer Schicht reicht nicht, wenn parallele Pfade
> existieren*).
>
> ⚠ **Die IST-Quelle ist je Typ eine andere, und das ist Absicht.** Ein `pv-module` holt seinen Wert aus
> `ErzeugungFakten.pv_je_modul` (P7-Auflösung); ein `balkonkraftwerk` steht dort **nicht**, sondern in
> `BkwFakten.erzeugung_je_investition`. Grund: die Σ von `pv_je_modul` ist `pv_module_kwh`, und die geht in die **ROI-Rechnung**, wo
> das Balkonkraftwerk eine **eigene** Zeile hat (`investitionen/roi.py::get_roi_dashboard`, innere `get_pv_erzeugung`) — läge es in
> beiden, zählte seine Erzeugung dort doppelt. Wer die Sicht erweitert, erweitert deshalb **nicht** `pv_je_modul`. Gewächtert in
> `tests/test_bkw_erzeuger_sichten_f10.py`.
>
> **PV-Module unter einem Balkonkraftwerk sind erlaubt — und zählen trotzdem nur einmal** (N-266,
> `models/investition.py::ERLAUBTE_PARENT_TYPEN`): das Balkonkraftwerk **tritt** Nennleistung, Erzeugung und Ausrichtung an seine
> Kinder **ab** (Selektor `core/berechnungen/erzeuger_traeger.py`, [ADR-002/P11](ADR-002-WURZELMUSTER.md)), seine AC-Grenze behält es.
> In der String-Sicht ist es damit keine eigene Zeile, seine Module sind es. ⚠ **Die Abtretung gilt je Monat** (N-613, N-614): hat das
> Balkonkraftwerk seine Module erst später bekommen, trägt es in den Monaten davor Erzeugung und kWp selbst — es steht dann in
> *Komponenten → PV-Strings* und im Abschnitt „String-Vergleich" des Jahresbericht-PDF als eigene Zeile für genau diese Monate, und im
> Verteilungsnenner des SOLL steht in jedem Monat entweder das Balkonkraftwerk oder seine Module, nie beide. Welcher Weg wann passt
> (Balkonkraftwerk allein, Balkonkraftwerk + PV-Module, Wechselrichter + PV-Module), steht in
> [HANDBUCH_EINSTELLUNGEN §3.5](HANDBUCH_EINSTELLUNGEN.md#35-balkonkraftwerk-mit-mehreren-ausrichtungen--und-wann-wechselrichter--pv-module).
>
> **Dieselbe Erzeuger-Abgrenzung gilt für die Community-Stammdaten** (`services/community_service.py`, §3.11): Neigung und Ausrichtung
> werden über beide Typen gemittelt, nur über die heute aktiven Erzeuger (erst `ist_aktiv_an(heute)`, dann der Selektor; ebenso
> Wallbox- und Balkonkraftwerk-Leistung; N-617) — der Community-Server rechnet nichts nach, eine falsche Ausrichtung misst die Anlage
> gegen die falsche Vergleichsgruppe.

#### SOLL-Berechnung (PVGIS)

> **Genau eine Prognose ist die aktive.** eedc bewahrt beliebig viele PVGIS-Abrufe einer Anlage auf;
> gelesen wird ausschließlich die als *aktiv* markierte — auch wenn das bewusst eine ältere ist
> (Nutzerwille, [Einstellungen → Solarprognose](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose)).
> Auswahlregel: `ist_aktiv == True`, `ORDER BY abgerufen_am DESC`, `LIMIT 1`; SoT
> `services/prognose_auswahl.py`, datenbankseitig gesichert durch einen partiellen Unique-Index
> (ADR-002/P5). Ist **keine** Prognose aktiv, bleibt die SOLL-Seite leer, statt eine beliebige zu zeigen.

> **Wann eine Prognose von selbst nachgezogen wird (#363).** Eine Prognose wird beim
> Abruf eingefroren; ändert sich die Anlage danach, rechnet jede SOLL-Sicht gegen eine Anlage, die
> es nicht mehr gibt (gemeldeter Extremfall: 357 MWh Jahres-SOLL für ein 2,4-kWp-Balkonkraftwerk).
> Der nächtliche Job `pvgis_aktualitaet` prüft deshalb je Anlage, **ob die aktive Prognose noch
> passt** — SoT `services/pvgis_aktualitaet.py`, dieselbe Funktion versorgt die Statusanzeige der
> Einstellungs-Kachel. Auslöser sind ausschließlich:
>
> | Auslöser | Vergleich |
> | --- | --- |
> | Nennleistung | Σ `get_erzeuger_kwp` der aktiven Erzeuger gegen `gesamt_leistung_kwp` |
> | Ausrichtung / Neigung | nach kWp gewichtet, wie im Speicherpfad |
> | Standort | `latitude`/`longitude` der Anlage |
> | Horizontprofil | hinzugekommen oder entfernt |
> | Strahlungsdatensatz | `raddatabase` der Zeile gegen den der konfigurierten API-Version |
>
> Ein Horizontprofil, das durch ein anderes ersetzt wird (neuer Upload über ein bestehendes), ist **kein** Auslöser — nur «da /
> nicht da» wird verglichen (`horizont_verwendet`). Ebenso die Sende-Regel vom 12.12.2026 (die alte 49er-Antwort geht ohne den
> doppelten Endpunkt hinaus): eine vorher abgerufene Prognose bleibt bis zum nächsten Abruf die alte (Wirkung ≤ 0,12 % im Jahr,
> gemessen). Handbuch und Lösungsweg `horizontprofil_alte_datei` nennen deshalb «Prognose neu abrufen».
>
> **Das Alter ist ausdrücklich KEIN Auslöser.** PVGIS rechnet auf einem abgeschlossenen Klimamittel
> (API v5_2 → PVGIS-SARAH2 2005–2020, v5_3 → PVGIS-SARAH3 2005–2023); bei unveränderten Eingaben
> liefert ein zweiter Abruf dieselbe Zahl, ein turnusmäßiger Abruf wäre Last ohne Wirkung. Die
> Systemverluste sind ebenfalls kein Auslöser, sondern werden in den Neuabruf **übernommen** — sie
> sind nirgends sonst gespeichert. Die abgelöste Prognose bleibt als inaktive Zeile erhalten.
>
> eedc fragt PVGIS mit der API-Version v5_3 (Strahlungsdatensatz SARAH3, #363); Bestandsprognosen ohne `raddatabase` werden genau
> einmal automatisch nachgezogen, danach rechnen alle Installationen auf derselben Grundlage.

> **Wann die AC-Kappung NICHT greift (F-11).** Die Grenze begrenzt, was ein Wechselrichter **ins Haus abgibt** — nicht, was die
> Module ernten. Hängt am **Träger der Grenze** ein **DC-gekoppelter** Speicher, läuft der Überschuss gleichstromseitig in den Akku,
> ohne je durch den Wechselrichter zu müssen; er ist dann **nicht verloren**, und eine Kappung des Erzeugungsprofils würde ihn
> wegrechnen. SoT `core/berechnungen/wr_kappung.py::_dc_speicher_traeger`.
>
> | Lage | Kappung |
> | --- | --- |
> | kein Speicher am Träger | **ja** (#347/#354 unverändert) |
> | **DC**-gekoppelter Speicher am Träger | **nein** — der Überschuss lädt den Akku |
> | **AC**-gekoppelter Speicher am Träger | **ja** — alles läuft durch den Wechselrichter |
> | Speicher ohne Zuordnung, oder an einem *anderen* Wechselrichter | **ja** — er kann den Überschuss dieses Erzeugers nicht aufnehmen |
>
> **Warum die IST-Größe die Ernte *vor* dem Speicher ist** — das entscheidet nicht der Hersteller,
> sondern die eigene Bilanz: `direktverbrauch = max(0, pv − einspeisung − speicher_ladung)`
> (§3.1). Die Speicherladung wird von der PV-Summe **abgezogen**, sie muss darin enthalten sein.
> Die [Sensor-Referenz](SENSOR-REFERENZ.md) sagt dasselbe in Worten, und der BKW-Akku-Kanon führt
> Ladung/Entladung als eigene Speicher-Investition daneben.
>
> **Die Kopplung eines Speichers** (`parameter.kopplung`, #351) liest `wr_kappung` für **SOLL**-Werte (Prognose-Kanon und
> PVGIS-Monatsprognose) — wer sie ändert, verschiebt sein SOLL. Auf der IST-Seite rechnet mit ihr nur der Messpunkt-Vertrag (iii) der
> Wandlungsverluste (N-588, §1: ein DC-gekoppelter Speicher sperrt den Abzug in Ersparnis, USt und CO₂); die Energiebilanz liest sie
> nicht.

**Mit Pro-Modul-PVGIS-Daten:**
```
SOLL_Monat = PVGISPrognose.module_monatswerte[modul_id][monat].e_m
```

**Fallback (ältere Prognosen — proportional nach kWp):**
```
kWp_Anteil = Modul_kWp / Gesamt_kWp
SOLL_Monat = PVGISPrognose.monatswerte[monat].e_m * kWp_Anteil
```

`Gesamt_kWp` sind die kWp, für die die aktive Prognose gerechnet ist (N-661; `PVGISPrognose.gesamt_leistung_kwp`,
`core/berechnungen/erzeuger_traeger.py::soll_nenner_kwp`) — in *Komponenten → PV-Strings*, *Auswertungen → Prognose* und im
Jahresbericht-PDF gleich; nur eine Prognose ohne gespeicherte kWp fällt auf die Σ der Strings zurück. Das saisonale Mittel
(„typischer Monat") der Gesamtlaufzeit folgt derselben Regel (N-683): das SOLL eines Strings ist das Mittel seines Monats-SOLL über die
Jahre, in denen er in diesem Monat **aktiv** war (Anschaffung, Stilllegung), mit demselben Nenner wie seine Jahreswerte; die
Anlagen-Zeile ist je Jahr die Σ der in diesem Monat aktiven Strings, über die Jahre gemittelt. Ein String ohne aktiven Monat hat dort
kein SOLL (0 wie sein IST-Mittel). Der Hinweis über der Sicht, die gespeicherte PVGIS-Prognose passe nicht zur Anlage, vergleicht die
Prognose-kWp mit den **heute aktiven** Strings (N-684). Der PDF-Jahresbericht nutzt denselben Weg (Pro-Modul-Werte vor kWp-Verteilung).

**Faire Vergleichsbasis:** SOLL wird NUR für Monate gezählt, die auch IST-Daten haben (kein aufgeblähtes SOLL bei Teil-Jahren). Im
Block „SOLL/IST pro PV-String“ unter *Auswertungen → Prognose* (Jahressicht) trägt ein Monat ohne IST-Wert die Zeile mit SOLL **0**, IST, Abweichung, Prozent und
Performance Ratio ohne Wert («—», `None`), und geht nicht in das Jahres-SOLL des Strings ein
(`api/routes/cockpit/pv_strings.py::_string_im_jahr`, Quote im Layer `core/berechnungen/monatsfenster.py::soll_ist_monat`). Ein Monat
mit IST 0 bleibt 0 mit voller Abweichung (Harte Regel «Zähler und HA-Parität» Nr. 2 c und Nr. 6, seit 18.12.2026; vorher trug der
Monat ohne Wert IST 0 und Abweichung 0). Den Monatsverlauf der Anlage (Σ SOLL, Σ IST über die Strings mit Wert, Abweichung) liefert die
Route als Feld `monatsverlauf` (`_monatsverlauf`, Jahr und «alle Jahre»); der Client rechnet ihn nicht. Im saisonalen Mittel ist das
IST-Mittel und die IST-Summe eines Monats ohne einen Jahrgang mit Wert `None`, nicht 0 (`_string_saisonalwerte`,
`_saisonal_aggregiert`). Das Jahres-IST eines Strings ist die Summe über seine Monate mit Wert; ohne einen solchen Monat hat es
keinen Wert, ebenso Jahres-Abweichung, Prozent, Performance Ratio und spezifischer Ertrag (`_string_im_jahr`, seit 19.12.2026).
Die Summe der Anlage über alle Strings (`ist_gesamt_kwh`) zählt die Strings mit Jahreswert; trägt kein String einen, hat sie
keinen Wert, ebenso Abweichung und Prozent (`get_pv_strings`, Layer `soll_ist_monat`, seit 19.12.2026; vorher 0). Dasselbe gilt im
Abschnitt „String-Vergleich" des Jahresbericht-PDF (N-616): beide Sichten nehmen „Monat mit Wert" aus derselben Auflösung
(`lade_pv_je_monat`, Quelle gemessen oder verteilt) und kürzen den Anschaffungs-/Stilllegungsmonat mit derselben Funktion
(`core/berechnungen/monatsfenster.py::soll_im_laufmonat`). Das PDF nennt an der Zeile „n von N Monaten", wenn es weniger als der
Berichtszeitraum sind. Sein spezifischer Ertrag ist im Einzeljahr IST ÷ kWp, im Gesamtzeitraum der saisonal gewichtete Jahreswert der
Cockpit-Kachel (`core/berechnungen/spez_ertrag.py::berechne_spez_ertrag_annualisiert`), je String über seine Monate und mit seinem
Monats-SOLL als Gewicht; ohne Erzeugung oder Nennleistung steht „–". Das IST je String kommt ebenfalls aus dieser Auflösung (N-620) —
auch für ein Balkonkraftwerk ohne eigenen Wert in einem Monat mit Anlagenwert: es bekommt den Anteil, den `lade_pv_je_monat` ihm gibt,
gekennzeichnet „geschätzt (kWp-Anteil)", gewichtet über `get_erzeuger_kwp`, auch wenn seine Leistung nur in `leistung_wp × anzahl`
steht (N-621). Die Monats-Fakten teilen den Rest genauso (`erzeugung.bkw_aus_anlagenwert_kwh`), Σ des Abschnitts = Monatstabelle =
PV-Strings.

**Der laufende Monat zählt anteilig (N-69):** PVGIS liefert Monatssummen; im laufenden Monat stünde die volle Summe als Nenner über
einem angefangenen Ertrag, und die Quote mäße das Datum statt die Anlage.

```
Tage      = min(heutiger Tag, Tage im Monat)   im laufenden Monat, sonst alle Tage
SOLL_kWh  = PVGIS-Monatswert × Tage ÷ Tage im Monat
```

Gekürzt wird der **Nenner**, nicht das Zeitfenster des IST — sonst verlöre die Monatssicht ihre einzige Einordnung des PV-Werts bis
zum Monatsabschluss. Der laufende Tag zählt voll mit (ihn wegzulassen machte den Nenner kleiner und die Quote höher); innerhalb des
Monats gilt Gleichverteilung. Ein Monat in der **Zukunft** hat null Tage und damit kein SOLL — die Sichten lassen die Quote weg, statt
0 % zu melden. Abgeschlossene Monate bleiben unberührt. SoT der Formel: `core/berechnungen/monatsfenster.py` (auch die
Speicher-Auslastung zählt ihre Tage dort; die Grundlast-Hochrechnung zählt dort mit eigener Regel, siehe unten). Die Jahres-Sicht
summiert die Monatswerte und erbt die Kürzung ohne eigene Rechnung; die Oberfläche weist das Fenster aus („anteilig · 4 von 31 Tagen").

**Die Grundlast des laufenden Monats zählt bis zur letzten vollen Stunde (N-886):** in *Cockpit → Monat* stehen die Tage der
Grundlast-Energie im **Zähler** des Grundlast-Anteils, der Gesamtverbrauch daneben reicht bis zur letzten vollen Stunde
(Kanal- und HA-Stundenzeilen). Der volle laufende Tag stellte am 1. um 12 Uhr die Grundlast von 24 Stunden gegen den Verbrauch von
12 Stunden — der Anteil doppelt so hoch.

```
Tage_Grundlast  = (heutiger Tag − 1) + volle Stunden des heutigen Tages ÷ 24   im laufenden Monat, sonst alle Tage (Zukunft 0)
Grundlast_kWh   = Grundlast_kW × 24 × Tage_Grundlast
Grundlast-Anteil = Grundlast_kWh ÷ Gesamtverbrauch × 100
```

SoT: `core/berechnungen/monatsfenster.py::tage_bis_volle_stunde`, Formel `core/berechnungen/grundlast.py::berechne_grundlast`,
Aufrufer `api/routes/aktueller_monat/__init__.py::_berechne_monat` mit der Uhr der Route. Das PVGIS-SOLL (Tage im Nenner) zählt
weiter den vollen laufenden Tag. *Cockpit → Jahr* summiert die Monatswerte (`Grundlast-Anteil` in der Faltungstabelle oben) und erbt
die Regel. Benannte Grenze, unter einer Stunde: in den ersten Minuten einer Stunde, bevor die Stundenzeile geschrieben ist, zählt die
Grundlast eine Stunde mehr als der Verbrauch; reicht der Verbrauch aus MQTT-Rohwerten bis jetzt, zählt sie bis zu eine Stunde weniger.

**Der Anschaffungsmonat zählt ebenso anteilig (F-34):** dieselbe Schieflage am anderen Ende — die Kante kommt aus den Stammdaten,
nicht aus dem Kalender.

```
Tage      = Tage des Monats zwischen Anschaffungs- und Stilllegungsdatum (beide inklusive)
SOLL_kWh  = PVGIS-Monatswert × Tage ÷ Tage im Monat
```

Gekürzt wird wieder der **Nenner**; der Stilllegungsmonat ist die Spiegelkante und wird genauso behandelt.

> ⚠ **Zwei Datums-Ebenen, zwei Formeln — bewusst nicht zusammengelegt.**
> `monatsfenster` beantwortet *„wie viel des Monats ist am Stichtag vergangen"* (Kalender),
> `monatsfenster_investition` *„wie lange gab es dieses Gerät in diesem Monat"* (Stammdaten). Wer
> beide braucht, ruft beide und nimmt das kleinere Fenster. Das ist dieselbe Trennung, die
> [ARCHITEKTUR §4](ARCHITEKTUR.md) für `anschaffungsdatum` gegen `Anlage.installationsdatum`
> zieht — ihre Vertauschung hat schon zweimal zu Abstürzen geführt.

Die **saisonale** Zeile der Laufzeit-Sicht kürzt bewusst **nicht**: sie stellt einen IST-Durchschnitt über mehrere Jahre einem
Klimamittel gegenüber; ein angebrochener Anschaffungsmonat verzerrt dort bereits den IST-Durchschnitt, beide Seiten zu kürzen hieße,
ihn doppelt zu bestrafen (#366).

**SOLL im Monatsbericht:** derselbe Grundsatz — der Monatswert kommt aus den Monatszeilen **genau der aktiven** Prognose, nie aus einer
Summe über mehrere.

#### AC-Kappung im SOLL (ab v4.0.9, #354/#367)

Das PVGIS-SOLL rechnet aus der **Modulleistung (DC)** und kennt die Grenze des Wechselrichters
nicht. Bei einer überbelegten Anlage ist es damit systematisch unerreichbar: was das Gerät mittags
abriegelt, taucht im SOLL/IST-Vergleich als Minus auf, das der Betreiber nicht zu verantworten hat.

Die Kappung wirkt **stündlich**, nie als kWp-Deckel — ein 7-kW-Gerät begrenzt die Mittagsspitze,
nicht den Morgen (Begründung im Modul-Docstring `core/berechnungen/wr_kappung.py`). Weil `PVcalc`
nur Monatssummen liefert, entsteht der Faktor aus einem eigenen **`seriescalc`**-Stundenprofil
derselben Anlage:

```
Faktor_Monat = Σ min(Stunde, AC-Grenze) ÷ Σ Stunde      (über 2018–2020, ertragsgewichtet)
SOLL_Monat   = PVcalc.e_m × Faktor_Monat
```

Damit bleibt PVGIS die **einzige** Ertragsquelle; hier entsteht kein zweiter Ertragswert, nur ein Faktor ≤ 1. Drei Jahre statt einem,
damit der Faktor nicht das Wetter eines Einzeljahres trägt.

> **Die Grenze gehört dem Wechselrichter, nicht der Himmelsrichtung.** Mehrere Strings an einem Gerät teilen sich seine AC-Grenze und
> werden **gemeinsam** gekappt, anteilig nach ihrem Stundenbeitrag — auch über Orientierungsgruppen hinweg (je String einzeln gekappt
> erreichte oft keiner allein die Grenze, die gemeinsame Mittagsspitze aber schon).

Woher die Grenze kommt (SoT `core/investition_kennwerte.get_wr_grenze_kw`, Zuordnung
`wr_kappung.zuordne_grenzen`):

| Erzeuger | Grenze | Geteilt? |
| --- | --- | --- |
| `balkonkraftwerk` | eigener Parameter `wechselrichter_leistung_w` | nein — Erzeuger und Wechselrichter sind ein Gerät |
| `pv-module` | `max_leistung_kw` des zugeordneten **Wechselrichters** (Fallback: Legacy `leistung_ac_kw`, dann die Spalte `leistung_kwp`, die dort kW AC trägt) | **ja** — alle Strings desselben Geräts |

**Ohne gepflegte Grenze wird nicht gekappt** (`None`, kein Default) und PVGIS gar nicht zusätzlich
gefragt — die Prognose bleibt dann ungekappt. Fällt der `seriescalc`-Abruf aus, gibt es
**keine** Faktoren statt geratener: ein ungekapptes SOLL ist eine bekannte Größe, ein halb
gekapptes wäre keine.

Derselbe Layer kappt die **Tages**-Prognose (`services/prognose_kanon.py`) mit denselben Grenzen und derselben Gruppierung.

#### IST-Berechnung

Der IST-Wert je Modul kommt aus dem Read-time-SoT `core/berechnungen/pv_verteilung.py`
(`resolve_pv_je_modul`) — **nicht** aus einem rohen Feldzugriff. Präzedenz:

```
1. Messwert       InvestitionMonatsdaten.verbrauch_daten["pv_erzeugung_kwh"]
                  → Quelle „gemessen" — IMMER und AUSNAHMSLOS
2. Lücke füllen   (Monatsdaten.pv_erzeugung_kwh − Σ eigene BKW-Werte − Σ gemessene) × kWp_Anteil,
                  auf die Module UND die selbst tragenden Balkonkraftwerke OHNE eigenen Wert
                  (Rest nie unter 0; BKW-Gewicht über get_erzeuger_kwp, N-621)
                  → Quelle „geschätzt (kWp-Anteil)", in der Anzeige gekennzeichnet
3. keine Quelle   kein Wert (kein 0)
```

**Die Präzedenz ist modulweise, nicht anlagenweit:** der Gesamtwert füllt **Lücken**, er überschreibt keine Messungen — auch wenn nur
ein Modul keinen eigenen Wert hat (Teil-Messung entsteht bei jedem Sensor-Aussetzer, jedem neu angelegten String und in jedem Monat vor
der Umstellung auf Pro-String-Messung).

Übersteigt die Summe der Messwerte den Gesamtwert, wird der Rest auf 0 geklemmt statt negativ
verteilt (`Σ > Gesamtwert`) — das ist ein Messfehler und gehört gemeldet, nicht weggerechnet.

**Der Gesamtwert ist ausschließlich Eingang dieser Auflösung.** Er darf in keiner einzelnen
Berechnung direkt gelesen werden; jede PV-Zahl kommt aus der Pro-Modul-Schicht bzw. deren Summe.
Zielbild für die Erfassung: alle Strings erfassen und „PV gesamt" auf „keine" setzen —
zusammengefasst wird höchstens je Ausrichtung/Neigung, sonst kippt die Multi-Orientierungs-Prognose.
Die anteilige Verteilung ist ein Übergangswerkzeug, kein Dauerzustand.

**Der kWp-Anteil ist ein Prognose-, kein Ertragsschlüssel** (ADR-002/P2): auf der IST-Seite verteilt
er nur, wenn kein Messwert existiert — und dann sichtbar beschriftet. Solange die Werte verteilt sind,
nennen die String-Sichten bewusst **keinen besten oder schwächsten String**: eine Platzierung wäre
dort nur die Reihenfolge der Nennleistungen.

##### Regel 1 gilt nur für echte Messungen (#352, seit v4.0.9)

Die Präzedenz oben liest „ein eigener Wert in der Zeile = gemessen". Das gilt nur für echte Messungen: zwei Schreibwege legen eine
**gerechnete** Zahl in die Zeile — der Import einer Legacy-Gesamtspalte (`_distribute_legacy_pv_to_modules`, aus CSV-Backup, Portal-
und Custom-Import) und der Monatsabschluss, wenn der zerlegte Vorschlag von Connector oder Cloud-Import übernommen wird
(`_mapped_or_distribute`). Diese Wege vermerken am Wert, dass er gerechnet ist:
`InvestitionMonatsdaten.source_provenance["verbrauch_daten.<feld>"]["abgeleitet"]` trägt
`kwp_anteil` (PV) bzw. `kapazitaet_anteil` (Speicher). SoT der Marken und ihrer Positivliste:
`services/provenance.py` (`ABGELEITET_*`, `gepruefte_ableitung`). Der Ladepfad
`services/pv_monatswerte.py` liest sie **aus derselben Zeile** — kein Join, keine zweite Abfrage —
und übergibt sie als `PvModul.eigen_ist_abgeleitet`; `resolve_pv_je_modul` liefert dafür
`QUELLE_VERTEILT` statt `QUELLE_GEMESSEN`, **ohne den Wert anzufassen**.

Drei Grenzen, alle bewusst:

- **Ein Empfänger = keine Zerlegung.** Geht der Gesamtwert an genau ein Modul bzw. einen Speicher,
  ist er unverzerrt dort und bleibt `gemessen` — dieselbe Grenze, die der Monatsabschluss für
  Beschriftung und Konfidenz zieht (`ist_verteilt`).
- **Der Client meldet die Herkunft, das Backend rät sie nicht.** Nur die Oberfläche weiß, ob der
  Anwender den zerlegten Vorschlag übernommen oder eine eigene Zahl getippt hat; sie schickt die
  Marke im Investitions-Payload als `abgeleitet_felder` mit (gleiches Muster wie `geprueft_gegen`).
  Client-SoT: `lib/erfassungZustand.ts::abgeleiteteMarke` — sie schweigt, wenn ein gleich hoher
  Vorschlag **ohne** Marke danebensteht, weil dann nicht entscheidbar ist, welcher übernommen wurde.
- **Kein Altbestand-Heilen.** Bereits gespeicherte Zeilen bleiben mehrdeutig: derselbe `writer`
  steht dort für „echte Pro-Modul-Spalte aus der CSV" *und* für „verteilt". Rückwirkend trennen geht
  nicht ([[feedback_kein_grosser_heiler_knopf]]); die Marke wirkt ab dem nächsten Schreibvorgang.

Der Daten-Checker zählt markierte Werte nicht als Messung. Damit ein vollständig importierter Monat dadurch nicht von OK auf ERROR
fällt, kennt `klassifiziere_pv_monat` den Parameter `n_abgeleitet`: decken die gerechneten Werte den Monat ab, ist er `verteilt` (INFO)
— die Zahlen sind da, sie sind nur nicht gemessen.

> **Teil-Lücke ohne Gesamtwert (ADR-002/P2):** ist nur ein Teil der Module gemessen und **kein** Gesamtwert hinterlegt, behält die
> Pro-Modul-Sicht ihre Messwerte, und die Anlagen-Summe trägt dieselben vorhandenen Werte — `Σ Strings = Σ Anlage`, gekennzeichnet als
> Teilsumme (`pv_vollstaendig=False`); der Daten-Checker nennt den Monat (ein Modul-Ausfall kann auch korrekt sein). Die Prüfungen
> rechnen nur mit vollständigen Monaten.

**Beim Import und beim Monatsabschluss** gilt dieselbe Rangfolge auf der *Vorschlags*-Seite: Ist ein
Connector-Feld einer Komponente zugeordnet, geht der volle Zählerstand dorthin („Vom Wechselrichter
(Zählerstand-Differenz)"); ohne Zuordnung wird nach Nennleistung verteilt und heißt dann „Gesamtwert,
anteilig nach kWp auf die Strings verteilt" — mit niedrigerer Konfidenz als jede gemessene Quelle.
Der Zuordnungs-Schritt des Import-Wizards schlägt die Anteile ebenfalls **nach Nennleistung** vor
(bzw. nach Kapazität bei Speichern); ist die Bezugsgröße nirgends gepflegt, verteilt er gleichmäßig
**und sagt dazu, dass das keine proportionale Aufteilung ist**.

#### IST je Erzeuger auf **Tagesebene** (ab v4.0.9, #350)

Die Präzedenz gilt auch auf der Tagesebene (#406, Abschnitt *Der Anlagen-Zählerstand* unten); verteilt wird dort nur, wenn ein
**Anlagen-Zählerstand** vorliegt und die Einzelzähler den Tag nicht vollständig tragen.

```
erzeuger_kwh[inv_id] = Σ komponenten_kwh[pv_<id> | bkw_<id>]      (Boundary-Rollup)
                     ∨ Σ TagesEnergieProfil.komponenten je Stunde  (Fallback, kein Rollup)
eigener Zähler, Zeile mit 0                   ⇒ 0 (Harte Regel Nr. 2 c; kein Rückfall auf die Leistung)
kein eigener Sensor, kein Anlagen-Zählerstand ⇒ kein Eintrag (kein 0, kein kWp-Anteil)
kein eigener Sensor, Anlagen-Zählerstand da    ⇒ kWp-Anteil am Rest, als abgeleitet markiert
```

SoT der Formel: `core/berechnungen/energie.py::erzeuger_kwh_je_investition`, ausgeliefert als
`TagWerteResponse.erzeuger_kwh` (`GET /api/energie-profil/{id}/tage-werte`). Zwei Eigenschaften
sind dabei nicht optional:

- **Der Schlüssel ist die Investitions-ID, nicht der Komponenten-Key.** Dasselbe Balkonkraftwerk heißt im Live-Keyspace `pv_<id>` und
  im Boundary-Keyspace `bkw_<id>` (`snapshot/komponenten_beitraege._TYP_PREFIX` gegen `live_komponenten_builder`); je Roh-Key gruppiert
  bekäme ein Gerät zwei Spalten, deren Belegung vom Schreibpfad des Tages abhängt.
- **Eine kWp-Verteilung nur MIT Kennzeichnung — und nur je Tag.** Eine so gefüllte Tageszahl wäre ohne Marke von einer Messung nicht zu
  unterscheiden (Klasse #352): `source_provenance` trägt je `komponenten_kwh`-Sub-Key die Marke `ABGELEITET_KWP_ANTEIL`. ⚠ **Auf der
  Stundenebene gibt es keine Verteilung** — dort trüge der kWp-Schlüssel eine Form, die die Stunde nicht hat (Ost und West wären um
  8 Uhr formgleich). Ohne Anlagen-Zählerstand bleibt es überall bei „kein Eintrag": die Oberfläche nennt das Gerät und den Weg zur
  Zuordnung.

##### Der Anlagen-Zählerstand: Summe immer, Aufschlüsselung aufgelöst (ab 2026-09-04)

Das Feld *Anlage (Basis) → PV-Erzeugung Zählerstand (kWh)* landet über `basis["pv_gesamt"]` in `Monatsdaten.pv_erzeugung_kwh` und ist
damit **Eingang der Monats-Auflösung** (P7). Zugleich ist es ein **Snapshot-Zähler der Kategorie `pv`**
(`snapshot/keys.py::BASIS_ZAEHLER_FELDER`) und trägt damit auch Tag und Stunde — als **Summe der ganzen Anlage** (F-7): wer nur einen
Summenzähler hat, bekommt vollständige Tageswerte; was fehlt, ist allein die Aufschlüsselung je Erzeuger. Alle Ausrichtungen als *eine*
Investition zu führen bleibt **falsch**: `services/pv_orientation.py` gruppiert je Investition nach (Neigung, Azimut), eine
zusammengelegte Anlage bekäme einen systematisch falschen Tagesgang im gesamten Prognose-Kanon inklusive HA-Prognose-Sensoren und
PVGIS-SOLL.

> ⚑ **Der folgende Absatz ist die Regel des Bestandspfads** — Tage, deren Kanäle den Tag nicht voll decken (ohne HA-Statistik, vor dem
> Spiegel, Lücke). Für Kanal-Tage gilt W2 (§1): keine Wahl Einzel/Aggregat je Tag, kein 1-%-Kriterium, keine Skalierung gemessener Werte.

**Die Regel ist die Präzedenz je Tag (#406)** — die Entsprechung der Monatsregel `resolve_pv_je_modul`, auf den Tag übertragen, SoT
`core/berechnungen/pv_tages_praezedenz.py`:

1. Liefern **alle** am Tag aktiven Erzeuger über den ganzen Tag einen eigenen Zählerwert, gilt
   ihre Summe. Der Anlagen-Zählerstand zählt dann nicht mit.
2. Sonst trägt der **Anlagen-Zählerstand** den Tag — und auf der Tagesebene wird er über
   `resolve_pv_je_modul` in die Erzeuger **aufgelöst**: gemessene behalten ihren Wert, die übrigen
   bekommen den kWp-gewichteten Anteil am Rest und tragen in `source_provenance` die Marke
   „abgeleitet".
3. Gibt es keinen Anlagen-Zählerstand, bleibt es bei den gemessenen Erzeugern.

⚠ **Auf der Stundenebene wird NICHT verteilt** — dort wählt die Präzedenz nur die Summe. Über
einen Tag mittelt sich der Ost/West-Unterschied der kWp-Gewichtung weitgehend aus, über eine
Stunde nicht: Ost und West bekämen um 8 Uhr formgleiche Kurven. Was sich stündlich nicht zuordnen
lässt, steht im Tagesverlauf als **„PV (übrige)"**.

⛔ **Was unverändert gilt: nie beides zusammen.** `komponenten_kwh` hat einen flachen Keyspace, und
die Tages-PV ist die Summe aller `pv_`/`bkw_`-Schlüssel (`summe_pv_bkw_kwh`). Stünde `pv_gesamt`
neben `pv_7`, wäre die Anlagensumme neben ihrem eigenen Summanden gebucht — Doppelzählung. Der
Anlagen-Zählerstand wird *aufgelöst*, nicht *verdrängt* und nicht *addiert*.
Eine Bedingung, die die Zuordnung statt die Daten fragt („der Anlagen-Zählerstand zählt nur, solange kein Erzeuger einen eigenen
Zähler trägt"), gilt nicht: sie nähme zugeordneten Zählern ohne frühere Werte deren gemessene PV und hielte eine teilweise bezählte
Anlage dauerhaft zu klein (#406). **Die Monatswerte sind in allen Lagen vollständig.**

Bleibt gar kein kumulativer PV-Zähler übrig — weder je Erzeuger noch für die Anlage —, sagt die Tagessicht das, statt zu rechnen:
`TagesBilanz.pv_erfasst` trennt „0 kWh gemessen" (Nacht, Schnee — gültig) von „nicht erfasst". Im zweiten Fall bleiben **Erzeugung,
Eigenverbrauch, spezifischer Ertrag, Performance Ratio und CO₂ leer** — nie ein negativer Eigenverbrauch aus `0 − Einspeisung`
(T89667 #109). Regel-SoT: [KONZEPT-UNVOLLSTAENDIGE-WERTE](KONZEPT-UNVOLLSTAENDIGE-WERTE.md) — eine Summe darf 0 bleiben, eine Differenz
mit fehlendem Summanden nicht. Die Zuordnungs-Seite und der Daten-Checker nennen in dieser Lage den Weg über einen HA-Integral-Sensor
je Erzeuger ([HANDBUCH_DATEN_CHECKER §5.2](HANDBUCH_DATEN_CHECKER.md#52-fehlende-kwh-zähler-in-der-datenquellen-zuordnung-ergänzen)).

Der Client schlüsselt **ab zwei Erzeugern** auf (`lib/erzeugerSpalten.ts`, geteilt von
*Cockpit → Tag* und *Auswertungen → Tabelle*) und berücksichtigt Anschaffungs-/Stilllegungsdatum.
Im Stundenverlauf **ersetzen** die Geräte-Flächen die PV-Fläche, statt auf ihr zu liegen; der
ungedeckte Rest (`pvRestKw`) steht als „PV (übrige)" daneben, damit die Stapelhöhe die Erzeugung
bleibt. Die Energie-Bilanz (`erzeugung`, `pv_anlage`, `bkw`) rechnet unverändert aus ihren eigenen
Quellen — die Aufschlüsselung ist eine Auskunft, keine Summe.

#### Kennzahlen pro String

```
Abweichung_kWh        = IST - SOLL
Abweichung_%          = (IST - SOLL) / SOLL * 100
Performance_Ratio      = IST / SOLL
Spez. Ertrag (kWh/kWp) = IST_Jahr / Modul_kWp
```

**Ohne aktive PVGIS-Prognose** entfallen Abweichung und Performance Ratio (`None`); IST,
Ertragsanteil und spezifischer Ertrag bleiben, und die Sicht zeigt sie (#350).

**Anlagenzeile der Gesamtlaufzeit** (`GET /cockpit/pv-strings-gesamtlaufzeit`, Spalte/Karte «kWh/kWp»): `spezifischer_ertrag_zeitraum_kwh_kwp`
= IST gesamt ÷ Anlagen-kWp über `kennzahlen.spezifischer_ertrag_kwh_kwp` — der Wert **der ganzen Laufzeit, nicht aufs Jahr normiert**
(anders als der Sensor `spezifischer_ertrag_kwh_kwp`, §3.1). Seit Päckchen Z-Client; vorher im Client. Die Jahressicht trägt
dasselbe als `spezifischer_ertrag_kwh_kwp` am Kopf von `GET /cockpit/pv-strings` (IST des Jahres ÷ Anlagen-kWp, Päckchen BB4).

**Alle Jahre** (*Auswertungen → Prognose*, Jahr = «Alle Jahre», Päckchen BB4): Kacheln, String-Tabelle, Balken, Platzierung und
Monatsverlauf «Summe aller Jahre» lesen `GET /cockpit/pv-strings-gesamtlaufzeit` (der Client benennt nur um,
`PvStringsTeile.tsx::laufzeitAlsJahr`) — bis dahin faltete der Client die Jahres-Antworten (Σ gerundeter Jahre). Dazu trägt
jeder String `abweichung_gesamt_kwh` (IST − SOLL) und `monatswerte_summe[]`:

```
prognose_summe_kwh(Monat) = Σ über die Jahre des Monats-SOLL der Jahressicht (nur Monate mit IST, F-34 im Lauf-Monat)
ist_summe_kwh(Monat)      = Σ über die Jahre des Monats-IST
```

Das ist **die Summe**, nicht das Saisonal-Mittel (`saisonalwerte`, ohne F-34 und über die Monate, in denen der String aktiv war).
Die Platzierung entscheidet `_ranking` über die Laufzeit-Quelle je String (ein verteiltes Jahr macht ihn «verteilt»); ein Jahr,
in dem ein String noch keinen Wert hatte (`fehlt`), sperrt sie nicht — anders als die Jahressicht jenes Jahres. Der Mehrjahres-Chart
(Performance je Jahr) liest weiter die Jahres-Antworten selbst; ein String ohne Performance Ratio ist dort eine Lücke, kein Punkt.
**Ohne Wert (Harte Regel Nr. 6, seit 19.12.2026):** das IST eines Strings ist die Σ seiner Jahre mit Wert; trägt kein Jahr
einen Wert, hat er kein IST, keine Abweichung, keine Performance Ratio und keinen spezifischen Ertrag (Layer
`monatsfenster.soll_ist_monat`, wie die Jahressicht); die Anlagen-Summe zählt die Strings mit Wert, ohne einen davon kein
Wert (`ist_gesamt_kwh`, `abweichung_gesamt_kwh` optional). Ein IST von 0 ist ein Wert.

**Bester und schwächster String** (`api/routes/cockpit/pv_strings.py::_ranking`, beide Sichten):

```
Platzierung nur, wenn ≥ 2 Strings UND jeder String durchgängig gemessen (Quelle des Zeitraums = gemessen)
bester        = String mit der höchsten Performance Ratio des Zeitraums
schwächster   = String mit der niedrigsten — nur, wenn mindestens zwei Strings eine Performance Ratio tragen
```

Strings ohne Performance Ratio (ohne Prognose, ohne SOLL) oder mit 0 zählen nicht mit; trägt keiner eine, bleibt die Platzierung
leer, ohne Hinweis. Ist auch nur ein String verteilt statt gemessen, steht statt der Platzierung der Erklärsatz —
im Mischfall (mindestens ein String gemessen) der Satz „Nicht alle Module haben gemessene Werte …" (N-653), sonst
„Die Werte je Modul sind nicht gemessen …" (A4/E3, s. oben „Der kWp-Anteil ist ein Prognose-, kein Ertragsschlüssel").
Ist nichts verteilt, aber ein String hat im Zeitraum **gar keinen** Wert (`fehlt`, etwa ein Jahr vor seiner Anschaffung),
bleibt die Sperre — der Satz lautet dann „Nicht alle Module haben in diesem Jahr (bzw. im Zeitraum) Werte …" (Päckchen CC;
bis dahin stand dort der Mischfall-Satz „ein Teil ist anteilig verteilt", der nicht zutraf). Das Feld `vergleich_grund`
(`verteilt` · `teilweise_verteilt` · `nicht_alle_werte`) sagt der Anzeige, welches Zeichen sie setzt («geschätzt
(kWp-Anteil)» bzw. «offen»).

### 3.10 Sonstige Positionen

**Utility:** `utils/sonstige_positionen.py`

Sonstige Positionen sind frei erfassbare Erträge/Ausgaben je Monat (Reparaturen, Wartung, THG-Quote, Abschlag, Guthaben-Auszahlung …), erfasst im [Monatsdaten-Formular](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss). Es gibt sie auf **zwei Ebenen**:

- **Komponenten-Ebene:** `InvestitionMonatsdaten.verbrauch_daten["sonstige_positionen"]`.
- **Anlage-/Basis-Ebene (G19-1):** `Monatsdaten.sonstige_positionen` — für Positionen, die keiner einzelnen Komponente zuzuordnen sind. Gelesen über den Spiegel-Helper `get_md_sonstige_positionen`.

> **Vorrang neues Format:** `get_sonstige_positionen()` liest zuerst `sonstige_positionen`; nur wenn der Schlüssel **fehlt**, greift der Legacy-Fallback `sonderkosten_euro`/`sonderkosten_notiz` (→ eine Ausgabe-Position). Eine additive Start-Migration materialisiert Alt-`sonderkosten_euro > 0` als „… (migriert)"-Ausgabe; die Legacy-Spalten bleiben lesbar (deprecated, nicht neu befüllen). Alt-Sonderkosten zählen damit in den Finanz-Summen (s. [§3.2](#32-finanzen-cockpit)).

Jede `InvestitionMonatsdaten.verbrauch_daten` bzw. `Monatsdaten`-Zeile kann sonstige Positionen enthalten:

```json
{
  "sonstige_positionen": [
    {"bezeichnung": "THG-Quote", "betrag": 200.00, "typ": "ertrag"},
    {"bezeichnung": "Wartung", "betrag": 50.00, "typ": "ausgabe"}
  ]
}
```

**Legacy-Format (backward-kompatibel):**
```json
{"sonderkosten_euro": 50.0, "sonderkosten_notiz": "Wartung"}
```
wird automatisch zu `[{"bezeichnung": "Wartung", "betrag": 50.0, "typ": "ausgabe"}]` konvertiert.

**Aggregation:**
```
Sonstige_Erträge  = Σ(betrag) wo typ == "ertrag"    (alle Komponenten + Anlage-Ebene)
Sonstige_Ausgaben = Σ(betrag) wo typ == "ausgabe"    (alle Komponenten + Anlage-Ebene)
Sonstige_Netto    = Erträge - Ausgaben
```

> **Sichtbarkeits-/Doppelzählungs-Regel:** Die Aggregation filtert nach `aktiv` + Laufzeit-Fenster (Anschaffung → Stilllegung) wie jede andere Position; der Caller übergibt das bereits gefilterte `sonstige_netto` als Skalar an das Finanz-Aggregat. Basis-Positionen zählen **genau einmal** in die Totals; die T-Konto-Zeilen sind reiner Ausweis (kein zweiter Kostenposten).

**Dienstliche Ladekosten:** bei `ist_dienstlich == true` (E-Auto/Wallbox) werden Ladekosten als kalkulatorischer Aufwand verbucht —
als eigener Posten der Ergebnis-Leiter (§3.2, N-633), nicht in den Sonstigen Positionen:
```
Dienstlich_Ladekosten = Netz_kWh * Wallbox_Preis + PV_kWh * Netzbezugspreis
```

> **Warum der PV-Anteil zum Netzbezugspreis zählt, nicht zur Einspeisevergütung.** Der Eigenverbrauch ändert sich durch das Dienstwagen-Flag **nicht** — energetisch ist die Ladung Eigenverbrauch hinter dem Zähler —, also schreibt die EV-Ersparnis (`Eigenverbrauch × Netzbezugspreis`) die dienstlich geladenen kWh voll gut; zurückzunehmen ist genau diese EV-Gutschrift, und die steht zum Netzbezugspreis. Die *entgangene Einspeisevergütung* braucht keinen Buchungssatz: sie steckt bereits in der niedrigeren **gemessenen** Einspeisung.
>
> **Die Energiebilanz bleibt unangetastet** — Eigenverbrauchs-kWh, Eigenverbrauchsquote und Autarkie ändern sich durch diesen Posten nicht; er bewertet nur in Euro.
>
> **Netzanteil:** Wallbox-Stromvertrag, wenn vorhanden, sonst Anlagentarif — jeweils der Monats-Flexpreis vor dem Stammdaten-Arbeitspreis (P8); Aussichten und Cockpit gleich.
>
> **SoT:** `core/berechnungen/dienstliche_ladekosten.py` (ADR-001). Ihn ruft **eine** Stelle (N-633): die Monats-Fakten-Schicht (`services/monats_fakten/bau.py`, mit dem Tarif des Monats), Feld `EmobFakten.dienstliche_ladekosten_euro`. Daraus lesen alle Sichten — Cockpit → Monat und → Jahr, Auswertungen → Tabelle/Finanzen, Monats- und Jahresbericht als Posten der Leiter, Cockpit → Übersicht, Aussichten/Finanz-Prognose und der HA-Sensor `netto_ertrag_euro` als Abzug in ihren Sonstigen Positionen. *Cockpit → Monat* rechnet den Posten auch für einen Monat **ohne** Monats-Fakt (laufender Monat ohne Abschluss) wie die Schicht (HA-Bauform E4e) — Mengen aus derselben Entscheidung (`entscheide_emob_heimladung`), Tarif und Bewertung über `monats_fakten.tarif_des_monats` und `dienstliche_ladekosten_euro`. Hinweis an der Zeile (wortgleich in Backend und Oberfläche): „Strom für den Dienstwagen: Netzanteil zum Wallbox-Tarif, PV-Anteil zum Netzbezugspreis. Die Erstattung des Arbeitgebers steht unter den sonstigen Erträgen."

#### Energie der Sonstiges-Geräte — die Kategorie-Weiche

Welche Menge eines *Sonstiges*-Geräts zählt, entscheidet seine gepflegte Kategorie (`parameter.kategorie`) an **einer** Stelle je
Zeile: `core/berechnungen/imd_monatsaggregat.py::imd_typ_beitrag`. Dieselbe Weiche gilt für die Monatszeile und für die Zeilen aus den
Kanälen (`services/monats_fakten/bau.py::sonstiges_aus_zeilen`, HA-Bauform E4c); gefaltet wird als Anlagensumme (`SonstigesFakten`)
und je Gerät (`SonstigesFakten.je_geraet` → `SonstigesGeraetFakten`, `monats_fakten/roh.py::_falte_sonstiges`) — Σ der Geräte = Summe.

| Kategorie | zählt | auf 0 gesetzt |
|---|---|---|
| `zaehler` (#377) | nichts — Zählerstände sind kein Strom, auch alte Energiefelder eines umgestellten Geräts zählen nicht | alle Mengen und der Erlös |
| `abgabe` (§9.2) | Abgabe an Dritte (`abgabe_kwh`) und den Erlös | Erzeugung, Verbrauch, Eigenverbrauch, Einspeisung, Bezug PV/Netz |
| `erzeuger` | Erzeugung, Eigenverbrauch, Einspeisung, Erlös; trägt die Zeile kein `erzeugung_kwh`, ist das Verbrauchsfeld (`verbrauch_sonstig_kwh` vor `verbrauch_kwh`) die Erzeugung (N-667; eine gepflegte 0 bleibt 0) | Verbrauch, Bezug PV/Netz |
| `verbraucher` | Verbrauch (`verbrauch_sonstig_kwh` vor `verbrauch_kwh`), Bezug PV, Bezug Netz | Erzeugung, Eigenverbrauch, Einspeisung, Erlös |
| leer | alles, wie gepflegt (Abgabe nur im Zweig abgabe) | — |

Die Monatsgrößen, je Anlagensumme und je Gerät gleich:

- **Erzeugung** (`SonstigesFakten.erzeugung_kwh`, je Gerät `SonstigesGeraetFakten.erzeugung_kwh`) — Zweige `erzeuger` und leer; dieselbe
  Summe ist `ErzeugungFakten.sonstige_erzeuger_kwh`, der dritte Summand der Erzeugung hinter dem Zähler (§3.1 „Netzpunkt-Bilanz").
- **Abgabe** (`abgabe_kwh`) — nur Zweig `abgabe`; sie wird vom Eigenverbrauch abgezogen (§3.1 „Formeln").
- **Verbrauch** (`verbrauch_kwh`) — Zweige `verbraucher` und leer.
- **Eigenverbrauch** und **Einspeisung** (`eigenverbrauch_kwh`, `einspeisung_kwh`) — die Erzeugerseite: Zweige `erzeuger` und leer.
- **Bezug PV** und **Bezug Netz** (`bezug_pv_kwh`, `bezug_netz_kwh`) — die Verbraucherseite: Zweige `verbraucher` und leer.

Der **PV-Anteil** eines Verbrauchers im Cockpit (Kachel je Gerät, Monat und Jahr) ist `pv_anteil_prozent` der Gerätezeile =
Bezug PV ÷ (Bezug PV + Bezug Netz) × 100 auf den Werten, die die Zeile trägt (`pv_anteil_ladung.bezug_pv_anteil_prozent`; ein fehlender
Teil zählt 0, ohne Bezug `None`). Seit Päckchen Z-Client; vorher im Client. Dieselbe Definition trägt das Attribut
`pv_anteil_prozent` des HA-Sensors `sonstiges_verbrauch_monat_kwh` (laufender Monat, eine Nachkommastelle;
`ha_export/geraete_fenster.py::_sonstiges_sensoren`, seit Päckchen DD 10.11.2026 — bis dahin teilte es durch den Verbrauch, gleich, solange
Verbrauch = Bezug PV + Bezug Netz).

**Am Tag** (`TagesZusammenfassung.komponenten_kwh`, `TagesEnergieProfil.komponenten`) trägt jedes Gerät **eine** Zahl; die Weiche
dort ist `core/berechnungen/energie.py::sonstiges_kwh_je_richtung` — Richtung aus der Kategorie, Menge als Betrag (das Vorzeichen
unterscheidet sich je Schreibpfad). `erzeuger` ⇒ Erzeugung, `abgabe` ⇒ Abgabe, **eine leere Kategorie zählt am Tag als Verbrauch**
(dieselbe Vorgabe, mit der beide Tages-Schreibpfade den Wert erzeugen); `zaehler` und `speicher` zählen am Tag nicht (beim Speicher
ist die eine Zahl ein Netto-Wert). Der Monat nimmt bei leerer Kategorie **beide** Felder (`SonstigesFakten`, Zeile «leer» oben) —
dort stehen Erzeugung und Verbrauch getrennt gepflegt.

---

### 3.11 Community-Datensatz: abgeleitete Stammdaten

Der Datensatz, den eedc an den Community-Server schickt (`services/community_service.py::prepare_community_data`,
Aufrufer: Vorschau/Teilen `api/routes/community.py`, Monatsabschluss, nächtliches Nachsenden), beschreibt die
**heutige Ausstattung** der Anlage. Der Server rechnet nichts nach — jede Zahl hier geht so in den Benchmark ein, wie
eedc sie bildet. Schlüssel, Namen und Rundungen sind der Vertrag mit `eedc-community` (Kopf des Datensatzes,
`monatswerte` je Monat nach `backend/schemas.py::MonatswertInput`).

```
Region          = Land (AT/CH/IT) | Bundesland aus der PLZ (DE) | "XX"
kwp             = round(Anlagen-kWp, 1)
                  (Größenklasse und Kennung der Anlage; Ertrag je kWp teilt durch den Nenner je Monat, s. u.)
Jetzt-Menge     = Investitionen mit ist_aktiv_an(heute)                               (F-24, N-617)
speicher_kwh    = round(Σ Brutto-Kapazität der heute aktiven Speicher, 1)  | None bei 0  (F-24)
wallbox_kw      = max Ladeleistung der heute aktiven Wallboxen             | None bei 0  (N-617)
bkw_wp          = Σ je heute aktivem Balkonkraftwerk:
                    Σ kWp der heute aktiven Modul-Kinder × 1000, falls es Kinder hat     (E5, N-266)
                    sonst leistung_wp × anzahl (anzahl fehlt oder 0 ⇒ 1)
                  | None bei 0
neigung_grad    = int(Ø Neigung der Erzeuger)        Erzeuger = Selektor(Jetzt-Menge ∩ {pv-module, balkonkraftwerk})
ausrichtung     = genau ein Erzeuger, und der trägt „Ost-West"     ⇒ "ost-west"
                  sonst Azimute (Kompass, 180 = Süd) mit Spanne > 45°:
                      einer in 60–120° UND einer in 240–300°        ⇒ "ost-west", sonst "gemischt"
                  sonst Label von int(Ø Azimut)  (8 Sektoren à 45°)
                  ohne Erzeuger: 30° und "süd" (Defaults)
sonstiges       = die ersten 3 nicht leeren Bezeichnungen der Sonstiges-Geräte, mit „, " verbunden
hat_* / wp_art  = alle erfassten Geräte (ohne Zeitfilter); wp_art und kuehlung_art der ersten Wärmepumpe
installation_jahr = Jahr des Installationsdatums | None ohne Datum                       (N-833)
eedc_version / herkunft = APP_VERSION / "addon"|"standalone" (HA_INTEGRATION_AVAILABLE) (N-833)
soll_jahr_kwh   = round(Jahresertrag der aktiven PVGIS-Prognose, 1)  | None ohne aktive Prognose oder bei 0 (#387)
```

Die Monatswerte kommen aus den **Monats-Fakten** (ADR-002/P10, `_monatswert` je Fakt mit seinen Filtern — u. a. ohne
Zählerzeile bzw. erfasste Netzfelder und ohne PV kein Monatswert); `monate_vollstaendig` sagt dem Server, dass der Datensatz alle teilbaren
Monate trägt (N18-2).

**Leistung je Monat für «Ertrag je kWp» (N-877, Fachregel C-8, 17.12.2026):** jeder Monatswert trägt

```
spez_ertrag_nenner_kwp = round(anlagen_kwp(Investitionen, Monatsende, mit_bkw=True, referenzwert=Anlage.leistung_kwp), 3)
                         — nur über 0; sonst fehlt das Feld
```

dieselbe Leistung wie *Cockpit → Monat* (Kasten «Leistung (kWp) für den spezifischen Ertrag» oben: Module und
Balkonkraftwerke am Monatsende, Anlagenleistung nur, wenn diese Summe 0 ist). Der Server teilt den Ertrag des Monats
durch diesen Wert, ohne ihn durch `kwp`; Größenklassen, Σ Leistung, Speicher je kWp und die Kennung bleiben auf `kwp`
(`eedc-community/backend/core/spez_ertrag.py::nenner_kwp`). Grenzen: Anlagen auf alter Version und nie neu gesendete Monate
rechnen weiter mit `kwp`; ein falsch gepflegtes Anschaffungs- oder Stilllegungsdatum verschiebt die Leistung des Monats —
Quelle ist die Investition. Bis 4.4.2 teilte der Server durch `kwp`, die Anlagenleistung aus den Stammdaten (der
Daten-Checker nennt den Abstand zur Modulsumme, `anlagenleistung_passt_nicht_zu_modulen`).

Die Ausstattungs-Merkmale `hat_*` und `wp_art` laufen bewusst ohne Zeitfilter — sie öffnen auf
dem Server den Vergleich der historischen Monatswerte (N-617, Abgrenzung im Test `test_n617_community_stammdaten_heute.py`).

Code-Orte: `_stammdaten` (Region, Investitionen, `hat_*`, Sonstiges, Stichtag und Jetzt-Menge) ·
`_speicher_und_wallbox` · `_bkw_wp` · `_neigung_ausrichtung` · `_payload` (Schlüssel-Reihenfolge, Installationsjahr,
Wärmepumpen-Art) · `_monatswerte` (SOLL-Jahr, Monatswerte) · Senden mit Kennung: `services/community_senden.py` (Knopf,
Monatsabschluss, Nachsende-Lauf).

## 4. Prognosen (Aussichten)

> **Prognose-Kanon — „PV-Tagesprognose heute" ist EIN Wert.** Der „heute"-Wert (sowie Rest heute, morgen/übermorgen, Vor-/Nachmittag, Stundenprofil) wird über **einen** Service (`services/prognose_kanon.py`) gebildet und an alle Konsumenten geliefert: Live/Cockpit (`live_wetter`), die „eedc"-Spalte im Vergleich (`api/routes/prognosen`), die HA-/MQTT-Sensoren (`ha_export_prognose`) und den persistierten Tageswert (`TagesZusammenfassung.pv_prognose_kwh`). Rechenweg: **Multi-String-Fan-out** pro Orientierungsgruppe (`pv_orientation.orientierungs_gruppen` → je ein `get_solar_prognose`) → slot-weise Summe = rohes OpenMeteo-kWh-Profil → **eedc-Korrektur pro Energie-Slot** (`core/berechnungen/prognose_korrektur.korrigiere_tagesprofil`, Kaskade `korrekturprofil_lookup`) mit Invariante `Tageswert == Σ Export-Slots`. Der Wert **rollt** mit OpenMeteo, aber überall synchron. Mathematik in `core/berechnungen/` (ADR-001), Orchestrierung im Kanon-Service. Symmetrie-Test: `tests/test_prognose_kanon.py`.
>
> **Am Kanon hängen außerdem** (v4.0.1) der 14-Tage-Balken in Cockpit → Aussicht samt 14-Tage-Tabelle und den Kacheln
> „Morgen"/„Summe"/„Ø_Tag", die Zeilen Morgen/Übermorgen der Live-Solar-Aussicht und die Blöcke
> „Stunden-Prognose"/„Stundenwerte" — dieselbe Rechnung wie der Prognosen-Vergleich und der Sensor
> `eedc_prognose_day_plus_1_kwh`. *(Ausgenommen: die Spalte „OpenMeteo" im Prognosen-Vergleich — sie ist der Rohwert.)*
> Fehlt eine Korrektur, bleibt der Wetterdienst-Wert stehen und die Kopfzeile sagt es („Quelle: Open-Meteo (ohne Korrektur)").
>
> **Heute nachgeführt** (`KanonPrognose.heute_rollend_kwh`, Sensor `eedc_prognose_heute_rollend_kwh`) = **bereits erzeugt
> bis zur Messgrenze** + **f × Σ der Prognose-Slots nach der Messgrenze** (N-835, Entscheid Gernot 5.12.2026; Formel
> `core/berechnungen/prognose_nachfuehrung.heute_nachgefuehrt_kwh`, Grenze `messgrenze_slot`):
>
>     heute (nachgeführt) = IST bis ist_bisher_bis_slot + f × Σ Slots[ist_bisher_bis_slot + 1 …]
>
> Die Grenze, nicht die Uhr: Home Assistant schreibt die Langzeitstunde erst nach ihrem Ende, eedc übernimmt sie im
> Stundenlauf — die gemessene Summe reicht deshalb tagsüber eine bis zwei Stunden hinter die Uhr zurück. **Die Stunde(n)
> zwischen Messgrenze und Uhr tragen die nachgeführte Prognose, nicht einen Messwert.** Bis v4.3.6 stand hier «bereits
> erzeugt + Rest heute» (Rest ab der Uhr) — diese Stunden fielen heraus, und die Zahl lag tagsüber um ein bis zwei Stunden
> Erzeugung zu niedrig (gemessen an einer Produktiv-Kopie 24.11. 13:00: 27,1 statt 43,6 kWh). Ohne Messung (noch keine
> Stunde, `ist_bisher_bis_slot = None`) zählen alle Slots. Bereits erzeugt ist gemessen: Σ der PV-Stunden von heute über `kanal_stunden.stunden_der_tage` (an einem
> Kanal-Tag die Mischzeilen, wie «Verbleibend» in *Auswertungen → Prognose*) — es hängt an keiner Prognose und bleibt auch stehen, wenn der
> Wetterabruf ausfällt. **Ohne Messung kein Wert (Harte Regel Nr. 2 b, Etappe 1, Lauf 9):** hat der PV-Zähler heute noch
> keinen Stundenwert geliefert (keine Messgrenze, keine Zeile mit PV-Wert), ist `ist_bisher_kwh` leer statt 0,0 — die
> Abweichungs-Ampel hat dann keinen Wert (Export-Sensor «unbekannt»), «heute (nachgeführt)» zählt wie bisher alle Slots;
> eine gemessene 0 bleibt 0.
> **Was «bereits erzeugt» zählt (N-852, Entscheid Gernot 9.12.2026):** die Erzeugung der PV-Module und Balkonkraftwerke —
> **ohne sonstige Erzeuger** (Kategorie `erzeugung_sonstiges`: BHKW, Windrad … als «Sonstiges» mit Erzeugungszähler), denn
> die Prognose kennt nur PV-Module und Balkonkraftwerk. `pv_kw` der Stundenzeile trägt sie für die Bilanz mit («PV gesamt =
> alle Quellen»); die Nachführung liest deshalb über **eine** Stelle, `energie_profil/pv_ist_heute.pv_ist_heute` (Kanon und
> *Prognosen → Vergleich*): an einem **Kanal-Tag** je Stunde, in deren Bilanz-Komposition ein sonstiger Erzeuger einen Wert
> ≠ 0 trägt, die Summe der PV-Komponenten der Stunde (`kat_summe["pv"]`); an einem **Bestandstag**, an dem ein sonstiger
> Erzeuger geliefert hat, die Tagessumme der PV-Zähler (`summe_pv_bkw_kwh` der Tageskomponenten aus
> `komponenten_der_tage` — dieselbe Größe wie das Ist der Prognosegüte, `pv_ist_je_tag`); die Messgrenze bleibt die der
> Stundenzeilen (die Tageszeile entsteht im selben Lauf aus denselben Stunden). Ohne sonstigen Erzeuger, mit einem ohne
> Zähler oder ohne Erzeugung liest sie `stunden_der_tage` unverändert. `pv_kw`, die Bilanz und die Performance Ratio bleiben,
> wie sie sind. **Benannte Grenze:** an einem Bestandstag trägt die Stundenzeile den Anteil sonstiger Erzeuger je Stunde
> nicht — die **Stundenkurve** «Ist» in *Prognosen → Vergleich* zeigt dort PV und sonstige Erzeuger zusammen, die Summe
> nicht. Seit N-853 trägt die Stunde eines Kanal-Tags mit lieferndem sonstigem Erzeuger auch die **Spanne der PV-Zähler**
> (Lücken-Erkennung ohne die Zähler der sonstigen Erzeuger, Regel im Korrekturprofil unten): eine PV-Zählerlücke, die der
> Erzeuger überbrückte, zählt wie ohne ihn als gebündelte Stunde (`zeile_gebuendelt`, Slot leer, Energie im Tageswert). «heute» ist im Betrieb ein Kanal-Tag (gezählt an den Kopien vom 4. und 6.12.2026, HA und MQTT); ein Bestandstag
> entsteht, wenn eine Quelle der Bilanz den Tag nicht deckt. **Raster (N-784):** `prognose_adapter.ist_profil` legt jede Zeile auf ihren **Backward-Slot**
> (`slot_konvention.backward_slot_der_zeile`): eine Mischzeile (Beginn-Raster, Zeile h = [h, h+1)) auf Slot h + 1, ihre
> Stunde 23 auf Slot 0 des Folgetags (aus dem Profil, im Tageswert); eine Bestandszeile bleibt. Damit ist die IST-Grenze
> `ist_bisher_bis_slot` (N-544, der höchste Slot mit Messwert) an jedem Tag ein Backward-Index, und Stundenvergleich,
> Abweichungs-Ampel und Nachführung paaren IST und Prognose an derselben Stunde. Dieselbe Paarung nehmen die
> Verbrauchsprofil-Bauer (`verbrauch_prognose_service`, `live_verbrauchsprofil_service._profil_from_db`) und das
> Korrekturprofil (`lade_ist_wetter_stunden`).
>
> **Rest heute** (bleibt an der Uhr) = der **Modell-Rest** — Σ der korrigierten Slots nach der laufenden Stunde plus die laufende Stunde anteilig
> nach den verstrichenen Minuten (`prognose_kanon.rest_aus_slots`, #339, Backward-Slots; `KanonPrognose.rest_modell_kwh`) —
> **× Nachführ-Faktor** aus dem gemessenen Vormittag (Phase `prognose_kanon._nachfuehrung`, Formeln in
> `core/berechnungen/prognose_nachfuehrung.py`):
>
>     SOLL bisher = Σ Slots bis einschließlich ist_bisher_bis_slot   (soll_bisher_kwh, N-544 — dieselbe Summe wie die Ampel)
>     r = IST bisher ÷ SOLL bisher      w = SOLL bisher ÷ SOLL Tag (Σ Slots)
>     f = clip(1 + (r − 1)·√w, 0,4, 1,6)
>
> `f = 1,0` ohne IST-Messung, bei SOLL bisher < 1 kWh oder w < 10 % (Annahmen: Morgen-Rauschen; ebenso die Klemme 0,4…1,6).
> Herkunft: Backtest Winterborn 1.9.–8.11.2026 (69 Tage) — MAE des Tagesendwerts im Okt/Nov um 10–14 Uhr
> 28,6/24,7/19,7/14,6/10,6 % ⇒ 24,4/19,6/17,5/12,6/9,4 %, Nebeltage halbiert, September ≤ 1,5 Punkte schlechter um 10 Uhr.
> `KanonPrognose.nachfuehr_faktor` (gerundet 3 Stellen; `None` ohne Profil), `soll_bisher_kwh`; Live `pv_prognose_nachfuehr_faktor`,
> `pv_prognose_nachfuehr_prozent` (`round((f − 1)·100)`, nur ab ±5 %, Satz der Solar-Aussicht), `pv_prognose_rest_modell_kwh`,
> `pv_prognose_soll_bisher_kwh` — mit Solcast/SFML als gewählter Quelle folgt der Live-Rest dieser Quelle und die Felder sind
> `None`; HA-Attribute `nachfuehr_faktor` (beide Sensoren) und `rest_modell_kwh` («Rest heute»). **Folgen** dem nachgeführten
> Rest: «Rest heute», «heute (nachgeführt)», die Live-Kopfzahl, der Stand «Mittag» der Prognosegüte und «Speicher voll
> um» samt `eedc_speicher_voll_um_ts` und End-SoC — die Simulation des HA-Exports bekommt die Slots ab `sim_start` × `f`
> (`prognose_nachfuehrung.slots_nachgefuehrt`, Entscheid Master H-N2; die Tagesprognose-Route `energie_profil/prognose.py`
> simuliert weiter mit dem Modellprofil). **Bleiben Modell:** «PV-Prognose heute» samt Stundenprofil, Vormittag/Nachmittag, Day-Ahead- und Abendstand, der Abregelungs-Rest
> (`eedc_abregelung_heute_kwh.rest_heute_kwh` — die Kappung `max(0, P − Grenze)` skaliert nicht linear mit einem Faktor), die
> Abweichungs-Ampel (sie ist der Eingang, keine Ausgabe der Nachführung). Ohne Stundenprofil des Tages gibt es keinen Rest und keinen nachgeführten Wert
> (`None`, auch bei teilweise ausgefallenem Fan-out). Der Tageswert `…_heute_kwh` folgt OpenMeteo, der nachgeführte dem
> IST. Seit N-835 gilt *bereits erzeugt + Rest = nachgeführt* (#401) nur, wenn die Messgrenze die Uhr erreicht hat;
> dazwischen liegt die nachgeführte Prognose der noch nicht gemessenen Stunden. Dieselbe Grenze gilt für «heute
> (nachgeführt)» der Live-Sicht mit Solcast/SFML als gewählter Quelle (`live_wetter_antwort._rest_der_quelle`, ohne Faktor)
> und für «Verbleibend» in *Auswertungen → Prognose* (`routes/prognosen._tagesprojektion`: IST bis zur Grenze + Slots der
> Quelle danach, ohne Faktor).
>
> **Veröffentlicht nach dem Stundenlauf (Entscheid Gernot 9./10.12.2026).** Der Publish-Takt läuft um H:00:05, der
> Stundenlauf schreibt die abgelaufene Stunde um H:05 — die HA-Sensoren aus gemessenen Stunden (der Kasten hier: «heute
> (nachgeführt)», «Rest heute» mit `nachfuehr_faktor`, «Speicher voll um» und End-SoC; dazu die Prognose-Abweichung samt
> «auffällig», «Überschuss heute/jetzt/verfügbar», Grundlast — sie liest nur die Stunden 0–4 des Monats, bewegt sich also nur
> nach einer Nachtstunde — und das Stundenmittel der Netzbezugs-Spitze) standen bis zum
> nächsten Takt eine Stunde hinter der Messung (Lab-Kopie 4.12.2026, Anlage 4, 11 Uhr: nachgeführt 18,7 statt 6,0 kWh,
> Faktor 1,0 statt 0,444; Prognose-Abweichung `bis_stunde` 10:00 statt 11:00). Seit 10.12.2026 stößt
> `services/scheduler.py::sensor_snapshot_job` nach dem Commit seiner Sitzung (nach `offene_anstossen`) den vorhandenen Job
> `mqtt_auto_publish_job(protokoll_bei_erfolg=False)` als eigene Aufgabe an (`zweiter_publish_anstossen`, Referenz
> `_ZWEITER_PUBLISH`, nicht abgewartet — antwortet der Broker nicht, kostet jede Nachricht bis zu 10 s), wenn
>
>     zweiter_publish_faellig(takt = max(5, MQTT_PUBLISH_INTERVAL), H):
>       takt ≤ 5 ⇒ nein · 60 mod takt = 0 ⇒ ja · takt mod 60 = 0 und 1440 mod takt = 0 ⇒ H mod (takt ÷ 60) = 0 · sonst nein
>
> — deckungsgleich mit `publish_takt_trigger`: ein zweiter Publish nur in einer Stunde, in der der Takt-Publish zur vollen
> Stunde lief (Veröffentlichungen je Tag: Takt 5 288 · 10 144 + 24 · 15 96 + 24 · 30 48 + 24 · 60 24 + 24 · 90 16 ·
> 120 12 + 12 · 180 8 + 8 · 720 2 + 2 · 1440 1 + 1). **Riegel** `_PUBLISH_LAEUFT`: höchstens ein Lauf des Jobs zur Zeit
> (Takt-Lauf und zweiter Lauf); läuft einer, kehrt der neue sofort zurück. Der zweite Lauf schreibt die Zeile «MQTT
> Auto-Publish» ins Aktivitäts-Protokoll nur bei `failed_total > 0`. `sensor_snapshot_startup_recovery` stößt keinen
> Publish an. Keine Rechenregel ändert sich; Preis-, Fenster-, Abregelungs- und Tagesprognose-Sensoren tragen denselben
> Wert wie um H:00:05. **Benannte Grenzen:** der Ladestand, mit dem die Speicher-Vorschau beginnt, kommt aus dem
> 15-Minuten-Lauf `energie_profil_heute` (der zweite Publish bringt den neuen Faktor, nicht den neuen Ladestand) · an
> einem Tag der älteren Tagesart (kein Kanal-Tag) schreibt erst der 15-Minuten-Lauf die Stunde (`aggregate_today_all`),
> der Stundenlauf bewegt die Sensoren dort nicht · läuft beim Anstoß noch der Takt- oder Start-Lauf, entfällt der zweite
> Publish dieser Stunde; der Publish-Knopf der Oberfläche liegt außerhalb des Riegels · freier Takt (etwa 90 Minuten):
> kein zweiter Publish · die laufende Stunde bleibt Prognose. Tests: `test_mqtt_export_toggle_b7_5b.py` (Takt × Stunde,
> Protokoll, Riegel), `test_n656_snapshot_rollback_je_anlage.py` (Anstoß nach dem Commit, nicht abgewartet).
>
> **Fällt der Kanon aus** (kein OpenMeteo-Ergebnis, keine kWp, Zieltag jenseits des Abruf-Horizonts),
> springt ein Ersatz-Weg ein — er **fächert ebenfalls je Orientierungsgruppe auf** (ADR-002/P1: kein
> Anlagen-Kennwert aus EINER Investition). Liefert eine Gruppe nichts, trägt die **Antwort** den
> Hinweis auf die Teilsumme — nicht das Log (ADR-002/P4). Dasselbe gilt, wenn gar keine Prognose
> vorliegt: 24 Nullen werden als „keine Prognose" ausgewiesen, nicht als Prognose „0 kWh".
>
> **Genauigkeits-Endwert (§6).** Der Stand «Abend» der Prognosegüte vergleicht für OpenMeteo IST gegen `TagesZusammenfassung.pv_prognose_final_kwh` (Fallback `pv_prognose_kwh`): dieser rollt mit, bis OpenMeteo für den Tag nach Sonnenuntergang konvergiert ist (`core/berechnungen/prognose_final.soll_final_einfrieren`), und wird dann via `pv_prognose_final_at` eingefroren. Der Anzeige-Wert bleibt rollend (Drei-Größen-Modell: Anzeige rollend · Lern-Snapshot gefroren · Tracking-Endwert konvergenz-gefroren). Seit N-782 ist das der OpenMeteo-Wert des Zeitpunkts „Abend"; daneben friert `pv_prognose_eedc_final_kwh` (Σ der korrigierten Kanon-Reihe) mit derselben Regel ein — Abschnitt «Stände der Tageszeile» unten.

### 4.1 Kurzfrist-Prognose (7-16 Tage)

**Endpoint:** `GET /api/aussichten/kurzfristig/{anlage_id}`
**Datenquelle:** Open-Meteo (konfigurierbar, siehe Wettermodell-Kaskade)

```
PV_Ertrag_Tag = Globalstrahlung_kWh_m2 * Anlagenleistung_kWp * (1 - System_Losses)

Wenn Temperatur_max > 25°C:
    Temp_Verlust = (Temperatur_max - 25) * 0.004
    PV_Ertrag_Tag *= (1 - Temp_Verlust)
```

| Parameter | Quelle | Default |
|-----------|--------|---------|
| `System_Losses` | `PVGISPrognose.system_losses / 100` der aktiven Prognose (`pv_orientation.resolve_system_losses`) | 0.14 (14%) |
| `Anlagenleistung_kWp` | Σ(PV-Module) + Σ(BKW), gelesen über den SoT-Dispatcher `get_erzeuger_kwp` (ADR-002/P3). Reihenfolge: Feld **Leistung (kWp)** der Investition → ersatzweise die Detail-Felder `kwp` bzw. `leistung_kwp` (nur Bestands-/Importdaten) → beim Balkonkraftwerk zusätzlich `leistung_wp` × `anzahl` (Anzahl fehlt ⇒ **1**, nicht die Formular-Vorbelegung 2). Dieselbe Kette gilt an **allen** Lesestellen der Nennleistung — Prognose, Cockpit, PV-Strings, ROI, CO₂, Live und PDF (v4.0.2). | `Anlage.leistung_kwp` |
| `Globalstrahlung_kWh_m2` | Tagessumme der **horizontalen** Globalstrahlung (`shortwave_radiation_sum`) aus `fetch_open_meteo_forecast`, Wettermodell der Anlage | – |
| `Temperatur_max` | Tageshöchstwert derselben Vorhersage (Lufttemperatur, kein Modul-Aufheizungsmodell) | – |

Code: `services/prognose_service.py::berechne_pv_ertrag_tag` (Probe `test_prognose_ertrag_tag.py`). Dieselbe Formel trägt die
OpenMeteo-Tageswerte des Prognosen-Vergleichs ab Tag 4 (`prognosen.py::_openmeteo_tageswerte`, N-317; Tag 0–3 aus dem Kanon).
Die **eedc-Prognose** rechnet nicht hier, sondern im Kanon (Kasten oben): je Orientierungsgruppe mit der **GTI** (Global
Tilted Irradiance aus Open-Meteo Solar, modul-projiziert mit Neigung und Azimut; parallele Abrufe, kWp-gewichtet kombiniert)
und korrigiert je Stunden-Slot (Lernfaktor als gröbste Stufe, §4.1c).

> **GTI-Spalte der 14-Tage-Tabelle ist ein kWp-gewichtetes Mittel** („GTI Modulfläche"): die
> Einstrahlung auf die Modulflächen *dieser* Anlage, konsistent zur Ertragssumme derselben Zeile
> (`Ertrag ≈ GTI × kWp × (1 − Verluste)` ist linear in kWp). *(Die Performance Ratio nimmt die Tages-GTI
> aus der Aggregation, ebenfalls kWp-gewichtet.)*

> **GTI statt GHI (v3.20.0):** Kanon-Prognose und Performance Ratio rechnen mit der modul-projizierten GTI. Bei steilen
> Modulen und tiefstehender Wintersonne ist sie 2–3× höher als die horizontale GHI (`shortwave_radiation`) — ein GHI-basierter
> „theoretischer Ertrag" läge im Winter systematisch zu niedrig (PR-Werte > 1). Die Tagesformel oben rechnet weiter mit der GHI.

> **Ersatzweg ohne Stundenwerte — Annahme GTI ≈ GHI × 1,1.** Ergibt die stündliche GTI-Rechnung eines Prognose-Tags keinen
> Ertrag, schätzt `solar_forecast_service._prognose_tag` ihn aus der Tagessumme der Globalstrahlung: `GTI = GHI × 1,1`
> («~10 % mehr durch optimale Neigung», Konstante `GTI_AUS_GHI_FAKTOR`), dann `Ertrag = GTI × kWp × (1 − Verluste)`.
> Eine Annahme, keine Messung — sie kennt weder Neigung noch Ausrichtung der Anlage (Grenze: bei steilen Modulen im Winter
> liegt die echte GTI deutlich höher, s. o.).

> **Multi-String / PV-Parameter-Quelle (v3.20.2/v3.20.3):** kWp, Neigung und Azimut werden über den Helper `services/pv_orientation.py` gelesen, der in dieser Reihenfolge prüft: Top-Level-Spalte der Investition → `parameter.{neigung,ausrichtung}_grad` (Zahl) → `parameter.{neigung,ausrichtung}` (Zahl oder String mit Mapping `{"süd": 0, "ost": -90, "west": 90, ...}`) → Default. Damit liefern alle drei Prognose-Pfade (Energieprofil-Tagesprognose, Aussichten-Kurzfrist, Prefetch-Cache) identische Eingabe-Parameter an Open-Meteo.

#### Wettermodell-Kaskade

Das verwendete Wettermodell ist pro Anlage konfigurierbar (`Anlage.wetter_modell`). Die wählbaren Werte, ihre Reichweite in
Tagen und ihre Anzeigenamen stehen in `services/wetter/models.py` (`WETTER_MODELLE`, `MODELL_ANZEIGE`). `auto` ist für die
Prognose Open-Meteo `best_match`; für die Wetterwerte des Monats heißt `auto` Bright Sky (DWD), wenn das **gepflegte Land** es
erlaubt (#386, `wetter/orchestrator.py::nutze_brightsky`), sonst Open-Meteo.

Bei einem spezifischen Modell versucht eedc zuerst dieses Modell. Schlägt der Abruf fehl oder liefert es keine Daten für den Standort, fällt es auf `best_match` zurück (Kaskade). Das Modell, das einen Tag geliefert hat, steht je Tag in `datenquelle` (`solar_forecast_service.DayForecast`); die Kopfzeile nennt es mit seinem Anzeigenamen.

**Geltungsbereich (seit v4.0.2, A30):** Die Modellwahl wirkt auf **alle** Prognose-Pfade, weil der Prognose-Kanon (`services/prognose_kanon.py`) `Anlage.wetter_modell` an `get_solar_prognose` durchreicht — also auch auf die eedc-korrigierte Tagesprognose, die Stundenprofile, die Live-/Persistenz-Werte und den HA-/MQTT-Export (`services/ha_export_prognose.py`).

**Am Rand der Modell-Reichweite entscheidet die Abdeckung, nicht die Existenz (seit v4.0.19, F-36).**
Jedes Modell hat eine Reichweite (`WETTER_MODELLE`), und am **letzten Tag innerhalb** dieser Reichweite liefert Open-Meteo
häufig nur noch die Stunden bis zum Ende des Modelllaufs — der Rest des Tages, oft der ganze Ertragszeitraum, trägt `null`.
Die Kaskade holt für solche Fälle zusätzlich `best_match`:

```
Primary gewinnt einen Tag, wenn er ihn mindestens so weit ABDECKT wie best_match — nicht schon, wenn der Tag VORKOMMT
```

Gezählt werden Stunden mit einem GTI-**Wert**, nicht mit Ertrag — nachts ist GTI `0.0` und damit
vorhanden; ein vollständiger Tag hat 24. **Bei Gleichstand behält das gewählte Modell den
Vorrang**, sonst nähme der Fix stillschweigend die Modellwahl weg. Deckt auch `best_match` den
Tag nur teilweise ab, bleibt er teilweise — die fehlenden Felder bleiben leer, statt zu 0 zu
werden (ADR-002/**P4**). SoT: `solar_forecast_service._gti_abdeckung_je_tag` und
`_merge_nach_abdeckung`; der Ein-Abruf-Zweig (`tage ≤ Reichweite`) holt `best_match` in diesem
Fall nach, sonst wäre die Regel dort blind.

> ⚠ Die Snapshot-Begrenzung auf den Modellhorizont (`wetter/cache.snapshot_days`, Auflage E15-a) nimmt der Kaskade nur
> die **ganz leeren** Tage jenseits der Reichweite (sie spart Abrufe und hält den Cache-Kanon); den **angeschnittenen** Tag
> am Rand löst allein die Abdeckungsregel oben.

**„Keine Daten" schließt die leere Antwort ein.** Open-Meteo kann für ein Modell mit HTTP 200 antworten und trotzdem für jede Stunde `null` liefern; `_hat_nutzbares_gti` behandelt das wie einen Fehlschlag, damit die `best_match`-Kaskade greift statt einen 0-kWh-Tag zu bauen. Drei der acht wählbaren Werte bedient Open-Meteo nicht mehr (gemessen: `ecmwf_ifs04` antwortet mit HTTP 200 ohne einen Stundenwert, `ecmwf_seamless` und `meteoswiss_seamless` mit HTTP-Fehler) — sie rechnen faktisch mit `best_match`; die Auswahlliste führt sie weiter.

### 4.1b Solar Forecast ML (SFML)

**Endpoint:** `GET /api/aussichten/prognosen/{anlage_id}` (Prognosen-Vergleich) und `GET /api/live/{anlage_id}/wetter` (Live-Cockpit).
**Quelle:** die Home-Assistant-Integration *Solar Forecast ML* (`solar_forecast_ml`) — mit verbundenem Home Assistant (Add-on oder
langlebiger Zugriffstoken), als Prognosequelle der Anlage gewählt (`services/prognose_router.py`: „SFML pur, ohne Korrektur"; ohne erreichbare HA-Instanz Rückfall auf eedc
mit Hinweis).

SFML ist eine optionale KI-basierte Prognose-Ergänzung. Sie liefert eine zweite Tages-Prognoselinie neben der eedc-Eigenprognose und den IST-Werten — im **Prognosen-Vergleich** und im **Live-Cockpit** als gewählte Quelle, nicht in der 7–14-Tage-Aussicht. Unabhängig von der Wahl schreibt die Mitschrift (§4.1d) die SFML-Stände jeder Stunde mit; aus ihnen zählt SFML in der Prognosegüte wie jede Quelle (§4.1f, Regel F-21).

Ist SFML als Quelle gewählt, kommen **alle** Prognosezahlen des Live-Blocks aus SFML (#401): Tageswert, verbleibender Ertrag, nachgeführter Tageswert und der VM/NM-Split. Wo SFML einen Tag nicht abdeckt, steht „eedc" dabei. Ohne SFML-Stundenprofil gibt es **keinen** verbleibenden Ertrag — er würde sonst aus der Kurvenform einer anderen Quelle entstehen.

#### Datenfluss

```
1. Erkennung der SFML-Sensoren über die Integration (services/prognose_discovery.py, Rolle aus der unique_id —
   Kaskade in ha_integration_aufloeser.py, #401)
2. Tageswerte und Stundenprofil aus den Sensoren lesen — das Profil von heute über eine Folge
   (prognose_adapter.sfml_profil_heute, dieselbe für Live-Sicht, Prognosen-Vergleich und Mitschrift §4.1d):
   Attribut forecast der Rolle stundenprofil für heute; trägt es dort keinen Wert (fehlt, leer, nur Nullen),
   Attribut hours der Rolle heute_kwh. Morgen und übermorgen nur aus forecast.
3. je Tag persistieren (Schreibstelle api/routes/live_wetter.py, derselbe Lauf wie der Day-Ahead-Schnappschuss §6b):
   TagesZusammenfassung.sfml_prognose_kwh und .sfml_prognose_stundenprofil (24 Backward-Slots, erster Wert bleibt)
```

#### Response-Felder (pro Tag)

```
PrognosenVergleichResponse — gefüllt nur, wenn SFML die gewählte Quelle ist:
  sfml_verfuegbar                                       ohne ihn keine SFML-Spalte
  sfml_heute_kwh · sfml_morgen_kwh · sfml_uebermorgen_kwh
  sfml_stundenprofil                                    24 StundenProfilEintrag (Backward-Slots)
  sfml_tageshaelften                                    Vormittag/Nachmittag je Tag
```

#### Abweichungsberechnung (Prognose-Vergleich)

SFML wird wie jede Quelle eingewertet: im Stundenvergleich und im 7-Tage-Vergleich trägt die SFML-Spalte ihre **Δ**-Spalte
nach derselben Regel wie die übrigen Quellen (Absatz *Abweichung und Σ-Zeile* unten); die zurückliegenden Tage des
7-Tage-Vergleichs kommen aus der Güte-Route im Stand «Vortag» (`GET /api/aussichten/prognosen/{anlage_id}/guete?tage=7&stand=vortag`,
§4.1i), bei SFML also aus der Mitschrift. In der Prognosegüte zählt SFML mit denselben Formeln wie jede Quelle (§4.1f).

### 4.1c Prognose-Vergleich (Auswertungen → Prognose)

Anzeige: [Auswertungen → Prognose (Genauigkeit gegen IST)](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist) — fachlich beschrieben im [Handbuch Prognosen](HANDBUCH_PROGNOSEN.md).

**Endpoint:** `GET /api/aussichten/prognosen/{anlage_id}`
**Service:** `api/routes/prognosen.py`, `services/solcast_service.py`

Der Block «Tages-/Stundenprofil» vergleicht diese Quellen pro Tag/Stunde (dazu SFML, wenn es die gewählte Quelle ist, §4.1b; NoxCast ohne eigene Spalte, §4.1e):

| Quelle | Bedeutung |
|---|---|
| **OpenMeteo (OM)** | Wetterbasierte Roh-Prognose aus GTI × kWp × (1 − System_Losses) je Orientierungsgruppe: Tageswert, Stundenkurve „OpenMeteo (roh)" und Summenzeile sind deckungsgleich (v4.0.1). Ab Tag 4 trägt die Tageszeile die Tagesformel aus §4.1 (GHI, N-317). |
| **eedc (kalibriert)** | die anlagenspezifisch korrigierte Prognose — korrigiert wird **pro Stunden-Slot auf der Energie**, nicht mit einem Tagesfaktor. |
| **Solcast** | Optionale dritte Quelle, entweder Solcast-API (Free/Paid Key) oder HA-Sensor (BJReplay-Integration). Über Home Assistant nur, wo die Regel F-21 (§4.1f) Solcast an dieser Anlage zählt — sonst ruft die Route Solcast nicht ab, alle `solcast_*`-Felder bleiben leer (auch Status und Hinweis), und `quellen_nicht_gezaehlt` nennt den Grund (`prognosen.py`, N-869). 30-Min-Buckets werden per `ceil(bucket_ende)` dem Backward-Slot zugeordnet — die API liefert `period_end` (`backward_slot_aus_period_end`), die HA-Integration `period_start` (`backward_slot_aus_period_start`: volle Stunde des Beginns + 1 h; für 30-Min-Buckets derselbe Slot). Der HA-Pfad im Einzelnen: Absatz „Solcast über die HA-Integration" unten. |
| **IST** | Tatsächlich gemessener Tageswert aus den Stunden-Snapshots (siehe §6b) |

**Solcast über die HA-Integration** (`solcast_service.py::_fetch_solcast_ha_auto`, Cache 5 min): die sieben
Tages-Sensoren (heute … Tag 7, gefunden über `ha_integration_aufloeser.py`) werden in einem Abruf gelesen; je Sensor:

```
Tageswert_d      = State des Sensors, 1 Nachkommastelle (unknown/unavailable/leer/keine Zahl ⇒ der Tag fehlt)
p10_d / p90_d    = Attribut estimate10 / estimate90, 1 Nachkommastelle; fehlt oder leer ⇒ 0
Slot_d[s]        = Σ pv_estimate × 0,5 über die 30-Min-Buckets aus detailedForecast (Leistung in kW → Energie in kWh),
                   s = backward_slot_aus_period_start(period_start); ein Bucket zählt nur, wenn sein Slot auf den Tag
                   SEINES Sensors fällt (#357) — 23:00/23:30 gehören zu Slot 0 des Folgetags und fallen dort weg
                   (p10/p90 ebenso aus pv_estimate10/pv_estimate90; fehlt ein Wert ⇒ 0); Slots auf 2 Stellen
Stundenprofil_d  nur, wenn ein Slot ≠ 0; Heute-Sicht hourly_kw = Profil von heute, sonst 24 × 0
Morgen           = der Tag mit Datum heute + 1 (wie der direkte API-Pfad); ist der Morgen-Sensor nicht lesbar ⇒ 0 (N-776)
```

Der Auflöser `ha_integration_aufloeser.py::loese_integration_auf` rechnet nicht: er ordnet die Entitäten der
Integration je Rolle in drei Stufen zu (unique_id → Anzeigename → Entity-ID-Muster, der erste Treffer bleibt; RF-78:
`_stufe_unique_id`, `_stufe_name`, `_stufe_muster`). Ohne Heute-Sensor (nicht gefunden oder nicht lesbar) liefert der
Pfad keine Prognose. `period_start` ohne Zeitzone
gilt als Europe/Berlin. Code-Orte (RF-77): Phasen `_lese_states`, `_tageswerte_aus_states`, `_stundenprofil_aus_detail`,
`_heute_morgen`.

**Solcast über die API mit eigenem Schlüssel** (`solcast_service.py::_fetch_solcast_api`; benannte Grenze N-863,
Entscheid Gernot 10.12.2026 «Grenze benennen, Doku berichtigen»): eedc ruft je Dachfläche (`resource_id`) nur
`/rooftop_sites/<id>/forecasts` ab — laut Solcast-Dokumentation die Vorhersage «from the present time» — und summiert je
Tag die gelieferten Perioden; `estimated_actuals` ruft es nicht ab. **Der Tageswert für heute ist nach Sonnenaufgang
deshalb der Rest des Tages ab dem Abruf**, nicht der ganze Tag: `solcast_prognose_kwh` (überschreibend) und
`solcast_mittag_kwh` (first-write) tragen diesen Rest, ebenso Solcast heute, verbleibend und die Tageshälften der
Prognose-Route (`solcast_heute_kwh`, `verbleibend_solcast_kwh`); die Güte «Mittag» und «Abend» für Solcast ist dort nicht
belastbar. Der Stand «Vortag» (`solcast_prognose_stundenprofil`, first-write des ersten Laufs nach Mitternacht) und die Tage ab
morgen sind ganz. Gemessen mit einer nach der Dokumentation gestellten Antwort (Produktiv-Kopie 6.12.2026, Uhr 13:00):
`daily_kwh` 2,2 statt 8,0 kWh, `solcast_prognose_kwh` 28,1 → 2,2, `solcast_mittag_kwh` 2,2, das Day-Ahead-Profil bleibt;
eine echte Antwort von Solcast ist nicht gesehen. **Kontingent:** der Zwischenspeicher hält den Abruf im freien Zugang
2 h (`CACHE_TTL_FREE`), der Prefetch läuft alle 45 min — gemessen 11 Abrufe je Tag und Dachfläche, mit dauernd offener
Live-Sicht 12, bei erlaubten 10 je UTC-Tag. **Zwischenspeicher:** der Solcast-Eintrag überlebt keinen Neustart — er
landet nicht in `api_cache` (L2; `SolcastForecast` ist eine dataclass, die JSON-Spalte nimmt sie nicht,
`wetter/cache.py::_persist_to_l2` meldet den Fehler nur im Debug-Log; gemessen 0 Zeilen). Über die HA-Integration gilt
nichts davon.

#### Abweichung und Σ-Zeile im Stundenvergleich (ab v4.0.6)

Die Tabelle „Stundenvergleich heute" annotiert jeden Prognosewert mit seiner Abweichung zum IST **derselben** Stunde. Zwei Regeln, beide client-seitig in `components/prognose/PrognoseVergleichTeile.tsx` (`DevBadge` bzw. `stundenSummeVon`), gepinnt in `PrognoseVergleichTeile.stundenvergleich.test.tsx`:

```
Δ_Stunde   = Prognose_kWh − IST_kWh            (angezeigt: |Δ|, Richtung als ▲/▼, „±" wenn |Δ| < 0,05)
Δ_relativ  = |Δ| / IST × 100                   (nur für die Farbskala bzw. die Σ-Zeile; IST > 0,05 vorausgesetzt)
```

- **Liegt ein IST vor, wird immer annotiert** — auch bei Δ = 0. Eine fehlende Annotation bedeutet damit eindeutig „keine Messung", nicht „kleine Abweichung".
- **Die Σ-Zeile summiert über ein gemeinsames Fenster.** Obergrenze ist die letzte Stunde mit IST, höchstens `aktuelle_stunde` (Slot `aktuelle_stunde + 1` läuft noch, s. Backward-Konvention). Stunden **ohne** IST bleiben in allen vier Spalten außen vor — die vier Summen meinen damit paarweise dieselben Stunden.
- **Ohne jedes IST** (Zukunftstag) zeigt die Σ-Zeile die volle Prognosesumme und **kein** Δ — ADR-002/P4: kein 0-%-Ergebnis auf einer nicht vorhandenen Referenz. Sind alle 24 Stunden gemessen, entfällt die `bis HH:00`-Kennzeichnung.

Nicht zu verwechseln mit der **Tagesprognose** derselben Spalte (`openmeteo_heute_kwh` etc.) in der Kennzahl-Matrix — die bleibt der ganze Tag, ebenso `verbleibend_*` (= IST bis zur Messgrenze + Σ Prognose-Slots danach, N-835).

#### Lernfaktor (saisonale MOS-Kaskade, ab v3.16.15)

Die eedc-Prognose ist die korrigierte OpenMeteo-Prognose; der Skalar-Lernfaktor unten ist die
**gröbste Stufe** der Korrektur-Kaskade (feiner: Sonnenstand × Wetter je Stunden-Slot, siehe
[Prognosen §5.3](HANDBUCH_PROGNOSEN.md#53-das-korrekturprofil-sonnenstand--wetter)). Der Lernfaktor wird aus historischen `(Prognose, IST)`-Tag-Paaren berechnet — nur Tage mit gültiger OpenMeteo-Prognose **UND** IST-Ertrag > 0.5 kWh fließen ein (Schlechtwetter-Tage mit ~0 kWh würden den Faktor sonst verzerren).

```
faktor = Σ(IST_kWh) / Σ(EEDC_Roh_Prognose_kWh)
```

> ⚠ **Der Skalar-Lernfaktor hier ist der LEGACY-Faktor** (`services/lernfaktor.py::_get_lernfaktor_detail`) und liest `pv_prognose_kwh`, also die **ungekappte** Rohprognose. Die Skalar-Stufe des **Korrekturprofils** (Stufe 4 der Kaskade) rechnet seit N-547 gegen `lern_soll_kwh`, also gegen die **gekappte** Summe.
>
> ⭐ **Es gibt ihn deshalb ZWEIMAL — einmal je Bezugsgröße (N-551).** Ein auf der rohen Prognose gelernter Faktor rechnete auf einer an der Wechselrichter-Grenze **gekappten** Reihe die Abregelung ein zweites Mal heraus; ein bloßer Nenner-Tausch wäre falsch, denn **vier** Leser wenden denselben Faktor auf die **rohe** Basis an (Prognosen-Vergleich, Energieprofil-Tages-SOLL, Tagesprognose, Kanon-Schätzpfad; das Genauigkeits-Tracking bis N-782 als fünfter). Darum: `faktor` = Σ IST / Σ `pv_prognose_kwh`; daneben `faktor_gekappt` = Σ IST / Σ `lern_soll_kwh` über die Tage **derselben** Kaskadenstufe, die das Feld tragen (Gate ≥ 7 Tage, sonst kein zweiter Faktor). Den gekappten nimmt **nur** der Kanon-Fallback, die Stelle, die auf gekappte Slots trifft. Ohne Kappung sind beide Zahlen gleich.

eedc nutzt eine **saisonale Kaskade** mit den jeweils vorhandenen Daten:

| Stufe | Bedingung | Bezugszeitraum |
|---|---|---|
| **Monatsfaktor** | ≥ 15 gültige Tage im selben Kalendermonat | Tage des Kalendermonats über alle Jahre |
| **Quartalsfaktor** | ≥ 15 gültige Tage im selben Quartal | Tage des Quartals über alle Jahre |
| **30-Tage-Fenster** | ≥ 7 gültige Tage | Letzte 30 Kalendertage |
| **Inaktiv** | < 7 Tage | Lernfaktor = 1.0, eedc-Spalte gedämpft mit `—` und Tooltip-Verweis |

Die aktive Stufe wird im Status-Banner und im KPI-Card-Header angezeigt.

**Status-Hinweis zum Lernfaktor** (Block «Tages-/Stundenprofil», `PvgStatusHinweise`): erscheint, wenn die eedc-Prognose der Route fehlt — der Kanon liefert keinen Wert (keine Koordinaten, keine PV, Open-Meteo-Abruf ausgefallen) **und** der Ersatzweg über den Lernfaktor ist inaktiv (`prognosen.py:697–747`, gelesen vom Sach-Lesedurchgang C5). Er nennt seine Grundmenge — wie viele der nötigen 7 Tage aus den letzten 30 vorliegen — aus dem Feld `lernfaktor_lerntage` der Route `/guete`; gezählt werden nur Tage mit Prognose und IST über 0,5 kWh, also dieselbe Filterregel wie der Faktor selbst. «noch Y Tage» rechnet der Client (`mindest_tage − tage`).

**Persistierung:** Lernfaktor pro Quelle separat gecacht. Backfill-Kandidat-Felder (`pv_prognose_kwh`, Solcast-Tageswerte) schreibt der **Prefetch-Job** alle 45 Min in `TagesZusammenfassung` (v3.16.14) — unabhängig vom Seitenbesuch, sonst entstünde ohne Besuch kein Lernfaktor.

#### Das Korrekturprofil: vier Stufen aus den Stundenpaaren (`korrekturprofil_aggregator.py`)

Der nächtliche Aggregator (`aggregiere_korrekturprofil_anlage`, Aufrufer Scheduler und `POST …/korrekturprofil`)
lernt je Anlage vier Profile; der Lookup nimmt die feinste Stufe, die ihr Gate erreicht. SOLL ist das **Lern-SOLL**
(gekappt, unkorrigiert, N-547, siehe §6b), IST die Stundenzeile bzw. an einem Kanal-Tag die Mischzeile (S5-R1) — **PV-Module
und Balkonkraftwerke ohne sonstige Erzeuger** (N-853, Entscheid Gernot 9.12.2026; dieselbe Stelle wie die Nachführung,
`energie_profil/pv_ist_heute.pv_stunden_der_tage`, gelesen von `lade_ist_wetter_stunden` — Lernstunden und Stratifizierung — und
`_lade_tagesist_skalar`). Die Regel greift nur an Tagen, an denen ein sonstiger Erzeuger **mit Zähler** (Kategorie
`erzeugung_sonstiges`, BHKW, Windrad …) geliefert hat (sein `komponenten_kwh`-Schlüssel des Tages ≠ 0, `komponenten_der_tage`):

```
Kanal-Tag   IST(Stunde)   = Σ PV-Komponenten der Stunde (kat_summe["pv"], gerundet 0,001), wo der sonstige Erzeuger ≠ 0 trägt
            PV-Spanne     = die der PV-Zähler (services/kanal/pv_stunden.py) — Marke eines Erfassungs-Stillstands aus den
                            Fenstern OHNE die Zähler der sonstigen Erzeuger (stillstand.fenster_im_bereich(ohne_kategorien=…));
                            ein Erzeuger, der durch eine Lücke der übrigen Zähler weiter liefert, verdeckt sie sonst
                            (gemessen: Produktiv-Kopie 4.10.2026 19 Uhr, 29,327 kWh aus fünf Stunden als eine Stunde gelernt)
Bestandstag keine PV-Stundenmenge ⇒ der Tag fällt aus den Stunden-Pools (Stufe 1–3);
            Stufe 4: IST(Tag) = Σ pv_/bkw_ der Tageskomponenten (summe_pv_bkw_kwh = Güte-Ist pv_ist_je_tag) — nicht verteilt
sonst       IST = pv_kw der Zeile wie bisher (ohne sonstigen Erzeuger, mit einem ohne Zähler oder ohne Lieferung)
```

**Benannte Grenzen:** an einem Bestandstag mit lieferndem sonstigem Erzeuger lernt die Anlage nur den Skalar (eedc schätzt die
PV-Stunden nicht); ein Erfassungs-Stillstand über Mitternacht, in dem der Erzeuger nur am Vortag lieferte, trägt am Folgetag
(ohne Lieferung) keine Marke. **Gespeicherte Faktoren:** die Daten-Migration `n853_korrekturprofil_sonstige_erzeuger_leeren`
(`services/migrations/migrate_n853_korrekturprofil_leeren.py`) löscht einmal die Zeilen in `korrekturprofile` jeder Anlage mit
einem Gerät «Sonstiges» der Kategorie Erzeuger mit zugeordnetem Feld `erzeugung_kwh` (HA-Sensor oder Quelle ≠ «Keine», grobes
Kriterium ohne Kanal-Leser); der Lauf um 02:30 legt sie neu an — ohne Keep-Regel N-547 (eine neue Zeile hält nichts). Bis
dahin rechnet die eedc-Prognose der Anlage ohne Korrekturprofil, mit dem Skalar-Lernfaktor (`services/lernfaktor.py::_get_lernfaktor_detail`,
oben) — gemessen an der Produktiv-Kopie mit gestelltem BHKW 1,5 kW: 12,8 kWh (OpenMeteo 11,1 × 1,155), nach dem Lauf 9,9 kWh.

```
Lookback           = 730 Tage vor dem Stichtag (Default heute)
Stunden-Stichprobe = Stunde mit Day-Ahead-Snapshot des Tages, IST ≥ 0,05 kW und SOLL ≥ 0,05 kWh,
                     PV-Spanne der Zeile = 1 (eine Zählerlücken-Stunde fällt aus, bleibt in jeder Summe — §6b, §2)
Faktor(Bin)        = clamp(Σ IST / Σ SOLL, 0,5, 1,3), gerundet 0,001;  Σ SOLL < 1 kWh ⇒ kein Faktor
Stufe 1  sonnenstand_wetter : Bin (Azimut, Elevation, Wetterklasse klar|diffus|wechselhaft); Sonne über dem Horizont
                              und Wetterklasse bestimmbar
Stufe 2  stunde (Variante A): Zelle (Monat, Stunde) — die Stunde braucht keinen Sonnenstand (Dämmerung zählt);
                              Saisonbin-Kaskade je Zelle: Monat ≥ 15 Stunden-Tage → Quartal ≥ 15 → Gesamt (letzte
                              30 Tage) ≥ 7, sonst keine Zelle — der Schlüsselraum bleibt Monat 1–12
Stufe 3  sonnenstand        : Bin (Azimut, Elevation), Sonne über dem Horizont
Stufe 4  skalar (O1+O2)     : je Tag q = Σ IST / lern_soll_kwh; Gewicht = SOLL × 1,30 für Tage < 30 Tage alt, sonst × 1;
                              je int(n × 0,1) kleinste und größte q fallen weg (Trim); Faktor = clamp(Σ q·w / Σ w, 0,5, 1,3)
Status             = "skipped" ohne Koordinaten oder wenn keine Stufe einen Wert hat; sonst Zählungen und
                     tage_eingegangen = Tage mit Sonnenstand-Stichprobe, ohne solche die Skalar-Tage
```

Dieselbe Kaskade Monat → Quartal → 30 Tage mit 15/15/7 trägt der Skalar-Lernfaktor oben; hier gilt sie je
(Monat, Stunde)-Zelle. Bestandsprofile wechseln je Bin erst auf das neue Lern-SOLL, wenn das Gate der Stufe mit
neuen Datenpunkten erreicht ist (Keep-Regel N-547, §6b). Code-Orte (RF-85): `_tage_und_snapshots`
(Lookback, Snapshots, Filter; `_akkumuliere` füllt die Pools) · `_stufe_sonnenstand_wetter` und
`_stufe_sonnenstand` (beide über `_flache_faktoren`) · `_stufe_stunde` (Kaskade `_stunde_zelle`) · `_stufe_skalar`
· `_ergebnis`.

#### Korrektur nur, wenn sie hilft

Die Korrektur (Kaskade oben) soll die OpenMeteo-Rohprognose **verbessern**. Ein Wächter prüft das je Anlage einmal am
Tag (`services/prognose_korrektur_nutzen.korrektur_nutzen`, Tagescache; Regel im Layer
`core/berechnungen/prognose_korrektur_nutzen.korrektur_aussetzen`) über die letzten 30 Tage vor heute, Stand
«Vortag» (Day-Ahead-Profile):

```
je Tag (ohne Zählerlücken-Tage, IST > 0,5 kWh):  e_kaskade = (Σ Kaskaden-Reihe − IST) ÷ IST
                                                  e_roh     = (Σ lern_soll_stundenprofil_kwh − IST) ÷ IST
gepaart nur Tage, an denen beide einen Fehler haben;  MAPE = Ø |e| (Layer prognose_genauigkeit.mae_prozent)
aussetzen,          wenn MAPE_kaskade > MAPE_roh + 2 Punkte
wieder einschalten, wenn MAPE_kaskade ≤ MAPE_roh + 2 − 1 Punkte;  dazwischen bleibt der Zustand des Vortags
nie aussetzen unter 14 gepaarten Tagen und nie ohne beide MAPE
```

Kaskaden-Reihe ist `pv_prognose_kaskade_stundenprofil` (first-write wie die übrigen Day-Ahead-Profile, **immer** die
Kaskade); für Tage vor dieser Spalte die gezeigte Reihe `pv_prognose_stundenprofil` (bis dahin identisch, weil nie
ausgesetzt). **Ausgesetzt** heißt: der Kanon rechnet für alle Tage des Horizonts mit Faktor 1,0 (die gekappte Rohreihe;
ohne Stundenprofil der Tageswert ohne Skalar) — Tageswert, Stundenprofil, Rest, Sensoren und `pv_prognose_stundenprofil`
zeigen dann OpenMeteo roh. Die Kaskade wird trotzdem gerechnet und eingefroren, damit der Wächter weiter misst und die
Korrektur von selbst wieder einschaltet. **Das Lernen ist unberührt:** der Aggregator lernt weiter gegen das Lern-SOLL.
Toleranz, Hysterese und Mindesttage sind Annahmen (Konzept 9.11.2026 §7, Zielmarke Z1 «nie dauerhaft schlechter als
OpenMeteo roh»). Sichtbar: Live-Antwort `korrektur_status`, Güte-Antwort `korrektur_status` (Satz unter «Nutzen der Korrektur» im Block
«Prognosegüte» von *Auswertungen → Prognose*, nur wenn ausgesetzt, mit der eigenen Grundmenge des Wächters), HA-Attribute `korrektur_ausgesetzt`,
`korrektur_mae_30_prozent`, `roh_mae_30_prozent` am Sensor `eedc_prognose_heute_kwh`.

#### Stände der Tageszeile: «Vortag», «Mittag», «Abend» (N-782, Päckchen CC)

Die Kennzahlen der Prognosegüte (Tagesfehler, Schieflage, Fehler ÷ Ertrag, Treffer — in kWh, Formeln §4.1f) rechnen je
Quelle mit dem Prognosewert eines festen **Stands**. Die Kennzahlen MAPE/MPE je Quelle, die Asymmetrie-Diagnostik, die
Ausreißer-Markierung (#296) und die Quellen-Empfehlung (`beste_quelle`) der früheren Genauigkeits-Antwort sind mit der
vierten Stufe «App: Prognose-Seiten» entfallen (Route `/genauigkeit` trägt nur noch `guete`, `quellen_vergleich`,
`quellen_nicht_gezaehlt`, `korrektur_nutzen_je_monat`, §4.1f); die Layer-Funktionen `mae_prozent`/`mbe_prozent` rechnen
weiter für den Korrektur-Wächter (oben), `beste_quelle` hat keinen Aufrufer mehr. MAPE/MPE je Stunde und Wetterklasse
zeigt weiter die Karte «Wetter-Stratifizierung» (`api/routes/korrekturprofil.py::_aggregiere_eintrag`, dort
`err_rel = (IST − Prognose) ÷ IST`, also **plus = IST über der Prognose** — umgekehrt zur Schieflage).

**Welcher Prognosewert.** Für eedc, OpenMeteo und Solcast liest der Stand «Vortag» den Zeitpunkt `day_ahead`, «Mittag»
`mittag`, «Abend» `abend` der Tageszeile (`STAND_ZU_ZEITPUNKT`, Auswahl in
`services/prognose_genauigkeit_service.prognosen_zum_zeitpunkt`); «Morgen» und alle Stände von SFML und NoxCast kommen aus
der Mitschrift (§4.1d, `NUR_MITSCHRIFT`) — NoxCast am Stand «Abend» mit «Prognose heute» (`modell_tag_kwh` der Mitschrift,
N-880, §4.1f «Stände»). Query `stand` der Güte-Routen; die alte Query `zeitpunkt` der Route `/genauigkeit`
wirkt nur noch als Rückfall für `stand` (`day_ahead` → `vortag`):

| Quelle | Vortag = Day-Ahead (Σ des first-write-Stundenprofils) | Mittag (first-write 12:00–13:59) | Abend (eingefrorener Tageswert) |
| --- | --- | --- | --- |
| eedc | `pv_prognose_stundenprofil` — die angezeigte Kanon-Reihe | `pv_prognose_eedc_mittag_kwh` = `heute_rollend_kwh` (IST bis zur Messgrenze + nachgeführte Slots danach, N-835) | `pv_prognose_eedc_final_kwh` (ab N-782, älter NULL) |
| OpenMeteo | `lern_soll_stundenprofil_kwh` — roh, **gekappt** | `pv_prognose_om_mittag_kwh` = `KanonTag.om_kwh` des Laufs — roh, **gekappt** | `pv_prognose_final_kwh`, Fallback `pv_prognose_kwh` — roh, **ungekappt** |
| Solcast | `solcast_prognose_stundenprofil` | `solcast_mittag_kwh` (HA-Integration: per Satellit nachgeführt; eigener API-Schlüssel: Rest des Tages ab dem Abruf, N-863) | `solcast_prognose_kwh` (letzter Schreiber; HA-Integration: per Satellit nachgeführt; eigener API-Schlüssel: Rest des Tages ab dem letzten Abruf, N-863) |
| SFML (Spalten der Tageszeile; die Güte liest SFML aus der Mitschrift, §4.1d) | `sfml_prognose_stundenprofil` | `sfml_mittag_kwh` (nur die Live-Sicht schreibt) | `sfml_prognose_kwh` |

**Mittag** ist der Stand des ersten Laufs im Fenster 12:00 bis vor 14:00 lokal (`live_wetter._mittag_einfrieren`,
`MITTAG_AB_STUNDE`/`MITTAG_BIS_STUNDE`, je Spalte first-write): der Prefetch läuft alle 45 Minuten und schreibt also bis
12:45, die Live-Sicht schreibt, wenn sie vorher geöffnet wird. Ein erster Lauf ab 14:00 (Ausfall über Mittag) schreibt nicht —
der Tag bleibt «nicht erhoben» (N-800). Ein eedc-Stand ≤ 0 gilt wie beim Abendstand als nicht erhoben: er wird nicht
geschrieben, und ein gespeicherter Wert ≤ 0 liest sich als `None` (bis v4.3.6 war `heute_rollend_kwh` ohne IST-Stunden
nach Sonnenuntergang 0,0; seit N-835 ist es ohne Messung die ganze Tagesprognose). Er
vergleicht, was die Quellen um die Tagesmitte wissen — eedc das gemessene IST des Vormittags bis zur Messgrenze plus die
nachgeführte Prognose der Stunden danach, Solcast
über die HA-Integration seine Satelliten-Nachführung (mit eigenem API-Schlüssel nur den Rest des Tages, N-863 unten), OpenMeteo den Modelllauf. Rückwärts leer («nicht erhoben»). Die bis v4.3.6 gespeicherten
eedc-Mittagsstände (alte Regel «IST + Rest ab der Uhr», zu niedrig) leert das Update einmalig (Daten-Migration
`n835_eedc_mittag_zuruecksetzen`, `services/migrations/migrate_n835_eedc_mittag.py`); die übrigen Mittag-Spalten bleiben.

Ohne aufgezeichneten Stand `None` (keine Prognose, der Tag zählt nicht), kein Rückfall auf den anderen Zeitpunkt; ein Profil mit Σ ≤ 0 gilt
als nicht erhoben (Nullreihe = keine Daten). Bis N-782 war eedc hier `OM-Endwert × heutiger Skalar-Lernfaktor`, rückwirkend für alle
Tage. Die HA-Abweichungs-Ampel (`eedc_mae_prozent`) nimmt den eedc-Day-Ahead-Stand (Stand «Vortag»); ohne Day-Ahead-Profile keine Reihe
und keine Schwelle (P4). Welche Tage zählen, bestimmt `vergleichstage.tage_ohne_tagesvergleich` (Zählerlücken wie HA,
Abschnitt «Leser»; auf der PV-Achse ohne die Zähler sonstiger Erzeuger, Fund N-861). Benannte Grenze: OpenMeteo wechselt mit dem Zeitpunkt zwischen gekappter und ungekappter
Größe (an Anlagen ohne AC-Grenze gleich).

**SOLL bis zur IST-Grenze (Päckchen CC).** Die Abweichungs-Ampel (`eedc_prognose_abweichung_heute_prozent`) summiert das
SOLL über `core/berechnungen/prognose_nachfuehrung.soll_bisher_kwh` (Σ Slots bis einschließlich `ist_bisher_bis_slot`,
N-544). Im selben Modul steht der Nachführ-Faktor für «Rest heute» (`nachfuehr_faktor`, `f = clip(1 + (r − 1)·√w, 0,4,
1,6)`, Backtest Winterborn 1.9.–8.11.2026) — verdrahtet im Kanon (Kasten «Heute nachgeführt» oben). Die Grenze ist seit
N-784 an jedem Tag ein Backward-Index: an einem Kanal-Tag lag das IST bis dahin im Beginn-Raster (eine Stunde vor dem
Prognose-Slot), und die Ampel verglich das IST mit dem SOLL bis eine Stunde vorher (5.11.2026 12:30: +95 % statt +16 %).

#### VM/NM-Split an Solar Noon (v3.22.0)

Tageshälften (Vormittag/Nachmittag) werden nicht hart bei 12:00 Uhr Clockzeit gesplittet, sondern an der astronomischen Tagesmitte (**Solar Noon**, via Equation of Time + Standortlängengrad). Die Abweichung von 12:00 kann je nach Standort und Datum bis ~30 min betragen. Slots, die Solar Noon enthalten, werden proportional auf VM und NM verteilt — konsistent zum `solar_forecast_service`.

#### IST-Slot-Behandlung

- **Backward-Slot-Konvention** (siehe §6b): Slot N enthält Energie aus dem Intervall `[N-1, N)`.
- **Gerade abgeschlossene Stunde (v3.23.0):** wird nicht als Lücke geflaggt — HA Long-Term Statistics schreibt die Stunden-Row erst am Ende der Stunde, das Zeitfenster zwischen Stundenwechsel und HA-Stats-Write (typisch ~5–60 Min) wird mit `<` (statt `<=`) toleriert.
- **Echte Lücken (>1 h alt)** werden mit ⚠ markiert. Klick auf das Symbol öffnet einen Reparatur-Popover mit „Tag neu berechnen" (`POST /api/energie-profil/{anlage_id}/reaggregate-tag`) und einem Fallback-Link zur [Datenquellen-Zuordnung](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung).
- **Gebündelte Stunde (ab v4.0.51, Zählerlücken wie HA):** trägt eine IST-Stunde die Energie mehrerer realer Stunden (HA hatte davor keine Zeile), steht sie im Stundenvergleich **nicht** als Stichprobe (Slot leer, Stunde in `buendel_stunden`); ihre Energie zählt in der Tagessumme. Als unvollständig gilt der Tag nur bei einem **Mitternachtsbündel** der PV (Energie aus dem Vortag) oder bei verworfener PV, nicht bei jeder fehlenden Stunde. Eine Lücke, in der keine Stunde mit Sonne des Vortags liegt (PV-Zähler ohne Nachtzeilen), ist kein Mitternachtsbündel (Fachregel PR-2, N-884).

### 4.1d Mitschrift der Prognose-Stände

**Service:** `services/prognose_staende.py` · **Tabelle:** `prognose_staende` (`models/prognose_stand.py`) · **Anstoß:**
`services/scheduler.py::sensor_snapshot_job` · **Aufräumen:** `services/scheduler.py::api_cache_cleanup_job`

eedc hält jede Stunde fest, was die eedc-Prognose, Open-Meteo und die Integrationen Solcast, Solar Forecast ML (SFML) und
NoxCast in dieser Stunde als Ertrag des ganzen Tages für heute und für morgen nennen. Eine Vorhersage lässt sich nur an dem messen, was sie damals gesagt hat; ein Stand lässt sich nicht
nachträglich herstellen. Deshalb wird ein Stand nie geändert und nie nachgefüllt — fehlt eine Stunde (eedc lief nicht, vor
dem Update), fehlt ihr Stand. Leser: die Güte-Routen (Stand «Morgen» aller Quellen, alle Stände von SFML und NoxCast, §4.1f/§4.1i), die
Route «heute» (Stand am Morgen, Lage-Satz, Linien der weiteren Quellen), «Stände eines Tages» und die Spanne für morgen (§4.1g).

**Wann ein Stand entsteht.** Nachdem der Stundenlauf (`:05`) die abgelaufene Stunde geschrieben hat, stößt er den Schreiber
an und wartet nicht auf ihn; es läuft höchstens ein Schreiber zur Zeit. Der Schreiber wartet einmal 1–30 s (wie vor einem
Wetter-Abruf) und ruft dann je Anlage mit Koordinaten und aktiver PV (dieselbe Bedingung wie der Prefetch) **einen**
Kanon-Lauf (`kanon_tagesprognose(…, days=4, skip_jitter=True, heute=stand_tag)`). `stand_tag` und `stunde` sind Tag und volle
Stunde des Anstoßes, `zieltag` ist `stand_tag` oder der Tag danach, `erstellt_am` der Zeitpunkt des Schreibens. Liegt die
Uhr nach der Wartezeit nicht mehr in der Stunde des Anstoßes, entsteht kein Stand. Ein zweiter Schreibversuch für denselben
Schlüssel `(Anlage, Quelle, stand_tag, stunde, zieltag)` wird verworfen — der erste Stand gilt. Der Neustart-Lauf stößt nichts an.

**Was eine Zeile trägt** (alle Werte sind Felder desselben Kanon-Laufs, keine eigene Rechnung):

| Zeile | `kwh` | Zusatzfelder | `stundenprofil` (24 Backward-Slots, kWh) |
| --- | --- | --- | --- |
| `eedc`, heute | «PV-Prognose heute (nachgeführt)» `heute_rollend_kwh` | `grenze_slot` ← `ist_bisher_bis_slot` · `ist_bis_grenze_kwh` ← `ist_bisher_kwh` · `soll_bis_grenze_kwh` ← `soll_bisher_kwh` · `modell_tag_kwh` = Σ `tage[0].profil.stunden_kwh` (2 Stellen) · `rest_modell_kwh` · `faktor` ← `nachfuehr_faktor` | korrigiertes Profil, nicht nachgeführt (`stundenprofil_export_kwh`) |
| `eedc`, morgen | `tage[1].eedc_kwh` | leer | — |
| `openmeteo`, heute | `tage[0].om_kwh` (gekappt, ohne gelernte Korrektur) | leer | `tage[0].om_stundenprofil_kwh` |
| `openmeteo`, morgen | `tage[1].om_kwh` | leer | — |

- **Kein Wert ⇒ keine Zeile; 0,0 ist ein Wert.** Gibt der Kanon für einen Tag nichts (kein Wetter, alle Stunden 0, kein
  Profil für `eedc` heute), entsteht die Zeile nicht; nichts wird ersetzt. Eine Tagessumme unter 0,05 kWh mit Stundenreihe
  rundet der Kanon auf 0,0 — die wird geschrieben. `openmeteo` nur, wenn der Kanon den Tag als vollständig führt und eine
  Stundenreihe trägt (dieselbe Bedingung, unter der der Prefetch `lern_soll_kwh` schreibt).
- **Lese-Regel zu `ist_bis_grenze_kwh`.** `grenze_slot`, `ist_bis_grenze_kwh` und `soll_bis_grenze_kwh` sind gemeinsam
  gesetzt oder gemeinsam leer. Ohne Messung am Tag nennt der Kanon ein Ist von 0,0 ohne Grenze — die Mitschrift schreibt
  dann `NULL`, keine 0,0. Seit N-835 beginnt «heute (nachgeführt)» an der Grenze: Modell-Rest **nach der Grenze** =
  `modell_tag_kwh − soll_bis_grenze_kwh`, ohne Grenze `modell_tag_kwh`. `rest_modell_kwh` ist dagegen der Modell-Rest **ab
  der Minute des Schreibens** (`erstellt_am`), nicht ab `grenze_slot`.
- **Profil** nur an Zeilen `zieltag = stand_tag`, und dort nur am **ersten Stand des Tages** je Quelle und an **jedem Stand der
  Stunden 6, 7, 8**; sonst `NULL`.

**Die Integrationen** (`staende_der_integrationen`). Mitgeschrieben wird jede Integration, die eedc erkennt — nicht nur die
als Prognosequelle gewählte. Was sie nennt, wird unverändert übernommen (kein Wert ⇒ keine Zeile, eine gelieferte 0,0 ⇒
Zeile); Zusatzfelder tragen diese Zeilen nicht — außer `modell_tag_kwh` an der NoxCast-Zeile für heute (Spalte rechts).

| Quelle | erkannt, wenn | `kwh` heute | `kwh` morgen | `stundenprofil` |
| --- | --- | --- | --- | --- |
| `solcast` über Home Assistant | `get_solcast_forecast(anlage)` liefert ein Ergebnis (Modus `ha_auto`/`ha_sensor` oder keine Konfiguration und Home Assistant erreichbar) — derselbe Weg wie der Prefetch | Eintrag von `tage_voraus` mit `datum = stand_tag`, Feld `kwh` | Eintrag mit `datum = stand_tag + 1` | `profil_fuer(stand_tag)` |
| `solcast` mit API-Schlüssel (Modus `api`) | der Zwischenspeicher des Abrufs trägt ein Ergebnis (`solcast_api_zwischenspeicher`) | **keine Zeile** | Eintrag mit `datum = stand_tag + 1` | — |
| `sfml` | `discover_prognose_sensoren("sfml")` findet Sensoren | Rolle `heute_kwh` | Rolle `morgen_kwh` | `prognose_adapter.sfml_profil_heute` mit `stand_tag` |
| `noxcast` | `discover_prognose_sensoren("noxcast")` findet Sensoren (Erkennung unten) | «Erwartung heute» (`energy_expected_today`); dazu `modell_tag_kwh` ← «Prognose heute» (`energy_today`, Rolle `heute_kwh`; ohne Wert `NULL`, N-880) | «Prognose morgen» (`energy_tomorrow`) | Attribut `hourly` von «Prognose heute» (`energy_today`), `prognose_adapter.noxcast_stundenprofil_aus_hourly` |

- **Solcast über das Datum, nicht über `daily_kwh`/`tomorrow_kwh`.** Die zwei Felder meinen den Tag des Abrufs, und der
  Zwischenspeicher reicht über Mitternacht (im freien Zugang 2 Stunden): um 00:05 trüge `daily_kwh` den Wert von gestern.
  Sie tragen außerdem eine 0 von eedc, wo die Quelle den Tag nicht nennt (über Home Assistant bei nicht lesbarem
  Morgen-Sensor). Ohne Eintrag für das Datum entsteht keine Zeile.
- **Solcast mit API-Schlüssel:** die Mitschrift löst keinen Abruf aus — sie liest nur, was der letzte Abruf einer Sicht oder
  des Prefetch im Zwischenspeicher hinterlassen hat (kein Kontingent, kein Fehler-Vermerk). Eine Zeile für heute gibt es in
  diesem Modus nicht: der Tageswert für heute ist dort nach Sonnenaufgang der Rest des Tages (Absatz «Solcast über die API
  mit eigenem Schlüssel» in §4.1c).
- **SFML-Profil:** dieselbe Folge wie die Live-Sicht — Attribut `forecast` der Rolle `stundenprofil` für den Tag; trägt es
  dort keinen Wert, das Attribut `hours` der Rolle `heute_kwh`. `hours` trägt kein Datum: es ist, was SFML gerade als heute
  führt.
- **NoxCast «Prognose heute» in `modell_tag_kwh`** (N-880): NoxCast führt für heute zwei Tageswerte — «Erwartung heute»
  (bisher Erzeugtes plus Rest; am Abend ist das der Ertrag, den NoxCast selbst gezählt hat) und «Prognose heute», die NoxCast
  um 6 Uhr festschreibt (Attribut `fixed_at`) und bis Mitternacht nicht mehr ändert. `kwh` bleibt «Erwartung heute» (Stände
  «Morgen», «Mittag», Route «staende»); «Prognose heute» steht in der vorhandenen Spalte `modell_tag_kwh`, die an der Zeile
  `eedc` die Σ der Modell-Slots trägt — beide Male der nicht nachgeführte Tageswert. Gelesen wird sie nur vom Stand «Abend»
  der Güte (`prognose_staende.stand_abend_fest`). Stände von vor dem Update tragen den Wert nicht und werden nicht
  nachgefüllt (auch nicht aus dem gespeicherten Stundenprofil).
- **NoxCast-Profil:** die 24 Schlüssel von `hourly` nennen den **Stundenbeginn** (ISO-Zeit mit Zonenversatz; gezählt wird
  die Wanduhr des Schlüssels) ⇒ Backward-Slot = Stunde + 1 (`backward_slot_aus_period_start`); die Stunde 23:00 fällt auf
  Slot 0 des Folgetags und wird verworfen (wie bei SFML `hours`). Eine andere Schlüsselzahl als 24 ⇒ kein Profil, die
  Tageswerte bleiben; ein unlesbarer Schlüssel wird übersprungen.
- **Erkennung NoxCast** (`services/prognose_discovery.py`, Integration `noxcast`): durch denselben Auflöser wie SFML und
  Solcast, aber nur über die **Kennung in der Registry** (`unique_id` = `<Kennung des Eintrags>_<Kern>`, Kerne
  `energy_today`, `energy_expected_today`, `energy_expected_remaining_today`, `energy_tomorrow`, `energy_day_after`); die
  Stufen Anzeigename und Entity-ID sind für NoxCast leer, bis gemessen ist, ob sie Anlage und Fläche unterscheiden. Sensoren
  je PV-Fläche (Registry-Feld `config_subentry_id` gesetzt) nehmen nicht teil. **Nicht erkannt** (mit Grund, Log `info`):
  ohne lesbare Registry («Registry nicht lesbar»), wenn die Gesamt-Sensoren mehr als einen Eintrag (`config_entry_id`)
  tragen («mehrere Systeme» — eedc weiß dann nicht, welches System zu welcher Anlage gehört) und wenn einer der vier
  gelesenen Sensoren («Prognose heute», «Erwartung heute», «Erwartung Rest heute», «Prognose morgen») eine andere
  `schema_version` als 1 oder keine trägt («andere Form»; «Prognose übermorgen» wird nicht geprüft, seine Form ist nicht
  gemessen).
- **Mehrere Anlagen:** die Erkennung gilt für das Home Assistant — jede Anlage mit Koordinaten und aktiver PV bekommt
  dieselben Zeilen `sfml`, `noxcast` und `solcast` (über Home Assistant); an welcher Anlage eine solche Quelle zählt, regelt
  §4.1f (Regel F-21).
  Je Stundenlauf liest eedc jede Integration einmal: die Erkennung hält ihr Ergebnis 5 Minuten, Menge und Registry 15 Minuten,
  das Solcast-Ergebnis 5 Minuten. Hat kurz vorher eine Sicht gelesen, ist ein Stand bis zu 5 Minuten älter als `erstellt_am`.
- **Ein Fehler einer Quelle** (Home Assistant nicht erreichbar, Zeitüberschreitung, unlesbares Attribut) kostet nur ihre
  Zeilen; `eedc` und `openmeteo` der Stunde werden geschrieben.

**«Morgen» und «Vortag»** (Lesestellen `stand_morgen`, `stand_vortag`):

```
Morgen(Anlage, Quelle, Tag)  = die Zeile mit stand_tag = Tag, zieltag = Tag und der größten stunde ∈ {6, 7, 8}
Vortag(Anlage, Quelle, T)    = die Zeile mit stand_tag = T − 1, zieltag = T und der größten stunde
```

«Morgen» ist der letzte Stand zwischen 06:00 und 08:59 Uhr. Kein Stand im Fenster bzw. am Vortag ⇒ kein Wert (nichts ersetzt).

**Was die Mitschrift stehen lässt.** Kein Weg, der Messwerte neu bildet, verwirft oder löscht, fasst sie an —
`aggregate_day`, «Daten vor der Änderung löschen», Werkbank «Werte verwerfen», «Rohdaten löschen». Die Zeilen fallen nur mit
der Anlage (Fremdschlüssel) und nach **400 Tagen**: der Job «API-Cache Cleanup» (04:00) löscht Stände mit `stand_tag` älter
als 400 Tage (der Tag genau 400 Tage zurück bleibt), mit einer Log-Zeile, ohne Eintrag im Aktivitäts-Protokoll. Ein Fehler
des Schreibers erreicht den Stundenlauf nicht; er steht als Warnung im Log und höchstens einmal je Tag im
Aktivitäts-Protokoll («Prognose-Mitschrift fehlgeschlagen», Kategorie `scheduler`).

### 4.1e NoxCast als gewählte Quelle (Live-Sicht und Prognosen-Vergleich)

Das Feld «PV-Prognose-Quelle für diese Anlage» bietet NoxCast als «NoxCast (pur, aus Home Assistant)» an
(`components/forms/AnlageForm.tsx::bauePrognoseQuelleOptionen`): wählbar nur mit `status.noxcast.waehlbar` (Route unten),
sonst gesperrt mit Grund; eine gespeicherte Wahl steht immer als Option. **Zulässige Werte** von `prognose_quelle`: `eedc`, `solcast`, `sfml`, `noxcast` — an einer Stelle
(`services/prognose_router.py::ZULAESSIGE_PROGNOSEQUELLEN`). Anlegen und Ändern einer Anlage weisen jeden anderen Wert ab
(HTTP 422; leer = nicht gesetzt bleibt erlaubt und gilt als `eedc`; Groß-/Kleinschreibung zählt). Ein gespeicherter
unbekannter Wert wird weiter gelesen: eedc-Prognose mit dem Hinweis «Unbekannte Quelle '…'».

**Wählbar** (`prognose_router.quelle_waehlbar`, Feld `waehlbar` der Route `GET /api/aussichten/prognose-quellen/status`,
mit `anlage_id` für den Solcast-API-Schlüssel): `eedc` immer · `solcast` mit erreichbarem Home Assistant oder API-Schlüssel
der Anlage · `sfml` und `noxcast` mit erreichbarem Home Assistant **und** erkannter Integration (§4.1d «Erkennung NoxCast»;
`grund` nennt, warum nicht).

**Was eedc liest, wenn NoxCast gewählt ist** — die Werte der Sensoren, nichts nachgerechnet, ohne Lernfaktor:

| Live-Feld | NoxCast-Sensor (Kern der `unique_id`) |
|-----------|---------------------------------------|
| Tagesprognose heute (`pv_prognose_kwh`, Tag 0) | «Prognose heute» (`energy_today`, um 06:00 festgeschrieben) |
| nachgeführter Tageswert (`pv_prognose_heute_rollend_kwh`) | «Erwartung heute» (`energy_expected_today`), eine Nachkommastelle |
| verbleibender Ertrag (`pv_prognose_rest_kwh`) | «Erwartung Rest heute» (`energy_expected_remaining_today`), eine Nachkommastelle |
| Tag 1 und Tag 2 | «Prognose morgen» (`energy_tomorrow`), «Prognose übermorgen» (`energy_day_after`) |
| Stundenreihe je Tag (Kurve, VM/NM-Split) | Attribut `hourly` des Tages-Sensors, Stundenbeginn ⇒ Backward-Slot = Stunde + 1 (§4.1d «NoxCast-Profil») |

`pv_prognose_nachfuehr_faktor`, `pv_prognose_rest_modell_kwh` und `pv_prognose_soll_bisher_kwh` stehen leer (sie gehören zur eedc-Nachführung). Fehlt einem Folgetag der
Tageswert, gilt die Summe seiner Stunden; fehlt beides, steht «eedc» an dem Tag. **Rückfall:** ohne erreichbares Home
Assistant «NoxCast braucht eine verbundene Home-Assistant-Instanz. eedc-Prognose aktiv.»; erkennt eedc NoxCast nicht
(fehlt, mehrere Systeme, andere `schema_version`) oder liefert «Prognose heute» keinen Wert, «NoxCast liefert aktuell keine
Daten, eedc-Prognose aktiv.» — dieselbe Regel wie bei SFML und Solcast (`live_wetter_antwort._pq_nach_abruf`).

**Daten-Checker** (`prognosequelle_liefert_nicht`, Erzeuger `services/daten_checker/prognosequelle.py`, Kategorie
Stammdaten, Hinweis): ist an der Anlage SFML, NoxCast oder Solcast über Home Assistant gewählt und liefert die Quelle für
heute keinen Tageswert — SFML oder NoxCast nicht erkannt (bei NoxCast mit Grund: mehrere Systeme, andere Form, Registry
nicht lesbar) oder «Prognose heute» ohne Wert, Solcast ohne Vorhersage oder ohne Tageswert —, nennt der Daten-Checker die
Quelle und den Grund; der Knopf «Anlage bearbeiten» führt an das Feld «PV-Prognose-Quelle für diese Anlage». Dieselben
Leser wie der Rückfall der Live-Sicht (`prognose_discovery.discover_prognose_sensoren` Rolle `heute_kwh`,
`solcast_service.get_solcast_forecast` `daily_kwh`). Kein Befund: Quelle `eedc` · Solcast mit eigenem API-Schlüssel
(`solcast_weg = "api"`; jeder Abruf zählt gegen das Kontingent) · ohne erreichbares Home Assistant — dann steht die
Prüfung unter «nicht ausführbar» (Grund «Home Assistant nicht erreichbar»). Die Leser halten ihr Ergebnis wie in §4.1d
(Erkennung 5 Minuten, Menge und Registry 15 Minuten); der Befund folgt einem Ausfall oder einer Behebung mit dieser
Verzögerung.

**Prognosen-Vergleich:** keine eigene NoxCast-Spalte; die Gesamtspalte «verbleibend» folgt bei gewählter NoxCast-Quelle
«Erwartung heute» (`prognosen.py::_verbleibend`), ohne diesen Wert der bisherigen Folge (Solcast, eedc, OpenMeteo).
Die Energieprofil-Tagesprognose und der HA-Export rechnen weiter mit der eedc-Prognose (die Tagesprognose nennt es im Feld
`rechengrundlage`, §4.1h).

### 4.1f Güte in kWh, Regel F-21, Nutzen der Korrektur (Felder der Güte-Antwort)

Sichtbar in *Auswertungen → Prognose*, Blöcke «Prognosegüte», «Quellen-Vergleich», «Fehlerkalender» und «Nach Wetterlage
und Monat», und im 7-Tage-Vergleich (zurückliegende Tage, Stand «Vortag»). Die Routen `GET
/api/aussichten/prognosen/{id}/guete` und `GET /api/aussichten/prognosen/{id}/genauigkeit` (`api/routes/prognose_guete.py`,
§4.1i) tragen `guete`, `quellen_vergleich`, `quellen_nicht_gezaehlt` und `korrektur_nutzen_je_monat`; die früheren Felder
(MAPE/MPE, Asymmetrie, Ausreißer-Marke, `beste_quelle` mit Empfehlung, `tage[]`, Query `ausreisser_ausblenden`) sind
mit der vierten Stufe entfallen — kein Client und kein Sensor las sie (der Export-Sensor zum Tagesfehler rechnet über den
Service). Formeln im Layer `core/berechnungen/prognose_genauigkeit.py`, Sammler und Regel F-21 in
`services/prognose_genauigkeit_service.py`.

**Warum kWh statt Prozent.** Das Mittel der Tagesprozente wächst mit jedem trüben Tag (kleines Ist im Nenner) und ist
zwischen Quellen mit verschiedenen Tagen nicht vergleichbar. Die Güte zählt deshalb in kWh gegen das gemessene Ist, für
jede Quelle mit denselben Formeln über die gemeinsamen Tage ihrer Tabelle — SFML ohne Ausnahme.

```
je Tag d:  P = Prognose der Quelle zum Stand,  I = pv_ist_gemessen_je_tag (Σ pv_/bkw_, ohne sonstige Erzeuger)
Tagesfehler      = Ø |P − I|                       (kWh, eine Stelle)
Schieflage       = Ø (P − I)                       (kWh, eine Stelle; + = zu hoch)
Fehler ÷ Ertrag  = Σ|P − I| ÷ ΣI × 100             (ganze Prozent; kein Wert bei ΣI = 0)
Treffer          = Anteil der Tage mit |P − I| ≤ max(0,25 × I; 1,0 kWh)   (dazu die Zahl der Tage)
Tage             = gemeinsame Tage der Tabelle;  unter 20: belastbar = false (die Zahlen stehen trotzdem da)
```

**Welche Tage.** Ein Tag zählt mit Tagesvergleich (nicht in `tage_ohne_tagesvergleich`) und Ist.
Eine Zeile entsteht, wenn sie an mindestens einem solchen Tag einen Wert hat; **gemeinsame Tage** = die Tage, an denen
jede Zeile der Tabelle einen Wert hat. Ohne jede Quellen-Zeile bleibt die Tabelle leer. Ein Tag mit Ist 0,0 zählt (der
Lernfaktor und der Korrektur-Wächter lassen Tage mit Ist ≤ 0,5 kWh aus). **Kein Vergleichstag ist ein Tag, an dem ein
PV-Zähler der Anlage nicht den ganzen Tag gedeckt ist** (HP-3 in [HA-PARITAET](HA-PARITAET.md) §3, seit 19.12.2026): eine
Lücke am Rand des Tages — sie dauert bis heute an (Teilwert bis zur letzten Zeile), oder der Tag ist der erste eines
Ausfalls oder der Tag der Rückkehr, der die Menge der Lücke trägt. Er hat für Güte, Spanne und Lernfaktor kein Ist, und
das Korrekturprofil nimmt ihn nicht (eine Marke aus der Lese-Schicht: `bilanz_leser.randluecke` →
`KanalTag.randluecke_kategorien` → `kanal_stunden.pv_ist_je_tag`, `pv_ist_heute.PvStunden.randluecke_tage`). Die Anzeige
zeigt den Tag wie Home Assistant; ein Tag mit einer kurzen Lücke im Inneren, an dem der Zähler Anfang und Ende deckt,
bleibt Vergleichstag.

**Vergleichsmenge je Tabelle** (Regelblatt: «Vergleichsmenge einer Tabelle = die Tage, an denen jede Zeile der Tabelle
einen Wert hat»). Die Antwort trägt zwei Tabellen mit **eigenen** gemeinsamen Tagen, jede mit eigenem `tage`, eigenem
`belastbar` und dem ersten und letzten ihrer gemeinsamen Tage (`erster_tag`, `letzter_tag`, ISO; `null` ohne gemeinsamen
Tag — Auswahl aus den gemeinsamen Tagen, keine Rechnung; dazwischen können Tage fehlen). Die Kopfzeile beider Blöcke nennt
diese Tage und den Stand der Antwort (`stand`), nicht das Abfrage-Fenster; ohne gemeinsamen Tag nennt sie das Fenster:

```
guete              «Prognosegüte»: eedc, openmeteo («Wetterdienst ohne Korrektur»), wie_gestern, monatsmittel
                   — gemeinsame Tage genau dieser Zeilen; Solcast, SFML, NoxCast ändern sie nicht
quellen_vergleich  «Quellen-Vergleich»: jede gezählte Quelle (eedc, openmeteo, solcast, sfml, noxcast, Regel F-21)
                   — gemeinsame Tage dieser Zeilen; eine Quelle mit wenigen Tagen kürzt nur diese Tabelle
```

Die Tage-Liste (`tage_liste[]`, Grund leer = zählt) folgt den Tagen der Prognosegüte; der Fehlerkalender färbt die
Tage der Prognosegüte, an denen auch die Quelle der Kacheln einen Wert hat (Feld `quelle_in_prognoseguete`; für eine
fremde Quelle nennt der Satz beide Zahlen); «Nach Wetterlage und Monat» gruppiert die Tage der Prognosegüte und, wenn der
Block «Quellen-Vergleich» steht, in einer zweiten Gruppierung die Tage des Quellen-Vergleichs. Jeder Block nennt seine
Grundmenge aus einem Feld der Antwort; der Client rechnet nichts. Bis zur Vergleichsmenge je Tabelle bildete die Route
eine Tabelle mit einer Menge gemeinsamer Tage über alle Zeilen — eine Quelle mit wenigen Tagen Mitschrift kürzte
Prognosegüte, Kalender und Lagen mit.

**Tag ohne PV-Messung ist kein Ist** (Grundregel: ein fehlender Wert der Quelle ist keine
0). Das Ist der neuen Felder liest `services/energie_profil/pv_ist_heute.py::pv_ist_gemessen_je_tag` — dieselbe Tagessumme
und dieselbe Mischung wie `kanal_stunden.pv_ist_je_tag` (ein Rumpf, Parameter `summe`), aber ein Tag, dessen Komponenten
keinen PV-Schlüssel (`pv_…`, `bkw_…`) mit Zahl tragen (etwa nur `waermepumpe_…`), hat **kein** Ist und zählt nicht, wie
ein Tag ohne Komponenten (`core/berechnungen/energie.py::pv_ist_gemessen_kwh`). Ein Tag mit PV-Schlüssel und Wert 0 bleibt
ein gemessenes Ist von 0 — an einem Kanal-Tag trägt die Bilanz jeden PV-Träger mit gedecktem Δ, an einem Tag der älteren
Tagesart schreibt der Tagesabschluss den Schlüssel. **Zählerlücken wie Home Assistant:** gezählt wird der Ertrag, den
Home Assistant führt — führt die Quelle für einen Tag keine Zeile, hat der Tag an dieser Achse keinen Wert («—», HP-1),
die Menge steht an der ersten Stunde mit Zeile danach; der Monat bleibt vollständig. Ein solcher Tag hat kein Ist und
zählt nicht; kein Baustein ersetzt ihn durch 0. Das gilt auch, wenn nur der PV-Zähler keine Zeile führt und andere Zähler
der Bilanz Zeilen führen: das Gerät trägt dann keinen PV-Schlüssel (`bilanz_leser._traeger_mit_zeile`). Den Ausfall nennt der Daten-Checker: «PV-Zähler liefert keine Stundenwerte»
(`pv_zaehler_ohne_stundenwerte`, `services/daten_checker/pv_zaehler_luecke.py`) für jeden ganzen Tag der letzten 90 Tage,
an dem der Zähler für keine Stunde mit Sonne einen Wert hatte. «Kein Ist» gilt nur für den Tag ohne PV-Schlüssel.
Dasselbe gilt für das Ist des Vortags («wie gestern»), den Nutzen der
Korrektur und die Spanne (§4.1g). Der Lernfaktor, der Daten-Checker und die Reparatur lesen weiter
`pv_ist_je_tag` (dort hat ein Tag ohne PV-Schlüssel an einem Kanal-Tag keinen Wert, auch wenn andere Zähler der Bilanz
Zeilen führen — `_MitZielen.pv_mit_wert`, Etappe 1, Lauf 2; bis dahin 0,0 — und fällt an der Mindestmenge 0,5 kWh heraus).

**Vergleichsgrößen ohne Prognosequelle** (Zeilen mit `art = "vergleich"`): «wie gestern» `P_d = I_{d−1}` (nur mit
gültigem Ist des Vortags — vorhanden und mit Tagesvergleich; für den ersten Tag des Zeitraums liest eedc den Tag davor) ·
«langjähriges Monatsmittel» `P_d = PVGIS-Monatsertrag ÷ Tage des Monats` aus der aktiven PVGIS-Prognose (ohne aktive
Prognose entfällt die Zeile, `monatsmittel_fehlt = "keine_aktive_prognose"`). «Wetterdienst ohne Korrektur» ist die
Zeile `openmeteo`.

**Stände** (Query `stand`: `vortag`, `morgen`, `mittag`, `abend`; ohne Angabe der Stand zum `zeitpunkt`, `day_ahead` →
`vortag`):

| Quelle | Vortag | Morgen | Mittag | Abend |
| --- | --- | --- | --- | --- |
| eedc, OpenMeteo, Solcast | Day-Ahead-Spalte (§4.1c) | Mitschrift: letzter Stand 6–8 Uhr (§4.1d) | Mittags-Spalte | Abend-Spalte |
| SFML | Mitschrift: letzter Stand des Vortags | wie links | Mitschrift: erster Stand 12 oder 13 Uhr | Mitschrift: letzter Stand des Tages |
| NoxCast | Mitschrift: letzter Stand des Vortags | wie links | Mitschrift: erster Stand 12 oder 13 Uhr | Mitschrift: «Prognose heute» (`modell_tag_kwh`) des letzten Stands des Tages, der sie trägt (`stand_abend_fest`, N-880) |

**NoxCast am Stand «Abend»** (N-880, `ABEND_AUS_FESTEM_TAGESWERT`): «Erwartung heute» (`kwh`) ist am Abend der Ertrag, den
NoxCast selbst gezählt hat («Erwartung Rest heute» 0,0) — keine Vorhersage; gezählt wird deshalb «Prognose heute», der
Tageswert, den NoxCast um 6 Uhr festschreibt. Ein Tag ohne diesen Wert in der Mitschrift (vor dem Update, «Prognose heute»
den ganzen Tag nicht verfügbar) hat für NoxCast am Stand «Abend» keinen Wert; der Quellen-Vergleich zählt am Stand «Abend»
dann nur die Tage ab dem Update (Vergleichsmenge je Tabelle, oben). NoxCast zählt den Ertrag an den Sensoren, die in NoxCast
eingetragen sind; zählen sie etwas anderes als der Zähler, den eedc liest (zum Beispiel DC statt AC), steht der Unterschied
in jeder Zahl — eedc rechnet nicht um.

**Regel F-21 — an welcher Anlage eine Quelle des Home Assistant zählt** (`quellen_der_anlage`, eine Stelle; gesetzt
nach Empfehlung). SFML, NoxCast und Solcast über Home Assistant gehören zum Home Assistant, nicht zu einer
Anlage: an mehreren Anlagen liest eedc dieselbe Integration. Solcast mit eigenem API-Schlüssel (`solcast_config.modus =
"api"`, `solcast_service.solcast_weg`) gehört zur Anlage mit dem Schlüssel; jede andere Solcast-Einstellung (keine,
`ha_auto`, `ha_sensor`) liest die Integration. Eine Quelle des Home Assistant **zählt** an einer Anlage nur, wenn (a)
diese Anlage die einzige ist, an die die Mitschrift schreibt (`prognose_staende.schreibt_mitschrift`; eine Demo-Anlage
daneben zählt nicht mit, Merkmal `ist_demo_anlage`), oder (b) die Quelle dort die **gewünschte** Prognosequelle ist
(`prognose_quelle` vor dem Rückfall — die Güte der gewählten Quelle bleibt, wenn Home Assistant nicht erreichbar ist).
Die Entscheidung fällt **vor** der Bildung der gemeinsamen Tage: eine nicht gezählte Quelle ändert weder «Tage» noch
einen Tagesfehler. Sie steht in `quellen_nicht_gezaehlt` mit Grund `nicht_gewaehlt` (Home Assistant führt die Quelle, an
dieser Anlage ist sie nicht gewählt) oder `keine_mitschrift` (an diese Anlage schreibt die Mitschrift nicht).
Benannte Grenzen: bei mehreren Anlagen zeigt eine Anlage höchstens eine Quelle des Home Assistant (die gewählte); die
Mitschrift bleibt an allen Anlagen vollständig · wählen zwei Anlagen dieselbe Integration, zählt sie an beiden · im Fall
(a) prüft eedc nicht, ob die Integration dasselbe Dach meint · fällt von zwei Anlagen eine weg, zählt die Mitschrift an
der verbleibenden rückwirkend · mehrere NoxCast-Systeme bleiben «nicht erkannt». Eine Quelle, die es an der Installation nicht gibt (keine
Mitschrift-Spur, nicht eingestellt, keine Spur in den Tageszeilen der letzten 400 Tage, `_quellen_der_installation`),
trägt intern `nicht_vorhanden` und wird nicht genannt; an der einzigen Anlage (a) zählt eine Quelle des Home Assistant
auch ohne Spur. **Dieselbe Regel gilt im Prognosen-Vergleich** (§4.1c, N-869): wo Solcast über Home Assistant an der
Anlage nicht zählt, ruft die Route Solcast nicht ab und zeigt keine Solcast-Spalte. Der Vorab-Abruf schreibt die
Solcast-Werte weiter in die Tageszeilen jeder Anlage (gezählt am 11.12.2026 an der Produktiv-Kopie); angezeigt und
gezählt werden sie dort nicht, im Diagnose-Paket stehen sie weiter.

**Nutzen der gelernten Korrektur je Monat** (`korrektur_nutzen_je_monat`): je Tag mit Tagesvergleich
`Nutzen = |roh − I| − |korrigiert − I|` mit `roh` = Σ `lern_soll_stundenprofil_kwh`, `korrigiert` = Σ
`pv_prognose_stundenprofil` (beide Stand Vortag); fehlt eine der drei Größen, zählt der Tag nicht. Je Kalendermonat des
Zeitraums das Mittel (kWh je Tag, eine Stelle; + = die Korrektur brachte die Prognose näher ans Ist) und die Zahl der
Tage. Unabhängig vom Wächter «Korrektur nur, wenn sie hilft» (`prognose_korrektur_nutzen.py`, unberührt).

### 4.1g Spanne und Lage-Satz (Felder der Live-Antwort)

Sichtbar auf *Cockpit → Aussicht*, Horizont «Heute» (Kopf, Band im Tagesverlauf, «Nächste Tage»), und in der Live-Kachel
«Solar-Aussicht» (Lage-Wort unter «Heute», Spanne und Lage-Satz im Tooltip am ⓘ). Die Antwort von `GET /api/live/{id}/wetter`
trägt **neben** den übrigen Feldern drei: `spanne_heute`, `spanne_morgen`, `lage_satz`
(`api/routes/live_wetter_antwort.py::_spanne_und_lage`). Formeln im Layer `core/berechnungen/prognose_spanne.py` und
`core/berechnungen/prognose_nachfuehrung.py::lage_satz`, Sammler `services/prognose_spanne_lage.py`. Ein Fehler im Sammler
kostet nur die drei Felder (`None`), nie die Antwort.

**Spanne — die Seite zeigt die Spanne der Quelle, die sie führt** (nach dem Rückfall):

```
eedc, heute:   je Tag d vor heute mit Tagesvergleich, gemessenem Ist I_d (§4.1f, kein Ist ohne PV-Schlüssel) und
               V_d = Σ pv_prognose_stundenprofil > 0 (Stand des ersten Prefetch-Laufs nach Mitternacht):  r_d = I_d ÷ V_d
               über die jüngsten 90 solchen Tage, mindestens 60 (sonst keine Spanne):
               u = 10. Perzentil, o = 90. Perzentil von r (linear zwischen den Rängen, Rang (n − 1) × p ÷ 100)
               Spanne = [V_T × u ; V_T × o]   V_T = Modell-Tageswert von heute (Σ des korrigierten Profils, nicht der
                                               nachgeführte Wert); eine Stelle, unten nicht unter 0
               Band je Stunde = Slot × u und Slot × o (zwei Stellen)
eedc, morgen:  r_d = I_d ÷ letzter Stand des Vortags für d (Mitschrift, Quelle eedc, §4.1d), ab 60 solchen Tagen;
               V = Modell-Tageswert für morgen; kein Band je Stunde
Solcast:       p10 / p90 des Abrufs (heute: Tageswerte, morgen: Eintrag von tage_voraus), nur bei p90 > 0
NoxCast:       Attribute p10 / p90 der Sensoren «Erwartung heute» und «Prognose morgen» (§4.1e)
SFML:          liefert keine Spanne
```

**Was die eedc-Spanne sagt** (gesetzt nach Entscheid Gernot): das Verhältnis Ertrag ÷ Prognose lag an vier von fünf der
letzten 90 Tage (genauer: der `tage` gezählten Tage, mindestens 60) zwischen `u` und `o`; die Spanne überträgt diese
Breite auf die Prognose von heute bzw. morgen. Eine Aussage, dass der Ertrag des Tages mit vier zu fünf in der Spanne
liegt, macht sie nicht. **Benannte Grenze:** am Tag selbst trifft die Spanne seltener — an der Mess-Anlage (Produktiv-Kopie
vom 6.12.2026, eedc heute, Spanne je Tag aus den 90 Tagen davor) lag der Ertrag an 85 von 118 Tagen in der Spanne
(72,0 %), im Herbstfenster 11.9.–5.12.2026 an 54 von 82 (65,9 %). Gezählt wird der Ertrag, den Home Assistant führt:
ein Tag, für den die Quelle keine Zeile führt, hat keinen Wert und zählt nicht (HP-1, §4.1f).

Eine fremde Spanne mit unten über oben zeigt eedc nicht. **Kappung je Stunde** (gesetzt nach Empfehlung, Stufen-Blatt
C3): wo das Profil der Prognose an der Wechselrichter-Grenze gekappt ist (Slot mit Abregelung > 0), steht das Band dieser
Stunde höchstens auf der Grenze (dem gekappten Slot des Rohprofils) — beide Ränder, damit unten nie über oben liegt; die
Spanne des Tages bleibt ungekappt (sie ist aus gemessenen Tagessummen gebildet, die Kappung steckt im Ist). `tage` nennt,
aus wie vielen Tagen die eedc-Spanne gebildet ist.

**Tagesspeicher der Faktoren** (`prognose_spanne_lage._faktoren_cache`, Muster des Lernfaktors `lernfaktor._lernfaktor_cache`):
die Faktoren `u`, `o` und `tage` der eedc-Spanne (heute und morgen) hängen nur an vergangenen Tagen und werden je Anlage und
Tag einmal gebildet. Verworfen wird der Speicher am Tageswechsel (Schlüssel = Tag) und mit dem Prozess — auch die
Wiederherstellung eines Vollbackups startet eedc neu. Eine Reparatur oder Neuberechnung eines vergangenen Tages wirkt auf die
Spanne deshalb ab dem nächsten Tag, wie beim Lernfaktor. Der Modell-Tageswert `V_T` und das Band je Stunde werden bei jeder
Antwort neu gerechnet. Kein Wert ändert sich durch den Speicher.

**Lage-Satz** (`lage_satz.satz`: `heller` · `wie_vorhergesagt` · `trueber`): `v = Ist ÷ Soll` mit Ist = gemessenes PV bis
zur Messgrenze (`ist_bisher_kwh`) und Soll = Σ der Slots des Stands «Morgen» der Seiten-Quelle (letzter Stand der Stunden
6–8, §4.1d) bis einschließlich Messgrenze. `v ≥ 1,2` ⇒ heller, `v ≤ 0,8` ⇒ trüber, sonst wie vorhergesagt. Kein Satz
(`satz = null`, Grund in `grund`): ohne Stand «Morgen» mit Profil (`kein_morgen_stand`) · an einem Tag der älteren
Tagesart mit lieferndem sonstigem Erzeuger — die Lesestelle des PV-Ist meldet ihn über `PvIstHeute.summe_kwh`
(`ohne_pv_stunden`) · ohne Messgrenze oder Ist (`keine_messgrenze`) · Soll unter 1,0 kWh oder unter 20 % des Tageswerts
des Stands «Morgen» (`soll_zu_klein`).

### 4.1h Überschuss vor dem Auto, «nichts zu verschieben», Rechengrundlage der Energieprofil-Tagesprognose

Sichtbar im Block «Heute steuern» (*Cockpit → Aussicht*, Horizont «Heute»); die Route «Heute steuern» (§4.1i) trägt beide
Größen. Formeln im Layer `core/berechnungen/heute_steuern.py`. Kein Sensor liest die neuen Größen; jeder bestehende Wert
bleibt gleich.

**Wallbox-Anteil des Verbrauchsprofils** (`live_verbrauchsprofil_service._profil_from_db`, Schlüssel `wallbox_werktag` /
`wallbox_wochenende`, kW je Backward-Slot, in der Antwort «Wallbox und E-Auto-Heimladung»): der Lerner liest zur Lernwoche
zusätzlich `wallbox_kw` (Summe aus `ladung_wallbox` und `verbrauch_eauto`, Achse «wallbox»). Eine Stunde zählt für den
Anteil nur, wenn sie fürs Verbrauchsprofil zählt **und** die Achse «wallbox» nicht gebündelt ist; trägt sie keinen
Wallbox-Wert, zählt sie mit 0 — so hat der Anteil eines Slots denselben Nenner wie der Verbrauch des Slots.

```
Wallbox-Anteil[slot] = Σ Wallbox der zählenden Stunden des Slots ÷ Anzahl dieser Stunden    (3 Stellen)
```

Den Schlüssel gibt es nur, wo das Profil des Tagtyps besteht und die Lernwoche dieses Tagtyps mindestens einen Wallbox-Wert
trägt; sonst ist das Ergebnis dasselbe wie ohne das Feld. Das Verbrauchsprofil selbst und seine Leser (Überschuss-Reihe,
Fenster, Verbrauchsprognose-Sensoren, Live-Kachel) bewegen sich nicht. Die Lerner aus HA-Verlauf und MQTT lernen den Anteil
nicht (benannte Grenze). Die Verbrauchsprognose führt ihn je Position wie die Verbrauchsreihe
(`VerbrauchsprognoseHeute.wallbox_stunden_kwh`; ein Slot ohne Wert ist 0).

**Überschuss vor dem Auto** (K3-6; `ueberschuss_vor_dem_auto_kwh`, Aufruf `verbrauchsprognose_heute.ueberschuss_vor_dem_auto`):
der erwartete Überschuss, wenn das Auto heute nicht lädt.

```
Verbrauch ohne Auto[i] = max(0; Verbrauch[i] − Wallbox-Anteil[i])
Überschuss vor dem Auto = Σ max(0; PV[i] − Verbrauch ohne Auto[i])      (1 Stelle)
```

`Verbrauch` ist die Verbrauchsprognose der Stunde, `PV` das Modell-Profil der PV; gepaart nach Position wie «Überschuss-Prognose
heute», über die gemeinsame Länge. Ohne Verbrauchsprognose, ohne PV-Reihe oder ohne gelernten Wallbox-Anteil: kein Wert. Mit
einem Anteil von 0 in jeder Stunde ist der Wert der Überschuss selbst. *Grund:* das Verbrauchsprofil enthält das Laden der
letzten Tage; an Tagen ohne Ladung steht der Überschuss damit zu niedrig. Greift die Klemme `max(0; …)`, liegt in der
Lernwoche eine Stunde mit mehr Wallbox als Hausverbrauch (Doppelzählung oder Lücke der Quelle) oder eine Stunde, die nur an
der Achse «wallbox» gebündelt ist (sie fällt nur aus dem Anteil). eedc löst nicht: ein Lade-Fenster fürs Auto, ein Auto ohne
Wallbox-Zähler, die Aufteilung zwischen Speicher und Auto.

**«Heute gibt es nichts zu verschieben»** (K3-11; `nichts_zu_verschieben`):

```
nichts_zu_verschieben = (kein Fenster mit Ersparnis > 0) UND (erwarteter Überschuss < 3,0 kWh)
```

Die Schwelle ist die benannte Konstante `NICHTS_ZU_VERSCHIEBEN_SCHWELLE_KWH`, gezählt an der Größe «vor dem Auto».
«Erwarteter Überschuss» ist der Überschuss vor dem Auto, wo es ihn gibt, sonst die Überschuss-Prognose heute. «Ersparnis» ist
`ersparnis_cent_vs_jetzt` der Fenster mit Dauer bzw. `ersparnis_cent_vs_profil` des Heizfensters aus demselben Sensor-Lauf;
ein Fenster ohne Ersparnis (`None`) zählt nicht. Ohne erwarteten Überschuss (kein Verbrauchsprofil) ist das Ergebnis leer —
die Seite zeigt dann den Satz zur fehlenden Grundlage, nicht «nichts zu verschieben». eedc löst nicht, ob eine Empfehlung am
Abend richtig war.

**Rechengrundlage der Energieprofil-Tagesprognose** (K3-10; `GET /api/energie-profil/{id}/tagesprognose`, Feld
`rechengrundlage`): `quelle` nennt, womit die PV-Hälfte gerechnet ist — `solcast` nur, wenn Solcast gewählt ist und liefert,
sonst `eedc`; `gewaehlt` nennt die gewählte Prognosequelle (`prognose_router.resolve_prognose_quelle`, vor dem Rückfall).
Mit SFML oder NoxCast gewählt rechnet die Tagesprognose wie bisher mit der eedc-Prognose; das Feld sagt es. Ohne PV-Prognose
für den Tag fehlt das Feld. Kein anderer Wert der Antwort ändert sich. eedc löst nicht: SFML und NoxCast als Grundlage dieser
Tagesprognose.

### 4.1i Lese-Routen der Prognose-Seiten

Leser: *Cockpit → Aussicht* (Horizont «Heute») und *Auswertungen → Prognose* (Stufe C4). Sechs Routen unter `/api/aussichten`; sie
rechnen nichts Neues, sie lesen die Größen der Abschnitte §4.1c–§4.1h und der Export-Sensoren. Jede Tageszahl einer Antwort
nennt ihre Grundmenge (Feld `grundmenge`).

**Eine Lesart für Ist und Tage.** Die Güte-Routen und «staende» lesen das Tages-Ist nur über
`pv_ist_heute.pv_ist_gemessen_je_tag` und die Tage über `tage_ohne_tagesvergleich` (§4.1f). Ein Tag, für den die Quelle keine Zeile führt, hat kein Ist (HP-1); sonst heißt «kein Ist»: der Tag trägt
keinen PV-Schlüssel. Jede Quelle des Home Assistant folgt der Regel F-21 (§4.1f): eine nicht gezählte Quelle steht mit
Grund in `quellen_nicht_gezaehlt`, nie als Zeile, Kachel, Stand oder Linie.

| Route (`api/routes/…`) | liest | Tage |
| --- | --- | --- |
| `GET /prognosen/{id}/guete` (`prognose_guete.py`; `tage` 7–90, Standard 30; `stand`) | die Tabellen «Prognosegüte» (`guete`) und «Quellen-Vergleich» (`quellen_vergleich`), die Tage-Liste, den Nutzen der Korrektur (§4.1f) und `lernfaktor_lerntage` über das Fenster heute−`tage` … gestern | je Tabelle eigene gemeinsame Tage (`guete.tage`, `quellen_vergleich.tage`) mit erstem und letztem Tag (`…erster_tag`, `…letzter_tag`); belastbar ab 20 |
| `GET /prognosen/{id}/guete/kalender` (`quelle`; ohne Angabe die gewünschte Quelle, wenn sie zählt, sonst eedc) | je Kalendertag Abweichung und Stufe der Quelle | Tage mit Abweichung = gemeinsame Tage der Prognosegüte desselben Stands und Fensters, an denen auch die Quelle einen Wert hat (`quelle_in_prognoseguete`) |
| `GET /prognosen/{id}/guete/lagen` (`tage` Standard 90) | die Tabelle «Prognosegüte» je Wetterlage und je Monat, dazu der Quellen-Vergleich je Wetterlage und je Monat | Σ der Lagen = Σ der Monate = `guete.tage` bzw. `quellen_vergleich.tage` |
| `GET /prognosen/{id}/staende` (`tag`, Standard heute) | die Mitschrift der gezählten Quellen für den Tag (Stände des Vortags und des Tages, §4.1d) und das Ist | — |
| `GET /heute/{id}` (`aussicht_heute.py`) | Kopf und Tagesverlauf aus der Live-Sicht und dem Kanon desselben Aufrufs, Stand «Morgen» der Quelle; je nächstem Tag `wetter_symbol` (und `kopf.morgen_wetter_symbol`) aus `KanonTag.wetter_symbol` — das Tages-Symbol des Open-Meteo-Abrufs der ersten liefernden Orientierungsgruppe (`wetter_symbol_aus_tag`), kein eigener Abruf; «unknown» ⇒ `null` | — |
| `GET /heute/{id}/steuern` | die Export-Sensoren eines Sensor-Laufs der Anlage; dazu `tagesachse` (Platz 1–24 mit `ab`/`bis` über `zeittarif.uhrzeit_des_slots`, Backward: Platz s deckt [s−1, s)) — welche Stunde von heute ein Platz der Stundenreihen in den Attributen trägt | — |

**Kalender** (`kalender_tag` im Layer `core/berechnungen/prognose_genauigkeit.py`): je Tag der gemeinsamen Tage

```
Abweichung = P − I                                           (kWh, eine Stelle; + = zu hoch)
Stufe      = treffer,     wenn |P − I| ≤ max(0,25 × I; 1,0 kWh)   (dieselbe Regel wie «Treffer», §4.1f)
             zu_hoch,     sonst wenn P > I
             zu_niedrig,  sonst
```

Ein Tag ohne Abweichung trägt einen Grund: `kein_ist` (keine Tageszeile oder kein PV-Schlüssel), `ohne_tagesvergleich`
(Mitternachtsbündel mit einer Stunde mit Sonne des Vortags in der Lücke — Fachregel PR-2 — oder verworfene PV), `keine_prognose` (die Quelle nennt zum Stand keinen Wert), `nicht_in_allen_zeilen`
(eine Zeile der Prognosegüte hat an dem Tag keinen Wert — der Tag ist kein gemeinsamer Tag).

**Wetterlage eines Tages** (`services/wetter/utils.py::klassifiziere_tag`; Einteilung wie die Stratifizierung): die Klasse
(klar · diffus · wechselhaft), die `klassifiziere_stunde` den meisten Stunden des Tages mit Strahlung
(`globalstrahlung_wm2 > 0` im Tagesprofil) gibt; Gleichstand zweier Klassen ⇒ wechselhaft; ohne klassifizierte Stunde
`ohne_wetter`. Je Lage und je Monat dieselben Tabellen («Prognosegüte» bzw. «Quellen-Vergleich», §4.1f), gezählt über
die Teilmenge der gemeinsamen Tage der jeweiligen Tabelle.

**7-Tage-Vergleich** (Block «Tages-/Stundenprofil», `PrognoseVergleichTabellen.tsx`): die zurückliegenden Tage lesen
`GET /prognosen/{id}/guete?tage=7&stand=vortag` (`tage_liste[]` mit Ertrag, Wert je Quelle, `wetter_symbol`,
`temperatur_max_c`, alle aus vorhandenen Lesestellen), nicht mehr die entfallenen Felder der Prognose-Route; ein Tag ohne
PV-Messwert zeigt beim Ertrag «—», gemessene 0 kWh stehen als 0,0. Die kommenden Tage kommen aus der Prognose-Route (§4.1c).

**«staende»:** je gezählter Quelle die Stände mit Zieltag = `tag` (Stand-Tag Vortag oder Tag), Stunde und kWh; dazu
`ist_kwh` (gemessenes Ist, §4.1f) mit `ist_grund` `kein_ist` oder `heute_laeuft` (für den heutigen Tag gibt es kein
Tages-Ist) und `tagesvergleich` (der Tag steht nicht in `tage_ohne_tagesvergleich`). Dazu der **Treffer-Bereich** um
das Ist (Stufe C5, 12.12.2026), aus derselben Regel wie «Treffer» (§4.1f) — Layer
`core/berechnungen/prognose_genauigkeit.py::treffer_bereich_kwh`, die auch `ist_treffer` und `kalender_tag` über
`treffer_toleranz_kwh` lesen:

```
Toleranz           = max(0,25 × I; 1,0 kWh)          (treffer_toleranz_kwh)
treffer_unten_kwh  = I − Toleranz                    (ungerundet wie ist_kwh; bei I < 1 kWh unter 0)
treffer_oben_kwh   = I + Toleranz
beide null, wenn ist_kwh null ist oder der Tag keinen Tagesvergleich hat (die Güte zählt ihn nicht)
```

Das Diagramm «Stände eines Tages» zeichnet den Bereich als Band um die Ist-Linie; es rechnet ihn nicht selbst.

**«heute»:** der Kopf trägt die Zahlen der Live-Sicht (`GET /api/live/{id}/wetter`) desselben Aufrufs — Prognose heute,
Erwartet heute, Rest heute, Nachführ-Faktor, Spanne (§4.1g), Lage-Satz — und den Stand «Morgen» der Quelle der Seite
(§4.1d). «Bis jetzt» steht zweimal: `bis_jetzt_kwh` wie die Live-Sicht (ohne Messgrenze 0,0), `bis_jetzt_gemessen_kwh`
das Ist bis zur Messgrenze des Kanons, **leer**, solange es keine Messgrenze gibt. `spanne_bezug` sagt, worauf sich die
Spanne bezieht: «der letzten 90 Tage» (eedc) oder «von der Quelle»; die Route sagt über den heutigen Tag nichts aus. Der
Tagesverlauf je Backward-Slot: Ist bis zur Messgrenze (leer in einer gebündelten Stunde und am Tag der älteren Tagesart
mit lieferndem sonstigem Erzeuger, `ohne_pv_stunden`), Prognose der Quelle der Seite (eedc: `pv_ertrag_kw`, sonst
`pv_ml_prognose_kw` der Live-Sicht), Erwartung nach der Messgrenze (Prognose × Nachführ-Faktor, `slots_nachgefuehrt`),
Profil des Stands «Morgen», Band der Spanne. Die nächsten drei Tage: der Wert der Quelle der Seite, wo sie so weit reicht,
sonst eedc (`rueckfall`). Weitere gezählte Quellen erscheinen mit ihrem letzten Stand des Tages mit Stundenprofil.
Nebenwirkung wie die Live-Sicht: der erste Aufruf des Tages schreibt die Tagesprognose (dieselbe erste Schreibung).

**«steuern»:** ein Sensor-Lauf der Anlage wie der REST-Export (`calculate_anlage_sensors`, dann die Geräte in der Reihenfolge
der Geräte mit der Verteilung der Geräte-Fenster, `ha_export/sensoren.py::geraete_sensoren_der_anlage`); jeder Wert ist der
Export-Sensor (Schlüssel, Name, gerundeter Wert, Einheit, Attribute) — Speicher (SoC, voll; voll um, leer um, reicht bis
Mitternacht), Überschuss (heute, letzte Stunde, verfügbar; Prognose heute, bestes Fenster ab), Abweichung (Prozent,
auffällig) und je Gerät die Fenster mit Kosten und Ersparnis aus ihren Attributen. `modell` nennt das Verbrauchsmodell des
Werts: A = 7-Tage-Profil der Live-Kachel, B = 8-Wochen-Profil der Speicher-Simulation, leer = gemessen.
`an_home_assistant` = MQTT-Export an und der Sensor nicht abgewählt. Dazu der Überschuss vor dem Auto und «nichts zu
verschieben» (§4.1h) aus demselben Lauf; das Kühlfenster trägt keine Ersparnis in Cent und zählt dort nicht.

### 4.1j Sonnenbahn und Korrekturprofil (Stufe und Faktor je Stunde)

Sichtbar in *Auswertungen → Prognose*, eigener Block «Sonnenbahn und Korrekturprofil» nach «Prognosegüte» (Park-Kennung
`card:heatmap`); Route `GET /api/korrekturprofil/{anlage_id}/sonnenbahn` (`api/routes/korrekturprofil.py::sonnenbahn_endpoint`,
Antwort aus `services/korrekturprofil_sonnenbahn.py::sonnenbahn_der_anlage`). **Keine neue Größe:** der Block zeigt, womit die
eedc-Prognose rechnet; er rechnet nichts nach.

**Stufe und Faktor je Stunde — ein Feld des Kanons, kein zweiter Nachschlag.** Die Kaskade läuft für alle 24 Slots eines Tages in
`korrekturprofil_lookup.korrektur_je_stunde_fuer_tag` (Ergebnis je Slot `StundenKorrektur`: Wetterklasse und Treffer mit Stufe, Feld,
Stunden bzw. Tagen). `korrekturfaktoren_fuer_tag` ruft sie und liefert wie bisher die 24 Faktoren — als `Tagesfaktoren` (eine Liste mit
dem Anhang `je_stunde`), damit das Patch-Ziel der Tests und des Golden Master «prognose-kanon» bleibt. Der Kanon
(`prognose_kanon._korrigierter_tag`) bildet daraus das Feld `KanonTag.korrektur_je_slot` (`SlotKorrektur` je Slot):

```
faktor_kaskade(Slot) = slot_faktor(Treffer.faktor, Rückfall)        core/berechnungen/prognose_korrektur.slot_faktor —
                                                                   dieselbe Auswahl, mit der korrigiere_tagesprofil rechnet
Rückfall             = Lernfaktor gekappt, sonst Lernfaktor          (services/lernfaktor.py; ohne beide: 1,0)
faktor(Slot)         = 1,0, wenn die Korrektur ausgesetzt ist (§4.1c «Korrektur nur, wenn sie hilft»), sonst faktor_kaskade
stufe(Slot)          = Stufe des Treffers: sonnenstand_wetter (≥ 10 Stunden im Feld) · stunde (Monat × Stunde, ≥ 50 Stunden
                       im Monat) · sonnenstand (≥ 15) · skalar (≥ 7 Tage); ohne Treffer «rueckfall» bzw. «ohne»
```

Die Reihenfolge der Kaskade und ihre Schwellen stehen in `korrekturprofil_lookup` (`MIN_DATENPUNKTE_SONNENSTAND_WETTER`,
`MIN_STUNDEN_STUNDE_SAISONBIN`, `MIN_DATENPUNKTE_SONNENSTAND`, `MIN_TAGE_SKALAR`); die Route liest sie von dort. Bitgleich: Tageswert,
Stundenprofil und Kaskaden-Reihe des Kanons sind unverändert (Golden Master «prognose-kanon», «live-wetter», «ha-export-anlage»,
«prognosen-vergleich» vor und nach dem Bau gleich). Kalt ruft die Route den Kanon wie jeder Kanon-Leser (Wetter-Abruf über den
Zwischenspeicher), warm keinen.

**Sonnenstand — welche Rechnung wo.** Alle Lagen kommen aus `services/wetter/solar_position.py`:

```
Felder des Profils, Nachschlag je Slot  solar_position_lokal(lat, lon, Datum, Stunde) — Slot-Mitte (Energie [h−1, h), Zeitpunkt
                                        h − 0:30 in der Zone aus dem Längengrad, infer_timezone(lon)), wie Aggregator und Lookup
Faktor-Marken der Stunden von heute     dieselbe Slot-Mitte (heute_stunden) — die Marke steht dort, wo der Lookup nachschlug
Bahn heute und Vergleichsbahnen         solar_position(lat, lon, UTC-Zeitpunkt) alle 10 Minuten, dazu der Punkt, an dem die
                                        Bahn 0° kreuzt; Vergleich 21.6. · 20.3. · 21.12. des laufenden Jahres
Stundenpunkte der Bahn, Sonne jetzt     volle Stunden in der Zeitzone des Prozesses (wie Home Assistant, prozess_zeitzone)
```

In der MEZ-Zone ist die Uhr von Bahn und Marken dieselbe. Die Achse ist die Himmelsrichtung (Azimut, Nord 0°, Ost 90°), gewickelt
um Süd (Nordhalbkugel) bzw. Nord (Südhalbkugel) — eine Einheitenumrechnung. **Horizontprofil** (`anlagen.horizont_daten`, PVGIS
oder eigene Datei): n Höhen, gelesen wie PVGIS die Liste liest — gleichmäßig über 360°, beginnend bei Nord, im Uhrzeigersinn,
dazwischen linear (`horizont_profil.richtungen`: Richtung_i = i × 360 / n). **Eine Stelle für Lesart, Senden und Einlesen:**
`services/horizont_profil.py`. `wirksame_werte` lässt bei der alten 49er-Antwort von PVGIS (Abruf bis 12.12.2026, erster =
letzter Punkt = Nord) den doppelten Endpunkt weg — beim Senden (`userhorizon_param`: PVcalc, seriescalc der Kappung, Optimum),
in der Status-Antwort und an der Sonnenbahn; gespeichert bleibt die Liste unverändert. Seit 12.12.2026 speichert eedc nur
48 Werte (7,5°, Abruf und jede Datei in diesem Raster) oder 360 Werte (1°, jede andere Datei linear umgerechnet, mit Schluss
über Nord). `lies_datei` liest «Azimut Höhe» ab Nord, eine Höhe je Zeile (Upload-Format von PVGIS) und die Horizont-Ausgabe
von PVGIS (Achse 0 = Süd: «0 = S» im Text oder sechs Spalten −180 … 180; JSON `outputs.horizon_profile`; Umrechnung
`(A + 180) mod 360`); Mehrdeutiges (Richtungen unter 0° ohne PVGIS-Achse, nicht aufsteigend, «Zahl,Ziffer» ohne Semikolon,
`.hor`) wird abgelehnt. Ein alter Upload (jede Länge außer 48, 360 und der alten 49er-Antwort) ist der Daten-Checker-Befund
`horizontprofil_alte_datei`. **PV-Flächen** aus `pv_orientation.erzeuger_abrufe` je aktivem Erzeuger von heute (Ost-West als zwei Hälften, wie der Kanon sie abruft);
ohne gepflegte Ausrichtung keine Marke, gerechnet wird mit Süd.

**Felder:** je Feld (10° Richtung × 10° Höhe, Wetterklasse) Faktor und Stunden aus `korrekturprofile`; «wirkt» = Stunden ≥ Schwelle
der Stufe. Die Saison-Tafel (Monat × Stunde) steht nur in der Tabelle; im Diagramm steht diese Stufe als Faktor über den Stunden von
heute. **Grenzen:** keine Verschattungs-Rechnung, keine Ertragsaussage; die Faktoren sind auf 0,5 … 1,3 begrenzt (`an_grenze`);
Südhalbkugel und hohe Breiten stürzen nicht ab, bekommen aber keinen eigenen Aufbau. Tests: `tests/test_korrekturprofil_sonnenbahn.py`,
`tests/test_eedc_prognose_kaskade.py::test_sonnenbahn_stufe_und_faktor_je_slot_wie_gerechnet`.

### 4.2 Langfrist-Prognose (12 Monate)

**Endpoint:** `GET /api/aussichten/langfristig/{anlage_id}`

Die Kachel «Spez. Ertrag (Prognose)» (Cockpit → Aussicht) liest `spezifischer_ertrag_zeitraum_kwh_kwp` = Jahresprognose ÷ kWp
(`kennzahlen.spezifischer_ertrag_kwh_kwp`; seit Päckchen Z-Client, vorher im Client).

```
PVGIS_kWh     = PVGISPrognose.monatswerte[monat].e_m
                (Fallback: TMY * kWp * 0.85)

Monat_PR      = Ø(IST / SOLL) für diesen Monat aus historischen Daten
Gesamt_PR     = Ø(alle monatlichen Performance Ratios)

Trend_kWh     = PVGIS_kWh * Monat_PR
Konfidenz_Min = Trend_kWh * 0.85    (15% Band)
Konfidenz_Max = Trend_kWh * 1.15

Trend-Richtung:
    > 1.05 → "positiv"
    < 0.95 → "negativ"
    sonst  → "stabil"
```

### 4.3 Trend-Analyse & Degradation

**Endpoint:** `GET /api/aussichten/trend/{anlage_id}`

#### Degradation (2 Strategien)

**Primär: Vollständige Jahre (12 Monate)**
```
Wenn >= 2 vollständige Jahre vorhanden:
    Änderung = (Letztes_Jahr_kWh - Erstes_Jahr_kWh) / Erstes_Jahr_kWh * 100
    Degradation = Änderung / Anzahl_Jahre
```

**Fallback: TMY-Ergänzung (>= 6 Monate pro Jahr)**
```
Wenn >= 2 Jahre mit jeweils >= 6 Monaten Daten:
    1. Performance-Ratio aus vorhandenen Monaten berechnen
    2. Fehlende Monate mit TMY * PR ergänzen
    3. Degradation aus ergänzten Jahreswerten ableiten
```

**Kappung und Zuverlässigkeit** (`api/routes/aussichten/trend.py::_degradation_kappen`, beide Strategien)
```
Degradation > 0 (Ertrag gestiegen)  ⇒  Degradation = 0,0
                                        Hinweis + „Ertragssteigerung durch Wetterschwankungen, keine messbare Degradation"
Datenjahre = vollständige Jahre (Primär) | ergänzte Jahre (TMY-Fallback)
Datenjahre ≥ 3  ⇒  degradation_zuverlaessig = true
sonst           ⇒  false, Hinweis + „Wert mit Vorsicht interpretieren (min. 3 Jahre empfohlen)"
```
Eine Ertragssteigerung ist physikalisch keine negative Degradation, sondern Wetter — deshalb 0 statt eines positiven Werts.

### 4.4 Finanz-Prognose & Amortisation

**Endpoint:** `GET /api/aussichten/finanzen/{anlage_id}`

#### Bisherige Erträge (historisch)

```
Bisherige_Erträge = Σ(Einspeisung * Vergütung / 100)         (PV)
                  + Σ(Eigenverbrauch * Netzbezug_Preis / 100)  (EV)
                  + WP_Ersparnis                                 (vs. Alternative)
                  + E-Auto_Ersparnis                             (vs. Benzin)
                  + BKW_Ersparnis                                (Eigenverbrauch)
                  + Sonstige_Netto                               (alle Investitionstypen)
```

#### WP-Ersparnis (historisch, in Finanzen)

```
Je Wärmepumpe, die eine Heizung ersetzt (N-88: Energieträger „keiner" bringt nichts ein), je Monat:
    Wärme         = waerme_gesamt_kwh(waerme_kwh, Heizwärme, Warmwasser)      # D1, §3.5 (N-391/N-398/N-379)
    Strom         = WP-Strom − Kühlstrom (modus_strom_zeile: Kühl-Zähler, sonst abgeleitet)   # Kühlen ersetzt keine Heizung
    Wärme ≤ 0             ⇒  der Monat zählt nicht — weder Stromkosten noch Zwölftel (N-670: Standby;
                             N-806: Strom und Wärme 0 bzw. nicht erfasst, wie die Gerätezeile 0 €)
    Strom ≤ 0 (vor dem Kühl-Abzug) ⇒  der Monat zählt nicht — Wärme ohne gemessenen Strom: keine Gerätezeile (H-2),
                             keine Ersparnis, kein Zwölftel (Fund-Päckchen A; bis 22.11.2026 Gas-Ersparnis + Zwölftel,
                             109,10 € bei 400 kWh); ebenso der Export-Sensor je Gerät (`investition_sensoren.py`)
    Gas_Preis     = Monatsdaten.gaspreis_cent_kwh                  # Monatswert, wenn gepflegt (#141)
                  ∨ Investition.parameter.alter_preis_cent_kwh     # sonst der Wert an der WP
                  ∨ 12 ct                                          # sonst die Vorgabe (PARAM_WAERMEPUMPE_DEFAULTS = GASPREIS_DEFAULT_CENT)
    Gas_Kosten    = Wärme / η_alt(Energieträger) * Gas_Preis / 100   # 0,90 Gas · 0,85 Öl · 1,0 Strom
    WP_Netzkosten = Strom * wp_preis_cent / 100                    # der GANZE Strom (SOLL S1b); Preis des Monats, §3.5b-V (N-663)
    Ersparnis     = Gas_Kosten - WP_Netzkosten
  + je Wärmepumpe: alternativ_zusatzkosten_jahr × gezählte Monate dieser WP / 12   # Zusatzkosten anteilig (#141, N-806)
```

> **Summe der Gerätezeilen (N-806):** Die Jahresformel liefert für mehrere Wärmepumpen dieselbe Summe wie ihre Einzelaufrufe
> (Aufteilung je Gerät in `finanz_zerlegung.py`, Rest 0) und wie die Gerätezeilen (`wp_ersparnis_zeile`). Bis 21.11.2026 stand
> der Zusatzkosten-Term hinter der Geräteschleife und zählte die Zusatzkosten **aller** Wärmepumpen über die **Vereinigung**
> ihrer Monate (zwei Geräte nacheinander, A Januar–Juni, B Juli–Dezember, je 600 €/Jahr: 1 466,65 statt 866,64 €), und ein
> Monat mit Strom und Wärme 0 zählte ein Zwölftel (55,19 € bei 662,28 €/Jahr statt 0 €). Anschaffungs- und Stilllegungsmonat
> zählen als volles Zwölftel (#447, s. §«Alternativ-Zusatzkosten (#141)»).

> **Der ganze WP-Strom trägt den Netztarif (SOLL Wärme/Klima S1b, N-459), ohne Abschlag für den PV-Anteil.** Der PV-Strom, den die Wärmepumpe verbraucht, ist auf der PV-Seite bereits als Eigenverbrauch gutgeschrieben — ihn hier ein zweites Mal abzuziehen zählte dieselbe Kilowattstunde doppelt (ADR-002/P9). Code: `core/berechnungen/alternativkosten.py::berechne_wp_alternativkosten_ersparnis` (Aussichten, ROI-Fortschritt, Jahres-Ersparnis des HA-Exports); Begründung und Zahlenbeispiel im Kasten zur Planungsformel in [§3.5](#35-wärmepumpe-einsparung).

> **Monats-Gaspreis (v3.21.0):** Ist `Monatsdaten.gaspreis_cent_kwh` gepflegt, gilt er Monat für Monat — ein Tarifwechsel ändert nicht rückwirkend die Historie. Ohne Eintrag gilt `alter_preis_cent_kwh` der Wärmepumpe, ohne beide die Vorgabe (12 ct, `GASPREIS_DEFAULT_CENT`). Pflege in der assistierten `MonatsdatenForm` (über `BEDINGTE_BASIS_FELDER` mit `bedingung_basis: hat_waermepumpe`) — in V4 der eine Erfassungsweg.
>
> **Rechenweg neben der Zahl:** Der Tooltip im Cockpit-Detailblock und im T-Konto zeigt den Rechenweg aus demselben Layer-Ergebnis — mit den anteiligen Zusatzkosten und dem herausgehaltenen Kühlstrom, wenn es sie gibt.
>
> **Kühlstrom (Entscheid E-B; B5/X-5):** Der Strom des Kühlbetriebs (`modus_strom_zeile`: Kühl-Zähler, sonst abgeleitet) bleibt aus dem Vergleich — Kühlen ersetzt keine Heizung. Dieselbe Regel gilt in der Monatsformel (`berechne_wp_ersparnis`) und in dieser Jahresformel (Aussichten, ROI, HA-Jahresersparnis, Vorjahresvergleich im Cockpit).

#### E-Auto-Ersparnis (historisch, in Finanzen)

```
Benzin_Kosten  = Σ_Monat km_m / 100 * Vergleich_L_100km * Benzinpreis_m   # Kraftstoffpreis des Monats ∨ Parameter ∨ 1,65 €/L (#260)
Strom_Kosten   = Heim-Netzladung * Netzbezug_Preis / 100
               + Heim-PV-Ladung  * EV_Preis        / 100                   # N-672: Preis der Eigenverbrauchs-Ersparnis des Monats
               + Kosten externer Ladung                                    # ohne die eines Autos im Monat ohne erfasste km
Ersparnis      = Benzin_Kosten - Strom_Kosten                              # nur Monate mit erfassten km (E-16/E-19)
```

Die *Cockpit-Übersicht* rechnet dieselbe Menge wie *Cockpit → Monat* und *Cockpit → Jahr*: die Externe Ladung eines
Plug-in-Hybrids in einem Monat ohne erfasste km zieht sie vom Pool ab (`extern_euro_der_ersparnis`, s. „Fahrzeugart" in §3.2).

#### Monatsprognose (zukünftig)

Für jeden Prognosemonat:
```
PV_kWh             = PVGIS_Monatswert (oder TMY * kWp * 0.85)
Basis_EV            = PV_kWh * Basis_EV_Quote   (historisch ermittelt, 15-70%)
Speicher_Beitrag    = Ø_Speicher_Entladung * PV_Faktor
V2H_Beitrag         = Ø_V2H_Entladung (konstant)
WP_PV_Anteil        = WP_Strom * PV_Anteil_gepflegt * sqrt(PV_Faktor) * Normierung

Eigenverbrauch      = min(Basis_EV + Speicher + V2H + WP_PV, PV_kWh)
Einspeisung         = PV_kWh - Eigenverbrauch
Netto_Ertrag        = Einspeisung * Vergütung/100 + Eigenverbrauch * Preis/100
```

WP saisonal gewichtet:
```
WP_SAISON_FAKTOREN = {Jan: 1.8, Feb: 1.6, Mär: 1.3, Apr: 0.8, Mai: 0.4, Jun: 0.2,
                      Jul: 0.2, Aug: 0.2, Sep: 0.4, Okt: 0.8, Nov: 1.3, Dez: 1.7}
WP_Strom_Monat = WP_Strom_Durchschnitt * Saison_Faktor

Normierung     = Σ_Monate(Saison_Faktor) / Σ_Monate(Saison_Faktor * sqrt(PV_Faktor))
```

> ⚠ **`WP_PV_Anteil` hat zwei Bestandteile, die leicht verwechselt werden.**
> `PV_Anteil_gepflegt` ist der am Gerät eingetragene *PV-Anteil (%)* (Vorgabe 30 %, wenn nie
> eingetragen; bei mehreren Wärmepumpen ihr Mittel). Ein **geleertes** Feld ist eine Rücknahme: es
> bleibt leer (N-572: das Formular belegt es nicht vor), und das Gerät fällt
> aus dem Mittel heraus. Der Beitrag **je Gerät** rechnet in diesem Fall weiter mit 30 %.
> `sqrt(PV_Faktor)` gibt der Größe ihre **Saisonform** — im Sommer steht mehr PV zur
> Verfügung —, und die `Normierung` über die **zwölf Kalendermonate** sorgt dafür, dass
> die Jahressumme trotz dieser Form genau dem gepflegten Anteil entspricht.
>
> ⚠ Diese Größe ist eine **Mengen**-Aussage und wirkt nur im Eigenverbrauchs-Modell der
> Prognose. Auf die **Kosten** der Wärmepumpe wirkt sie nicht — siehe den Kasten in
> [§3.5](#35-wärmepumpe-einsparung).

#### Amortisation

**SoT:** `core/berechnungen/amortisation.py::berechne_amortisations_fortschritt`
(Berechnungs-Layer, ADR-001) — dieselbe Formel speist die Kachel
„Amortisations-Fortschritt" in *Auswertungen → ROI*.

```
Investition          = Σ max(0, Anschaffung − Alternative)   # relevante Kosten, §3.6

Jahres_Netto_Ertrag  = PV_Einspeise_Erlös + EV_Ersparnis
                     + WP_Ersparnis + E-Auto_Ersparnis
                     + BKW_Ersparnis + Sonstige_Netto
                     - Betriebskosten_Jahr
                     [- USt_Eigenverbrauch]

ROI_Fortschritt (%)  = Bisherige_Erträge / Investition * 100
Amortisation_erreicht = Bisherige_Erträge >= Investition

Wenn nicht amortisiert:
    Rest_Betrag           = Investition - Bisherige_Erträge
    Monate_bis_Amort      = Rest_Betrag / (Jahres_Netto_Ertrag / 12)
    Prognose_Jahr         = Heute + Monate_bis_Amort
```

> **Der Fortschritt ist reine Messung** — `Jahres_Netto_Ertrag` geht ausschließlich in die
> Restlaufzeit ein. Ist er ≤ 0 (Anlaufjahr), gibt es keine Prognose statt einer geratenen;
> sind die relevanten Kosten 0, gibt es nichts zu amortisieren (0 %, nicht „fertig"). Der
> Fortschritt ist **nicht bei 100 % gedeckelt**: eine Anlage, die sich doppelt bezahlt gemacht
> hat, darf das sagen.

---

## 5. Tarif-System (Spezialtarife)

**Funktion:** `lade_tarife_fuer_anlage()` in `strompreise.py`

### Funktionsweise

1. Alle gültigen Tarife laden (`gueltig_ab <= heute` UND (`gueltig_bis IS NULL` ODER `gueltig_bis >= heute`))
2. Nach `verwendung` gruppieren (neuester zuerst)
3. Fallback-Kette:

```
waermepumpe → waermepumpe-Tarif || Tarif „Wärmepumpe und Wallbox (gemeinsamer Zähler)" || allgemein
wallbox     → wallbox-Tarif     || Tarif „Wärmepumpe und Wallbox (gemeinsamer Zähler)" || allgemein
allgemein   → allgemein-Tarif   || Vorgaben (unten)
```

### Verwendung in Berechnungen

| Komponente | Tarif-Key | Preis-Feld |
|-----------|-----------|-----------|
| PV Einspeisung/EV | `allgemein` | `einspeiseverguetung_cent_kwh`, `netzbezug_arbeitspreis_cent_kwh` |
| Wärmepumpe Strom | `waermepumpe` | `netzbezug_arbeitspreis_cent_kwh` |
| Wallbox/E-Auto Ladung | `wallbox` | `netzbezug_arbeitspreis_cent_kwh` |
| Grundpreis | `allgemein` + eigener `waermepumpe`/`wallbox`-Tarif (N-769, kein Rückfall) | `grundpreis_euro_monat` (Σ) |
| Stromrechnung, Anteil zum Komponenten-Tarif | eigener `waermepumpe`/`wallbox`-Tarif + gemessenes Feld „Netzbezug zum WP-/Wallbox-Tarif" (N-770/N-771) | `netzbezug_arbeitspreis_cent_kwh` der Komponente (Kaskade wie WP-Kosten bzw. Netzladung) |

### Hardcoded Defaults (wenn kein Tarif)

```text
Netzbezug_Preis    = NETZBEZUG_DEFAULT_CENT             (core/wirtschaftlichkeit_defaults.py)
Einspeisevergütung = EINSPEISEVERGUETUNG_DEFAULT_CENT
Grundpreis         = 0 EUR/Monat                        (ohne Tarif kein Grundpreis)
```

### Dynamischer Tarif / Monatlicher Ø-Strompreis

Für Nutzer mit dynamischem Stromtarif (z.B. Tibber, aWATTar) kann der tatsächliche monatliche Durchschnittspreis verwendet werden statt des festen Tarifpreises.

**Die Kaskade des Monatspreises** (`services/strompreis_aggregator.py::aufgeloester_monatspreis`):

```text
1. abgerechnet  Monatsdaten.netzbezug_durchschnittspreis_cent (aus deiner Rechnung)
2. gemessen     Ø der mitgeschriebenen Stundenpreise, verbrauchsgewichtet
3. zeitfenster  bei HT/NT der über den Netzbezug gewichtete Tarifpreis
4. stamm        Strompreis.netzbezug_arbeitspreis_cent_kwh
```

**Wann das Feld „Ø Strompreis" erscheint** (`services/vorschlag_vorgabe.py`, `services/tarifwechsel.py`): bei dynamischem
Tarif und bei Zeitfenstern (Tarif zum Monatsersten), in einem Monat mit **Tarifwechsel** — nach dem Monatsersten beginnt ein
Standard-Tarif mit anderem Preis — und immer dann, wenn der Monat schon einen Ø trägt. Der Tarif eines Monats bleibt der zum
Monatsersten (ADR-002/P8); im Wechselmonat bringt erst der eingetragene Ø den Mischpreis, für den Monat und seine Tage.

**Vorschlag „nach Tagen gewichtet"** im Wechselmonat (`core/berechnungen/tarifwechsel.py`):

```text
Ø = Σ (Netzbezug des Tages × Arbeitspreis des am Tag gültigen Standard-Tarifs) / Σ Netzbezug der Tage
```

Er wird nur angeboten, nie vorausgefüllt, und nur, wenn jeder Tag des Monats einen Netzbezug trägt und alle beteiligten
Tarife Festpreise sind (dynamisch und Zeitfenster haben keinen einen Tagespreis). Mit eigenem Wärmepumpen- oder Wallbox-Tarif
gibt es keinen Vorschlag: der Bezug am Hauszähler enthält dann Strom, der zu einem anderen Preis abgerechnet wird. Ohne
eingetragenen Ø nennt der Daten-Checker den Monat (`tarifwechsel_im_monat`).

Jede gelieferte Zahl trägt ihre **Herkunft** (`netzbezug_preis_herkunft`) und bei
Stufe 2 zusätzlich die **Abdeckung** — ein Ø aus 40 % der Stunden hat dieselbe
Herkunft wie einer aus 98 %, aber nicht dieselbe Belastbarkeit.

> **Die Tages- und Stundenebene rechnet mit ihren eigenen Preisen.** Ein abgerechneter Monatswert ist die Wahrheit über
> **den Monat**; er ist keine Aussage über einen einzelnen Tag. Wo Stundenpreise mitgeschrieben sind, bildet eedc die
> Tageskosten deshalb als **Summe der Stunden-Kosten** (Preis der Stunde × Menge der Stunde) und den Tages-Ø als deren
> Quotienten — nicht als Tagesmenge × Monatspreis.
>
> Die Slot-Kaskade lautet: **gemessener Stundenpreis → abgerechneter Monats-Ø
> (über den Monat verteilt) → Vertragspreis → kein Wert.** Bei Festpreis und
> Zeitfenstern ist der Stundenpreis aus dem Vertrag *ableitbar*.
>
> ⚠ **Folge:** Σ der Tageskosten kann vom abgerechneten Monatsbetrag
> **abweichen**. Das ist gewollt — die Messung sagt, *wann* das Geld angefallen
> ist, und wird nicht auf die Abrechnung skaliert. Eine große Abweichung ist
> umgekehrt ein Hinweis: entweder ist die Stundenerfassung lückenhaft oder der
> eingetragene Abrechnungswert falsch.

**Konfiguration:**

- In der [Datenquellen-Zuordnung](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung) kann ein HA-Sensor (oder MQTT-Topic) für das Feld `strompreis` zugeordnet werden
- Im [Monatsdaten-Formular](HANDBUCH_EINSTELLUNGEN.md#51-monatsdaten--monatsabschluss) wird der Ø-Preis als Vorschlag angezeigt und ist dort manuell editierbar

> **Der Jahres-Ø ist mengengewichtet.** Die Jahres-/Gesamt-Kachel „Ø-Preis Netz" (und ebenso die Ø-Einspeisevergütung) rechnet `Σ(Preis_Monat × Menge_Monat) / Σ Menge_Monat` — nicht das arithmetische Mittel der Monatspreise. Gewichtet wird der **effektive** Monatspreis — das Ergebnis der vollen Kaskade des Monats (abgerechneter Ø → gemessene Stundenpreise → Zeittarif HT/NT → Tarif-Arbeitspreis), also genau der Preis, den die Monatskachel zeigt und mit dem der Monat seine Kosten rechnet. Die Faltung überspringt keine Stufe der Kette (N-680) — sonst passte der Jahres-Ø nicht zur Kostenzeile derselben Kachel, und ein Jahr mit dynamischem Tarif fiele auf den Referenzpreis zurück, obwohl die Kosten darunter mit dem Stundenpreis gerechnet sind. Monate ohne Menge fallen aus Zähler und Nenner; gibt es im Zeitraum überhaupt keine Menge, bleibt das arithmetische Mittel als Rückfall stehen, statt die Kachel zu leeren. **Ohne die Gewichtung passte der Kopfwert nicht zu den kWh und Euro darunter** — ein teurer Winter- und ein billiger Sommermonat wögen gleich viel.

---

## 6. Investitionstyp-spezifische Berechnungen (ROI-Dashboard)

**Endpoint:** `GET /api/investitionen/roi/{anlage_id}`

### PV-System-Gruppierung (3-Pass)

```
Pass 1: Trägergeräte registrieren → pv_systeme[traeger_id]: jeder Wechselrichter und jedes Balkonkraftwerk,
        an dem ein PV-Modul oder Speicher hängt (F-33, #381; ein BKW ohne Kinder bleibt standalone)
Pass 2: PV-Module und Speicher via parent_investition_id dem Träger zuordnen (Speicher am Träger = DC-gekoppelt);
        ein PV-Modul ohne Träger → orphan_pv_module (eigene Zeile „ohne WR")
Pass 3: Verbleibende Investitionen (AC-Speicher, BKW ohne Kinder, E-Auto, Wärmepumpe, Wallbox, Sonstiges) → standalone

PV-Einsparung wird proportional nach kWp auf Module verteilt:
    Modul_Einsparung = Gesamt_PV_Einsparung * (Modul_kWp / Gesamt_kWp)
```

> **Der Eigenverbrauch der PV-System-Zeile kommt aus den Monats-Fakten (N-723).** Je Monat der
> Anlagen-Eigenverbrauch wie im Cockpit (`kennzahlen.eigenverbrauch_kwh`: Erzeugung hinter dem Zähler **inklusive**
> sonstiger Erzeuger, abzüglich Abgabe an Dritte, Speicher nach der Bilanzformel) **minus** der Anteil der
> Balkonkraftwerke (`bkw_eigenverbrauch_anteil`, dieselbe Zahl wie im BKW-Hub) — das Balkonkraftwerk hat seine eigene
> ROI-Zeile (ADR-002/P9). Dann ohne die bewertbaren Wandlungsverluste (P15) und hochgerechnet wie die Mengen; PV-Zeile +
> Speicher-Zeile ergeben die Cockpit-Ersparnis. ⚑ Nicht abgezogen ist die V2H-Rückspeisung, die zusätzlich parametrisch in der
> E-Auto-Zeile steht.

#### Speicher-Anteil aus dem PV-Topf (F-37, seit v4.0.20)

Der PV-Topf (`Eigenverbrauch × Strompreis + Einspeisung × Vergütung`) enthält schon alles, was durch einen Speicher
lief — was in den Akku ging und wieder heraus, wurde nicht eingespeist. Deshalb bekommt jeder Speicher seinen PV-Anteil
**aus** dem Topf, nicht daneben (Zerlegung statt Addition, dieselbe Doktrin wie `aussichten/finanz_zerlegung.py`):

```
Speicher_PV_€   = Σ pv_anteil_euro      aller Speicher der Anlage   (`_speicher_roi`, IST- oder Prognose-Modus)
Speicher_CO2_kg = Σ co2_einsparung_kg   aller Speicher der Anlage
PV_Topf_€'      = max(0, PV_Topf_€  − Speicher_PV_€)
PV_CO2_kg'      = max(0, PV_CO2_kg  − Speicher_CO2_kg)
Modul_Einsparung = PV_Topf_€' · (Modul_kWp / Gesamt_kWp)          (Gesamt_kWp inkl. Module ohne Träger)
```

| Feld | Quelle |
|------|--------|
| `pv_anteil_euro` | `berechne_speicher_ersparnis` — nur der PV-Anteil; der **Netz-Anteil** (Arbitrage) steckt nicht im Eigenverbrauch und wird nicht gekürzt |
| Speicher | **alle** Speicher der Anlage — DC am Träger (Systemzeile) und eigenständige AC-Speicher (eigene Zeile), die Kürzung steht vor beiden |
| `Modul_kWp` | `get_pv_kwp` (ADR-002/P3-a); ein Modul ohne Nennleistung bekommt 0 € und 0 kg |

Die Klemmung bei 0 greift bei dünner oder widersprüchlicher Datenlage, wenn der zugerechnete Speicher-Anteil über der
ganzen PV-Ersparnis liegt: die Module stehen dann mit 0 statt einer negativen Zeile, und die Summe der Zeilen liegt nicht
über der physikalischen Menge.
Code: `api/routes/investitionen/roi_pv.py::_f37_speicher_aus_pv_topf`
(Phase von `pv_systeme_zeilen`, RF-43). Gesichert durch `test_roi_summe_symmetrie_f37.py`.

### Hochrechnung bei unvollständigen Jahren

```
Wenn weniger als 12 Monate Daten:
    1. Versuche PVGIS-gewichtete Hochrechnung:
       Faktor = PVGIS_Jahressumme / PVGIS_Summe_vorhandene_Monate
    2. Fallback: Lineare Hochrechnung:
       Faktor = 12 / Anzahl_Monate
```

**Nur Monate mit erfasstem Netz (Etappe 1, Lauf 13, Harte Regel Nr. 6).** Mengen, Monatszahl und PVGIS-Gewicht der
PV-Zeilen lesen dieselben Monate: die, in denen der Monat eine Monatsdaten-Zeile hat und Einspeisung wie Netzbezug erfasst
sind (`MonatsFakt.meta.netz_erfasst`; eine 0 ohne Herkunft gilt als nicht erfasst, N-734). Ein Monat ohne erfasstes Netz
geht weder mit 0 in die Mengen noch in die Monatszahl; der Hinweis «… aus N Monaten» nennt diese Zahl, ohne einen solchen
Monat steht «Keine Monatsdaten» wie bisher. Vorher zählte die Monatszahl die Monatsdaten-Zeilen, die Mengen aber jeden
Monats-Fakt — ein Monat mit Fakten ohne Monatsdaten-Zeile oder mit nicht erfasstem Netz trug seine Erzeugung bei, ohne
gezählt zu werden. Code: `api/routes/investitionen/roi_pv.py` (`_netz_erfasste_monate`, `_jahreswerte_einzeljahr`,
`_jahreswerte_durchschnitt`). Leser: *Auswertungen → ROI* (PV-Zeilen) und der PDF-Finanzbericht (`get_roi_dashboard`);
die USt-Hochrechnung folgt den PV-Zeilen. Eigene Hochrechnungen mit eigener Regel haben die Aussichten
(`finanz_eingaenge.py`) und der HA-Export.

---

## 6b. Energieprofil-Berechnungen (Tages-Aggregation)

**Service:** `services/energie_profil_service.py`, `services/sensor_snapshot_service.py`
**Trigger:** Scheduler stündlich `:05` (Snapshot) und `:55` (Live-Preview), täglich 00:15 (Vortag-Aggregation) + Monatsabschluss (Backfill + Rollup)

### Snapshot-basierte Architektur (ab v3.19.0, #135)

Stunden-kWh entstehen als **Differenz kumulativer Zähler-Snapshots**, nicht aus integrierten Leistungs-Samples — analog zum HA Energy Dashboard.

```
1. Stündlicher Snapshot-Job (Cron :05) schreibt pro Anlage und gemapptem
   kWh-Sensor den aktuellen Zählerstand in die Tabelle `sensor_snapshots`.
   Quellen: HA Long-Term Statistics (Add-on)
            oder MQTT-Energy-Snapshots (Standalone/Docker).
2. :55-Live-Preview (v3.21.0) schreibt zum Stundenende einen Zählerstand
   für die anstehende volle Stunde — laufende Stunde sofort sichtbar
   statt erst um (h+1):05.
3. Tagesaggregation (00:15) bildet Differenzen: kWh[h] = snap[h] - snap[h-1]
   für h = 0..23 (Snapshot-Range -1..23, damit Slot 0 aus Vortag-23:00 fließt).
```

**Lücke zwischen zwei Zählerständen (N-817, Entscheid Gernot 22./23.11.2026 — wie HA):**

Fehlt ein Stand (Scheduler-Ausfall, eedc aus oder nach einem Neustart noch ohne MQTT-Stand, HA-Statistics-Timeout), bleiben die Stunden ohne Stand leer («—»,
nicht 0); die Menge der Lücke steht in der **ersten Stunde danach** als Bündel mit Spanne `n` (Stunden seit dem letzten Stand
davor) — wie im HA-Energie-Dashboard, wie am Fensterbeginn (T3, `letzter_stand_vor`) und wie der Kanal-Pfad:

```
Slot h (Stand bei h vorhanden) = stand[h] − letzter Stand davor (im Fenster oder davor, T3);  n = Stunden zwischen beiden
                                                                                      (R2: n = 1 bei Menge 0)
Slots zwischen den beiden Ständen = leer
Tageswert = Σ Slots (die Randstände trägt das Bündel; unverändert gegenüber der früheren Füllung)
```

Drei Stellen mit derselben Bündel-Regel: `snapshot/aggregator.py::slots_aus_staenden` (mit T3-Anker und Spanne `n`;
Schreibweg `snapshot_tagestabelle` der Bestandstage von Standalone-/MQTT-Anlagen und der MQTT-Felder neben HA-Feldern, F2),
`snapshot/stunden_leser.lade_stundenformen` (Stundenform je Zähler für den Wärme-Verlauf, beim Lesen) und
`snapshot/aggregator._counter_slots` (WP-Zähler Starts/Betriebsstunden, F6) — die beiden letzten mit Anker nur im Fenster,
ohne `letzter_stand_vor` und ohne Spanne. Das Bündel geht in Überschuss/Defizit/Direktverbrauch über die Fenster-Rechnung
(`tagesbilanz.py`, N-799 E-4, `stundenpaarung`) — nur bei gleichem `n` auf den Bilanz-Achsen, PV und Verbrauch über 0,1 kWh
und getrennten Speicher-Richtungen; mit einem Speicher, der am Bestandstag nur als Saldo `batterie_kw` steht, «—» (nicht
bestimmbar, `URSACHE_SALDIERT`); bei PV bis 0,1 kWh (Lücke in der Nacht) gepaart wie eine Stunde, ohne Kennzeichen. Der
Daten-Checker nennt den Tag unter «Stunden ohne Stundenwerte», wenn er ein Kennzeichen trägt (`erfassung_stillstand`,
`stundenpaarung` Fenster oder nicht rechenbar — gemessen am Bestandstag einer MQTT-Welt,
`golden-master/funde-f-2026-11-23/test_mess_f1_mqtt_luecke.py`: Lücke 08:00–13:00, Bündel PV 10,0 / Einspeisung 5,0 / Netzbezug
2,5 kWh, n = 5, Tag 48,0 / 24,0 / 12,0 vorher wie nachher). Die Leser, die Stunde gegen Stunde stellen, lassen das Bündel
über seine Spanne aus (`spannen.zeile_gebuendelt`/`verbrauch_gebuendelt`, dieselbe Regel wie nach einer Lücke in HA) —
gemessen am Bestandstag derselben Welt (Nachtrag F, N2, `test_mess_n2_buendel_leser.py`): keine Heatmap-Zelle der Stunde
12–13 Uhr, PV-Spitze des Monats 2,0 kW (das Bündel trägt 10,0), Netzbezug-/Einspeise-Spitzen ohne diese Stunde, Tagesprofil 12 Uhr 2,0 /
1,5 kW, Korrekturprofil und Verbrauchsprognose/-profil überspringen die Zeile. Über eine Fortsetzungs-Naht (B-3) trägt das Bündel 0 (nur der
neue Abschnitt, wie bisher). **Bis 23.11.2026** füllte `_fill_gaps_linear` (#145, v3.20.0) die Stände dazwischen linear —
Stundenmengen, die keine Quelle führt. **Gespeicherte Stunden vergangener Tage bleiben**, wie sie sind (keine Migration);
sie ändern sich erst, wenn der Tag neu gebildet wird (Werkbank, Self-Healing). Der Wärme-Verlauf, der beim Lesen bildet, zeigt
die Regel sofort für alle Tage — die Betriebsart- und Funktions-Formen immer, den Gesamtstrom nur, wenn seine Stände denselben
Tageswert ergeben wie die gespeicherte Spalte (H-F1, unten), sonst die gespeicherten Stunden. Ränder (kein Stand im Fenster davor in der Stundenform) werden nicht extrapoliert.
**Eine Sicht, eine Quelle für alle Formen des Tages (H-F1, Entscheid Master 23.11.2026):** der Wärme-Verlauf je Stunde bildet
an einem Tag ohne WP-Kanal-Deckung den Gesamtstrom je Slot aus denselben Ständen wie die Summanden-Formen
(`api/routes/energie_profil/waerme._gesamtstrom_aus_staenden`, Σ der Gesamt-Zähler der Beitragsschicht je an dem Tag
aktiver Wärmepumpe), wenn jedes Gerät solche Zähler mit Ständen hat und die Stände denselben Tageswert ergeben wie die
gespeicherte Zählerspalte (bis 0,05 kWh Rundung) — getauscht wird nur die Verteilung, nie die Menge (Kachel «Strom
verbraucht»); sonst bleibt die Zählerspalte der Stundenzeile. Ohne das stünde an einem
Tag, dessen gespeicherte Stunden noch eine andere Form tragen, der Rest *System/Standby* (`max(0, Gesamt − Heizen −
Warmwasser)` je Slot) aus zwei Quellen — gemessen GM energie-profil r28 «Prüfstand Wärme/Klima» nach N-817 ohne diese Regel:
08.04.2026 6,51 kWh.

**HA-Statistics-Toleranz (v3.20.0, #145):** **10 min**. Wenn die Zielstunde in HA-Statistics noch nicht vorhanden ist, schreibt der Job nichts (statt einen Nachbar-Wert zu liefern, der Slot N als 0 und Slot N+1 als 2-Stunden-Delta entstehen ließ). Der nächste `aggregate_day`-Lauf 15 Min später holt den Wert via Self-Healing nach.

**Restart-Recovery (v3.23.0):** Beim Scheduler-Start läuft `sensor_snapshot_startup_recovery()` im Hintergrund — holt für die letzten 6 Stunden je Anlage HA-Statistics-Snapshots (idempotent dank Upsert) plus für die laufende Stunde einen Live-Snapshot, anschließend `aggregate_today_all`.

**Tagesreset-Heuristik (v3.23.0):** HA-`utility_meter`-Sensoren mit täglichem Reset werfen um Mitternacht ein stark negatives Delta. Erkannt am Muster `s1 < 0.5 ∧ s0 > 0.5`, eedc nimmt dann `max(0, s1)` als Slot-0-Wert (Energie seit Reset, typ. ≈ 0 nachts). Bei untypischen negativen Deltas mitten am Tag bleibt es bei der Reset-Warnung.

**Phase D Cleanup (v3.21.0, #138):** Der Zähler-Snapshot-Pfad ist die einzige kWh-Quelle; einen W-Integration-Fallback und ein Feature-Flag gibt es nicht. Auf Anlagen ohne kumulative Zähler erscheinen Stunden-kWh-Felder als `NULL` statt geschätzter Werte.

### Backward-Slot-Konvention (ab v3.20.0, #144)

Alle Stundenzeilen des Energieprofils (`TagesEnergieProfil`) und die Prognose-Quellen folgen der
**Backward-Konvention**. Die Stunden eines **Kanal-Tags** (Tag, den der HA-Spiegel bzw. die eigene Summe für eine Gruppe
deckt) tragen seit HA-Bauform S4 ihren **Beginn** `[h, h+1)` wie HAs Statistik-Zeile (Kasten „Der Kanal-Stundentag"
unten); für die gespeicherten Stundenzeilen gilt weiter:

| Konvention | Slot N enthält Energie aus … |
|---|---|
| **Backward** (eedc, ab v3.20.0) | `[N-1, N)` — „die letzte Stunde". Slot 0 = Energie 23:00–24:00 des Vortags. |
| Forward (Strompreis, weiterhin) | `[N, N+1)` — „gilt ab jetzt". Industrieüblich für aWATTar/Tibber/EPEX. |

Industriestandard für Energie: HA Energy Dashboard, SolarEdge, SMA, Fronius, Tibber.

**Zuordnung auf Backward-Slots (v3.20.0):**
- `sensor_snapshot_service.get_hourly_kwh_by_category`: Delta `snap[h] − snap[h-1]` → Slot h.
- `solcast_service` (API + HA-Sensor): 30-Min-Buckets per `ceil(bucket_ende)` → richtigen Backward-Slot (API über `period_end`, HA-Sensor über `period_start` + 1 h, s. §4.1c). Ein Bucket am Tagesübergang `[23:00, 23:30)` heute landet damit in Slot 0 des **Folgetags**, nicht in Slot 0 von heute.
- Tagessummen und alle abgeleiteten Kennzahlen (Autarkie, PR, Lernfaktor) sind konventionsunabhängig.

#### Tageswerte: Zähler und Bezug aus einem Fenster

Aus der Backward-Konvention folgt eine zweite Regel, die **Tages**sichten betrifft: An einem **Bestandstag** deckt die
Σ der 24 Slots `[Vortag 23:00, Heute 23:00)` ab — ein Tagesgesamt per Zähler-Diff dagegen `[00:00, 24:00)`. An einem
**Kanal-Tag** deckt die Σ der 24 Stunden seit HA-Bauform S4 den Kalendertag `[00:00, 24:00)` — Bezug und Zähler-Diff
liegen dort im selben Fenster.
Beide Fenster sind 24 Stunden lang und meinen **verschiedene** 24 Stunden. Wer in *einer* Zeile eine
Teilmenge (einen Zähler) über einen Bezug stellt, muss beide im **selben** Fenster erheben, sonst ist
der Anteil keine Messung, sondern eine Rechnung über zwei Tage.

Welches Fenster gilt, entscheidet die **Herkunft des Bezugs** — nicht der Gerätetyp und nicht die
Gewohnheit. Die Tabelle steht als Code in `services/snapshot/boundary_range.py`
(`TAGESFENSTER_JE_TYP` / `tagesfenster_fuer`); sie gilt für **Bestandstage**. An einem **Kanal-Tag** ist der Bezug
(Bilanz-Ladung, Wallbox-Ladung, WP-Strom) der Kalendertag, und `tagesfenster_fuer(…, kanal_tag=True)` liefert für jeden
Typ `[00:00, 24:00)` (`for_day_total`) — dieselbe Regel N-444, angewandt auf den Bezug des Kanal-Tags (HA-Bauform S4):

| Gerätetyp | Bezug der Tageszeile | Fenster |
|---|---|---|
| Wärmepumpe | `TagesZusammenfassung.komponenten_kwh` | **bedingt**: im HA-Add-on Σ der LTS-Slots ⇒ `[Vortag 23:00, 23:00)`, im Snapshot-Pfad `[00:00, 24:00)` |
| Speicher | Σ der Ladung aus den Stundenzeilen (`batterie_kw`) | **immer** `[Vortag 23:00, 23:00)` |
| Wallbox / E-Auto | Σ der Ladeserien aus den Stundenzeilen (`komponenten`) | **immer** `[Vortag 23:00, 23:00)` |
| alles Übrige | kein Tages-Bezug hinterlegt | `[00:00, 24:00)` |

Der Leser je Tag ist `services/snapshot/aggregator.py::get_tagesdetail_kwh` (Phasen seit RF-72): `_fenster_je_typ` fragt
`tagesfenster_fuer` je Gerät, `_typ_summe` überspringt das E-Auto mit Wallbox-Parent oder mit deckender Wallbox (N-555,
`_wallbox_deckt`) und summiert je Ausgabe-Key über die Geräte des Typs, `_geraet_oder_innengeraete` liest Gerätefeld und
Innengerät-Kopien (Gerätefeld ODER Σ der Kopien, nie addiert), `_merke_grund`/`_gruende` führen den W-18-Grund (der
aussagekräftigste gewinnt; ein Grund nur für Keys ohne Wert). **Kanal vor Reihe** (Sensorwechsel S2, B-5): `_typ_summe` fragt je
Gerät die Feld-Auskunft `kanal/feld_leser.kanal_feldzeitraeume` über **dasselbe** Fenster; löst der eigene Kanal eines Zählers
(Gerätefeld oder Innengerät-Kopie) das Fenster voll auf, gilt sein Δ statt der Randstand-Differenz, und die Abdeckungs-Marke
entsteht aus seinem `gedeckt_von`/`gedeckt_bis` — Abschnitt «Kanal vor Reihe» unten. Proben: `test_rf71_tag_phasen.py`, `test_sensorwechsel_s2_kanal_vor_reihe.py`.

Betroffen sind die Detailwerte in *Cockpit → Tag*: die Netzladung des Speichers („davon aus dem Netz
(Arbitrage)") und die PV-/Netz-Anteile der E-Mobilität — Zähler und Bezug im selben Fenster, sonst fehlte die Ladung
zwischen 23 und 24 Uhr im einen Tag und tauchte im anderen auf. Die Wirkungsverluste kappen den Netz-Anteil auf 100 % (Layer
`speicher_bilanz.netzladung_anteil`, seit Päckchen BB im Backend; der Zähler ist
eine **Brutto**-Menge, der Bezug eine **Netto**-Menge — eine Stunde mit 2,0 kWh Netzladung und 1,5 kWh Entladung ergibt
netto 0,5 kWh); greift die Kappung, nennt der Formel-Tooltip der Zeile „Wirkungsverluste" den Grund
([ADR-002/P4](ADR-002-WURZELMUSTER.md)).

Monats-, Jahres- und Auswertungssichten sind **nicht** betroffen — sie rechnen aus den Monatsdaten
bzw. den Monats-Fakten und kennen kein Tagesfenster.

> **Die Arbeitszahl des Tages: Wärme und Strom aus demselben Zeitraum (Fund-Päckchen A, A1, 22.11.2026).** Dieselbe Regel
> gilt innerhalb des Kalendertags: beginnt der Stromzähler einer Wärmepumpe später (oder endet früher) als ihr
> Wärmezähler — nach «Daten vor der Änderung löschen» am Stromfeld, am Tag einer Erst-Zuordnung —, stand bis dahin die
> Wärme des ganzen Tages über dem Strom ab dem ersten Stand (gemessen 57,6 ÷ 6,4 = 9,0 mit «gemessen ab 08:00 Uhr»).
>
> * **WP-Kanal-Tag:** die Nutzenergie (Heizwärme, Warmwasser, Wärme gesamt, Betriebsart-Nutzenergie, Kälte) zählt für jede
>   Arbeitszahl nur in den Stunden, in denen Strom **desselben Geräts** gemessen ist (`waermepumpe_kennzahl.mengen_im_stromfenster`,
>   Eingang `kanal_stunden.TagesEingaenge.werte_der_arbeitszahl`, Phase `tag._waerme_der_arbeitszahl`) — gemessen 38,4 ÷ 6,4 = 6,0,
>   dieselbe Zahl wie die vollen Tage desselben Sensors. Eine Wärme-Stunde, deren Spanne über das Strom-Fenster hinausreicht,
>   zählt nicht (nichts wird verteilt); eine Strom-Stunde mit längerer Spanne deckt die Stunden, die sie mitträgt.
> * **Sonst** (Tagesränder aus Zählerständen, `TagesDetail.fenster_je_inv`): liegt Wärme eines Geräts außerhalb seines
>   Strom-Zeitraums (`waermepumpe_kennzahl.zeitraum_versetzt`), bleibt die Zahl «—» mit «Zähler messen verschiedene
>   Zeiträume» — anlagenweit, je Gerät und je Funktion (gemessen vorher 4,5 = 57,6 ÷ 12,8).
>
> Die Kacheln «Wärme», «Heizung», «Warmwasser» zeigen weiter die gemessenen Mengen des Tages; Zähler der Herleitung und
> die Zeile «Zahlen je Gerät» zeigen die Nutzenergie, mit der gerechnet wird. Geprüft wird nur die Richtung «Wärme ohne
> Strom» (sie hebt die Zahl); Strom ohne Wärme senkt sie und bleibt die Lage der unteren Schranke (§3.5b-E1b).
> **Benannte Grenze:** Monat und Jahr kennen kein Stundenfenster — im laufenden Monat derselben Lage stand gemessen
> 31,3 (237,6 ÷ 7,6: Wärme des ganzen Monats, Strom ab dem 04.11. 08:00), und ein so abgeschlossener Monat trägt die Zahl ins
> Jahr. Proben: `test_funde_a_anzeige.py`.

> **Eine Ausnahme: die Speicher-Netzladung im Tageswert-Rückfall der Monats-Fakten (Entscheid Gernot).**
> Ein Monat **ohne Speicher-Zeile** (laufend oder vergangen ohne Abschluss), dessen Tage Speicherwerte tragen, bekommt
> Ladung und Entladung aus der Tagesebene — und auch die **Netzladung samt Preis**, als Σ der abgelaufenen
> Tage, dieselbe Boundary-Differenz und dasselbe Fenster wie *Cockpit → Tag*: ein Bestandstag im Speicher-Fenster
> `[Vortag 23:00, 23:00)`, ein **Kanal-Tag** (`bilanz_leser.kanal_tage`, HA-Bauform S4) im Kalendertag
> (`tagesfenster_fuer(…, kanal_tag=True)` ⇒ `for_day_total`) — Σ der Tage ≡ Monat (H-3, S4-Nachlauf). Die eine
> Rechenstelle ist `services/monats_fakten/netzladung_tage.py`: `speicher_netzladung_aus_tagen` (Menge über den
> Bereichs-Leser, `TAGESDETAIL_AUSGABE` + `TAGESFENSTER_JE_TYP`, nur Tage bis gestern; **Kanal zuerst** je Tag, wo der
> eigene Kanal des Netzlade-Zählers das Fenster des Tages vom Beginn bis zum Ende deckt — Sensorwechsel S2, §7 Nr. 12; ein Tag mit Rücksprung oder
> ohne Rand fehlt, ohne Netzlade-Zähler keine Menge) und `netzladung_aus_tagen` (dazu der TEP-gewichtete Ladepreis
> über `berechne_effektiver_ladepreis`, nur bei dynamischem Tarif ein Wert). Die Monats-Fakten füllen damit
> `SpeicherFakten.netzladung_kwh` und `netzladung_preis_summe_cent_kwh`/`netzladung_gewicht_kwh` — dieselbe Bedeutung
> wie mit Speicher-Zeile („Preis, zu dem die Netzladung gekauft wurde"), andere Quelle (dort der Ø der Handeingabe).
> Ohne Stundenpreis bleibt das Gewicht 0, jeder Leser fällt dann auf den Bezugspreis (`berechne_netzladung_kosten`),
> wie am Tag. *Cockpit → Monat* hat für solche Monate keinen Fakt (der Kontext lädt ohne `inkl_nur_tageswerte`,
> Ladung/Entladung kommen dort aus der Vier-Quellen-Auflösung) und ruft deshalb dieselbe Funktion für jeden Monat
> ohne Speicher-Zeile, **in dem ihr Speicherblock auch Ladung oder Entladung trägt** (Entscheid Master: keine
> halbe Anzeige — ohne HA hat ein vergangener Monat ohne Abschluss dort keine, N-472/N-677; die Fakten tragen alle
> drei aus demselben Rückfall; #427). Eine Speicher-Zeile ersetzt den Wert (P8). Proben: `test_427_netzladung_laufender_monat.py`,
> Matrix-Form M04 (`test_achsen_matrix.py`).

**Die Konvention endet nicht am Backend (v4.0.6).** Wer eine Stunde *beschriftet* oder einen Messwert
in eine Chart-Spalte *einsortiert*, folgt derselben Regel — Client-SoT ist
`frontend/src/lib/stundenSlot.ts` (Spiegel von `core/berechnungen/slot_konvention.py`, Regressionstest
`stundenSlot.test.ts`):

| Funktion | Wofür |
|---|---|
| `slotZeitspanne(h)` | Beschriftung — Slot 11 → „10:00–11:00 Uhr". **Jeder** Tooltip einer Stundengrafik. |
| `slotAusIntervallStart(h)` | Messreihen mit Slot-**Beginn**-Stempel (10-Min-Punkte des Tagesverlaufs) → Slot `h+1`. Rückgabe 24 = Slot 0 des Folgetags, **kein** Modulo. |
| `slotAusZeitpunkt("HH:MM")` | Zeitpunkt-Marker (Sonnenaufgang, Solar Noon) in den Slot, der ihn enthält — 05:56 → Slot 6. |

Regel: wer eine Stunde beschriftet oder einsortiert, nimmt die Zuordnung von dieser einen Stelle — nicht das
Beschriftungs-Symptom patchen, sondern die Stelle, die die Zuordnung konstruiert.

**Auch die Verbrauchs-Seite folgt ihr (v4.0.6).** Die gestrichelte Verbrauchs-Prognose im Live-Chart
kommt aus dem individuellen Verbrauchsprofil der letzten 7 vollen Tage
(`services/live_verbrauchsprofil_service.py`), und das hat **drei** Quellen mit Vorrang in dieser
Reihenfolge:

| Quelle | Wann sie greift | Slot-Herkunft |
|---|---|---|
| EEDC-DB (`TagesEnergieProfil.stunde`) | sobald der Scheduler mindestens zwei Tage aggregiert hat | schon backward (Aggregator schreibt über `lts_boundary_index`) |
| HA-History (Leistungsmittel je Stunde) | frische Installation, noch keine DB-Historie | `_slot_fenster` → `backward_slot_aus_period_start` |
| MQTT-Snapshots (Zähler-Delta je Stunde) | Standalone-Betrieb ohne HA | dieselbe Stelle |

Die beiden **Fallback**-Quellen ordnet **eine** Stelle im Modul zu (`_slot_fenster`), über den Backend-SoT
`core/berechnungen/slot_konvention.py` (v4.0.6);
das Abfrage-Fenster beginnt dafür eine Stunde vor Mitternacht, weil Slot 0 des ersten Tages das
Intervall `[Vortag 23:00, 00:00)` trägt. Gepinnt in
`tests/test_verbrauchsprofil_slot_konvention.py` — je eine Regression pro Fallback-Pfad plus ein
Symmetrie-Test „gleiche Wirklichkeit, drei Messarten ⇒ **ein** Profil"
(`feedback_aggregator_symmetrie`).

**Die Stunde im HA-Pfad** (`live_verbrauchsprofil_service.py::_profil_from_ha`, Phasen `_history_je_sensor`,
`_stunden_mittel`, `_verbrauch_und_wp_anteil`, `_profil_ergebnis`): je Sensor das arithmetische Mittel seiner
History-Punkte im Intervall `[h_start, h_end)` des Slots, in kW:

```
PV_h          = Σ Mittel(PV-Sensor) / 1000       leistung_w der aktiven pv-module/balkonkraftwerk; ohne einen pv_gesamt_w
Bezug_h       = Mittel(netzbezug_w) / 1000        Einspeisung_h = Mittel(einspeisung_w) / 1000
  Kombi-Sensor (nur ohne beide): Mittel ≥ 0 ⇒ Bezug_h = Mittel / 1000, sonst Einspeisung_h = |Mittel| / 1000
Verbrauch_h   = max(0, PV_h + Bezug_h − Einspeisung_h)
WP_h          = Σ |Mittel(WP-Sensor)| / 1000      (wp_werktag / wp_wochenende nur, wenn ein WP-Sensor zugeordnet ist)
Profil[slot]  = Mittel der Stichproben je Slot, 3 Stellen    Werktag = Slot-Datum Mo–Fr, Wochenende = Sa–So
```

Ein Sensor ohne Punkt in der Stunde trägt dort 0 bei; ob die Stunde überhaupt zählt, entscheidet der Netz-Beleg (N-46,
unten). Die Temperatur-Mittel je Stunde (`aussentemperatur_c`) ergeben über den Tag die Heizgradtage der Lernwoche
`referenz_hdd_kd` (N-593, wie im DB-Pfad). **N-536:** Die Entity eines Balkonkraftwerks entfällt aus der PV-Summe genau
dann, wenn **jedes** seiner `pv-module`-Kinder selbst einen Leistungssensor hat (`bkw_kinder_decken_vollstaendig`); fehlt
einem Kind die Zuordnung, bleibt das Gerät drin — sonst verlöre das Profil die einzige Quelle dieses Kindes, und der
Rest-Anteil, den es dann zu viel trägt, ist dieselbe Teil-Deckung wie im Tagespfad.

#### Temperaturkorrektur des Wärmepumpen-Anteils (N-593, N-594)

Das Profil trägt den Wärmepumpen-Anteil je Stunde (`wp_werktag` / `wp_wochenende`, Zählermenge
`TagesEnergieProfil.waermepumpe_kw`) und die Heizgradtage der Lernwoche (`referenz_hdd_kd`, Mittel der
Tages-Heizgradtage). Der Prognosetag bekommt **einen** Faktor aus dem Tagesmittel seiner Temperaturvorhersage
(`core/berechnungen/heizgradtage.py::wp_tagesfaktor`):

```
Referenz ≥ 1 Kd:  Faktor = HDD_Tag / HDD_Ref
Referenz < 1 Kd:  Faktor = 1 + max(0; HDD_Tag − HDD_Ref) × 0,15          (milde Lernwoche)
gekappt auf 0,1 … 3,0
```

Skaliert wird **nur der wetterabhängige Teil** der Stunde (`wp_strom_skaliert`):

```
fest      = Kühlen + Warmwasser         (Referenz ≥ 1 Kd)
          = Kühlen                      (milde Lernwoche: dort trägt das Profil keinen Heizanteil)
WP_Stunde = fest + (WP − fest) × Faktor     (fest gedeckelt auf WP)
```

Warmwasser und Kühlen lernt der DB-Pfad (`_profil_from_db`) als **Teilmengen** der WP-Reihe über dieselben
Stichproben (`wp_ww_<tagtyp>`, `wp_kuehlen_<tagtyp>`, nur wenn die Lernwoche eine davon trägt): aus getrennten
Leistungssensoren (`waermepumpe_<id>_warmwasser` / `_kuehlen`) oder aus dem Betriebsmodus-Etikett der Stunde × der
Stundenmenge des Geräts (Leistungssensor; bei genau einer aktiven Wärmepumpe die Zählermenge). Nie aus der Bauart
(ADR-002/P13). Keine Kühlgrenze.

Benannte Grenzen: mehrere Wärmepumpen ohne Leistungssensor ⇒ keine Trennung (die Zählermenge gehört keinem Gerät);
Betriebsart-Zähler und getrennte Strom-Zähler trennen hier nicht; das Etikett ist der überwiegende Modus der Stunde;
die Lerner aus HA-Verlauf und MQTT trennen nicht; der Sprung bei 1,0 Kd bleibt. Leser: Kachel und Live-Kurve
(`live_wetter._berechne_verbrauchsprofil`), Sensor „Verbrauchsprognose heute/morgen“ und die WP-Stundenreihe des
HA-Exports samt Heizfenster (`verbrauchsprognose_heute._rechne_tagesprognose`). Proben:
`test_n593_wp_tagesfaktor.py`, `test_n594_wp_korrektur_nur_wetterabhaengig.py`.

#### Wann eine Stunde als unvollständig gilt (v4.0.6)

Die Zuordnung allein genügt nicht — die drei Quellen müssen sich auch einig sein, **wann eine Stunde
überhaupt gemessen wurde**. Eine unvollständige Stunde liefert in allen dreien **keine Stichprobe**;
sie wird ausgelassen, nicht geschätzt und nicht als 0 kW gezählt:

| Quelle | Stunde gilt als gemessen, wenn … | sonst |
|---|---|---|
| EEDC-DB | eine `TagesEnergieProfil`-Zeile mit `verbrauch_kw IS NOT NULL` existiert | keine Zeile ⇒ keine Stichprobe (galt schon immer) |
| HA-History | mindestens **ein** Netz-Sensor (Bezug, Einspeisung oder Kombi) in dieser Stunde einen Messpunkt hat | Stunde wird übersprungen |
| MQTT-Snapshots | für **jeden** gelieferten Zähler an **beiden** Intervallgrenzen ein Stand vorliegt (höchstens 6 Minuten alt) | Stunde wird übersprungen |

Zu den beiden Fallbacks im Einzelnen:

- **MQTT misst über die Intervallgrenzen**, nicht über die zufällig in der Stunde liegenden Snapshots.
  Der Randwert ist der letzte
  Zählerstand *bei oder vor* der Grenze; benachbarte Stunden lesen denselben Wert, deshalb geht an der
  Grenze nichts verloren und nichts wird doppelt gezählt. Der Scheduler schreibt alle 5 Minuten, aber
  nicht auf die volle Stunde gerastert — daher die 6 Minuten Toleranz (Reserve für Verzug, aber nicht
  genug für einen ausgefallenen Snapshot).
- **HA zählt eine Stunde ohne Historie nicht als gemessene Null** — aus *unbekannt* würde *war nichts*, und ein einziger
  Ausfalltag drückte jeden Werktags-Slot auf 4/5 des wahren Werts. Beleg ist
  bewusst der **Netzanschluss** und dort `any` statt `all`: PV- und WP-Sensoren melden nachts bzw. im
  Stillstand stundenlang keine Zustandsänderung, ohne dass Daten fehlen, und von Bezug und Einspeisung
  bewegt sich immer genau einer. Liefert im ganzen Fenster **kein** Netz-Sensor, gibt es kein
  HA-Profil — sonst stünde die reine PV-Kurve als vermeintlicher Verbrauch da.

Ein Slot ohne jede Stichprobe fehlt im Ergebnis-Dict. Der Konsument
(`api/routes/live_wetter.py::_berechne_verbrauchsprofil`) erkennt das und setzt seine
Standard-Grundlast ein, statt still 0 kW anzunehmen — die lokale Ausprägung von
[ADR-002/P4](ADR-002-WURZELMUSTER.md).

#### Wie viele Stunden das Profil wirklich trägt

Das individuelle Profil wird ab **zwei Tagen** je Klasse (Werktag/Wochenende) verwendet — und ein
„Tag" entsteht bereits durch eine **einzige** gemessene Stunde. Zwei solcher Tage ergeben deshalb ein
Profil, dessen übrige Slots aus der Standard-Grundlast kommen. Das ist der oben beschriebene,
vorgesehene Rückfall und **kein Fehler**: Ein dünnes eigenes Profil ist besser als gar keines, und
eine schärfere Schwelle würde einer frisch eingerichteten Anlage ihr individuelles Profil wieder
wegnehmen.

Die **Tageszahl** allein („2 Tage") läse sich wie eine Aussage über
die Güte des Profils. Deshalb liefert das Ergebnis je Klasse zusätzlich die **gemessene
Slot-Abdeckung** (`slots_werktag` / `slots_wochenende`, die Route reicht sie als `profil_slots`
durch), und beide Anzeigen — die Legende in *Cockpit → Live* und der Verbrauchs-Tooltip der
3-Tage-Aussicht — nennen sie samt ihrer Folge, z. B. *„Werktag, 2 Tage, 1 von 24 Stunden gemessen —
die übrigen 23 aus der Standard-Grundlast"*. Bei voller Abdeckung entfällt der Zusatz; liefert das
Backend keine Abdeckung, bleibt es bei der Tageszahl, statt eine zu erfinden. Wortlaut-SoT beider
Anzeigen ist `lib/verbrauchsprofilHerkunft.ts`.

### Der Kanal-Stundentag (HA-Bauform, zweites Paket S3)

Die Stundenzeilen schreibt `aggregate_day` weiter wie bisher (unten). **Gelesen** werden die Stunden eines Tages aber
dort, wo die Kanäle den Tag decken, aus dem HA-Spiegel bzw. der eigenen Summe (`services/kanal/stunden_leser.py`) —
nach denselben Regeln wie die Tagessummen:

* **Eine Wahl je Tag und Gruppe** (ADR-002/P14): Bilanz (Netz · PV/Balkonkraftwerk samt Anlagenzähler · Speicher ·
  Erzeuger hinter dem Zähler), Geräte (E-Mobilität, Sonstiges), Wärmepumpe. Ein Kanal-Tag einer Gruppe liest auch ihre
  Stunden aus den Kanälen, ein Bestandstag aus den Stundenzeilen; kein Tag halb und halb. ⚑ Die Bilanz-Gruppe hält einen
  Tag mit einer Lücke über die Tagesgrenze als Kanal-Tag (Lückentag wie HA); seit Fund-Päckchen E (N-818, Entscheid Master
  22.11.2026 zu H-D1) mit derselben Regel an derselben Stelle auch die Geräte- und die WP-Gruppe (`bilanz_leser._gedeckt`
  über `geraete_leser.gedeckt_delta`). Führt die Quelle für einen Tag keine Zeile, hat der Tag an dieser Achse keinen
  Wert («—», HP-1; auch als Σ seiner Stunden ohne Zeile, `kanal_stunden._tages_delta`). Die Menge steht an der ersten Stunde
  mit Zeile danach; der Monat bleibt vollständig. Bis dahin («so belassen») las eine
  Gerätegruppe solche Tage aus dem Bestand; seit R-D1 (Päckchen D) grenzten sie damit an Kanal-Tage der Gruppe und die
  Stunde 23–24 Uhr fehlte oder zählte doppelt (Produktiv-Kopie: Wallbox März 2025 184,65 statt 188,12 kWh = HA).
* **Kalendertag, Stunde = Beginn (seit HA-Bauform S4, R-3):** ein Kanal-Tag ist der Kalendertag `[D 00:00, D+1 00:00)`
  in der Prozesszone (`services/kanal/fenster.py::tagesfenster`), ein Kanal-Monat der Kalendermonat — Σ Kalendertage ≡
  Kalendermonat ≡ Jahr per Konstruktion, eine Monatsgrenze für alle Monatsleser. Stunde `h` ist HAs `change` der Zeile mit
  lokalem Beginn `h`, also `[h, h+1)` (`stunden_leser.stunde_des_beginns`): die Zeile `start_ts = 23:00` trägt den Stand um
  00:00 und liegt damit genau auf der Tagesgrenze. Umstellungstage: im Herbst trägt Stunde 2 beide Zeilen (Zuwachs und
  Spanne addiert), im Frühjahr bleibt Stunde 2 leer; es bleiben 24 Spalten. Jede Stunde trägt `raster = "beginn"` (die
  Stundenzeile eines Bestandstags `raster = "ende"`), das Frontend beschriftet beide als Bereich („11–12",
  `lib/stundenBereich.ts`). Gegen das Bestands-Fenster `[Vortag 23:00, 23:00)` (Backward-Raster, `lts_boundary_index`)
  unterscheidet sich ein Kanal-Tag je Kanal um die **Randstunde** `change(D 23:00) − change(D−1 23:00)`.
  **Bestandstage** bleiben, wie sie geschrieben sind (Backward-Slots, Tagesfenster `[Vortag 23:00, 23:00)`); zwischen einem
  Bestandstag D und einem Kanal-Tag D+1 fehlte bis 4.3.2 die Stunde `[D 23:00, D+1 00:00)`, in umgekehrter Reihenfolge zählte sie
  doppelt (Naht S4-R-3c). **Seit 4.3.3 aufgelöst** (`services/kanal/tagesnaht.py`, Abschnitt «Ein Sensor je Feld»): über die Naht
  zählt jede Stunde genau einmal — vor einem Kanal-Tag nimmt der Bestandstag die Stunde D 23–24 aus dem Kanal dazu (25 Zeilen in
  seiner Stundentabelle), nach einem Kanal-Tag zählt sein Slot 0 nicht; beim Lesen, ohne den Tag neu zu bilden. Nicht erfasst: eine
  Geräte-Gruppe, die nur am Folgetag aus dem Kanal liest (ihre Randstunde fehlt dort weiter). Ein Tag in
  einer Zählerlücke ist seit Fund-Päckchen E in jeder Gruppe ein Kanal-Tag (Lückentag wie HA, ohne Wert nach HP-1) — dort
  entsteht die Naht nicht mehr; bis 4.3.2 blieb sie an den Grenzen echter Bestandstage einer Gruppe: vor ihrem ersten Kanal-Stand, nach dem letzten Stand einer
  Quelle (`endet_vor_bis`); am ersten Tag eines abgeleiteten Kanals ohne Anfangsstand (Weltrand, Grenze 4 des Sensorwechsels) bis
  4.3.2 — seit 4.3.3 beginnt der abgeleitete Anteil mit dem Ladezähler (Nachtrag N10, A1). Fehlt eine Stunde, trägt die nächste belegte ihren Zuwachs und ihre Spanne (`spannen`, „enthält n Stunden"); eine
  Stunde ohne Zeile ist **keine 0**. HA-Kanäle wörtlich: kein Deckel, keine Reset-Regel, keine Lückenfüllung.
* **Weg 2 je Stunde:** die Bilanz-Gruppe komponiert jede Stunde mit derselben Layer-Funktion wie den Tag
  (`core/berechnungen/bilanz_zeitraum.py::komponiere_bilanz_zeitraum`, W2-R1…R5). Die Entweder-oder-Wahl des Tages gilt
  für jede Stunde; ein PV-Gerät ohne Zeile in einer Stunde ist in ihr weder gemessen noch Empfänger des Rests (sein
  Zuwachs steht in der Folgestunde).
* **Σ Stunden ≡ Tag — per Konstruktion, auch für den Rest:** der Rest des Anlagenzählers je Stunde (für Geräte ohne
  eigenen Zähler) wird auf den Rest des Tages skaliert, `rest_h′ = rest_h × Rest_Tag / Σ_h rest_h` (ohne Lücke und ohne
  Klemmung ist der Faktor 1). So zählt die Lückenmenge eines Zählers nicht doppelt, und jedes Gerät, die PV-Summe,
  Gesamt- und Eigenverbrauch des Tages sind die Summe ihrer Stunden. Wächter `test_kanal_stunden_summe.py` (streng, alle
  Gruppen, beide Abnahme-Matrizen).
* **Stundengepaarte Größen** (Direktverbrauch, Überschuss, Defizit, Gesamtverbrauch je Stunde) über dieselben
  Layer-Formeln (`stundenbilanz.py`, `tagesbilanz.bilanz_aus_stundenrows`), Eingang die Kanal-Stunden; Tageswert = Σ.
  **Spitzen, Vollzyklen und Performance Ratio bleiben Tageszeile** (nicht additiv).
* **Mischzeilen** (`services/energie_profil/kanal_stunden.py`, der eine Tages-Leser der Stunden-Sichten): an einem
  Kanal-Tag kommen die Mengen der Gruppen mit Wahl Kanal (PV, Verbrauch, Einspeisung, Netzbezug, Speicher, Überschuss,
  Defizit; WP-Strom; Wallbox) aus den Kanälen; **Ladestand, Wetter, Preise, Zählwerke und `komponenten`** (der
  Leistungspfad — die Aufteilung je Gerät im Verlauf kommt vom Leistungssensor) aus der Stundenzeile **nach Bahn**
  (S4-R-3b): die backward-Bahnen (`komponenten`, Wetter, Zählwerke, Betriebsart) aus der Bestandszeile `h+1`, Stunde 23 aus
  Slot 0 des Folgetags (`slot_konvention.bestandszeile_fuer_stundenbeginn`, die eine Umrechnung); die forward-Bahnen
  (Ladestand, Preise) zeilengleich. `spannen` je Achse gemischt. Stundengepaarte Größen in `tage-werte` (Grundlast,
  ΔSoC-Wirkungsgrad, Slot-Kosten) nehmen an Kanal-Tagen die Mischzeilen (`strompreis_aggregator.slot_kosten_aus_zeilen`,
  dieselbe Kaskade). Leer bleibt eine Kanal-Stunde ohne Zeile auch in den Geräte-Spalten (`serien.geraete_spalte_kw`, #263,
  fällt nur an Bestandstagen auf den Leistungspfad zurück). Eine Stunde gibt es, wenn sie eine Stundenzeile oder einen Kanal-Wert hat. Die
  Tageswerte und *Energieprofil → Monat* fragen nur Bilanz und WP; `/stunden` alle Gruppen.
* **Wärme je Stunde:** die Wärme-Sichten verteilen weiter den Tageswert (`core/berechnungen/tages_stapel.py`, Σ Stunden =
  Balken); an einem WP-Kanal-Tag kommt nur die **Form** aus den Kanälen (`change` je Zähler, Betriebsart-Stunden aus
  `abgeleitet:inv:<id>:modus_strom_<art>_kwh`; hat dieser Kanal am Tag keine Zeile, je Gerät die Modus-Spur der
  Stundenzeile als backward-Bahn — `kanal_stunden.modus_stunden_mit_rueckfall`). Die Tageswerte von `tag-detail` und der
  Wärme-Sichten (WP-Strom, Wärme/Kälte, Modus-Stapel, E-Mob-Ladung) kommen an einem Kanal-Tag aus dem Kanal-Stundentag bzw.
  seinem Tages-Δ (eine Umschaltstelle `kanal_stunden.tages_eingaenge`). Stunden einer Spanne ohne eigene Zeile sind
  **leer** (S5-R5), nicht 0,0: an einem WP-Kanal-Tag trägt eine Stunde, in der keiner der Zähler einer Linie (Wärme,
  Kälte, Funktions-Strom) eine Zeile hat, `None` (`waerme._verteile_linie`; der Funktions-Stapel ist dort ganz leer); die
  Folgestunde mit der Spanne trägt die Energie, Σ Stunden = Balken. Bestandstage unverändert. Der Betriebsart-Stapel
  verteilt weiter über die Modus-Form (die Modus-Spur der Stundenzeile hat in einer Spannen-Stunde eine Form, H-2a).
  Die Stunden-Route `/waerme-verlauf-stunden` (`api/routes/energie_profil/waerme.py::get_waerme_verlauf_stunden`, Phasen
  RF-58: `_waerme_tag` · `_stunden_verteilung` · `_waerme_linie_d1` · `_funktions_stapel` · `_antwort`) trägt je Slot `h`
  zwei Stapel nebeneinander, nie überlagert:

  ```
  Wärme-Linie(h)      = Σ je Gerät nach D1 (N-391b): Gesamt-Wärmezähler, wo er den Tageswert trug, sonst Heizen + WW
  Wärme-Stapel(h)     = heizen, warmwasser (Summanden-Formen der Achsen-Geräte), übrige = max(0, Linie − heizen − ww)
                        — alle drei auf 3 Stellen; ohne Linien-Wert keine Segmente (P-433-3 S3)
  Funktions-Stapel(h) = heizen = Linie strom_heizen_kwh, warmwasser = Linie strom_warmwasser_kwh,
                        übrige  = round(max(0, Gesamt(h) − heizen − warmwasser), 3),  Gesamt(h) = wp_strom_kwh des Slots
                                  (die Zählerspalte, Σ = Kachel «Strom verbraucht»)
                        Gesamt(h) fehlt ⇒ übrige = None (keine Aussage, nicht 0); Funktions-Stapel nur, wenn ein
                        Funktions-Zähler am TAG einen Wert > 0 trägt; Stunde ohne eigene Zeile an einem WP-Kanal-Tag ⇒
                        heizen/warmwasser None (S5-R5)
  ```
* **Wärme-Verlauf (Tagesreihe, Beiträge, Monatsmengen) an einem WP-Kanal-Tag (W-3, S5a):** Modus-Split und gemessene
  Betriebsart-Zähler kommen wie in *Cockpit → Tag* aus den Kanälen (`kanal_stunden.wp_modus_der_kanal_tage`: Σ der
  abgeleiteten Kanäle «Strom je Betriebsart» im Kalendertag, Abdeckung `modus_abdeckung_h`, Bezug der Kanal-Strom; die
  Betriebsart-Zähler aus den Tages-Δ der WP-Gruppe) — eine Umschaltstelle `waerme_verlauf._modus_eingaenge`; ein Gerät
  ohne Zeile im abgeleiteten Kanal behält den Split der Modus-Spur der Stundenzeilen (H-2a, `splits_mit_kanal`).
  Wärme, Kälte und die Funktions-Achsen liest der Verlauf an einem WP-Kanal-Tag nur aus dem Kanal
  (`wp_werte_der_kanal_tage`, E-S5-4); die Zählerstände (`snapshot/bereichs_leser.lade_tageswerte_je_geraet`) nur für die
  Tage ohne WP-Kanal-Wahl (Lesart 1, je Lauf solcher Tage ein Bereichs-Leser). Ein WP- oder Bilanz-Kanal-Tag
  **ohne Tageszeile** (`aggregate_day` schreibt nicht jeden Tag eine) hat
  seinen Bezug aus dem Kanal wie in *Cockpit → Tag* (Nachmessung E2 A-2).
* **Tage ohne Stundenzeilen wegen der alten Löschfrist:** bis 4.3.1 löschte der Nachtlauf (`scheduler_jobs.py`)
  Stundenzeilen älter als 730 Tage; seit dem Nachtrag zu Fund-Päckchen G (Gernot 23.11.2026: Werte aus Quellen ohne
  Historie werden nicht still gelöscht) gibt es keine Löschfrist mehr, schon Gelöschtes kommt nicht zurück. Der HA-Spiegel
  reicht so weit zurück wie HAs Langzeitstatistik. Ein solcher Kanal-Tag zeigt seinen Stunden-Verlauf — Mengen aus den
  Kanälen, Ladestand und Wetter leer.
* **Eigene Zählerstände vor dem ersten Kanal-Wert (Nachbau 2, HA-Bauform S4):** `nachfuellen_eigene_summe` füllt **jeden**
  Zähler — auch mit HA-Sensor — aus seinen gespeicherten Stundenständen (`sensor_snapshots`; `live_fallback`/`unknown`
  gezählt, nicht übernommen), aber nur vor `min(erste Kanal-Zeile, gueltig_ab der ersten Quelle)`: keine inneren Lücken,
  eine verworfene Zeit bleibt leer, und ein später auftauchender HA-Spiegel ersetzt diese Zeilen nicht. Stände mit Herkunft
  `ha_statistics` gehen **wörtlich** ein (Mitschrift `sensor_snapshots:<key>`, kein Deckel, keine Reset-Regel), MQTT-Stände
  über die Eigene Summe des Stundenlaufs (90-%-Regel, kein Deckel). **Tagesstand-Reihen** jeder Taktung: ein
  Stand um 00:00 ist die Zeile 23:00 und liegt mit dem Kalendertag auf der Tagesgrenze ⇒ das Tages-Δ ist exakt, die
  Stundenansicht zeigt eine Spanne von 24 Stunden; Paare 23:00/00:00 ergeben Stunde 22 (Tag minus eine Stunde) und Stunde
  23 (die letzte Stunde), je als Spanne sichtbar.
* **Wo der Plausibilitätsdeckel gilt (HA-Bauform S4, R-5):**

  | Weg | Deckel |
  | --- | --- |
  | Kanal-Tag, Kanal-Monat, Kanal-Stunde (HA-Spiegel, Lese-Schicht) | **nein** — HAs Zahl wörtlich (seit S1/S3) |
  | HA-Monatsleser `get_sensor_monatswert` an *Cockpit → Monat* (HA-Weg), „Aus HA laden", alle Monatswerte, Import-Vorschau, Sammelimport, Monatsabschluss-Vorschlag | **nein** (S4, E-S5-4: kein Deckel im Monatsleser, auch kein Parameter dafür) |
  | Kanal-Schreiber, Eigene Summe aus MQTT-Rohständen (Stundenlauf und Nachfüllen) | **nein** — HAs Regel (`ha_summe.py`) ist die ganze Regel; ein Sprung zählt als Menge der Stunde, bis «Zähler getauscht» eingetragen ist, der Befund `mqtt_zaehlerstand_springt` nennt ihn (Korrekturrunde WEGB-K, K7, Entscheid Gernot 22.11.2026). Zeilen, die der frühere Schreibfilter geschrieben hat (Summe steht, Stand steigt), bleiben, wie sie sind — keine Migration |
  | Bestands-Tagespfad `snapshot/tages_tabelle.py` (Stundenzeilen, Bestandstage, HA wie MQTT) | **ja** (R3, Lesart 1 — an Kanal-Tagen schreibt der Lauf keine Mengen, S5b) |

  Ein Sprung in HAs Statistik steht damit in Tag und Monat wie im HA-Energie-Dashboard; der Daten-Checker
  `ha_zaehlersprung` benennt das Phantom-Muster (Reset und Rückkehr). Ein Sprung in den MQTT-Rohständen steht ebenso in Tag und
  Monat (Kanal-Tag); nur an einem Bestandstag (ohne Kanal-Deckung) deckelt der Tagespfad ihn weiter.
* **Stand der HA-Bauform nach S5 (abgeschlossen)** (Konzept §5, Regel → Stand):

  | Regel | Stand |
  | --- | --- |
  | R-3 Kalendertag, Stunde = Beginn | gebaut für die Kanal-Schicht (Kanal-Tage, -Monate, -Stunden); Bestandstage und Lesart-1-Monate bleiben im Bestands-Raster (Lesart 1, S5-E2) |
  | R-5 kein Deckel auf HA-Werten | gebaut im Lesepfad (Kanäle und die fünf HA-Monatsleser-Aufrufer); Bestands-Tagespfad deckelt an Lesart-1-Tagen weiter (R3); der MQTT-Schreibfilter der Eigenen Summe ist seit WEGB-K (K7) gestrichen |
  | R-6 HAs Reset-Regel | gebaut am Kanal (Eigene Summe, `core/berechnungen/ha_summe.py`, 90-%-Regel) |
  | R-7 Tagesreset-Zähler | Kanal ja (Tag, Monat, Jahr); Live, Monatsabschluss-Vorschlag und Geräte-Tageswerte vor dem Kanal nein (benannte Grenze, S5-E4: Live ist nicht Teil der Bauform) — der Daten-Checker sagt es |
  | R-8 Komposition als Konfiguration | Weg 2 (W2-R1…R5) für Kanal-Zeiträume plus Checker-Hinweis „PV gesamt neben Balkonkraftwerk" (#428), seit S1/S2 |
  | R-10 Herkunft am Kanal | `kanal_quelle(familie, gueltig_ab, verworfen_ts)` seit S1, `teilung` seit 4.3.3 (Vermerk einer Teilung durch die Werkbank, Anfangsstand am Zeitpunkt); `source_provenance` je Zelle bleibt an der Stundenzeile |
  | R-11 jeder Zeitraum gleich billig und gleich vollständig | *Cockpit → Monat*: ein vergangener Monat ohne Abschluss und ohne HA-Antwort nimmt die fünfte Quelle, wenn die Bilanz-Kanäle ihn voll decken (`kanal_monate`, dieselbe Wahl wie die Monats-Fakten; `aktueller_monat._summen_der_tagesebene`) — erledigt mit N-758; ohne volle Deckung bleibt er bis zum Abschluss leer (N-472), außer behaltene Werte eines Felds reichen in ihn (N5: dann die Tagesebene) oder seine Tage beginnen am Monatsersten (N6: dann die Summe der Tage für die Felder, die sie tragen). ⚠ Leer bleibt dort nur der Strom: die **Aufteilung nach Betriebsart** einer Wärmepumpe trägt die Schicht aus den Stundenzeilen nach (`monats_fakten/laden._ergaenze_modus_split_ohne_abschluss`, F-52) — ein solcher Monat zeigt Heizen/Warmwasser neben einem Strom «—» (gemessen am Nachbau des Melders, November 2026, ohne HA-Antwort; mit HA-Antwort holt die Route den Strom aus der Langzeitstatistik — nicht gemessen) |
  | S5a (Teil 1, E-S5-1) eine Mengenquelle je Tag für die Stundenleser | gebaut: jede Kennzahl, die Stundenmengen braucht (Speicher-Potenzial, -Sizing, effektiver Ladepreis, Ladeblöcke, Verbrauchsprognose, Verbrauchs- und Korrekturprofil, Preis-Aggregator, Grundlast, Prognose-IST, Tagesvergleich), liest die Stunden über `kanal_stunden.stunden_der_tage` — an einem Kanal-Tag die Mischzeilen wie *Cockpit → Tag*, an einem Bestandstag die Stundenzeile; Tagesmengen der Tageszeile (PV-IST, Komponenten, Regelmarke) an Kanal-Tagen aus `kanal_tage`. Daten-Checker, HA-Export-Steuerung (S5a Teil 2) siehe nächste Zeile, der Schreiber (S5b) die übernächste. Laufzeit (E-S5-1c): abgeschlossene Kanal-Tage (Adapter-Zeilen und Tageswahl der Bilanz; auch die Tageswerte der Geräte-Gruppen Wärmepumpe, E-Mobilität und Sonstiges je Tag und Gruppe, Speicher `GERAETE`, E-S5-4) merkt eedc je Prozess (`services/kanal/merken.py`, invalidiert beim Schreiben der Kanäle und bei jeder Änderung an Anlage, Investition, Kanal oder Quelle) — Sichten über die ganze Historie (Speicher-Sizing, -Potenzial, -Dashboard, aktueller Monat, HA-Export) brauchen ab dem zweiten Aufruf je Prozess wieder etwa so lange wie vor S5a. Benannte Grenze: der **erste** Aufruf je Prozess (nach einem Neustart oder nach einem Schreiben, das die Tage verwirft) rechnet die Kanal-Tage neu; der Speicher hält je Prozess höchstens 3 000 Tage (im Vollzustand ≈ 92 MB); fragt eine Sicht mehr Tage ab, als der Speicher hält, verdrängt sie sich selbst und rechnet jeden Aufruf neu |
  | S5a (Teil 2, E-S5-2) Daten-Checker, HA-Export-Steuerung, Wärme-Sichten, Vormerkungen | gebaut: die Checker-Regeln auf Mengen (PV-Doppelerfassung, Σ PV-Tageswerte des Monats, Drift zu HA, Batterie-Vorzeichen, leere Tage trotz Zähler, E-Mob-Doppelzählung, Einspeisung über Erzeugung, Spitzen) lesen die Lesestelle (`pv_ist_je_tag`, `komponenten_der_tage`, `verworfen_der_tage`, `stunden_der_tage`) — an einem Kanal-Tag ist die eedc-Seite des Vergleichs der Spiegel selbst; «Nachtrag nach eingefrorenem Zähler» nimmt Kanal-Tage aus; neu INFO «n Tage ohne Kanal-Deckung» (Lesart 1 sichtbar, S5-E2 b). HA-Export E1/E2/E5 aus `stunden_der_tage`, Überschuss heute an Kanal-Tagen Σ der Mischzeilen (`tagesbilanz.bilanz_aus_stundenrows`), Zeitangaben am Raster der Zeile. Wärme-Verlauf Modus-Split/Betriebsart aus dem Kanal (W-3), Spannen-Stunden leer statt 0,0 (S5-R5). Wächter S5-R6 `test_tep_mengen_leser_waechter.py` (Empfänger-Regel). Benannt: die E-Mob-Schlüssel (`wallbox_<id>`/`eauto_<id>`) bleiben an jedem Tag die der Tageszeile (seit E-S5-3 aus dem Kanal) |
  | S5b (Teil 1, E-S5-3) der Schreiber lässt Mengen an Kanal-Tagen weg | gebaut: `aggregate_day` gibt die fertig gebauten Zeilen durch die **Mengen-Weiche** (`services/energie_profil/mengen_weiche.py`, EIN Kanal-Stundentag, Uhr der Lese-Schicht): an einem **Kanal-Tag** (Bilanz-Gruppe mit Wahl `kanal`) bleiben je Gruppe mit Wahl `kanal` die TEP-Mengen (`pv_kw` … `defizit_kw` der Bilanz, `waermepumpe_kw`, `wallbox_kw`), ihre `spannen`-Achsen, TZ `ueberschuss/defizit_kwh`, ihre `komponenten_kwh`-Schlüssel (Bilanz wie `mische_komponenten`, Wärmepumpe/Sonstiges die Ziel-Schlüssel ihrer Zähler, E-Mobilität der ganze Präfix `wallbox_*`/`eauto_*`) und ihre `verworfen`/`nachtrag`-Achsen leer (`None`; die Regelmarke `{}` bleibt). Bahnen und Kennzahlen bleiben; PR, §51-Menge und Heimladungs-Anteil an Kanal-Tagen aus den Kanal-Stunden (`kanal_stunden.performance_ratio_des_kanal_tags`, `einspeisung_neg_preis_der_kanal_stunden`, `ladeanteil_der_kanal_stunden`; der Archiv-Nachzug ruft die PR-Stelle). Herkunft `TZ_QUELLE_KANAL` (`auto:kanal_tag`, Gruppen im Eintrag), `tageszeile_ist_rueckwaerts` ⇒ `False`. Richtung beidseitig (die Wahl zum Schreibzeitpunkt). Lesestelle vervollständigt: `komponenten_der_tage` mischt an Kanal-Tagen alle Gruppen (Tagesliste, `tage-werte`, *Energieprofil → Monat*, Modus-Split-Bezug), `ueberschuss_defizit_der_tage` (Tagesliste, Monats-Rollup, HA-Export). Werkbank-Vorschau und -Rückmeldung nennen die leeren Gruppen. **Lesart-1-Monate mit Kanal-Tagen** (Rand der Kanal-Deckung, laufender Monat mit Wahl `bestand`): `monats_aus_tagen.lade_monats_summen_aus_tagen` faltet die Bestandstage aus den Zeilen und die Kanal-Tage aus der Lesestelle (`KanalTag`: Bilanz, PV/BKW-Schlüssel, Marken; Heimladungs-Anteile aus der Tageszeile) — Monat = Σ Tage wie *Cockpit → Tag* (Entscheid Master H-1 → B). In der einen Mischung `komponenten_der_tage` schlägt die Bilanz-Komposition die Sonstiges-Gruppe für jeden Schlüssel, den sie trägt (Sonstiges-Erzeuger hinter dem Anlagenzähler; Entscheid Gernot 19.10. H-2 → B). Benannt: ein vor 4.1.8 gespeicherter Monatsabschluss (Bestand) kann von Σ der Kanal-Tage abweichen (Naht S4-R-3c-Klasse); die Alt/Neu-Tabelle der Reaggregat-Vorschau nennt seit E-S5-4 an einem Kanal-Tag nur die Achsen der Bestandsgruppen |
  | S5b (Teil 2, E-S5-4) Bestands-Tagespfad nur Lesart 1, Reste | gebaut: **eine PR-Stelle für jeden gespeicherten Tag** (`kanal_stunden.performance_ratio_des_tages`: Kanal-Tag aus den Kanal-Stunden wie `aggregate_day`, Bestandstag aus den Stundenzeilen ohne die Sonstiges-Erzeuger über den Schlüssel der Konstante `SONSTIGES_KOMPONENTEN_PREFIX` — N-759). Wärme-Verlauf: Zählerstände nur für Tage ohne WP-Kanal-Wahl, A-2 (Kanal-Tag ohne Tageszeile). Netzladung der Monats-Fakten: die Wahl zuerst, das Fenster `TAGESFENSTER_JE_TYP` nur für Bestandstage. Merken der Geräte-Tageswerte (`kanal/merken.py`, dritter Speicher `GERAETE`, Schlüssel Anlage/Tag/Gruppe, dieselbe Generation, Invalidierung und Verfall, eigene Obergrenze 9 000 Einträge = 3 000 Tage × drei Gruppen; ≈ 610–630 B je Eintrag, Vollzustand ≈ 5,7 MB). HA-Monatsleser ohne Deckel und ohne `state`-Rückfall. Achse-2-Diagnose nennt die Kanal-Tage. **Benannt, nicht geschnitten:** *Cockpit → Tag* (`tages_eingaenge`) fragt an Kanal-Tagen weiter `get_tagesdetail_kwh`/`get_betriebsart_strom_tageswerte` (Kalendertag) — die Gründe «nicht zugeordnet»/«keine Zählerstände» der Tagesdetail-Zeilen (W-18), die Speicher-Netzladung und Gerätegruppen mit Wahl `bestand` kommen nur von dort; `_fill_gaps_linear` lief an Kanal-Tagen weiter im Schreiber (Snapshot-Tabelle ohne HA) und für einen WP-Zähler ohne Kanal (`wp_stundenformen`) — seit Fund-Päckchen F (N-817) abgebaut; die Tagestabelle des Schreibers (`lts_tagestabelle`/`snapshot_tagestabelle`) wird an Kanal-Tagen weiter ganz gerechnet — ohne die Teile der Kanal-Gruppen änderte sich die Tageszeile (Leistungspfad-PV-Schlüssel ohne Zähler-Gegenstück, Heimladung bei E-Mob-Wahl `bestand`, Zeilen für Stunden ohne Leistungspunkt) |
  | **S5 abgeschlossen (E-S5-0 … E-S5-5)** | **gilt:** eine Mengenquelle je Tag für alle Leser — jede Sicht, Kennzahl, Prognose-Lernfunktion und Checker-Regel, die Stunden- oder Tagesmengen braucht, liest sie über die Lesestelle (`kanal_stunden.stunden_der_tage`, `komponenten_der_tage`, `pv_ist_je_tag`, `verworfen_der_tage`, `ueberschuss_defizit_der_tage`): an einem Kanal-Tag aus den Kanälen, an einem Bestandstag aus der Stunden- bzw. Tageszeile; außerhalb der erlaubten Liste liest kein Modul TEP/TZ-Mengen (Wächter `test_tep_mengen_leser_waechter.py`, Stand leer). An einem Kanal-Tag schreibt `aggregate_day` keine Mengen der Kanal-Gruppen (Mengen-Weiche); Tage und Monate ohne volle Kanal-Deckung (Lesart 1) lesen wie vor S5, der Daten-Checker zählt sie (INFO). `TagesEnergieProfil` und `TagesZusammenfassung` bleiben als Tabellen für Bahnen, Kennzahlen und Lesart-1-Tage — keine Tabelle, keine Spalte gelöscht, Retention damals 730 Tage unverändert (seit dem Nachtrag zu Fund-Päckchen G keine Löschfrist mehr). **Benannt bleibt:** (a) *Cockpit → Tag* (`tages_eingaenge`) fragt an Kanal-Tagen weiter den Bestands-Tagespfad (`get_tagesdetail_kwh`/`get_betriebsart_strom_tageswerte`, Kalendertag) — nur von dort kommen die Gründe der Tagesdetail-Zeilen (W-18), die Speicher-Netzladung und Gerätegruppen mit Wahl `bestand`; die Snapshot-Kaskade schrumpft darum nicht; (b) die Tagestabelle des Schreibers (`lts_tagestabelle`/`snapshot_tagestabelle`) wird an Kanal-Tagen weiter ganz gerechnet (≈ 90 % der Laufzeit von `aggregate_day`); ohne die Teile der Kanal-Gruppen änderte sich die Tageszeile; (c) `_fill_gaps_linear` lief an Kanal-Tagen weiter im Schreiber und für einen WP-Zähler ohne Kanal — seit Fund-Päckchen F (N-817) abgebaut, die Menge einer Lücke steht in der ersten Stunde danach; (d) **W2-R5-Klemme** — Σ Tage ≠ Monat in PV-Summe und Wandlungsverlusten an Tagen, an denen der Rest des Anlagenzählers für ein Gerät ohne Kanal klemmt (Regel W2-5, N-760 widerlegt); (e) die Naht S4-R-3c zwischen Bestandstag und Kanal-Tag (seit 4.3.3 aufgelöst, `kanal/tagesnaht.py`) und ein vor 4.1.8 gespeicherter Abschluss gegen Σ der Kanal-Tage; (f) Tagesreset-Zähler in Live und im Monatsabschluss-Vorschlag ohne Kanal (S5-E4) |

### Stündliche Berechnung (aggregate_day)

```
PV_kWh            = snap_pv[h] - snap_pv[h-1]                  # für jede gemappte PV-Investition
Einspeisung_kWh   = snap_einspeisung[h] - snap_einspeisung[h-1]
Netzbezug_kWh     = snap_netzbezug[h] - snap_netzbezug[h-1]
Bat_Ladung_kWh    = snap_ladung[h] - snap_ladung[h-1]
Bat_Entladung_kWh = snap_entladung[h] - snap_entladung[h-1]

Verbrauch_kWh     = max(0, PV + Netzbezug + Bat_Entladung - Einspeisung - Bat_Ladung)   # nur bei gleicher Spanne (R6)
Überschuss_kWh    = max(0, PV - Verbrauch_kWh)      # nur, wenn PV und Verbrauch einen Wert haben
Defizit_kWh       = max(0, Verbrauch_kWh - PV)
```

> **An einem Kanal-Tag schreibt `aggregate_day` keine Mengen (HA-Bauform S5b, E-S5-3, S5-R2).** Kommt die
> Bilanz-Gruppe des Tages zum Schreibzeitpunkt aus den Kanälen (HA-Spiegel bzw. eigene Summe; am laufenden Tag die Wahl
> bis zur fälligen Stunde), gibt der Lauf jede fertig gebaute Stundenzeile vor `db.add` und die Tageszeile vor Provenance
> und Restore durch die **Mengen-Weiche** (`services/energie_profil/mengen_weiche.py`): die Mengen der Gruppen mit Wahl
> `kanal` bleiben `NULL` — die Sichten lesen sie aus den Kanälen (Mischzeilen). Gerechnet wird wie bisher (kein Zweig in
> `verrechne_stunde`/`baue_*`); die Weiche gewinnt auch über die Preserve-Logik. Verliert ein Tag die Kanal-Deckung,
> schreibt die nächste Aggregation wieder Mengen (Richtung beidseitig). Die Invarianten (Σ Stunden ↔ Tag, Achse 2)
> bleiben still: beide Seiten sind leer.

**Strikte NULL-Semantik:** Wenn ein Zähler nicht gemappt ist, bleibt das zugehörige Feld `NULL` (statt aus Leistungs-Samples zu schätzen). Im Frontend zeigt eedc ein ⚠-Badge bei Datenlücken — siehe Reparatur-Popover in §4.1c.

**Leistungskurve älterer Tage** (`services/energie_profil/lts_tagesverlauf.py::lade_tagesverlauf_aus_lts`, Vollbackfill und
Reparatur-Werkbank): beschafft für Tage außerhalb der HA-Historie die Stunden-Leistungen aus der Langzeitstatistik (ein
gebündelter Read ab dem Vortag, Serien je Tag über `baue_investitions_serien`, Vorzeichen-Invertierung, Vortagsrand
Stunde 23) und **rechnet nichts** — Mengen, Peaks und Bilanz bildet `aggregate_day`. **Balkonkraftwerk mit Modul-Kindern
(N-777, Werte-Regel N-536 wie der Live-Zwilling `live_tagesverlauf_service._bkw_kuerzung_slot`):** je Stunde trägt das BKW
über `kuerze_bkw_in_werte_map` nur `max(0, BKW − Σ Kinder mit Wert in dieser Stunde)`, Rest 0 ⇒ kein Wert; fehlt den Kindern
die Stunde, bleibt der BKW-Wert (Lücke gedeckt); als Kind zählt nur ein am Tag aktives Modul.
⚠ **Anders als der Peak (N-775, unten)**, der bei voller
Deckung die BKW-Entity gar nicht liest: hier bleibt der Rest beim BKW (die Summe ist der BKW-Wert), und
eine Stunde, in der das BKW 0,0 meldet und kein Kind einen Wert hat, verliert den BKW-Key (Rest 0) — beides wie im Live-Pfad.
Der technische Grund der Asymmetrie: der Tages-Peak summiert je Stunde die **Maxima** der Entities, und die Maxima verschiedener
Entities fallen auf verschiedene Minuten — eine Differenz der Maxima wäre kein Rest; deshalb liest der Peak bei voller Deckung
die BKW-Entity nicht (Entity-Regel), während Live und Kurve Werte derselben Stunde haben und den Rest bilden können (Werte-Regel).
Code: `_bkw_abtretung`, `_bkw_rest_einsetzen`. Auch die Serienwahl
`live_sensor_config.py::baue_investitions_serien` (Live-Kurve und LTS-Kurve) rechnet nicht: sie wählt je Investition
die Serien, behält je Entity eine (#227, Wallbox vor E-Auto) und lässt bei einer am Tag in Betrieb befindlichen Wallbox
die E-Auto-Serie weg (#356, N-555) — Phasen `_serien_je_investition`, `_pool_schutz`, `_emob_quelle` (RF-79).
Die Regel «Wallbox in Betrieb ⇒ Auto-Serie fällt» gilt für HA- und MQTT-Weg: beide rufen `emob_auto_verdraengt`
(der MQTT-Tagesverlauf über `_mqtt_emob_quelle`, N-779); in der
Mischform (Wallbox über HA, Auto über MQTT oder umgekehrt) gilt sie einmal über die Serien beider Wege (`_emob_quelle_ueber_beide_wege`).

#### Zählerlücken wie HA (ab v4.0.51)

Fehlt in Home Assistant eine Stundenzeile eines Zählers, zeigt HA die Energie der Lücke in der
ersten Stunde danach. eedc legt je Stunde genau das ab (G1: Σ Stunden = Tag = HA). SoT der
Slot-Rechnung ist **eine** Tabelle für Stunde und Tag (`services/snapshot/tages_tabelle.py`, gespeist
aus `ha_statistics_service.get_hourly_slots_for_day` bzw. im Standalone aus den Snapshots):

```
Anker(h)      = letzte Zeile mit sum vor Slot h (beliebig weit zurück; R1)
Slot h        = sum(h) − sum(Anker)              n = reale Stunden seit dem Anker (R2)
verworfen     wenn Slot < 0 (Rücksprung, R4)
              oder bei PV/Einspeisung Slot > kWp × 1,5 × Fenster (je Sensor und Achsensumme, R3)
Fenster       = Stunden seit der letzten Zeile desselben Sensors mit Delta ≠ 0 (ab Anker),
                nie unter n, der Anteil aus Nullzeilen höchstens 24 h (spannen.deckel_fenster_stunden)
spannen[achse]= n, nur für n > 1 (TagesEnergieProfil.spannen)
komponenten_kwh = Σ derselben Geräte-Slots (R5)
```

**Der Deckel prüft auf der PV-Achse nur die PV (seit 10.12.2026, Entscheid Gernot «Nur PV prüfen»).** Die Achse «pv»
trägt PV-Module, Balkonkraftwerke **und** sonstige Erzeuger mit Zähler (Kategorie `erzeugung_sonstiges`: BHKW, Windrad —
für die Bilanz gewollt). Die Schwelle kWp × 1,5 gilt nur der PV: der Zähler eines sonstigen Erzeugers wird weder je Slot
noch in der Achsensumme geprüft, und die Achsensumme der Stunde ist die der PV-Zähler (`tages_tabelle._OHNE_DECKEL`,
`_deckel_der_achsen`). Fällt die PV einer Stunde, fallen nur ihre Beiträge (`verworfen["pv"]`), die Menge des sonstigen
Erzeugers bleibt, wie die Quelle sie liefert. Das Fenster der Achse ist weiter das längste ihrer Sensoren (auch des
Erzeugers). Bis 10.12.2026 verwarf eine kleine PV neben einem BHKW, das allein über der Schwelle lag, jede Stunde des BHKW;
lagen PV und BHKW zusammen darüber, fiel die ganze Stunde samt PV (gemessen an einer Kopie, 2,8 kWp, BHKW 2,5 kW: Ist der
Prognose 4,1 statt 9,6 kWh). Ohne liefernden sonstigen Erzeuger rechnet der Deckel unverändert. Der Daten-Checker-Befund
«Unmöglicher Stundenwert» (`counter_spike_tag`) folgt derselben Regel: an einem Bestandstag, an dem ein sonstiger Erzeuger
geliefert hat, gibt es keine PV-Stundenmenge (`pv_ist_heute.pv_stunden_der_tage`), die PV-Achse dieses Tages bekommt keinen
Befund; die Einspeisung wird wie bisher geprüft. Gespeicherte Tage
ändern sich erst, wenn sie neu aufgebaut werden («Tag neu aufbauen», Werkbank).

Die Slot-Tabelle selbst (`get_hourly_slots_for_day`, Phasen `_slot_fenster`, `_anker_vor_fenster`, `_slot_werte`):

```
Fenster       = HA-Zeilen mit start_ts in [Vortag 22:00 − 5 min, heute 22:00 + 5 min], Index über lts_boundary_index
                (−1 … 23); sum NULL ist keine Zeile; zwei Zeilen auf einem Index (Herbst-Doppelstunde) ⇒ die spätere
Stand         = sum × Faktor(Einheit des Zählers)      Wh 0,001 · kWh 1 · MWh 1000 · GWh 10⁶; ohne/unbekannt 1
Anker(h)      = höchster belegter Index < h (W1, über den Index, nicht den Zeitstempel);
                sonst Index −1, sonst die letzte Zeile mit sum vor dem Fenster (SQL eine Abfrage,
                WebSocket rückwärts über 1 · 8 · 32 · 128 · 1024 Tage)
Slot h        = round(Stand(h) − Stand(Anker), 3)      n = 1 bei Slot h = 0 (R2), sonst max(1, round(Δstart_ts / 3600))
kein Anker    ⇒ beginnt die HA-Statistik im Fenster (HA führt keine Zeile davor), zählt die erste Zeile ab dem
                Anfangsstand 0 wie in HA (Regel «Anfangsstand 0», Abschnitt 1); nur wenn HA vor dem Fenster eine Zeile
                führt, die kein Anker ist (Polster-Zeile vor Index −1), bleibt der erste belegte Slot leer
```

Die Einheit wird **beim Lesen** umgerechnet (Fenster und Anker), die Differenz entsteht in kWh. Lesefehler (SQL oder
WebSocket) ⇒ Warnung im Log und ein leeres Ergebnis für alle Zähler des Tages.

**Tageswert je Gerät aus der Standreihe** (Bereichs-Leser `services/snapshot/bereichs_leser.py::lade_tageswerte_je_geraet`,
Wärme/Klima-Verlauf je Tag und Speicher-Netzladung im Monats-Rückfall; dieselbe Regel wie `get_tagesdetail_kwh` für einen
Tag, hier über einen Bereich mit **einer** Standreihe je Zähler):

```
Fenster(tag)  = [00:00, 24:00); an den Rückwärts-Tagen des Aufrufers [Vortag 23:00, 23:00) (N-435: die Tageszeile trägt
                ihren WP-Strom aus den HA-LTS-Slots)                                     — Phase _tagesfenster
Ränder        = die Menge aller Fenster-Enden; benachbarte Tage mit gleichem Fenster teilen ihren Rand
Reihe         = EINE Abfrage je Zähler über [erster Rand − 5 min, letzter Rand + 5 min] (Snapshot-Tabelle)
Stand(Rand)   = der Stand der Reihe, der dem Rand am nächsten liegt (±5 min); fehlt er, die Heilungs-Kaskade get_snapshot
                (HA-Langzeitstatistik → MQTT-Backup, schreibt zurück) — nur für die fehlenden Ränder
Anker (R1)    = fehlt Stand(Beginn) und ist Stand(Ende) da: der letzte Stand der Reihe vor dem Beginn, sonst der letzte
                Stand beliebig weit zurück (letzter_stand_vor); die Energie der Lücke gehört zu diesem Tag (wie HA)
Tageswert     = tageswert_aus_reihe(Anker bzw. Stand(Beginn), Stand(Ende), Stände dazwischen) = max(0, Ende − Anfang);
                Rücksprung (Randdifferenz < −Toleranz oder fallende Folge, auch ein Tagesreset) ⇒ kein Tag;
                über eine Fortsetzungs-Naht je Abschnitt, dann Σ (tageswert_ueber_abschnitte, «Naht» unten)
                                                                                          — Phase _randstaende
Kanal zuerst  = nur mit kanal_zuerst (Speicher-Netzladung der Monats-Fakten): je Zähler und Tag das Δ des eigenen
                Kanals über das Fenster des Tages, wo er es wirklich deckt (gedeckt_von ≤ von und gedeckt_bis ≥ bis —
                keine Marke möglich, «Kanal vor Reihe» unten); sonst wie oben           — Phase _tageswerte_des_feldes
Gerät         = Gerätefeld ODER Σ der Innengerät-Kopien (geraetefeld_oder_innengeraete, nie addiert); laufen mehrere
                (typ, feld) eines Geräts in denselben Ausgabe-Key, addieren sie sich       — Phase _auffalten
übersprungen  = Gerät None · E-Auto mit Parent (die Wallbox misst die Ladung, sonst Doppelzählung) · Feld ohne Zähler
                (feld_hat_zaehler, auch Quelle «keine»)                                   — Phase _geraete_aufloesung
```

Ein Tag ohne Anfangs- oder Endstand und ein Tag mit Rücksprung **fehlen** im Ergebnis `{datum: {ausgabe_key: {inv_id: kWh}}}`
— keine 0 als Platzhalter (ADR-002/P4); der Rücksprung steht als Debug-Zeile im Log. Die Hülle `lade_tageswerte_je_feld`
summiert die Geräte. Proben: `test_waerme_verlauf_bereichs_leser.py`, `test_zaehlerluecken_waerme_leser.py`,
`test_rf56_kanal_leser_phasen.py`.

**Zählerstand springt** (Daten-Checker `ha_zaehlerstand_springt`, Regel `core/berechnungen/zaehlerstand_sprung.py`, Erzeuger
`datenquelle/standsprung.py`; Sensorwechsel U2 Lauf c, Rechenweg F12, Leitlinie Gernot 19.11.2026): führt Home Assistant nach einem
Gerätetausch dieselbe Entität weiter, zählt es den Sprung des Zählerstands als Menge der Stunde — einen Sprung nach oben ganz, einen
Neubeginn, der nicht bei 0 liegt, mit dem ganzen neuen Stand. eedc rechnet wie HA und berichtigt nichts; der Befund nennt Feld,
Sensor, Stunde und Menge.

```
je Zeilenpaar (r0, r1) EINES Spiegel-Abschnitts (dieselbe Statistik; ein Paar über eine Wechselstelle ist nie ein Sprung):
z      = Zuwachs, den eedc zählt: Mengen-Zähler Δ sum, Stand-Zähler Δ state
ref    = größter Tageszuwachs (Σ positiver z je lokalem Kalendertag) in [Tag − 365, Tag); < 14 Tage mit Zuwachs ⇒ jung, kein Befund
ruhe   = Tage seit der letzten Zeile mit z > 0, mindestens 1
Maß    = z / (ref × ruhe)                                                       (zaehlerstand_sprung.mass)
Neubeginn nicht bei 0 = state1 < 0,9 · state0 (state0 ≥ 1) und Maß > 3
Sprung nach oben      = |Δ sum − Δ state| ≤ 0,01 + 0,01 · |Δ sum| und Maß > 10
                        und (reif ODER z > Grenze × Stunden der Zeile)                 (U3-K, Nachmessung B2, Bauplan Nr. 158)
reif                  = der Abschnitt reicht 365 Tage zurück ∧ ≥ 14 Tage mit Zuwachs ∧ ref ≥ 1   (zaehlerstand_sprung.reif)
Grenze                = max(100 kWh, 1,5 × kWp) — nur kWh-Felder; dieselbe Schwelle wie der Deckel
                        (snapshot/plausibility.schwelle_pv_einspeisung_stunde_kwh, heutige kWp; zaehlerstand_sprung.grenze_unmoeglich);
                        eine Zeile nach einer Zählerlücke trägt n Stunden ⇒ n × Grenze (grenze_der_zeile, wie die Spanne dort);
                        gilt auch am jungen Zähler, sobald der Bezug einen Tag mit Zuwachs hat
ausgenommen           = Rückkehr-Zeilen des Musters «kurz 0 und zurück» (ha_sprung.rueckkehr_stunden — ha_zaehlersprung)
```

**Schwellen aus Messfrage M4** (19.11.2026, Produktiv-Kopie 12 Spiegel-Abschnitte, 137 450 Paare 31.10.2024–15.11.2026; Saat-Satz
26 Abschnitte; die Text-GM-Sätze haben keinen Spiegel): größtes Maß 1,32 (ein Ladevorgang), Neubeginn-Arm bei keinem Paar über 0;
Saat 0,79. Mit 30 statt 365 Bezugstagen erreichte ein Frühjahrstag mit 13,3 kWh Netzbezug in einer Stunde nach einem Monat mit
höchstens 0,4 kWh am Tag das Maß 32, mit 3 statt 14 Tagen mit Zuwachs der erste Sonnentag eines jungen Einspeisezählers 44.
Lab-Soll: +2 001 auf Zählern mit 6,85 / 24 / 160 kWh am Tag ⇒ 292 / 83 / 12,5; Rate 1,8 kWh je Stunde ⇒ 46; Neubeginn bei 300 mit
Rate 2,04 ⇒ 6,2. Eine Nachholstunde nach einer Lücke und ein großer Verbrauch nach langer Ruhe teilen sich durch ihre Ruhezeit
(Wallbox 11 kWh nach 30 Tagen: 0,4). **M4 erweitert (U3-K, Nachmessung B2):** ein Bezug aus Standby macht die erste gewöhnliche
Stunde zum Sprung — fünf Gegenfälle (Wallbox 39 Tage Standby 5 W, dann 4 × 11 kWh: Maß 91,7; Klima, Wärmepumpe, PV nach Schnee,
Messsteckdose: 16,7 · 13,0 · 33,3 · 37,5) und an der Produktiv-Kopie, als hätte die Statistik an einem von 362 Stichtagen
(01.11.2024–24.10.2026, alle zwei Tage) erst begonnen, 10 Fund-Stunden bei 19 Stichtagen (Einspeisung im Winter bis 7,99 kWh,
Netzbezug 13,31 kWh; `golden-master/sensorwechsel-saat/nm-u3/prod_jung.py`). Mit «reif ODER Grenze» schweigen alle fünf und die
Stichtag-Probe zeigt **0** Fund-Stunden (Anlage 12,3 kWp ⇒ Grenze 100); mit der Grenze je Zeile ohne die Stunden der Zeile bliebe
eine: PV 05.11.2025 18:00, 134,3 kWh nach 129 Stunden ohne Zeile (die Menge der Zählerlücke). Die Lab-Sprünge (+2 001) melden über
die Grenze weiter, auch am jungen Zähler. **Wirkung des Handgriffs:** «Summe anpassen» in HA senkt die Summe ab der Stunde; nach
«Aus Home Assistant neu übernehmen» ist Δ sum der Stunde klein bzw. ungleich Δ state — kein Befund. **Stand-Zähler** (Gas, Wasser,
Öl, Kilometerstand): eedc rechnet mit `state`, «Summe anpassen» ändert nur `sum`; der Befund ist dort eine Auskunft (INFO) und nennt
die Wege nach Entscheid E2 (Bauplan Nr. 139); ein fallender Stand ist dort nie ein Fund (eedc zählt keinen negativen Zuwachs als
Sprung; den Bruch nennt `zaehlerstand_reihe_bruch`). **Benannte Grenzen:** (a) ein Sprung unter der Grenze (100 kWh bzw. 1,5 × kWp)
in einem Zähler, dessen Statistik kein Jahr zurückreicht oder der dort keinen Tag mit 1 kWh hatte, bleibt still — ebenso jeder
Sprung eines solchen Stand-Zählers in m³, l oder km (dort gibt es keine Grenze); ein Neubeginn in einem Zähler, der im Jahr davor
an weniger als 14 Tagen gezählt hat; (b) mehrere Sprünge desselben Zählers im Bezugsfenster heben die Vergleichsgröße —
ein zweiter Sprung erscheint nach der Berichtigung des ersten; (c) die erste Zeile einer neuen Statistik (oben, Grenze (6));
(d) seit U3-K3 (K2-B5) **ohne Bezug meldet der Arm über der Grenze am ersten Tag eines Abschnitts jede Stunde über max(100 kWh,
1,5 × kWp)** — ein Großverbraucher, dessen Zähler in eedc neu beginnt, erscheint dort je Stunde, ab dem zweiten Tag nicht mehr
(gemessen am reinen Kern, `golden-master/sensorwechsel-saat/nm-u3k3/kern_a3_nm.py`, U3-K4 am Arbeitsbaum wiederholt: frisch
150 kWh je Stunde bei 30 kWp 0 → 23 Fund-Stunden; Gewerbe 120 kWh je Stunde 8–18 Uhr 0 → 10; ein Jahr Stillstand, dann 150 kWh
je Stunde 0 → 23; Haushalt, 500 kWp mit 400 kWh je Stunde und +480 nach 5 Stunden Lücke 0 → 0; echte Sprünge +2 000 bzw.
+150 am ersten Tag jetzt gemeldet, wie gewollt). Gilt auch für den Befund aus Home Assistant (dort filtert keine Regel der
Rohstände); nicht gebaut (Bauplan Nr. 165, P7).
Proben: `test_sensorwechsel_u2c_proben.py`; Wirkung `test_daten_checker_handgriff_wirkt.py::test_w11_ha_zaehlerstand_springt_wirkt`.

**Gespeicherter Monatswert passt nicht mehr** (Daten-Checker `monatswert_ueberholt`, Erzeuger `datenquelle/monatswert.py`, Vergleich
`core/berechnungen/monatswert_vergleich.py`; Rechenweg G2): Warnung mit «Monat öffnen».

```
berührt      = Monate ab ab_ts jeder gültigen Fortsetzung («bleiben», «Zähler getauscht»), der Spur einer Übernahme (N6)
               und der Spur des Nachholens (konsistenz.NACHGEHOLT, N-865)
               je bis min(letzter abgeschlossener Monat, Monat von eingetragen_ts bzw. des Nachholens)  (U3-K, B5)
gespeichert  = Monatsdaten.einspeisung_kwh / netzbezug_kwh (Regel N-739 «erfasst») bzw. InvestitionMonatsdaten.verbrauch_daten[feld]
Quelle       = Kanal-Δ über den Kalendermonat, nur bei echter Deckung (kanal/feld_leser.kanal_feldwerte_je_fenster)
Zeile        ⇔ berührt ∧ gespeichert ∧ Quelle ∧ |Quelle − gespeichert| ≥ 1 kWh (MONATSWERT_TOLERANZ_KWH = Import-Vorschau)
```

«Gespeicherten behalten» im Formular (`geprueft_gegen`) wirkt hier nicht (Entscheid Gernot 11.12.2026): ein bestätigter Monat
bleibt Warnung, Meldung und Details wie ohne Bestätigung — Hinweise des Daten-Checkers sind nicht quittierbar. Die Bestätigung
gilt nur im Formular (Etikett «geprüft (weicht vom Sensor ab)»).

Ein Wechsel ohne Grund berührt nichts (dort rechnet eedc wie vorher); an der Produktiv-Kopie (eine Wechsel-Zeile ohne Grund) 0
Zeilen, ohne Berührt-Filter und Vergleich wären es die 41 gespeicherten Monate des Schlüssels. «Bis zum Monat des Eintrags» (Rechenweg)
gilt seit U3-K (Nachmessung B5) über `zuordnung_wechsel.eingetragen_ts` (wann eedc die Zeile eingetragen hat; Vorgabe der Spalte): berührt sind die Monate bis zu diesem Monat — einen späteren Monat hat der Anwender schon
mit dem Wechsel gespeichert; ohne die Grenze kam jeden Monat ein neuer Befund (Tausch 10.01.2025 ⇒ 22 Monate am 20.11.2026). Eine
Bestandszeile ohne Zeitpunkt (`NULL`) berührt wie vorher jeden abgeschlossenen Monat ab dem Wechsel. **Benannt:** der Anlagen-PV-Zähler (`basis:pv_gesamt`, P7) und Felder ohne Kanal werden nicht geprüft;
am Gerät springt «Monat öffnen» zum Gerät, nicht zum Feld.

**Fester Tageswert am Tag des Tauschs** (Rechenweg G3): «Zähler getauscht» nennt den Satz nur, wenn die Tageszeile des Bestandstags
der Stunde vor `ab_ts` den Schlüssel trägt (`verwerfen_vor_quellbeginn.tz_keys_der_zeile`), mit Tag und Wert. **Benannt:** eine
zweite Lage von G2 «Tag neu aufbauen» braucht eine neue Rechnung (was der Tag neu gebildet ergäbe) und ist nicht gebaut.
Proben: `test_sensorwechsel_u3a_proben.py`.

**MQTT-Zählerstände — welcher Stand geschrieben wird** (Harte Regel «Zähler und HA-Parität» Nr. 1–3, Etappe 1 Lauf 4;
`services/mqtt_inbound_service.py::MqttInboundCache._energie_nachricht`, `energie_staende_fuer_snapshot`;
`services/mqtt_energy_history_service.py::snapshot_energy_cache`). Ein Energie-Topic trägt einen Zählerstand nur als
endliche Zahl. Kommt etwas anderes (leer, «unavailable», «unknown», `nan`, `inf`), wird der Eintrag als ungültig markiert:
Schlüssel und letzter gültiger Stand bleiben für Live, Monatsabschluss und Daten-Checker, der Snapshot schreibt für ihn
keinen Stand, bis wieder eine Zahl kommt — wie eine Stunde ohne gültigen Zustand in Home Assistant keine Statistik-Zeile
hat (HA-PARITAET §1). Ein gültiger Stand, der seit dem letzten Snapshot einging und dem eine Nicht-Zahl folgte, wird einmal
geschrieben, zum Zeitpunkt seines Eingangs. Ist der Broker getrennt (`cache.verbunden` falsch), schreibt der Snapshot
nichts. Ein Sender, der verbunden ist und nichts Neues meldet, bleibt gültig: sein letzter Stand wird weiter geschrieben
(Stunde mit Änderung 0, keine Altersgrenze). Eine Stunde ohne Rohstand hat keine Kanal-Zeile; ein Tag ganz ohne Zeile hat
für den Zähler keinen Wert («—», auch solange die Lücke andauert — seit 19.12.2026; vorher erst, sobald der Zähler wieder lieferte) und steht im Daten-Checker (`zaehler_ohne_tageswerte`, PV: `pv_zaehler_ohne_stundenwerte`);
die Menge der Lücke steht in der ersten Stunde mit Stand, der Monat bleibt unverändert. Bis 19.12.2026 verwarf der Empfang eine
Nicht-Zahl, der Snapshot schrieb den alten Stand weiter (Stunden mit Menge 0 statt ohne Zeile), `nan`/`inf` gingen als Stand
durch, und ein getrennter Broker schrieb weiter. Proben: `test_p433_2b_k3_mitschrift.py`
(`test_energie_snapshot_nur_gueltige_staende_wie_ha`), `test_funde_e.py::test_e1_mqtt_wallbox_mit_luecke_zaehlt_wie_die_quelle`.

**MQTT-Live «Heute», PV mit Summe 0:** trägt die Karte einen PV- oder Balkonkraftwerks-Einzelwert, steht die PV des Tages
auch mit 0 (`mqtt_energy_history_service._compute_deltas`, wie der Home-Assistant-Zwilling `live_history_service._pv_zaehler_kwh`);
ohne Einzelwert bleibt es beim Anlagen-Topic bzw. bei keinem Wert. Bis 19.12.2026 fehlte die PV bei Summe 0.

**Sensorwechsel bei MQTT — Rohstand ist die Quelle** (Sensorwechsel U3 b, Rechenweg G4/G5/G7, Bauplan Nr. 150, Entscheide E1–E6).
Bei MQTT ist der Rohstand (`mqtt_energy_snapshots`, alle fünf Minuten der zuletzt gemeldete Stand, 31 Tage) die Quelle; eedc führt
daraus je Stunde die Summe nach Home Assistants Regel (Kanal «Eigene Summe»). Eine Periode endet an einem Eintrag mit dem letzten
Rohstand davor und beginnt mit dem ersten ab dem Eintrag; zwischen zwei Perioden entsteht keine Differenz, und solange Rohstände
vorliegen, fällt keine Stunde weg. Ohne Eintrag zählt der Niveauwechsel nach der Summenregel, und der Daten-Checker nennt Stunde,
Menge und Handgriff.

```
Rand-Stände (G5; core/berechnungen/rohstand_rand.py, Laden services/zuordnung_wechsel/rohstand.py):
  stand_alt_ende = letzter Rohstand vor erklaert_ts, stand_neu_null = erster ab erklaert_ts (wörtlich, nie interpoliert),
  ansatz = schnitt an der Wechsel-Zeile (Grund «Fortsetzung», davor und danach MQTT auf demselben Schlüssel)
  Reihe:  Stände ab ab_ts + (stand_alt_ende − stand_neu_null)                                  (zeitpunkt.rand_versatz)
  Kanal:  Naht-Stunde = (stand_alt_ende − Stand der Zeile davor) + (Stand der Naht-Zeile − stand_neu_null)
          Quellzeile ab der Naht-Stunde, Versatz-Verschiebung = Menge − (Wert Naht − Wert davor)  (naht.nachtrag_fortsetzung)
  «Zähler getauscht» MQTT: in der Stunde von «Getauscht am» alle Paare aufeinanderfolgender Rohstände mit Höhenwechsel
          (rohstand_rand.hoehenwechsel; U3-K B7: Rückgang < −0,01; nach oben, wenn die Leistung größer ist als 10 × die größte
          Leistung der gewöhnlichen Schritte der 24 h davor UND als die Grenze max(100 kWh, 1,5 × kWp) je Stunde — dieselbe
          wie «Zählerstand springt»; andere Einheit: 10 × davor und Schritt > 1; U3-K2 P-2: Leistung = Schritt ÷ Zeit seit
          der Stand zuletzt anders war — vom ersten Rohstand mit dem Wert vor dem Schritt bis zum Rohstand danach, höchstens
          bis 24 h vor der Stunde (rohstand_rand.seit_dem_letzten_anderen); ein gewöhnlicher Schritt behält seine fünf
          Minuten, eine Nachholmenge nach Stille teilt sich durch die stille Zeit; U3-K3 K2-B1: «gewöhnlich» = selbst kein
          Höhenwechsel, in Zeitfolge — rohstand_rand._hoehenwechsel_alle; die Rückkehr eines ersten kurzen Nullstands hebt
          den Vergleich nicht, ein zweiter binnen 24 h bleibt ein Höhenwechsel; mit und ohne Grenze dieselbe Regel)
          Bauplan Nr. 166 (Entscheid Gernot 20.11.2026, ersetzt Nr. 163 A2 und Nr. 165 (1)–(3)): die Erkennung zeigt, sie
          entscheidet nicht — bei MQTT entscheidet der Anwender, ob an einer Zeit ein Tausch eingetragen wird:
            R1 (alle Wege)  = Höhenwechsel nach Leistung in der Stunde (oben): Rand-Stände = letzter Stand vor dem ERSTEN, erster
                              Stand nach dem LETZTEN Höhenwechsel der Stunde (U3-K B1, sprung_der_stunde, rohstand.sprung_um;
                              die Stände dazwischen gehören keinem der zwei Zähler); Satz SATZ_FORTSETZUNG_ROH
            R2 (Dialog)     = sonst: letzter Rohstand vor «Getauscht am» und der NÄCHSTE Rohstand danach mit ANDEREM Wert
                              (rohstand.naechster_anderer_um; ein still wiederholter Stand ist kein Stand des neuen Zählers;
                              Sitzung 5, Bauplan Nr. 168: ohne Zeitgrenze, bis zum letzten gespeicherten Rohstand); liegt er in
                              einer Stunde mit eindeutigem Höhenwechsel (auch jedem Rückgang), gilt dort R1 (K4-B2); gibt es
                              keinen, trägt der Dialog nicht ein (noch_nicht_gemeldet, SATZ_NOCH_NICHT_GEMELDET); «Getauscht
                              am» rückt auf den anderen Stand; dazu SATZ_EIN_EINTRAG («Für die Stunde bis … Uhr ist danach kein
                              weiterer Tausch eintragbar.» — zaehler_getauscht._schon vergleicht ab_ts); Paar =
                              (Stand unmittelbar davor, anderer Stand); Satz SATZ_SCHRITT («ändert sich zwischen … und … Uhr von
                              … auf …») bzw. SATZ_SCHRITT_STILL (der Stand davor wurde mindestens einmal wiederholt, still_seit)
                              mit der Menge, die nach dem Eintrag nicht zählt (menge_des_schritts, zwei Nachkommastellen), dazu
                              GENAU EIN Hinweis: hebt sich der Schritt ab (rohstand.abgehoben_am) «Ob das ein Tausch ist oder
                              eine gezählte Menge, erkennt eedc nicht.», sonst «Einen Sprung sieht eedc an dieser Zeit nicht.»
            hebt sich ab    = (nur Hinweis und Befund, nie Sperre; rohstand_rand.abgehoben) ein Schritt nach oben trägt
                              ≥ EINZELSCHRITT_ANTEIL (0,9) × Σ der Schritte nach oben seiner Stunde UND seine MENGE >
                              SPRUNG_FAKTOR (10) × die größte Menge der gewöhnlichen Schritte nach oben (selbst kein
                              Höhenwechsel) der 24 h davor (hebt_sich_ab; ohne solchen Schritt ja)
          gesperrt bleiben nur: eine negative Menge der Naht-Stunde (negative_menge; naht.nachtrag_fortsetzung schreibt sie nie),
          ein noch nicht gemeldeter neuer Zähler (Sitzung 5) und «Dieser Tausch ist schon eingetragen.»; die Ablehnung «kein Sprung
          zu sehen» (kein_sprung, U3 b bis U3-K4) entfällt. Ein Eintrag «Zähler getauscht» trägt seine Rand-Stände seit Sitzung 5
          immer selbst; der Stundenlauf (rohstand.rand_im_stundenlauf mit rohstand.rand_der_naht: R1, endet die Spanne an der
          Naht, sonst rand_um) setzt sie nur noch für «bleiben». Gemessen (Sitzung 5): 30 h stumm, gewählt 07.06. 10:00, neuer
          Zähler 08.06. 11:10 ⇒ Eintrag dort, Tag 7,65 (U3-K4: Eintrag ohne Wirkung, 97,65); Eintrag um 10:32 für 10:22, neuer
          Stand erst 13:20 ⇒ um 10:32 kein Eintrag, ab 13:20 12,6 in Kanal, Reihe und Tagesansicht (U3-K4: 312,6); gewählt 09:30,
          neuer Zähler ab 0 bzw. +2 000 um 10:20 ⇒ R1-Satz, 13,2 (U3-K4: Satz mit −5 048,20 kWh).
          Gemessen (Welten der Nachmessung U3-K3, 0,6 kWh je Stunde, Takt = Minuten zwischen zwei gemeldeten Ständen):
          Takt 60 gewöhnlich, «Getauscht am» 10:20 ⇒ eintragbar am Schritt 11:00 (0,60 kWh, «Einen Sprung sieht eedc …»),
          danach 13,8; Takt 60 Tausch +2 000 bzw. +90 um 10:20 (sichtbar 11:00) ⇒ ein Eintrag am Schritt 11:00, 13,8;
          Takt 30/15 ⇒ eintragbar am nächsten anderen Stand (10:30; 14,1 bzw. 14,25); ganzzahliger Stand ⇒ 11:20 bzw. 13:00
          mit «Einen Sprung sieht eedc …»; Stunde mit zwei Rohständen ⇒ «zwischen 10:00 und 10:55», 0,55 kWh, «Ob das ein
          Tausch ist …», 13,85; kleiner Versatz +3 ⇒ eintragbar, 3,05 kWh, «Einen Sprung sieht eedc …», 14,35
  «bleiben» zwischen zwei MQTT-Quellen (R3, Bauplan Nr. 166): im Stundenlauf an dieser Naht R1, sonst die zwei Stände um
          den verzeichneten Zeitpunkt (rohstand.rand_der_naht → rand_um) (gemessen sofort: Takt 60 14,4 · ganzzahlig 15,0 ·
          Last 6 kWh im Takt 15 20,4 · Takt 5 14,35); nach «bleiben» ist in derselben Stunde kein Tausch eintragbar, benannte
          Grenze (j)
  ohne Rohstände (älter als 31 Tage): wie vor U3 (die Naht-Stunde zählt keinen Zuwachs)

Zählerstand springt (MQTT) (G4; Erzeuger services/daten_checker/datenquelle/mqtt_standsprung.py):
  je Quell-Abschnitt eines MQTT-Kanals (Familie Mitschrift, statistic_id = MQTT-Schlüssel, nicht der Nachbau aus HA-Ständen)
  der Kern zaehlerstand_sprung (Neubeginn > 3, Sprung > 10 mit «reif ODER Grenze», oben; U3-K3 K2-B5: über der Grenze auch
  ohne Tag mit Zuwachs im Bezug — ein neuer Abschnitt nach einem Eintrag —, dort Maß 0) + Arm «Rückgang» (Zuwachs < −0,01,
  ohne Maß) + Arm «Zwischenstand» (U3-K B4: Δ sum − Δ state ≥ 0,9 × Stand davor, Δ state ≥ 0, Stand davor ≥ 1, ohne Maß —
  kurz 0 oder ein fremder Stand in der Stunde; ein Tageszähler fällt in seiner Neubeginn-Stunde und trifft ihn nie); am
  Stand-Kanal Δ state, ohne Rückgang- und Zwischenstand-Arm; ausgenommen «kurz 0 und zurück» (ha_sprung.rueckkehr_stunden),
  «kurz tiefer und zurück» (_kurz_tiefer: der Stand fällt um weniger als 10 % — U3-K B3, tiefer zählt HAs Regel als
  Neubeginn — und ist in der nächsten Zeile wieder mindestens auf der Höhe davor); Fenster: der ganze Kanal (E2)
  Bauplan Nr. 163/166: den Arm «Sprung» bestätigt für eine Stunde mit Rohständen die Regel der Rohstände
  (mqtt_standsprung._bestaetigt): R1 (rohstand.sprung_um) oder ein Schritt der Stunde hebt sich ab
  (rohstand.abgehoben_in_der_stunde); sonst kein Befund (Ladung über die Stunde); ohne Rohstände (älter als 31 Tage)
  entscheidet der Kern; «Getauscht am» des Knopfs = erster Stand nach dem Höhenwechsel bzw. am Schritt, der sich abhebt;
  U3-K4 (K3-B2): steht der Fund nur auf einem solchen Schritt, sagen die Details, dass eedc Tausch und gezählte Menge nicht
  unterscheidet (SATZ_SPRUNG_EINZELSCHRITT mit Zeit, Ständen und Menge des Schritts, zwei Nachkommastellen;
  SATZ_WARUM_EINZELSCHRITT: «War es gezählte Menge, stimmt der Wert, und es ist nichts zu tun.»); Schwere, Code, Knopf gleich
  zaehler_ruecksprung lässt einen Rücksprung aus, dessen Kanal-Stunde (Stand − 1 h … Stand) G4 als Neubeginn/Rückgang nennt
  PV-/Einspeise-Feld wie jedes andere: seit WEGB-K (K7) deckelt die Eigene Summe nicht mehr — G4 nennt den Sprung
  (Δ sum = Sprung + Menge); eine schon gedeckelt geschriebene Stunde aus der Zeit davor (Δ sum = 0) nennt G4 nicht
```

**Gemessen** (Saat des Rechenwegs, `golden-master/sensorwechsel-saat/u3b/`; Netzbezug 12,0 je Tag, Ereignis 10:20): «Zähler
getauscht» sofort wie später und für Sprung +2 000, Neubeginn bei 300 und −4 %: Naht-Stunde 0,458, Tag 11,958 in Kanal, Reihe und
Tagesansicht (vorher 11,5 bzw. Reihe 11,5 bei sofort); Topic-Wechsel «bleiben» sofort 11,958 (vorher 11,958/11,5). M1: Kern an der Saat +2 000,5 (Maß 166,7), Neubeginn 300,458
(25,0), Rückgang −206,9 (Arm C). M2: Stundenlauf «Eigene Summe» über die MQTT-Rohstände der GM-Sätze r27, r28, kanal, pruef
(28–33 MQTT-Abschnitte, ≈ 1 150 Paare): 0 Funde, 0 Rückgänge unter −0,01. **E5:** Home Assistant ↔ MQTT bekommt keine
Rand-Stände (wie bisher, die Prüf-Antwort sagt es: `rohstand.SATZ_BLEIBEN_HA_MQTT`). **E4:** Live «heute/gestern» rechnet bei MQTT
aus den Rohständen (`mqtt_energy_history_service._compute_deltas`, negative Differenz = Zählerstand) und zeigt den Sprung für
den Tag des Sprungs («heute», am Tag danach «gestern») weiter (Saat: 2 012,0 bzw. 306,8 bzw. 4 984,6 vor und nach dem Eintrag) — Befund und Dialog sagen es; nicht gebaut (benannte Grenze G6). **Benannte Grenzen:** (a) G6 Live (oben);
(b) G10 der MQTT-Monatsabschluss-Vorschlag liest die Reihe (ein Sprung erscheint dort als Vorschlag); (c) ein Tausch in der
doppelten Herbststunde — die Rohstände tragen örtliche Zeit ohne Zone, beide Durchläufe der Stunde mischen sich (Saat: Kanal
7 025,9, am HEAD 7 025,5; am selben Tag außerhalb der Stunde 12,458 = 25 Stunden); (d) «bleiben» sofort, wenn die neue Quelle schon
vor dem verzeichneten Zeitpunkt sendet: der Stundenlauf teilt am Zeitpunkt, Kanal und Reihe zählen den Sprung (wie vor U3 der
Kanal); (e) entfällt seit Fund-Päckchen F — Mischform HA/MQTT: «Quelle je Feld» gilt an Kanal-Tagen (D, `kanal/bilanz_adapter.zaehler_eintraege`) und an Tagen ohne Stundenwerte (F, `lts_aggregator.lts_tagestabelle` mit `_mqtt_neben_ha`); (f) die Reihen-Leser
(`reader.delta`) zeigen an den Tagen einer verworfenen Zeit keinen Wert (wie am HEAD; die Tagesansicht liest den Kanal);
(g) entfällt seit U3-K4 (Bauplan Nr. 166) — «zwei vergleichbare Schritte in einer Stunde» und «ein kleiner Sprung nach oben ist
nicht eintragbar» (U3-K B7 bis U3-K4): der Dialog trägt auf das Wort des Anwenders ein und sagt, ob er einen Sprung sieht. Neu
benannt: **ein kleiner Sprung an einem jungen Zähler hat keinen Befund, ist aber eintragbar** (+3 kWh bei 0,6 kWh je Stunde: kein
Befund, der Dialog trägt mit «Einen Sprung sieht eedc an dieser Zeit nicht.» ein, 14,35); ebenso hebt sich am stündlich
sendenden Publisher bei einer Ladung über mehrere Stunden (22 kWh je Stunde, 10–13 Uhr, reifer Zähler) nur die erste Stunde ab —
der Befund nennt 11:00, nicht 12:00 und 13:00 (Bericht U3-K4 H-1); (h) entfällt seit U3-K2 (P-2) — eine Nachholmenge nach langer
Stille ist kein Höhenwechsel; seit U3-K4 ist sie im Dialog eintragbar mit dem Satz zur stillen Zeit und der Menge; (i) die Spanne gilt je Stunde — ein
fremder Stand über die volle Stunde hinweg (10:50 bis 11:10) braucht zwei Einträge, G4 nennt nach dem ersten die zweite Stunde
(U3-K3 K2-B5, gemessen: 14,15); (j) seit Sitzung 5 benannt: **je Stunde und Feld ein Eintrag** — ein zweiter «Zähler getauscht»
in derselben Stunde und «Zähler getauscht» nach «Bisherige Werte bleiben» in derselben Stunde sagen «Dieser Tausch ist schon
eingetragen.» (zaehler_getauscht._schon vergleicht ab_ts; zwei Nähte je Stunde sind nicht gemessen); (k) «bleiben» sofort,
wenn der neue Zähler schon vor dem verzeichneten Wechsel auf demselben Schlüssel sendet (Nachmessung U3-K4, K4-B3: neuer
Publisher ab 10:20, Wechsel 10:22 verzeichnet; +2 000: 2 014,35, kein Befund; ab 0: Kanal 14,3, Reihe «—» — der Stundenlauf
nimmt die Spanne nur, wenn sie genau am Zeitpunkt endet; der damalige Vergleichsweg «nachgetragen», 14,35, ist seit Sitzung B2
entfernt); (l) der Eintrag
«Zähler getauscht» geht erst, wenn der neue Zähler gemeldet hat (Sitzung 5) — davor sagt der Dialog es und trägt nichts ein.
**Gemessen U3-K** (`golden-master/sensorwechsel-saat/u3k/`, 20 Tage Vorlauf, Netzbezug 0,5 kWh je Stunde, Ereignis 10:20): Gerät
meldet fünf Minuten 0 · anderes Gerät zehn Minuten 300 · neues Gerät erst 0, dann 300 ⇒ nach dem Eintrag 11,917 · 11,875 · 11,917
in Kanal, Reihe und Tagesansicht (U3 b: −5 005,208 · −4 705,25 · 311,958); Wallbox 22 kW nach 20 Tagen Standby: G4 still, der
Dialog lehnte damals ab (U3 b: 1,833 kWh echter Verbrauch gestrichen; seit U3-K4 trägt er auf das Wort des Anwenders ein und
nennt die Menge); ein Gerät sendet eine Stunde den halben Stand: G4 nennt Neubeginn
und Sprung (U3 b: still, Tag 5 257,1).
**Gemessen U3-K2** (`golden-master/sensorwechsel-saat/u3k2/test_p3_mess.py`, MQTT-Kanal mit 400 Tagen Geschichte, Rohstände der
letzten zwei Tage, Schritt um 10:20): reifer Zähler 1,5 kWh am Tag, 200 kWp (Grenze 300 kW), +20 kWh in fünf Minuten (240 kW) —
G4 nennt die Stunde (Maß 13,4), am HEAD öffnete der Knopf den Dialog mit 10:00 und der Dialog lehnte ab, jetzt nennt G4 10:20 und
der Dialog trägt ein; reifer Zähler 1,2 kWh am Tag, Stand nur zur vollen Stunde, +15 kWh nach 20 Minuten Stand (45 kW, Maß 12,6)
ebenso; Wallbox 22 kW nach Standby und Nachholmenge nach 1 h · 3 h · 30 h Stille: kein Befund, der Dialog lehnte damals ab (am HEAD nahm
er die Nachholmenge nach 30 h an; seit U3-K4 eintragbar mit dem Satz zur stillen Zeit und der Menge).
**Gemessen U3-K3** (`golden-master/sensorwechsel-saat/u3k3/`, Welten der Nachmessung `nm-u3k2/test_nm_k2_mqtt*.py`: Netzbezug
0,6 kWh je Stunde, Tag 14,4, Ereignis 10:20): zwei kurze Nullstände 10:20 und 15:20 ⇒ zwei Befunde (10:25, 15:25), nach beiden
Einträgen 14,2 in Kanal, Reihe und Tagesansicht (U3-K2: 5 066,65, die Reihe kippte); 23 h später ⇒ 14,3 · 14,3; zwei in einer
Stunde ⇒ 14,1; reifer Zähler + 22 kW 10–13 Uhr ⇒ kein Befund (U3-K2: drei, der Knopf strich 1,833 kWh), Tag 67,05; 2 h stumm +90
⇒ kein Befund, der Dialog trägt mit dem Satz zur stillen Zeit ein, 13,2 (U3-K2: abgelehnt, 104,4); 3 h stumm +15 ⇒ 12,6; neues
Gerät drei Stunden 0, dann 300 bzw. 80 ⇒ zweiter Eintrag 13:20 geht, 12,55; 30 h stumm +2 000 ⇒ der Dialog trägt um 10:22 sofort
ein; Fremdstand 777 von 10:50 bis 11:10 ⇒ nach dem ersten Eintrag bleibt der Befund 11:10, nach beiden 14,15.
Proben: `test_sensorwechsel_u3b_proben.py`, `test_sensorwechsel_u3k_proben.py`, `test_sensorwechsel_u3k2_proben.py`,
`test_sensorwechsel_u3k3_proben.py`; Vitest `F/components/live/SensorwechselMqttSprung.test.tsx`.

- **Stundenverbrauch** (R6) nur, wenn PV, Netzbezug und Einspeisung **dieselbe** Spanne tragen; eine fehlende Batterie zählt 0, eine Batterie mit anderer Spanne ⇒ `None`.
- **Tagesverbrauch** (R7) nach der HA-Formel über den Tag; `None` nur im Total-Fall. **Eigenverbrauch** = max(0, ΣPV − ΣEinsp − ΣLadung) + ΣEntladung (N-635, §3.1). Eine fehlende Batterie zählt 0, `verworfen` auf der Batterie sperrt den Eigenverbrauch nicht (wie beim Gesamtverbrauch). Autarkie = (GV − Netzbezug) / GV. Unterdrückt werden EV/EV-Quote bei `verworfen` auf PV oder Einspeisung, die Autarkie bei `verworfen` auf PV, Netzbezug, Einspeisung oder Batterie.
- **Monat** (R8, `monatsbilanz_aus_tagen`): faltet Tagesbilanzen; ein Total-Fall-Tag propagiert nicht; EV mit derselben Formel aus den Summen der Tage (Rest-Abweichung an Tagen mit Netzladung, §3.1).
- **Regelmarke** (R9): `TagesZusammenfassung.verworfen` ist für jeden neu geschriebenen Tag mindestens `{}`; NULL = Altbestand, der bis zur Neuaggregation N-92 rechnet (Daten-Checker §4.6 nennt ihn).
- **Monatswert aus der HA-Statistik** (R10, `get_sensor_monatswert`): Σ der Stundenänderungen ab dem letzten Stand **vor** dem Monat, mit Verwerfung des Rücksprungs; ohne Deckel — der Monat nennt HAs Zahl wie Tag und Kanal-Monat (Tabelle „Wo der Plausibilitätsdeckel gilt" oben). Trägt der Kalendermonat keine `sum`-Zeile, hat er keinen Monatswert (`None`, wie HA; kein Rückfall auf `state`) — der Sensor fehlt dann bei „Aus HA laden", Import und Monatsabschluss-Vorschlag (Anzeige «–»). Damit zählt die erste Stunde des Monats (N-563), und eine Lücke über die Monatsgrenze landet im Folgemonat. `intervalle` nennt die Zahl der Stützstellen-Paare hinter dem Wert; 0 heißt „eine einzige Zeile, nichts gemessen“.
- **Stundenzeilen:** jeder Slot mit Zählerwert bekommt eine Zeile, auch ohne Leistungspunkt (dort keine `komponenten`, keine Spitze).
- **Leser:** Stunde-gegen-Stunde-Auswertungen lassen Zeilen mit `spannen > 1` als Stichprobe aus; Tag-gegen-Tag-Auswertungen (Lernfaktor, Prognose-Genauigkeit, PR-Check) lassen beide Tage um ein Mitternachtsbündel mit Energie aus. Die Energie zählt in jeder Summe. Helfer: `core/berechnungen/spannen.py`.
  - **Lücke nur aus Nachtstunden (Fachregel PR-2, Fund N-884, Gernot 21.12.2026):** auf der PV-Achse ist eine Zeile nur dann ein Mitternachtsbündel, wenn in ihrer Lücke vor dem Beginn des Tages eine **Stunde mit Sonne** des Vortags liegt — eine volle Stunde, deren Mitte zwischen Sonnenaufgang und Sonnenuntergang am Standort liegt (`spannen.stunde_mit_sonne`, dieselbe Frage wie der Befund `pv_zaehler_ohne_stundenwerte`; Sonnenfenster `solar_forecast_service.sonnenfenster_der_anlage`). Ohne Koordinaten der Anlage zählt jede Stunde als Stunde mit Sonne (Regel wie bisher). Ein PV-Zähler, der nachts keinen Stand meldet, hebt am Morgen mit dem ersten Sonnenschein; die Menge gehört zum Tag der Rückkehr, beide Tage bleiben Vergleichstage. Layer `spannen.zeile_traegt_vortagsenergie(…, sonnenfenster=…)`, durchgereicht von `tag_traegt_vortagsenergie` und `tage_um_mitternachtsbuendel`; Leser `vergleichstage.tage_ohne_tagesvergleich` (alle Tag-gegen-Tag-Leser oben) und `prognose_adapter.ist_profil` (Marke «IST-Daten unvollständig» der Zeile «Heute»). Die übrigen Achsen, der Stundenvergleich (`zeile_gebuendelt`) und die Mengen bleiben unverändert. Beispiel mit Sonnenuntergang 20:40: eine Morgenzeile, deren Lücke um 21:00 des Vortags beginnt, deckt ab 21:00 nur Stunden nach Sonnenuntergang — kein Bündel; beginnt sie um 20:00, liegt die Stunde 20:00–21:00 (Mitte 20:30) mit Sonne darin — Bündel, beide Tage fallen aus. Probe: `test_zaehlerluecken_leser.py::test_pr2_luecke_nur_aus_nachtstunden_traegt_keine_vortagsenergie`.
  - **PV-Achse ohne sonstige Erzeuger (Fund N-861, Gernot 10.12.2026):** auf der Achse «pv» bestimmt `vergleichstage.tage_ohne_tagesvergleich` die Tage ohne die Zähler der Kategorie `erzeugung_sonstiges` (BHKW, Windrad) — die Lücke über Mitternacht (`kanal_stunden.tage_mit_kanal_luecke_ueber_mitternacht(…, ohne_kategorien=…)`), den Erfassungs-Stillstand über Mitternacht (`stillstand.erster_tag_der_fenster_ueber_mitternacht(…, ohne_kategorien=…)`) und an den Kandidaten-Kanal-Tagen das Bündel aus den PV-Stunden ohne sonstige Erzeuger (`pv_ist_heute.pv_stunden_der_tage`: Wert, Spanne und Stillstands-Marke der PV-Zähler). Dieselbe Abgrenzung wie das Ist dieser Leser (`pv_ist_je_tag`) und wie Lernen und Nachführung (N-853). Leser derselben Menge: Güte-Route (`prognose_guete.py`, *Auswertungen → Prognose*), Abweichungs-Ampel (`prognose_genauigkeit_service.eedc_mae_prozent`), Korrektur-Wächter (`prognose_korrektur_nutzen`), Lernfaktor (`services/lernfaktor.py::_get_lernfaktor_detail`), Daten-Checker PV-Über-Erfassung. Die übrigen Achsen und die übrigen Aufrufer der drei Funktionen bleiben wie bisher (Vorgabe leer). Gemessen an der Produktiv-Kopie 6.12.2026 mit gestelltem BHKW 1,5 kW (Lücke nur am BHKW-Zähler 20./21.11.: kein Tag fällt mehr aus, MAPE eedc 49,6 → 49,0 %; Stillstand der übrigen Zähler 23.11. 14:00 – 24.11. 10:00 bei lieferndem BHKW: beide Tage fallen aus, 49,0 → 50,9 %); ohne sonstigen Erzeuger dieselben Tage.
  - **Je gelesener Achse, auch für die Geräte-Achsen** (Wärmepumpe, Wallbox): ein Leser prüft die Spanne der Achse, die er als Stunde liest (`zeile_gebuendelt(row, achse)`), nicht nur die der Bilanz. Hat allein der WP-Zähler eine Lücke, fällt die Zeile danach im Verbrauchsprofil (`live_verbrauchsprofil_service._profil_from_db`) nur aus der WP-Reihe (`wp_werktag`/`wp_wochenende` samt den Teilmengen Warmwasser/Kühlen) — der Hausverbrauch derselben Zeile bleibt Stichprobe, solange seine Achsen ungebündelt sind. Gemessen (`golden-master/funde-f-2026-11-23/test_mess_n2b_wp_buendel.py`, WP 0,8 kWh/h, Lücke nur am WP-Zähler 28.10. 08–13 Uhr): WP-Profil Slot 13 bis 23.11.2026 **1,867** (Bestandstag, Kanal-Tag mit HA-Lücke) bzw. **1,8** (Kanal-Tag über MQTT) statt **0,8**. Die übrigen Leser einer Geräte-Achse prüfen sie schon: PV-/Netz-Anteil der Heimladung je Stunde (Tag und Ladeblöcke; `wallbox`, `pv`, `netzbezug`) und der Tag-gegen-Tag-Vergleich (`vergleichstage`, je Achse). Stundenreihen der Anzeige (Cockpit → Tag, Wärme-Verlauf) zeigen das Bündel in der Stunde nach der Lücke wie HA — sie bilden keine Stichprobe. Probe: `test_funde_f.py::test_n2b_…`.
- **Grundlast des Tages** (Spalte der Tage-Ansicht, `tage_werte.py`; Formel `core/berechnungen/grundlast.py::berechne_grundlast`): Median der Stunden-Verbrauchsleistung `verbrauch_kw` der Stunden 0–4 mit Wert > 0, auf 0,01 kW; eine Zeile, deren Verbrauchs-Achsen mehr als eine reale Stunde tragen, ist keine Stichprobe (`verbrauch_gebuendelt`). An einem Kanal-Tag aus den Mischzeilen `[00:00, 05:00)` des Kalendertags, sonst aus den Slots 0–4. Ohne eine Nachtstunde kein Wert (`None`, Anzeige «—»), eine Teilabdeckung bleibt stehen. Derselbe Filter wie die Monats-Kachel (`aktueller_monat/vergleich.py::_load_grundlast_nacht_kw`).
- **Eingefrorener Stand (Erfassungs-Stillstand, N-799):** Fällt die Erfassung aus (HA-Host aus), holt HA die fehlenden Stunden mit unverändertem `sum` nach und schreibt die Menge des Ausfalls in die Stunde danach (n = 1, wie HA). Für die **Mengen** folgt eedc HA: die Energie steht in der Nachtragsstunde, jede Tages-, Monats- und Jahressumme bleibt gleich. Für die Leser, die Stunde gegen Stunde stellen, bekommt die Zeile **beim Lesen** eine Marke — gespeichert wird nichts.
  - **Regel (E-1, Layer `core/berechnungen/spannen.py::stillstand_fenster`):** ein **Fenster** sind k ≥ 2 aufeinanderfolgende Stunden, in denen **jeder** erfasste Bilanz-Zähler (PV, Einspeisung, Netzbezug, Batterie-Ladung, -Entladung — getrennt) eine Zeile mit unverändertem Stand hat, und die Stunde danach, in der jeder von ihnen eine Zeile hat und ≥ 2 Menge tragen. Eine fehlende Zeile beendet den Lauf (dafür gibt es das Lücken-Bündel). **Vorbedingung:** Netzbezug und ein weiterer Bilanz-Zähler sind erfasst; mit aktivem Speicher auch Ladung und Entladung. Alle Kontext-Bedingungen **blicken nur zurück** — ein festgestelltes Fenster ändert sich durch spätere Zeilen nicht mehr: *erfasst* = eine Zeile in den 30 Tagen vor Beginn des Laufs · **Grob-Sperre** = ein Zähler hat in den 30 Tagen vor der Nachtragsstunde ≥ 5 positive Δ, alle Vielfache von 0,1 kWh (ein grober Zähler friert in schwachen Stunden ein, ohne dass die Erfassung steht) · **Häufigkeits-Sperre** = mehr als fünf Fenster in den 60 Tagen vor der Nachtragsstunde (die ersten fünf einer Serie bleiben markiert; täglich einfrierende Erfassung). Gesperrte Fenster werden nicht markiert.
  - **Marke (E-2/E-3, beim Mischen eines Kanal-Tags, `services/kanal/stillstand.py` + `energie_profil/stillstand_marke.py`):** Nachtragszeile `spannen` n = k + 1 auf den Bilanz-Achsen (eine Nebenachse erbt, wenn ihr Zähler im Fenster ebenfalls stand), jede Zeile im Fenster n = 0. `zeile_gebuendelt` heißt «n ≠ 1»: Spitzen, Profile, Grundlast, Verbrauchsprognose, Heatmap, Speicher-Sizing, Netzladungs-Paarung lassen die Zeilen aus. Die Lesestelle merkt die Fenster je Monat und Prozess (verworfen bei jedem Schreiben in `kanal_statistik` der Anlage) und liest so weit nach vorn, wie ein Fenster lang sein kann (Rückblick 90 Tage + ein Monat) — ein Einzeltag nennt dieselben Nullzeilen wie jeder Bereich (F3).
  - **Fenster-Rechnung der drei Tagesspalten (E-4, `tagesbilanz.py::_fenster_beitrag`):** eine Zeile, die auf einer Verbrauchs-Achse n > 1 trägt, wird gepaart wie eine Stunde, wenn PV ≤ 0,1 kWh oder Verbrauch ≤ 0,1 kWh (dort ist die Paarung exakt). Sonst rechnet der Layer ihren Beitrag aus den Zähler-Mengen der Zeile: **Überschuss_w = min(PV_w, Einspeisung_w + Ladung_w) · Direktverbrauch_w = PV_w − Überschuss_w · Defizit_w = Verbrauch_w − Direktverbrauch_w** (= Netzbezug_w + Entladung_w, solange nicht begrenzt). Greift die Begrenzung (mehr ging ins Netz und in den Speicher, als die PV erzeugte), nennt die Bilanz die **Mindest-Netzladung** = Einspeisung_w + Ladung_w − PV_w. **Fehlerrichtung bekannt:** innerhalb des Fensters wird nicht saldiert — Überschuss und Defizit liegen höchstens zu hoch, der Direktverbrauch höchstens zu niedrig (gemessen an 727 normalen Tagen: Median +0,50 kWh je Tag, p95 +2,29); Netzladung im Fenster erhöht Überschuss und Defizit um denselben Betrag. PV = Direktverbrauch + Überschuss gilt weiter. Kennzeichen `TagesBilanz.stundenpaarung` mit drei Zuständen: `voll` (jede Zeile als Stunde gepaart) · `fenster` (Wert gerechnet, gekennzeichnet) · `nicht_rechenbar` — nur in zwei Lagen: (1) die Bilanz-Achsen der Zeile tragen **verschiedene n** (die Mengen gehören nicht zu einem gemeinsamen Fenster), eine **andere Achse als die PV** ist gebündelt und die **PV der Zeile liegt über 0,1 kWh**; (2) die n sind gleich und die Zeile wäre eine Fenster-Rechnung, aber **Ladung und Entladung liegen nicht getrennt** vor, obwohl die Zeile eine Batterie-Spalte trägt (Bestandstag mit saldierter Batterie; an einem Kanal-Tag kommen beide aus der Komposition der Stunde, `stunden_adapter.FELDER_SPEICHER_RICHTUNG`). **Wie bisher, ohne Kennzeichen** (Korrekturrunde S2, K1): eine Zeile, in der **nur die PV-Achse** gebündelt ist (Einspeisung, Netzbezug, Batterie mit n = 1 bzw. ohne n — ein Wechselrichter, der nachts keine Zeilen schreibt, ein Tageszähler; ohne gebildeten Verbrauch nicht gepaart), und eine Zeile mit verschiedenen n und PV ≤ 0,1 kWh. Nullzeilen (n = 0) tragen nichts bei. Der Satz zum Kennzeichen (`stundenpaarung.py`) nennt bei Fenster-Rechnung «keine Stundenwerte … aus den Zählerständen gerechnet», bei verschiedenen n «nur einzelne Zähler haben Stundenwerte geliefert, die übrigen haben nachgetragen», bei saldierter Batterie den Saldo.
  - **Durchreichen (E-5):** `mische_bilanz` trägt das Kennzeichen; `ueberschuss_defizit_der_tage` liefert bei `fenster` die Werte (Monats-Rollup und `/tage` zählen den Tag mit; der HA-Sensor «Überschuss heute» liest seit N-864 die Zahl von `tage-werte` und zählt ihn ebenso), bei `nicht_rechenbar` `(None, None)`; `tage-werte` zeigt die drei Spalten mit Kennzeichen, Grund-Satz (`services/energie_profil/stundenpaarung.py`) und `mindest_netzladung_kwh`, bei `nicht_rechenbar` «—»; `monatsbilanz_aus_tagen` und *Energieprofil → Monat* zählen `tage_mit_fenster_rechnung` (in den Summen) und `tage_ohne_stundenpaarung` (**nicht** in den drei Summen). Der Ladepreis eines Tages, dessen einzige Netzladung in einer gebündelten Zeile stand, ist «nicht bestimmbar (Erfassungslücke)» (`quelle = "erfassungsluecke"`, F5) statt «keine Netzladung». Der Tag-gegen-Tag-Vergleich lässt **jeden** Tag aus, den ein Fenster über Mitternacht berührt — seit N-799 S3 auch in einem Bereich, der mitten im Fenster endet (Monats-, Jahresgrenze; `stillstand.erster_tag_der_fenster_ueber_mitternacht(…, ueber_bis=True)` liest den Nachtragstag nach dem Bereich mit). Der Grund-Satz nennt die **Mindest-Netzladung** (ab 0,05 kWh, `stundenpaarung.mindest_satz`) und bei einem Fenster, das vor dem Tag beginnt, dass die Tage davor für diese Stunden nichts zeigen; der CSV-Export der Tagestabelle trägt dann die Spalte «Kennzeichen Überschuss/Defizit/Direktverbrauch».
  - **Daten-Checker (E-10, N-799 S3):** Befund `erfassung_stillstand` (`services/daten_checker/erfassung_stillstand.py`, INFO, Auskunft «Was gilt», 90 Tage) — Quelle der Fenster ist die Lesestelle (`fenster_im_bereich(…, mit_gesperrten=True)`), der Satz je Tag hängt am **Kennzeichen** derselben Tagesbilanz (`bilanz_aus_stundenrows` über `stunden_der_tage`, dieselben Mischzeilen wie die Tagestabelle): `fenster` ⇒ «aus den Zählerständen gerechnet» (+ Mindest-Netzladung, + bei einem Fenster über 24 h die Richtung über mehrere Tage), `nicht_rechenbar` ⇒ Grund und «die drei Spalten bleiben leer», `voll` an einem Stillstand ⇒ «wie an jedem anderen Tag gerechnet». Echte Lücken-Bündel mit Kennzeichen nennt derselbe Befund («fehlten Stundenwerte»); gesperrte Fenster als Lage «regelmäßig» (ein Satz je Sperre). Ohne Fund eine OK-Zeile desselben Codes — Ziel des Links `befund=erfassung_stillstand` aus der Tagestabelle, auch für ältere Tage. Bestandstage: keine Stillstands-Erkennung über die Tabellenspalten (an Anlagen **mit Speicher** ist er nur saldiert gespeichert ⇒ die Vorbedingung «Ladung und Entladung erfasst» ist dort nicht erfüllbar; der Deckel verwirft eine Nachtragsmenge über der mit dem Fenster skalierten Schwelle, sie fehlt dann in der Spalte; ohne Marke trägt die Tagesbilanz kein Kennzeichen) — dort bleibt N-567; nennt der neue Befund einen Tag, lässt N-567 ihn aus.
  - **Grenzen:** **G-1** ein nächtlicher Ausfall, nach dem nur ein Zähler Menge trägt (ohne Speicher, vor Sonnenaufgang wieder da), wird nicht erkannt · **G-2** der Stillstand eines einzelnen Zählers bei laufender übriger Erfassung ist aus Nullzeilen nicht von echten Nullen zu unterscheiden; Nebenachsen können versetzt nachliefern · **G-3** ein Lauf mit k = 1 bleibt wie bisher · **G-4** Bestandstage tragen keine Marke (am Schreibort liegen weder Nachbarstunden noch «erfasst» vor; Produktiv hat nur Kanal-Tage) · **G-5** die Schreiber der Kanal-Schicht (Kosten, Modus-Strom, Zellen-Stapel) sehen die Marke nicht — der Preis einer Nachtragsstunde bleibt Näherung ([KONZEPT-FLEX-TARIFE](KONZEPT-FLEX-TARIFE.md) [A-6]); der PV-Anteil der Heimladung sieht sie seit dem Nachtrag zu Fund-Päckchen G an allen Schreibern (abgeleiteter Kanal, Tageszeile am Kanal-Tag und im Bestandsweg; Abschnitt «PV-Anteil der Heimladung») · **G-6** das Diagnose-Paket liest die Tabellen roh, die Marken stehen nicht darin · am **Wechselrand** auf einen groben Zähler greift die Grob-Sperre erst 30 Tage nach dem Wechsel · ein Fenster, das länger ist als der Rückblick (90 Tage), wird abgeschnitten · **G-7 (benannt 10.12.2026, Entscheid Gernot «Grenze benennen, schließen»)** liefert ein sonstiger Erzeuger mit Zähler (BHKW, Windrad) weiter, während alle übrigen Bilanz-Zähler stillstehen, erkennt die Regel kein Fenster (sie verlangt den Stillstand **aller** Bilanz-Zähler): *Cockpit → Tag*, die Tageswerte und der Monat zeigen die nachgetragene Menge der übrigen Zähler ohne Marke in einer Stunde, Überschuss, Defizit und Direktverbrauch werden für diese Stunden nicht aus den Zählerständen gerechnet. Nicht betroffen sind Nachführung, Prognose-Güte, Stand «Mittag» und Korrekturprofil — sie bestimmen den Stillstand ohne die Zähler sonstiger Erzeuger (`fenster_im_bereich(ohne_kategorien=…)`; Nachführung, Ist und Korrekturprofil seit 9.12.2026, die Auswahl der Vergleichstage `vergleichstage.tage_ohne_tagesvergleich` und mit ihr Lernfaktor, Korrektur-Wächter und PV-Über-Erfassung seit 10.12.2026, Fund N-861).
  - Der Deckel rechnet am Nachtrag mit dem Fenster seit der letzten Änderung — der Nachtrag bleibt Menge. Grenze: nach einer Nacht mit echten Nullen passiert ein Sprung bis Schwelle × (Nullstunden + 1) — am Tag (Bestands-Tagespfad, Lesart 1) ab dem Anker Vortag 22:00 (Winter ≈ 150 kWh bei 10 kWp); der Monatsleser deckelt seit S4 nicht (benannte Asymmetrie zum Bestandstag). Der Spike-Checker (§4.7 im Daten-Checker-Handbuch) liest dieselbe Regel. Proben: `test_n799_stillstand_layer.py`, `test_n799_stillstand_lesestelle.py`, `test_n799_s2_leser.py`.
- **Daten-Checker:** Tage mit Regelmarke, an denen Σ Einspeisung > Σ PV + Σ Entladung + 0,5 kWh, erscheinen als Hinweis „Einspeisung über Erzeugung" (Entladung ins Netz ist erlaubt).
- **Benannt:** Die Live-Tageskacheln (`live_history_service`) weichen von *Cockpit → Tag* um jedes Mitternachtsbündel ab. Preise einer gebündelten Stunde: s. [KONZEPT-FLEX-TARIFE](KONZEPT-FLEX-TARIFE.md) [A-6].

**Tagesbilanz aus den Stundenzeilen** (`core/berechnungen/tagesbilanz.py::bilanz_aus_stundenrows`, Layer ADR-001; Tag, Monat aus
Stunden, Kanal-Tag, Zeitraum) — Σ über die Zeilen, eine Stunde ohne Wert (`NULL`) zählt **nicht** als 0:

```
Mengen        = Σ pv_kw · Σ verbrauch_kw · Σ einspeisung_kw · Σ netzbezug_kw · Σ waermepumpe_kw (je Achse nur Stunden mit Wert;
                *_erfasst = mindestens eine Stunde, *_stunden = Abdeckung je Achse)       — Phase _stunden_summen
Speicher      = Ladung Σ max(0, −batterie_kw) · Entladung Σ max(0, batterie_kw)              — Phase _stunden_summen
nur Stunden mit PV UND Verbrauch:
Überschuss    = Σ max(0, PV − V)    Defizit = Σ max(0, V − PV)    Direktverbrauch = Σ min(PV, V)  — Phase _stunden_summen
  gebündelte Zeile (N-799 E-4, n > 1 auf einer Verbrauchs-Achse, PV und V > 0,1 kWh, gleiche n, Batterie getrennt):
              Ü_w = min(PV_w, Einsp_w + Ladung_w) · Direkt_w = PV_w − Ü_w · D_w = V_w − Direkt_w     — _fenster_beitrag
              Mindest-Netzladung = Einsp_w + Ladung_w − PV_w (wenn > 0); n = 0 trägt nichts bei
  stundenpaarung = voll · fenster · nicht_rechenbar (ungleiche n bei gebündelter Nicht-PV-Achse und PV > 0,1 kWh;
              saldierte Batterie); nur PV gebündelt oder PV ≤ 0,1 kWh bei ungleichen n ⇒ wie bisher, voll  — _paarung_der_zeile
Regelmarke (R9) = verworfen ist nicht None (auch {} — Tag der neuen Regel); sonst N-92 (Altbestand, Monatsfaltung roh)
R7  Gesamtverbrauch = gesamtverbrauch_ha_formel_kwh (PV + Netzbezug + Entladung − Einspeisung − Ladung, einmal ≥ 0)
                      nur ohne Total-Fall (PV, Netzbezug und Einspeisung je ≥ 1 Stunde), sonst None (Anzeige «—»)
    Eigenverbrauch  = _eigenverbrauch_kwh (Direktverbrauch + Entladung, N-635) bei PV und Einspeisung erfasst und
                      ohne verworfen.pv / verworfen.einspeisung                              — Phase _eigenverbrauch_je_regel
    Autarkie        = (GV − Netzbezug) / GV × 100 bei GV > 0 und ohne verworfen auf pv/netzbezug/einspeisung/batterie
N-92 Eigenverbrauch = dieselbe Formel, nur bei PV erfasst und GLEICHER Abdeckung pv_stunden = einspeisung_stunden
                      = Stunden mit beiden (Teilabdeckung PV 24 h / Einspeisung 18 h ⇒ None statt 48 − 18 = 30)
    Autarkie        = (Σ V − Σ Netzbezug) / Σ V × 100 bei Σ V > 0, Netzbezug erfasst und gleicher Abdeckung
                      verbrauch_stunden = netzbezug_stunden = Stunden mit beiden               — Phase _autarkie_je_regel
EV-Quote      = min(100, EV / Σ PV × 100) nur bei PV erfasst, EV nicht None und Σ PV > 0 (sonst None, nicht 0 %)
Speicher-Eff. = Entladung / Ladung × 100 nur bei Ladung > 0,1 kWh (sonst None)              — Phase _bilanz_aus_summen
V2H (#110)    = nur mit Regelmarke über mit_v2h_entladung (Summand in GV und EV, dieselben Sperren)
```

Eine Differenz ohne gemeinsame Grundlage wird unterdrückt, nicht beschriftet (`KONZEPT-UNVOLLSTAENDIGE-WERTE.md` §3). Die
Phasen lesen die Zeilen genau einmal (ein Iterator genügt). Proben: `test_tagesbilanz_pv_nicht_erfasst.py`, `test_v2h_tageswert.py`,
`test_n635_eine_eigenverbrauchs_formel.py`, `test_rf73_tagesbilanz_lts_phasen.py`.

**Drift-Prüfung Datenquellen (Daten-Checker)** — die gespeicherten Tageswerte gegen HAs Tageswert aus der
Langzeitstatistik (`snapshot/lts_aggregator.get_komponenten_tageskwh_lts`, je Tag **ein** Lesen für beide Achsen). Nur mit
HA-Statistik; im Standalone keine Zeile.

```
Fenster       = die 90 Tage bis gestern mit Tageszeile; eedc-Seite je Tag über die Lesestelle
                (kanal_stunden.komponenten_der_tage — an einem Kanal-Tag PV/Netz/Speicher aus dem Spiegel)
aktiv(tag)    = Investitionen mit ist_aktiv_an(tag); die HA-Seite liest nur deren Sensoren (N-64)
Achse 1 (PV)  Σ_eedc, Σ_HA = Σ der positiven Werte über die PV-/BKW-Keys, die der LTS-Read für den Tag liefern konnte
              (#311: nicht gelesen ≠ 0); kein lesbarer PV-Key oder Σ_eedc ≤ 0 ∧ Σ_HA ≤ 0 ⇒ kein Vergleich —
              eine Seite 0 gegen die andere > 0 IST ein Vergleich
Achse 2       je übriger Key einzeln (Wallbox, E-Auto, Wärmepumpe, Sonstiges, Einspeisung, Netzbezug; nie batterie_*),
              nur wenn beide Seiten > 0 (sonst Lücke ⇒ «fehlende Tageswerte», N-201)
              HA-Seite je Key und Tag nach der Wahl seiner Gruppe (N-815, Fund-Päckchen E):
                Bestandstag der Gruppe ⇒ Fenster [Vortag 23:00, 23:00) wie die gespeicherte Tageszeile
                Kanal-Tag der Gruppe   ⇒ seit 4.3.3 kein Vergleich hier: der Schlüssel kommt aus den gespeicherten
                                         Stundenwerten, der Checker fragt «stimmen sie noch mit Home Assistant überein?»
                                         (Abschnitt «Ein Sensor je Feld»; bis 4.3.2 HAs Kalendertag, N-815)
                Randstunde nicht bekannt (HA führt die Zeile 23:00 nicht, obwohl die Statistik davor läuft; Folgetag
                nicht lesbar) ⇒ an diesem Tag kein Vergleich (kein Ersatzwert); beginnt die Statistik erst danach ⇒ 0
              Gruppe: Einspeisung, Netzbezug und Erzeuger hinter dem Zähler ⇒ Bilanz, wallbox_/eauto_ ⇒ E-Mobilität,
              waermepumpe_ ⇒ Wärmepumpe, übrige sonstige_ ⇒ Sonstiges (drift_kalendertag.gruppe_des_schluessels)
Δ             = |Σ_eedc − Σ_HA|
Drift         wenn Δ ≥ 2 kWh ∧ Δ / max(Σ_eedc, Σ_HA) ≥ 5 %          (beide Achsen, beide Schwellen zugleich)
Ausgabe       Achse 1: je Drift-Tag eine Zeile, |Δ| absteigend, höchstens 20; der Rest als «… plus N weitere Tag(e)»
              Achse 2: je Komponente EINE Zeile — Zahl der Drift-Tage, der Tag mit dem größten |Δ| als Beleg und
              Reparatur-Ziel; die Komponente mit dem größten |Δ| zuerst
```

Reihenfolge der Zeilen: die PV-Tage, dann die Komponenten, zuletzt die Rest-Zeile; ohne Drift eine OK-Zeile. Die Meldung
nennt `HA − eedc` mit Vorzeichen und den Anteil an `max(Σ_eedc, Σ_HA)`. Ein Lesefehler an einem Tag nimmt den Tag aus beiden
Achsen. **Kalendertag (N-815, bis 4.3.2; abgelöst, siehe unten):** die Wahl je Tag und Gruppe liest `kanal_gruppen_der_tage` (nur an einer Anlage mit HA-Spiegel);
je Kanal-Tag, dessen Folgetag die Schleife nicht liest, liest die Prüfung diesen Folgetag einmal nach — **im Normalbetrieb
einmal je Lauf** (für gestern den Tag von heute, seine Slot 0 ist gestern 23–24 Uhr), dazu je Lücke der Tageszeilen einen
(Entscheid Master H-E2 (a): ein echter Fehler am Kanal-Tag bleibt Befund, N-790/N-791); jeder Folgetag höchstens einmal
(`daten_checker/datenquelle/drift_kalendertag.py`). **Quelle des Vergleichswerts («Ein Sensor je Feld», 4.3.3):** je Feld der heute zugeordnete Sensor in seiner eigenen
Einheit; an Tagen mit behaltenen Werten (auch am Tag ihres Endes), mit offener Übernahme oder in verworfener Zeit wird das Feld
nicht verglichen, die übrigen Felder des Tages schon. Der Platzhalter von «Daten vor der Änderung löschen» (Quelle ohne Sensor)
zählt nicht als Quelle. **Abgelöst:** der Entscheid vom 19.11.2026 «an einem Kanal-Tag liest der Vergleich die Quelle, die in
der jeweiligen Stunde galt» und die Wahl «Kalendertag (N-815)» oben — seit Abschnitt 4b vergleicht die Drift-Prüfung nur
Schlüssel, die der Schreiber an dem Tag aus der Tageszeile nimmt; Tage aus den gespeicherten Stundenwerten fragt der Checker
«stimmen sie noch mit Home Assistant überein?» (Abschnitt «Ein Sensor je Feld», Vergleich mit Home Assistant). Dieselbe Stelle lesen «Tage ohne Werte trotz zugeordnetem
Zähler», «Batterie-Vorzeichen in der Historie» (`daten_checker/datenquelle/ha_vergleich.py`) und der Hinweis am Tag ohne
Tageswerte in Cockpit → Tag (`energie_profil/tag_status.py::_ha_tageswerte`, nur aus dem leeren Zustand). «Batterie-Vorzeichen» prüft seit 4.3.3
nur Tage, deren Bilanz der Schreiber aus der Tageszeile nimmt (`weichen_der_tage`), mit «Tag(e) neu aufbauen»; an Tagen aus den
gespeicherten Stundenwerten nennt eine Abweichung die Zeile «gespeicherte Stundenwerte weichen … ab»
(`daten_checker/datenquelle/speicher.py`). Die **PV-Achse bleibt
beim Fenster**: PV erzeugt zwischen 23 und 24 Uhr nichts, was die Schwelle erreicht (Produktiv-Kopie 15.11.2026: höchster Wert
0,0 kWh in 739 Nächten); dort bleiben die Grenzen 1 (Rest) und 2 im Abschnitt «Benannte Grenzen des Sensorwechsels». Code: `services/daten_checker/datenquelle/quellen.py::QuellenChecks._check_datenquelle_drift` (Phasen
`_drift_pv_achse`, `_drift_komponenten_achse`, `_drift_tageszeilen`, `_drift_komponentenzeilen`, RF-64). Meldungen und
Behebung: [HANDBUCH_DATEN_CHECKER §4.17](HANDBUCH_DATEN_CHECKER.md#417-datenquellen-drift).

**Peaks aus W-Integration (für Spitzenwerte):**

```
Peak_PV_kW              = max(W-Sample) / 1000   # 10-Min-Auflösung
Peak_Netzbezug_kW       = max(W-Sample) / 1000
Peak_Einspeisung_kW     = max(W-Sample) / 1000
```

Peaks brauchen die Leistungssamples — die kWh-Aggregation läuft separat über die Snapshots.

**Peaks aus der HA-Langzeitstatistik (Vorrang, Etappe 5 v3.31.0):** Liefert HA für die Leistungssensoren je Stunde
`statistics.min`/`statistics.max` (Sensoren mit `has_mean`, in kW umgerechnet von `get_hourly_minmax_sensor_data`), ersetzt
`aggregate_day` jeden der drei Peaks, für den dieser Pfad einen Wert hat; sonst bleibt der Wert aus den W-Samples oben:

```
PV-Sensoren   = leistung_w der pv-module/balkonkraftwerk-Investitionen; ohne einen davon pv_gesamt_w
                außer der Entity eines Balkonkraftwerks, dessen pv-module-Kinder ALLE selbst messen (N-775)
BKW teilgedeckt (ein Teil seiner Kinder misst): je Stunde max_h(BKW) → max(0, max_h(BKW) − Σ max_h(messende Kinder))
Netz-Sensoren = netzbezug_w / einspeisung_w; netz_kombi_w nur, wenn beide fehlen
live_invert   : min' = −max, max' = −min                      (Basis- oder Investitions-Flag)

Peak_PV_kW          = max über h=0…23 von Σ max_h(PV-Sensor)  nur positive max_h; Stunde ohne einen zählt nicht
Peak_Netzbezug_kW   = max über h von max_h(netzbezug_w)       nur > 0
Peak_Einspeisung_kW = max über h von max_h(einspeisung_w)     nur > 0
  Kombi-Sensor:  Peak_Netzbezug_kW = max über h von max_h > 0,  Peak_Einspeisung_kW = max über h von |min_h < 0|
```

Σ max je Stunde ist bei mehreren PV-Sensoren eine **obere Schranke** (die Einzelspitzen können in verschiedene Minuten
der Stunde fallen). **Balkonkraftwerk mit Modul-Kindern (N-775, Regel N-536):** das BKW zählt nie neben seinen Kindern —
messen alle Kinder, wird seine Entity nicht gelesen (`bkw_kinder_decken_vollstaendig`); misst nur ein Teil, trägt es je
Stunde den Rest (`bkw_restwerte`, unverteilt).
Die Elternschaft lädt der Pfad nur, wenn ein BKW und ein Modul beide einen Leistungssensor haben; als Kind zählt
nur ein Modul, das am Tag aktiv war (`aktiv_am_tag` — der Selektor läuft nach dem Zeitfilter). Kein Sensor, Statistik nicht erreichbar, Lesefehler oder leere Antwort ⇒ alle drei `None` und der
W-Sample-Wert bleibt. Code: `services/energie_profil/_helpers.py::_get_tagespeaks_aus_ha_lts` (Phasen
`_lts_sensoren_je_rolle`, `_peak_pv_aus_lts`, `_peak_netz_aus_lts`; Invert-Tausch in `_PeakKontext.slot_for`; Eltern-Regel in
`_pv_elternschaft`, `_bkw_teil_deckung`, `_bkw_rest_der_stunde`), Aufrufer
`aggregator.py` am Ende des Stundenteils; geschrieben als `peak_pv_kw`/`peak_netzbezug_kw`/`peak_einspeisung_kw` der
Tageszusammenfassung (unten).

**Zusätzliche Daten pro Stunde:**

- **Temperatur + Globalstrahlung + GTI:** Open-Meteo Historical API (Archiv) bzw. Forecast API (heute), inkl. `global_tilted_irradiance` mit Modul-Tilt/Azimut
- **Stunden-Aggregation IST von Wetter-Samples:** arithmetisches Mittel der 10-Min-Slots (v3.23.6) — konsistent mit der Mean-Konvention der Open-Meteo-Stundenwerte (ein „last"-Wert läge im Live-Heute-Chart ≈ 25 min versetzt).
- **Batterie-SoC:** HA Sensor History (Stundenmittel) — gefiltert auf `inv.typ == "speicher"`, siehe Vollzyklen-Hinweis unten
- **Strompreis (zwei Felder):** `strompreis_cent` (Endpreis aus HA-Sensor) + `boersenpreis_cent` (EPEX, immer befüllt)

### Ein Sensor je Feld (ab 4.3.3)

**Regel.** Je Feld mit einem Zähler aus Home Assistant gilt der **heute zugeordnete Sensor** ab der ersten Stunde, für die
Home Assistant ihm Statistik führt (im Code «T1»: `services/ha_statistik_rand.py::erste_zeile`, gelesen bis zur letzten vollen
Stunde — die laufende Stunde schreibt Home Assistant erst an ihrem Ende). T1 ist nicht wählbar. Ab T1 zeigt eedc für dieses Feld,
was Home Assistant führt — auch für die Zeit vor einem Wechsel. Werte **vor** T1 (früherer Sensor, MQTT, eigene Zählerstände)
behält eedc, wenn der Anwender «Bisherige Werte bleiben» wählt, oder löscht sie mit «Daten vor der Änderung löschen». Dieser
Abschnitt **löst die Regel «Zuordnung zum Zeitpunkt»** und das Ansetzen mit wählbarer Stunde («Der neue Sensor zählt ab») für
Sensoren aus Home Assistant **ab** (Abschnitt «Sensorwechsel» unten, Stand 4.3.2); für MQTT bleibt sie, wie sie dort steht. Ebenso
abgelöst ist der Entscheid vom 19.11.2026 «der Vergleich mit Home Assistant liest den Sensor, der am Tag galt» (Abschnitt
«Drift-Prüfung Datenquellen» oben).

```
Übernahme (ein Baustein: Dialog «Bisherige Werte bleiben», Update, neuer Sensor im Stundenlauf;
           services/zuordnung_wechsel/einzug.py::nachlauf, ein Lauf im Hintergrund, wiederholbar)
  1. T1 lesen; die Stundenzeilen des Sensors ab T1 aus Home Assistant
  2. Stunde T1: Menge mit Anfangsstand 0 (die erste Stunde zählt ihren Zuwachs), Stand-Feld ohne Zuwachs
     (der erste Stand ist der Nullpunkt)
  3. neu gebildet werden nur Tage ab dem Tag von T1, an denen sich für mindestens eine Stunde der Wert des Felds ändert
     (jede Stunde zählt für ihren Kalendertag und für den Tag, in dessen Fenster [Vortag 23:00, 23:00) sie liegt);
     an diesen Tagen bildet eedc alle Felder neu wie «Tag neu aggregieren»
  4. Sicherung vorher: die ersetzten Zeilen des Felds ab T1 und die Tages- und Stundenzeilen der neu gebildeten Tage als ZIP
     unter <Datenverzeichnis>/sicherung-sensoruebernahme/ (einzug.SICHERUNG_ORDNER; im Add-on /data, Teil jeder HA-Sicherung);
     scheitert sie, läuft die Übernahme nicht
  5. in EINER Transaktion: Zeile «Quelle gewechselt» an T1 (die eine Stelle, an der die behaltenen Werte enden; Quelle
     davor ohne Sensor, den ein Leser nachlesen könnte), die Kanal-Quellen vor T1 als behalten markiert, der Kanal ab T1
     aus dem Sensor, die Zählerstände ab T1 aus den Kanalzeilen — die Sicht sieht den Stand davor oder danach, nie dazwischen
  6. abgeleitete Kanäle ab T1, dann die Tage aus 3
Ohne Werte vor T1: keine Zeile, keine Markierung — der Sensor gilt für alle Zeit.
Jede Übernahme (mit oder ohne Werte davor) hinterlässt in der Marke des Kanals die Spur «uebernahme» (T1, Sensor, Zeitpunkt,
Zahl der neu gebildeten Tage; uebernahme.py, Nachtrag N6): ohne Zeile nennt der Daten-Checker das Feld daraus unter
«Quelle gewechselt» (ohne behaltene Werte) und prüft die gespeicherten Monatswerte ab T1 bis zum Monat der Übernahme
(monatswert_ueberholt) — gemessen an der Produktiv-Kopie: Wallbox ab 31.10.2024, vorher kein Befund.
```

**Behaltene Werte.** Was vor T1 steht, gleicht eedc nie mehr mit Home Assistant ab: kein Abgleich liest den früheren Sensor
wieder, eine spätere Berichtigung des früheren Sensors in Home Assistant kommt nicht an, und fehlende Stunden oder Zählerstände
vor T1 füllt eedc nicht. Der Tagesweg liest das Feld an Tagen bis zum Tag von T1 aus seinen gespeicherten Stundenwerten
(`kanal/bilanz_adapter.KanalAlsHaQuelle`), ohne sie aus den gespeicherten Zählerständen; alle übrigen Felder aus Home Assistant.
Hat das Feld an einem Tag weder Stundenwerte noch Zählerstände, oder ergäbe ein Neu-Aufbau einen anderen Tageswert als den
behaltenen, bildet eedc diesen Tag **nicht** neu (`snapshot/eingefroren.py::tag_bleibt`, `::sperre_vor_t1`); der Daten-Checker
nennt solche Tage («… wird nicht neu gebildet», Vermerk `snapshot/gehaltene_tage.py`). Leistungs-Felder haben keinen Dialog: vor
dem Beginn der Statistik des zugeordneten Leistungs-Sensors bleibt der gespeicherte Verlauf, ab dann gilt Home Assistant —
am Tag des Beginns stundenweise gemischt. Ladezustand und Temperatur haben keine behaltenen Werte.

**Was eedc nicht löst** (je Satz im Dialog oder Lösungsweg):
1. Werte des früheren Sensors ab T1 behält eedc nicht; wer beide braucht, fasst sie in Home Assistant mit einem Template-Helfer
   zusammen und ordnet ihn zu.
2. Unerwünschte Vorgeschichte des zugeordneten Sensors (wiederverwendeter Sensor, Zähler neu begonnen) berichtigt eedc nicht —
   Lösungsweg in Home Assistant oder Template-Helfer; beim Update wird sie übernommen, die Auskunft «Quelle gewechselt» nennt
   Sensor und T1.
3. Zählt der Sensor ab T1 mit Lücken, zeigt eedc sie wie Home Assistant (Menge im ersten Wert danach).
4. Abgeschlossene Monate ändert eedc nicht; der Daten-Checker nennt abweichende («Gespeicherter Monatswert passt nicht mehr»).
   Der Vorschlag für den Monat von T1 ist wie der Tag von T1 gemischt: behaltene Werte bis T1, danach der Sensor — gleich der
   Monatssicht.
5. Bekommt der Sensor in Home Assistant nachträglich ältere Statistik, bleibt die Zeit davor behalten; sie wird erst
   übernommen, wenn der Anwender die behaltenen Werte löscht (die Auskunft nennt es).
6. Führt Home Assistant einen Teil der Statistik nicht mehr, behält eedc die gespeicherten Stunden (Auskunft ohne Knopf).
7. Wechsel A → B → A: die Statistik von A gilt ab ihrem Beginn durchgehend und ersetzt die Zeit von B.
8. Gelernte Prognose-Größen können sich an neu gebildeten Tagen ändern, auch vor einem Wechsel (Tage mit 0 gehen ins Lernen ein).

**Beim Update** (`zuordnung_wechsel/einzug_update.py`, Start-Migration in `core/database.py`, ohne Home Assistant angelegt):
ein Lauf je Feld, dessen wirksame Quelle ein Sensor aus Home Assistant ist und dessen Kanal eine andere Quelle trägt (anderer
Sensor, MQTT, eigene Zählerstände), eine Zeile «Quelle gewechselt» aus 4.3.2 hat oder innerhalb der Statistik des Sensors eine
in der Werkbank verworfene Zeit — diese wird wieder aus Home Assistant übernommen. Gemessen an den Kopien (27.11.2026,
`einzug_update.felder`): Lab 22 Felder (eins MQTT → Home Assistant, 21 Test-Felder mit Wechsel), Nachbau 1 Feld (Wallbox,
früherer Sensor); an den Anlagen ohne solchen Wechsel kein Feld. Der Lauf beginnt, sobald Home Assistant erreichbar ist
(Stundenlauf); solange er offen ist, nennt der Vergleich mit Home Assistant das Feld nicht. Protokoll: «Update: Werte der
zugeordneten Sensoren werden übernommen», je fertigem Feld «Update: Werte des zugeordneten Sensors übernommen» mit T1, Zahl
der neu gebildeten Tage und Ort der Sicherung.

**Der Dialog beim Wechsel** (`zuordnung_wechsel/bleiben.py::angaben`): nennt T1 («Home Assistant führt für … Statistik seit …
Uhr»), den Zeitraum der Werte davor und die gespeicherten Monate ab T1. Ohne Werte vor T1 fragt er nicht («Sensor übernehmen?»);
ohne Statistik geht «Bisherige Werte bleiben» nicht (erst ab der ersten vollen Stunde); ohne erreichbares Home Assistant legt
eedc den Lauf an und übernimmt, sobald es erreichbar ist.

**«Keine».** Ein Feld, das mit «Bisherige Werte bleiben» auf «Keine» gestellt wurde, zählt ab dem Wechsel **0** wie ein
stehender Zähler — in jeder Summe und Ableitung (Eigenverbrauch, Autarkie, Kosten); die Werte bis dahin bleiben
(`snapshot/feld_bis_grenze.py`, Kanal-Leseschicht `services/kanal/regel_null.py`). Die gespeicherten Werte nach dem Wechsel
verschwinden sofort aus der Sicht, nicht erst nach «Tag neu aggregieren». Für die Frage «welcher gemessene Wert ist
versprochen?» (Daten-Checker «Tageswerte fehlen») verspricht ein solches Feld nach dem Wechsel nichts
(`feld_bis_grenze.ohne_regel_null`). Speicher-Spalte am Tag ohne Lade- und Entladegeschehen «—» wie jeder solche Tag. Live-Zählerstände
schreibt eedc für ein Feld auf «Keine» nicht mehr (`snapshot/fallback.live_snapshot_if_missing`). Die Stundenwerte eines Geräts in
*Cockpit → Tag* zeigen sein Leistungs-Feld — ein eigenes Feld mit eigener Zuordnung; ein Zähler-Feld auf «Keine» ändert sie nicht.

**E-Mobilität im Monat eines Wechsels auf «Keine».** Geht im Monat ein Feld eines Geräts der E-Mobilität auf «Keine», ist der
Monat die **Summe der Tage** (`kanal/geraete_leser._monat_aus_tagen`; gemessen in einer Prüfwelt 1 140,48 statt 167,77 kWh),
der PV-Anteil der der Tage. Ladeblöcke gelten in diesem Monat nicht; die Zahl der Ladevorgänge der Tage, an denen der Zähler
des Fahrzeugs maß, bleibt sichtbar. **Wallbox auf «Keine»:** ab dem Wechsel zählt der Ladezähler des E-Autos (die Wallbox gilt
dort als ohne Sensor); E-Autos, die im Monat «ohne Sensor» gelten, tragen keine eigene Zeile, die Wallbox-Zeile trägt ihre
Anteile. Den PV-Anteil rechnet eedc dann aus den Stunden des E-Auto-Zählers — meldet er die Ladung gesammelt in einer Stunde,
ändert sich der Anteil (gemessen an einer Anlage: November 54,0 % → 80,0 %). Zwei Wallboxen, eine auf «Keine»: die andere zählt
weiter, das E-Auto springt nicht ein. Ein E-Auto-Feld ganz nach seinem Wechsel gilt im Monat als «ohne Sensor»; ist dagegen nur
ein Teil des Monats betroffen und misst eine Wallbox, gilt es schon im Monat des Wechsels so. **Ladeblöcke an Tagen mit behaltenen
Werten oder nach «Keine»:** der Zähler des Fahrzeugs liest seine Stunden dort aus dem Gespeicherten (Stundenwerte, sonst Stände;
`snapshot/eingefroren.zusatz_slots`) — die Blöcke bis zur letzten gespeicherten Stunde bleiben, auch nach «Tag neu aggregieren»
(gemessen: Tag des Wechsels 0 → 10 Blöcke).

**Ein Feld, das an einem Tag leer ist, steht nicht in der Auswahl des Tags (Nachtrag N10, Entscheid Gernot 28.11.2026).** Mehrere
Regeln wählen zwischen Feldern nach ihrer Quelle: die Wallbox mit Ladezähler verdrängt die Heimlade-Felder des E-Autos (N-196);
«Heim: Netz» geht vor «Heim: gesamt», das vor «Heim: PV» und dem Fahrverbrauch (N-555); «Heim: PV/Netz» verdrängt den
abgeleiteten PV-Anteil; der Gesamtzähler der Wärmepumpe geht vor den feinen Achsen und diese vor den Betriebsart-Zählern (K3); ein
gemessener Betriebsart-Zähler verdrängt den aus der Mitschrift abgeleiteten Strom je Betriebsart (K2); die Leistungs-Serie der
Wallbox verdrängt die kW-Kurve des E-Autos. Bis 4.3.2 galt jede dieser Regeln ab der **Zuordnung**, auch wenn die Quelle noch
keinen Wert führte — der Tag zeigte dann nichts. Jetzt gilt (`kanal/bilanz_adapter.geloeschte_eauto_felder`, die eine Menge;
Form «wie Keine» in `snapshot/feld_bis_grenze._ohne_felder`):

```
leer am Tag D  =  Werte gelöscht (Teil 2s, H59)
               ∪  Quelle beginnt nach D, bzw. das Feld hat noch keinen Kanal mit Zeile (R-D1)
               ∪  Quelle beginnt im Lauf von D und ein Geschwister-Feld desselben Geräts deckt D ganz
                  (nicht für den Ladezähler der Wallbox — der wechselt stundengenau, s. u.)
Beginn        =  nur der bestätigte: erste Zeile der HA-Statistik mit Nachfüll-Marke, erster MQTT-Stand der ersten Quelle;
                 im Zweifel (Zeilen ohne bestätigten Beginn) ist das Feld nicht leer
Regel-Felder  =  Wallbox und E-Auto «Ladung gesamt», «Heim: PV», «Heim: Netz»;
                 Wärmepumpe Strom gesamt, Strom Heizen, Strom Warmwasser, die vier Betriebsart-Zähler
```

Ein leeres Feld steht in der Auswahl des Tags wie «Keine»: es zählt, was ohne es zählt — **bis der neue Sensor Werte führt,
zählt weiter, was vorher galt**. Eine frühere Quelle des Felds zählt mit (es gilt das Feld, nicht der Sensor). Nach dem Beginn
bleibt alles: eine Lücke ist eine Zählerlücke wie in Home Assistant, ein Zuwachs 0 ist ein Wert (kein Mengenvergleich, #262).
Wer die Auswahl je Tag merkt (`kanal/stunden_leser`), merkt die Menge mit (`feld_bis_grenze.tag_art`). Je Regel:

- **Wallbox gegen E-Auto, stundengenau** (Abschnitt 2l): vor dem Tag des Beginns zählt das E-Auto; am Tag des Beginns zählt es bis
  zur ersten Stunde der Wallbox, die Wallbox ab dort (`feld_bis_grenze.wallbox_vor_erstem_wert`, Beginn aus
  `wallbox_beginn` = bestätigter Beginn; bei MQTT die Stunde nach dem ersten Stand, denn die Stunde des ersten Stands trägt
  keinen Zuwachs). Prüfwelt (E-Auto 1,5 kWh/h, Wallbox 1,32 kWh/h, Statistik der Wallbox ab 31.10. 04:00): 30.10. E-Auto 36,0 ·
  31.10. E-Auto 6,0 + Wallbox 26,4 · 01.11. Wallbox 31,68 (bis 4.3.2: 30.10. «—», 31.10. Wallbox 25,08). Damit der Tag des Beginns
  ein Tag aus der Statistik bleibt, beginnt der abgeleitete PV-Anteil eines Geräts mit dessen Ladezähler: seine erste Zeile ist
  ein Anfang wie die erste Zeile einer HA-Statistik (`kanal/lesen._abgeleitet_beginn_sql`, Anfangsstand 0), wenn der
  Ladezähler desselben Geräts dort bestätigt beginnt.
- **Heimladung nach Quelle, PV-Anteil, K3, Betriebsart-Zähler — tagesgenau:** am Tag des Beginns zählt der bisherige Wert den
  ganzen Tag, die neue Quelle ab dem Folgetag. Ohne bisherigen Wert (kein Geschwister-Feld deckt den Tag) zählt die neue Quelle
  ab ihrer ersten Stunde, wie Home Assistant. Prüfwelt «Heim: Netz» (0,9 kWh/h) ab 31.10. 04:00 neben «Heim: gesamt» (1,5):
  30.10. 36,0 · 31.10. 36,0 · 01.11. 21,6 (bis 4.3.2: «—» · 18,0 · 21,6).
- **Abgeleiteter PV-Anteil** (`kanal/abgeleitet.lade_auswahl`): vor dem Beginn von «Heim: PV/Netz» wird er abgeleitet, wo es ihn
  gibt — nur im laufenden Monat (H-2 bleibt: kein abgeschlossener Monat wird gedeckt); fehlt er, zählt die Ladung ohne Aufteilung
  (`kanal/geraete_leser._regel_lage`: in einem Zeitraum mit einem Regel-Feld vor oder bei seinem Beginn wird der Anteil
  verlangt, wo es ihn gibt). In der letzten Stunde des Kalendertags (23–24 Uhr, sie gehört dem Bestandstag danach) leitet ein
  Gerät ab, wenn es im Kalendertag ableitet (`abgeleitet.auswahl_der_stunde`).
- **Monat des Beginns = Summe der Tage** (`kanal/geraete_leser._beginn_im_fenster` öffnet `_monat_aus_tagen` wie der Monat eines
  Wechsels auf «Keine»): Prüfwelt Wallbox ab 02.11. 04:00, E-Auto mit gleicher Rate: *Cockpit → Monat* November 63,36 = Σ Tage
  (bis 4.3.2: 62,04 aus der Zahl je Auto gegen 25,08 der Tage). Trägt ein Gerät an einem Teil der Tage den
  abgeleiteten Anteil und an den übrigen eine gemessene Aufteilung, trägt der Monat die Summe beider
  (`_mit_abgeleitetem_anteil`; Prüfwelt «Heim: PV» ab 01.11. 04:00: November 31,2 = 19,2 abgeleitet + 12,0 gemessen, bis 4.3.2
  22,0). **Nachtrag N11 (Entscheid Master H-N11-1):** beginnt die Quelle, die der Monat nach N-555 wählt («Heim: Netz» eines
  E-Autos), erst im Monat, ist der Monat die Summe der Tage — die Tage, an denen das Auto ohne Aufteilung zählte («Heim: gesamt»),
  kommen in seine Aufteilung: ihr abgeleiteter PV-Teil nach «Heim: PV», der Rest nach «Heim: Netz»
  (`_netz_ab_dem_beginn`). Prüfwelt «Heim: Netz» (0,9) ab 02.11. 04:00 neben «Heim: gesamt» (1,5), Uhr 04.11.: November 93,6 =
  36,0 + 36,0 + 21,6. Deckt die gewählte Quelle den Monat ganz,
  bleibt N-555 unverändert: unter einer zählenden Wallbox folgt der Monat der Zahl je Auto («Heim: gesamt» 72,0),
  die Tage der Wallbox (63,36). Mit Monatsabschluss gilt der Abschluss; der Vorschlag je Feld im Monatsabschluss liest das
  Kanal-Δ des Felds (`wahl.ergebnisse`) und bleibt der Teilmonat mit Warnung (39,6 ab 02.11.).
- **K3 der Wärmepumpe**: Tagesweg und Nenner-Abzug der Arbeitszahl wählen dieselbe Stufe je Tag
  (`snapshot/aggregator.get_wp_strom_stufe_je_investition(…, tag=…)`, `get_wp_strom_stufe_je_tag`; Klasse N-462). Prüfwelt
  Gesamtzähler (1,0 kWh/h) ab 31.10. 04:00 neben Heizen 0,5 + Warmwasser 0,3: 30.10. 19,2 · 31.10. 19,2 · 01.11. 24,0 (bis 4.3.2:
  «—» · 20,0 · 24,0); *Cockpit → Tag* und die Tagesliste der API (`/energie-profil/{id}/tage`) zeigen vor dem Beginn dieselbe Zahl.
- **Betriebsart-Zähler:** seit N-845 (7.12.2026) schreibt eedc den abgeleiteten Strom je Betriebsart für jedes Gerät mit
  Mitschrift und Stromzähler, auch neben Betriebsart-Zählern (`kanal/modus_strom.abzuleitende_geraete`; bis 4.3.6 nur bis zum
  Ende des letzten Tags, an dem die gemessenen Zähler leer waren, `betriebsart_leer_bis`, entfallen). Die Tagesregel bleibt beim
  Leser: am Tag des Beginns misst der Zähler nicht (`snapshot/aggregator.get_betriebsart_strom_tageswerte`), dort zeigt die
  Betriebsart die Ableitung. Prüfwelt (Mitschrift «Heizen», Strom 0,8 kWh/h, Zähler ab 01.11. 04:00): 29.–31.10. und 01.11. je
  19,2 (bis 4.3.2: «—» und 16,0).
- **Leistungspfad** (Regel 6, Nachtrag N11/N12; `live_sensor_config.emob_auto_verdraengt` über `verdraengte_autos`, dieselbe
  Stelle für *Live → Tagesverlauf*, die Langzeitstatistik (`lts_tagesverlauf._emob_quelle_mit_werten`) und die Tag-Ansicht
  (`energie_profil/tag._emob_ladung_leistung`)): entschieden wird an den Werten der Leistungsreihen des Tags, nicht am Beginn eines
  eedc-Kanals. Hat die Reihe einer Wallbox in Betrieb am Tag Werte — auch eine gemessene 0 W ist ein Wert —, steht nur die
  Wallbox. Die kW-Kurve des E-Autos steht nur, wo die Wallbox am Tag keine Werte hat **und** das Auto welche hat; hat auch das
  Auto keine, fällt seine Serie wie bis 4.3.2 (keine leere Serie). Vor dem HA-Abruf verdrängt eine MQTT-Wallbox mit Werten
  (N-779); der reine MQTT-Tagesverlauf (`_mqtt_emob_quelle`) entscheidet ohne die Werte des Tags.
  Der gespeicherte Leistungsverlauf vor dem Beginn der Statistik eines Sensors (0.4, `energie_profil/leistung_vor_beginn`) folgt
  derselben Entscheidung mit den Werten der Kurve des Tags (Nachtrag N13): steht die Kurve des E-Autos, bleiben auch seine
  gespeicherten Stunden davor; verdrängt die Wallbox das Auto, kommt keine Auto-Stunde aus dem gespeicherten Verlauf.
- **Was versprochen ist** (`komponenten_beitraege.erwartete_komponenten_keys`, `leer`): vor dem Beginn verspricht der Tag, was
  der Tagesweg dann zählt — der Daten-Checker «Tageswerte fehlen» und die Tages-Reparatur fragen dasselbe.
- **Bleibt bei der Zuordnung von heute** (`feld_bis_grenze.mapping_des_tags(…, vor_beginn=False)`): der Daten-Checker
  «Komponente ohne Zähler» samt Zusatz-Zählern und die Erwartung der MQTT-Topics — ein zugeordnetes Feld, dessen Quelle noch
  nicht begonnen hat, zählt dort als zugeordnet; kein Befund kommt hinzu oder verschwindet.
- **Jeder Tag folgt der Definition seines Wegs:** die Kanal-Leser nehmen den bestätigten Beginn (erste Kanalzeile mit
  Nachfüll-Marke bzw. erster MQTT-Stand); der **Tagesweg aus Home Assistant** (`aggregate_day`, Neuaufbau, HA-Vergleich;
  `kanal/bilanz_adapter.leere_felder_tagesweg`, `wallbox_beginn_tagesweg`) nimmt für ein Feld mit HA-Sensor den Beginn seiner
  HA-Statistik (`ha_statistik_rand.erste_zeile`, je Sitzung und Sensor einmal gelesen) — «es gilt der zugeordnete Sensor, soweit
  Home Assistant ihm Statistik führt». Ist der HA-Beginn nicht lesbar, gilt die Regel dort nicht. Prüfwelt (Kanal ab 29.10. 23:00
  gekürzt, Marke steht, Home Assistant führt die Wallbox seit dem 26.10.): der Neuaufbau beim Update behält am 28.10. 31,68.
- **Eine frühere Quelle des Felds zählt mit** (Entscheid Master H-N10-4; `kanal/bilanz_adapter._fruehere_quelle_bis`): gilt für
  das Feld um den Tagesbeginn laut verzeichnetem Wechsel eine frühere Quelle (Home Assistant, MQTT, eingefroren; nicht «Keine»,
  nicht «Daten vor der Änderung löschen»), ist es an diesem Tag nicht leer — im Tagesweg und in den Kanal-Lesern; der Beginn des
  heutigen Sensors ist dann ein Sensorwechsel (die Grenze des Wechsels gilt stundengenau), kein Beginn des Felds. Prüfwelt (Wallbox
  bis T1 = 29.10. 10:00 eingefroren, danach ein neuer Sensor): der Neuaufbau des 28.10. hält 31,68 (bis H-N10-4: Wallbox «—»).
  Ebenso ist ein Feld nicht leer, für das eedc Zählerstände führt, auch wenn sein Kanal noch keine Zeile hat
  (`_mit_staenden`; Prüfwelt zweier Wallboxen, die zweite nur mit Ständen: 24,0 + 48,0).
- **Nur ein zugeordnetes Feld liegt «vor Beginn»** (`bilanz_adapter._zugeordnete_felder`, H-N10-5): ein nie zugeordnetes Regel-Feld
  ist kein leeres Feld. **Am Tag des Beginns einer Wallbox** zählt das E-Auto nur dann bis zu ihrer ersten Stunde, wenn eines seiner
  Felder davor Werte führt (`feld_bis_grenze.eauto_erster_wert`); sonst zählt die Wallbox ab ihrer ersten Stunde, wie in Home
  Assistant. **Monat mit Ladeblöcken** (N9 P2): als Beginn der Quelle
  «Heim: gesamt» zählt die früheste Kanalzeile oder der früheste Zählerstand, nicht der erste Ladeblock (eine Ladung ist nicht der
  erste Wert); ist der Beginn unbekannt, gilt die eigene Messung wie vor N9 (Produktiv-Kopie 03/2026 unverändert 165,43, Vorschlag
  41,4 «ab 27.03.» mit Warnung).
- **«Heim: PV» am Tag seines Beginns** (`GLEICHE_GROESSE`): an seine Stelle tritt nur ein Wert derselben Größe — der abgeleitete
  PV-Anteil desselben Geräts; «Ladung gesamt» ist eine andere Größe. Gibt es den abgeleiteten Anteil an dem Tag nicht (H-2), zählt
  «Heim: PV» ab seiner ersten Stunde wie in Home Assistant (Prüfwelt: Beginn 04:00, 20 × 0,5 = 10,0; Nachbau 18.03.2026: 1,31).
- **Grund vor dem ersten Wert:** *Cockpit → Tag* nennt für ein zugeordnetes Feld vor dem Beginn seiner Quelle «Zähler zugeordnet,
  aber für diesen Tag liegen keine Zählerstände vor …» (Wärmepumpe: «für diesen Tag keine Zählerstände», ohne Handgriff), nicht
  «Kein Zähler zugeordnet» (`snapshot/aggregator._vor_beginn_des_tags`); der Tag-Status sagt «Für diesen Tag führt der
  zugeordnete Sensor noch keine Werte.» (Lage `vor_erstem_wert`). Die Werkbank-Vorschau «Tag neu aggregieren» und die
  Rückmeldung des Laufs nehmen die Menge des Tagesweges (`mapping_des_tags(…, tagesweg=True)`) — sie sagen, was der Lauf liest.
- **Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen»:** gesperrt ist nur, wo ein Neuaufbau des Tags den Wert wieder aus
  Home Assistant schriebe (die allgemeine Regel, `verwerfen_vor_zeitpunkt._ha_bestandstage`). Der Tag, an dem der Ladezähler einer
  Wallbox bzw. eines E-Autos bestätigt beginnt, ist seit N10 ein Kanal-Tag — dort trifft der Grund nicht zu, die Werkbank führt
  aus (Nachtrag N11; gemessen: nach Werkbank und Neuaufbau bleiben die verworfenen Tage «—»).
- **Kanal-Tag ohne Wert in der Tageszeile:** kommt jede Gruppe aus den Kanälen und bleibt kein Wert in der Tageszeile, trägt
  sie die Herkunft «Kanal-Tag» am Ganzen (`energie_profil/mengen_weiche.Weiche.herkunft`, Schlüssel `komponenten_kwh`) — sonst
  fände der Lauf «umgelegte Tage» ihn später nicht wieder.

**Bleibt bei der Zuordnung von heute:** die Abdeckungs-Prüfung, die erwarteten MQTT-Topics, der Vorschlag im Monatsabschluss
(«…, ab TT.MM.») und die Befunde «Sensor ohne Langzeitstatistik» und «Topic nie empfangen». Der **Fahrverbrauch** zählt vor dem
ersten Wert eines zugeordneten Ladezählers weiter wie vor der Zuordnung; nach dem ersten Wert gilt N-555 unverändert (ein stummer
Ladezähler lässt den Fahrverbrauch nicht einspringen). **Nach «Daten vor der Änderung löschen»** trägt das Feld vor dem neuen
Beginn nichts und die Auswahl gilt wie ohne das Feld; in einem abgeschlossenen Monat davor entsteht dabei kein abgeleiteter Wert
(H-2) — dort zählt die Ladung ohne Aufteilung bzw. kein Strom je Betriebsart. **Nach «Bisherige Werte bleiben»** bleiben die
alten Werte und ihre abgeleiteten bis zum Beginn der neuen Quelle. Tageszeilen einer früheren Quelle vor einem bestätigten Beginn
sind nicht eigens geschützt: beim Lesen ändert sich dort nichts, beim Neubilden gilt dasselbe wie in 4.3.2.

**Löschen bei gemeinsamem Tageswert** («Daten vor der Änderung löschen», Befund-Knopf «Werte löschen», Werkbank;
`services/feld_loeschen.py::loesche_vor`, `services/feld_loeschen_geteilt.py`): gelöscht wird nur, was allein dieses Feld
schreibt. Teilen sich zwei Felder eines Geräts einen Tageswert, bleibt er stehen; eedc bildet solche Tage danach neu, wenn sich
dabei kein anderer Wert ändert (Regel (a): der Neu-Aufbau lässt den Tag stehen oder ändert nur das Gerät; (b): ändert sich ein
anderer sichtbarer Wert um ≥ 2 kWh und ≥ 5 %, bleibt der Tag). Fortschritt und Protokoll nennen das Ergebnis («Gemeinsame
Tageswerte neu gebildet: …»). Die gelöschte Zeit eines E-Auto-Felds zählt wie ein Auto ohne dieses Feld (ohne PV/Netz-Aufteilung,
wo kein abgeleiteter Anteil besteht).

**Was ein Löschweg löscht und neu bildet (Nachtrag N9, Regel Gernot 28.11.2026: «auch alle aus einem geänderten Sensor
gebildeten Werte gelöscht und auf Basis des neuen Sensors neu gebildet»).** Nach jedem Weg, der die Werte eines Felds vor `t`
löscht («Daten vor der Änderung löschen», «Keine» mit «löschen», Werkbank «Behaltene Werte löschen» und «Werte eines Felds vor
einem Zeitpunkt verwerfen», Befund-Knopf «Werte löschen»), bildet der Lauf **jeden Tag** neu, an dem das Feld vor `t` Werte hatte
— die Tage mit einem Schlüssel des Felds in der Tageszeile **und** die Tage vom ersten bis zum letzten Kanal-Stand des Felds
(`feld_loeschen.tage_neu`/`_tage_mit_kanal`; an einem Kanal-Tag trägt die Tageszeile keinen Schlüssel des Felds, die aus ihm
gebildeten Werte stehen aber dort). Nach dem Nachfüllen kommen die Tage dazu, an denen die neue Quelle Werte führt
(`tage_mit_neuer_quelle`). Ladeblöcke, deren Sprung (E-Auto «Heim: gesamt») bzw. eine Stunde (Wallbox-Ladung) vor `t` liegt,
löscht der Weg selbst (`ladebloecke_vor`) — auch wenn der Neu-Aufbau eines Tages abbricht. Danach zieht der Lauf für jeden
Monat mit Abschluss, dessen Tage er neu gebildet hat, nach, was der Monatsabschluss aus den Tagen schreibt (Rollup:
Überschuss, Defizit, Vollzyklen, Performance Ratio, Peak-Netzbezug; Strom je Betriebsart — `korrektur_lauf.
monatsabschluss_nachziehen`; ein Anwenderwert gewinnt weiter). Gemessen in der Probe Feldart × Weg × Speicher
(`tests/test_ein_sensor_je_feld_n9.py`): vorher blieben an Kanal-Tagen Ladeblöcke, Heimladung aus PV/Netz/Speicher und das
Cockpit aus den gelöschten Werten stehen (E-Auto, Wallbox, Netz, Speicher), und der Rollup des abgeschlossenen Monats.
**Erste Zuordnung** eines Sensors mit Statistik vor der Zuordnung: der Lauf verwirft und schreibt die abgeleiteten Kanäle ab
T1 neu (`umgelegte_tage._abgeleitete_ab`, wie der Einzug). **Gespeicherte Abschluss-Felder** (Monatsabschluss, Handeingabe)
bleiben bei jedem Weg; ein geleertes Feld im Formular löscht seinen Wert. **Gerät löschen** löscht auch die Kanäle
`abgeleitet:inv:<id>:…` (`investitionen/crud._entferne_messreihen`). Das **Korrekturprofil** der PV-Prognose braucht keinen
eigenen Schritt: der nächtliche Lauf (02:30, `scheduler.korrekturprofil_aggregation_job`) rechnet alle vier Stufen vollständig
aus den gespeicherten Stunden der letzten 730 Tage neu und überschreibt sie.

**Tag aus Stundenwerten und Zählerständen** (`snapshot/aggregator.py::slots_aus_staenden`): je **Stunde** zählt die gespeicherte
Stundenzeile aus Home Assistant, sonst das Paar der Zählerstände um die Stunde; ein Stand-Paar, dessen Spanne eine solche Stunde
berührt, entfällt (keine Doppelzählung). Gemessen am Tag eines Wechsels: 5,02 → 12,85 kWh; ist der Folgetag ein Tag aus der
Statistik, kommt die Stunde 23–24 als Randstunde dazu (unten; Nachtrag N3, R8: 12,855 + 0,30 = 13,155 kWh, Speicher 3,285 − 0,06 =
3,225 — gezeigt 13,15 und 3,22). Nach «Werte eines Felds vor einem
Zeitpunkt verwerfen» zählt die erste Stunde ab dem Zeitpunkt (der Stand am Zeitpunkt bleibt als Anfangsstand; gemessen
30,36 → 31,68 = Home Assistant); ein Stand-Feld zählt ab dem Zeitpunkt, der Vortag zeigt «—» (Gaszähler 12, 12, 5 → —, 9,5,
5,0). Ohne Stand genau am Zeitpunkt fehlt die erste Stunde; die Vorschau der Werkbank sagt es. Trägt der Kanal des Felds vor dem
Zeitpunkt keine Stunde (er beginnt erst danach), verliert er mit der Teilung den Beginn der Statistik in Home Assistant als
Anfangsstand; der Lauf bildet dann auch die Tage nach dem Tag des Zeitpunkts bis zum Tag seiner ersten Stunde neu
(`feld_loeschen._folgetage_ohne_anker`, Nachtrag N3, R7) — gemessen (Zeitpunkt 28.10. 05:00, Kanal ab 29.10.): 29.10. Netzbezug
«—» → 21,6, Wärmepumpe «—» → 19,2, PV «—» → 14,4 (= Home Assistant); ist der Folgetag ein gewöhnlicher Tag (Kanal mit Stunden vor
dem Zeitpunkt), bleibt er, wie er war (31.10. 21,6).

**Übergang älterer Tag ↔ Tag aus der Statistik** (`services/kanal/tagesnaht.py`): ein Tag aus der Statistik ist der Kalendertag
[00:00, 24:00), ein älterer gespeicherter Tag das Fenster [Vortag 23:00, 23:00). Am Übergang zählt jede Stunde genau einmal: vor
einem Tag aus der Statistik nimmt der ältere Tag die Stunde 23–24 aus dem Kanal dazu (seine Stundentabelle zeigt dann 25 Zeilen,
«23–24» am Ende), nach einem solchen Tag zählt die erste Stunde des älteren Tags nicht. Gelesen wird beim Lesen, gespeichert wird
nichts. Gemessen (Lab): 2,64 → 2,76 kWh. Jedes Gerät, für das der Kanal die Stunde 23–24 führt, zählt sie am älteren Tag mit —
auch wenn dessen Tageszeile das Gerät sonst nicht trägt (seine erste Stunde in Home Assistant ist die Stunde 23–24; Nachtrag N13,
`tagesnaht._plus_minus`): Tagesliste, Aufteilung in *Energieprofil → Monat*, *Cockpit → Monat/Jahr* und der Kopf von
*Energieprofil → Monat* (Summe der Stundentabelle) zählen dieselbe Menge (Lab, Anlage 6, 18.11.2026: Modul 58 mit 3,36 kWh,
November 23 252,32 kWh in jeder Sicht). Ausgenommen ist ein Feld, dessen Werte gelöscht sind («Daten vor der Änderung löschen»):
seine Kanalzeilen sind gelöscht, die Stunde 23–24 trägt es nicht, es bleibt «—». **Was der ältere Tag abgibt (Nachtrag N3, R4):** seine Tageszeile gibt nach einem Tag aus
der Statistik ab, was der Tag für die Stunde Vortag 23–24 **selbst** trägt — Slot 0 seiner eigenen Stundenzeile (Netzbezug und Einspeisung
aus ihren Stundenfeldern; die Geräte einer Art aus dem Stundenfeld ihrer Art — `pv_kw` für PV, BKW und Erzeuger hinter dem Zähler,
`waermepumpe_kw`, `wallbox_kw`, `batterie_kw`: trägt es dieselbe Summe wie die Stunde des Tags aus der Statistik davor über alle
Schlüssel dieser Art, gilt dessen Aufteilung je Gerät, ein Schlüssel ohne Stunde dort trägt nichts; sonst das Stundenfeld, wenn das
Gerät das einzige seiner Art ist) —, nie mehr als seinen Tageswert, nie unter 0 und ohne Vorzeichen-Dreh; der Speicher (Ladung und
Entladung saldiert) gibt die Stunde mit ihrem Vorzeichen ab (eine Entladestunde an einem Ladetag macht den Tag ohne sie zu einem
größeren Ladetag), nur ein Vorzeichen-Dreh endet bei 0. Trägt er für einen
Schlüssel keine eigene Stunde, bleibt sein Tageswert dafür unverändert, und der Tag aus der Statistik davor behält seine Stunde. Bis dahin zog die Naht die Stunde des Kanals ab — stammte die Tageszeile aus einer anderen Quelle, entstanden
Wallbox 0,0 → 11,0, PV 1,2 → −0,8. **Stundentabelle (R5):** hat der ältere Tag eine Geräte-Gruppe aus dem Kanal (Stundentabelle im
Raster «Beginn»), trägt seine Stunde 23 die Randstunde, die die Tagesliste ihm zuzählt — gemessen Σ Stundentabelle 29.–31.10. 43,2
→ 44,1 = Σ Tagesliste = Home Assistant. Die Stunde Vortag 23–24 steht dort unter dem Vortag (Raster «Beginn»), die Tagesliste zählt
sie dem älteren Tag zu (Fenster [Vortag 23:00, 23:00)) — je Tag können beide darum um diese eine Stunde auseinanderliegen, in der
Summe nicht. Zählerstand-Fenster am Übergangs-Tag (Tagesdetail, Wärme-Verlauf, Netzladung) folgen
derselben Regel (`tagesnaht.fenster_naehte`).

**Zeitumstellung.** Herbstnacht: den Zählerstand zur Stunde liest eedc auf der Unix-Zeit (`ha_statistics_service.get_value_at`),
nicht auf der Wanduhr — der Stand «03:00» ist der nach der doppelten Stunde; die Stunden-Regel der E-Mobilität gilt je
Kanalzeile. Frühjahrsnacht: gespeicherte Stände um 03:00, die den Stand von 04:00 tragen (gemessen: 2 von 17 an einer Kopie), liest
eedc nach dem Update einmal neu aus Home Assistant, wo der zugeordnete Sensor gilt (`snapshot/fruehjahr_staende.py`, ein Lauf je
Anlage, Protokoll «Stände der Frühjahrsnacht werden neu gelesen»).

**Neues Gerät mit Beginn in der Vergangenheit** (`services/kanal/umgelegte_tage.py`): legst du ein Gerät mit Anschaffung in der
Vergangenheit an oder änderst die Zuordnung so, dass abgeschlossene Tage aus der Statistik ihre Gruppe nicht mehr decken, bildet
eedc diese Tage im Hintergrund neu, sobald Home Assistant erreichbar ist (Protokoll nach dem Lauf «n Tage neu gebildet» — es zählt
nur gebildete Tage, Nachtrag N3, R6). **Hat Home Assistant für einen solchen Tag nicht für jedes Feld Werte** (der Weg über
Home Assistant endet ohne Tag), bildet der Lauf ihn aus den bei eedc gespeicherten Stundenwerten (`kanal/umgelegte_tage_bilden.py`,
Nachtrag N4, Entscheid Master H69 = Weg (b)): je Feld über dieselben Leser, über die der Tag vorher gelesen wurde
(Kanal-Stundentag, Komposition der Bilanz); das Feld, das den Tag umgelegt hat (sein Kanal hat dort keine Zeile oder beginnt im
Tag), zählt ab seinem ersten gespeicherten Stand — davor nichts (`lesen.ab_erstem_stand`, nur in diesem Lauf). Geschrieben wird
genau dieser Tag, als Bestandstag wie «Tag neu aggregieren» ihn schreibt: Stundenzeilen im Rückwärts-Fenster (Slot 0 = Vortag
23–24 Uhr), Tageszeile mit Regelmarke, Herkunft `auto:gespeicherte_stunden` (die Gruppen, die weiter aus der Statistik kommen, im
Eintrag; sie bleiben leer). Die Tageswahl ändert sich nicht, kein anderer Tag wird angefasst. Der Tag zeigt danach die Werte der
übrigen Geräte; seine Tagessumme folgt dem Fenster des Bestandstags (an der Naht zu einem Tag aus der Statistik kommt die Stunde
23–24 dazu, H62). Fehlt eedc eine Stunde dieses Fensters (etwa die Stunde Vortag 23–24 vor der ersten gespeicherten Stunde) oder
deckt ein Feld den Tag aus einem anderen Grund nicht (es endet vor dem Tagesende), bildet der Lauf den Tag nicht: er steht mit Grund
im Zustand des Laufs (`korrektur_lauf.LaufTagNichtGebildet`, mit den Feldern, die ihn nicht decken) und im Protokoll unter «nicht
gebildet». Gemessen an der Lab-Kopie (Attrappe nur mit Energie-Summen): Anl. 6, 01.11., 17.11., 18.11. vorher «—», danach in `/tage`
PV 614,96 · 622,16 · 678,99 kWh (als Kalendertag gelesen waren es 617,86 · 620,72 · 652,83); 23.11., der letzte Tag der Kopie, bleibt
«nicht gebildet»; alle übrigen Tage beider Kopien unverändert.

**Erste Zuordnung** (`services/zuordnung_wechsel/erste_zuordnung.py`, Nachtrag N7, Entscheid Master H81 = Weg (A)): ordnest du einem
Feld ohne eigene Werte zum ersten Mal einen Sensor aus Home Assistant zu, bildet derselbe Lauf die Tage, die eedc schon führt, ab
dem Tag von T1 im Hintergrund neu — es entstehen keine neuen Tage (eine Neueinrichtung ohne Tage legt keinen Lauf an), ein Tag mit
behaltenen Werten eines anderen Felds bleibt stehen und steht im Befund «… wird nicht neu gebildet»; MQTT und eedc ohne Home
Assistant bleiben, wie sie waren. Angelegt wird der Lauf in der Transaktion der Zuordnung (`verzeichnen.verzeichne` — Feld-Route,
Energie-Vorschläge, Preset); der Daten-Checker nennt das Feld unter «Quelle gewechselt» (ohne behaltene Werte, Spur wie beim Einzug
ohne Werte davor). Gemessen an der Prüfwelt n624 F03 (Anlagenzähler am 03.07. über die Feld-Route zugeordnet, Statistik seit
31.05.): vorher 01./02.07. je 3,0 und *Cockpit → Monat* 27,0, danach je Tag 21,0 und 63,0 = *Energieprofil → Monat*.

**Vergleich mit Home Assistant** (Daten-Checker, Hinweis am leeren Tag; `daten_checker/datenquelle/ha_vergleich.py::
lade_ha_vergleich`): je Feld der zugeordnete Sensor, in seiner eigenen Einheit. An Tagen mit behaltenen Werten — auch am Tag von
T1 — wird das Feld nicht verglichen, die übrigen Felder schon; ebenso nicht ein Feld mit offener Übernahme oder in verworfener
Zeit. Der Checker stellt **zwei Fragen**, je Schlüssel nach der Wahl des Schreibers (`energie_profil/mengen_weiche_bereich.py::
weichen_der_tage` — dieselbe Wahl wie `mengen_weiche`):
* Kommt der Schlüssel an dem Tag aus den gespeicherten Stundenwerten der Statistik: **«Stimmen sie noch mit Home Assistant
  überein?»** (`daten_checker/datenquelle/stundenwerte.py`, je Kanal und Abschnitt `kanal/konsistenz.pruefe_abschnitt_lesend`).
  Abweichung ⇒ «gespeicherte Stundenwerte weichen ab … von Home Assistant ab» mit «Aus Home Assistant neu übernehmen» (nur, wo die
  Übernahme die Abweichung beseitigt); führt Home Assistant einen Teil nicht mehr, hat keine Summe oder kennt den Sensor nicht ⇒
  Auskunft ohne Knopf, eedc behält die Stunden.
* Kommt er aus der Tageszeile: **«Ergäbe ein Neu-Aufbau denselben Tageswert?»** — die Drift-Prüfung mit demselben Leser wie der
  Schreiber; beidseitig: ein Tageswert eines Geräts, das am Tag nicht in Betrieb ist, ist ein Befund («Tageswert, obwohl das Gerät
  dort nicht in Betrieb ist», Knopf «Tage neu aufbauen»). «Batterie-Vorzeichen» und «Tageswerte fehlen» prüfen nur solche Tage.
Sammelknöpfe «Tage neu aufbauen» tragen die **Tagesliste** (`daten_checker/datenquelle/neu_aufbau.py::tagesliste`: Tage vor heute,
die jüngsten 31, ohne Tage mit behaltenen Werten); der Lauf fasst genau diese Tage an. «Zählersprung» prüft das Fenster des
Vergleichs (90 Tage).

**Werkbank.** «Werte eines Felds vor einem Zeitpunkt verwerfen» gilt für ein Feld aus Home Assistant nur vor T1
(`services/verwerfen_vor_zeitpunkt.py`, sonst Ablehnung mit dem Lösungsweg in Home Assistant); für MQTT wie bisher. «Werte vor dem
Sensorbeginn verwerfen» an einem Feld mit behaltenen Werten löscht sie wie «Daten vor der Änderung löschen» (Vorschau «Behaltene
Werte löschen»); danach übernimmt eedc ältere Statistik des Sensors, soweit Home Assistant sie führt.

**Monatsabschluss, Vorschlag «gespeichert»** (`api/routes/monatsabschluss/views.py`, Konfidenz 85): nur ohne Vorschlag aus
einem Sensor (HA-Statistik, Zählerstand, MQTT, Connector) die Summe der gespeicherten Werte des Monats für ein Feld, dessen
gespeicherte Werte die Monatssicht zeigt (`_sicht_zeigt`, auch «Keine»); deckt sie den Monat
nicht ganz, heißt er «gespeichert_teil» (Konfidenz 20). Hat der Kanal im Monat eine Stunde mit negativem Zuwachs (Toleranz
1e-6 kWh, `daten_checker/datenquelle/ha_rueckgang.TOLERANZ_KWH`), gibt es den Vorschlag nicht.

Proben: `test_ein_sensor_je_feld_*.py` (Abschnitte 1–4b, je mit Sprengsatz).

### Sensorwechsel: Zuordnung zum Zeitpunkt, Naht und Kanal vor Reihe

> **Stand 4.3.2.** Für Sensoren aus Home Assistant gilt seit 4.3.3 der Abschnitt «Ein Sensor je Feld» oben: der zugeordnete
> Sensor ab dem Beginn seiner Statistik, kein Ansetzen, keine wählbare Stunde («zählt ab»), keine Rand-Werte zwischen zwei
> Sensoren, keine Liste wartender Wechsel. Was hier zu MQTT, «Zähler getauscht», «Daten vor der Änderung löschen» und den
> Benannten Grenzen steht, gilt weiter, soweit der Abschnitt oben es nicht ändert.

Vorhaben «Sensorwechsel mit Grund» (Bauplan Fassung 2, Sitzungen 1–3). Ein Wechsel der **wirksamen** Quelle eines Zählerschlüssels
mit eigenen Werten steht als Zeile in `zuordnung_wechsel` (`erklaert_ts`, `ab_ts` = erste volle Stunde ab der Erklärung,
`vorher`/`nachher`, `grund` ∈ {`fortsetzung`, leer}). Ein Stand mit `zeitpunkt ≥ ab_ts` gehört zur neuen Quelle,
einer davor zur alten.

#### Zuordnung zum Zeitpunkt (B-0)

```
Quelle(Schlüssel, z) = vorher des frühesten nicht aufgehobenen Wechsels mit ab_ts > z,
                       sonst die heutige Zuordnung                       (zuordnung_wechsel/zeitpunkt.py::quelle_am)
Schreiben für z      = gilt um z die heutige Quelle ⇒ wie bisher (auch das Löschen einer Stunden-Zeile ohne HA-Wert, #184);
                       sonst füllt der Schreiber NUR fehlende Zeilen aus der Quelle zum Zeitpunkt — eine vorhandene
                       Stunden- oder Fünf-Minuten-Zeile wird weder überschrieben noch gelöscht (Bauplan §8 Nr. 16);
                       Quelle unbekannt, «keine» oder außerhalb von HA ⇒ nichts geschrieben, nichts gelöscht
Fünf-Minuten-Zeile   = gelöscht nur, wo HAs Kurzzeitstatistik die Stunde führt (Probe je Entität und Stunde, §8 Nr. 20)
LTS-Tag              = je Slot das Delta der Entität, die zum Stand des Slots galt; galt eine Quelle außerhalb von HA ⇒ der
                       Tag liest den Snapshot-Pfad; Tag-Status und Daten-Checker reichen die Wechsel durch (§8 Nr. 22);
                       jede Ersetzung liest HAs eigene Reihe der früheren Entität, nie eine schon ersetzte (Lab-K F4: trug
                       ein anderer Zähler sie heute, las er sonst dessen Geschichte — Drift-Hinweis «27,0 → 9,0»); tragen
                       zwei Zähler heute dieselbe Entität mit verschiedener Geschichte am Tag ⇒ Snapshot-Pfad
Heimlade-Zähler      = je Auto und Slot die Entität zum Stand (lts_aggregator._zusatz_plan); galt in einem Slot eine Quelle
                       außerhalb von HA, wird der Zähler an diesem Tag nicht gelesen (kein Pfadwechsel — der Tag bleibt beim
                       LTS-Pfad); führt HA eine frühere Entität nicht, fällt ihr Slot weg, nie das Delta der heutigen
```

Eingehängt an Writer, 5-Minuten-Writer, «Tag neu aggregieren»/Bereich, Startup-Recovery, Self-Healing (`get_snapshot`),
Live-Rückfall, LTS-Tag (`aggregate_day`, `get_komponenten_tageskwh_lts`) und die Werkbank-Vorschau (Vorschau = Lauf).
Verzeichnet wird nur ein Schlüssel **mit eigenen Werten** (§8 Nr. 17); ein Wechsel ohne Grund (Altbestand, → «Keine», A → «Keine»
→ A) wirkt für die Schreiber wie eine Fortsetzung (§8 Nr. 18) — seit Sitzung 3b fragt die Abfrage (unten) bei jedem anderen
Wechsel nach dem Grund. **Grenzen:** ein schon vorhandener fremder Abschnitt bleibt stehen (B-0 verhindert
neue; die Tagesansicht trägt ihn über «Kanal vor Reihe», wo der Kanal deckt) · vor einem verzeichneten Wechsel stellt «Tag neu
aggregieren» keine vorhandene Zeile mehr richtig (der Weg ist seit Weg B «Daten vor der Änderung löschen» beim Wechsel) · Feld → «Keine», danach «Tag neu
aggregieren» eines Tags davor: die Tageszeile verliert den Schlüssel wie vor dem Vorhaben (nicht gebaut, übergeben).
Proben: `test_sensorwechsel_s1_zeitpunkt.py`, `test_sensorwechsel_s2_b0_rest.py`.

#### Naht einer Fortsetzung (B-3, B-4)

**Regel:** keine Differenz zweier Stände über eine Fortsetzungs-Naht. Naht = `ab_ts` eines nicht aufgehobenen Wechsels mit
`grund = fortsetzung` (`zeitpunkt.fortsetzungs_naehte`); ein Wechsel **ohne** Grund ist keine Naht — die Leser lesen dort wie
vor dem Vorhaben. Layer `core/berechnungen/zaehler_naht.py` (`abschnitte`, `ueber_naht`, `zaehlwerk_menge`, `stand_differenz`):

```
Abschnitte    = die Standfolge [(Rand_von, s0), Stände dazwischen, (Rand_bis, s1)], geteilt an jeder Naht
                (ein Stand bei oder nach ab_ts beginnt den neuen Abschnitt)
Tageswert     = Σ tageswert_aus_reihe je Abschnitt (reader.tageswert_ueber_abschnitte); ein Abschnitt mit Rücksprung
                ⇒ None wie bisher; ein Abschnitt aus einem Stand trägt 0          — Tagesansicht, Bereichs-Leser, delta
Slot          = über eine Naht (vorher < ab_ts ≤ Stand) 0 — mit Ständen zur vollen Stunde trägt der neue Abschnitt im Slot
                nichts; ein Bündel über eine Lücke und die Naht ebenso 0          — snapshot_tagestabelle, Stundenform
Zählwerk      = Tag: Σ max(0, letzter − erster) je Abschnitt; Stunde: Naht-Slot 0 — Starts, Betriebsstunden
Zählerstand   = Differenz Σ (letzter − erster) je Abschnitt; ein Paar über eine Naht ist kein Reihenbruch
                                                                                    — zaehlerstaende.py, Daten-Checker
MQTT (B-4)    = im Kanal «Eigene Summe» schließen die Stände vor erklaert_ts die alte Periode; ab dem ersten Stand danach
                eine neue Periode (Nullpunkt) mit neuer kanal_quelle (gueltig_ab = ihre erste Stunde,
                offset = Kanalwert der alten Periode am Schluss); angewandt, wenn kein Rohstand ab erklaert_ts schon
                verbraucht ist; gesucht wird eine offene Naht nur ab einem Tag vor dem Laufbeginn (NAHT_SUCHE) — schweigt
                der neue Publisher länger, trägt der Kanal den Sprung (dann der Nachtrag) (kanal/naht.py;
                ha_summe_der_periode unverändert)
Nachtrag      = für schon geschriebene Zeilen: Quellzeile gueltig_ab = H,
                offset = offset_alt − (Wert der Naht-Zeile − Wert der vorigen Zeile) — die Naht-Stunde ohne Zuwachs,
                keine Kanalzeile umgeschrieben; spätere Quellzeilen rücken um dieselbe Verschiebung mit (ihr Versatz ist der
                Kanalwert am Schluss der Vorgängerin — sonst käme der Sprung an ihrer Grenze zurück; bestätigt Master 17.11.); beginnt zwischen voriger Zeile und Naht-Zeile schon eine Quelle
                (Naht des Laufs, früherer Nachtrag, Quellwechsel), tut er nichts — zweimal = einmal; verworfen werden
                ab H nur die abgeleiteten Kanäle, die aus dem Feld rechnen (kanal/korrektur.abhaengige_abgeleitete,
                Sitzung 4 — §10 Nr. 34) (kanal/naht.py::nachtrag_fortsetzung; Oberfläche: «Zähler getauscht»)
Nachbau       = der Stände-Nachbau vor der ersten Kanalzeile (nachfuellen._rohstaende, Familie Mitschrift, HA-Stände
                wörtlich) beginnt an einer verzeichneten Fortsetzung einen neuen Lauf (_laeufe) — eine eigene Quelle,
                die am Kanalwert des vorigen ansetzt
Naht-Stunde   = die Stunde, die der Nachtrag (Einstieg «Zähler getauscht») ohne Zuwachs lässt
                (zaehler_getauscht.naht_stunde, Sitzung 4-K): im Stundenlauf der Mitschrift die Stunde, in der erklaert_ts
                liegt (ein Rohstand gehört zur Stunde, in der er eintraf); im Nachbau-Abschnitt aus HA-Ständen
                (Kennung sensor_snapshots:…) die Stunde vor ab_ts (die Zeile Z − 1 h trägt den Stand zur vollen Stunde Z,
                ein Stand ab ab_ts gehört zur neuen Quelle — wie _laeufe). Beide stimmen überein außer bei einem Wechsel
                genau zur vollen Stunde. Benannte Grenze: ein Nachbau-Abschnitt aus MQTT-Ständen trägt dieselbe Kennung
                wie der Stundenlauf und ist von ihm nicht zu unterscheiden — dort gilt die Stunde des Zeitpunkts
Rücksprung    = ein Paar über eine Fortsetzungs-Naht ist kein Rücksprung (reader.finde_zaehler_ruecksprunge,
                Befund zaehler_ruecksprung, Sitzung 4)
```

**Benannte Grenze:** die Menge zwischen dem letzten Stand vor und dem ersten Stand ab `ab_ts` zählt nicht (stündliche Stände bis
1 h, Tagesstände bis 1 Tag je Seite; MQTT: Stände der Naht-Stunde vor dem ersten neuen Stand gehen in den Versatz) — für eine
Naht **ohne** Rand-Stände; mit Rand-Ständen gilt der nächste Abschnitt. Welcher Leser die Naht beachtet, wer «Kanal zuerst»
liest und wer bewusst nicht, steht im Wächter «Reihen-Leser» (`tests/test_reihen_leser_waechter.py`, Einstufung je Lesestelle).
Proben: `test_sensorwechsel_s2_naht.py`.

#### Wechsel «bleiben» zwischen zwei Sensoren: Rand-Werte (U2 a1, Rechenweg F1, F5–F7)

> **Stand 4.3.2 — für Sensoren aus Home Assistant abgelöst** durch den Abschnitt «Ein Sensor je Feld» (kein Ansetzen, keine wählbare Stunde, keine wartenden Wechsel; die Funktionen `ansatz.setze_an`/`offene_ansetzen`, `bleiben.SATZ_WARTET` und die Route `…/wartende-wechsel` gibt es nicht mehr).

**Regel (Entscheid Gernot 19.11.2026, Bauplan Nr. 129, 138, 139):** die Menge eines Zählerfelds über ein Fenster ist die Summe
der Zuwächse jeder Quelle in ihrer Geltungszeit — wie Home Assistant mit zwei Sensoren. Der alte Sensor zählt bis zu seinem
letzten Wert, der neue ab seinem ersten; zwischen zwei Sensoren wird nie eine Differenz gebildet, und keine Stunde fällt weg.

```
Wechsel-Zeile   = zuordnung_wechsel mit grund = fortsetzung (intern; für Anwender «bleiben»), dazu
                  ansatz ∈ { leer · offen · offen_schnitt · beide · schnitt },  stand_alt_ende,  stand_neu_null
                  leer               ⇒ die Zeile liest wörtlich wie vor U2 (Naht ohne Rand-Stände, oben)
                  offen/offen_schnitt ⇒ noch nicht angesetzt: liest wie eine Naht ohne Rand-Stände
                  beide              ⇒ ohne Überlappung: die Stunde vor ab_ts zählt den alten UND den neuen Sensor;
                                       stand_neu_null = 0 (HAs Regel: die erste Zeile einer neuen Statistik ab 0 — nur
                                       hier am Wechsel, Bauplan Nr. 139)
                  schnitt            ⇒ mit Überlappung: Schnitt an G; beide Rand-Stände aus der Zeile vor G
G («zählt ab»)  = ab_ts − 1 h = kanal_quelle.gueltig_ab der neuen Quelle (keine eigene Spalte)
Versatz         = stand_alt_ende − stand_neu_null                   (core/berechnungen/zaehler_naht.rand_versatz)
Reihe (F5)      = eine Naht mit Rand-Ständen teilt nicht: jeder Stand ab ab_ts steigt um den Versatz (mehrere Nähte: die
                  Summe ihrer Versätze) — zaehler_naht.Naht, abschnitte, gehoben; die Slot-Leser (Tagestabelle aus der
                  Reihe, Stundenform, Zählwerk-Stunde) heben beim Laden und teilen nur an den übrigen Nähten; Zählwerke
                  und Stand-Felder (Gas, Wasser, Öl: Rand-Stände auf state) ebenso
Nachbau (L15)   = der Stände-Nachbau aus HA-Ständen und der Nachtrag (kanal/naht.nachtrag_fortsetzung) setzen an einer
                  Naht mit Rand-Ständen denselben Versatz: Versatz der Quelle davor = Versatz der Quelle danach − Versatz
                  der Naht (zaehler_naht.offset_vor_naht) — die erste Stunde danach trägt den Zuwachs beider Sensoren
Tag aus HA (F6) = am Naht-Slot (Stand um ab_ts) gilt der Slot der neuen Entität, bei beide zuzüglich des Slots der alten
                  (zaehler_naht.slot_beider); die neue Entität einer beide-Zeile zählt ihre erste Zeile ab 0, wenn HA
                  vor dem Fenster keine Zeile führt (get_hourly_slots_for_day(anker_null=…); lts_aggregator._naht_plan)
Monat aus HA(F7)= je Geltungsabschnitt die Zeilenregel des Monatslesers (get_sensor_fensterwert, R4 und Anker wie
                  get_sensor_monatswert): alte Quelle ihre Zeilen vor G, bei beide einschließlich G; neue Quelle ab G,
                  Anker die Zeile vor G, bei beide 0; Summe unter der heutigen Entität (auch wenn der Leser sie für den
                  Monat nicht nennt); start_wert/end_wert sind dann ein durchlaufender Stand, keine Zählerstände eines
                  Sensors (zaehler_naht.monat_aus_abschnitten; zuordnung_wechsel/monat.py) — vor dem Kanal-Ersatz der fünf
                  Kalendermonats-Wege (bilanz_leser.monatswerte_mit_kanaelen) und am laufenden Monat
```

#### Ansetzen eines Wechsels «bleiben» (U2 a2, Rechenweg F2, F3; Bauplan Nr. 143, 144)

> **Stand 4.3.2 — für Sensoren aus Home Assistant abgelöst** durch den Abschnitt «Ein Sensor je Feld» (kein Ansetzen, keine wählbare Stunde, keine wartenden Wechsel; die Funktionen `ansatz.setze_an`/`offene_ansetzen`, `bleiben.SATZ_WARTET` und die Route `…/wartende-wechsel` gibt es nicht mehr).

```
Wer             = ein Dienst: services/zuordnung_wechsel/ansatz.py (lage lesend = Vorschau, setze_an idempotent)
Wann            = Feld-Route / Preset (abfrage.vollziehe) legen eine Zeile zwischen zwei
                  HA-Entitäten mit ansatz = offen an; nach dem Commit setzt der Dienst an, wenn HA den neuen Sensor schon
                  führt, sonst der nächste Stundenlauf (scheduler.sensor_snapshot_job → offene_ansetzen). Solange offen:
                  der Stundenlauf spiegelt den Schlüssel nicht (kanal/schreiber._spiegel), die Leser lesen eine Naht ohne
                  Rand-Stände. Offen bleibt die Zeile auch, solange HA nicht erreichbar ist oder ein Lauf des Schlüssels das
                  Füllen schuldet. Trägt der Kanal vor G keinen Spiegel der alten oder der neuen Entität, verliert die Zeile
                  ``offen`` und rechnet wie bisher — Naht ohne Rand-Stände (a-K; sonst bliebe sie für immer offen und der
                  Stundenlauf spiegelte den Schlüssel nie wieder)
T1              = die erste Stundenzeile des neuen Sensors (ha_statistik_rand.erste_zeile; WebSocket gestuft month → day →
                  hour, nie «alles bis t»; get_stundenzeile_bis: 24-h-Fenster, sonst dieselbe Stufung)
Überlappung     = heutiger letzter Stand des alten ≠ sein Stand in der Zeile ≤ T1 (zaehler_naht.ueberlappt); «heute» endet
                  am nächsten verzeichneten Wechsel des Schlüssels (a-K N2). Stand-Felder (Gas, Wasser, Öl, am Schlüssel
                  erkannt — a-K N1) vergleichen ``state``
Art und G       = ohne Überlappung: beide, G = T1;  mit Überlappung: schnitt, G = Stunde des verzeichneten Wechsels
                  (ab_ts − 1 h), frühestens T1 + 1 h;  danach ab_ts = G + 1 h
«zählt ab»      = (U2 Lauf b, F9/F10) nur mit Überlappung wählbar: T1 + 1 h ≤ G ≤ Stunde des Wechsels und — Lab-K F5 — G nie
                  vor dem vorigen verzeichneten Wechsel des Felds (dessen ab_ts;
                  ansatz._vorige_grenze): sonst überschriebe das Ansetzen die Zeit der Quelle davor; die Vorgabe G liegt
                  nie davor (U3-K, LK-B3), und lässt der vorige Wechsel nur eine Stunde zu, bietet der Dialog kein Feld an
                  (zuordnung_wechsel/bleiben.setze_zaehlt_ab; sonst 422); die Zeile trägt dann ansatz = offen_schnitt und
                  ab_ts = G + 1 h; bis zum Ansetzen gilt als altes ab_ts die erste volle Stunde des Wechsels
                  (ansatz._ab_alt — die Stände des alten dazwischen verwirft Schritt «Reihe»)
Rand alt        = in der Höhe der gespeicherten Reihe: der gespeicherte Stand des alten am Rand (beide: um G + 1 h,
                  schnitt: um G), sonst HAs Wert aus der letzten Stundenzeile des alten (auch einer gelöschten Entität;
                  das in HA fehlende angebrochene 5-Minuten-Stück wird nicht ergänzt), wenn der letzte gespeicherte Stand
                  des alten HAs Summe dort ist; sonst der letzte gespeicherte. Führt HA den alten nicht mehr: der letzte
                  gespeicherte Stand aus HAs Statistik (nie ein Live- oder Zustands-Wert)
Rand neu        = beide: 0 (Stand-Feld: state − sum der ersten Zeile);  schnitt: HAs Stand des neuen um G
Kanal           = Zeilen des Schlüssels ab G bis zur Grenze gelöscht (Grenze = die nächste Quelle, die nicht die neue
                  Entität ist — auch eine spätere Rückkehr zur alten —, oder eine ab dem nächsten verzeichneten Wechsel;
                  a-K N2), Quellzeile des neuen bei G mit
                  Versatz = Kanalwert der letzten Zeile vor G + Zuwachs des alten in HA bis zur Rand-Zeile − Rand neu
                  (zaehler_naht.kanal_ende_alt, kanal_versatz_neu); fehlende Zeilen des alten bis G − 1 h vorher aus HA
                  ergänzt; gefüllt mit neu_spiegeln ab G; die Quellen ab der Grenze rücken um die Änderung des
                  Kanalwerts an ihr mit (zaehler_naht.verschiebung) — gefüllt bis zur Stunde, bis zu der die Lage liest
                  (der letzten vollen vor jetzt, kanal/korrektur.fuell_ende; Lab-K F1) — gesetzt aus den Versätzen vor dem Ansetzen, also
                  wiederholbar; Grenze, Kanalwert davor und Versätze stehen im Auftrag des Laufs, der Nachlauf holt das
                  Mitrücken nach, wenn das Füllen nach dem Commit scheitert oder der Prozess neu startet (a-K N3)
Zurück          = ein Wechsel zurück zur Quelle vor dem vorigen Wechsel, bevor die Quelle dazwischen einen eigenen Stand
                  geschrieben hat (etwa A → B 10:20, B → A 10:40): beide Zeilen heben sich auf (aufgehoben_durch
                  gegenseitig) — keine Naht in der Reihe, der Kanal setzt die alte Quelle fort (a-K N4)
Reihe           = die Stände zwischen altem und neuem ab_ts verworfen (auch Unterstunden-Stände), im Hintergrund neu gelesen
                  (korrektur.fuelle_staende: ab ab_ts aus dem neuen; davor nur fehlende Stände des alten, und nur auf
                  passender Höhe)
Tage            = die abgeschlossenen Tage ab dem Tag von G, deren Tageszeile einen Schlüssel des Felds trägt, im
                  Hintergrund neu gebildet (korrektur_lauf, ohne Sperre); abhängige abgeleitete Kanäle ab G neu geschrieben,
                  bis jetzt und auch ohne verworfene Zeile (Lab-K F1: der Stundenlauf hat den offenen Schlüssel ausgelassen)
Sätze           = «zählt beide» nur, wenn HA für den alten in der Stunde G eine Zeile führt; endete er vorher, «zählt nur …»
                  (Lab-K W3, bleiben.SATZ_BEIDE_NUR_NEU)
Monate (Liste)  = «Alle Monatswerte» und Import-Vorschau listen auch Monate, in denen nur der alte Sensor Werte hat
                  (zuordnung_wechsel/monat.alle_monatswerte; Messfrage M8a)
```

**Gemessen (Saat `s4c1`, Lab-Zeilen, Umstellung über die Feld-Route 07:40 / 08:20 / 10:30 / zwei Tage später):** in jeder
Sicht Stunde 1,3, Tag 15,3, Folgetag 12,0, Monat wie HA (Kanal, Stundenwerte, Tageswerte, Tagestabelle aus HA-Slots und aus
der Reihe 1,3 / 15,8 im Rückwärts-Raster, Monats-Fakten, laufender Monat, «Aus HA laden», Monatsabschluss-Vorschlag); ein zweiter
Aufruf ändert nichts, der Konsistenzlauf korrigiert 0 Zeilen. Produktiv-Kopie (Wechsel der Wallbox 18.10. mit Überlappung,
damals als Fortsetzung verzeichnet): `schnitt` an 10:00 mit 1 646,014 / 3 760,728 (Hebung −2 114,714), Kanal Zeile für Zeile
unverändert (Versatz −208,214, Oktober 242,871), Reihe über den Oktober 242,871 (vorher 2 357,585), kein Stand dazu.

**Benannte Grenzen:** (1) Ein paralleler neuer Sensor, in seiner ersten Stunde zugeordnet, ist von einem Gerätetausch nicht zu
unterscheiden. (2) Mit Überlappung stundengenau (G ist eine volle Stunde). (3) Passt die Höhe der gespeicherten Reihe nicht zu
HA, ist der Rand der letzte gespeicherte Stand — die Reihe zählt die Stunde vor dem Rand dann nur mit dem neuen (der Kanal mit
beiden). (4) Zeitumstellung (Bestand des Schreibers der Reihe, nicht U2): in der doppelten Herbststunde liest
`get_value_at(03:00)` die erste der beiden 02:00-Zeilen — beginnt die Statistik des neuen in der zweiten, schreibt eedc um
03:00 keinen Stand; in der Stunde nach der fehlenden Frühjahrsstunde steht der Stand 03:00 eine Stunde zu spät. Seit der
Korrekturrunde a-K liest das Ansetzen den Rand-Stand epoch-genau aus der Zeile (`ansatz._ha_stand`): bei einer Umstellung am
Tag des Tauschs treffen Tag und Monat in jeder Sicht das Soll (Herbst 14,3, Tausch 01:00–02:00 vor der fehlenden Frühjahrsstunde
12,3, auch Auckland); es bleibt die Verschiebung der Stunde in der Reihe (Herbst Naht-Slot 0,9 statt 1,3, Frühjahr 0,7 statt 1,3 —
der Rest steht im Slot daneben). Wird erst nach dem Tag umgestellt, liest der Schreiber die Stände der Zeit neu — mit Tausch in der
ersten doppelten Herbststunde zeigt die Reihe dann am Tag 13,7 statt 14,3 (gemessen, wie vor a-K; der Schreiber bleibt
unberührt, Option A).
Kanal, Tagesabschluss aus HA-Slots und Monat treffen dort das Soll. (5) Andere Kombinationen als Home Assistant → Home Assistant lesen bei «bleiben» wie bisher (U3). (6) Trägt die erste Zeile des neuen Sensors
eine große Summe (eine importierte Statistik, ein Neubeginn in der ersten Stunde), zählt eedc sie wie Home Assistant; der Befund
«Zählerstand springt» (unten) nennt sie, wenn eedc diese erste Zeile ab dem Anfangsstand 0 zählt (`kanal/bilanz_leser.ha_statistik_beginn`)
und ihr Wert über der Grenze (b) liegt (Fall «Beginn nicht bei 0», `zaehlerstand_sprung.beginn_ueber_grenze`, Fund-Päckchen B
22.11.2026; bis dahin verglich er nur Stunden desselben Sensors).

**Jede Darstellung nimmt die Rand-Werte aus derselben Quelle wie ihre übrigen Werte:** die Reihe ihre gespeicherten Rand-Stände
(`stand_alt_ende`/`stand_neu_null` in der Höhe der Reihe), der Kanal den Versatz seiner Quellzeile, die Leser direkt an Home
Assistant (Tag aus HA, Monat aus HA) die Zeilen von Home Assistant. Gemessen (Messfrage M3, Produktiv-Kopie 15.11., Wechsel der
Wallbox 18.10. mit Überlappung): Kanal-Versatz aus HAs Zeilen −208,214 = heute; die gespeicherte Reihe des alten Sensors liegt
1 906,5 unter HAs heutiger Summe — mit ihren eigenen Rand-Ständen (Hebung −2 114,714) ergibt sie den Oktober des Kanals 242,871,
mit HAs Rand-Ständen wäre es 2 149,371.

Gemessen an der Saat (Lab-Zeilen 19.11.: alter Zähler bis 07:12 +0,6 in der Stunde 07, neuer ab 07:27 0,7 in derselben Stunde):
Naht-Slot 1,3 in Reihe, Tagesabschluss aus HA-Slots und Kanal; Tag im Rückwärts-Raster 15,8; Monat aus HA mit und ohne
Kanal-Deckung wie HA. Proben:
`test_sensorwechsel_u2a1_proben.py` (die Leser mit von Hand gesetzten Zeilen), `test_sensorwechsel_u2a2_proben.py` (das Ansetzen
über Route und Stundenlauf, Zeit-Proben, Nachtrag, Abgleiche).

#### Fragen und Live (U2 Lauf b, Rechenweg F8–F10)

> **Stand 4.3.2 — für Sensoren aus Home Assistant abgelöst** durch den Abschnitt «Ein Sensor je Feld» (kein Ansetzen, keine wählbare Stunde, keine wartenden Wechsel; die Funktionen `ansatz.setze_an`/`offene_ansetzen`, `bleiben.SATZ_WARTET` und die Route `…/wartende-wechsel` gibt es nicht mehr).

```
Frage           = eine: «Bisherige Werte bleiben» (grund = fortsetzung) oder «Daten vor der Änderung löschen» (loeschen)
Prüf-Antwort    = …/quelle/pruefen, Preset-Prüfung: bleiben = zuordnung_wechsel/bleiben.angaben —
                  dieselbe ansatz.lage an einer gedachten Zeile (Vorschau = Lauf): seit = T1, ueberlappung, zaehlt_ab = G,
                  bei Überlappung Vorgabe (Stunde des Wechsels) und Bereich [T1 + 1 h, Stunde des Wechsels], stunden = Zahl
                  der Stundenzeilen ab G bis zur laufenden Stunde (Zähler), tage = die neu zu bildenden Tage, monate = deren
                  Monate mit gespeichertem Monatsabschluss; nur HA → HA, sonst null
Wartegrund      = ansatz.WARTET_* als Satz (bleiben.SATZ_WARTET) in der Antwort der Schreib-Routen («wartet») und an der Fläche
                  (GET …/wartende-wechsel, dieselbe lage wie der Stundenlauf)
Lauf            = der Nachlauf des Ansetzens trägt im Zustand art = ansetzen (korrektur_lauf.ART_ANSETZEN); die Fläche nennt
                  ihn «Werte nach dem Sensorwechsel …»
Live            = live_history_service._energy_delta_via_statistics je Abschnitt des Tagesfensters mit demselben Helfer
                  wie der Monat (zuordnung_wechsel/monat.abschnitte_des_fensters): je Abschnitt Stand am Ende − Stand am
                  Anfang derselben Entität aus HAs Statistik (Anfang 0, wo der neue Sensor an G beginnt; Ende des letzten
                  Abschnitts wie bisher short_term, sonst stündlich), je Abschnitt nicht unter 0, summiert
                  (zaehler_naht.tagesmenge_aus_abschnitten); ohne angesetzten Wechsel im Fenster wie bisher
```

**Gemessen (Proben `test_sensorwechsel_u2b_proben.py`, Lab-Zeilen, Umstellung 10:30):** Live «gestern» am Folgetag = Tausch-Tag
**15,3** (ohne Abschnitte 8,0 — die Zahl am HEAD), «heute» am Tausch-Tag um 12:00 = HAs Summe beider bis dahin, am Folgetag
nur der neue. Prüf-Antwort ohne Überlappung: seit 07:00, zählt ab 07:00, 3 Stunden, kein Feld; die Route setzt an derselben
Stunde an. Mit Überlappung und «zählt ab» 07:00: `schnitt` an 07:00, jede Sicht = HAs Zeilen «alt bis 07:00, neu ab 07:00».

#### Kanal vor Reihe (B-5)

```
Feld-Auskunft = je Zählerschlüssel (Gerätefeld oder Innengerät-Kopie) und Fenster der Zeitraum seines eigenen
                Mengen-Kanals (Art sum), wenn Zeitraum.voll (lesen.zeitraum_stapel / zeitraeume_stapel) — kanal/feld_leser.py
voll          = eine AUFLÖSUNGSREGEL, keine Deckung: über keinen Rand reicht eine Spanne, die größer ist als das Fenster.
                Ein Kanal mit einem Stand je Tag ist im Fenster [Vortag 23:00, 23:00) «voll» (Spanne 24 h), gedeckt aber
                nur bis 00:00
Fenster       = dasselbe, in dem die Reihe an diesem Tag gelesen würde (tagesfenster_fuer mit denselben Argumenten:
                Bestandstag je Typ, Wallbox/E-Auto/Speicher rückwärts [Vortag 23:00, 23:00); Kanal-Tag Kalendertag)
Tageswert     = je (Gerät, Feld, Kopie) Kanal-Δ, sonst Randstand-Differenz der Reihe (mit Naht); Gerät = Gerätefeld ODER
                Σ Kopien; Ausgabe-Schlüssel = Σ Geräte; wallbox_deckt aus der Entscheidung des Tages
Marke         = folgt der Quelle des Werts (Bauplan §9 Nr. 24): aus dem Kanal seine gedeckt_von/gedeckt_bis nach der Regel
                der Reihe (ein Stand vor dem Fenster deckt den Tagesbeginn; gedeckt_bis vor dem Fensterende ⇒ «gemessen bis»)
                — aggregator._kanal_rand_menge; die weiteste Einschränkung über alle gelesenen Felder wie bisher
Bereichs-Leser = ohne Marke (Speicher-Netzladung der Monats-Fakten, kanal_feldwerte_je_fenster): der Kanal gilt nur bei
                echter Deckung des Fensters (gedeckt_von ≤ von und gedeckt_bis ≥ bis), sonst die Reihe — weil keine Marke
                möglich ist, die einen nur bis 00:00 gedeckten Wert benennen könnte (Entscheid H-K4 (a))
```

Leser: *Cockpit → Tag*, Wärme-Verlauf Stunden und Wärme-Verteilung Tag (`get_tagesdetail_kwh`), die Speicher-Netzladung der
Monats-Fakten (`netzladung_tage.py`, `kanal_zuerst=True`, nur bei echter Deckung). Die
Gruppen-Regel der Quellenwahl für Bilanz und Summen bleibt. Ein Kanal, der das Fenster nicht voll trägt (Beginn im Fenster,
Ende vor dem Fenster-Ende, Spanne über dem Fenster), lässt die Reihe gelten. Gemessen (Produktiv-Sicherung 15.11.): an den
15 Tagen der Wallbox «Ladung PV» mit Naht oder fremdem Abschnitt (1.7.–10.8.2026) zeigt die Tagesansicht jetzt den HA-Spiegel;
an den übrigen Bestandstagen mit vollem Kanal ersetzt der Spiegel die auf 3 Nachkommastellen gespeicherten Stände der Reihe
(höchstens 0,0008 kWh je Tag, 71 Tage); `kanal.db`: an den 183 Fenster-Tagen (ein Stand je Tag, 14.09.2025–23.06.2026,
Messblatt S0 M-E) ist der Kanal «voll», trägt das Rückwärtsfenster aber nur bis 00:00 — Wert gleich wie aus der Reihe, Marke
«gemessen bis 00:00 Uhr» wie bisher; der Bereichs-Leser nimmt an diesen Tagen die Reihe (ohne Rand-Rückfall: kein Wert), wie
vor dem Vorhaben. Proben: `test_sensorwechsel_s2_kanal_vor_reihe.py`.

#### Abfrage beim Wechsel (B-2, Sitzung 3b)

```
gefragt       = der Schlüssel hat eigene Werte (Zählerstände der Reihe oder Kanalzeilen)
                UND die neue wirksame Quelle kann Werte liefern (alles außer «Keine»)
                UND sie ist nicht die letzte Quelle mit Werten (die heutige; ist sie «Keine», die letzte verzeichnete
                mit Werten — A → «Keine» → B fragt, A → «Keine» → A nicht; unbekannt ⇒ gefragt)
                                                               (zuordnung_wechsel/abfrage.py::pruefe, eine Funktion für alle Wege)
wirksame Quelle = der Resolver des Schreibers samt Gateway-Zeile (Topic, Pfad, Faktor, Offset — quelle.wirksame_quellen)
→ «Keine»     = ohne Frage verzeichnet (Grund leer)
ohne Werte    = weder gefragt noch verzeichnet (§8 Nr. 17)
```

**Wege:** Feld-Route und Preset lehnen eine gefragte Änderung ohne Grund mit 422 ab; die Prüf-Routen (`…/quelle/pruefen`,
`…/presets/apply/pruefen`) machen dieselbe Änderung in der Sitzung, fragen dieselbe Funktion und rollen zurück — der Client
fragt vor dem Senden. **Zwei Antworten** (Weg B, Entscheid Gernot 21.11.2026): `fortsetzung` («Bisherige Werte bleiben») ⇒
Wechsel-Zeile mit Grund (die Naht oben); `loeschen` («Daten vor der Änderung löschen») ⇒ der Abschnitt «Daten vor der Änderung
löschen» unten; jeder andere Grund ⇒ 400. Energie-Vorschläge und Gateway-`PUT` ändern ein gefragtes Feld nicht (überspringen, nennen);
Gateway-Zeile anlegen/löschen lehnt ab (422). Das Festschreiben beim Lesen (`/felder`, W7), die Stilllegung und Innengeräte (W9)
sind kein Wechsel. **«Zähler getauscht (gleiche Quelle)»** (`zuordnung_wechsel/zaehler_getauscht.py`) — der Weg folgt der
**Quelle des Kanals zur Stunde des Tauschs** (größtes `gueltig_ab ≤ Stunde`, §11 Nr. 44): ein (nicht verworfener)
Spiegel-Abschnitt ⇒ nichts verzeichnet, der Weg ist «Summe anpassen» in Home Assistant (der Spiegel trägt HAs Summe wörtlich, die
Feld-Auskunft liest ihn — eine Naht nur in der Reihe machte beide uneins, §9 Nr. 26; auch ein **früherer** Spiegel-Abschnitt
eines heute anders zugeordneten Felds, denn der Konsistenzlauf gleicht jeden nicht verworfenen Spiegel-Abschnitt gegen HA ab);
Mitschrift (MQTT «Eigene Summe»), die Zeit vor der ersten Quelle des Kanals und ein Feld ohne Kanal, das der Stundenlauf nicht
aus Home Assistant spiegeln wird (ohne HA-Zuordnung oder ohne Kanal-Art im Katalog) ⇒
Wechsel-Zeile `fortsetzung` mit `vorher = nachher`, `erklaert_ts` = Zeitpunkt des Tauschs, `ab_ts` = volle Stunde danach; ist die
Stunde des Tauschs in der Mitschrift schon geschrieben, der Nachtrag oben an der ersten geschriebenen Stunde ab ihr (die Vorschau
nennt ihren bisherigen Zuwachs aus `lesen.stunden`, §11 Nr. 49); eine verworfene Quelle zur Stunde ⇒ nichts einzutragen (Satz);
vor dem ersten eigenen Wert (`erster ≥ ab_ts`, Reihe oder Kanal) ⇒ nichts einzutragen, die Antwort nennt den ersten Wert (§11
Nr. 45); kann der Kanal den Nachtrag dennoch nicht tragen ⇒ 422 mit Satz, nichts bleibt stehen. **Angaben des Dialogs:** die
Stände sind Zählerstände (Spalte `state` der Kanalzeile bzw. der HA-Stundenzeile, §11 Nr. 47 — nicht HAs Statistik-Summe), ohne
`state` entfällt die Angabe; dazu was «löschen» tut (`loeschen`: Sätze und die Monate mit gespeichertem Monatswert). Proben:
`test_sensorwechsel_s3b_abfrage.py`, `test_sensorwechsel_s3bk_proben.py`, `test_sensorwechsel_wegb_loeschen_proben.py`.

#### Daten vor der Änderung löschen (Weg B, Bauplan Nr. 176–180)

```
löschen(Feld, T = Zeitpunkt der Änderung)              (services/feld_loeschen.py::loesche_vor, in der Sitzung der Route)
  Kanal          = Zeilen mit start_ts < T weg; die Quellen davor ⇒ EIN Platzhalter (verworfen_ts = T, ohne Entity,
                   gueltig_ab = Beginn der ersten), Nachfüll-Marke weg
  Stände         = sensor_snapshots und MQTT-Rohstände des Schlüssels < T weg
  Wechsel-Zeilen = alle des Schlüssels weg (es wird nichts verzeichnet)
  Bestand        = Feld-Schlüssel in Stunden- und Tageszeilen bis zum Bestandstag von T, in ALLEN Monaten (leere_bestand)
  abgeleitet     = abhängige abgeleitete Kanäle (PV-Anteil Heimladung, Strom je Betriebsart, Kosten) ab der ersten gelöschten Zeile
  bleibt         = jedes andere Feld (an den neu gebildeten Tagen ändert der Neu-Aufbau, was auch «Tag neu aggregieren» dort
                   ändert); gespeicherte Monatswerte (Monatsabschluss/Handeingabe)
Lauf (Art loeschen, korrektur_lauf) = mit HA: Nachfüllen der Geschichte des neuen Sensors (das Nachfüllen übergeht nur den
                   Platzhalter, nachfuellen._erste_ohne_platzhalter; HA nicht erreichbar ⇒ der Lauf bleibt offen, der
                   Stundenlauf holt es nach) → abgeleitete Kanäle neu → Tage neu bilden (Tageszeile trug das Feld, Tag von T)
```

Danach verhält sich das Feld, als wäre der neue Sensor von Anfang an zugeordnet: was Home Assistant für ihn führt, zählt eedc
wie Home Assistant (Regel «Anfangsstand 0», Abschnitt 1); davor zeigt das Feld «—»; die übrigen Felder behalten an jedem Tag ihre
Kanal-Deckung (der Platzhalter macht das Feld dort bewusst leer, `bilanz_adapter.BewusstLeer`) — auch am Tag der Änderung
(gemessen 24.11.2026 mit der Saat `sensorwechsel-saat/mess-loeschen`, Änderung 18.11. 10:20 an einem PV-Feld, neuer Sensor mit
HA-Statistik ab 08:00 bzw. mit sechs Wochen Geschichte: 18.11. bleibt Kanal-Tag, Kontroll-PV 48,0 und Wallbox 31,68 kWh wie
vorher). Die neu gebildeten Tage (`korrektur_lauf._ein_tag`, derselbe Neu-Aufbau wie «Tag neu aggregieren») ändern an den übrigen
Feldern, was «Tag neu aggregieren» dort ändert; der Dialog sagt es (`feld_loeschen.SATZ_NUR_DIESES`). Reicht die Geschichte des neuen
Sensors weiter zurück als die gelöschten Daten, rückt der Platzhalter vor seine erste Zeile. MQTT: der Kanal beginnt mit dem
ersten gespeicherten Stand der neuen Quelle (wie jede neue MQTT-Zuordnung). Nicht rücknehmbar. Der Dialog nennt die Monate mit
gespeichertem Monatswert vom ersten eigenen Wert bis zur Änderung (benannte Grenze: eedc sieht den Monat, nicht ob er dieses Feld
trägt) und den Weg zur Handkorrektur; Auskunft danach: `daten_vor_aenderung_geloescht`. Die Werkbank «Werte vor dem Sensorbeginn
verwerfen» markiert reale Quellen (kein Platzhalter) — für sie holt kein Lauf etwas vor `t` zurück; sie hebt die verzeichneten
Wechsel des Schlüssels mit `ab_ts ≤ t + 1 h` auf (`feld_loeschen.loesche_wechsel(…, bis=t + 1 h)`; ein Wechsel «bleiben» gilt ab
der vollen Stunde nach seiner Kanal-Quelle), einen «Zähler getauscht» (dieselbe Quelle vorher und nachher) nur mit `ab_ts ≤ t`
(`gleiche_quelle_bis=t`) — an einem MQTT-Feld ist die Vorgabe-Zeit die Stunde des jüngsten Tauschs, dessen `ab_ts` = `t + 1 h`; er
bleibt verzeichnet, sein Sprung zählt nicht (Korrekturrunde WEGB-K). Danach liest B-0 wie ohne Zeile; ein späterer Wechsel bleibt.

**Werkbank «Werte eines Felds vor einem Zeitpunkt verwerfen»** (Fund-Päckchen H, 23.11.2026; `services/verwerfen_vor_zeitpunkt.py`).
Für **ein** zugeordnetes Feld mit Zähler- oder Stand-Kanal und einen frei gewählten Zeitpunkt `t` (volle Stunde, Wanduhr, nicht in
der Zukunft) gilt: das Feld verhält sich, als wäre seine Quelle erst ab `t` zugeordnet.

```
Quelle teilen    = kanal/verwerfen.teile_quelle: die bei t geltende kanal_quelle bekommt eine zweite Zeile derselben Entity
                   (gleicher offset) ab t; jede Quelle vor t trägt verworfen_ts (keine Schema-Änderung)
weg (vor t)      = feld_loeschen.loesche_vor(teilen=True, auch_abschluss=True) — dieselben Teile wie die Lösch-Antwort:
                   Kanalzeilen · Zählerstände und MQTT-Rohstände des Schlüssels · der Feld-Schlüssel in Stunden- und
                   Tageszeilen bis zum Bestandstag von t in ALLEN Monaten · abgeleitete Kanäle des Felds · Wechsel bis t + 1 h
bleibt           = Wetter, Preise, Prognosen · gespeicherte Monatswerte (die Vorschau nennt die Monate) · die Nachfüll-Marke
                   des Kanals · die Werte jedes anderen Felds außer am Tag von t (s. u.) und außer dem, was der Neu-Aufbau
                   der übrigen Tage ändert (wie «Tag neu aggregieren»)
Lauf             = korrektur_lauf, Art loeschen, OHNE Nachfüllen aus HA: abgeleitete Kanäle neu → betroffene Tage neu
                   (Wetter und Preise wie vorher, korrektur_lauf._ein_tag)
```

**Eine Bedeutung der Marke:** eine Quelle mit `verworfen_ts` holt kein Lauf zurück — gleich, ob danach dieselbe oder eine andere
Entity gilt (`kanal/verwerfen.untergrenze_nach_verworfen`). Das Nachfüllen füllt nichts unter der ersten unmarkierten realen Quelle
nach einer markierten (`nachfuellen._untergrenze`, Grund `vorgeschichte_verworfen`) — **auch bei derselben Entity und bei
A → B → A**; bis Fund-Päckchen H holte es nach einer Rückkehr zum alten Sensor dessen Vorgeschichte zurück. Ausgenommen ist der
Platzhalter von «Daten vor der Änderung löschen» (Quelle ohne Entity): dort holt das Nachfüllen die Geschichte des neuen Sensors.
Der Konsistenzlauf übergeht markierte Abschnitte, die Zeit ab `t` bleibt im Abgleich; «Aus Home Assistant neu übernehmen»,
Neu-Aggregieren, Nachtlauf und Stundenlauf holen die Zeit vor `t` nicht zurück. Das gilt für jede Sicht (Kanal, Stunden- und
Tageszeilen). Die gespeicherten Zählerstände (`sensor_snapshots`) sind davon ausgenommen: «Tag neu aggregieren» mit frischem
Ziehen schreibt für einen Tag vor `t` wieder Stände des zugeordneten Sensors (`snapshot/writer` liest die Zuordnung, nicht die
Marke der Kanal-Quelle) — gemessen 0 → 50 Stände an zwei Tagen, keine Zahl einer Sicht ändert sich.

**Tag von `t` (benannte Grenze, Entscheid Gernot 24.11.2026 «Weg 1»: das Verhalten bleibt, die Vorschau sagt es für jede
Quelle):** der Kalendertag von `t` verliert mit der Zeile vor `t` seine Kanal-Deckung — bei jeder Quelle (HA, MQTT), jedem Feld
und auch bei `t` = 00:00 (dann fehlt der Anker, die Zeile 23:00 des Vortags) — und wird für **alle** Felder aus dem Bestand neu
gebildet (Statistik von Home Assistant bzw. gespeicherte Zählerstände; `korrektur_lauf._ein_tag`). Werte anderer Felder können
sich an diesem Tag ändern. Gemessen: Produktiv-Kopie, `basis:einspeisung`, `t` = 10.05.2025 00:00 und 06:00 gleich — 10.05.
Netzbezug 0,139 → 0,138, Speicher-Ladung 9,651 → 9,183 kWh, Wallbox 0,0 → «—»; der Vortag 09.05. bleibt (Netzbezug 0,13,
Wallbox 0,0). Lab-Anlage 9 (MQTT), `inv:69`, `t` = 22.11.2026 12:00: `inv:68` 7,8 → 7,2 kWh, Erzeugung 12,48 → 11,16 kWh — dazu
die **Tagesnaht**: der neu gebildete Bestandstag 22.11. hat das Fenster [Vortag 23:00, 23:00), der Kanal-Tag 23.11. beginnt um
00:00; die Stunde 23–24 Uhr des 22.11. (0,96 kWh) steht danach in keinem der beiden Tage. Lab-Anlage 6 (HA), Gaszähler
`inv:53:zaehlerstand` (ohne Tageswert), `t` = 10.10.2026 12:00: Erzeugung des Tages 316,8 → 737,28 kWh. Ein Feld aus Home
Assistant mit Tageswert (`ziele.tz_keys`) zeigt am Tag von `t` den ganzen Tag, wie Home Assistant ihn führt (bei `t` ≠ 00:00
auch die Stunden vor `t`); bei MQTT und bei Stand-Feldern ohne Tageswert zählt das Feld ab `t`. Bei `t` = 23:00 ist der
Bestandstag von `t` der Folgetag; den Kalendertag bildet der Lauf dann nur, wenn seine Tageszeile das Feld trägt — sonst entfällt
der Satz (`LageZ.tag_neu`). Die Vorschau: `SATZ_TAG` (jede Quelle), `SATZ_TAG_VON_T` (Zusatz HA mit Tageswert, `t` ≠ 00:00).
**Die übrigen neu gebildeten Tage** (vor `t`, deren Tageszeile das Feld trug) behalten ihre Kanal-Deckung; ihr Neu-Aufbau ändert
an den anderen Feldern, was «Tag neu aggregieren» dort ändert — gemessen an der Produktiv-Kopie (192 Tage): 01.11.2024 Wallbox
0,0 → «—» (Tag ohne E-Mob-Kanal-Deckung), Speicher-Wirkungsgrad an 8 Tagen 02.–09.11.2024 (etwa 03.11. 42,0 → 87,6 %),
Performance Ratio an 28 Tagen um 0,001 … 0,005; «Tag neu aggregieren» allein am 01.11. und 03.11.2024 ändert dasselbe
(`golden-master/funde-h-2026-11-23/teil3/`). `SATZ_BLEIBT` sagt es. **Nicht freigegeben** (die Vorschau lehnt mit
`SATZ_NICHT_FREI` ab und nennt die Tage): ein Feld aus Home Assistant, dessen Wert der Neuaufbau eines Tages vor `t` wieder aus
der HA-Statistik in Stunden- und Tageszeilen schriebe (`_ha_bestandstage` über `mengen_weiche` — Tage ohne Kanal-Deckung der
Gruppe; der Strom von Wärmepumpe und Sonstiges, deren Tages-Schlüssel nur am Tageswert des Kanals leer werden). Leistungssensoren (W) bietet
die Auswahl nicht an. **Gemessen** (Produktiv-Kopie, `inv:1:km_gefahren`, `t` = 10.05.2025 06:00, über die Route): Tabelle Mai
2 807 → 902 km (= Monatswert aus HA), Tag 10.05. 1 924 → 19 km, Befund `ha_zaehlerstand_springt` 1 → 0, Tage davor «—» vorher wie
nachher; Nachfüllen mit und ohne Marke, Konsistenzlauf, «Aus Home Assistant neu übernehmen» und «Tag neu aggregieren» ändern
danach nichts; alle extern geholten Werte gleich (`golden-master/funde-h-2026-11-23/`). Proben `test_funde_h.py`,
`test_werkbank_verwerfen_kommt_nicht_zurueck.py`.

#### Beginn einer Statistik und «löschen»: so rechnet eedc, so rechnet Home Assistant

Entscheid Gernot 21.11.2026 (Bauplan Nr. 179): der Tag, an dem Home Assistant einen Sensor zu führen beginnt, zeigt, was Home
Assistant liefert; ist er nicht vollständig, sagt es der Daten-Checker (nach «löschen»), und die Dokumentation nennt die Regel.
Geschätzt, verteilt oder überbrückt wird nichts. Eine Regel für jede Zuordnung, keine Sonderregel des Sensorwechsels.

| Lage | Home Assistant | eedc | Stelle |
| --- | --- | --- | --- |
| erste Zeile einer Statistik (HA führt keine Zeile davor) | Anfangsstand 0: die erste Stunde zählt ihren `sum` | ebenso — Regel «Anfangsstand 0» (Abschnitt 1) | Kanal `kanal/lesen._ha_beginn_sql`: die erste Zeile des Kanals gehört zur **ersten Quelle des Kanals** (ein Platzhalter von «löschen» zählt nicht), einer Spiegel-Quelle, deren Beginn die Nachfüll-Marke bestätigt — ohne Grund für diese Entity, oder nach einem Wechsel «bleiben» als `ergebnis.beginn` weitergetragen (`nachfuellen._bestaetigter_beginn`); im Zweifel gilt die Regel nicht (die erste Stunde fehlt wie in v4.3.1), nie zählt ein Zählerstand als Menge. «Aus HA laden» und Monatsabschluss-Vorschlag `ha_statistics_service.get_sensor_fensterwert`; LTS-Tag `get_hourly_slots_for_day` (nur am echten Beginn, nicht hinter einer Polster-Zeile vor dem Fenster); über WebSocket fragen beide erst gestuft nach einer älteren Zeile, wenn die Fenster-Leiter nichts findet (`_ws_letzte_summe`) |
| der Tag, an dem die Statistik beginnt | zählt ab der ersten Stunde | ebenso; der Tag bleibt Kanal-Tag der Anlage (die übrigen Felder unverändert, auch während des Tages), auch nachdem das Feld mit «Bisherige Werte bleiben» die Quelle gewechselt hat; «Tage ohne Kanal-Deckung» nennt ihn nicht. Ausnahme abgeleiteter Kanal (Wallbox, Grenze 4) | Auskunft nur nach «löschen»: `daten_vor_aenderung_geloescht` («Der … ist für dieses Feld deshalb nicht vollständig: eedc zählt ihn, wie Home Assistant, erst ab … Uhr.») |
| der Monat dieses Tags | Summe ab der ersten Stunde | ebenso in Monatssicht, «Aus HA laden» und Vorschlag | — |
| vor der ersten Zeile | kein Wert | «—»; ein Feld, dessen Quellen dort alle verworfen sind (Platzhalter von «löschen», Marke der Werkbank), nimmt der Anlage die Kanal-Deckung nicht (`kanal/bilanz_leser.GRUND_BEWUSST_LEER`, `bilanz_adapter.BewusstLeer`) | — |
| erste Zeile einer späteren Quelle derselben Entity (A → B → A mit «bleiben», danach Werkbank «Werte vor dem Sensorbeginn verwerfen») | die Statistik von A beginnt früher; die Stunde zählt gegen die Zeile davor | kein Beginn: die erste Stunde nach dem Verwerfen zeigt «—», Tag und Monat ohne sie (wie v4.3.1); nie der laufende `sum` von A als Menge | `test_sensorwechsel_wegb_k_proben.py` (R1, Lagen-Tabelle) |
| Home Assistant führt später Zeilen vor der ersten Zeile (importierte Historie) | die Statistik beginnt früher; die Stunde des alten Beginns zählt ihren Zuwachs | ebenso nach dem nächtlichen Abgleich bzw. «Aus Home Assistant neu übernehmen» (Nachholen, N-865, Entscheid Gernot 10.12.2026); bis dahin zählt die alte erste Zeile ihr ganzes `sum`. Gespeicherte Monate bleiben (`monatswert_ueberholt`, Anlass «Nachholen»); nach «bleiben» kein Nachholen | `kanal/konsistenz.fruehere_zeilen_nachholen`; `test_kanal_konsistenz.py::test_n865_fruehere_ha_zeilen_holt_der_abgleich_nach` |
| Lücke mitten in der Statistik | die Zeile nach der Lücke trägt die Menge der Lücke | Zählerlücke wie HA — gegen die Zeile vor der Lücke, kein Anfangsstand 0 | `test_kanal_lesen.py::test_anfangsstand_null_nur_am_beginn_der_statistik_luecke_mitten_drin_bleibt_zaehlerluecke` |
| erste Zeile mit großem `sum` (importierte Statistik) | zählt ganz | zählt ganz (Tag, Monat, «Aus HA laden» = HA); über der Grenze (b) nennt `ha_zaehlerstand_springt` die erste Stunde an jedem Feld (Fund-Päckchen B; gemessen PV 1 000,4, Wallbox 5 000,7, Wärmepumpe 3 000,5); an einem PV-Feld nennt zusätzlich `drift_tag` den Tag (sein Tagesweg verwirft die Stunde als unplausibel); seit 4.3.3 auch an einer Wallbox (bis 4.3.2 ohne die erste Stunde, Grenze 4) | Bericht B1, Lage (a): 1 006,4 bzw. 1 007,6 ×3 = HA; Wallbox: Nachmessung N10 (erster Tag 5 000,0 wie HA) |
| der erste Wert eines neuen Zählers springt | zählt ganz | zählt ganz; nach «Summe anpassen» in HA nennt `drift_komponente` den Tag, «Aus Home Assistant neu übernehmen» übernimmt ihn; «Tag neu aggregieren» nicht | `test_n791_reparatur_zaehler_ohne_leistungskurve.py` (123 923,3 → 13,7) |
| «Daten vor der Änderung löschen» | unverändert (eedc schreibt nicht nach Home Assistant) | das Feld wie «erst jetzt zugeordnet» (Abschnitt oben); Geschichte des neuen Sensors, soweit HA sie führt | `services/feld_loeschen.py` |
| «Bisherige Werte bleiben» zwischen zwei Sensoren | zwei Statistiken | je Geltungsabschnitt die Zeilen des jeweiligen Sensors (Rand-Werte oben); die Stunde des ersten Werts des neuen zählt beide | `zuordnung_wechsel/ansatz.py`, `monat.py` |
| MQTT | — (eedc führt die Werte selbst) | Eigene Summe nach HAs Reset-Regel (`core/berechnungen/ha_summe.py`); eine neue Quelle beginnt mit ihrem ersten gespeicherten Stand | `kanal/schreiber._eigene_summe_zeilen` |

**Gemessen** (Stufe A2 und B1, `golden-master/sensorwechsel-saat/wegb/b1/`, acht Lagen, Folgetag und mittags): Tag der ersten
HA-Zeile 6,4 = HA (laufende Stunde 5,6), Monat in drei Sichten 7,6 = HA, andere Felder Zahl für Zahl wie ohne Wechsel, Kanal-Deckung
45 von 45, gespeicherter Oktober unverändert; nur dieses Feld zugeordnet: Grund `bewusst_leer`, kein Befund. Reichweite der Regel am
Bestand: **die Golden-Master-Kopien belegen sie nicht** — die drei Demo-Datenbanken tragen keine Kanäle und keine Nachfüll-Marken
(ihre 0 Unterschiede sagen nur, dass die übrigen Sichten gleich bleiben). Beleg sind die Saat (`mqtt_zu_ha_*` Vormonat Netzbezug
47,5 → 48,0, die erste HA-Stunde wie HA) und die Produktiv-Kopie (9 Mengen-Kanäle, die Regel gilt an 8 — der neunte, die Wallbox
mit dem Wechsel vom 18.10. aus der Zeit vor der Frage, trägt eine überschriebene Marke ohne `beginn` und rechnet wie v4.3.1;
Zahlen gleich, «2 Tage ohne Kanal-Deckung» → «1 Tag», 31.10.2024 = Beginn einer Statistik). Korrekturrunde WEGB-K: Saat 27 und
Produktiv-Kopie zwischen `5ee9400fe` und der Runde Wert für Wert gleich. Proben: `test_sensorwechsel_wegb_loeschen_proben.py`,
`test_sensorwechsel_wegb_k_proben.py` (Lagen-Tabelle der Abgrenzung, R1, R2), `test_kanal_lesen.py`, `test_zaehlerluecken_slots.py`,
`test_zaehlerluecken_n563_monatswert.py`; Handbuch Einstellungen §7.7c («Was passiert, wenn …»).

#### Benannte Grenzen des Sensorwechsels (Endstand Weg B)

Je Grenze die Stelle, an der sie am Stand nach Sitzung B3b geprüft ist (Code, Test oder Messung). Die Grenzen der Befunde «Zählerstand
springt» (a)–(d) und der MQTT-Regeln (a)–(l) stehen bei ihren Abschnitten oben; hier die übrigen und die, die der Anwender trifft.

1. **Drift am ersten Tag einer Statistik (PV):** `drift_tag` (Tageszeilen der letzten 90 Tage bis gestern) liest den
   Vergleichswert aus Home Assistant im Fenster `[Vortag 23:00, 23:00)`, eedc zählt am Kanal-Tag den Kalendertag. Am ersten Tag
   einer Statistik fehlt dem Vergleichswert deshalb die Stunde ab 23 Uhr: trägt sie mindestens 2 kWh und 5 %, nennt `drift_tag`
   den Tag, obwohl eedc und Home Assistant gleich sind; «Aus Home Assistant neu übernehmen» ändert nichts, der Lösungsweg sagt
   es. Das trifft nur eine PV, die zwischen 23 und 24 Uhr erzeugt. Ein Tag, an dem eine Statistik vor mehr als 90 Tagen begann,
   erscheint nicht. Die Geräte vergleicht `drift_komponente` seit Fund-Päckchen E (N-815, Entscheid Gernot 22.11.2026) an einem
   Kanal-Tag ihrer Gruppe gegen HAs Kalendertag (Abschnitt «Drift-Prüfung Datenquellen», `test_funde_e.py`) — für Wallbox,
   E-Auto, Wärmepumpe, Sonstiges, Einspeisung und Netzbezug gilt diese Grenze nicht (vor E gemessen
   `golden-master/funde-b-2026-11-22/test_mess_m2.py`: Wärmepumpe 67,5 → 60,0, Tag = HA = 67,5). Führt Home Assistant die Zeile
   23:00 eines Geräts nicht, obwohl seine Statistik davor läuft, wird das Gerät an diesem Tag und am Vortag nicht verglichen
   (kein Ersatzwert).
2. **Importierte Statistik mit großem erstem `sum`:** zählt wie in Home Assistant ganz. Seit Fund-Päckchen B (22.11.2026) nennt
   «Zählerstand springt» die erste Stunde an jedem Feld, wenn ihr Wert über der Grenze (b) liegt (`test_funde_b.py`). An einem
   PV-Feld nennt zusätzlich `drift_tag` den Tag (der Vergleichswert lässt die Stunde über der Plausibilitätsgrenze aus,
   Tagesansicht und Home Assistant zählen sie — Bericht B1, Lage (a)). Nach «Summe anpassen» in Home Assistant und «Aus Home
   Assistant neu übernehmen» folgen an jedem Feld Tag, Monat und «Aus HA laden» (an einer Wallbox der erste Tag ohne die erste
   Stunde, Grenze 4). Seit Fund-Päckchen C (N-814) zieht der Knopf die abgeleiteten Kanäle sofort nach
   (`kanal/konsistenz.abgeleitete_nachziehen`, gerufen von `repair._kanal_abgleich_lauf` für «Aus Home Assistant neu
   übernehmen» und «HA-Spiegel jetzt abgleichen»): der Abgleich verwirft sie ab der ersten korrigierten Stunde
   (`verwerfe_ab`), und bis zum nächsten Stundenlauf deckten die Kanäle die E-Mobilität dort nicht — Wallbox und E-Auto
   zeigten an den Tagen danach «—» (gemessen am HEAD `9e0b2bd71`: Monat 36,96 statt 72,6), auch nach einer Korrektur an PV
   oder Netz. Der Nachtjob (02:45) zieht nicht nach; dort folgt der Stundenlauf um 03:05 (`test_funde_c.py`).
3. **Erster Wert eines neuen Zählers springt (N-791):** nur «Aus Home Assistant neu übernehmen» behebt die Drift nach der
   Berichtigung in HA, «Tag neu aggregieren» nicht (Probe N-791).
4. **Abgeleiteter Kanal** (PV-Anteil der Heimladung): bis 4.3.2 begann er ohne Anfangsstand 0, und der erste Tag einer Wallbox
   zeigte Home Assistant minus die erste Stunde (Naht S4-R-3c). **Seit 4.3.3 aufgehoben** (Nachtrag N10, A1): er beginnt mit
   dem Ladezähler wie dessen HA-Statistik — der erste Tag und der Monat zeigen Home Assistant (gemessen 1,32 bzw. 5 000,0 am
   ersten Tag, wie HA).
5. **Auskunft zum unvollständigen ersten Tag nur nach «löschen»:** eine erste Zuordnung ohne «löschen» zählt den Tag ebenso ab
   der ersten Stunde, ohne Daten-Checker-Satz (`datenquelle/geloescht.py` liest nur den Platzhalter).
6. **Gespeicherte Monate:** der Dialog nennt Monate mit gespeichertem Monatswert vom ersten eigenen Wert bis zur Änderung — eedc
   sieht den Monat, nicht ob er dieses Feld trägt (`feld_loeschen.gespeicherte_monate`). Gespeicherte Monatswerte bleiben bei
   beiden Antworten; der Statistik-Import überschreibt einen Wert aus dem Monatsabschluss nicht (Herkunft `manual:form` gewinnt,
   gemessen Bauplan Nr. 178).
7. **MQTT nach «löschen»:** der Kanal beginnt mit dem ersten gespeicherten Stand der neuen Quelle — die Minuten bis zur nächsten
   vollen Stunde zählen nicht, wie bei jeder neuen MQTT-Zuordnung (Bericht B1, Lage (c): Wechsel 10:20, Tag 10,8 = 12 Stunden ab 11:00).
8. **Tage neu gebildet** werden nach «löschen» nur die Tage, deren Tageszeile das Feld trug, und der Tag der Änderung
   (`feld_loeschen._tage_mit_feld`).
9. **WS-Anker (behoben in der Korrekturrunde WEGB-K):** Monats- und Tagesleser über WebSocket suchen den Anker 1 · 8 · 32 · 128 ·
   1 024 Tage zurück; findet die Leiter nichts, fragen sie gestuft month → day → hour (`ha_statistik_rand.letzte_zeile_bis`), bevor
   die erste Zeile als Beginn gilt — eine Statistik, die länger ruhte, zählt ihren Stand nicht als Menge (Lücke 1 100 Tage: Monat
   43,5, Tag 13,0 wie SQL und Home Assistant). Kosten: nur, wenn die Leiter leer bleibt (Beginn einer Statistik), eine bis wenige
   Anfragen mehr je Sensor; an Monaten und Tagen mit Geschichte keine.
10. **Ein Wechsel aus der Zeit vor dieser Fassung** (ohne Zeile in `zuordnung_wechsel`, wie jede Datenbank aus v4.3.1) bleibt
    unverzeichnet: eedc rechnet über ihn wie bisher, kein Befund (Bericht B2, Produktiv-Kopie). Zeilen unveröffentlichter
    Zwischenstände mit `grund = korrektur` oder `herkunft = nachtrag`/`altbestand` lesen wie ein Wechsel ohne Grund (Bericht B3a, DB (b)).
11. **(Stand 4.3.2; seit 4.3.3 übernimmt eedc den Sensor ab T1 mit einem Lauf im Hintergrund, Abschnitt «Ein Sensor je Feld».)**
    **«bleiben» wirkt erst, wenn HA den neuen Sensor mit Stundenwerten führt:** bis zum Ansetzen (nach dem Commit oder mit dem
    nächsten Stundenlauf, :05) liest die Zeile wie eine Naht ohne Rand-Stände, der Stundenlauf spiegelt den Schlüssel nicht, und
    die Werte des Felds ab dem Wechsel können unvollständig sein (`bleiben.SATZ_WARTET`, Wartegrund an der Fläche).
12. **Werkbank nach «bleiben»:** «Werte vor dem Sensorbeginn verwerfen» hebt die Wechsel des Schlüssels mit `ab_ts ≤ t + 1 h`
    auf, einen «Zähler getauscht» nur mit `ab_ts ≤ t` — ein Tausch in der ersten Stunde ab `t` (an einem MQTT-Feld die
    Vorgabe-Zeit) bleibt verzeichnet, die Tagesansicht nach der Neubildung des Tags zeigt 11,958 statt 2 012,0 (Korrekturrunde
    WEGB-K); sie holt keine Geschichte nach (`verwerfen_vor_quellbeginn.fuehre_aus`; Probe
    `test_sensorwechsel_wegb_werkbank_nach_bleiben.py`, drei Fälle).
13. **Je Stunde und Feld ein Eintrag:** ein zweiter «Zähler getauscht» und «Zähler getauscht» nach «bleiben» in derselben Stunde
    sagen «Dieser Tausch ist schon eingetragen.» (`zaehler_getauscht._schon` vergleicht `ab_ts`; MQTT-Grenze (j) oben).
14. **«bleiben» sofort, wenn der neue Zähler schon vor dem verzeichneten Wechsel auf demselben MQTT-Schlüssel sendet** (K4-B3) —
    über die Oberfläche entsteht die Lage nicht: das Gateway abonniert nur zugeordnete Topics, Stände eines noch nicht zugeordneten
    Topics gibt es nicht (`mqtt_gateway_service`); erreichbar nur, wenn ein zweites Gerät schon auf dem zugeordneten Topic sendet
    und in derselben Stunde die Quelle des Felds wechselt. Gemessen an einer von Hand geschriebenen Welt:
    der Stundenlauf nimmt die Spanne nur, wenn sie genau am Zeitpunkt endet — +2 000 ⇒ Tag 2 014,35, kein Befund; ab 0 ⇒ Kanal
    14,3, Reihe «—» (am Stand nach B3b nachgemessen, `nm-u3k4/test_nm_k4_r2.py::test_8_…[sofort]`; MQTT-Grenze (k) oben).
15. **MQTT-Sprung an einem PV- oder Einspeise-Feld** (Lab F7) — seit der Korrekturrunde WEGB-K (K7, Entscheid Gernot 22.11.2026)
    ohne Plausibilitätsdeckel in der Eigenen Summe: der Sprung zählt an einem Kanal-Tag als Menge der Stunde (gemessen +2 000 bei
    0,6 kWh/h: Tag 2 014,4 in Kanal, Reihe und Tagesansicht, Monat 2 071,4), «Zählerstand springt (MQTT)» nennt die Stunde mit dem
    Knopf «Zähler getauscht»; nach dem Eintrag 14,35 bzw. 71,35, der Befund ist weg — wie am Netzbezug; kein Spike-Befund an
    dieser Stunde. Benannt bleibt: (a) an einem **Bestandstag** (Tag ohne Kanal-Deckung) deckelt der Tagespfad
    (`snapshot/tages_tabelle.py`) weiter — die Tagesansicht zeigt 13,2 (die Stunde des Sprungs zählt 0, auch ihre Menge; Reihe
    2 014,4), der Befund nennt die Stunde, nach dem Eintrag 13,75; (b) **schon geschriebene gedeckelte Kanal-Zeilen** (Summe
    steht, Stand steigt) bleiben, wie sie sind, ihre Stunde zählt 0 und kein Befund nennt sie (gemessen 0 solche Stunden in den
    Golden-Master-Kopien und der Produktiv-Kopie).
16. **Live** rechnet bei MQTT aus den Rohständen und zeigt einen Sprung am Tag des Tauschs unter «heute» und am Tag danach unter
    «gestern» weiter (MQTT-Grenze G6 oben); der Dialog «Zähler getauscht» nennt das nur, wenn er einen Sprung sieht (B3b, W13).
17. **Fester Tageswert am Tag des Tauschs:** ein Eintrag «Zähler getauscht» vor dem laufenden Tag bildet keinen Tag neu; liest die
    Sicht den Tag aus den Kanälen, zählt der Unterschied danach nicht (MQTT-Netzbezug, Kanal-Tag: 2 024,0 → 23,0), ein
    Bestandstag behält seinen gespeicherten Tageswert; der Dialog nennt Tag und Wert (`zaehler_getauscht.SATZ_TAG_FEST`).

### Tageszusammenfassung (TagesZusammenfassung)

> **Kanal-Tag (S5b, E-S5-3):** `ueberschuss_kwh`/`defizit_kwh` und die `komponenten_kwh`-Schlüssel der Gruppen mit Wahl
> `kanal` bleiben leer (Lesestellen `kanal_stunden.ueberschuss_defizit_der_tage` und `komponenten_der_tage`); Peaks,
> Vollzyklen, Wetter und Börse wie unten. **Performance Ratio, `einspeisung_neg_preis_kwh` und
> `emob_ladung_*_abgeleitet_kwh` bleiben in der Zeile**, an einem Kanal-Tag aus den Kanal-Stunden gerechnet — dieselben
> Formeln (`berechne_performance_ratio`, `stunde_aus_bilanzwerten`/`leite_pv_anteil_ab`); die §51-Menge paart die
> Kanal-Stunde `h` (Beginn-Raster) direkt mit dem Börsenpreis `h`, ohne die Vortag-23-Verschiebung des Backward-Slots; die
> Heimladung nur, wenn auch die E-Mob-Gruppe Wahl `kanal` hat. Die Kennzahl ist ein Stand zum Schreibzeitpunkt (eine
> spätere Korrektur im Spiegel heilt die nächste Neu-Aggregation). Herkunft `TZ_QUELLE_KANAL` (`auto:kanal_tag`).

```
Überschuss_kWh         = Σ(Überschuss_kWh)            alle 24 Stunden
Defizit_kWh            = Σ(Defizit_kWh)
Peak_PV_kW             ┐ Tagesspitzen nach «Peaks» oben: HA-LTS-Stundenmaximum, wo HA es liefert,
Peak_Netzbezug_kW      │ sonst das Maximum aus den Leistungswerten des Tagesverlaufs (W-Samples)
Peak_Einspeisung_kW    ┘ (_get_tagespeaks_aus_ha_lts; nie das Maximum der stündlichen kWh)
Temperatur_Min/Max     = min/max(Temperatur_C)        aus Open-Meteo
Strahlung_Summe_Wh_m2  = Σ(Globalstrahlung_W/m²)     × 1h
GTI_Summe_Wh_m2        = Σ(global_tilted_irradiance) × 1h        # ab v3.20.0
```

> **Wetter und Börsenpreis beim Neu-Aggregieren (Fund-Päckchen G, 23.11.2026; `energie_profil/abruf_bestand.py`).** Beide
> kommen aus einem **Abruf** (Open-Meteo, aWATTar/EPEX), nicht aus einer Quelle mit Historie in Home Assistant; ein
> gescheiterter oder leerer Abruf ist keine Aussage der Quelle. **Je Stunde und Feld gilt:** liefert der Abruf einen Wert, gewinnt er
> (das Archiv-Upgrade des Wetters bleibt); liefert er nichts, bleibt der gespeicherte. Die gespeicherten Stundenwerte
> (Temperatur, Globalstrahlung, Bewölkung, Niederschlag, Wettercode, Börsenpreis) gehen VOR dem Löschen der Tageszeilen als
> Eingang in den Lauf — §51-Menge und Performance Ratio entstehen aus denselben Zahlen (auch an einem Kanal-Tag). GTI je
> Stunde speichert eedc nicht: trägt keine Stunde des Abrufs GTI, gilt die gespeicherte Tagessumme. Lieferte ein Abruf des
> Tages **gar nichts**, stehen seine Tageswerte (Temperatur min/max und Strahlungssumme bzw. Börse Ø/min und negative
> Preisstunden) wie gespeichert in der neuen Zeile. Gilt für jeden Weg, der den Tag neu schreibt (alle über `aggregate_day`);
> Felder aus Zählern und HA-Statistik folgen weiter der Quelle. Wächter: Klasse (d) in `test_konformitaet_tep_felder.py`.
>
> **Stunde ohne Menge (Fund-Päckchen H, Teil 2; `AbrufLauf.stunden_ohne_menge`, `abruf_bestand.schreibe_stunde_ohne_menge`).**
> `aggregate_day` schreibt nur Stunden mit Leistungspunkt oder Zählerwert. Trug die gespeicherte Zeile einer Stunde Abruf-Werte
> (Wetter, Börsenpreis) und findet der Neuaufbau für sie keine Menge, bleibt die Zeile stehen — gebaut von derselben Stelle wie
> jede Stundenzeile (`baue_stundenzeile`, ohne Zählerwerte): die Abruf-Spalten (je Feld der neue Abruf, sonst der gespeicherte
> Wert) und die Felder der N-595-Rettung (Betriebsart, Ladestand, Endkundenpreis — die Quelle gewinnt, wo sie liefert, sonst
> der gespeicherte Wert mit seiner alten Herkunft; dieselbe Bedingung wie an jeder geschriebenen Stunde). **Alle Mengen sind
> leer** (Zähler-kWh, Leistungsverlauf, Spannen, Starts und Betriebsstunden der Zähler — kein 0, kein alter Zählerwert). Es
> entsteht nie eine Zeile, die vorher nicht da war. Die Tageszeile rechnet ohne sie (`stunden_verfuegbar`, Wetter-Tageswerte,
> Vollzyklen, PR, §51-Menge wie ohne die Zeile); die Vorschau von «Tag neu aggregieren» zählt sie als gespeicherte Stunde.
> Leser, die die Existenz einer Stundenzeile zählen (*Energieprofil → Monat* «Stunden ohne PV/Verbrauch» und Heatmap, die
> Vorschau, Ist-Profil der Prognose, Kalibrierung der Speicher-Dimensionierung), zählen danach dieselben Zeilen wie vor dem
> Neuaufbau. Regel Gernot 23.11.2026: Werte aus Quellen ohne Historie werden nicht gelöscht. Stunden, die ein Neuaufbau bis
> 4.3.1 schon entfernt hat, kommen nicht zurück. Gemessen (Produktiv-Kopie, «Tag neu aggregieren» ohne Netz): 31.10.2025
> 24 → 11 Zeilen mit Wetter und Börse bis 4.3.1, jetzt 24 → 24; ebenso 05.11.2025 (24 → 6) und 29.03.2026 (24 → 23); der
> Ladestand der Stunde 05.11.2025 18:00 (81,4 %) bleibt.

**Batterie-Vollzyklen (v3.22.0 verschärft):**

```
Δ_SoC_Summe   = Σ |SoC[h] - SoC[h-1]|     für h = 1..23,
                AUSSCHLIESSLICH aus Investitionen mit typ == "speicher"
Vollzyklen    = Δ_SoC_Summe / 200          # 0→100→0 = 200 % = 1 Vollzyklus
```

> **E-Auto-SoC-Trennung (v3.22.0):** Beide Selektions-Pfade (`_get_soc_history`, Bulk-Fetch in `backfill_from_statistics`) lesen den Ladestand nur von Investitionen mit `inv.typ == "speicher"` — der SoC eines E-Autos zählt nie in die `batterie_vollzyklen`.

**Performance Ratio (v3.20.0 auf GTI):**

```
Theoretisch_kWh   = GTI_Wh_m2 × kWp / 1000     # ab v3.20.0
Performance_Ratio = PV_Ertrag_kWh / Theoretisch_kWh
```

Bei Multi-String-Anlagen werden GTI-Werte pro Orientierungsgruppe parallel abgerufen und kWp-gewichtet kombiniert (analog Live-Wetter-Pfad). Ohne gemappte PV-Module bleibt PR bewusst `None` statt einen verzerrten GHI-Wert zu melden.

> ⭐ **Der Nenner steht in der Zeile** (v4.0.39): `TagesZusammenfassung.gti_summe_wh_m2`, und *Cockpit → Tag* nennt ihn beim
> Namen („bei X kWh/m² auf der Modulfläche"). Neben der Formel „Ertrag ÷ (Einstrahlung × kWp)" steht nie die horizontale
> `Strahlung_Summe_Wh_m2` — mit ihr ginge die Rechnung nicht auf.
>
> ⚠ **Rückwärts bleibt sie leer.** Für Tage vor der Spalte steht dort `NULL` — „nicht erhoben",
> nicht 0. Die Anzeige lässt die Bezugsgröße dann weg; die horizontale Summe ersatzweise
> einzusetzen wäre derselbe Fehler mit neuem Etikett. Wer sie für ältere Tage haben will, löst in
> der Reparatur-Werkbank (*Einstellungen → Daten*) „Mehrere Tage neu aggregieren" für den
> Zeitraum aus.

> ⭐ **Der Nenner ist an den jüngsten Tagen vorläufig und wird nachgezogen** (v4.0.39). Die Einstrahlung der letzten fünf
> Tage kommt vom **Forecast**-Endpunkt: das Reanalyse-Archiv (ERA5) hinkt der Echtzeit zwei bis fünf Tage nach. Der
> Forecast-Wert ist im Mittel gut, an **bewölkten** Tagen aber deutlich zu klein — der Nenner wird zu klein, die PR zu groß
> (bis zum Schein einer PV-Doppelerfassung). eedc aggregiert deshalb nachts den einen Tag neu, der die Archiv-Grenze gerade
> passiert hat, und ersetzt den vorläufigen Wert durch den endgültigen. **Für die letzten fünf Tage bleibt er vorläufig.**
>
> **Bestand vor diesem Nachzug:** eedc schreibt für Tage, die ihren vorläufigen Wert dauerhaft trugen, einmalig **nur die
> Wetterzeile** neu (Temperatur, Einstrahlung, Bewölkung, Niederschlag, Wettercode und daraus die Performance Ratio) — je
> Anlage genau einmal, bis zwei Jahre zurück; die gemessene Energie bleibt unangetastet. Denselben Weg nimmt ein Tag, den
> der nächtliche Nachzug wegen geschrumpfter HA-Historie nicht neu bauen kann (die Reparatur-Werkbank baut einen Tag ganz
> aus der HA-Historie und reicht nur so weit zurück wie sie).
>
> **Die Einstrahlung je Tag mit den Dachflächen dieses Tages (N-730).** Auch der Wetter-Nachzug gewichtet die Einstrahlung
> auf die Modulfläche nur mit den Modulen und Balkonkraftwerken, die **an dem Tag** in Betrieb waren — wie die
> Tagesaggregation (`aktiv_am_tag`) und wie der kWp-Nenner. Ein Archiv-Abruf je Modulmenge, nicht je Tag.

**§51 EEG (Negativpreis-Analyse):**

```
boersenpreis_avg              = Ø(boersenpreis_cent[h])
boersenpreis_min              = min(boersenpreis_cent[h])
neg_stunden                   = Anzahl h mit boersenpreis_cent[h] < 0
einspeisung_neg_preis_kwh     = Σ(Einspeisung_kWh[h]) für h mit boersenpreis_cent[h] < 0
```

Datengrundlage für die §51-Sektion in [Cockpit → Monat](HANDBUCH_BEDIENUNG.md#23-monat) (die Monats-Darstellungen des alten Energieprofils sind dorthin gehoben — siehe [Handbuch Energieprofil](HANDBUCH_ENERGIEPROFIL.md#2-wo-du-das-energieprofil-in-der-app-findest)).

**WP-Kompressor-Starts (v3.24.0, #136):**

```
TagesEnergieProfil.wp_starts_anzahl[h]   = snap_starts[h] - letzter Stand davor im Fenster   (Summe aller WP-Investitionen je
                                            Stunde; ohne Stand bei h leer, nach einer Lücke das Bündel in der Stunde danach)
TagesEnergieProfil.wp_betriebsstunden[h] = dasselbe für den Betriebsstunden-Zähler (Stunden, ungerundet)
TagesZusammenfassung.komponenten_starts  = {"wp_starts_anzahl":   {"<inv_id>": <int>, ...},
                                            "wp_betriebsstunden": {"<inv_id>": <h>, ...}}
                                            # Tages-Differenz je WP (Boundary-Diff, get_daily_counter_deltas_by_inv)
                                            # über den Kalendertag [00:00, 24:00)
Invariante                          = Σ_h wp_starts_anzahl[h] gegen die Menge im Fenster der Stunden [Vortag 23:00, 23:00)
                                      (CounterStunden.fenster; pruefe_counter_konsistent, Warnung im Protokoll)

Kennwert wp_starts (Tag)            = Σ komponenten_starts.wp_starts_anzahl   der am Tag aktiven WPs, Werte ≥ 0
Kennwert wp_betriebszeit_min (Tag)  = Σ komponenten_starts.wp_betriebsstunden der am Tag aktiven WPs × 60, ganze Minuten
                                      (tage_werte_zusatz.py::wp_zaehler_tagessumme, _wp_zaehler; beide None ohne Schlüssel)
Sensor wp_kompressor_starts (je WP) = Σ der Tageswerte ≥ 0 dieser WP über alle Tage in Monaten, in denen sie aktiv ist
Sensor wp_betriebsstunden (je WP)   = dasselbe für die Betriebsstunden; ohne einen Wert kein Sensor (#238,
                                      ha_export/investition_sensoren.py::_wp_zaehler)
```

**Eine 0 des Zählers ist 0 (Harte Regel «Zähler und HA-Parität» Nr. 2 c, seit 18.12.2026; vorher nur Werte > 0).** Trägt
der Tag den Schlüssel der Wärmepumpe mit 0 Starts bzw. 0 h, ist der Tageswert 0, und die Kachel steht mit 0; ohne Schlüssel
bleibt er `None`. Dieselbe Regel lesen *Cockpit → Monat* (`aktueller_monat/waerme.py`: Summe der Tage, Max/Tag), der
Komponenten-Hub der Wärmepumpe (`dashboard_waermepumpe._starts_des_tages`/`_stunden_des_tages`), der PDF-Jahresbericht
(`jahresbericht_waermepumpe._wp_zaehler_summen`) und die Sensoren.

**Mehrere Wärmepumpen: Starts und Betriebsstunden gehören dem Gerät (Fachregel WK-13, gemeinsam entschieden 21.12.2026).**
Angezeigt werden sie je Gerät; die Summe über die Geräte steht nur als Zusammenfassung daneben, Kennzahlen daraus (Max/Tag,
Laufzeit je Start, Starts je Betriebsstunde) gibt es nur je Gerät.

```
WpGeraetZeile.wp_starts / wp_betriebsstunden (Tag)    = Tageswert des Geräts aus komponenten_starts (Schlüssel mit 0 ⇒ 0,
                                                          ohne Schlüssel None; energie_profil/tag.py::_mit_wp_zaehlern)
WpGeraetZeile.wp_starts / wp_betriebsstunden (Monat)  = Σ der Tageswerte des Geräts im Monat, *_max_tag = größter Tageswert
                                                          (tage_werte_zusatz.py::wp_zaehler_je_geraet_zeitraum)
WpGeraetZeile.wp_starts / wp_betriebsstunden (Jahr)   = Σ der Monatswerte des Geräts, *_max_tag = größtes Max/Tag der Monate
                                                          (core/berechnungen/ergebnis.py::_wp_geraete_mit_zaehlern)
```

*Cockpit → Tag, Monat, Jahr*, Block Wärmepumpe: tragen mindestens zwei Geräte einen Zählerwert, zeigt die Tabelle «Zahlen
je Gerät» die Spalten «Starts» und «Betriebsstunden (h)» (am Tag «Betriebszeit»), Max/Tag des Geräts als Hinweis an der
Zelle (`KomponentenSektionen.tsx::GeraeteKennzahlen`, `wpZaehlerJeGeraet`); die Kacheln «Kompressor-Starts» und
«Betriebsstunden» bleiben die Summe über die Geräte, ohne Untertitel «Max/Tag». Mit einem Gerät bleibt alles wie vorher.
Grenze: ein Gerät mit Zählerwert, aber ohne Strom und Wärme im Zeitraum, hat keine Zeile in «Zahlen je Gerät». **Summe über
die Geräte bleiben** (Zusammenfassung im Sinne von WK-13): die Stundentabelle (`/stunden`, `TagesEnergieProfil.wp_starts_anzahl`
/`wp_betriebsstunden` je Stunde) und *Auswertungen → Tabelle*.

*PDF-Jahresbericht*, Abschnitt Wärmepumpe (`services/pdf/builders/jahresbericht_waermepumpe.py::_wp_zaehler`): Starts und
Betriebsstunden je Gerät sind die Summe seiner Tageswerte im Jahr aus `komponenten_starts` (nur Wärmepumpen in Betrieb,
Werte ≥ 0). Trägt ein Gerät einen Wert, bleibt der Abschnitt wie vorher (Summe, «Ø Laufzeit pro Start»). Tragen mindestens
zwei Geräte einen Wert, steht je Gerät eine Zeile «Name · Starts · Betriebsstunden · Ø Laufzeit pro Start» des Geräts, die
beiden Summen-Zeilen tragen «(Summe der Geräte)», eine gemeinsame «Ø Laufzeit pro Start» gibt es nicht (WK-13).

```
laufzeit_je_start(starts, stunden) = (round(stunden / starts, 2), round(starts / stunden, 3)),
                                     None, None wenn ein Eingang fehlt oder ≤ 0 ist
                                     (core/berechnungen/waermepumpe_kennzahl.py)
```

Leser: PDF-Jahresbericht (Ø Laufzeit pro Start je Gerät bzw. des einen Geräts) und der Komponenten-Hub der Wärmepumpe
(`dashboard_waermepumpe._betriebszaehler`: «Ø Laufzeit pro Start» und Starts je Betriebsstunde aus den seit Anschaffung erfassten
Tageswerten des Geräts) — eine Formel, ein Ort.

**Fund-Päckchen F (F6, Entscheid Master 23.11.2026):** bis dahin reskalierte `verteile_counter_auf_stunden` die Stunden auf
den Tageswert — an Lückentagen verteilt (gemessen, Welt `golden-master/funde-f-2026-11-23/test_mess_f6_counter_welt.py`: 5
fehlende Starts als 2/2/2/2/2 in den Stunden 0–4 statt an der Lücke) und an jedem Tag mit Starts zwischen 23 und 24 Uhr
verfälscht (5 Starts am Vortag 23–24 Uhr ⇒ Stunde 0 = 5, Tageswert 0 ⇒ alle Stunden 0). Die Funktion ist entfernt: die
Stunden tragen, was die Stände hergeben (`snapshot/aggregator._counter_slots`, Bündel wie N-817; Spike-Kappe 200 je Stunde ×
Spanne), der Tageswert bleibt der Kalendertag. **Benannte Grenze (Fenster der Bestandstage):** Σ Stunden und Tageswert
unterscheiden sich um die Starts zwischen 23 und 24 Uhr am Vortag und am Tag — die Stunden liegen im Fenster
`[Vortag 23:00, 23:00)`, der Tageswert im Kalendertag; die Invariante prüft deshalb gegen die Menge im Fenster
(`test_funde_f.py::test_f6_…`). Gespeicherte Stunden alter Tage bleiben, bis der Tag neu gebildet wird. Gemessen: Lab-, Produktiv-
und GM-Kopien tragen keinen solchen Zähler (Häufigkeit 0); Leser der Stunden: `/stunden` (`serien.py`, Stundentabelle und
Verlauf). Die Kacheln «Kompressor-Starts» und «Betriebsstunden» in *Cockpit → Tag* zeigen seit dem Nachtrag zu F (N1, Entscheid
Master 23.11.2026) den Tageswert aus der Antwort (`tage-werte`: `wp_starts`, `wp_betriebszeit_min` aus `komponenten_starts`,
`tage_werte_zusatz._wp_zaehler`), nicht mehr die Summe der Stunden (`TagKomponenten.baueTagAlsMonat`) — gemessen
(`golden-master/funde-f-2026-11-23/test_mess_n1_kachel.py`, `aggregate_day`): 5 Starts / 0,5 h am Vortag 23–24 Uhr ⇒ Kachel
vorher 5 / 30 min, nachher keine Kachel (Tageswert 0); 3 Starts / 0,75 h am Tag 23–24 Uhr ⇒ vorher keine Kachel, nachher
3 / 45 min. Monat, `/tage`, WP-Dashboard, Sensoren und *Cockpit → Tag* lesen damit alle `komponenten_starts` (Kalendertag).

Architektur trennt Counter-Felder strikt von kWh-Feldern in `KUMULATIVE_COUNTER_FELDER`, damit reine Counter nicht versehentlich in die Energie-Bilanz fließen. Vollbackfill aus HA Long-Term Statistics greift für Tages-Summen (Faktor 1.0 statt 0.001 bei unbekannter Einheit). Stunden-Detail wird ab Live-Erfassung gefüllt.

**Day-Ahead-Stundenprofil-Snapshot (v3.23.4, intern):**

Zwei JSON-Felder in `TagesZusammenfassung` (`pv_prognose_stundenprofil`, `solcast_prognose_stundenprofil`) speichern den ersten OpenMeteo-/Solcast-Forecast des Tages als 24-Werte-Liste in kWh (Backward-Slot). First-write-wins: spätere Aufrufe am selben Tag überschreiben das Profil nicht. Leser: Genauigkeit und Stratifizierung (Tabelle im Lern-SOLL-Abschnitt unten); das Korrekturprofil lernt nicht gegen diesen Schnappschuss, sondern gegen das Lern-SOLL (N-547). Bei gewählter SFML-Quelle kommt `sfml_prognose_stundenprofil` dazu (§4.1b). Speicher ~80 KB/Jahr/Anlage.

**Geschrieben wird der Schnappschuss vom Prefetch-Job** (N-547; alle 45 min, erster Lauf nach Mitternacht; Schreibstelle `api/routes/live_wetter.py`) — unabhängig vom Seitenbesuch. Derselbe Lauf schreibt das Lern-SOLL (unten), aus dem die Stufen 1–3 der Kaskade lernen, und seit N-782 das Solcast-Profil (über das Datum, `SolcastForecast.profil_fuer`, weil der Solcast-Cache über Mitternacht reicht). Das SFML-Profil schreibt nur die Live-Sicht beim ersten Aufruf des Tages, ebenso Solcast vor N-782. Ein Profil aus lauter Nullen wird nicht eingefroren.

#### Das Lern-SOLL des Korrekturprofils (N-547, gebaut 22.09.2026)

⛔ **Wogegen gelernt wird, ist nicht dasselbe wie das, was vorhergesagt wurde.** Das SOLL des Lernens darf nicht die **korrigierte** Kanon-Ausgabe (`pv_prognose_stundenprofil`) sein — das Produkt genau der Faktoren, die gelernt werden: der gepoolte Quotient `Σ IST / Σ SOLL` folgte dann der Abbildung `f ↦ r/f`, deren Fixpunkt **√r, nicht r** ist (bei einem wahren Verhältnis r = 0,85 lernten die Faktoren 0,922 — **+8,5 % an jedem Tag**). Der Aggregator liest deshalb nur das Lern-SOLL (`korrekturprofil_aggregator._lade_tagesprognose`).

Zwei Felderpaare, zwei Fragen:

| Feld | Frage, die es beantwortet | Inhalt |
| --- | --- | --- |
| `pv_prognose_stundenprofil` / `pv_prognose_kwh` | *Was hat eedc vorhergesagt?* (Genauigkeit, Stratifizierung) | korrigiert + gekappt bzw. **roh** für den Tageswert |
| `lern_soll_stundenprofil_kwh` / `lern_soll_kwh` | *Wogegen darf eedc lernen?* | **roh, unkorrigiert, aber gekappt** (`KanonTag.om_stundenprofil_kwh` / `om_kwh`) |

**Warum gekappt.** Die AC-Grenze des Wechselrichters ist keine Prognoseabweichung, sondern eine physikalische Schranke: oberhalb von ihr *kann* die Anlage nicht liefern. Ein ungekapptes SOLL schriebe diesen Deckel als dauerhaften Fehler in die Mittagsfaktoren.

**Warum der Tageswert `pv_prognose_kwh` roh und UNgekappt bleibt.** Sein Leser Tages-SOLL im Energieprofil multipliziert ihn mit dem Legacy-Lernfaktor und erwartet die rohe Lage; die Prognosegüte zeigt ihn im Stand «Abend» als OpenMeteo-Rohwert (Fallback hinter `pv_prognose_final_kwh`) ohne Faktor. Bis N-782 multiplizierten auch Genauigkeits-Tracking und HA-Abweichungs-Ampel ihn mit dem Faktor. Beide Schreiber (Prefetch und Live) schreiben ihn roh (`KanonTag.roh_kwh` = `om_kwh + abregelung_om_kwh`, N-547).

**Übergang ohne Bruch (kein Backfill).** Die neuen Felder entstehen ab dem Update; Bestandszeilen bleiben NULL. Damit der erste nächtliche Lauf nicht jeden Bin mit einem leeren Pool überschreibt, gilt je Bin: **der neue Wert ersetzt den alten erst, wenn er das Gate seiner Stufe mit NEUEN Datenpunkten erreicht** (Sonnenstand×Wetter 10 h, Sonnenstand 15 h, Stunde Σ 50 h je Monat, Skalar 7 Tage — dieselben Schwellen, die der Lookup anwendet). Beim Skalar gehören `tage_eingegangen` und `faktor_skalar` zum gehaltenen Wert, sonst fiele Stufe 4 aus. Die Marke je Bin steht in `Korrekturprofil.lern_basis_pro_bin` (`"alt"` | `"neu"`), der Beginn in `lern_umstellung_am`; nach **365 Tagen** endet die Regel (sonst bliebe ein saisonal nie wieder belegter Bin für immer auf seinem alten Wert).

### Stunden je Zustand

*Betriebsart-Mitschrift, typoffen — Karte «Betrieb heute» an Wärmepumpe, Wallbox und E-Auto (P-433-2c, P-433-2b K3).*

**Eingang.** Für jeden mitgeschriebenen Zustand schreibt eedc je Gerät und **abgeschlossener** Stunde den **Anteil der
Stunde je Kanon-Wert** (0 … 1) in einen Mittelwert-Kanal — eine Zeile in **jedem** Wert, 0 heißt „gemessen nicht in
diesem Wert", eine Stunde ohne Signal hat in keinem Wert eine Zeile:

| Gerät | Feld | Kanal | Werte mit Stunden (Karte) |
| --- | --- | --- | --- |
| Wärmepumpe | Betriebsmodus | `modus:inv:<id>:<betriebsart>` | Heizen · Warmwasser · Kühlen · Lüften · Entfeuchten |
| Wallbox | Ladezustand | `zustand:inv:<id>:ladezustand:<wert>` | Lädt · Verbunden · Wartet · Fertig |
| E-Auto | Ladezustand (Fahrzeug) | `zustand:inv:<id>:ladezustand_fahrzeug:<wert>` | Lädt · Lädt DC · Verbunden |
| E-Auto | Zu Hause | `zustand:inv:<id>:zu_hause:<wert>` | Zu Hause · Unterwegs |

Welche Felder mitgeschrieben werden, sagt die Registry (`mitschrift: True` an einem Zustandsfeld mit Kanon, abgeleitete
Menge `MITSCHRIFT_LIVE_FELDER`); der Betriebsmodus behält seinen eigenen Pfad unverändert. Kein Betrieb sind `aus`,
`unbestimmt` (Wärmepumpe) und `kein_fahrzeug`, `gesperrt`, `fehler`, `nicht_verbunden` (E-Mobilität).

**Woher die Anteile kommen.** *Home Assistant:* aus der State-History der zugeordneten Entität (Vortag + Tag), je Stunde
die **Verweildauer** je Wert — der letzte Punkt vor der Stunde trägt fort, das letzte Intervall läuft bis zum Stundenende
(`energie_profil/_helpers.py::_get_zustand_history`, eine Schleife `_verweildauer_der_stunde` für alle Felder). Bei evcc
über Home Assistant ohne Ladezustand-Entität (**Option A**) werden die drei Binär-Verläufe „verbunden · lädt · freigegeben"
zu einer Zeitlinie verschränkt (`_verschraenke`: Wechselpunkte vereinigt, Zustand nach jedem Punkt = dieselbe Regel wie
der Live-Chip, `zustands_kanon.ladezustand_aus_werten`); ein gemessener Ladezustand geht immer vor. *MQTT:* das
Haltezeit-Fenster je (Gerät, Feld) im Inbound („ein Zustand gilt bis zur nächsten Meldung"), alle 5 Minuten als Anteil
abgeschlossen; die Stunde ist das **längengewichtete** Mittel ihrer Fenster (`modus_anteile_je_stunde`) — eine Lücke zählt
nicht als gemessene Zeit.

**Formel.** `stunden_je_zustand(anteile_je_stunde, werte_mit_stunden)` in `core/berechnungen/betriebsstunden.py`:

    Stunden(wert) = Σ über die Stunden des Tages  Anteil(stunde, wert)     — nur für werte_mit_stunden, gerundet auf 0,1 h

Eine gemessene 0 bleibt stehen („Heute kein Betrieb"), ohne eine einzige Zeile ist das Ergebnis `None` (keine Karte). Die
Wärmepumpe ruft dieselbe Formel mit ihren Betriebsarten (`stunden_je_betriebsart`, bitgleich). In der Herbst-Doppelstunde
zählen beide realen Stunden (die Zeilen tragen eigene `start_ts`). Der Tag liegt im Raster der Kanal-Gruppe des Geräts
(Kanal-Tag ⇒ `[D 00:00, D+1 00:00)`, Bestandstag ⇒ Backward-Slot).

**Ladevorgänge heute (Wallbox).** Ein zweiter Kanal `wechsel:inv:<id>:ladezustand:laedt` (`sum`, fortlaufender Stand ab 0)
zählt je Stunde die **Übergänge nach „Lädt"** aus einem **anderen, bekannten** Zustand; der Tageswert ist der Zuwachs des
Tages (`kanal_stunden.zustand_wechsel_je_tag`). Der erste Wert ohne Vorgänger (Neustart, erster Tag) zählt nicht.

**Grenzen.** Ab der Zuordnung, nicht rückwirkend (Zustände haben in Home Assistant keine Langzeitstatistik); nur
abgeschlossene Stunden, eine geschriebene Stunde wird nie überschrieben; MQTT-Auflösung 5 Minuten, Broker-Lücke = Stunde
ohne Zeile; der Wechsel-Zähler schreibt nur vorwärts ab seiner letzten Zeile. Ein Wert außerhalb des Kanons (etwa eine
andere HA-Zone als `home`/`not_home`, ein fremder Status) zählt zu keinem Wert; die Summe der Stunden kann deshalb unter der
Tageslänge liegen. Leerlauf der Wärmepumpe zählt als ihre Betriebsart. Stunden je Zustand sind Anzeige, keine Menge: Monats-Fakten, Bilanz, Kosten und CO₂ lesen sie nicht.

**Aufrufer.** Tag-Detail `api/routes/energie_profil/tag.py::_mit_betrieb_stunden` (Wärmepumpe, `wp_geraete[].betrieb_stunden`)
und `::_mit_emob_betrieb` (`emob_betrieb[]` mit `stunden`, `labels`, `wechsel`); Leser
`services/energie_profil/kanal_stunden.py::zustand_anteile_je_stunde` (die WP-Fassung `wp_betriebsart_anteile_je_stunde` ist
seine Hülle); Schreiber `services/kanal/schreiber.py` (Kern `_schreibe_betriebsart_anteile`, Hüllen HA/MQTT).

### PV-Anteil heute

*Kopfzahl der Wallbox-Karte «Heute» (P-433-2b K4) — eine Quote zweier gemessener Mengen, keine Schätzung.*

```
pv_anteil_prozent = round( min(ladung_pv_kwh, ladung_kwh) ÷ ladung_kwh × 100 )   (core/berechnungen/pv_anteil_ladung.pv_anteil_prozent, stellen=0, gedeckelt)
```

**Eingänge, beide aus den Tageswerten derselben Wallbox (ein Pfad, Ü5):** `ladung_kwh` = Tageswert `wallbox_<id>` aus
`kanal_stunden.komponenten_der_tage` (die eine Mischung der Tageskomponenten, E-Mob-Gruppe: Kanal schlägt Tageszeile);
`ladung_pv_kwh` = Tagesdetail `werte_je_inv["emob_ladung_pv_kwh"][<id>]` (Boundary-Diff des PV-Ladezählers bzw. Kanal-Δ),
**nur**, wenn `grund_je_feld` für `emob_ladung_pv_kwh` leer ist — ein Wert mit Grund (geschätzt, teilweise) trägt keine
Kopfzahl. Nie der Live-Tageswert (`heute_kwh_pro_komponente`) gegen das Tag-Detail. Kommt der Tageswert aus dem
Leistungspfad (Live-Leistung ohne Zähler), trägt er das Vorzeichen der Senke (negativ); eedc nimmt für „Ladung heute" (Wallbox
und E-Auto) den **Betrag** — dieselbe Regel wie die Tage-Ansicht.

**Kein Wert** („keine Aussage", nie 0 %): ohne eine der beiden Mengen, bei `ladung_kwh ≤ 0` und bei negativem PV-Wert.
**`ladung_pv_kwh ≥ ladung_kwh` ergibt 100 %** — ohne Toleranz und ohne Leerwert (N-801, Entscheid Gernot 14.11.2026; bis dahin
«Zähler-Drift ⇒ keine Kopfzahl», E-K4-5, aufgehoben): PV-Ladung und Ladung kommen aus zwei Zählern, der Überhang ist ihre
Auflösung (gemessen an der Produktiv-Anlage: 1–4 Wh bei 0,01–0,03 kWh Ladung an fünf von 156 Ladetagen), und eedc zweifelt den
gelieferten Wert nicht an. Die Herleitung „9,8 kWh PV ÷ 14,7 kWh" steht aus denselben zwei (gelieferten) Zahlen darunter.

**Abgrenzung.** `leite_pv_anteil_ab` (§3.4) **schätzt** den PV-Teil einer Ladung aus Netzbezug und Einspeisung je Stunde
(Einspeise-Deckung) und bleibt der Weg für Wallboxen ohne PV-Ladezähler; die Kopfzahl zeigt ihn nicht. Dieselbe Quote
gemessener Mengen steht für den Zeitraum in `monats_fakten/ableitungen.ist_pv_ladeanteil_prozent` (Σ PV ÷ Σ Ladung mit
PV-Wert) und im
Wallbox-Dashboard (`wb_pv_anteil`). Das Wallbox-Dashboard ruft seit N-878 die Layer-Funktion selbst (ohne Ladung mit PV-Wert
«keine Aussage»; bis 4.4.2 stand dort eine eigene Division, die bei einer Ladung von 0 kWh eine 0 lieferte). Für
`ist_pv_ladeanteil_prozent` ist die Gleichheit zur Layer-Funktion belegt (Probe `test_p433_2b_k4_fahrt_pvanteil.py`,
gerundet); die Zusammenführung dieser Stelle in den Layer ist ein eigenes Päckchen.

### Fahrt heute

*«Gefahren heute» und «Fahrverbrauch heute» der E-Auto-Karte «Heute» (P-433-2b K4).*

```
km_heute            = Σ change der Stunden des Tages im Kanal inv:<id>:km_gefahren   (stand, Tachostand)
fahrverbrauch_heute = Σ change der Stunden des Tages im Kanal inv:<id>:verbrauch_kwh (sum)
```

`change` ist der Zuwachs einer Stundenzeile gegen den vorigen Stand (auch über Mitternacht, `lesen.stunden_stapel`); das
Tagesfenster ist das der E-Mob-Gruppe (`_tag_raster`, wie «Stunden je Zustand»). ⛔ **Eine Zeile ohne Vorstand** (die erste
eines Kanals) **zählt 0** — ihr Wert ist ein Tachostand bzw. Zählerstand, keine Tagesmenge. Leser
`services/energie_profil/kanal_stunden.py::fahrt_je_tag`, Tag-Detail `emob_heute[]` (`km`, `fahrverbrauch_kwh`).

**Grenzen.** Nur abgeschlossene Stunden (die laufende fehlt); ab dem ersten Spiegel- bzw. Mitschrift-Lauf nach der
Zuordnung, nicht rückwirkend; ein Zähler, der selten meldet, zeigt die Fahrt mit dem nächsten Stand (in der Stunde des
Sprungs). Meldet der Kilometerzähler tage- oder wochenlang nicht und dann wieder, steht die gesamte Strecke der Lücke am
Tag der Rückkehr in «Gefahren heute» (in der Stunde der nächsten Meldung; wie HAs `change`) — dasselbe gilt für den
Fahrverbrauch. Der Kanal entsteht aus HA (Spiegel der Langzeitstatistik, mit Datenquellen-Wahl HA) oder aus MQTT (Mitschrift des
Stands); eine Zuordnung nur im Sensor-Mapping ohne Datenquellen-Wahl wird nicht gespiegelt (vorbestehend, alle Zähler).
Anzeige, keine Menge der Monats-Fakten: die Monatskilometer kommen weiter aus dem Monatsabschluss.

### Ladung des Tages (Block «E-Mobilität», *Cockpit → Tag*)

*Päckchen BB2 (Fund N-783, 9.11.2026) — die Zahl «Ladung gesamt» und «PV-Anteil (Heim)» des Blocks am Tag.*

```
Zählerpfad  = Σ |wallbox_<id>| der privaten, am Tag aktiven Wallboxen aus komponenten_der_tage
              + Σ |eauto_<id>| der privaten E-Autos, nur ohne deckende Wallbox (N-555)
Leistungspfad (nur, wenn der Zählerpfad keinen Schlüssel trägt; nur Geräte ohne zugeordneten Zähler — HP-1)
            = Σ über die Serien wallbox/eauto dieser Geräte | Σ Stunden komponenten[key] |
              (Zeilen wie /stunden; N-555 beim Lesen: steht eine Wallbox-Serie, fällt die E-Auto-Serie;
               die Serie einer Wallbox mit Zähler zählt nicht, verdrängt aber die E-Auto-Serie wie bisher;
               deckt eine Wallbox mit Zähler die Ladung ab, fällt jede E-Auto-Serie)
emob_ladung_kwh        = der gewählte Pfad, nur > 0 (sonst kein Wert — der Tag ohne Ladung zeigt keinen Block)
emob_ladung_quelle     = zaehler | leistung
emob_pv_anteil_prozent = min(emob_ladung_pv_kwh, emob_ladung_kwh) ÷ emob_ladung_kwh × 100   (pv_anteil_prozent, ungerundet, gedeckelt)
emob_km                = Σ km_heute der privaten E-Autos (Fahrt heute)
```

**Zählerpfad hat Vorrang, der Leistungspfad ist der Rückfall nur für Geräte ohne zugeordneten Zähler** (HP-1,
[HA-PARITAET](HA-PARITAET.md), Harte Regel Nr. 4; seit Etappe 1 Lauf 1, 18.12.2026): führt die Quelle eines zugeordneten
Ladezählers am Tag keine Zeile, hat der Tag keine Ladung («—»), auch wenn eine Leistungs-Serie vorliegt — die Menge steht am
ersten Tag mit Zeile danach. Quelle der Heimladung ist die Ladeseite (Wallbox); die Serie eines E-Autos steht nicht für die
Wallbox ein (`tag.py::_emob_ohne_rueckfall`). Ein Gerät ohne Zähler und ein Tag des Bestands behalten den Rückfall. Bis dahin summierte der Client nur die Stunden-Serien (`TagKomponenten.tsx::baueTagAlsMonat`): an einem Tag mit
Wallbox-Zähler, aber ohne Leistungspfad-Komponente, fehlte der Block (Produktiv-Box 108 von 130 Ladetagen). **Gerätemenge privat**
(`ist_dienstlich` nein) wie *Cockpit → Monat* (Heimladung) und `tage-werte.wallbox_ladung`; die Karten «Heute» (`emob_heute`,
*PV-Anteil heute*, *Fahrt heute*) bleiben **je Gerät** und zeigen auch Dienstgeräte. Phase `tag.py::_emob_ladung_tag`, Zeilen über
`serien.py::zeilen_der_stunden_sicht`; Monat und Jahr tragen `emob_pv_anteil_prozent` als `computed_field` an
`AktuellerMonatResponse`. Proben: `test_bb_speicher_tag_felder.py`, Vitest `bbSpeicherBackendFelder.test.tsx`.

**Gedeckelt bei 100 % (N-801, 14.11.2026)** — dieselbe Regel wie [PV-Anteil heute](#pv-anteil-heute): PV-Ladung (Tagesdetail,
PV-Ladezähler) und Ladung (Komponenten-Zähler) sind zwei Zähler; ein PV-Teil ≥ Ladung ist 100 %, ein negativer PV-Teil keine
Aussage. Der Untertitel «… kWh PV» zeigt weiter die gelieferte PV-Menge. Monat und Jahr (`AktuellerMonatResponse`, Cockpit-
Übersicht, Komponenten-Zeitreihe, Wallbox-Dashboard) bleiben ungedeckelt — dort ist an der Produktiv-Box und den Kopien
kanal/r27/r28 kein Wert über 100 % gemessen. Probe: `test_bb_speicher_tag_felder.py::test_n801_tag_pv_anteil_gedeckelt`.

### Monats-Rollup (rollup_month)

Aggregiert alle `TagesZusammenfassung` eines Monats in `Monatsdaten`-Felder:

| Monatsdaten-Feld | Aggregation | Beschreibung |
|------------------|-------------|--------------|
| `ueberschuss_kwh` | Σ(Tages-Überschuss) | Monatlicher PV-Überschuss |
| `defizit_kwh` | Σ(Tages-Defizit) | Monatliches Energie-Defizit |
| `batterie_vollzyklen` | Σ(Tages-Vollzyklen) | Monatliche Batterie-Zyklen |
| `performance_ratio` | Ø(Tages-PR) | Durchschnittliche Performance Ratio |
| `peak_netzbezug_kw` | max(Tages-Peak) | Maximaler Netzbezug im Monat |

**Auslöser:** der Nachlauf des Monatsabschlusses, nach dem Nachrechnen fehlender Tage (`backfill_range`, Kasten unten).

**Überschuss und Defizit an Kanal-Tagen (S5b, E-S5-3):** die Tageszeile trägt sie dort nicht; `rollup_month` liest
sie je Tag über `kanal_stunden.ueberschuss_defizit_der_tage` (Kanal-Tag: Σ der Mischzeilen in der Form der Tageszeile —
zwei Stellen; sonst die Tageszeile).

**Eine gerechnete 0 ist 0 (Harte Regel «Zähler und HA-Parität» Nr. 2 c, seit 18.12.2026).** Überschuss und Defizit des
Tages entstehen stundenweise aus PV **und** Verbrauch; trägt mindestens eine Stunde beide, ist die Summe ein Wert, auch 0.
Der Schreiber (`aggregator.TagesAkkumulator.tages_ueberschuss`/`tages_defizit`, `None` bis zur ersten solchen Stunde)
schreibt die 0 in die Tageszeile (`rund`, vorher `nur_positiv` ⇒ leer), die Lesestelle für Kanal-Tage
(`kanal_stunden._ueberschuss_defizit`) liefert sie in der Form der Tageszeile ebenso. **Alte Tageszeilen:** ein Tag des
Bestands zeigt seine Tageszeile, wie sie gespeichert ist — eine Zeile aus der Zeit davor trägt eine gerechnete 0 als leer
und bleibt leer, bis der Tag neu gebildet wird — außer die Stundenzeilen des Tages führen die Größe mit Wert und ihre Summe
ist 0: dann gilt 0 (`kanal_stunden._leere_tageszeile_mit_null_der_stunden`, je Richtung, seit 19.12.2026). Eine Ableitung
«leer und Stunden mit PV und Verbrauch ⇒ 0» trägt nicht: leer heißt in Bestandszeilen auch «nicht gerechnet», obwohl die
Stunden einen Überschuss führen (HA-PARITAET §5). Die Spitzen (`peak_*`) und Strahlungssummen bleiben bei `nur_positiv`
(eine 0 entsteht dort nur ohne Messung). Der zweite Schreiber der Tageszeile, `services/kanal/umgelegte_tage_bilden.py::_summe`,
schreibt eine gerechnete 0 als 0; ohne Wert oder mit negativer Summe bleibt das Feld leer.

> **Was der Monatsabschluss nachrechnet (HA-Bauform E4f).** Der Nachlauf nach dem Speichern eines Monats
> (`services/monatsabschluss_aggregator.py`) rechnet nur **Tage ohne Tageszeile**, und nur, solange Home Assistant
> sie im Verlauf hat — erkannt an derselben Stelle wie N-596 (die Leistungskurve trägt noch einen Wert;
> `aggregate_day(nur_mit_verlauf=True)`), kein fester Tageswert, denn die Aufbewahrung (`purge_keep_days`, Standard 10
> Tage) ist je Installation anders. **Ein vorhandener Tag wird nie neu gerechnet** — sonst bekämen Tage ohne HA-Verlauf eine leere
> Leistungskurve (#422). Danach `rollup_month()` (oben) und
> das Festschreiben der Aufteilung nach Betriebsart (§3.5). Einen Auto-Vollbackfill gibt es nicht: die Summen der Sichten kommen aus den Kanälen, Lücken der Tageszeilen füllt die
> Reparatur-Werkbank („Lücken aus HA-LTS nachfüllen") auf Knopfdruck. Ohne Home Assistant (MQTT-Zähler) gibt es keinen
> Verlauf, der verfallen könnte: ein fehlender Tag wird aus den Zählerständen angelegt.

---

## 7. Debugging-Leitfaden

### Häufige Fehlerquellen

| Symptom | Mögliche Ursache | Prüfung |
|---------|-----------------|---------|
| Autarkie zu hoch/niedrig | Falsche Einspeisung/Netzbezug-Werte | `Monatsdaten` prüfen - sind die Zählerwerte plausibel? |
| EV-Quote > 100% | Speicher-Entladung > PV-Erzeugung | `InvestitionMonatsdaten` für Speicher prüfen |
| Netto-Ertrag = 0 | Kein Tarif angelegt | `Strompreis`-Tabelle prüfen |
| WP-Ersparnis fehlt oder 0 | Monat mit Strom, aber ohne Wärme (Standby-Zeile 0 €, N-670) · Energieträger der Vergleichsheizung „Kein Vergleich" (N-88) · Gaspreis | Wärme- und Stromwerte der WP prüfen; Gaspreis = Monatswert `Monatsdaten.gaspreis_cent_kwh` vor `alter_preis_cent_kwh` der WP vor Vorgabe `GASPREIS_DEFAULT_CENT` (12 ct), §4.4 |
| ROI weicht ab (Cockpit vs. Auswertungen → ROI) | Verschiedene Kennzahlen | Rendite (`/cockpit/uebersicht`, Jahresbericht-PDF) = kumulierte Ersparnis ÷ relevante Kosten; ROI p.a. (Auswertungen → ROI) = Jahres-Einsparung ÷ relevante Kosten (Tabelle §3.6) |
| SOLL überhöht | Teil-Jahr ohne faire Vergleichsbasis | `months_with_data` prüfen (PV-Strings: SOLL nur über Monate mit IST) |
| PV-Erzeugung = 0 | Legacy-Feld statt InvestitionMonatsdaten | Prüfen ob PV-Module als Investitionen angelegt sind |
| Dienstl. Wallbox in E-Mob | `ist_dienstlich` nicht gesetzt | `Investition.parameter["ist_dienstlich"]` prüfen |
| USt wird nicht abgezogen | Steuerliche Behandlung falsch | `Anlage.steuerliche_behandlung` muss `regelbesteuerung` sein |
| Spezialtarif greift nicht | Falsche `verwendung` oder abgelaufen | `Strompreis.verwendung` und `gueltig_ab/bis` prüfen |

### Datenfluss nachverfolgen

**Schritt 1: Eingabedaten prüfen**
```
API: GET /api/monatsdaten/aggregiert/{anlage_id}
→ Monatszeilen aus den Monats-Fakten (Monatsdaten + InvestitionMonatsdaten gefaltet, P10)
```

**Schritt 2: Tarife prüfen**
```
API: GET /api/strompreise?anlage_id={id}&aktuell=true
→ Zeigt alle gültigen Tarife mit Verwendung
```

**Schritt 3: Berechnungsergebnis prüfen**
```
API: GET /api/cockpit/uebersicht/{anlage_id}?jahr=2025
→ Alle aggregierten KPIs für ein Jahr

API: GET /api/investitionen/roi/{anlage_id}
→ ROI pro Komponente mit Detail-Berechnung
```

**Schritt 4: Prognose-Basis prüfen**
```
API: GET /api/cockpit/prognose-vs-ist/{anlage_id}?jahr=2025
→ PVGIS SOLL vs tatsächliche IST-Werte

API: GET /api/cockpit/pv-strings/{anlage_id}?jahr=2025
→ SOLL-IST pro PV-Modul (mit Performance Ratio)
```

### Bekannte Fallstricke

1. **JSON-Felder in SQLAlchemy:** Änderungen an `verbrauch_daten` oder `parameter` werden nur persistiert mit `flag_modified(obj, "feldname")`
2. **0-Werte:** `if val:` wertet 0 als False aus → immer `if val is not None:` verwenden
3. **Legacy-Felder:** `Monatsdaten.batterie_*` ist deprecated. `Monatsdaten.pv_erzeugung_kwh` ist es **nicht** — kein Schreibziel für neuen Code und nur als **Eingang von `resolve_pv_je_modul`** zu lesen (Anlagen-Aggregat, s. [Schicht 1](#schicht-1-rohdaten-eingabe)); Pro-Modul-Werte kommen aus `InvestitionMonatsdaten` (Typ: pv-module)
4. **PVGIS E_m vs e_m:** Ältere Prognosen verwenden `E_m` (Großbuchstabe), neuere `e_m`
5. **Grundpreis:** Wird zu den Netzbezugskosten addiert, NICHT vom Netto-Ertrag abgezogen. Er ist auch der Grund, warum „Kosten ÷ kWh" **nicht** den Ø-Preis ergibt — dafür gibt es `netzbezug_arbeitspreis_kosten_euro` (s. [§3.1](#31-energie-bilanz-monatskennzahlen))
6. **Cockpit vs ROI-Dashboard:** beide rechnen über den Layer (Cockpit `core/berechnungen/ergebnis.py::berechne_ergebnis`, ROI-Dashboard die Typkette in `api/routes/investitionen/`), messen aber Verschiedenes — kumulierte Rendite (`/cockpit/uebersicht`) gegen ROI p.a. (Tabelle [§3.6](#36-roi--amortisation))

---

*Letzte Aktualisierung: 2026-11-08 (Kap. 1–7 auf Regeln gekürzt, U5)*
