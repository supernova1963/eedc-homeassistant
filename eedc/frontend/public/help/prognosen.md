
# eedc Handbuch — Prognosen

> Dieses Handbuch ist Teil der eedc-Dokumentation.
> Siehe auch: [Energieprofil](HANDBUCH_ENERGIEPROFIL.md) | [Teil III: Einstellungen & Datenquellen](HANDBUCH_EINSTELLUNGEN.md) | [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) | [Berechnungen & Kennzahlen](BERECHNUNGEN.md) | [Sensor-Referenz](SENSOR-REFERENZ.md) | [Glossar](GLOSSAR.md)

---

## Inhaltsverzeichnis

1. [Was sind die Prognosen?](#1-was-sind-die-prognosen)
2. [Die vier Quellen — und woher sie kommen](#2-die-vier-quellen--und-woher-sie-kommen)
3. [Wo die Prognosen in der App erscheinen](#3-wo-die-prognosen-in-der-app-erscheinen)
4. [Die Physik dahinter — GTI, Ausrichtung, Wettermodell](#4-die-physik-dahinter--gti-ausrichtung-wettermodell)
5. [Lernfaktor & Korrekturprofil — wie eedc dazulernt](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)
6. [Genauigkeits-Tracking (MAPE & Bias)](#6-genauigkeits-tracking-mape--bias)
7. [Was du konfigurieren musst (Abhängigkeiten)](#7-was-du-konfigurieren-musst-abhängigkeiten)
8. [Bekannte Probleme & Fehlerbilder](#8-bekannte-probleme--fehlerbilder)

---

## 1. Was sind die Prognosen?

Die Prognosen schätzen, **wie viel PV-Strom deine Anlage erzeugen wird** — für heute, morgen, übermorgen und auf längere Sicht. eedc verlässt sich dabei nicht auf eine einzige Quelle, sondern **vergleicht mehrere nebeneinander** und misst laufend, welche bei *deiner* Anlage am besten trifft.

Der Kern-Gedanke: Eine Prognose ist nur so gut, wie sie zur Realität passt. Deshalb stellt eedc jeder Prognose den **tatsächlich gemessenen Ertrag (IST)** gegenüber, lernt aus der Abweichung (**Lernfaktor / Korrekturprofil**) und macht die verbleibende Ungenauigkeit transparent sichtbar (**Genauigkeits-Tracking**).

> **Wichtigste Abhängigkeit vorweg:** Ohne **zugeordnete PV-Zähler** gibt es kein IST — und ohne IST kann eedc weder lernen noch die Genauigkeit zeigen. Die Prognosen hängen also direkt am [Energieprofil](HANDBUCH_ENERGIEPROFIL.md). Die Feld-Zuordnung pflegst du unter [Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung).

---

## 2. Die vier Quellen — und woher sie kommen

Im Prognosen-Vergleich stehen vier Quellen nebeneinander — jede mit ihrem Wert und, direkt daneben unter **Δ**, ihrer Abweichung zum IST:

| Quelle | Herkunft | API-Key nötig? | Besonderheit |
|--------|----------|----------------|--------------|
| **OpenMeteo** | Wetter-API Open-Meteo (Globalstrahlung auf die geneigte Modulfläche, GTI) | nein | immer verfügbar, die Basis aller eigenen Berechnungen |
| **eedc** | OpenMeteo **× Lernfaktor** deiner Anlage | nein | die kalibrierte Default-Quelle (siehe [§5](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)) |
| **Solcast** | Solcast-Forecast (optional) | ja, im Standalone | liefert Konfidenzband p10–p90 |
| **IST** | dein gemessener Ertrag aus dem Energieprofil | — | die Referenz, an der sich alles misst |

Dazu kommt **SFML**, wenn du es als Quelle gewählt hast — als Wert **ohne** Δ-Spalte, siehe [§2.5](#25-sfml-solar-forecast-ml--sichtbar-aber-bewusst-nicht-bewertet).

### 2.1 OpenMeteo (roh) — die Basis

eedc holt von Open-Meteo die **GTI** (Strahlung auf die geneigte Modulfläche), dazu Temperatur, Bewölkung, Niederschlag und Wettercode. Aktualisierung alle ~45 Minuten, kein API-Key, keine Konfiguration nötig außer den Anlagendaten. OpenMeteo ist **die Grundlage**, auf der eedc seine eigene Prognose aufbaut.

### 2.2 eedc (kalibriert) — die Default-Quelle

> **eedc = OpenMeteo × Lernfaktor.**

Die „eedc"-Spalte ist **kein eigenes Wettermodell**, sondern die OpenMeteo-Prognose, korrigiert um das, was eedc aus dem Vergleich Prognose↔IST über deine konkrete Anlage gelernt hat. Im Live-Pfad wird statt eines einzelnen Faktors sogar ein **stündliches Korrekturprofil** angewendet (siehe [§5](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)). Diese Quelle ist der Standard.

> **Ein Wert überall.** Die „PV-Tagesprognose heute" (und Rest heute, morgen/übermorgen, Vor-/Nachmittag, Stundenprofil) wird über **einen** kanonischen Rechenweg gebildet und ist deshalb auf **allen** Sichten identisch — Cockpit/Live, Aussicht, Auswertungen, die „eedc"-Spalte im Prognosen-Vergleich, der gespeicherte Tageswert **und** die MQTT-Sensoren. Bei mehreren Dachflächen (z. B. Ost/West) wird jede Orientierung getrennt gerechnet und dann summiert (Multi-String); die Korrektur sitzt **pro Stunden-Slot auf der Energie** (Tageswert = Summe der Stunden-Slots). Der Wert **rollt** über den Tag mit OpenMeteo mit — aber überall **synchron**, nicht mehr je Seite anders.
>
> ⚠ **Das gilt für die eedc-Quelle — sie ist der Standard.** Hast du **Solcast oder SFML** eingestellt, folgen die Sichten deiner Wahl (siehe [§2.3](#23-solcast--optional-dritte-meinung) und [§2.5](#25-sfml-solar-forecast-ml--sichtbar-aber-bewusst-nicht-bewertet)), die **HA-/MQTT-Sensoren dagegen tragen weiterhin immer die eedc-eigene Prognose**. Beides ist beabsichtigt: Solcast und SFML liegen über ihre eigene HA-Integration ohnehin nativ in Home Assistant — ein zweiter Export wäre eine zweite Driftstelle. Bildschirm und Sensor zeigen dann also **bewusst** verschiedene Zahlen; die [Sensor-Referenz](SENSOR-REFERENZ.md) sagt es an der Stelle noch einmal.

### 2.3 Solcast — optional, dritte Meinung

Solcast ist ein spezialisierter PV-Forecast-Dienst und liefert ein Konfidenzband (p10/p50/p90). Wie eedc ihn anbindet, hängt von der Installation ab:

- **HA-Add-on:** über die Solcast-HACS-Integration (BJReplay), automatisch erkannt. **Kein** eigener Key in eedc nötig. Die beiden Einschränkungen des eigenen Schlüssels unten gelten hier nicht.
- **Standalone:** über die Solcast-REST-API mit eigenem `api_key` + `resource_ids`, hinterlegt in den Anlagenstammdaten ([Einstellungen → Stammdaten → Solarprognose](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose)). Zwei Einschränkungen:
  - **Der Wert für heute ist nach Sonnenaufgang der Rest des Tages.** Solcast liefert über diesen Zugang die Vorhersage ab dem Zeitpunkt des Abrufs; den schon vergangenen Teil des Tages holt eedc nicht dazu. Nach Sonnenaufgang zeigt eedc als Solcast-Wert für heute deshalb nur den Rest des Tages ab dem letzten Abruf (an einer Testanlage um 13 Uhr 2,2 statt 8,0 kWh), und die Zeitpunkte **Mittag** und **Abend** des Genauigkeits-Trackings sind für Solcast hier nicht belastbar — **Day-Ahead** schon ([§6](#6-genauigkeits-tracking-mape--bias)). Morgen und die Tage danach kommen ganz.
  - **Abrufe:** der freie Zugang erlaubt 10 Abrufe je Tag. eedc fragt je Solcast-Dachfläche etwa alle zwei Stunden, das sind 11 Abrufe am Tag, mit dauernd offener Live-Sicht 12 — die letzten kann Solcast ablehnen. Den Solcast-Wert hält eedc nur im Arbeitsspeicher; nach einem Neustart fragt es neu.

Solcast läuft **ohne** Lernfaktor (es ist bereits ein fertig kalibrierter Dienst). Fehlt der Key, ist HA nicht erreichbar oder liefert Solcast für heute keine Daten, fällt eedc still auf die eedc-Quelle zurück und zeigt einen Hinweistext.

> **Jeder Tag bekommt den Stundenverlauf, den Solcast für ihn liefert.** Die HA-Integration führt je
> Tages-Sensor ein eigenes Detailprofil, der API-Zugang liefert sieben Tage am Stück — eedc wertet
> beides aus. Wo die Quelle für einen Tag **nur die Tagesmenge** kennt, zeigt eedc weiterhin das
> heutige Profil als **Näherung** und sagt es in der Antwort dazu; die Tagessumme kann davon
> abweichen. Bis v4.0.8 galt das für **jeden** Tag außer heute — auch für morgen, obwohl die Quelle
> dafür längst ein eigenes Profil lieferte (#357). Wirksam wird der Unterschied ohne Zutun beim
> nächsten Abruf.

### 2.4 IST — die Referenz

Der tatsächliche Ertrag kommt aus dem [Energieprofil](HANDBUCH_ENERGIEPROFIL.md): stündlich aus den PV-Stundenwerten, als Tagessumme über alle Komponenten mit Präfix `pv_`/`bkw_`. Fehlt der PV-Zähler, ist IST unvollständig (eedc markiert betroffene Stunden als Lücke) — und damit fällt die Lerngrundlage weg.

### 2.5 SFML (Solar Forecast ML) — sichtbar, aber bewusst nicht bewertet

> **Zwei verschiedene Dinge nicht verwechseln:** Die **Δ-Spalten** sind die *Beurteilung* (welche Quelle wie weit danebenlag). Davon getrennt gibt es die **operative Prognosequelle** — die *eine* Quelle, die deine Tagesprognose, Batteriesimulation und den HA-Export tatsächlich speist. Diese wählst du unter **Einstellungen → Stammdaten → Anlage** im Feld **„PV-Prognose-Quelle für diese Anlage"**.

Als operative Prognosequelle stehen zur Wahl:

- **eedc-optimiert** (Default) — OpenMeteo × Lernfaktor.
- **Solcast** (pur, ohne eedc-Korrektur).
- **Solar Forecast ML (SFML)** — die HA-Integration von Tom-HA, pur und ohne eedc-Korrektur (das ML-Modell kalibriert sich selbst). **Auswählbar, sobald Home Assistant verbunden ist** — als Add-on oder über einen langlebigen Zugriffstoken; ohne Verbindung ist die Option deaktiviert. Ist SFML gewählt, aber kein HA erreichbar, fällt eedc neutral auf die eedc-Quelle zurück.

Liefert die gewählte Quelle aus Home Assistant (SFML oder Solcast über die Integration) für heute keinen Wert, nennt der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#prognosequelle_liefert_nicht) das als Hinweis «Die gewählte Prognosequelle … liefert keine Werte», mit dem Grund und dem Knopf **«Anlage bearbeiten»** zu diesem Feld. Bis die Quelle wieder liefert, rechnet eedc mit der eigenen Prognose.

**Ist SFML deine gewählte Quelle, siehst du sie im Vergleich — als Wert, nicht als Note.** Der Stundenvergleich, der 7-Tage-Vergleich und der Tagesverlauf zeigen dann eine zusätzliche **SFML**-Spalte bzw. -Kurve: sonst fehlte dir in dieser Sicht ausgerechnet die Zahl, mit der eedc bei dir tatsächlich rechnet.

**Was SFML *nicht* bekommt, ist eine Abweichungs-Spalte** — im **Genauigkeits-Tracking** steht SFML seit #401 nur als Wertspalte, ohne MAPE/Bias und ohne Ausreißer-Markierung; sein Day-Ahead-Stand ist der erste Aufruf der Live-Sicht an dem Tag (§6). eedc positioniert sich bewusst nicht bewertend gegen eine spezialisierte Prognosequelle; für einen zurückliegenden Tag gibt es einen SFML-Wert nur, wenn die Live-Sicht an dem Tag aufgerufen wurde — sonst zeigt die SFML-Spalte im 7-Tage-Vergleich „—". Das ist so gewollt — kein Fehler.

> Bis v4.0.8 blieb SFML in diesen Sichten **ganz** außen vor. Das war eine gröbere Regel als nötig: Wert und Bewertung standen damals in derselben Tabellenzelle, „anzeigen ohne zu bewerten" gab es also nicht. Seit Wert und **Δ** getrennte Spalten haben, geht beides.

**Wie eedc die Sensoren findet — und was zu tun ist, wenn es sie nicht findet.** eedc fragt Home Assistant, **welche Entitäten zu der Integration gehören**, und erkennt ihre Rolle an der internen Kennung, die die Integration selbst vergibt. Beides ist unabhängig davon, wie deine Entitäten heißen, in welcher Sprache du Home Assistant eingerichtet hast und ob du sie später umbenannt hast. Antwortet deine Home-Assistant-Version darauf nicht, fällt eedc auf die frühere Erkennung über den Namen der Entity-ID zurück — dann, und nur dann, kann eine abweichend benannte Entität unentdeckt bleiben. **Was eedc gefunden hat, steht unter *Einstellungen → Stammdaten* direkt unter der Quellenwahl**, Rolle für Rolle; dort steht auch, auf welchem der beiden Wege gesucht wurde.

> **Echte Stundenauflösung:** Ist SFML als Quelle gewählt, nutzt eedc SFMLs **eigenes Stundenprofil** (bis zu 3 Tage, stündlich — aus dem evcc-Prognose-Sensor, bei dir meist `…_evcc_solar_prognose`). Die SFML-Kurve im Tagesverlauf zeigt also SFMLs eigene Form, nicht die über die OpenMeteo-Strahlungskurve „verschmierte" Tagessumme. Fehlt dieser Sensor, fällt eedc auf das Tagesprofil `prognose_heute` (24 h) und notfalls auf die alte GTI-Verteilung zurück. (Das ist reine Treue zur selbstgewählten Quelle, **kein** Genauigkeits-Vergleich.)

- **PVGIS** liefert zusätzlich die **Langfrist-**Sicht (12 Monate, Finanzprognose) aus typischen Meteojahren — eine eigene Quelle, ebenfalls kein Teil des Stunden-/Tagesvergleichs.

### 2.6 Die aktive PVGIS-Prognose — eine, und du bestimmst welche

eedc bewahrt **beliebig viele** PVGIS-Abrufe deiner Anlage auf (Historie unter [Einstellungen → Stammdaten → Solarprognose](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose)). Genau **eine** davon ist die *aktive* — sie liefert die SOLL-Werte in Cockpit, Aussicht, String-Vergleich, PDF-Berichten und HA-Sensoren.

- **Aktiv heißt: von dir gewählt.** Ein neuer Abruf wird automatisch aktiv; du kannst aber jederzeit bewusst eine **ältere** aktivieren (z. B. weil sie mit einem genaueren Horizontprofil geholt wurde). „Die neueste gewinnt" gilt bewusst **nicht** — das wäre eine stumme Übersteuerung deiner Wahl.
- **Es kann nicht mehr als eine aktiv sein.** Das sichert seit v4.0.1 die Datenbank selbst, nicht mehr nur die Programmlogik. Vorher konnte ein Zustand mit **mehreren** aktiven entstehen — und der hatte sichtbare Folgen: der SOLL-PV-Wert im Monatsbericht war verdoppelt (bei drei aktiven verdreifacht), und Daten-Checker sowie Social-Karte zeigten statt ihres Inhalts eine Fehlerseite.
- **Bestand wird beim nächsten Start einmalig bereinigt:** die zuletzt abgerufene bleibt aktiv, die übrigen werden **deaktiviert, nicht gelöscht** — sie bleiben als Historie und lassen sich jederzeit wieder aktivieren.
- **Beim Zurückspielen eines Vollbackups** ist die Prognose aktiv, die beim Sichern aktiv war; die zurückgespielte Historie behält ihre echten Abrufzeitpunkte.
- **Ist gar keine Prognose aktiv,** bleibt die SOLL-Seite leer, statt eine beliebige zu zeigen.

Wer nur eine Prognose gespeichert hat oder nie eine Sicherung eingelesen hat, merkt von alldem nichts.

<!-- [T20-Review] Cross-Doc-Konsistenz war hier offen und ist mit F-28 (August 2026) eingelöst:
     HANDBUCH_EINSTELLUNGEN.md §2.1 beschrieb dasselbe Feld (`prognose_quelle`) noch als
     „Prognose-Basis (OpenMeteo/Solcast); SFML als künftige Erweiterung vorbereitet" — es bietet
     real die drei operativen Optionen eedc / solcast / sfml. Beide Stellen nennen jetzt dieselbe
     Bedingung: die HA-**Verbindung** (Add-on oder Token), nicht die Betriebsart. Der SoT der
     Bedingung ist `bauePrognoseQuelleOptionen` in AnlageForm.tsx, geprüft von
     AnlageForm.prognoseQuelle.test.ts. -->

---

## 3. Wo die Prognosen in der App erscheinen

In der neuen Oberfläche sind die Prognose-Sichten nach dem Grundsatz **„Vorschau vorwärts / Bewertung gegen IST"** getrennt:

- **Cockpit → Aussicht** — die *vorwärtsgerichtete* Sicht (heute bis Jahresprognose).
- **Auswertungen → Prognose** — die *Vergleichs- und Genauigkeits-Fläche* (mehrere Quellen gegen IST).

> **Wie eine Stunde zu lesen ist.** In allen Stunden-Grafiken und -Tabellen steht eine Stunde für die
> Zeit **davor**: der Punkt bei **11** trägt, was zwischen **10:00 und 11:00** passiert ist — so wie
> ein Zählerstand um 11:00 die Stunde davor abschließt. Der Tooltip schreibt die Zeitspanne
> deshalb immer aus („10:00–11:00 Uhr"), damit man nicht raten muss. Das gilt für die
> Prognose-Quellen, die gemessenen IST-Werte und das Energieprofil gleichermaßen (technisch:
> Backward-Konvention, siehe [BERECHNUNGEN §6b](BERECHNUNGEN.md)). Ausgenommen sind **Strompreise** —
> ein Börsenpreis „ab 11 Uhr" gilt nach vorn, für 11:00–12:00.
>
> Bis v4.0.5 hielt sich eine Sicht nicht daran: der Block **Cockpit → Live „Wetter heute"**
> beschriftete die Stunde vorwärts und legte seine gemessene PV-Kurve eine Spalte zu früh ab —
> die Prognose daneben sah dadurch aus, als käme sie eine Stunde zu spät. Seit v4.0.6 rechnen und
> beschriften beide Sichten gleich.

### Cockpit → Aussicht — die Vorschau

Die [Aussicht](HANDBUCH_BEDIENUNG.md#25-aussicht) bündelt alle vorwärtsgerichteten Analysen auf einer Seite; über einen **Horizont-Selektor** wählst du, wie weit du blickst:

- **Kurzfristig (7–14 Tage):** tägliche Erzeugungsschätzung aus OpenMeteo, kalibriert mit dem eedc-Lernfaktor, mit Wettersymbolen und Datenquelle-Kürzel je Tag (MS/D2/EU/EC/BM). SFML erscheint hier **nicht** als zweite Linie: Die Kurzfrist-Aussicht blickt 7–14 Tage voraus, SFML liefert drei. Wo SFML wirkt, steht es dabei — im Live-Cockpit (Solar-Aussicht, dort auch „verbleibend") und unter *Auswertungen → Prognose* mit eigener Spalte.
  - Balken, Tabelle und die Kacheln „Morgen"/„Summe"/„Ø_Tag" zeigen seit v4.0.1 die **kalibrierte** eedc-Prognose — dieselbe Zahl wie im Prognosen-Vergleich und in den HA-Sensoren. Vorher stand hier die **unkorrigierte** Wetterdienst-Zahl, während die Stundenwerte darunter schon kalibriert rechneten: zwei Zahlen für denselben Tag auf einer Seite. Liegt für deine Anlage noch keine Korrektur vor, bleibt der Wetterdienst-Wert stehen und die Kopfzeile sagt es („Quelle: Open-Meteo (ohne Korrektur)").
  - Die Spalte **„GTI Modulfläche"** ist das **kWp-gewichtete** Mittel über deine Ausrichtungen — also die Einstrahlung auf *deine* Modulflächen, passend zur Ertragssumme derselben Zeile. Bis v4.0.0 wurde ungewichtet gemittelt; ein 0,8-kWp-Balkonmodul zählte damit so viel wie ein 12-kWp-Süddach.
  - **Rückbauten und Erweiterungen wirken je Prognosetag:** ein String mit Stilllegungsdatum in der Zukunft zählt nur bis dahin mit, ein später angeschaffter erst ab seinem Datum. Betrifft nur Anlagen mit einem solchen Datum in der Zukunft — dort ändern sich auch die HA-Sensorwerte ab dem betreffenden Tag.
- **Langfristig:** PVGIS-basierte 12-Monats-Prognose (Erwartungswerte/TMY) mit historischer Performance Ratio (GTI-basiert) und monatlicher Aufschlüsselung.
- **Degradation:** geschätzter Leistungsrückgang pro Jahr — primär aus vollständigen Jahren (12 Monate), Fallback über TMY-Auffüllung für unvollständige Jahre.
- **Tagesprognose mit Batteriesimulation:** die stündliche Bilanz aus PV-Prognose und typischem Verbrauchsprofil — inklusive geschätztem „Speicher voll um" / „Speicher leer um", Autarkie und Eigenverbrauch für den Tag. eedc wählt Prognosebasis und Wetterquelle automatisch; die gewählte Basis steht als Beschriftung an der Karte. Die Blöcke „Stunden-Prognose" und „Stundenwerte" zeigen standardmäßig **morgen** und tragen Datum und Prognosequelle in der Kopfzeile — auch wenn du nur einen der beiden aufklappst.

> **Wenn eine Prognose unvollständig ist, steht es dran.** Bei mehreren Dachflächen holt eedc die
> Wetterprognose für **jede** Ausrichtung getrennt. Fällt einer dieser Abrufe aus (der Wetterdienst
> bremst zeitweise), enthielten Summe, Ø_Tag und die Tagesbalken bis v4.0.0 nur die Flächen, die
> geantwortet hatten — bei vier Flächen und einem Aussetzer fehlte grob ein Viertel, und nichts sagte
> es. **Die Zahlen bleiben unverändert** — sie werden weder hochgerechnet noch gekappt —, aber die
> 14-Tage-Prognose trägt jetzt einen sichtbaren Hinweis, wie viele Teilanlagen geliefert haben und
> dass der Wert deshalb zu niedrig ist. Ein Neuladen später ist die Prognose meist vollständig.
> Dasselbe gilt für den Stunden-Tagesverlauf: fällt jede Prognosequelle aus, zeigte er 24 Nullen wie
> eine echte Prognose „0 kWh" — samt Speicher-Vorschau, die daraus „Speicher lädt nicht" ableitete.
> Auch das steht jetzt dran.
>
> Fällt der reguläre Rechenweg aus (Wetterdienst nicht erreichbar, Zieltag jenseits des
> Abruf-Horizonts), springt ein Ersatz-Weg ein. Der rechnete bis v4.0.0 die **Gesamtleistung** deiner
> Anlage mit Neigung und Ausrichtung **einer beliebigen** PV-Zeile — bei einer ausgeglichenen
> Ost/West-Anlage (5 + 5 kWp) sind das 14,0 statt 17,0 kWh Tagessumme, oder 20,0, je nachdem, welche
> Zeile die Datenbank zuerst lieferte. Der Ersatz-Weg fächert jetzt wie der reguläre auf.

### Auswertungen → Prognose — die Vergleichssicht

Die [Prognose-Auswertung](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist) ist das Herzstück der Bewertung. Von oben nach unten:

- **Kennzahl-Matrix:** Quellen (Spalten) × Zeiträume (Zeilen: Heute, ↳ Verbleibend, Vormittag/Nachmittag, Morgen, Übermorgen).
  - **„Verbleibend"** = bereits gemessener IST + beste Prognose für die Stunden nach der letzten gemessenen Stunde.
  - **„Vormittag / Nachmittag"** wird am **Sonnenhöchststand** (Solar Noon) getrennt, nicht stur um 12:00 Uhr.
- **Lernfaktor-/Restzeit-Banner:** Solange noch keine valide Lerngrundlage da ist, steht hier „benötigt mindestens 7 Tage mit IST-Ertragsdaten (X von 7 Tagen)".
- **Korrekturprofil-Stratifizierung:** stündliche Day-Ahead-Genauigkeit nach Wetterklasse.
- **Tagesverlauf-Chart:** Stundenlinien IST / eedc / Solcast / OpenMeteo (Solcast mit p10/p90-Band).
- **24-Stunden- und 7-Tage-Vergleichstabellen** mit Abweichungs-Badges (siehe unten).
- **Genauigkeits-Tracking** (siehe [§6](#6-genauigkeits-tracking-mape--bias)).
- **Korrekturprofil-Heatmap:** Sonnenstand (Azimut × Höhe) × Wetterklasse als Farbkacheln — rein diagnostisch.
- **Sonnenangebot:** Globalstrahlung (Balken, kWh/m²) und Sonnenstunden (Linie, h) je Monat — siehe unten.

#### „Sonnenangebot" — war mein Jahr schwach, oder meine Anlage?

Der Block steht **neben** der Mehrjahres-Performance, und das ist Absicht: Dort beantwortet die Performance Ratio je String dieselbe Frage — für den, der eine PR lesen kann. Das Sonnenangebot ist die Bezugsgröße daneben, die jeder versteht.

- **Zwei Größen, zwei Achsen.** Die **Globalstrahlung** (links) ist die für PV physikalisch tragende; die **Sonnenstunden** (rechts) sind die anschauliche. Beide gehören dazu: Nur die Stunden zu zeigen hieße, die schwächere Größe allein zu lassen — Wetterdienste sind sich bei ihnen deutlich weniger einig als bei der Strahlung (12–16 % gegen bis zu Faktor 2).
- **Der Jahr-Filter wirkt**, „Alle Jahre" eingeschlossen — genau dafür ist der Block da.
- **Eine Lücke bleibt eine Lücke.** Monate ohne Wetterwert werden nicht übersprungen, sondern als Unterbrechung gezeichnet. Ein durchgezogener Verlauf über einen Monat, für den nichts vorliegt, wäre genau die Aussage, die dieser Block widerlegen soll. Welche Monate betroffen sind, sagt der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#425-wetterwerte-fehlende-monatswerte).
- Im Fokus-Overlay (⤢) lässt sich zwischen Kurve und **Tabelle** umschalten; die Tabelle exportiert als CSV.

> **Voraussetzung für einen ehrlichen Mehrjahres-Vergleich:** Die Reihe muss durchgehend von **einer** Wetterquelle stammen. Der Daten-Checker meldet es, wenn nicht, und die Reparatur-Werkbank zieht sie nach.

#### „Stundenvergleich heute" — was die Abweichungen sagen

Jede Zeile ist eine Stunde; eine Stunde steht dabei für die Zeit **davor** (Zeile 11:00 = 10:00–11:00 Uhr, [Backward-Konvention](BERECHNUNGEN.md#backward-slot-konvention-ab-v3200-144)). Jede Quelle hat **zwei** Spalten: ihren Wert, und daneben unter **Δ** die Abweichung zum gemessenen IST **derselben** Stunde:

- **Sobald für eine Stunde ein IST vorliegt, trägt jede Prognosespalte eine Abweichung** — auch wenn sie „± 0,0" lautet. Eine fehlende Annotation heißt also nicht „kleine Abweichung", sondern **„für diese Stunde gibt es noch keine Messung"**.
- **± 0,0** = Treffer im Rahmen der angezeigten Nachkommastelle, **▲** = Prognose lag über dem IST, **▼** = darunter. Die Farbe folgt der relativen Abweichung (grün < 10 %, gelb < 30 %, sonst rot).
- Hinter der kWh-Differenz steht dieselbe Abweichung **relativ**, z. B. „▲ 9,7 (16 %)". Beide Zahlen sagen etwas Eigenes: 0,3 kWh sind mittags ein Treffer und morgens um sieben eine Fehlprognose. Die relative Angabe entfällt nur, wenn das IST so klein ist, dass ein Prozentwert erfunden wäre.

**Die Σ-Zeile vergleicht nur den bisher gelaufenen Tag.** Sie summiert Prognose und IST über **dieselben** Stunden — bis zur letzten Stunde, für die eine Messung vorliegt — und schreibt diese Grenze darunter (`bis 13:00`).

> Bis v4.0.5 stand in dieser Zeile die Prognose des **ganzen** Tages neben dem IST **bis jetzt** — mittags also z. B. „78,1 ▲ 52,0" gegen „26,1". Diese Zahl maß vor allem, wie früh am Tag man hinsah. Dieselben Daten ergeben jetzt „30,2 ▲ 4,1 (16 %)" gegen „26,1 bis 13:00" — die Aussage über die Prognosegüte, die der Vergleich immer sein sollte.

Daraus folgen zwei Dinge, die kein Fehler sind:

- **Die Σ-Zeile wächst im Lauf des Tages.** Sie ist **nicht** die Tagesprognose — die steht in der Kennzahl-Matrix oben („Heute"), zusammen mit „Verbleibend".
- **Ist der Tag abgeschlossen** (alle Stunden gemessen), entfällt die Kennzeichnung und die Zeile zeigt wieder die vollen Tagessummen. Für einen Tag **ohne** jede Messung — die Prognose für morgen — steht dort die volle Prognosesumme und **keine** Abweichung; eine Abweichung von 0 % gegen ein nicht vorhandenes IST wäre eine Behauptung.

Fehlt mitten am Tag eine Stunde (kein Zähler gemappt, Datenlücke), bleibt sie in **allen** vier Spalten außen vor — sonst stünde die Prognose dieser Stunde als Fehlprognose in der Summe.

### Auswertungen → Finanzen — die Ertragsprognose

Die frühere „Aussichten → Finanzen"-Sicht ist in die [Finanz-Auswertung](HANDBUCH_BEDIENUNG.md#41-finanzen) gezogen: Amortisations-/Ertragsprognose auf Basis der PVGIS-Langfristsicht, jetzt zeitraum-fähig neben dem Finanz-Abschluss (T-Konto).

> **Hinweis (geplant):** Der Export der Tagesprognose als HA-Sensoren (`eedc_prognose_*`, `eedc_speicher_voll_um`) ist umgesetzt und läuft über [Einstellungen → Integration → MQTT-Export](HANDBUCH_EINSTELLUNGEN.md#63-mqtt-export) — Details in der [Sensor-Referenz §8a/§11](SENSOR-REFERENZ.md#8a-eedc-pv-prognose-nach-ha-exportieren-mqtt--ha-sensoren).

---

## 4. Die Physik dahinter — GTI, Ausrichtung, Wettermodell

### 4.1 GTI statt GHI

Es gibt zwei Strahlungsgrößen:

- **GHI** (Globalstrahlung) — auf die *horizontale* Fläche.
- **GTI** (Global Tilted Irradiance) — auf die *geneigte Modulfläche*, also das, was deine Panels tatsächlich sehen.

eedc rechnet mit **GTI**. Der Grund ist im Winter dramatisch: Bei steilen Modulen und tiefer Sonne kann GTI das 2–3-fache von GHI betragen. Rechnet man (wie früher) mit GHI, kam ein **physikalisch unmöglicher** „theoretischer Ertrag" heraus und die Performance Ratio sprang über 1,0 (z. B. PR 2,16 statt 0,85 an einem klaren Wintertag). Seit GTI ist die PR wieder physikalisch sinnvoll.

Die Ertragsformel (vereinfacht):

```
Ertrag [kWh] = (GTI [Wh/m²] / 1000) × kWp × (1 − Systemverluste)
               × Temperaturkorrektur × ggf. Schneeabschlag
```

Systemverluste sind standardmäßig 14 %; über 25 °C Modultemperatur fällt der Ertrag um ~0,4 %/°C.

### 4.2 Ausrichtung & Neigung

Damit die GTI-Projektion stimmt, braucht eedc pro PV-String **Azimut und Neigung**. Konvention (wie PVGIS/Open-Meteo):

> **0° = Süd, −90° = Ost, +90° = West, 180° = Nord.**

Fehlen die Werte, nimmt eedc **Süd / 35°** als Default an — das funktioniert, erzeugt bei abweichender realer Ausrichtung aber einen **systematischen Fehler**. Bei Ost-West- oder Mehrfach-Strings rechnet eedc je Orientierungsgruppe getrennt und kombiniert kWp-gewichtet. Ausrichtung und Neigung pflegst du **pro PV-Modul** unter [Einstellungen → Komponenten](HANDBUCH_EINSTELLUNGEN.md#34-typ-spezifische-parameter) (nicht mehr an der Anlage).

### 4.3 Wettermodell-Kaskade

eedc kann verschiedene Open-Meteo-Modelle nutzen (`auto` = bestes Match, oder gezielt ICON-D2/EU, ECMWF, MeteoSwiss …). Modelle mit kurzem Horizont (z. B. ICON-D2 = 2 Tage) werden automatisch durch ein längerreichendes Fallback-Modell ergänzt, damit die Mehrtagessicht nicht abreißt. Das Modell wählst du pro Anlage unter [Einstellungen → Stammdaten → Anlage](HANDBUCH_EINSTELLUNGEN.md#21-anlage) („Modell für Solar-Prognose").

**Das gewählte Modell gilt seit v4.0.2 für *alle* Prognose-Sichten** — auch für die „eedc"-Spalte, die Tagesprognose, die Stundenprofile und die Prognose-Sensoren in Home Assistant. Vorher rechneten diese mit `auto`, während die Wettertabelle daneben schon dein Modell zeigte. Wenn du ein anderes Modell als `auto` eingestellt hast, ändern sich die Zahlen dieser Sichten einmalig.

> **Antwortet das gewählte Modell leer, rechnet eedc mit `auto` weiter** (und protokolliert es). Stand Juli 2026 betrifft das **ECMWF Seamless**, **MeteoSwiss Seamless** und **ECMWF IFS (9 km)** — für diese liefert Open-Meteo keine Strahlungsdaten mehr. Die Modellwahl greift dort also nicht; die Prognose selbst bleibt vollständig.

---

## 5. Lernfaktor & Korrekturprofil — wie eedc dazulernt

Das ist der Teil, der eedc von einer reinen Wetter-API unterscheidet.

### 5.1 Der Lernfaktor (skalar)

eedc vergleicht über mehrere Tage Prognose und IST und bildet einen Korrekturfaktor `Σ(IST) / Σ(Prognose)`. Damit das robust ist:

- Es zählen **nur Tage mit Prognose > 0,5 kWh *und* IST > 0,5 kWh** (Nacht/Schlechtwetter raus).
- IST = nur echte PV-Erzeugung (Präfixe `pv_`/`bkw_`) — Batterie-Entladung oder WP-Verbrauch werden **nicht** mitgezählt (sonst sähe die Prognose künstlich besser aus).
- **Saisonale Kaskade:** bevorzugt gleicher Kalendermonat (≥ 15 Tage), sonst gleiches Quartal, sonst rollierend die letzten 30 Tage (≥ 7 Tage). Vorher: kein Faktor.
- Der Faktor ist auf **[0,5 ; 1,3]** begrenzt und ändert sich höchstens einmal pro Tag.

> Deshalb das **„7 von X Tagen"-Banner**: Vor 7 verwertbaren Tagen gibt es keinen Lernfaktor — die eedc-Spalte bleibt dann leer und zeigt einfach die OpenMeteo-Basis.

### 5.2 O1 + O2 — die heute aktive Kalibrierung

Der einfache Skalar gewichtet alle Tage gleich. eedc nutzt **live** eine verbesserte Variante (intern „O1+O2"):

- **O1 (Recency):** Tage jünger als 30 Tage zählen stärker (×1,3) — die Anlage „von heute" wiegt mehr als die von vor drei Monaten.
- **O2 (Trim-Mean):** die extremsten 10 % der Tages-Verhältnisse oben und unten werden verworfen — einzelne Ausreißertage (Verschattung, Sensorhänger) verzerren den Faktor nicht.

> **Hinweis:** Ältere Konzept-Dokumente beschreiben O1+O2 als „nur Diagnose, live läuft der alte Skalar". Das ist überholt — **O1+O2 ist die aktive Live-Kalibrierung** (mit Fallback auf den alten Skalar, falls O1+O2 mal keinen Wert liefert).

### 5.3 Das Korrekturprofil (Sonnenstand × Wetter)

Ein einzelner Faktor korrigiert nur die *Tagessumme*, nicht den *Tagesgang*. Wenn OpenMeteo z. B. systematisch vormittags zu hoch und nachmittags zu niedrig liegt, hilft ein Skalar nicht. Dafür baut eedc ein **mehrdimensionales Korrekturprofil**:

- Für jede Stunde wird der **Sonnenstand** (Azimut/Höhe in 10°-Bins) und die **Wetterklasse** (`klar` < 30 % Bewölkung, `diffus` > 70 %, sonst `wechselhaft`) bestimmt.
- Pro Kombination lernt eedc einen eigenen Korrekturfaktor (`Σ IST / Σ Prognose`, begrenzt auf [0,5 ; 1,3]).
- Im Live-Pfad gilt eine **Fallback-Kaskade**: erst das feine Sonnenstand-×-Wetter-Profil, dann ein gröberes Sonnenstand-Profil, dann der Skalar-Lernfaktor — je nachdem, wie viele Datenpunkte schon vorliegen.

Die **Korrekturprofil-Heatmap** in der Prognose-Auswertung visualisiert genau das (rot = Prognose war zu hoch, grün = zu niedrig, grau = passt).

#### Wogegen eedc vergleicht (seit 22.09.2026)

Verglichen wird das gemessene IST mit der **rohen** Wetterprognose — nicht mit der Zahl, die eedc dir angezeigt hat. Das klingt nach einer Feinheit, ist aber der Unterschied zwischen „richtig" und „dauerhaft 8 % zu hoch": Wer gegen die bereits korrigierte Vorhersage vergleicht, misst seine eigene Korrektur mit und landet auf der **Wurzel** des wahren Verhältnisses. Erntest du tatsächlich 85 % der Rohprognose, ergaben sich vorher Faktoren um 92 %.

Zwei Dinge gehören dazu:

- **Die Wechselrichter-Grenze zählt nicht als Fehler.** Wenn deine Module mittags mehr liefern, als der Wechselrichter abgeben darf, fehlt diese Energie im IST — aber nicht, weil die Prognose falsch lag. eedc vergleicht deshalb gegen die **gekappte** Rohprognose.
- **Die Umstellung wirkt über Nächte.** Jeder Bereich (Stunde bzw. Sonnenstand) behält seinen bisherigen Faktor, bis genug neue Vergleichstage für ihn aufgelaufen sind — es geht nichts verloren, und es springt nichts. Bereiche, die eine Jahreszeit lang nicht vorkommen, wandern entsprechend später mit.

#### Woraus eedc lernt — nur die PV

Gelernt wird aus der Erzeugung deiner PV-Module und Balkonkraftwerke. Hast du ein Gerät „Sonstiges" mit Erzeugungszähler (etwa ein BHKW oder ein Windrad), zählt seine Erzeugung dabei nicht mit — die Wetterprognose kennt nur die PV. Das gilt für alle Faktoren des Korrekturprofils und für die Korrekturprofil-Stratifizierung:

- An Tagen, deren Stunden eedc aus den Zählern liest, nimmt eedc je Stunde die Erzeugung der PV-Zähler. Eine Lücke eines PV-Zählers (die Energie mehrerer Stunden steht in einer) erkennt eedc auch dann, wenn der sonstige Erzeuger in dieser Zeit weiter geliefert hat; solche Stunden gehen nicht ins Lernen ein.
- An Tagen, die eedc aus seinen eigenen Stundenwerten gebildet hat, kennt eedc die PV einer Stunde nicht getrennt. Lief an so einem Tag ein sonstiger Erzeuger, lernt eedc aus dem Tag nur den Tagesfaktor, mit der Tagessumme der PV-Zähler; in die Stunden-, Sonnenstand- und Wetter-Faktoren geht der Tag nicht ein. eedc schätzt die PV der einzelnen Stunden nicht.

**Mit dem Update auf diese Version** löscht eedc einmal das gelernte Korrekturprofil jeder Anlage, die ein Gerät „Sonstiges" der Kategorie Erzeuger mit zugeordnetem Erzeugungszähler hat — die alten Faktoren hatten den Erzeuger als PV mitgelernt und lagen zu hoch. In der Nacht danach (02:30 Uhr) lernt eedc das Profil aus den gespeicherten Daten neu. Bis dahin rechnet die eedc-Prognose dieser Anlage nur mit dem Lernfaktor ([§5.1](#51-der-lernfaktor-skalar)). Wer nicht bis zur Nacht warten will, stößt den Lauf in *Auswertungen → Prognose* in der Karte „Korrekturprofil — Sonnenstand × Wetter" mit „Neu aggregieren" selbst an. Messwerte, Tages- und Stundenwerte bleiben unberührt.

**Was eedc nicht vorhersagt: die Erzeugung eines sonstigen Erzeugers.** Hast du ein Gerät „Sonstiges“ der Kategorie Erzeuger (etwa ein BHKW oder ein Windrad), sagt eedc dessen Erzeugung nicht voraus – die Prognose kennt nur deine PV-Module und Balkonkraftwerke. Die HA-Sensoren „Überschuss-Prognose heute“, die Fenster der Geräte („Warmwasser-Fenster ab“, „Günstige Heizstunden heute“, „Kühlfenster ab“, „Bestes Fenster ab“ eines Geräts „Sonstiges“), „Bestes Fenster ab“ der Anlage, „Arbitrage-Vorschlag“ und die Speicher-Vorschau („Speicher voll um“, „Speicher leer um“, „Speicher reicht bis Mitternacht“) rechnen deshalb ohne ihn: An Tagen, an denen der Erzeuger läuft, liegt der erwartete Überschuss um den Teil seines Stroms zu niedrig, den du nicht selbst verbrauchst, und der erwartete Bedarf aus Netz oder Speicher um den Teil zu hoch, den du selbst verbrauchst. Die gemessenen Sensoren wie „Überschuss heute“ enthalten seinen Strom. Das ist eine Grenze von eedc, kein Fehler deiner Daten.

#### Korrektur nur, wenn sie hilft

Die Korrektur soll die rohe Wetterprognose **verbessern**. Ob sie das tut, prüft eedc jeden Tag selbst: über die letzten 30 Tage vergleicht es den mittleren prozentualen Fehler (MAPE) der korrigierten Day-Ahead-Prognose mit dem der rohen OpenMeteo-Prognose. Liegt die Korrektur **mehr als 2 Prozentpunkte schlechter**, setzt eedc sie aus und zeigt die rohe Prognose — in der App, im Stundenprofil und in den HA-Sensoren. Wieder eingeschaltet wird sie, sobald sie höchstens noch 1 Punkt schlechter ist (dazwischen bleibt der bisherige Zustand, damit sie nicht von Tag zu Tag hin- und herspringt). Unter 14 vergleichbaren Tagen setzt eedc nie aus.

**Was du siehst:** nur wenn die Korrektur ausgesetzt ist, steht in *Auswertungen → Prognose* über dem Genauigkeits-Tracking eine Kopfzeile, z. B. *„Korrektur ausgesetzt — die letzten 30 Tage war die Korrektur schlechter als OpenMeteo roh (MAPE 24 % gegen 21 %); eedc zeigt bis auf Weiteres den Rohwert"*. Der Sensor „PV-Prognose heute" trägt die Attribute `korrektur_ausgesetzt`, `korrektur_mae_30_prozent` und `roh_mae_30_prozent`.

**Was weiterläuft:** das Lernen. eedc rechnet die Korrektur auch im ausgesetzten Zustand jeden Tag mit, hält sie fest und lernt weiter — so merkt der Wächter von selbst, wenn sie wieder hilft. Für den Vergleich braucht er die Tagesreihe der rohen Prognose; an Installationen, die sie noch nicht aufgezeichnet haben, bleibt die Korrektur einfach an.

#### Rest heute — nachgeführt aus dem gemessenen Vormittag

Das Korrekturprofil lernt über Wochen; es weiß am Morgen nicht, dass **heute** Nebel liegt. Den Tag selbst misst eedc aber stündlich mit. Deshalb führt eedc den **Rest des Tages** nach, sobald etwa ein Zehntel der Tagesprognose vorbei ist (und mindestens 1 kWh):

- eedc vergleicht das **bisher Erzeugte** mit der **Prognose bis zur selben Stunde** — bis zu der Stunde, für die der Zähler schon geliefert hat, nicht bis zur Uhr. Liegt der Tag bei 60 % der Prognose, ist das ein Hinweis auf den Rest. Als „bisher erzeugt" zählen dabei nur die PV-Module und Balkonkraftwerke, nicht ein BHKW oder ein anderer Erzeuger, den du als „Sonstiges" mit Erzeugungszähler angelegt hast — die Prognose kennt nur die Sonne. Grenze: fehlen einem der Zähler für PV, Netz, Speicher oder sonstige Erzeuger die Stunden von heute (eedc rechnet den Tag dann aus seinen eigenen Stundenwerten statt aus den Zählerstunden von Home Assistant bzw. MQTT), zeigt die Stundenkurve „Ist" unter *Auswertungen → Prognose* PV und sonstige Erzeuger zusammen — die Summe „bisher erzeugt" zählt auch dann nur die PV.
- Der Rest wird mit einem **Faktor** skaliert — **gedämpft**, solange erst wenig vom Tag vorbei ist (ein trüber Morgen sagt wenig über den Nachmittag), und höchstens auf das **0,4- bis 1,6-Fache**. Trifft der Tag die Prognose, bleibt der Faktor 1,0.
- Gemessen an einer Anlage von September bis November: um 11 Uhr sinkt der Fehler der Tageszahl im Oktober/November von rund 25 % auf rund 20 %, an Nebeltagen auf die Hälfte.

**Was du siehst:** In *Cockpit → Live* (Solar-Aussicht) folgen „verbleibend" und die Kopfzahl „Tag läuft auf ~X kWh hinaus" dem nachgeführten Rest; verschiebt die Nachführung den Rest um mindestens 5 %, steht darunter ein Satz wie *„Rest nach dem bisherigen Tag um 23 % gesenkt"*. Die HA-Sensoren **„PV-Prognose Rest heute"** und **„PV-Prognose heute (nachgeführt)"** tragen den nachgeführten Wert und das Attribut `nachfuehr_faktor`; „Rest heute" zusätzlich `rest_modell_kwh`, den Rest ohne Nachführung. Der Zeitpunkt **Mittag** im Genauigkeits-Tracking ([§6](#6-genauigkeits-tracking-mape--bias)) hält diesen nachgeführten Stand fest, und der Sensor **„Speicher voll um"** rechnet die Stunden ab jetzt mit derselben nachgeführten Prognose.

**Wann die HA-Sensoren den neuen Stand haben:** eedc übernimmt eine abgeschlossene Stunde um fünf nach. Hat eedc zur vollen Stunde an Home Assistant veröffentlicht, veröffentlicht es deshalb kurz nach fünf nach noch einmal — dann stehen „PV-Prognose heute (nachgeführt)", „PV-Prognose Rest heute", „Prognose-Abweichung heute", „Speicher voll um" und die Überschuss-Sensoren auf der eben abgeschlossenen Stunde. Bis v4.3.7 standen sie bis zum nächsten Versand eine Stunde hinter der Messung. Eine Automation, die auf eine Änderung dieser Sensoren reagiert, kann dadurch zweimal je Stunde auslösen. Keinen zweiten Versand gibt es beim Takt von 5 Minuten (der nächste Versand kommt ohnehin um zehn nach) und bei einem Takt, der nicht auf die Uhr passt (z. B. 90 Minuten); Einzelheiten und Grenzen in der [Sensor-Referenz](SENSOR-REFERENZ.md#börsenpreis-trigger-eedc_preis_).

**Wie „Tag läuft auf ~X kWh hinaus" entsteht:** gemessen ist der Tag nur bis zu der Stunde, die Home Assistant schon abgeschlossen und eedc übernommen hat — tagsüber meist eine, manchmal zwei Stunden hinter der Uhr. Die Zahl ist deshalb das bisher **gemessene** IST plus die nachgeführte Prognose **aller Stunden danach**: auch die Stunde(n) zwischen der letzten Messung und jetzt zählen mit ihrer Prognose, nicht mit einem Messwert. „Rest heute" dagegen zählt ab der Uhr. Darum ergibt „bisher erzeugt + Rest heute" die Kopfzahl erst, wenn die Messung die Uhr eingeholt hat. Dasselbe gilt für „verbleibend" in *Auswertungen → Prognose* (je Quelle, ohne Nachführ-Faktor) und für die Kopfzahl, wenn Solcast oder SFML als Quelle gewählt ist. Bis v4.3.6 fehlten diese Stunden in der Zahl, sie lag tagsüber um ein bis zwei Stunden Erzeugung zu niedrig.

**Was bleibt, wie es ist:** „PV-Prognose heute" und sein Stundenprofil (die Prognose, an der morgens geplant und abends gemessen wird), die Vormittag-/Nachmittag-Sensoren, der Abregelungs-Rest (die Kappung an der Wechselrichter-Grenze skaliert nicht mit einem Faktor) und die Abweichungs-Ampel — sie ist der Vergleich, aus dem die Nachführung entsteht. Mit Solcast oder SFML als gewählter Quelle folgt der Rest in der Live-Sicht dieser Quelle; die Nachführung gilt dem eedc-Rest (die HA-Sensoren rechnen immer mit eedc).

---

## 6. Genauigkeits-Tracking (MAPE & Bias)

eedc trennt zwei Fehlerarten — das ist entscheidend für die Deutung:

| Kennzahl | Bedeutung |
|----------|-----------|
| **MAPE** (Mean Absolute Percentage Error) | wie groß die **Streuung** ist — im Mittel daneben, egal in welche Richtung, in % vom IST des Tages. |
| **Bias (MPE)** (Mean Percentage Error) | der **systematische** Versatz. **Positiv = Prognose war zu hoch**, negativ = zu niedrig. |

Faustregel für die Deutung:

- **|Bias| ≪ MAPE** → die Prognose streut, aber im Mittel stimmt sie → reines Wetterrauschen, ein Lernfaktor hilft kaum.
- **|Bias| ≈ MAPE** → systematischer Versatz → genau hier wirkt der Lernfaktor / das Korrekturprofil.

Der Bias ist in der UI **neutral grau** gefärbt: ein Vorzeichen ist eine Information, keine „schlechte Note". Die Tabelle zeigt MAPE und Bias für OpenMeteo, eedc und Solcast nebeneinander. Fehlt für einen Tag der aufgezeichnete Stand einer Quelle, steht dort gedimmt **„nicht erhoben"** — kein Strich, der wie 0 aussieht, und keine nachträglich gerechnete Zahl.

**Die Tagestabelle darunter spricht dieselbe Sprache wie der Stundenvergleich:** je Quelle eine Wert- und eine **Δ**-Spalte, die Abweichung absolut in kWh mit der relativen Angabe in Klammern. Bis v4.0.8 stand hier nur der relative Wert („+16 %") — dieselben vier Tage, die auch im 7-Tage-Vergleich stehen, wurden damit auf einer Seite in zwei verschiedenen Sprachen beschrieben.

Im Diagnose-Modus zeigt eedc zusätzlich die **Asymmetrie** — getrennt, wie stark und an wie vielen Tagen die Prognose *über* bzw. *unter* dem IST lag. So wird z. B. ein reiner Vormittags-Bias sichtbar.

> **Welcher Prognosewert geht in die Genauigkeit ein? — der Umschalter „Zeitpunkt: Day-Ahead | Mittag | Abend".** Jede Prognose ändert sich über den Tag: der Anzeige-Wert rollt mit dem Wetterdienst mit, und Solcast führt seinen Tageswert über die Home-Assistant-Integration tagsüber sogar per **Satellit** nach — abends weiß Solcast also schon, wie der Tag gelaufen ist (mit eigenem API-Schlüssel nicht: siehe unten). Ein fairer Vergleich braucht deshalb für alle Quellen **denselben Zeitpunkt**:
>
> - **Day-Ahead** (Standard) — der Stand in der Nacht, bevor der Tag beginnt: die Summe des Stundenprofils, das eedc beim ersten Prognose-Abruf des Tages festhält. Für **eedc, OpenMeteo und Solcast** ist das der erste Lauf nach Mitternacht (spätestens 00:45). **SFML** hält eedc beim ersten Aufruf der Live-Sicht des Tages fest — ebenso **Solcast an Tagen vor dem Update auf diese Version**. Day-Ahead vergleicht gleich lange Vorlaufzeiten und ist deshalb die Zahl, an der sich die Quellen messen lassen.
> - **Mittag** — der Stand um die Tagesmitte: eedc hält ihn beim ersten Prognose-Lauf zwischen 12:00 und 14:00 fest (der Hintergrund-Abruf läuft alle 45 Minuten, der Stand ist also spätestens um 12:45 da; öffnest du die Live-Sicht vorher, schon dann). Läuft eedc über Mittag nicht – etwa weil Home Assistant aus war –, bleibt der Tag beim Zeitpunkt Mittag „nicht erhoben“: ein Stand vom Nachmittag oder Abend wäre kein Mittagsstand. Für **eedc** ist es die Zahl „Tag läuft auf ~X kWh hinaus" — das bis zur letzten gemessenen Stunde **gemessene** IST plus die nach dem Vormittag [nachgeführte Prognose](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag) aller Stunden danach; für **Solcast** über die Home-Assistant-Integration der per Satellit nachgeführte Tageswert; für **OpenMeteo** der Modelllauf um diese Zeit. Mittag zeigt, wie gut eine Quelle den Tag einschätzt, wenn der Vormittag schon gelaufen ist. Den Mittagsstand zeichnet eedc erst ab dieser Version auf — ältere Tage zeigen „nicht erhoben". Die eedc-Mittagsstände bis v4.3.6 lagen um ein bis zwei Stunden Erzeugung zu niedrig ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)); das Update leert sie einmalig, die eedc-Spalte zeigt für diese Tage „nicht erhoben“, die anderen Quellen behalten ihren Mittagsstand. Hast du ein Gerät „Sonstiges“ mit Erzeugungszähler (etwa ein BHKW), liegt der eedc-Mittagsstand der Tage, an denen es lief, zwischen dem Update auf v4.3.7 und dem auf die nächste Version zu hoch — eedc zählte seine Erzeugung dort als PV mit ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)); eedc leert diese Stände nicht.
> - **Abend** — der nach Sonnenuntergang eingefrorene Stand: der Tageswert rollt mit, bis der Tag konvergiert ist, und wird dann festgeschrieben. Bei Solcast über die Home-Assistant-Integration enthält er die Satelliten-Nachführung des Tages; ein Abend-Vergleich zeigt also, wie gut eine Quelle **nachgeführt** hat, nicht wie gut sie **vorhergesagt** hat.
>
> ⚠ **Solcast mit eigenem API-Schlüssel** (Standalone, nicht über die Home-Assistant-Integration): Solcast liefert dort die Vorhersage ab dem Abruf. Nach Sonnenaufgang ist der Solcast-Wert für heute deshalb nur der **Rest des Tages ab dem Abruf** — und genau dieser Rest steht dann im Stand „Mittag" und im Stand „Abend" (benannte Grenze, eedc ergänzt den vergangenen Teil des Tages nicht). Für Solcast mit eigenem Schlüssel sind **Mittag** und **Abend** deshalb nicht belastbar; **Day-Ahead** (der erste Abruf nach Mitternacht, vor Sonnenaufgang) schon.
>
> **Die eedc-Spalte ist die Prognose, die eedc an dem Tag angezeigt hat** (der eine Rechenweg aus [§2.2](#22-eedc-kalibriert--die-default-quelle), mit Korrekturprofil). Bis zu dieser Version stand dort die OpenMeteo-Prognose mal dem *heutigen* Lernfaktor, rückwirkend für alle Tage — eine Zahl, die eedc an keinem dieser Tage gezeigt hat. Den eedc-Abendstand zeichnet eedc erst ab dieser Version auf; ältere Tage zeigen im Zeitpunkt „Abend" für eedc „nicht erhoben". Die Day-Ahead-Profile liegen dagegen auch für zurückliegende Tage vor.
>
> ⚠ **OpenMeteo wechselt mit dem Zeitpunkt die Größe** (benannte Grenze): Day-Ahead ist an Anlagen mit AC-Grenze die an der Wechselrichter-Leistung **gekappte** Rohreihe, der Abendstand die **ungekappte** Roh-Tagessumme. An Anlagen ohne Kappung ist es dieselbe Größe.
>
> Die Abweichungs-Ampel der HA-Sensoren (`mae_30_tage_prozent`) rechnet mit dem eedc-Day-Ahead-Stand — ohne aufgezeichnete Day-Ahead-Profile gibt es keine Schwelle und keine Ampel.

**Welche Quelle trifft an deiner Anlage am besten?** Unter den Kennzahlen steht je Zeitpunkt ein Satz, z. B. *„Zum Zeitpunkt Day-Ahead trifft an dieser Anlage **Solcast** am besten (MAPE 12,8 % gegen eedc 15,5 %)"*. eedc vergleicht dafür eedc, OpenMeteo und Solcast über die Tage des gewählten Zeitraums — erst ab **14 Tagen** mit Werten, sonst steht der Satz nicht da (SFML bleibt wie oben außen vor). Liegt Solcast vorn und ist nicht deine gewählte Quelle, nennt der Satz den Weg: Solcast kann unter [Einstellungen → Stammdaten → Anlage](HANDBUCH_EINSTELLUNGEN.md#21-anlage) als „PV-Prognose-Quelle“ gewählt werden. eedc empfiehlt die bessere Quelle, statt sie zu verschweigen.

---

## 7. Was du konfigurieren musst (Abhängigkeiten)

| Voraussetzung | Wofür | Fehlt → |
|---------------|-------|---------|
| **Koordinaten** (Breite/Länge) | jede OpenMeteo-/eedc-/PVGIS-Prognose | keine Prognose; Daten-Checker meldet es |
| **PV-Leistung (kWp)** | jede Ertragsumrechnung, Performance Ratio | keine Prognose; Daten-Checker meldet „Anlagenleistung fehlt" |
| **Anschaffungs-/Stilllegungsdatum je Komponente** | Prognose je Tag (Rückbau/Erweiterung), Amortisationskurve | ohne Anschaffungsdatum zählt die Komponente auch vor der Anschaffung mit — der Daten-Checker meldet es als **Fehler** |
| **Ausrichtung & Neigung je String** | korrekte GTI-Projektion | Default Süd/35° → systematischer Bias |
| **Systemverluste** (Solarprognose-Eintrag) | Ertragshöhe | Default 14 %; bei PR > 1,1 Hinweis im Daten-Checker |
| **Zugeordnete PV-Zähler (IST)** | IST-Spalte, Lernfaktor, Korrekturprofil, Genauigkeit | alles Lern-/Vergleichsbezogene bleibt leer |
| **≥ 7 Tage mit IST > 0,5 kWh** | eedc-Lernfaktor | eedc-Spalte zeigt „—", Restzeit-Banner |
| **Solcast-Key / HA-Integration** (optional) | Solcast-Spalte | still Fallback auf eedc + Hinweistext |
| **Wettermodell** (pro Anlage) | Mehrtagessicht | `auto` = sinnvoller Default |

Kurz: **Stammdaten (kWp, Koordinaten, Ausrichtung) + zugeordnete PV-Zähler** sind die Pflicht. Solcast ist Kür. Stammdaten pflegst du unter [Einstellungen → Stammdaten](HANDBUCH_EINSTELLUNGEN.md#2-stammdaten), die Zähler-Zuordnung unter [Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung).

---

## 8. Bekannte Probleme & Fehlerbilder

| Symptom | Ursache | Was tun |
|---------|---------|---------|
| **eedc-Spalte leer / „X von 7 Tagen"** | noch keine 7 verwertbaren IST-Tage | abwarten — eedc zeigt solange die OpenMeteo-Basis. Prüfen, dass der PV-Zähler zugeordnet ist. |
| **eedc im Genauigkeits-Tracking deutlich schlechter als Solcast** | im Zeitpunkt „Abend" enthält Solcast (über die Home-Assistant-Integration) die Satelliten-Nachführung des Tages — eedc nicht | auf **Day-Ahead** umschalten: dort vergleichen beide gleich lange Vorlaufzeiten. Day-Ahead liegen eedc und Solcast typischerweise in derselben Liga. Der Zeitpunkt **Mittag** zeigt, wo eedc mit dem gemessenen Vormittag steht. |
| **Kopfzeile „Korrektur ausgesetzt"** | die gelernte Korrektur war in den letzten 30 Tagen schlechter als die rohe Wetterprognose | nichts zu tun — eedc zeigt so lange die rohe Prognose und schaltet die Korrektur von selbst wieder ein, sobald sie wieder hilft ([§5.3](#53-das-korrekturprofil-sonnenstand--wetter)). |
| **Prognose systematisch zu hoch/niedrig** | falsche Ausrichtung/Neigung, oder Lernfaktor noch im Aufbau | Ausrichtung/Neigung je String korrekt pflegen; Bias im Genauigkeits-Tracking beobachten — das Korrekturprofil zieht nach. |
| **Vormittags daneben, Tagessumme stimmt** | OpenMeteo-Tagesgang-Bias; ein Skalar korrigiert nur die Summe | das Sonnenstand-×-Wetter-Korrekturprofil greift hier — sichtbar in der Heatmap und der Asymmetrie-Diagnose. |
| **Performance Ratio > 1** | nur bei alten Versionen (GHI statt GTI) | auf aktuelle Version updaten; danach betroffene Tage neu aggregieren. |
| **Prognose-/IST-Linien um eine Stunde versetzt** | Slot-Versatz zwischen Quellen (Backward-Konvention) | in aktuellen Versionen einheitlich; nach Update auf v3.20.0 ggf. einmal den Verlauf neu berechnen. Die IST-Kurve in Cockpit → Live „Wetter heute" ist seit v4.0.6 behoben; an Tagen aus den gespeicherten Stundenwerten aus Home Assistant lag die gemessene Kurve im Stundenvergleich bis zu dieser Version eine Stunde vor der Prognose, und die Abweichungs-Ampel meldete am Vormittag zu viel (N-784) — jetzt liegt jede Stunde auf ihrem Prognose-Wert. |
| **„Rest heute" kleiner (oder größer) als die Summe der restlichen Stunden im Stundenprofil** | die Nachführung: der Rest folgt dem gemessenen Vormittag, das Stundenprofil von „PV-Prognose heute" bleibt die Prognose | kein Fehler — das Attribut `nachfuehr_faktor` sagt, um wie viel; `rest_modell_kwh` ist der Rest ohne Nachführung ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)). „Speicher voll um" folgt demselben Faktor, die Tagesprognose mit Batteriesimulation in *Cockpit → Aussicht* rechnet mit dem Stundenprofil. |
| **Solcast-Spalte fehlt** | kein Key (Standalone) / HA-Integration nicht da / Tageslimit erreicht | Status-Hinweis im Tab beachten; Key + Resource-IDs unter [Einstellungen → Stammdaten → Solarprognose](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose) prüfen. |
| **IST-Lücken im Tagesverlauf** | PV-Stundenwert fehlt (kein Zähler / HA-Neustart) | betroffenen Tag über die [Reparatur-Werkbank](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege) neu aggregieren. |
| **Keine Prognose, „keine Koordinaten"** | Standort fehlt in den Stammdaten | Koordinaten unter [Einstellungen → Stammdaten → Anlage](HANDBUCH_EINSTELLUNGEN.md#21-anlage) eintragen. |
| **Die 14-Tage-Balken sind seit dem Update kleiner** | sie zeigen jetzt die **kalibrierte** eedc-Prognose statt der rohen Wetterdienst-Zahl | kein Fehler — die Balken stimmen jetzt mit dem Prognosen-Vergleich und den HA-Sensoren überein. Typisch 5–15 % niedriger, je nach gelernter Korrektur. |
| **Hinweis „nur N von M Teilanlagen geliefert"** | ein Wetterabruf für eine Ausrichtung ist ausgefallen | neu laden; die Prognose ist meist beim nächsten Versuch vollständig. Der angezeigte Wert ist echt, aber zu niedrig. |
| **Stundenwerte weichen von früher ab (mehrere Ausrichtungen)** | Ersatz-Rechenweg und Roh-Kurve fächern seit v4.0.1 je Ausrichtung auf, statt die Gesamtleistung auf *eine* Dachfläche zu rechnen | kein Fehler — Kurve, Summenzeile und Tageswert sind jetzt deckungsgleich. Anlagen mit einer Ausrichtung sehen keinen Unterschied. |

### Robustheit

Die Vergleichssicht ruft alle Quellen **parallel** ab. Hängt eine Quelle (Solcast-Timeout, OpenMeteo langsam), bricht nicht der ganze Tab ab — die betroffene Spalte bleibt einfach leer, die übrigen werden angezeigt.

> **Zusammenhang im Blick behalten:** Prognose-Probleme haben oft ihre Wurzel im IST. Wenn die Genauigkeit unerklärlich schlecht ist, lohnt der Blick ins [Energieprofil](HANDBUCH_ENERGIEPROFIL.md) und den [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) — stimmt das IST nicht, kann auch die beste Prognose nicht „richtig" aussehen.

---

*Letzte Aktualisierung: 2026-12-10 (sonstiger Erzeuger: eedc sagt seine Erzeugung nicht voraus); 2026-12-09 (Rest heute nachgeführt: „bisher erzeugt" ohne sonstige Erzeuger; Mittagsstände mit BHKW zwischen v4.3.7 und der nächsten Version; Korrekturprofil lernt nur aus der PV, einmaliges Leeren an Anlagen mit Erzeuger „Sonstiges")*
