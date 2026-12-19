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
| **Stand im Code** | **gebaut an der Tagesebene** (Bauform-Etappe 1, Lauf 1, 18.12.2026; Code-Stellen tragen die Kennung `HP-1`): `services/kanal/lesen.py` (`Zeitraum.traegt_zeile`), `services/kanal/bilanz_leser.py` (`gedeckt_mit_wert`, `_traeger_mit_zeile`), `core/berechnungen/bilanz_zeitraum.py` (`leer_ist_zeitraum`), `services/kanal/geraete_leser.py` (`GruppeZeitraum.ohne_wert`), `services/kanal/wp_leser.py`, `services/energie_profil/kanal_stunden.py` (`_tages_delta`, `pv_ist_je_tag`), `services/energie_profil/tage_werte.py` (Einspeiseerlös ohne Einspeisung, kein Leistungspfad für ein Gerät mit Zähler, nur an Kanal-Tagen), `api/routes/energie_profil/tag.py` (`_emob_ohne_rueckfall`: die Ladung des Tages im Block «E-Mobilität» fällt für ein Gerät mit Zähler nicht auf die Leistung zurück), `services/jahres_aggregat.py` (`hinweis_ohne_wert`), Frontend Tagesleiste und Sonstiges des Tages. **Lauf 2 (18.12.2026) gebaut:** PV-Zähler ohne Zeile, während andere Zähler der Bilanz Zeilen führen (`kanal_stunden._MitZielen.pv_mit_wert`, Leser `pv_ist_je_tag`); drei Lesestellen, an denen ein anderer Weg den fehlenden Wert eines zugeordneten Zählers füllen konnte — die Tageszeile des Bestands (`stunden_leser.GeraeteTageswerte.ohne_wert`, `kanal_stunden.mische_sonstiges`; Leser `komponenten_der_tage`, `waerme_verlauf`, `modus_split_monat` und die Wärmepumpe in *Cockpit → Tag*), die eigenen Zählerstände im Tagesdetail (`kanal_tagesdetail.detail_aus_kanaelen`) und am laufenden Tag die Live-Ladung in der Karte «Heute» der E-Mobilität (`EmobHeuteZeile.zaehler_ohne_zeile`, `UeberblickKarteEmob.tsx`). Offen: ein eigener Daten-Checker-Befund für den Ausfall außerhalb der PV (heute nur `pv_zaehler_ohne_stundenwerte`). |

### HP-2 · Abgeleitete Größe mit fehlender Quelle

| | |
| --- | --- |
| **Lage** | Eine Größe wird aus mehreren Zählern gebildet (Eigenverbrauch, Hausverbrauch, Autarkie), und einem davon fehlt der Wert. |
| **Datenbank** | führt die abgeleitete Größe nicht |
| **Anzeige** | die Karten des Energie-Dashboards rechnen die fehlende Quelle als 0 (§2) |
| **eedc zeigt** | Summe über die vorhandenen Werte, als unvollständig beschriftet; Differenz und Quote «—» |
| **Grund und Entscheid** | bestehende Regel [KONZEPT-UNVOLLSTAENDIGE-WERTE.md](KONZEPT-UNVOLLSTAENDIGE-WERTE.md) §3; in die Harte Regel als Nr. 6 übernommen (freigegeben von Gernot 18.12.2026) |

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
| Tageszeilen des Bestands an Überschuss und Defizit (`kanal_stunden.ueberschuss_defizit_der_tage`, Zweig ohne Kanal-Tag) und der zweite Schreiber `services/kanal/umgelegte_tage_bilden.py::_summe` | eine vor Lauf 3 gerechnete 0 steht leer und wird «—» gezeigt; leer heißt in Bestandszeilen aber auch «nicht gerechnet» — an zwei Arbeitskopien tragen 77 bzw. 236 leere Tage Stunden mit Überschuss über 0 (gemessen 19.12.2026); eine Ableitung «leer und Stunden mit PV und Verbrauch ⇒ 0» zeigte dort 0 statt rund 34 kWh und ist nicht gebaut | 0 nur, wo die Rechnung 0 ergibt (Nr. 2 c); Entscheid offen |
| Speicher-Hub, Monatsreihe (`api/routes/investitionen/dashboard_speicher.py`, `d.get('entladung_kwh', 0) or 0`) | ein Monat ohne Entladungswert trägt in der Reihe 0 kWh und 0 Vollzyklen (gelesen, nach Lauf 3) | kein Wert («—») für den Monat (Nr. 2 b) |
| PV-Strings, Jahreswert eines Strings ohne einen Monat mit Wert (`pv_strings._string_im_jahr`, `ist_jahr_kwh`) | 0 kWh (gelesen, nach Lauf 3) | kein Wert («—») (Nr. 2 b, Nr. 6) |
| Laufender Tag, PV-Zähler ohne Stundenwert (`services/prognose_kanon.py:947` `ist_p.tageswert_kwh or 0.0`; `api/routes/ha_export/anlage_steuerung.py:739/764`, ohne Messgrenze die Uhr) | 0 kWh «bis jetzt» im Kanon; der Export-Sensor «Prognose-Abweichung heute» steht ab der ersten Sonnenstunde auf −100 %, wenn es der einzige PV-Zähler ist | kein Wert («—»), keine Abweichung (Nr. 2 b) |
| Rückfall auf den Leistungspfad am Tag (A2, `tage_werte._nur_ohne_zaehler`, `serien._geraete_mit_zaehler_am_kanal_tag`) | gesperrt nur an Kanal-Tagen; an einem Tag des Bestands fällt auch ein Gerät mit Zähler auf die Leistung zurück | kein Rückfall für ein Gerät mit Zähler (Nr. 4) |
| Tag des Bestands (ohne Kanal-Tag) am Speicher, Tageszeile mit Σ 0 einer Richtung (`tage_werte._energie_spalten`; die Marke `TagesBilanz.speicher_*_erfasst` setzt nur die Kanal-Komposition `core/berechnungen/bilanz_zeitraum.py`) | «—» (nach Lauf 2 gelesen, an sechs Arbeitskopien nicht gezählt) | 0 (Nr. 2 c) |
| Cockpit → Tag, Tageswerte je Gerät an Sonstiges (`services/energie_profil/kanal_stunden.py::tages_eingaenge`, gelesen von `api/routes/energie_profil/tag.py`: nur die Wärmepumpe mischt über `mische_sonstiges`) | an einem Kanal-Tag bleibt im Eingang `tz_komp` der Wert der Tageszeile des Bestands für einen Sonstiges-Schlüssel ohne Kanal-Wert stehen; heute liest `tag-detail` aus `tz_komp` nur die Wärmepumpe, eine sichtbare Zahl entsteht daraus nicht (gelesen; an sechs Arbeitskopien kein Fall) | kein Wert, kein Füllen aus dem Bestand (Nr. 2 b, Nr. 4) |
| Eigene Zählerstände im Tagesdetail (`services/energie_profil/kanal_tagesdetail.py::detail_aus_kanaelen`) | mischt je Ausgabe-Schlüssel, nicht je Gerät: führen zwei Geräte denselben Schlüssel und hat eines keinen Kanal, entfällt der Schlüssel ganz, auch mit dem Wert des anderen (gelesen; an sechs Arbeitskopien nicht gesucht) | je Gerät: Wert mit Zeile, «—» ohne Zeile (Nr. 2) |

## §6 Offen

- Randpunkte (Harte Regel Nr. 5): die Anker-Regel ist im Code von eedc je Quelle (HA-Statistik, MQTT-Inbound,
  Geräte-Connector) noch nicht gegen §1 gelesen.
- Die Karten des Energie-Dashboards (§2) sind nur am Quelltext gelesen, nicht im Browser gesehen.
- Ein Fall mit Zuwachs während des Ausfalls ist nicht gemessen (im Messfall stand der Zähler); ein ganzer Tag oder Monat
  ohne Zeilen ist an der Abfrage nicht gemessen, nur gelesen.
- Bestandsaufnahme: welche Stellen heute füllen, verteilen oder ersetzen — erster Schritt vor dem Bauplan.
