# HA-Parität — was Home Assistant führt und zeigt, und was eedc daraus macht

> Gehört zur **Harten Regel «Zähler und HA-Parität»** in [CLAUDE.md](../CLAUDE.md) (freigegeben von Gernot am 18.12.2026).
> Die Regel selbst steht dort; hier stehen ihre Belege und ihre entschiedenen Fälle:
>
> 1. was Home Assistant führt und zeigt — gemessen oder am Quelltext gelesen, mit Datum (§1, §2),
> 2. die Liste **«HA: Datenbank ≠ Anzeige»** — Fälle, in denen Home Assistant sich nicht einig ist, je mit Analyse und
>    Entscheid (§3),
> 3. die Liste **«Bewusst so — kein Nebenfund»** — Regeln von eedc, die wie ein Verstoß aussehen und keiner sind (§4),
> 4. die bekannten Stellen, an denen der Code die Regel noch nicht einhält (§5).
>
> **Für jede Sitzung:** ein Fall, der in §3 oder §4 steht, ist kein Nebenfund und wird nicht zurückgedreht. Wer ihn ändern
> will, bringt eine neue Messung in Home Assistant mit und legt sie Gernot vor. Eine Stelle aus §5 ist ein Fehler des Codes,
> kein Muster.

Kennungen: **HP-n** für einen Fall der Liste «HA: Datenbank ≠ Anzeige», **HB-n** für einen Eintrag der Liste «Bewusst so».
Die Code-Stelle eines Falls trägt seine Kennung im Kommentar.

## §1 Was Home Assistant in der Statistik führt (Datenbank)

**Gemessen** am 18.12.2026 an einer Produktiv-Installation (lesend über die Statistik-Abfrage; ein Energiezähler,
am 10.12.2026 von 01:03 bis 03:03 Uhr «unavailable»):

| Lage | Was die Statistik führt |
| --- | --- |
| Stunde ganz ohne gültigen Zustand (02:00–03:00) | **keine Zeile** — die Abfrage dieser Stunde liefert eine leere Liste, keine 0 |
| Stunde mit teilweise gültigem Zustand (01:00–02:00, 03:00–04:00) | Zeile vorhanden |
| Stunde ohne neuen Zustand, Gerät aber verfügbar (04:00–05:00) | Zeile mit Änderung **0** — der letzte gültige Stand wird mitgenommen |
| Tag mit einer fehlenden Stunde (10.12.) | **Tageswert vorhanden**: 0,48 kWh = Summe am Tagesende − Summe am Ende des Vortags |

**Gelesen** am 18.12.2026 am Quelltext von Home Assistant (Zweig `dev`):

- `sensor/recorder.py::compile_statistics` — «unavailable» und «unknown» fallen heraus; ohne gültigen Zustand im
  Stundenfenster wird der Sensor übersprungen, es entsteht keine Zeile. Kommt der Zähler höher zurück, steht der ganze
  Zuwachs in der ersten Stunde mit gültigem Zustand; verteilt wird nichts.
- `recorder/statistics.py::_reduce_statistic` — Tag, Woche und Monat entstehen nur aus vorhandenen Stundenzeilen. Ein
  Zeitraum ganz ohne Zeilen **fehlt im Ergebnis**; ein Zeitraum mit einzelnen fehlenden Stunden trägt die Summe seiner
  letzten vorhandenen Zeile.
- `recorder/statistics.py::_augment_result_with_change` — die Änderung eines Zeitraums ist seine Summe minus die Summe der
  vorigen gelieferten Zeile; für den ersten Zeitraum die letzte Zeile vor dem Beginn, sonst 0.
- Reset-Regel (`sensor/recorder.py`): bei `total_increasing` gilt ein neuer Stand unter 90 % des vorigen als Reset, der neue
  Stand zählt dann ab 0. Ein kleinerer Rückgang ist kein Reset: die Summe sinkt um ihn, Home Assistant schreibt nur eine
  Warnung ins Protokoll. Bei `total` gibt es einen Reset nur über das Attribut `last_reset`. Der erste Stand eines Sensors
  ist der Nullpunkt und zählt nicht.

## §2 Was das Energie-Dashboard zeigt (Anzeige)

**Gelesen** am 18.12.2026 am Quelltext der Oberfläche von Home Assistant (Zweig `dev`); **nicht im Browser gesehen**.

Für einen Zeitraum, in dem eine Quelle **keine einzige Zeile** hat:

| Karte | Anzeige |
| --- | --- |
| Verteilungskarte | «0 kWh» in jedem Kreis (ein fehlender Wert wird als 0 gerechnet) |
| Quellen-Tabelle | die Zeile der Quelle fehlt; die Summenzeilen stehen mit «0 kWh» |
| Verbrauchs-Diagramm | Text «keine Daten» |
| Balkendiagramme | ein Zeitabschnitt ohne Zeile bekommt einen unsichtbaren Balken 0 |

Für eine Zeile mit Änderung 0 und für einen Zeitraum mit einzelnen fehlenden Stunden zeigen Datenbank und Anzeige dasselbe
(0 bzw. den Wert aus den vorhandenen Zeilen).

## §3 Liste «HA: Datenbank ≠ Anzeige»

Verfahren (Harte Regel Nr. 8): nicht pauschal eine Seite. Der Fall wird in Home Assistant gemessen, analysiert — was ist für
die Anzeige in eedc richtig, und warum — und mit Gernots Entscheid hier eingetragen.

### HP-1 · Zeitraum ganz ohne Zeile

| | |
| --- | --- |
| **Lage** | Ein zugeordneter Zähler hat für einen ganzen Zeitraum (Stunde, Tag, Monat) keine Statistik-Zeile — etwa, weil das Gerät den ganzen Tag nicht verfügbar war. |
| **Datenbank** | kein Eintrag für den Zeitraum (§1) |
| **Anzeige** | je Karte «0 kWh» oder nichts (§2) |
| **eedc zeigt** | **«—»** (kein Wert). Der Zeitraum geht nicht als 0 in eine Rechnung (Harte Regel Nr. 6). Den Ausfall nennt der Daten-Checker. |
| **Grund** | Eine 0 behauptet «es floss nichts» — das sagt die Quelle nicht. Die Menge der Lücke geht nicht verloren: sie steht am ersten gültigen Messpunkt danach (Harte Regel Nr. 3). Die 0 der Verteilungskarte ist eine Rechenhilfe der Karte, kein geführter Wert; die Quellen-Tabelle und das Verbrauchs-Diagramm derselben Oberfläche zeigen für die Quelle nichts. |
| **Folgen, geprüft** | Prognose (am Code gelesen 18.12.2026): keine Rechnung braucht die 0. Lernfaktor und Korrekturprofil lassen einen Tag ohne Ertrag in beiden Fällen aus; Prognosegüte und Spanne zählen einen Tag ohne Wert nicht mit und nennen ihn «kein Ist», statt ihn als Tag zu zählen, an dem jede Prognose um ihren ganzen Wert danebenlag. |
| **Folgen, nicht geprüft** | die übrigen Leser der Tageswerte außerhalb der Prognose (Sichten, Monats-Fakten aus Tagen, Export-Sensoren, Daten-Checker) — erster Schritt des Bauplans |
| **Entscheid** | Gernot 18.12.2026, auf die Frage, ob der Fall mit «eedc zeigt —» als sein Entscheid eingetragen wird: «Ok, versuchen wir es in der Hoffnung, dass es besser wird. Ich gebe die Fassung frei». Ersetzt für diesen Fall «Lückentag trägt 0» (Entscheide 26.9., 22.11. und 11.12.2026); die Annahme dahinter, Home Assistant führe den Tag mit 0, war bis zum 18.12.2026 nicht in Home Assistant gemessen. |
| **Stand im Code** | **gebaut an der Tagesebene** (Bauform-Etappe 1, Lauf 1, 18.12.2026; Code-Stellen tragen die Kennung `HP-1`): `services/kanal/lesen.py` (`Zeitraum.traegt_zeile`), `services/kanal/bilanz_leser.py` (`gedeckt_mit_wert`, `_traeger_mit_zeile`), `core/berechnungen/bilanz_zeitraum.py` (`leer_ist_zeitraum`), `services/kanal/geraete_leser.py` (`GruppeZeitraum.ohne_wert`), `services/kanal/wp_leser.py`, `services/energie_profil/kanal_stunden.py` (`_tages_delta`, `pv_ist_je_tag`), `services/energie_profil/tage_werte.py` (Einspeiseerlös ohne Einspeisung, kein Leistungspfad für ein Gerät mit Zähler, nur an Kanal-Tagen), `api/routes/energie_profil/tag.py` (`_emob_ohne_rueckfall`: die Ladung des Tages im Block «E-Mobilität» fällt für ein Gerät mit Zähler nicht auf die Leistung zurück), `services/jahres_aggregat.py` (`hinweis_ohne_wert`), Frontend Tagesleiste und Sonstiges des Tages. **Lauf 2 (18.12.2026) gebaut:** PV-Zähler ohne Zeile, während andere Zähler der Bilanz Zeilen führen (`kanal_stunden._MitZielen.pv_mit_wert`, Leser `pv_ist_je_tag`); drei Lesestellen, an denen ein anderer Weg den fehlenden Wert eines zugeordneten Zählers füllen konnte — die Tageszeile des Bestands (`stunden_leser.GeraeteTageswerte.ohne_wert`, `kanal_stunden.mische_sonstiges`; Leser `komponenten_der_tage`, `waerme_verlauf`, `modus_split_monat` und die Wärmepumpe in *Cockpit → Tag*), die eigenen Zählerstände im Tagesdetail (`kanal_tagesdetail.detail_aus_kanaelen`) und am laufenden Tag die Live-Ladung in der Karte «Heute» der E-Mobilität (`EmobHeuteZeile.zaehler_ohne_zeile`, `UeberblickKarteEmob.tsx`). **Lauf 4 (19.12.2026) gebaut:** der Daten-Checker nennt den Ausfall auch außerhalb der PV — Befund `zaehler_ohne_tageswerte` (`services/daten_checker/zaehler_luecke.py`: Netzbezug, Einspeisung, Speicher, Wallbox, Wärmepumpe, Sonstiges; ein abgeschlossener Tag der letzten 90 Tage ganz ohne Zeile nach der ersten Zeile des Zählers; Deckung je Tag und Zähler `lade_deckung`/`ZaehlerDeckung.deckt`); PV nennt weiter `pv_zaehler_ohne_stundenwerte`. Der MQTT-Schreiber folgt derselben Logik wie die Statistik von Home Assistant (unten «MQTT»). **Lauf 5 (19.12.2026) gebaut, erste Stufe:** in *Cockpit → Tag* steht an «PV-Erzeugung», «Einspeisung» und «Netzbezug» ohne Wert das Symbol «siehe Daten-Checker», wenn der Befund den Tag nennt — dieselbe Funktion entscheidet beides (`services/daten_checker/verweis.py::setze_tages_verweise` über `zaehler_luecke.lade_deckung`/`ZaehlerDeckung.deckt` und `pv_zaehler_luecke.lade_pv_deckung`; Feld `TagWerteResponse.verweise`, Baustein `frontend/src/components/ui/BefundVerweis.tsx`). **Nicht ersetzt:** der Satz in *Cockpit → Jahr* (`hinweis_ohne_wert`) und der Grund-Text in *Cockpit → Monat* bleiben, bis ein Befund den Monat ohne Menge deckt — heute deckt `md_feld_nicht_erfasst` nur Einspeisung und Netzbezug, nie die PV, und die Tages-Befunde decken nur die letzten 90 Tage; ein Symbol ohne deckenden Befund verbietet die Regel (Halt der Bau-Sitzung, Entscheid des Masters offen). **Lauf 6 (19.12.2026) gebaut:** eine Lücke, die bis heute andauert, zeigt an einem abgeschlossenen Tag dasselbe wie eine Lücke mit Rückkehr — mit Zeile den Teilwert bis zur letzten Zeile, ohne Zeile «—»; die Bilanz bleibt beim Kanal, ein anderer Zähler der Bilanz behält seinen Wert, nichts füllt (`services/kanal/quellenwahl.py::endet_mit_teilwert`/`deckt`, auch in `waehle_quelle`; `services/kanal/bilanz_leser.py::_gedeckt`; der laufende Zeitraum bleibt, wie er war). Monat und Jahr aus Tagen folgen dem Tag; der Monatsabschluss geht vor. Der Hinweis «Tage mit Mengen aus den gespeicherten Stundenwerten» nennt diese Tage nicht mehr. Für die Prognose zählt ein solcher Tag nicht (HP-3). |
| **MQTT** | Gebaut in Lauf 4 (19.12.2026), Code `services/mqtt_inbound_service.py` (`_energie_stand`, `_energie_nachricht`, `energie_staende_fuer_snapshot`) und `services/mqtt_energy_history_service.py::snapshot_energy_cache`. Gleichheit mit Home Assistant nur, wo §1 sie belegt: **Nicht-Zahl** (leer, «unavailable», «unknown», nicht endlich) an einem Energie-Topic ⇒ kein Stand, wie eine Stunde ohne gültigen Zustand in Home Assistant keine Zeile hat (§1 gemessen); der Eintrag bleibt mit seinem letzten gültigen Stand für Live, Monatsabschluss und Daten-Checker, nur der Snapshot schreibt nichts; ein gültiger Stand, der vor der Nicht-Zahl einging, wird einmal zum Zeitpunkt seines Eingangs geschrieben. **Getrennter Broker** ⇒ kein Stand (Home Assistant: kein Zustand ⇒ keine Zeile; die Verbindung selbst ist eine Eigenheit von MQTT, an Home Assistant nicht gemessen). **Stummer Sender** (verbunden, keine neue Nachricht) ⇒ der letzte Stand wird weiter geschrieben, Stunde mit Änderung 0 — wie «verfügbar, kein neuer Zustand» in §1 (gemessen); keine Altersgrenze. **Rückkehr** ⇒ die ganze Menge steht an der ersten Stunde mit Stand (`core/berechnungen/ha_summe.py::ha_summe_der_periode`, §1 gelesen). Nicht gemessen: ein echter Broker; ein Publisher, der retained «unavailable» sendet. |

### HP-2 · Abgeleitete Größe mit fehlender Quelle

| | |
| --- | --- |
| **Lage** | Eine Größe wird aus mehreren Zählern gebildet (Eigenverbrauch, Hausverbrauch, Autarkie), und einem davon fehlt der Wert. |
| **Datenbank** | führt die abgeleitete Größe nicht |
| **Anzeige** | die Karten des Energie-Dashboards rechnen die fehlende Quelle als 0 (§2) |
| **eedc zeigt** | Summe über die vorhandenen Werte, als unvollständig beschriftet; Differenz und Quote «—» |
| **Grund und Entscheid** | bestehende Regel [KONZEPT-UNVOLLSTAENDIGE-WERTE.md](KONZEPT-UNVOLLSTAENDIGE-WERTE.md) §3; in die Harte Regel als Nr. 6 übernommen (freigegeben von Gernot 18.12.2026) |
| **Beschriftung** | Ein Symbol «siehe Daten-Checker» am Wert mit einer Zeile beim Überfahren bzw. Antippen gilt als «beschriftet» im Sinne von Nr. 6 (Gernot 18.12.2026 auf die Frage «Gilt ein Symbol mit einer Zeile beim Antippen als „beschriftet“ im Sinne von Regel Nr. 6?»: «ja»). Ein Hinweis zur Datenlage auf Cockpit, Komponenten, Auswertungen und Community-Reitern ist dieses Symbol, kein Satz auf der Seite — und nur dort, wo ein Befund den Fall deckt. |

### HP-3 · Tag mit Teilwert eines PV-Zählers in der Prognose

| | |
| --- | --- |
| **Lage** | Ein PV-Zähler der Anlage deckt einen abgeschlossenen Tag nicht ganz, weil eine Lücke am Rand des Tages liegt: (1) **andauernder Ausfall** — der Zähler führt am Tag Zeilen bis zu einer Stunde und danach keine mehr, bis heute; (2) **Ausfall mit Rückkehr** — der erste Tag des Ausfalls trägt nur die Zeilen bis zum Ausfall, der Tag der Rückkehr trägt an seiner ersten Zeile die ganze Menge der Lücke (Harte Regel Nr. 3). |
| **Datenbank** | die Zeilen bis zum Ausfall bzw. ab der Rückkehr, mit der Menge der Lücke an der ersten Zeile danach (§1) |
| **Anzeige** | den Teilwert des ersten Tages, die ganze Menge am Tag der Rückkehr (§2) |
| **eedc zeigt** | in jeder Sicht dasselbe wie Home Assistant — den Teilwert bzw. die Menge der Lücke am Tag der Rückkehr. **In der Prognose ist der Tag kein Vergleichstag:** Prognosegüte, Spanne, Lernfaktor und Korrekturprofil nehmen ihn nicht; ein Tag mit kurzer Lücke im Inneren, an dem der Zähler Anfang und Ende des Tages deckt, bleibt Vergleichstag. |
| **Grund** | Der Teilwert und die Menge der Lücke sind richtige Mengen des Zählers, aber keine Tagesmengen, an denen eine Tagesprognose zu messen ist: der Teilwert läge um den Rest des Tages unter jeder Prognose, die Menge der Lücke um die Tage der Lücke darüber. Die Anzeige ändert sich nicht; nur die Prognose zählt den Tag nicht. |
| **Entscheid** | (1) Gernot 19.12.2026, auf die Frage des Masters «Bist du einverstanden, dass ein Tag mit Teilwert des PV-Zählers in der Prognose nicht als Vergleichstag zählt?» (Empfehlung: ja): «Ich folge deinen Empfehlungen». (2) Gernot 19.12.2026, auf die Frage des Masters «Prognose bei einem Ausfall mit Rückkehr: Der erste Ausfalltag zeigt nur einen Teilwert, der Tag der Rückkehr trägt die ganze Menge der Lücke. … Sollen sie – wie seit heute der Tag mit Teilwert bei andauerndem Ausfall – nicht mehr als Vergleichstag zählen? Die Anzeige bleibt wie in Home Assistant.»: «Ja, kein Vergleichstag». |
| **Stand im Code** | **gebaut** (Bauform-Etappe 1, Lauf 6, 19.12.2026; Code-Stellen tragen die Kennung `HP-3`). Eine Marke, ein Ort: `services/kanal/bilanz_leser.py::randluecke` (abgeschlossener Zeitraum, Grund `GRUND_ENDET_VOR_BIS` oder `GRUND_FEINER_ALS_SPANNE`) setzt `KanalZeitraum.randluecke_kategorien` bzw. `KanalTag.randluecke_kategorien`. Leser: `services/energie_profil/kanal_stunden.py::pv_ist_je_tag` (ohne `mit_randluecke` kein Ist für den Tag, auch über `pv_ist_heute.pv_ist_gemessen_je_tag`; Leser Prognosegüte, Spanne, Lernfaktor, Nutzen der Korrektur), `services/energie_profil/pv_ist_heute.py::pv_randluecke_tage` und `pv_stunden_der_tage` (`PvStunden.randluecke_tage`), `services/korrekturprofil_aggregator.py` (überspringt die Tage). Mit `mit_randluecke=True`, weil der Wert dort als Menge gilt: Daten-Checker (Energieprofil, Monatsdaten) und die Reparatur der Tageszeilen. |

## §4 Liste «Bewusst so — kein Nebenfund»

Hier steht, was wie ein Verstoß gegen die Harte Regel aussieht und mit Gernots Entscheid keiner ist (Nr. 2 a: Ersatz für ein
Gerät **ohne zugeordneten Zähler**).

**Die Liste hat noch keinen entschiedenen Eintrag.** Kandidaten, am 18.12.2026 benannt, **nicht geprüft und nicht
entschieden** — bis zum Entscheid weder umbauen noch als Muster nehmen:

- Anteil am Anlagenwert für ein Gerät ohne eigenen Zähler (Kennzeichnung «verteilt»),
- Wert aus der Leistung für ein Gerät ohne Zähler,
- Vorschläge aus Vormonat, Vorjahr und Durchschnitt im Monatsabschluss (der Anwender wählt sie selbst aus),
- Teilwerte mit verschiedenen Endstunden an einem Tag (benannt 19.12.2026): enden die Zeilen zweier Zähler der Bilanz an
  verschiedenen Stunden, rechnen Eigenverbrauch, Autarkie und Defizit mit den Teilwerten, wie sie sind — an einer Arbeitskopie
  etwa Netzbezug 0 neben einem Defizit von 4,07 kWh und Autarkie 100 %. Dasselbe gilt seit Lauf 1 (18.12.2026) an einer Lücke
  mit Rückkehr. Gebaut ist nichts dafür; Entscheid Gernot offen.

## §5 Wo der Code die Regel noch nicht einhält

Arbeitsvorrat, kein Muster. Gemessen an Arbeitskopien am 18.12.2026 (Konzept «Tagesebene»); gebaut wird nach einem Bauplan
mit Reichweite ([CLAUDE.md](../CLAUDE.md) «Reichweite im Konzept»).

| Stelle | Was eedc heute zeigt | Was die Regel verlangt |
| --- | --- | --- |
| Tag, Monat, Jahr an Einspeisung und Netzbezug, wenn die Quelle im Zeitraum keine Zeile führt (Regel «Lückentag wie HA», `services/kanal/bilanz_leser.py`) | bis 18.12.2026: 0,0 — **gebaut** in Etappe 1, Lauf 1 (Tag und Monat aus Tagen «—», Jahr mit Hinweis; siehe HP-1 «Stand im Code») | «—» (HP-1) |
| Tagesebene an Speicher, PV je Gerät und Balkonkraftwerk, wenn Home Assistant eine Zeile mit Änderung 0 führt | bis 18.12.2026: «—» — **gebaut** in Etappe 1, Lauf 2 (Marken `TagesBilanz.speicher_*_erfasst`, `energie.pv_anlage_gemessen_kwh`/`bkw_gemessen_summe_kwh`, `erzeuger_kwh_je_investition` behält die 0; Monat aus Tagen und Monats-Fakten tragen die Marken) | 0 (Nr. 2 c) |
| Tagesebene PV je Gerät: der Zähler führt 0, der Leistungspfad liefert eine Menge | bis 18.12.2026: die Menge aus der Leistung — **gebaut** in Etappe 1, Lauf 2 (`tage_werte._tageszeile`: eine 0 mit Schlüssel ist ein Wert, der Rückfall greift nicht) | 0 aus dem Zähler (Nr. 4) |
| Abgeleitete Größen aus einer 0: Vollzyklen und Auslastung des Speichers, Überschuss und Defizit des Tages, Kompressor-Starts und Betriebsstunden der Wärmepumpe, Monatswerte des Geräte-Connectors | bis 18.12.2026: «—» bzw. Gerät weggelassen — **gebaut** in Etappe 1, Lauf 3 (`core/berechnungen/speicher.py::vollzyklen`/`auslastung_prozent`: 0 ⇒ 0, ohne Wert `None`; Leser über `monats_fakten.speicher_entladung_der_fakten`; `aggregator.TagesAkkumulator` schreibt die gerechnete 0, `kanal_stunden._ueberschuss_defizit` liefert sie an Kanal-Tagen; `tage_werte_zusatz.wp_zaehler_tagessumme`; `api/routes/connector.py` Werte ≥ 0) | 0 (Nr. 2 c, Nr. 6) |
| Abgeleitete Größen ohne Wert: PV-Strings je Monat (IST, Abweichung, Performance Ratio, saisonales Mittel), mittlere Autarkie in `/cockpit/nachhaltigkeit` | bis 18.12.2026: 0 kWh und −100 % bzw. 0 % — **gebaut** in Etappe 1, Lauf 3 (`core/berechnungen/monatsfenster.py::soll_ist_monat`, `api/routes/cockpit/pv_strings.py`: Feld `monatsverlauf`, Modelle mit `Optional`; `nachhaltigkeit.py`) | «—» (Nr. 2 b, Nr. 6) |
| Tageszeilen des Bestands an Überschuss und Defizit (`kanal_stunden.ueberschuss_defizit_der_tage`, Zweig ohne Kanal-Tag) und der zweite Schreiber `services/kanal/umgelegte_tage_bilden.py::_summe` | bis 19.12.2026: eine vor Lauf 3 gerechnete 0 stand leer und wurde «—» gezeigt — **gebaut** in Etappe 1, Lauf 4 (Entscheid des Masters, Option a): ist die Tageszeile leer und führen die Stundenzeilen des Tages die Größe mit Wert und Summe 0, zeigt die Lesestelle 0 (`kanal_stunden._leere_tageszeile_mit_null_der_stunden`); in jedem anderen Fall bleibt die Tageszeile, wie sie gespeichert ist — auch leer bei Stunden mit Summe über 0 (kein Nachtragen aus den Stunden). `_summe` schreibt eine gerechnete 0 als 0 | 0 nur, wo die Rechnung 0 ergibt (Nr. 2 c) |
| Speicher-Hub, Monatsreihe (`api/routes/investitionen/dashboard_speicher.py`) | bis 19.12.2026: ein Monat ohne Entladungswert trug 0 kWh und 0 Vollzyklen — **gebaut** in Etappe 1, Lauf 4: ohne Schlüssel in der Zeile des Monats kein Wert (Lücke im Verlauf, «—» in der Tabelle), eine gespeicherte 0 bleibt 0; Kopf und Jahresbilanz summieren die Monate mit Wert, ohne einen davon kein Wert (auch kein Verlust). **Lauf 5 (19.12.2026) gebaut:** die Ladung folgt derselben Regel wie die Entladung (ohne Schlüssel kein Wert, eine 0 bleibt 0); trägt eine Zeile keine Ladung oder keine Entladung, zeigen die Differenzen und Quoten des Kopfs keinen Wert — Wirkungsgrad, Verlust, Zyklen je Monat, PV-Ladung (bei fehlender Ladung) — und die Jahresbilanz keinen Verlust für das Jahr (Fall HP-2); ein Fenster des Effizienz-Verlaufs mit einem Monat ohne Wert hat keinen Wert (`core/berechnungen/speicher.py::gleitende_effizienz`). Die Ersparnis in Euro rechnet unverändert (offen, unten) | kein Wert («—») für den Monat (Nr. 2 b); Differenz und Quote «—» (Nr. 6) |
| Speicher-Hub, Ersparnis in Euro (`dashboard_speicher.py`: Wirkungsgrad aus den Teilsummen, `_tep_kpis`) und Wirkungsgrad aus dem Bestand (`aggregiere_speicher_ist`, Monate ohne Wert mit `or 0`) | rechnen mit den Teilsummen, auch wenn einer Zeile Ladung oder Entladung fehlt (gelesen 19.12.2026, an Arbeitskopien nicht gezählt) | Differenz und Quote mit fehlendem Eingang «—» (Nr. 6) — eigener Bau |
| PV-Strings, Jahreswert eines Strings ohne einen Monat mit Wert (`pv_strings._string_im_jahr`, `ist_jahr_kwh`) | bis 19.12.2026: 0 kWh — **gebaut** in Etappe 1, Lauf 4: kein Jahreswert, keine Abweichung, kein spezifischer Ertrag (Layer `soll_ist_monat`); die Anlagen-Summe zählt die Strings mit Wert. **Lauf 5 (19.12.2026) gebaut:** trägt kein String einen Wert, hat die Anlagen-Summe keinen Wert und keine Abweichung (`get_pv_strings`, `ist_gesamt_kwh`/`abweichung_gesamt_kwh` optional, Layer `soll_ist_monat`); die Oberfläche zeigt «—». **Lauf 6 (19.12.2026) gebaut:** die Laufzeit-Antwort folgt derselben Regel — ein String ohne ein Jahr mit Wert hat kein IST, keine Abweichung, keine Performance Ratio und keinen spezifischen Ertrag, die Anlagen-Summe zählt die Strings mit Wert, ohne einen davon kein Wert (`get_pv_strings_gesamtlaufzeit`, `_string_gesamtlaufzeit`, `_string_jahreswert`); im Mehrjahres-Diagramm ist ein String ohne Performance Ratio eine Lücke (`PvStringsTeile.tsx`) | kein Wert («—») (Nr. 2 b, Nr. 6) |
| Tageswert von Überschuss und Defizit (`core/berechnungen/tagesbilanz.py::bilanz_aus_stundenrows`, `aggregator.TagesAkkumulator`) | die Summe über die Stunden mit PV **und** Verbrauch, auch wenn nur eine Stunde beide trägt; die Tageszeile trägt keine Marke «unvollständig» (gelesen nach Lauf 3, bleibt) | Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) — eigener Bau |
| Geräte-Connector, negative Differenz (`api/routes/connector.py`, Werte `>= 0`) | eine negative Differenz der Monatsstände entfällt ohne Hinweis (gelesen nach Lauf 3, bleibt) | Reset-Regel wie Home Assistant (§1) — eigene Etappe «Randpunkte und Reset» |
| Betriebsstunden über mehrere Wärmepumpen (WK-7) | die Summe über mehrere Wärmepumpen ist nicht gegen die Regel gelesen (bleibt) | Summe über die vorhandenen Werte (Nr. 6) — eigener Bau |
| Lücke, die bis heute andauert (`services/kanal/lesen.py`, Grund `GRUND_ENDET_VOR_BIS` ⇒ nicht gedeckt) | bis 19.12.2026: die Tage der Bilanz fielen auf die Tageszeile des Bestands zurück, bis der Zähler wieder lieferte — **gebaut** in Etappe 1, Lauf 6 (`quellenwahl.endet_mit_teilwert`/`deckt`, `bilanz_leser._gedeckt`; siehe HP-1 «Stand im Code»): ein abgeschlossener Tag mit Zeile zeigt den Teilwert, ohne Zeile «—», die Bilanz bleibt beim Kanal; Monat und Jahr aus Tagen folgen | «—» ab dem ersten abgeschlossenen Tag ohne Zeile (HP-1) |
| Tag, an dem ein Feld mit der Zuordnung «Keine» endet (Grenze im Tag; `services/kanal/regel_null.py`, `services/kanal/lesen.py::_vor_der_grenze_ohne_zeile`) | bis 19.12.2026: der Tag nahm die Menge aus den Zählerständen des Bestands; mit der Regel «andauernde Lücke» hätten die gedachten Zeilen der Regel-Null 0,0 ergeben — **gebaut** in Etappe 1, Lauf 6: führt der Zähler im Tag vor der Grenze eine Zeile, zeigt der Tag die Menge bis zur Grenze; führt er keine, ist der Tag gedeckt ohne Wert («—»); eine 0 entsteht nie allein aus gedachten Zeilen (an sechs Arbeitskopien kein Fall, gezählt 19.12.2026) | «—» ohne Zeile, Menge bis zur Grenze mit Zeile (Nr. 2 b, Nr. 4) |
| Bester und schlechtester Tag, Tagesmittel (PDF-Monatsbericht, `energie-profil/monat`) | zählen einen Tag mit Lücke am Rand (erster Ausfalltag, Tag der Rückkehr) mit seinem Teilwert mit (gelesen 19.12.2026) | Entscheid Gernot offen — nichts gebaut |
| Laufender Tag, PV-Zähler ohne Stundenwert (`services/prognose_kanon.py:947` `ist_p.tageswert_kwh or 0.0`; `api/routes/ha_export/anlage_steuerung.py:739/764`, ohne Messgrenze die Uhr) | 0 kWh «bis jetzt» im Kanon; der Export-Sensor «Prognose-Abweichung heute» steht ab der ersten Sonnenstunde auf −100 %, wenn es der einzige PV-Zähler ist | kein Wert («—»), keine Abweichung (Nr. 2 b) |
| Rückfall auf den Leistungspfad am Tag (A2, `tage_werte._nur_ohne_zaehler`, `serien._geraete_mit_zaehler_am_kanal_tag`) | gesperrt nur an Kanal-Tagen; an einem Tag des Bestands fällt auch ein Gerät mit Zähler auf die Leistung zurück | kein Rückfall für ein Gerät mit Zähler (Nr. 4) |
| Tag des Bestands (ohne Kanal-Tag) am Speicher, Tageszeile mit Σ 0 einer Richtung (`tage_werte._energie_spalten`; die Marke `TagesBilanz.speicher_*_erfasst` setzt nur die Kanal-Komposition `core/berechnungen/bilanz_zeitraum.py`) | «—» (nach Lauf 2 gelesen, an sechs Arbeitskopien nicht gezählt) | 0 (Nr. 2 c) |
| Cockpit → Tag, Tageswerte je Gerät an Sonstiges (`services/energie_profil/kanal_stunden.py::tages_eingaenge`, gelesen von `api/routes/energie_profil/tag.py`: nur die Wärmepumpe mischt über `mische_sonstiges`) | an einem Kanal-Tag bleibt im Eingang `tz_komp` der Wert der Tageszeile des Bestands für einen Sonstiges-Schlüssel ohne Kanal-Wert stehen; heute liest `tag-detail` aus `tz_komp` nur die Wärmepumpe, eine sichtbare Zahl entsteht daraus nicht (gelesen; an sechs Arbeitskopien kein Fall) | kein Wert, kein Füllen aus dem Bestand (Nr. 2 b, Nr. 4) |
| Eigene Zählerstände im Tagesdetail (`services/energie_profil/kanal_tagesdetail.py::detail_aus_kanaelen`) | mischt je Ausgabe-Schlüssel, nicht je Gerät: führen zwei Geräte denselben Schlüssel und hat eines keinen Kanal, entfällt der Schlüssel ganz, auch mit dem Wert des anderen (gelesen; an sechs Arbeitskopien nicht gesucht) | je Gerät: Wert mit Zeile, «—» ohne Zeile (Nr. 2) |
| Prognose-Vergleich, «verbleibend» je Quelle (`api/routes/prognosen.py::_eintraege_zu_array`, Aufrufer `_verbleibend`) | ein Stunden-Slot ohne Wert im Prognose-Profil geht als 0 in «Ist bisher + Σ Prognose nach der Messgrenze» ein; Leser `components/prognose/PrognoseVergleichTeile.tsx` (Unterzeile «verbleibend»). Die Umwandlung läuft auf den Prognose-Profilen, nicht auf den Ist-Stunden; ob ein Profil-Slot je ohne Wert ist, ist nicht gemessen (gelesen 19.12.2026) | Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) |
| Wärmepumpe, Ersparnis je Monat in der Komponenten-Zeitreihe (`api/routes/cockpit/komponenten.py`: `wp_ersparnis_monat(…) or 0.0`, Feld `KomponentenMonat.wp_ersparnis_euro`) und Summe in der Übersicht (`api/routes/cockpit/uebersicht.py`: `sum(wp_ersparnis_monat(…) or 0.0 …)`) | ein Monat ohne Wert trägt 0 € bzw. geht als 0 in die Summe, ohne Kennzeichnung «unvollständig»; in der Oberfläche liest die Zeitreihe `AuswertungenFinanzenV4`, eine Anzeige des Monatsfelds ist am Code nicht gefunden (gelesen 19.12.2026) | kein Wert für den Monat (Nr. 2 b); Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) |
| MQTT, Live-Topics mit Nicht-Zahl (`services/mqtt_inbound_service.py::_wert_aus_payload`) | «nan» oder «inf» an einem Live-Topic wird ohne Prüfung auf Endlichkeit als Zahl übernommen und geht in den Live-Wert und den gleitenden Mittelwert ein; die Energie-Topics prüfen seit Lauf 4 (`_energie_stand`) (gelesen 19.12.2026) | kein Wert, wie eine Nicht-Zahl an einem Energie-Topic (HP-1 «MQTT») |
| MQTT, retained Anfangswert 0 an einem Energie-Topic | ein Publisher, der beim Start retained «0» sendet, setzt den Stand auf 0; die nächste gültige Nachricht wäre dann ein Reset im Sinne von §1 (nicht gemessen, gehört ins Lab) | Stand wie die Quelle; Reset-Regel wie Home Assistant (§1) — eigene Etappe «Randpunkte und Reset» |
| Lücke, die bis heute andauert, in *Cockpit → Tag* | bis 19.12.2026: die Tagesroute führte für die Tage der andauernden Lücke keine Zeile — die Sicht zeigte «keine Daten für diesen Tag» samt Grund, ohne Symbol «siehe Daten-Checker» — **gebaut** in Etappe 1, Lauf 6: die Tage stehen als Zeilen, ohne Wert «—» mit Symbol, wenn der Befund den Tag nennt; eine Zeile ganz ohne Wert trägt keine Herkunft des Speicher-Wirkungsgrads (`tage_werte._zeile_ohne_wert`) | «—» am Wert mit Symbol, wenn der Befund den Tag nennt |
| Symbol «siehe Daten-Checker» in *Cockpit → Monat* und *Cockpit → Jahr* | der Grund-Text und der Satz «… ohne Menge» stehen als Satz auf der Seite (HP-1 «Stand im Code»); 385 Monatsfelder an sechs Arbeitskopien tragen den Grund-Text, nur 18 davon deckt ein Befund (`md_feld_nicht_erfasst`, nur Einspeisung und Netzbezug) (gemessen 19.12.2026) | Symbol am Wert, nur wo ein Befund den Fall deckt (HP-2 «Beschriftung») — braucht erst einen Befund für den Monat ohne Menge |
| Schreiber der Nacht an einem Tag, dessen Ende der Spiegel noch nicht führt: die Tageszeilen-Felder `performance_ratio`, `einspeisung_neg_preis_kwh`, `emob_ladung_*_abgeleitet_kwh` (`services/energie_profil/aggregator.py`, Lauf 02:15 für den Vortag) und das Korrekturprofil (Lauf 02:30) | fehlen dem Kanal-Spiegel zu diesem Zeitpunkt die letzten Stunden des Vortags (Statistik von Home Assistant verspätet), ist der Vortag eine Lücke, die bis heute andauert: die drei Felder werden aus dem Teilwert geschrieben und stehen so bis zum Nachzug (Archiv-Nachzug am sechsten Tag oder Reparatur); das Korrekturprofil nimmt den Tag nicht (HP-3) und nimmt ihn in einer späteren Nacht auf. Vor Lauf 6 entstand derselbe Fall aus der ebenfalls unvollständigen Tageszeile (gelesen 19.12.2026; hingenommen, Entscheid des Masters) | der Wert eines Tages ist die Menge, die Home Assistant für ihn führt — möglicher Bau: ein Nachtrag des Spiegels stößt die Tagesaggregation für den Tag neu an |
| Leser, die einen Zeitraum nur als gedeckt nehmen, wenn der Zähler ihn ganz deckt (`.voll`; seit Lauf 6 nicht mit der Regel «andauernde Lücke» vereinheitlicht): `services/kanal/feld_leser.py` (Tagesdetail des Snapshot-Aggregators; Deckung für den Daten-Checker «Datenquelle Monatswert»; Monatsabschluss-Vorschlag im laufenden Monat), `services/kanal/bilanz_leser.py` (`_kanal_kalendermonate`: «Aus HA laden», Import-Vorschau, Sammelimport, Monatsabschluss-Vorschlag; `tagesdeltas`: Prüfung «PV-Zähler steht»), `services/kanal/preis_leser.py` (Preise und Quotienten je Tag), `services/kanal/netzanteil_leser.py` (Netzanteil des Tarifs), `services/kanal/bilanz_adapter.py` (Prüfwerkzeug) | an einem Zeitraum mit einer Lücke, die bis heute andauert, nehmen sie den Kanal nicht: ein Schreiber schreibt nichts aus dem Teilwert, ein Vorschlag des Monatsabschlusses entsteht erst nach Bestätigung durch den Anwender, die Preis- und Netzanteil-Leser nehmen den Tag nicht (gelesen 19.12.2026, an Arbeitskopien nicht gezählt; bewusst nicht geändert, Entscheid des Masters) | je Stelle zu entscheiden: der Wert eines Zeitraums ist die Menge, die Home Assistant führt; ein Schreiber ohne Bestätigung des Anwenders schreibt keinen Teilwert |
| Wärmepumpen-Gruppe, wenn ein abgeleiteter Kanal (Strom je Betriebsart) erst im Lauf des Zeitraums beginnt (`services/kanal/wp_leser.py`, Grund `GRUND_BEGINNT_NACH_VON`) | die ganze Gruppe fällt auf die Tageszeile des Bestands zurück — an einer Arbeitskopie der Strom der Wärmepumpe eines Tages aus dem Bestand (gelesen und gemessen 19.12.2026) | je Zähler: Wert mit Zeile, kein Füllen aus dem Bestand (Nr. 2, Nr. 4) — eigener Bau |
| Zähler ohne Nachtzeilen (meldet nachts keinen Stand) | der Vortag steht bis zur ersten Zeile des Morgens als Lücke, die bis heute andauert: die Anzeige zeigt den Wert bis zur letzten Zeile wie Home Assistant, die Prognose nimmt den Tag bis dahin nicht (HP-3) — das Korrekturprofil der Nacht nimmt ihn eine Nacht später auf, das Ist des Vortags im Export-Sensor der Prognosegüte steht bis zur Morgenzeile ohne Wert (gelesen und am Test 19.12.2026) | Menge wie Home Assistant (Nr. 1); ein Tag ohne Ende ist für die Prognose kein Vergleichstag (HP-3) |
| Spiegel hinter Home Assistant (die Statistik von Home Assistant führt die letzten Stunden eines abgeschlossenen Tages, der Kanal-Spiegel noch nicht) | eedc zeigt bis zum Nachzug den Teilwert bzw. «—», wo Home Assistant schon einen Wert führt; der Befund «Zähler ohne Tageswerte» sagt dann, die Quelle führe keine Zeile (gelesen und am Test 19.12.2026) | Menge wie Home Assistant (Nr. 1) — hängt am Nachtrag des Spiegels (Zeile «Schreiber der Nacht» oben) |

## §6 Offen

- Randpunkte (Harte Regel Nr. 5): die Anker-Regel ist im Code von eedc je Quelle (HA-Statistik, MQTT-Inbound,
  Geräte-Connector) noch nicht gegen §1 gelesen.
- Die Karten des Energie-Dashboards (§2) sind nur am Quelltext gelesen, nicht im Browser gesehen.
- Ein Fall mit Zuwachs während des Ausfalls ist nicht gemessen (im Messfall stand der Zähler); ein ganzer Tag oder Monat
  ohne Zeilen ist an der Abfrage nicht gemessen, nur gelesen.
- Bestandsaufnahme: welche Stellen heute füllen, verteilen oder ersetzen — erster Schritt vor dem Bauplan.
