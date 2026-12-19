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
| **Stand im Code** | **gebaut an der Tagesebene** (Bauform-Etappe 1, Lauf 1, 18.12.2026; Code-Stellen tragen die Kennung `HP-1`): `services/kanal/lesen.py` (`Zeitraum.traegt_zeile`), `services/kanal/bilanz_leser.py` (`gedeckt_mit_wert`, `_traeger_mit_zeile`), `core/berechnungen/bilanz_zeitraum.py` (`leer_ist_zeitraum`), `services/kanal/geraete_leser.py` (`GruppeZeitraum.ohne_wert`), `services/kanal/wp_leser.py`, `services/energie_profil/kanal_stunden.py` (`_tages_delta`, `pv_ist_je_tag`), `services/energie_profil/tage_werte.py` (Einspeiseerlös ohne Einspeisung, kein Leistungspfad für ein Gerät mit Zähler, nur an Kanal-Tagen), `api/routes/energie_profil/tag.py` (`_emob_ohne_rueckfall`: die Ladung des Tages im Block «E-Mobilität» fällt für ein Gerät mit Zähler nicht auf die Leistung zurück), `services/jahres_aggregat.py` (`hinweis_ohne_wert`), Frontend Tagesleiste und Sonstiges des Tages. **Lauf 2 (18.12.2026) gebaut:** PV-Zähler ohne Zeile, während andere Zähler der Bilanz Zeilen führen (`kanal_stunden._MitZielen.pv_mit_wert`, Leser `pv_ist_je_tag`); drei Lesestellen, an denen ein anderer Weg den fehlenden Wert eines zugeordneten Zählers füllen konnte — die Tageszeile des Bestands (`stunden_leser.GeraeteTageswerte.ohne_wert`, `kanal_stunden.mische_sonstiges`; Leser `komponenten_der_tage`, `waerme_verlauf`, `modus_split_monat` und die Wärmepumpe in *Cockpit → Tag*), die eigenen Zählerstände im Tagesdetail (`kanal_tagesdetail.detail_aus_kanaelen`) und am laufenden Tag die Live-Ladung in der Karte «Heute» der E-Mobilität (`EmobHeuteZeile.zaehler_ohne_zeile`, `UeberblickKarteEmob.tsx`). **Lauf 4 (19.12.2026) gebaut:** der Daten-Checker nennt den Ausfall auch außerhalb der PV — Befund `zaehler_ohne_tageswerte` (`services/daten_checker/zaehler_luecke.py`: Netzbezug, Einspeisung, Speicher, Wallbox, Wärmepumpe, Sonstiges; ein abgeschlossener Tag der letzten 90 Tage ganz ohne Zeile nach der ersten Zeile des Zählers; Deckung je Tag und Zähler `lade_deckung`/`ZaehlerDeckung.deckt`); PV nennt weiter `pv_zaehler_ohne_stundenwerte`. Der MQTT-Schreiber folgt derselben Logik wie die Statistik von Home Assistant (unten «MQTT»). **Lauf 5 (19.12.2026) gebaut, erste Stufe:** in *Cockpit → Tag* steht an «PV-Erzeugung», «Einspeisung» und «Netzbezug» ohne Wert das Symbol «siehe Daten-Checker», wenn der Befund den Tag nennt — dieselbe Funktion entscheidet beides (`services/daten_checker/verweis.py::setze_tages_verweise` über `zaehler_luecke.lade_deckung`/`ZaehlerDeckung.deckt` und `pv_zaehler_luecke.lade_pv_deckung`; Feld `TagWerteResponse.verweise`, Baustein `frontend/src/components/ui/BefundVerweis.tsx`). **Nicht ersetzt:** der Satz in *Cockpit → Jahr* (`hinweis_ohne_wert`) und der Grund-Text in *Cockpit → Monat* bleiben, bis ein Befund den Monat ohne Menge deckt — heute deckt `md_feld_nicht_erfasst` nur Einspeisung und Netzbezug, nie die PV, und die Tages-Befunde decken nur die letzten 90 Tage; ein Symbol ohne deckenden Befund verbietet die Regel (Halt der Bau-Sitzung, Entscheid des Masters offen). Offen (gelesen 19.12.2026): eine Lücke, die bis heute andauert, ist am Tag nicht «gedeckt» (`lesen.GRUND_ENDET_VOR_BIS`) — die Tage der Bilanz fallen dort auf die Tageszeile des Bestands zurück (und stehen, wenn sie gespeicherte Stundenwerte tragen, im Hinweis «Tage mit Mengen aus den gespeicherten Stundenwerten»); erst wenn der Zähler wieder liefert, zeigen sie «—» (§5). |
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

## §4 Liste «Bewusst so — kein Nebenfund»

Hier steht, was wie ein Verstoß gegen die Harte Regel aussieht und mit Gernots Entscheid keiner ist (Nr. 2 a: Ersatz für ein
Gerät **ohne zugeordneten Zähler**).

**Die Liste hat noch keinen entschiedenen Eintrag.** Kandidaten, am 18.12.2026 benannt, **nicht geprüft und nicht
entschieden** — bis zum Entscheid weder umbauen noch als Muster nehmen:

- Anteil am Anlagenwert für ein Gerät ohne eigenen Zähler (Kennzeichnung «verteilt»),
- Wert aus der Leistung für ein Gerät ohne Zähler,
- Vorschläge aus Vormonat, Vorjahr und Durchschnitt im Monatsabschluss (der Anwender wählt sie selbst aus).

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
| PV-Strings, Jahreswert eines Strings ohne einen Monat mit Wert (`pv_strings._string_im_jahr`, `ist_jahr_kwh`) | bis 19.12.2026: 0 kWh — **gebaut** in Etappe 1, Lauf 4: kein Jahreswert, keine Abweichung, kein spezifischer Ertrag (Layer `soll_ist_monat`); die Anlagen-Summe zählt die Strings mit Wert. **Lauf 5 (19.12.2026) gebaut:** trägt kein String einen Wert, hat die Anlagen-Summe keinen Wert und keine Abweichung (`get_pv_strings`, `ist_gesamt_kwh`/`abweichung_gesamt_kwh` optional, Layer `soll_ist_monat`); die Oberfläche zeigt «—» | kein Wert («—») (Nr. 2 b, Nr. 6) |
| Tageswert von Überschuss und Defizit (`core/berechnungen/tagesbilanz.py::bilanz_aus_stundenrows`, `aggregator.TagesAkkumulator`) | die Summe über die Stunden mit PV **und** Verbrauch, auch wenn nur eine Stunde beide trägt; die Tageszeile trägt keine Marke «unvollständig» (gelesen nach Lauf 3, bleibt) | Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) — eigener Bau |
| Geräte-Connector, negative Differenz (`api/routes/connector.py`, Werte `>= 0`) | eine negative Differenz der Monatsstände entfällt ohne Hinweis (gelesen nach Lauf 3, bleibt) | Reset-Regel wie Home Assistant (§1) — eigene Etappe «Randpunkte und Reset» |
| Betriebsstunden über mehrere Wärmepumpen (WK-7) | die Summe über mehrere Wärmepumpen ist nicht gegen die Regel gelesen (bleibt) | Summe über die vorhandenen Werte (Nr. 6) — eigener Bau |
| Lücke, die bis heute andauert (`services/kanal/lesen.py`, Grund `GRUND_ENDET_VOR_BIS` ⇒ nicht gedeckt) | die Tage der Bilanz fallen auf die Tageszeile des Bestands zurück, bis der Zähler wieder liefert (gelesen 19.12.2026, an Arbeitskopien nicht gezählt); der Daten-Checker nennt die Tage (`zaehler_ohne_tageswerte`, `pv_zaehler_ohne_stundenwerte`) | «—» ab dem ersten abgeschlossenen Tag ohne Zeile (HP-1) |
| Laufender Tag, PV-Zähler ohne Stundenwert (`services/prognose_kanon.py:947` `ist_p.tageswert_kwh or 0.0`; `api/routes/ha_export/anlage_steuerung.py:739/764`, ohne Messgrenze die Uhr) | 0 kWh «bis jetzt» im Kanon; der Export-Sensor «Prognose-Abweichung heute» steht ab der ersten Sonnenstunde auf −100 %, wenn es der einzige PV-Zähler ist | kein Wert («—»), keine Abweichung (Nr. 2 b) |
| Rückfall auf den Leistungspfad am Tag (A2, `tage_werte._nur_ohne_zaehler`, `serien._geraete_mit_zaehler_am_kanal_tag`) | gesperrt nur an Kanal-Tagen; an einem Tag des Bestands fällt auch ein Gerät mit Zähler auf die Leistung zurück | kein Rückfall für ein Gerät mit Zähler (Nr. 4) |
| Tag des Bestands (ohne Kanal-Tag) am Speicher, Tageszeile mit Σ 0 einer Richtung (`tage_werte._energie_spalten`; die Marke `TagesBilanz.speicher_*_erfasst` setzt nur die Kanal-Komposition `core/berechnungen/bilanz_zeitraum.py`) | «—» (nach Lauf 2 gelesen, an sechs Arbeitskopien nicht gezählt) | 0 (Nr. 2 c) |
| Cockpit → Tag, Tageswerte je Gerät an Sonstiges (`services/energie_profil/kanal_stunden.py::tages_eingaenge`, gelesen von `api/routes/energie_profil/tag.py`: nur die Wärmepumpe mischt über `mische_sonstiges`) | an einem Kanal-Tag bleibt im Eingang `tz_komp` der Wert der Tageszeile des Bestands für einen Sonstiges-Schlüssel ohne Kanal-Wert stehen; heute liest `tag-detail` aus `tz_komp` nur die Wärmepumpe, eine sichtbare Zahl entsteht daraus nicht (gelesen; an sechs Arbeitskopien kein Fall) | kein Wert, kein Füllen aus dem Bestand (Nr. 2 b, Nr. 4) |
| Eigene Zählerstände im Tagesdetail (`services/energie_profil/kanal_tagesdetail.py::detail_aus_kanaelen`) | mischt je Ausgabe-Schlüssel, nicht je Gerät: führen zwei Geräte denselben Schlüssel und hat eines keinen Kanal, entfällt der Schlüssel ganz, auch mit dem Wert des anderen (gelesen; an sechs Arbeitskopien nicht gesucht) | je Gerät: Wert mit Zeile, «—» ohne Zeile (Nr. 2) |
| Prognose-Vergleich, «verbleibend» je Quelle (`api/routes/prognosen.py::_eintraege_zu_array`, Aufrufer `_verbleibend`) | ein Stunden-Slot ohne Wert im Prognose-Profil geht als 0 in «Ist bisher + Σ Prognose nach der Messgrenze» ein; Leser `components/prognose/PrognoseVergleichTeile.tsx` (Unterzeile «verbleibend»). Die Umwandlung läuft auf den Prognose-Profilen, nicht auf den Ist-Stunden; ob ein Profil-Slot je ohne Wert ist, ist nicht gemessen (gelesen 19.12.2026) | Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) |
| Wärmepumpe, Ersparnis je Monat in der Komponenten-Zeitreihe (`api/routes/cockpit/komponenten.py`: `wp_ersparnis_monat(…) or 0.0`, Feld `KomponentenMonat.wp_ersparnis_euro`) und Summe in der Übersicht (`api/routes/cockpit/uebersicht.py`: `sum(wp_ersparnis_monat(…) or 0.0 …)`) | ein Monat ohne Wert trägt 0 € bzw. geht als 0 in die Summe, ohne Kennzeichnung «unvollständig»; in der Oberfläche liest die Zeitreihe `AuswertungenFinanzenV4`, eine Anzeige des Monatsfelds ist am Code nicht gefunden (gelesen 19.12.2026) | kein Wert für den Monat (Nr. 2 b); Summe über die vorhandenen Werte, als unvollständig beschriftet (Nr. 6) |
| MQTT, Live-Topics mit Nicht-Zahl (`services/mqtt_inbound_service.py::_wert_aus_payload`) | «nan» oder «inf» an einem Live-Topic wird ohne Prüfung auf Endlichkeit als Zahl übernommen und geht in den Live-Wert und den gleitenden Mittelwert ein; die Energie-Topics prüfen seit Lauf 4 (`_energie_stand`) (gelesen 19.12.2026) | kein Wert, wie eine Nicht-Zahl an einem Energie-Topic (HP-1 «MQTT») |
| MQTT, retained Anfangswert 0 an einem Energie-Topic | ein Publisher, der beim Start retained «0» sendet, setzt den Stand auf 0; die nächste gültige Nachricht wäre dann ein Reset im Sinne von §1 (nicht gemessen, gehört ins Lab) | Stand wie die Quelle; Reset-Regel wie Home Assistant (§1) — eigene Etappe «Randpunkte und Reset» |
| Lücke, die bis heute andauert, in *Cockpit → Tag* | die Tagesroute führt für die Tage der andauernden Lücke keine Zeile — die Sicht zeigt «keine Daten für diesen Tag» samt Grund, ohne Symbol «siehe Daten-Checker» (gemessen am Test 19.12.2026); hängt am Bau der Zeile «Lücke, die bis heute andauert» oben | «—» am Wert mit Symbol, wenn der Befund den Tag nennt |
| Symbol «siehe Daten-Checker» in *Cockpit → Monat* und *Cockpit → Jahr* | der Grund-Text und der Satz «… ohne Menge» stehen als Satz auf der Seite (HP-1 «Stand im Code»); 385 Monatsfelder an sechs Arbeitskopien tragen den Grund-Text, nur 18 davon deckt ein Befund (`md_feld_nicht_erfasst`, nur Einspeisung und Netzbezug) (gemessen 19.12.2026) | Symbol am Wert, nur wo ein Befund den Fall deckt (HP-2 «Beschriftung») — braucht erst einen Befund für den Monat ohne Menge |

## §6 Offen

- Randpunkte (Harte Regel Nr. 5): die Anker-Regel ist im Code von eedc je Quelle (HA-Statistik, MQTT-Inbound,
  Geräte-Connector) noch nicht gegen §1 gelesen.
- Die Karten des Energie-Dashboards (§2) sind nur am Quelltext gelesen, nicht im Browser gesehen.
- Ein Fall mit Zuwachs während des Ausfalls ist nicht gemessen (im Messfall stand der Zähler); ein ganzer Tag oder Monat
  ohne Zeilen ist an der Abfrage nicht gemessen, nur gelesen.
- Bestandsaufnahme: welche Stellen heute füllen, verteilen oder ersetzen — erster Schritt vor dem Bauplan.
