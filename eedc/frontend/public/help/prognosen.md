
# eedc Handbuch — Prognosen

> Dieses Handbuch ist Teil der eedc-Dokumentation.
> Siehe auch: [Energieprofil](HANDBUCH_ENERGIEPROFIL.md) | [Teil III: Einstellungen & Datenquellen](HANDBUCH_EINSTELLUNGEN.md) | [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) | [Berechnungen & Kennzahlen](BERECHNUNGEN.md) | [Sensor-Referenz](SENSOR-REFERENZ.md) | [Glossar](GLOSSAR.md)

---

## Inhaltsverzeichnis

1. [Was sind die Prognosen?](#1-was-sind-die-prognosen)
2. [Die fünf Quellen — und woher sie kommen](#2-die-fünf-quellen--und-woher-sie-kommen)
3. [Wo die Prognosen in der App erscheinen](#3-wo-die-prognosen-in-der-app-erscheinen)
4. [Die Physik dahinter — GTI, Ausrichtung, Wettermodell](#4-die-physik-dahinter--gti-ausrichtung-wettermodell)
5. [Lernfaktor & Korrekturprofil — wie eedc dazulernt](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)
6. [Prognosegüte — wie gut die Prognosen getroffen haben](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)
7. [Was du konfigurieren musst (Abhängigkeiten)](#7-was-du-konfigurieren-musst-abhängigkeiten)
8. [Bekannte Probleme & Fehlerbilder](#8-bekannte-probleme--fehlerbilder)
9. [Grenzen — was eedc nicht vorhersagt oder nicht misst](#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst)

---

## 1. Was sind die Prognosen?

Die Prognosen schätzen, **wie viel PV-Strom deine Anlage erzeugen wird** — für heute, morgen, übermorgen und auf längere Sicht. eedc verlässt sich dabei nicht auf eine einzige Quelle, sondern **vergleicht mehrere nebeneinander** und misst laufend, welche bei *deiner* Anlage am besten trifft.

Der Kern-Gedanke: Eine Prognose ist nur so gut, wie sie zur Realität passt. Deshalb stellt eedc jeder Prognose den **tatsächlich gemessenen Ertrag (IST)** gegenüber, lernt aus der Abweichung (**Lernfaktor / Korrekturprofil**) und macht die verbleibende Ungenauigkeit transparent sichtbar (**Prognosegüte**).

> **Wichtigste Abhängigkeit vorweg:** Ohne **zugeordnete PV-Zähler** gibt es kein IST — und ohne IST kann eedc weder lernen noch die Prognosegüte zeigen. Die Prognosen hängen also direkt am [Energieprofil](HANDBUCH_ENERGIEPROFIL.md). Die Feld-Zuordnung pflegst du unter [Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung).

---

## 2. Die fünf Quellen — und woher sie kommen

eedc kennt fünf Prognosequellen. Jede wird gleich behandelt: gegen den gemessenen Ertrag (IST) gestellt und mit denselben Kennzahlen gemessen ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)).

| Quelle | Herkunft | API-Key nötig? | Besonderheit |
|--------|----------|----------------|--------------|
| **OpenMeteo** | Wetter-API Open-Meteo (Globalstrahlung auf die geneigte Modulfläche, GTI) | nein | immer verfügbar, die Basis aller eigenen Berechnungen |
| **eedc** | OpenMeteo **× Lernfaktor** deiner Anlage | nein | die kalibrierte Default-Quelle (siehe [§5](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)) |
| **Solcast** | Solcast-Forecast über die Integration in Home Assistant (optional) | nein, braucht ein verbundenes Home Assistant (einen eigenen Schlüssel kann man in eedc nicht eintragen, §2.3) | liefert Konfidenzband p10–p90 |
| **SFML** | Solar Forecast ML, Integration in Home Assistant (optional) | nein, braucht ein verbundenes Home Assistant | eigenes Stundenprofil für drei Tage |
| **NoxCast** | NoxCast, Integration in Home Assistant (optional) | nein, braucht ein verbundenes Home Assistant | eigenes Stundenprofil für drei Tage, eigene Spanne (p10–p90) für heute und morgen |
| **IST** | dein gemessener Ertrag aus dem Energieprofil | — | die Referenz, an der sich alles misst |

Im Block **„Tages-/Stundenprofil"** unter *Auswertungen → Prognose* stehen OpenMeteo, eedc und Solcast nebeneinander — jede mit ihrem Wert und, direkt daneben unter **Δ**, ihrer Abweichung zum IST. SFML steht dort mit Wert und **Δ**, wenn es die Prognosequelle der Anlage ist; NoxCast hat dort keine eigene Spalte. In der **Prognosegüte**, im **Fehlerkalender** und in **„Stände eines Tages"** stehen alle fünf ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)). Für SFML, NoxCast und Solcast über Home Assistant gilt bei mehreren Anlagen eine eigene Regel ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

### 2.1 OpenMeteo (roh) — die Basis

eedc holt von Open-Meteo die **GTI** (Strahlung auf die geneigte Modulfläche), dazu Temperatur, Bewölkung, Niederschlag und Wettercode. Aktualisierung alle ~45 Minuten, kein API-Key, keine Konfiguration nötig außer den Anlagendaten. OpenMeteo ist **die Grundlage**, auf der eedc seine eigene Prognose aufbaut.

### 2.2 eedc (kalibriert) — die Default-Quelle

> **eedc = OpenMeteo × Lernfaktor.**

Die „eedc"-Spalte ist **kein eigenes Wettermodell**, sondern die OpenMeteo-Prognose, korrigiert um das, was eedc aus dem Vergleich Prognose↔IST über deine konkrete Anlage gelernt hat. Im Live-Pfad wird statt eines einzelnen Faktors sogar ein **stündliches Korrekturprofil** angewendet (siehe [§5](#5-lernfaktor--korrekturprofil--wie-eedc-dazulernt)). Diese Quelle ist der Standard.

> **Ein Wert überall.** Die „PV-Tagesprognose heute" (und Rest heute, morgen/übermorgen, Vor-/Nachmittag, Stundenprofil) wird über **einen** kanonischen Rechenweg gebildet und ist deshalb auf **allen** Sichten identisch — Cockpit/Live, Aussicht, Auswertungen, die „eedc"-Spalte im Prognosen-Vergleich, der gespeicherte Tageswert **und** die MQTT-Sensoren. Bei mehreren Dachflächen (z. B. Ost/West) wird jede Orientierung getrennt gerechnet und dann summiert (Multi-String); die Korrektur sitzt **pro Stunden-Slot auf der Energie** (Tageswert = Summe der Stunden-Slots). Der Wert **rollt** über den Tag mit OpenMeteo mit — aber überall **synchron**, nicht mehr je Seite anders.
>
> ⚠ **Das gilt für die eedc-Quelle — sie ist der Standard.** Hast du **Solcast, SFML oder NoxCast** eingestellt, folgen die Sichten deiner Wahl (siehe [§2.3](#23-solcast--optional-dritte-meinung) und [§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)), die **HA-/MQTT-Sensoren dagegen tragen weiterhin immer die eedc-eigene Prognose**. Beides ist beabsichtigt: Solcast, SFML und NoxCast liegen über ihre eigene HA-Integration ohnehin nativ in Home Assistant — ein zweiter Export wäre eine zweite Driftstelle. Bildschirm und Sensor zeigen dann also **bewusst** verschiedene Zahlen; die [Sensor-Referenz](SENSOR-REFERENZ.md) sagt es an der Stelle noch einmal.

### 2.3 Solcast — optional, dritte Meinung

Solcast ist ein spezialisierter PV-Forecast-Dienst und liefert ein Konfidenzband (p10/p50/p90). Wie eedc ihn anbindet, hängt von der Installation ab:

- **HA-Add-on:** über die Solcast-HACS-Integration (BJReplay), automatisch erkannt. **Kein** eigener Key in eedc nötig. Die beiden Einschränkungen des eigenen Schlüssels unten gelten hier nicht.
- **Eigener API-Schlüssel (Solcast-REST-API mit `api_key` und `resource_ids`):** eedc kann so abrufen, hat aber **kein Eingabefeld** dafür — weder in den Stammdaten noch in den Datenquellen. Wer eedc ohne Home Assistant betreibt, bekommt Solcast deshalb derzeit nicht; mit der Wahl „Solcast“ rechnet eedc dort mit der eigenen Prognose. Für eine Anlage, die den Schlüssel trägt (etwa aus einem älteren Datenbestand), gelten zwei Einschränkungen:
  - **Der Wert für heute ist nach Sonnenaufgang der Rest des Tages.** Solcast liefert über diesen Zugang die Vorhersage ab dem Zeitpunkt des Abrufs; den schon vergangenen Teil des Tages holt eedc nicht dazu. Nach Sonnenaufgang zeigt eedc als Solcast-Wert für heute deshalb nur den Rest des Tages ab dem letzten Abruf (an einer Testanlage um 13 Uhr 2,2 statt 8,0 kWh), und die Stände **Mittag** und **Abend** der Prognosegüte sind für Solcast hier nicht belastbar — der Stand **Vortag** schon ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)). Morgen und die Tage danach kommen ganz.
  - **Abrufe:** der freie Zugang erlaubt 10 Abrufe je Tag. eedc fragt je Solcast-Dachfläche etwa alle zwei Stunden, das sind 11 Abrufe am Tag, mit dauernd offener Live-Sicht 12 — die letzten kann Solcast ablehnen. Den Solcast-Wert hält eedc nur im Arbeitsspeicher; nach einem Neustart fragt es neu.

Solcast läuft **ohne** Lernfaktor (es ist bereits ein fertig kalibrierter Dienst). Ist Home Assistant nicht erreichbar oder liefert Solcast für heute keine Daten, fällt eedc still auf die eedc-Quelle zurück und zeigt einen Hinweistext.

> **Jeder Tag bekommt den Stundenverlauf, den Solcast für ihn liefert.** Die HA-Integration führt je
> Tages-Sensor ein eigenes Detailprofil, der API-Zugang liefert sieben Tage am Stück — eedc wertet
> beides aus. Wo die Quelle für einen Tag **nur die Tagesmenge** kennt, zeigt eedc weiterhin das
> heutige Profil als **Näherung** und sagt es in der Antwort dazu; die Tagessumme kann davon
> abweichen. Bis v4.0.8 galt das für **jeden** Tag außer heute — auch für morgen, obwohl die Quelle
> dafür längst ein eigenes Profil lieferte (#357). Wirksam wird der Unterschied ohne Zutun beim
> nächsten Abruf.

### 2.4 IST — die Referenz

Der tatsächliche Ertrag kommt aus dem [Energieprofil](HANDBUCH_ENERGIEPROFIL.md): stündlich aus den PV-Stundenwerten, als Tagessumme über alle Komponenten mit Präfix `pv_`/`bkw_`. Fehlt der PV-Zähler, ist IST unvollständig (eedc markiert betroffene Stunden als Lücke) — und damit fällt die Lerngrundlage weg.

### 2.5 SFML und NoxCast — Prognosen aus Home Assistant <a name="25-sfml-solar-forecast-ml--sichtbar-aber-bewusst-nicht-bewertet"></a>

> **Zwei verschiedene Dinge nicht verwechseln:** Die **Prognosegüte** ist die *Beurteilung* (welche Quelle wie weit danebenlag, [§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)). Davon getrennt gibt es die **operative Prognosequelle** — die *eine* Quelle, die deine Tagesprognose, Batteriesimulation und die Anzeige in *Cockpit → Live* und *Cockpit → Aussicht* tatsächlich speist. Diese wählst du unter **Einstellungen → Stammdaten → Anlage** im Feld **„PV-Prognose-Quelle für diese Anlage"**.

Als operative Prognosequelle stehen zur Wahl:

- **eedc-optimiert (Standard)** — OpenMeteo × Lernfaktor.
- **Solcast (pur, ohne Korrektur)**.
- **SFML (pur, aus Home Assistant)** — Solar Forecast ML, die HA-Integration von Tom-HA, pur und ohne eedc-Korrektur (das ML-Modell kalibriert sich selbst). **Steht zur Wahl, wenn Home Assistant verbunden ist** — als Add-on oder über einen langlebigen Zugriffstoken — **und eedc die Integration erkennt**; sonst steht die Option nicht in der Liste.
- **NoxCast (pur, aus Home Assistant)** — die Prognose der NoxCast-Integration in Home Assistant, ohne eedc-Korrektur. **Steht zur Wahl, wenn Home Assistant verbunden ist und eedc die NoxCast-Sensoren erkennt**; ist NoxCast vorhanden, aber nicht verwendbar (etwa mehrere NoxCast-Systeme), steht die Option gesperrt und nennt den Grund, sonst steht sie nicht in der Liste.

SFML und NoxCast stehen nur in der Liste, wenn eedc ihre Integration in Home Assistant erkennt; fehlt eine, sagt ein Satz unter dem Feld, warum (nicht verbunden, Erkennung läuft noch, nicht abrufbar, nicht erkannt). Nach dem Einrichten in Home Assistant kann die Erkennung bis zu 20 Minuten dauern — öffne das Formular danach neu. Eine schon gespeicherte Wahl bleibt in der Liste stehen — ist die Quelle nicht erkannt, gesperrt und mit dem Grund.

Liefert die gewählte Quelle aus Home Assistant (SFML, NoxCast oder Solcast über die Integration) für heute keinen Wert — etwa weil Home Assistant nicht erreichbar ist —, rechnet eedc mit der eigenen Prognose und sagt es an der Stelle. Der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#prognosequelle_liefert_nicht) nennt das als Hinweis «Die gewählte Prognosequelle … liefert keine Werte», mit dem Grund und dem Knopf **«Anlage bearbeiten»** zu diesem Feld.

**SFML und NoxCast zählen wie jede Quelle.** Sie stehen in der Prognosegüte, im Fehlerkalender, in „Nach Wetterlage und Monat" und in „Stände eines Tages" mit denselben Kennzahlen wie die übrigen Quellen ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)). Ist SFML die Prognosequelle der Anlage, zeigen der Stundenvergleich, der 7-Tage-Vergleich und der Tagesverlauf im Block „Tages-/Stundenprofil" zusätzlich eine **SFML**-Spalte bzw. -Kurve, mit Wert und **Δ** wie die übrigen Quellen.

**Woher die Werte zurückliegender Tage kommen.** Home Assistant hält von SFML und NoxCast keine früheren Prognosen vor. eedc schreibt deshalb jede Stunde mit, was jede Quelle für heute, morgen und übermorgen erwartet (die *Mitschrift*), und misst die Prognosegüte von SFML und NoxCast nur an diesen mitgeschriebenen Ständen. Es gibt sie erst ab dem Update auf v4.4.0, nur für Stunden, in denen eedc lief und Home Assistant erreichbar war, und nur an Anlagen mit Koordinaten und einem aktiven PV-Modul oder Balkonkraftwerk mit eingetragener Leistung (kWp). Für den Stand „Vortag" nimmt eedc bei SFML und NoxCast den letzten Stand des Vortags; SFML legt den Wert für morgen am Morgen fest und ändert ihn danach nicht mehr.

**NoxCast und „heute" — zwei Werte.** NoxCast führt für heute zwei Werte: die **„Prognose heute"**, die NoxCast am frühen Morgen festschreibt — sie steht in *Cockpit → Live* —, und die **„Erwartung heute"**, in die NoxCast das bis dahin Gemessene schon einrechnet. In der Mitschrift — und damit in der Prognosegüte und in der Zeile „am Morgen" auf *Cockpit → Aussicht* — steht für heute die „Erwartung heute"; die Zeile „am Morgen" nennt sie beim Namen. Die beiden Zahlen können deshalb voneinander abweichen. Nur am Stand „Abend" der Prognosegüte zählt die „Prognose heute": am Abend ist die „Erwartung heute" der Ertrag, den NoxCast selbst gezählt hat ([§6.4](#64-der-stand--welcher-prognosewert-zählt)). NoxCast zählt den Ertrag an den Sensoren, die in NoxCast eingetragen sind; zählen sie etwas anderes als der PV-Zähler, den eedc liest (zum Beispiel DC statt AC), steht der Unterschied in jeder NoxCast-Zahl — eedc rechnet nicht um.

**Quellen aus Home Assistant bei mehreren Anlagen.** SFML, NoxCast und Solcast über die Home-Assistant-Integration sagen den Ertrag *eines* Dachs voraus, gehören in eedc aber zu keiner bestimmten Anlage. eedc zeigt und zählt eine solche Quelle an einer Anlage deshalb nur,

- wenn diese Anlage die einzige ist, für die eedc Stände mitschreibt (eine Demo-Anlage daneben zählt nicht mit), oder
- wenn die Quelle an dieser Anlage als „PV-Prognose-Quelle" gewählt ist.

Mit nur einer Anlage ändert sich dadurch nichts. Bei mehreren Anlagen steht eine nicht gezählte Quelle mit einem Satz darunter, z. B. „Solcast kommt aus Home Assistant und gehört zu keiner bestimmten Anlage. eedc zeigt sie nur an der Anlage, deren Prognosequelle sie ist." Das gilt in der Prognosegüte, im Fehlerkalender, in „Stände eines Tages", auf *Cockpit → Aussicht* und im Block „Tages-/Stundenprofil" (dort ohne Solcast-Spalte). Solcast mit eigenem API-Schlüssel gehört zur Anlage und zählt immer.

**Wie eedc die Sensoren findet — und was zu tun ist, wenn es sie nicht findet.** eedc fragt Home Assistant, **welche Entitäten zu der Integration gehören**, und erkennt ihre Rolle an der internen Kennung, die die Integration selbst vergibt. Beides ist unabhängig davon, wie deine Entitäten heißen, in welcher Sprache du Home Assistant eingerichtet hast und ob du sie später umbenannt hast. Antwortet deine Home-Assistant-Version darauf nicht, fällt eedc auf die frühere Erkennung über den Namen der Entity-ID zurück — dann, und nur dann, kann eine abweichend benannte Entität unentdeckt bleiben. **Was eedc gefunden hat, steht unter *Einstellungen → Stammdaten* direkt unter der Quellenwahl**, Rolle für Rolle; dort steht auch, auf welchem der beiden Wege gesucht wurde. **NoxCast** erkennt eedc nur über die interne Kennung, ohne Rückfall auf den Namen. NoxCast gilt als „nicht erkannt", wenn Home Assistant die Zuordnung der Sensoren nicht mitteilt, wenn es mehr als ein NoxCast-System führt oder wenn NoxCast seine Werte in einer Form liefert, die eedc nicht lesen kann; den Grund nennt die Zeile unter der Quellenwahl.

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
     real die operativen Optionen eedc / solcast / sfml (seit v4.4.0 dazu noxcast). Beide Stellen nennen jetzt dieselbe
     Bedingung: die HA-**Verbindung** (Add-on oder Token), nicht die Betriebsart. Der SoT der
     Bedingung ist `bauePrognoseQuelleOptionen` in AnlageForm.tsx, geprüft von
     AnlageForm.prognoseQuelle.test.ts. -->

---

## 3. Wo die Prognosen in der App erscheinen

In der neuen Oberfläche sind die Prognose-Sichten nach dem Grundsatz **„Vorschau vorwärts / Bewertung gegen IST"** getrennt:

- **Cockpit → Aussicht** — die *vorwärtsgerichtete* Sicht (heute bis Jahresprognose).
- **Auswertungen → Prognose** — die *Vergleichs- und Bewertungs-Fläche* (mehrere Quellen gegen IST, Prognosegüte).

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

- **Heute** (Standard beim Öffnen): der laufende Tag und die nächsten Tage, mit der Prognosequelle der Anlage — die Blöcke „Heute", „Tagesverlauf", „Nächste Tage" und „Heute steuern" (siehe [unten](#horizont-heute--der-laufende-tag)).
- **Kurzfristig (7–14 Tage):** tägliche Erzeugungsschätzung aus OpenMeteo, kalibriert mit dem eedc-Lernfaktor, mit Wettersymbolen und Datenquelle-Kürzel je Tag (MS/D2/EU/EC/BM). SFML und NoxCast erscheinen hier **nicht** als zweite Linie: Die Kurzfrist-Aussicht blickt 7–14 Tage voraus, SFML und NoxCast liefern drei. Die Prognosequelle der Anlage steht im Horizont **Heute** (Block „Nächste Tage") und im Live-Cockpit (Solar-Aussicht).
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

#### Horizont „Heute" — der laufende Tag

Alle Zahlen des Horizonts kommen von der **Prognosequelle der Anlage** (Feld „PV-Prognose-Quelle für diese Anlage", [§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)); welche es ist, steht im Kopf jedes Blocks („Quelle …"). Liefert sie für einen Tag keinen Wert, steht dort die eedc-Prognose mit dem Vermerk „(eedc)".

**Block „Heute"** — vier Kacheln:

- **Erwartet heute:** was heute bereits erzeugt wurde plus die Prognose für den Rest des Tages; darunter die Spanne, wenn es eine gibt.
- **Bis jetzt:** was die PV heute bis zur letzten Stunde mit Messwert erzeugt hat, darunter, was die Prognose vom Morgen für dieselben Stunden sah. „—", solange es heute noch keinen Messwert gibt.
- **Rest heute:** was die Prognose ab jetzt bis zum Ende des Tages noch erwartet, angepasst an den bisherigen Tag ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)).
- **Morgen:** die Prognose für morgen, mit Spanne, wenn es eine gibt.

„Bis jetzt" und „Rest heute" ergeben zusammen nicht „Erwartet heute": „Bis jetzt" endet an der letzten Stunde mit Messwert (sie liegt meist ein bis zwei Stunden hinter der Uhr), „Rest heute" beginnt bei der Uhr. Was die Prognose für die Zeit dazwischen erwartet, steckt nur in „Erwartet heute"; die Zeile unter den Kacheln nennt beide Grenzen. Eine zweite Zeile nennt den Stand **am Morgen** — die Prognose von heute früh (letzter Stand bis 8 Uhr), unverändert. Bei NoxCast heißt dieser Wert „Erwartung heute" ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

**Der Lage-Satz** — „Heller als vorhergesagt", „Wie vorhergesagt" oder „Trüber als vorhergesagt" — vergleicht, was bis jetzt gemessen ist, mit dem, was die Prognose vom Morgen für dieselben Stunden vorhergesagt hat, und nennt beide Zeitpunkte („gemessen bis 13 Uhr, verglichen mit der Prognose von 7 Uhr für dieselben Stunden"). „Heller" heißt mindestens 20 % mehr als vorhergesagt, „trüber" mindestens 20 % weniger. Der Satz fehlt, solange die Prognose für die gemessenen Stunden unter 1 kWh oder unter einem Fünftel des Tages liegt, und wenn es keinen Stand vom Morgen gibt.

**Die Spanne** zeigt, wie weit der Ertrag an vier von fünf der letzten 90 Tage um die Prognose lag, übertragen auf die Tagesprognose von heute bzw. morgen — sie liegt um die Tagesprognose, nicht um die an den bisherigen Tag angepasste Zahl „Erwartet heute". eedc bildet sie aus den Tagen deiner Anlage mit Prognose und gemessenem Ertrag — gezählt werden die jüngsten 90 solcher Tage — und zeigt sie, sobald 60 vorliegen. Sie beschreibt die vergangenen Tage und ist **keine Zusage** für heute: am Tag selbst trifft sie seltener als an vier von fünf Tagen — an der Anlage, an der eedc das gemessen hat, an rund sieben von zehn Tagen, im Herbst seltener. Die Spanne gibt es nur für heute und morgen. Für **Solcast** und **NoxCast** zeigt eedc die Spanne, die die Quelle selbst liefert („Die Spanne liefert die Quelle"); SFML liefert keine.

**Block „Tagesverlauf"** — je Stunde **Ist (gemessen)**, die **Erwartung** der Quelle für die Stunden nach der letzten Messung und die **Prognose am Morgen** als Linie; bei der eedc-Prognose für heute dazu die Spanne je Stunde als Band („Spanne (eedc)"). Die übrigen Quellen sind zunächst ausgeblendet: ein Klick auf ihren Namen in der Legende blendet sie ein. Eine Quelle aus Home Assistant, die an dieser Anlage nicht gezählt wird, bekommt keine Linie und einen Satz ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

**Block „Nächste Tage"** — je Tag der Wert der Prognosequelle dieser Anlage; eine Spanne gibt es nur für morgen. Das Symbol jeder Kachel — auch der Kachel „Morgen" im Block „Heute" — ist das Wetter des Tages aus der Vorhersage von Open-Meteo, dieselbe, aus der die eedc-Prognose rechnet. Stammt die kWh-Zahl von Solcast, Solar Forecast ML oder NoxCast, kann sie auf einer anderen Wetter-Vorhersage beruhen; das Symbol bleibt das von Open-Meteo. Kennt eedc für einen Tag kein Wetter, steht ein Kalender-Bild statt eines Wetter-Symbols.

**Block „Heute steuern"** — Überschuss, Speicher und günstige Zeiten des Tages: die Werte der Export-Sensoren, als vier Kacheln und eine Tagesleiste. Ganz oben steht, was sich heute lohnt: wird kaum Überschuss erwartet und bringt kein Fenster eine Ersparnis, sagt die Seite, dass es heute nichts zu verschieben gibt; fehlt die Grundlage (kein Verbrauchsprofil oder keine erfassten Monatsdaten), sagt die Seite das und gibt keine Empfehlung.

- **Überschuss bis jetzt** — gemessen: je Stunde, um wie viel die Erzeugung über dem Verbrauch lag, summiert von 0 Uhr bis jetzt.
- **Überschuss erwartet heute** — die Überschuss-Prognose für den ganzen Tag, gerundet auf ganze kWh wie der Sensor in Home Assistant; darunter die Zeiten mit Überschuss. Hat die Anlage eine Wallbox mit Stundenwerten, steht dort zusätzlich **„vor dem Auto"** — der erwartete Überschuss, wenn das Auto heute nicht lädt.
- **Letzte Stunde** — der Überschuss der letzten vollständig gemessenen Stunde in kW (Stundenmittel), oder „kein Überschuss".
- **Günstigste 2 Stunden** (bzw. so viele Stunden, wie das gemeinte Fenster lang ist) — wann Strom am günstigsten ist, mit dem Vorteil gegenüber jetzt in ct/kWh; liegt das Fenster morgen, steht der Tag dabei.

Die **Tagesleiste** legt dieselben Werte auf eine Achse von 0 bis 24 Uhr, mit einer Linie für jetzt: **Überschuss erwartet** (je Stunde), **Kosten je kWh** (je grüner, desto günstiger; das günstigste Fenster ist umrahmt), **Speicher** (Ladestand, „voll um", „leer um", „reicht bis Mitternacht"), dazu je Gerät **Heizen**, **Warmwasser**, **Kühlen** oder das Fenster eines sonstigen Verbrauchers. Die günstigen Heizstunden gelten für alle Wärmepumpen gemeinsam — mehrere Geräte stehen deshalb in einer Zeile, die Ersparnis steht einmal. Ist kein Fenster günstiger als jetzt, steht in der Zeile „Kosten je kWh" statt der Farben ein Satz. Fährt man mit der Maus über eine Stunde oder tippt sie an, nennt der Tooltip den Wert. Unter jeder Zeile steht das Wichtigste als Text; Bildschirmleser lesen zusätzlich jede Stunde vor. Das kleine „i" hinter einem Namen — eines je Kachel und je Zeile — nennt, woher der Wert kommt (gemessen, oder gerechnet mit „Modell A", dem 7-Tage-Profil der Live-Kachel, bzw. „Modell B", dem 8-Wochen-Profil der Speicher-Simulation), welcher Sensor ihn trägt, ob er an Home Assistant geht, und wie er gerechnet ist (Formel; die Berechnung nur, wenn ein Wert dasteht). Welche Sensoren das sind, mit Name und Schlüssel, steht in der [Sensor-Referenz §11](SENSOR-REFERENZ.md#11-export-sensoren-eedc--ha). Welche davon an Home Assistant gehen, stellst du unter [Einstellungen → Integration → MQTT-Export](HANDBUCH_EINSTELLUNGEN.md#63-mqtt-export) ein — der Fuß des Blocks führt dorthin. Die Speicher-Vorschau und der Überschuss rechnen mit zwei verschiedenen Verbrauchsannahmen; die Zahlen passen deshalb nicht auf die Kilowattstunde zusammen. Was der Block nicht kann, steht in [§9](#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst).

### Auswertungen → Prognose — die Vergleichssicht

Die [Prognose-Auswertung](HANDBUCH_BEDIENUNG.md#43-prognose-genauigkeit-gegen-ist) ist das Herzstück der Bewertung. Von oben nach unten:

- **Jahres-SOLL/IST gegen PVGIS**, **SOLL/IST pro PV-String**, **Mehrjahres-Performance** und **Sonnenangebot** — die Langfrist-Sicht gegen die PVGIS-Erwartung; das Sonnenangebot zeigt Globalstrahlung (Balken, kWh/m²) und Sonnenstunden (Linie, h) je Monat — siehe unten.
- **Prognosegüte** — wie weit die Prognosen neben dem gemessenen Ertrag lagen, mit Zeitraum (14, 30 oder 90 Tage) und Stand (Vortag, Morgen, Mittag, Abend); darunter **Nutzen der Korrektur**, **Lernfaktor O1+O2** und **Wetter-Stratifizierung**. Siehe [§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben).
- **Sonnenbahn und Korrekturprofil** — wo die Sonne über der Anlage steht, das Horizontprofil, die Felder des Korrekturprofils und der Faktor, mit dem eedc jede Stunde von heute rechnet; ein eigener Block mit eigenem Schalter „Diagramm | Tabelle" ([§5.3](#sonnenbahn-und-korrekturprofil--das-diagramm)).
- **Quellen-Vergleich** — dieselben Kennzahlen für jede gezählte Quelle; der Block steht nur, wenn Solcast, SFML oder NoxCast Werte haben oder als Prognosequelle gewählt sind.
- **Fehlerkalender** — je Tag eine Kachel: zu hoch, zu niedrig oder Treffer.
- **Nach Wetterlage und Monat** — die Kennzahlen der Prognosegüte je Wetterlage und je Monat.
- **Stände eines Tages** — was jede Quelle zu jeder Stunde für den ganzen Tag erwartet hat, und was gemessen wurde.
- **Tages-/Stundenprofil** — Heute, Morgen, Übermorgen je Quelle und der Stundenvergleich:
  - **KPI-Matrix (Quellen × Zeiträume)** — Zeilen: Heute, ↳ Verbleibend, Vormittag/Nachmittag, Morgen, Übermorgen. **„Verbleibend"** = bereits gemessener IST + beste Prognose für die Stunden nach der letzten gemessenen Stunde; **„Vormittag / Nachmittag"** wird am **Sonnenhöchststand** (Solar Noon) getrennt, nicht stur um 12:00 Uhr.
  - **Status-Hinweise** — u. a., wenn die eedc-Prognose nicht verfügbar ist: dann ist die Wetterprognose gerade nicht abrufbar (keine Koordinaten, keine PV, Abruf ausgefallen), und der Ersatzweg über den Lernfaktor hat noch keine 7 Tage aus den letzten 30, an denen Prognose und Ertrag über 0,5 kWh lagen; der Hinweis nennt, wie viele es sind.
  - **Tagesverlauf — Stundenprofil:** Stundenlinien IST / eedc / Solcast / OpenMeteo (Solcast mit p10/p90-Band), dazu SFML, wenn es die Quelle der Anlage ist.
  - **Stundenvergleich heute** und **7-Tage-Vergleich** mit Abweichungs-Badges (siehe unten).

Der Jahr-Filter der Seite wirkt auf die Blöcke ab „Prognosegüte" nicht: ihr Zeitraum bezieht sich immer auf die jüngste Zeit; das steht am Block.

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

#### „7-Tage-Vergleich" — zurückliegende und kommende Tage

Die zurückliegenden Tage zeigen je Quelle den Stand **„Vortag"** — dieselben Werte, mit denen die Prognosegüte rechnet ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)); der Kopf sagt es: „(zurückliegende Tage: Stand «Vortag»)". Jede Quelle hat wie im Stundenvergleich ihren Wert und daneben unter **Δ** die Abweichung zum IST. Hat ein Tag keinen PV-Messwert, steht beim Ertrag **„—"**; gemessene 0 kWh stehen als 0,0. Die kommenden Tage zeigen die aktuelle Prognose.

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

> Vor 7 verwertbaren Tagen gibt es keinen Lernfaktor; die eedc-Prognose ist dann die OpenMeteo-Basis ohne Korrektur. Der Status-Hinweis „eedc-Prognose nicht verfügbar" in *Auswertungen → Prognose* erscheint nur, wenn zusätzlich die Wetterprognose gerade nicht abrufbar ist — dann wäre der Lernfaktor der Ersatzweg; der Hinweis nennt, wie viele der 7 Tage schon da sind.

### 5.2 O1 + O2 — die heute aktive Kalibrierung

Der einfache Skalar gewichtet alle Tage gleich. eedc nutzt **live** eine verbesserte Variante (intern „O1+O2"):

- **O1 (Recency):** Tage jünger als 30 Tage zählen stärker (×1,3) — die Anlage „von heute" wiegt mehr als die von vor drei Monaten.
- **O2 (Trim-Mean):** die extremsten 10 % der Tages-Verhältnisse oben und unten werden verworfen — einzelne Ausreißertage (Verschattung, Sensorhänger) verzerren den Faktor nicht.

> **Hinweis:** Ältere Konzept-Dokumente beschreiben O1+O2 als „nur Diagnose, live läuft der alte Skalar". Das ist überholt — **O1+O2 ist die aktive Live-Kalibrierung** (mit Fallback auf den alten Skalar, falls O1+O2 mal keinen Wert liefert).

### 5.3 Das Korrekturprofil (Sonnenstand × Wetter)

Ein einzelner Faktor korrigiert nur die *Tagessumme*, nicht den *Tagesgang*. Wenn OpenMeteo z. B. systematisch vormittags zu hoch und nachmittags zu niedrig liegt, hilft ein Skalar nicht. Dafür baut eedc ein **mehrdimensionales Korrekturprofil**:

- Für jede Stunde wird der **Sonnenstand** (Azimut/Höhe in 10°-Bins) und die **Wetterklasse** (`klar` < 30 % Bewölkung, `diffus` > 70 %, sonst `wechselhaft`) bestimmt.
- Pro Kombination lernt eedc einen eigenen Korrekturfaktor (`Σ IST / Σ Prognose`, begrenzt auf [0,5 ; 1,3]). Ein solches Feld (10° Richtung × 10° Höhe) **wirkt** erst, wenn genug Stunden darin liegen.
- Daneben lernt eedc je **Monat × Stunde** einen Faktor (saisonale Muster, die an keinem Sonnenstand hängen, etwa ein Baum, der im Sommer belaubt ist).
- Für jede Stunde schlägt eedc in dieser **Reihenfolge** nach und nimmt die erste Stufe, die wirkt:
  1. **Sonnenstand × Wetter** — das Feld der Stunde in ihrer Wetterklasse, ab 10 Stunden im Feld;
  2. **Monat × Stunde** — ab 50 Stunden im Monat;
  3. **Sonnenstand** — das Feld ohne Wetterklasse, ab 15 Stunden im Feld;
  4. **Skalar des Korrekturprofils** — ein Wert für alle Stunden, ab 7 Tagen;
  5. sonst der **Lernfaktor** ([§5.1](#51-der-lernfaktor-skalar)/[§5.2](#52-o1--o2--die-heute-aktive-kalibrierung)), und ohne ihn **ohne Korrektur** (×1,00).

  Hat die Korrektur zuletzt nicht geholfen, setzt eedc sie aus und rechnet mit ×1,00 ([„Korrektur nur, wenn sie hilft"](#korrektur-nur-wenn-sie-hilft)).

#### Sonnenbahn und Korrekturprofil — das Diagramm

In *Auswertungen → Prognose* zeigt der Block **„Sonnenbahn und Korrekturprofil"** (nach „Prognosegüte"), wo die Sonne über deiner Anlage steht und womit eedc heute rechnet. Der Schalter **„Diagramm | Tabelle"** im Kopf des Blocks (und im Vollbild) wechselt zwischen dem Diagramm und der Tabelle; eedc merkt sich die Wahl für diesen Block. Ohne Breiten- und Längengrad der Anlage steht statt des Diagramms ein Satz, wo du sie einträgst.

- **Waagrecht** die Himmelsrichtung (Nordost … Süd … Nordwest; am Telefon kurz NO … NW), **senkrecht** die Höhe über dem Horizont in Grad.
- **Die Bahn von heute** (orange) mit einem Punkt zu jeder vollen Stunde, in der Uhrzeit von Home Assistant. Zum Vergleich gestrichelt die Bahnen vom **21. Juni**, **20. März** (die vom 23. September läuft fast gleich) und **21. Dezember**; im Dezember liegt die Dezember-Bahn fast unter der von heute — der Satz unter dem Diagramm sagt es dann.
- **Über jeder Stunde von heute der Faktor**, mit dem eedc diese Stunde rechnet (am Telefon ein farbiger Punkt). Er kommt aus derselben Rechnung wie die eedc-Prognose. Der Tooltip nennt die Stunde (z. B. „10–11 Uhr"), die Stufe aus der Liste oben, die Stunden bzw. Tage dahinter und „Obergrenze erreicht" bei ×1,30; ist die Korrektur ausgesetzt, steht dort „×1,00" und welchen Faktor die Reihenfolge oben ergäbe.
- **Dahinter die Felder** des Korrekturprofils der gewählten Wetterklasse (Reiter „Alle", „Klar", „Diffus", „Wechselhaft"; die Zahl im Reiter ist die Zahl der Felder). **Voll** gezeichnet: das Feld wirkt. **Schraffiert mit gestricheltem Rand**: gesammelt, aber noch zu wenige Stunden — der Tooltip nennt die Stunden und ab wann es wirkt. Die Farbe: rot unter 1 (die Anlage lieferte in diesen Stunden weniger als die rohe Prognose), grau um 1, grün über 1 (mehr).
- **Saison (Monat × Stunde)** hat keinen Ort am Himmel: im Diagramm steht diese Stufe nur als Faktor über den Stunden von heute, die ganze Tafel steht unter „Tabelle".
- **Das Horizontprofil** als graue Fläche, wenn du eines geladen hast (*Einstellungen → Stammdaten → Solarprognose*, Abschnitt „Horizontprofil"), in den Richtungen, in denen PVGIS es liest; der Tooltip nennt die Zahl der Punkte und ihren Abstand. Ohne Profil sagt es der Satz unter dem Diagramm.
- **Die Sonne jetzt** als Kreis, solange sie über dem Horizont steht, mit der Uhrzeit daneben (am Telefon steht die Uhrzeit in der Legende, damit sie die Stundenzahlen der Bahn nicht verdeckt); sonst sagt es der Satz.
- **Deine PV-Flächen** als Dreiecke unter der Achse mit kWp und Neigung (am Telefon nur kWp), Ost-West-Flächen als zwei Hälften, so wie eedc sie rechnet. Ohne gepflegte Ausrichtung gibt es kein Dreieck; eedc rechnet die Fläche dann mit Süd, und der Satz sagt es.

Ein Klick auf einen Eintrag der Legende blendet ihn aus und wieder ein. Die **Tabelle** zeigt die Felder als Raster (Richtung × Höhe) bzw. „Saison" als Monat × Stunde; blass steht, was gesammelt ist, aber noch nicht wirkt. „Neu aggregieren" lernt das Profil sofort neu (sonst nachts um 02:30 Uhr). Was das Diagramm nicht behauptet, steht in [§9](#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst).

#### Wogegen eedc vergleicht (seit 22.09.2026)

Verglichen wird das gemessene IST mit der **rohen** Wetterprognose — nicht mit der Zahl, die eedc dir angezeigt hat. Das klingt nach einer Feinheit, ist aber der Unterschied zwischen „richtig" und „dauerhaft 8 % zu hoch": Wer gegen die bereits korrigierte Vorhersage vergleicht, misst seine eigene Korrektur mit und landet auf der **Wurzel** des wahren Verhältnisses. Erntest du tatsächlich 85 % der Rohprognose, ergaben sich vorher Faktoren um 92 %.

Zwei Dinge gehören dazu:

- **Die Wechselrichter-Grenze zählt nicht als Fehler.** Wenn deine Module mittags mehr liefern, als der Wechselrichter abgeben darf, fehlt diese Energie im IST — aber nicht, weil die Prognose falsch lag. eedc vergleicht deshalb gegen die **gekappte** Rohprognose.
- **Die Umstellung wirkt über Nächte.** Jeder Bereich (Stunde bzw. Sonnenstand) behält seinen bisherigen Faktor, bis genug neue Vergleichstage für ihn aufgelaufen sind — es geht nichts verloren, und es springt nichts. Bereiche, die eine Jahreszeit lang nicht vorkommen, wandern entsprechend später mit.

#### Woraus eedc lernt — nur die PV

Gelernt wird aus der Erzeugung deiner PV-Module und Balkonkraftwerke. Hast du ein Gerät „Sonstiges" mit Erzeugungszähler (etwa ein BHKW oder ein Windrad), zählt seine Erzeugung dabei nicht mit — die Wetterprognose kennt nur die PV. Das gilt für alle Faktoren des Korrekturprofils und für die Korrekturprofil-Stratifizierung:

- An Tagen, deren Stunden eedc aus den Zählern liest, nimmt eedc je Stunde die Erzeugung der PV-Zähler. Eine Lücke eines PV-Zählers (die Energie mehrerer Stunden steht in einer) erkennt eedc auch dann, wenn der sonstige Erzeuger in dieser Zeit weiter geliefert hat; solche Stunden gehen nicht ins Lernen ein.
- An Tagen, die eedc aus seinen eigenen Stundenwerten gebildet hat, kennt eedc die PV einer Stunde nicht getrennt. Lief an so einem Tag ein sonstiger Erzeuger, lernt eedc aus dem Tag nur den Tagesfaktor, mit der Tagessumme der PV-Zähler; in die Stunden-, Sonnenstand- und Wetter-Faktoren geht der Tag nicht ein. eedc schätzt die PV der einzelnen Stunden nicht.

**Mit dem Update auf diese Version** löscht eedc einmal das gelernte Korrekturprofil jeder Anlage, die ein Gerät „Sonstiges" der Kategorie Erzeuger mit zugeordnetem Erzeugungszähler hat — die alten Faktoren hatten den Erzeuger als PV mitgelernt und lagen zu hoch. In der Nacht danach (02:30 Uhr) lernt eedc das Profil aus den gespeicherten Daten neu. Bis dahin rechnet die eedc-Prognose dieser Anlage nur mit dem Lernfaktor ([§5.1](#51-der-lernfaktor-skalar)). Wer nicht bis zur Nacht warten will, stößt den Lauf in *Auswertungen → Prognose* im Block „Sonnenbahn und Korrekturprofil" mit „Neu aggregieren" selbst an. Messwerte, Tages- und Stundenwerte bleiben unberührt.

**Was eedc nicht vorhersagt: die Erzeugung eines sonstigen Erzeugers.** Hast du ein Gerät „Sonstiges“ der Kategorie Erzeuger (etwa ein BHKW oder ein Windrad), sagt eedc dessen Erzeugung nicht voraus – die Prognose kennt nur deine PV-Module und Balkonkraftwerke. Die HA-Sensoren „Überschuss-Prognose heute“, die Fenster der Geräte („Warmwasser-Fenster ab“, „Günstige Heizstunden heute“, „Kühlfenster ab“, „Bestes Fenster ab“ eines Geräts „Sonstiges“), „Bestes Fenster ab“ der Anlage, „Arbitrage-Vorschlag“ und die Speicher-Vorschau („Speicher voll um“, „Speicher leer um“, „Speicher reicht bis Mitternacht“) rechnen deshalb ohne ihn: An Tagen, an denen der Erzeuger läuft, liegt der erwartete Überschuss um den Teil seines Stroms zu niedrig, den du nicht selbst verbrauchst, und der erwartete Bedarf aus Netz oder Speicher um den Teil zu hoch, den du selbst verbrauchst. Die gemessenen Sensoren wie „Überschuss heute“ enthalten seinen Strom. Das ist eine Grenze von eedc, kein Fehler deiner Daten.

#### Korrektur nur, wenn sie hilft

Die Korrektur soll die rohe Wetterprognose **verbessern**. Ob sie das tut, prüft eedc jeden Tag selbst: über die letzten 30 Tage vergleicht es den mittleren prozentualen Fehler der korrigierten Prognose vom Vortag mit dem der rohen OpenMeteo-Prognose vom Vortag. Liegt die Korrektur **mehr als 2 Prozentpunkte schlechter**, setzt eedc sie aus und zeigt die rohe Prognose — in der App, im Stundenprofil und in den HA-Sensoren. Wieder eingeschaltet wird sie, sobald sie höchstens noch 1 Punkt schlechter ist (dazwischen bleibt der bisherige Zustand, damit sie nicht von Tag zu Tag hin- und herspringt). Unter 14 vergleichbaren Tagen setzt eedc nie aus.

**Was du siehst:** in *Auswertungen → Prognose* zeigt der Block **„Nutzen der Korrektur"** je Monat, um wie viele kWh je Tag die korrigierte Prognose näher am gemessenen Ertrag lag als die Prognose ohne Korrektur ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)). Ist die Korrektur ausgesetzt, steht darunter: *„Die Korrektur ist zurzeit ausgesetzt: in den letzten 30 Tagen lag sie im Mittel weiter neben dem gemessenen Ertrag als die Prognose ohne Korrektur; bis auf Weiteres zeigt eedc die Prognose ohne Korrektur. Der Wächter zählt dafür nur Tage mit mehr als 0,5 kWh Ertrag (… Tage)."* Der Wächter zählt anders als der Nutzen je Monat — deshalb nennt der Satz seine eigene Zahl der Tage. Der Sensor „PV-Prognose heute" trägt die Attribute `korrektur_ausgesetzt`, `korrektur_mae_30_prozent` und `roh_mae_30_prozent`.

**Was weiterläuft:** das Lernen. eedc rechnet die Korrektur auch im ausgesetzten Zustand jeden Tag mit, hält sie fest und lernt weiter — so merkt der Wächter von selbst, wenn sie wieder hilft. Für den Vergleich braucht er die Tagesreihe der rohen Prognose; an Installationen, die sie noch nicht aufgezeichnet haben, bleibt die Korrektur einfach an.

#### Rest heute — nachgeführt aus dem gemessenen Vormittag

Das Korrekturprofil lernt über Wochen; es weiß am Morgen nicht, dass **heute** Nebel liegt. Den Tag selbst misst eedc aber stündlich mit. Deshalb führt eedc den **Rest des Tages** nach, sobald etwa ein Zehntel der Tagesprognose vorbei ist (und mindestens 1 kWh):

- eedc vergleicht das **bisher Erzeugte** mit der **Prognose bis zur selben Stunde** — bis zu der Stunde, für die der Zähler schon geliefert hat, nicht bis zur Uhr. Liegt der Tag bei 60 % der Prognose, ist das ein Hinweis auf den Rest. Als „bisher erzeugt" zählen dabei nur die PV-Module und Balkonkraftwerke, nicht ein BHKW oder ein anderer Erzeuger, den du als „Sonstiges" mit Erzeugungszähler angelegt hast — die Prognose kennt nur die Sonne. Grenze: fehlen einem der Zähler für PV, Netz, Speicher oder sonstige Erzeuger die Stunden von heute (eedc rechnet den Tag dann aus seinen eigenen Stundenwerten statt aus den Zählerstunden von Home Assistant bzw. MQTT), zeigt die Stundenkurve „Ist" unter *Auswertungen → Prognose* PV und sonstige Erzeuger zusammen — die Summe „bisher erzeugt" zählt auch dann nur die PV.
- Der Rest wird mit einem **Faktor** skaliert — **gedämpft**, solange erst wenig vom Tag vorbei ist (ein trüber Morgen sagt wenig über den Nachmittag), und höchstens auf das **0,4- bis 1,6-Fache**. Trifft der Tag die Prognose, bleibt der Faktor 1,0.
- Gemessen an einer Anlage von September bis November: um 11 Uhr sinkt der Fehler der Tageszahl im Oktober/November von rund 25 % auf rund 20 %, an Nebeltagen auf die Hälfte.

**Was du siehst:** In *Cockpit → Live* (Solar-Aussicht) folgen „verbleibend" und die Kopfzahl „Tag läuft auf ~X kWh hinaus" dem nachgeführten Rest; verschiebt die Nachführung den Rest um mindestens 5 %, steht darunter ein Satz wie *„Rest nach dem bisherigen Tag um 23 % gesenkt"*. Die HA-Sensoren **„PV-Prognose Rest heute"** und **„PV-Prognose heute (nachgeführt)"** tragen den nachgeführten Wert und das Attribut `nachfuehr_faktor`; „Rest heute" zusätzlich `rest_modell_kwh`, den Rest ohne Nachführung. Der Stand **Mittag** der Prognosegüte ([§6](#6-prognosegüte--wie-gut-die-prognosen-getroffen-haben)) hält für eedc diesen nachgeführten Stand fest, und der Sensor **„Speicher voll um"** rechnet die Stunden ab jetzt mit derselben nachgeführten Prognose.

**Wann die HA-Sensoren den neuen Stand haben:** eedc übernimmt eine abgeschlossene Stunde um fünf nach. Hat eedc zur vollen Stunde an Home Assistant veröffentlicht, veröffentlicht es deshalb kurz nach fünf nach noch einmal — dann stehen „PV-Prognose heute (nachgeführt)", „PV-Prognose Rest heute", „Prognose-Abweichung heute", „Speicher voll um" und die Überschuss-Sensoren auf der eben abgeschlossenen Stunde. Bis v4.3.7 standen sie bis zum nächsten Versand eine Stunde hinter der Messung. Eine Automation, die auf eine Änderung dieser Sensoren reagiert, kann dadurch zweimal je Stunde auslösen. Keinen zweiten Versand gibt es beim Takt von 5 Minuten (der nächste Versand kommt ohnehin um zehn nach) und bei einem Takt, der nicht auf die Uhr passt (z. B. 90 Minuten); Einzelheiten und Grenzen in der [Sensor-Referenz](SENSOR-REFERENZ.md#börsenpreis-trigger-eedc_preis_).

**Wie „Tag läuft auf ~X kWh hinaus" entsteht:** gemessen ist der Tag nur bis zu der Stunde, die Home Assistant schon abgeschlossen und eedc übernommen hat — tagsüber meist eine, manchmal zwei Stunden hinter der Uhr. Die Zahl ist deshalb das bisher **gemessene** IST plus die nachgeführte Prognose **aller Stunden danach**: auch die Stunde(n) zwischen der letzten Messung und jetzt zählen mit ihrer Prognose, nicht mit einem Messwert. „Rest heute" dagegen zählt ab der Uhr. Darum ergibt „bisher erzeugt + Rest heute" die Kopfzahl erst, wenn die Messung die Uhr eingeholt hat. Dasselbe gilt für „verbleibend" in *Auswertungen → Prognose* (je Quelle, ohne Nachführ-Faktor) und für die Kopfzahl, wenn Solcast oder SFML als Quelle gewählt ist. Bis v4.3.6 fehlten diese Stunden in der Zahl, sie lag tagsüber um ein bis zwei Stunden Erzeugung zu niedrig.

**Was bleibt, wie es ist:** „PV-Prognose heute" und sein Stundenprofil (die Prognose, an der morgens geplant und abends gemessen wird), die Vormittag-/Nachmittag-Sensoren, der Abregelungs-Rest (die Kappung an der Wechselrichter-Grenze skaliert nicht mit einem Faktor) und die Abweichungs-Ampel — sie ist der Vergleich, aus dem die Nachführung entsteht. Mit Solcast oder SFML als gewählter Quelle folgt der Rest in der Live-Sicht dieser Quelle; die Nachführung gilt dem eedc-Rest (die HA-Sensoren rechnen immer mit eedc).

---

## 6. Prognosegüte — wie gut die Prognosen getroffen haben <a name="6-genauigkeits-tracking-mape--bias"></a>

Die Prognosegüte steht in *Auswertungen → Prognose* im Block **„Prognosegüte"** und in den Blöcken darunter. Oben wählst du den **Zeitraum** (14, 30 oder 90 Tage, jeweils bis gestern) und den **Stand** (Vortag, Morgen, Mittag, Abend, siehe [§6.4](#64-der-stand--welcher-prognosewert-zählt)). Zeitraum und Stand gelten für die Blöcke „Prognosegüte", „Quellen-Vergleich", „Fehlerkalender" und „Nach Wetterlage und Monat" gemeinsam. Im Block „Quellen-Vergleich" steht die Wahl nur im **Vollbild**, oben im Kopf — dort bleibt sie stehen, auch wenn der Block für den gewählten Stand keine Zahlen hat, sodass du zurückschalten kannst.

**Diagramm oder Tabelle:** Die Blöcke „Prognosegüte", „Quellen-Vergleich" und „Stände eines Tages" zeigen zuerst ein Diagramm; der Schalter **„Diagramm | Tabelle"** im Kopf des Blocks und im Vollbild wechselt zur Tabelle mit denselben Zahlen. Der Block „Sonnenbahn und Korrekturprofil" hat seinen eigenen Schalter ([§5.3](#sonnenbahn-und-korrekturprofil--das-diagramm)). eedc merkt sich die Wahl je Block, wie das Auf- und Zuklappen; „Zurücksetzen" stellt wieder das Diagramm ein. Die Sätze über und unter den Tabellen stehen in beiden Ansichten.

### 6.1 Die vier Kennzahlen

| Kennzahl | Bedeutung |
|----------|-----------|
| **Tagesfehler** | um wie viele kWh die Prognose im Mittel neben dem gemessenen Ertrag lag — egal in welche Richtung. |
| **Schieflage** | der **systematische** Versatz in kWh: **plus heißt, die Prognose lag im Mittel zu hoch**, minus zu niedrig. |
| **Fehler ÷ Ertrag** | alle Abweichungen der gemeinsamen Tage zusammen, geteilt durch den ganzen gemessenen Ertrag dieser Tage, in %. |
| **Treffer** | Anteil der Tage, an denen die Prognose höchstens 25 % des gemessenen Ertrags (mindestens 1 kWh) danebenlag. |

Faustregel für die Deutung:

- **Schieflage nahe 0, Tagesfehler groß** → die Prognose streut, aber im Mittel stimmt sie → Wetterrauschen, ein Lernfaktor hilft kaum.
- **Schieflage fast so groß wie der Tagesfehler** → systematischer Versatz → genau hier wirkt der Lernfaktor bzw. das Korrekturprofil.

Tagesfehler und Schieflage stehen in kWh, weil 2 kWh an einem Sommertag ein Treffer und an einem Wintertag eine Fehlprognose sein können; „Fehler ÷ Ertrag" setzt sie ins Verhältnis, ohne dass ein trüber Tag mit wenig Ertrag die Zahl beherrscht.

### 6.2 Zwei Tabellen: „Prognosegüte" und „Quellen-Vergleich"

**Prognosegüte** zeigt, wie weit die eedc-Prognose neben dem gemessenen Ertrag lag — und zum Vergleich drei Zeilen, die jeder ohne Prognosedienst hätte:

- **eedc** — die Prognose, die eedc an dem Tag gezeigt hat: der Wetterdienst mit der gelernten Korrektur (der eine Rechenweg aus [§2.2](#22-eedc-kalibriert--die-default-quelle)).
- **Wetterdienst ohne Korrektur (Open-Meteo)** — die Prognose von Open-Meteo, bevor eedc sie mit dem Gelernten korrigiert.
- **wie gestern** — als Prognose gilt der gemessene Ertrag des Vortags.
- **Monatsmittel (PVGIS)** — der Monatsertrag der aktiven PVGIS-Prognose, geteilt durch die Tage des Monats: das langjährige Mittel, ohne Wetter. Ohne aktive PVGIS-Prognose fehlt diese Zeile.

**Quellen-Vergleich** zeigt jede gezählte Quelle — eedc, Open-Meteo, Solcast, SFML, NoxCast — mit denselben Kennzahlen, in der Reihenfolge der Quellen, nicht nach Rang. Die Prognosequelle der Anlage trägt die Marke „Quelle dieser Anlage". Der Block steht nur, wenn Solcast, SFML oder NoxCast Werte haben oder als Prognosequelle gewählt sind. eedc ordnet die Quellen nicht und empfiehlt keine; welche Quelle du wählst, entscheidest du. Eine Quelle aus Home Assistant, die an dieser Anlage nicht gezählt wird, steht mit ihrem Grund darunter ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

Im **Diagramm** steht je Kennzahl ein Feld mit einem Balken je Zeile, der Wert als Zahl daneben; die Quellen in ihrer Farbe, die Vergleichszeilen („wie gestern", „Monatsmittel") grau. Die Balken eines Felds sind am größten Wert des Felds gemessen, beim Treffer an 100 % (jeder Tag ein Treffer). Die **Schieflage** läuft von der Null aus: nach links „zu wenig erwartet" (die Prognose lag im Mittel unter dem Ertrag), nach rechts „zu viel erwartet". Beim **Treffer** steht die Zahl der Tage dabei. Am Telefon stehen die vier Felder untereinander.

### 6.3 Gemeinsame Tage — jede Tabelle zählt über ihre eigenen

Damit die Zeilen einer Tabelle vergleichbar sind, zählt jede Tabelle nur über ihre **gemeinsamen Tage**: die Tage im Zeitraum, an denen **jede Zeile dieser Tabelle** einen Wert hat, mit Tagesvergleich und gemessenem Ertrag. Über jeder Tabelle steht, über welche Tage sie gezählt hat — die Zahl der gemeinsamen Tage, der erste und der letzte davon und der Stand („Gezählt über 3 gemeinsame Tage vom 14.12.2026 bis 16.12.2026 · Stand «Abend» (letzter Prognosewert des Tages)"). Zwischen dem ersten und dem letzten Tag können Tage fehlen; die Zahl davor nennt, wie viele es sind. Hat eine Tabelle keinen gemeinsamen Tag, nennt der Satz den gewählten Zeitraum.

- Die **Prognosegüte** zählt über die Tage ihrer vier Zeilen. Eine Quelle wie Solcast oder SFML ändert diese Tage nicht.
- Der **Quellen-Vergleich** zählt über die Tage, an denen jede seiner Quellen einen Wert hat. Hat eine Quelle erst wenige Tage — etwa SFML oder NoxCast kurz nach dem Einrichten — oder fehlt Solcast an einzelnen Tagen, kürzt das nur diese Tabelle.

Beide Tabellen können deshalb verschieden viele Tage zählen, und dieselbe Zeile (etwa eedc) kann in beiden verschiedene Zahlen zeigen. **Unter 20 gemeinsamen Tagen** steht an der Tabelle „noch nicht belastbar".

Unter der Prognosegüte steht die Tabelle **„Tage des Zeitraums"**: jeder Tag mit dem gemessenen Ertrag, der Prognose jeder Zeile und in der Spalte „gezählt" entweder „ja" oder der Grund, warum der Tag nicht zählt: kein PV-Messwert, kein Tagesvergleich (Energie über Mitternacht gebündelt oder Werte verworfen), keine Prognose, oder nicht jede Zeile der Prognosegüte hat einen Wert. „—" beim Ertrag heißt: für den Tag gibt es keinen PV-Messwert. Ein Tag mit 0 kWh zählt wie jeder andere. Ein Tag, für den der PV-Zähler in Home Assistant bzw. über MQTT keine Zeile führt, hat keinen PV-Messwert und zählt nicht ([§9](#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst)). Ebenso zählt ein Tag nicht, an dem ein PV-Zähler nicht den ganzen Tag Werte geliefert hat — weil der Ausfall an diesem Tag begann (oder bis heute andauert) oder weil der Zähler an diesem Tag zurückkam und die Menge der Lücke trägt: hier steht beim Ertrag „—“ und der eigene Grund „PV-Zähler deckt den Tag nicht ganz“, während *Cockpit → Tag* den Wert zeigt, den Home Assistant für den Tag führt. Liefert dein PV-Zähler nachts keine Werte, trägt der erste Wert am Morgen die Menge der ganzen Nacht; das ist kein Bündel über Mitternacht, solange die Lücke erst nach Sonnenuntergang des Vortags beginnt — dann zählen beide Tage. Beginnt sie schon vorher, steht „kein Tagesvergleich“. Fehlt für einen Tag der Stand einer Quelle, rechnet eedc ihn nicht nachträglich aus.

### 6.4 Der Stand — welcher Prognosewert zählt

Jede Prognose ändert sich über den Tag: der Anzeige-Wert rollt mit dem Wetterdienst mit, und Solcast führt seinen Tageswert über die Home-Assistant-Integration tagsüber sogar per **Satellit** nach — abends weiß Solcast also schon, wie der Tag gelaufen ist. Ein fairer Vergleich braucht deshalb für alle Quellen **denselben Stand**:

| Stand | eedc, Open-Meteo, Solcast | SFML, NoxCast |
|-------|---------------------------|---------------|
| **Vortag** (Standard) | die erste Prognose, die eedc für den Tag gespeichert hat — normalerweise in der Nacht bis 00:45 | der letzte Stand des Vortags |
| **Morgen** | der letzte Stand zwischen 6 und 8 Uhr, aus den Ständen, die eedc stündlich mitschreibt | ebenso |
| **Mittag** | der erste Stand zwischen 12 und 14 Uhr | ebenso |
| **Abend** | für eedc und Open-Meteo der Stand, den eedc nach Sonnenuntergang festhält; für Solcast der letzte Wert des Tages | SFML: der letzte Stand des Tages · NoxCast: „Prognose heute", die NoxCast um 6 Uhr festschreibt |

- **Vortag** vergleicht gleich lange Vorlaufzeiten und ist deshalb die Zahl, an der sich die Quellen messen lassen. SFML legt den Wert für morgen am Morgen fest und ändert ihn danach nicht mehr; das steht an der SFML-Zeile.
- **Morgen** und **Mittag** zeigen, wie gut eine Quelle den Tag einschätzt, wenn er schon begonnen hat. Für **eedc** ist der Stand „Mittag" die Zahl „Tag läuft auf ~X kWh hinaus" — das bis zur letzten gemessenen Stunde **gemessene** IST plus die nach dem Vormittag [nachgeführte Prognose](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag) aller Stunden danach; für **Solcast** über die Home-Assistant-Integration der per Satellit nachgeführte Tageswert; für **OpenMeteo** der Modelllauf um diese Zeit. Läuft eedc in dem Zeitfenster nicht – etwa weil Home Assistant aus war –, gibt es für den Tag keinen Stand: ein Stand vom Nachmittag wäre kein Mittagsstand.
- **Abend** enthält bei Solcast über die Home-Assistant-Integration (dort der letzte Wert des Tages) die Satelliten-Nachführung des Tages; ein Abend-Vergleich zeigt also, wie gut eine Quelle **nachgeführt** hat, nicht wie gut sie **vorhergesagt** hat.
- **NoxCast am Abend:** NoxCasts „Erwartung heute" ist am Abend der Ertrag, den NoxCast selbst gezählt hat („Erwartung Rest heute" steht dann auf 0) — keine Vorhersage. Am Stand „Abend" zählt eedc für NoxCast deshalb die „Prognose heute", die NoxCast um 6 Uhr festschreibt und bis Mitternacht nicht mehr ändert. eedc schreibt diesen Wert erst ab dem ersten Update nach v4.4.2 mit; für ältere Tage hat NoxCast am Stand „Abend" keinen Wert, und der Quellen-Vergleich zählt dort nur die Tage danach.
- **Was NoxCast zählt:** NoxCast zählt den Ertrag an den Sensoren, die in NoxCast eingetragen sind. Zählen sie etwas anderes als der PV-Zähler, den eedc liest (zum Beispiel die DC-Leistung statt der AC-Erzeugung), steht der Unterschied in jeder Zahl der NoxCast-Zeile; eedc rechnet nicht um.

Woher die Stände kommen:

- Den Stand „Morgen" — und für SFML und NoxCast alle vier Stände — nimmt eedc aus der **Mitschrift**: eedc hält jede Stunde fest, was jede Quelle für heute und morgen erwartet. Die Mitschrift beginnt mit dem Update auf v4.4.0; für ältere Tage gibt es diese Stände nicht. NoxCasts „Prognose heute" für den Stand „Abend" steht in der Mitschrift erst ab dem ersten Update nach v4.4.2.
- Vortag, Mittag und Abend von eedc, Open-Meteo und Solcast nimmt eedc aus den gespeicherten Tageswerten; sie liegen auch für ältere Tage vor, soweit eedc sie damals schon festgehalten hat. Die eedc-Mittagsstände bis v4.3.6 lagen um ein bis zwei Stunden Erzeugung zu niedrig ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)); das Update auf v4.3.7 hat sie einmalig geleert. Hast du ein Gerät „Sonstiges" mit Erzeugungszähler (etwa ein BHKW), liegt der eedc-Mittagsstand der Tage, an denen es lief, zwischen dem Update auf v4.3.7 und dem auf v4.4.0 zu hoch — eedc zählte seine Erzeugung dort als PV mit ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)); eedc leert diese Stände nicht.

> ⚠ **Solcast mit eigenem API-Schlüssel** (Standalone, nicht über die Home-Assistant-Integration): Solcast liefert dort die Vorhersage ab dem Abruf. Nach Sonnenaufgang ist der Solcast-Wert für heute deshalb nur der **Rest des Tages ab dem Abruf** — und genau dieser Rest steht dann im Stand „Mittag" und im Stand „Abend" (benannte Grenze, eedc ergänzt den vergangenen Teil des Tages nicht). Für Solcast mit eigenem Schlüssel sind **Mittag** und **Abend** deshalb nicht belastbar; **Vortag** (der erste Abruf nach Mitternacht, vor Sonnenaufgang) schon.
>
> ⚠ **OpenMeteo wechselt mit dem Stand die Größe** (benannte Grenze): der Stand „Vortag" ist an Anlagen mit AC-Grenze die an der Wechselrichter-Leistung **gekappte** Rohreihe, der Abendstand die **ungekappte** Roh-Tagessumme. An Anlagen ohne Kappung ist es dieselbe Größe.
>
> Die Abweichungs-Ampel der HA-Sensoren (`mae_30_tage_prozent`) rechnet mit dem eedc-Stand „Vortag" — ohne aufgezeichnete Vortags-Profile gibt es keine Schwelle und keine Ampel.

### 6.5 Nutzen der Korrektur

Der Block **„Nutzen der Korrektur"** zeigt je Monat, um wie viele kWh je Tag die korrigierte Prognose näher am gemessenen Ertrag lag als die Prognose des Wetterdienstes ohne Korrektur (Spalten „Monat", „Nutzen je Tag", „Tage mit beiden Prognosen"). Gezählt sind die Tage des Monats im Zeitraum mit Tagesvergleich, gemessenem Ertrag und beiden Prognosen vom Vortag (mit und ohne Korrektur) — unabhängig vom gewählten Stand und von den Quellen der Tabellen. Ist die Korrektur gerade ausgesetzt, steht es darunter ([§5.3](#korrektur-nur-wenn-sie-hilft)).

### 6.6 Fehlerkalender

Je Tag des Zeitraums eine Kachel: die Farbe sagt, ob die Prognose der Quelle dieser Anlage **zu hoch**, **zu niedrig** oder ein **Treffer** war (Treffer: höchstens 25 % des gemessenen Ertrags daneben, mindestens 1 kWh); die Zahl in der Kachel ist die Abweichung in kWh (plus: die Prognose lag zu hoch). Gefärbt sind die gemeinsamen Tage der Prognosegüte, an denen auch die Quelle dieser Anlage einen Wert hat; die übrigen bleiben grau; den Grund nennt der Tooltip der Kachel — derselbe wie in der Tabelle „Tage des Zeitraums“, auch „PV-Zähler deckt den Tag nicht ganz“ ([§6.3](#63-gemeinsame-tage--jede-tabelle-zählt-über-ihre-eigenen)).

### 6.7 Nach Wetterlage und Monat

Dieselben Kennzahlen wie im Block „Prognosegüte", aufgeteilt nach der Wetterlage des Tages und nach Monat. Aufgeteilt werden die gemeinsamen Tage der Prognosegüte: jeder Tag steht in genau einer Wetterlage und in genau einem Monat. Jede Gruppe zählt nur ihre eigenen Tage; eine Gruppe mit wenigen Tagen sagt wenig.

| Wetterlage | Bedeutung |
|------------|-----------|
| **klar** | Bewölkung unter 30 %, Niederschlag unter 0,2 mm, kein Nebel |
| **diffus** | Bewölkung über 70 %, Niederschlag unter 0,2 mm — gleichmäßig bedeckt |
| **wechselhaft** | Bewölkung dazwischen, oder Niederschlag ab 0,2 mm, Nebel, Schauer, Schnee, Gewitter |
| **ohne Wetterdaten** | für keine Stunde des Tages mit Sonnenstrahlung liegen Wetterdaten vor |

eedc bestimmt die Lage **je Stunde** (Bewölkung und Niederschlag der Stunde); die Wetterlage eines Tages ist die Lage, in die die meisten seiner Stunden mit Sonnenstrahlung fallen; bei Gleichstand gilt „wechselhaft". Steht auch der Block „Quellen-Vergleich", folgt eine zweite Aufteilung, **„Quellen-Vergleich nach Wetterlage und Monat"**, über dessen gemeinsame Tage.

### 6.8 Stände eines Tages

Für einen Tag, den du wählst: was jede Quelle zu jeder Stunde für den ganzen Tag erwartet hat — vom Vortag bis zum Tag selbst, so wie eedc es stündlich mitgeschrieben hat. Darunter steht, was gemessen wurde („Ertrag gemessen"; „der Tag läuft noch", „kein PV-Messwert" bzw. „PV-Zähler deckt den Tag nicht ganz" — wie in der Tabelle „Tage des Zeitraums" —, wenn es keinen gibt). An einem Tag ohne Tagesvergleich steht der Ertrag, zählt aber in keiner Prognosegüte. Für Tage vor dem Update auf v4.4.0 gibt es keine mitgeschriebenen Stände.

Im **Diagramm** steht je Quelle eine Linie in ihrer Farbe: links die Stände vom Vortag, rechts — nach dem Strich „Vortag | Tag selbst" — die vom Tag selbst; die Höhe ist die Erwartung für den ganzen Tag in kWh, der Tooltip nennt je Punkt Uhrzeit und Werte. Ist der Ertrag gemessen, liegt er als waagerechte grüne Linie darüber, mit dem **Treffer-Bereich** als Band (höchstens 25 % des Ertrags daneben, mindestens 1 kWh — dieselbe Regel wie die Kennzahl „Treffer"); an einem Tag ohne Tagesvergleich und solange der Tag läuft, gibt es kein Band. Die Achse beginnt nicht immer bei 0: liegen alle Stände weit über 0, zeigt sie nur den Bereich, in dem sich etwas bewegt. Über die Legende blendest du eine Quelle aus; die Achse passt sich an. Ohne Stände steht nur der Satz, kein leeres Diagramm.

---

## 7. Was du konfigurieren musst (Abhängigkeiten)

| Voraussetzung | Wofür | Fehlt → |
|---------------|-------|---------|
| **Koordinaten** (Breite/Länge) | jede OpenMeteo-/eedc-/PVGIS-Prognose | keine Prognose; Daten-Checker meldet es |
| **PV-Leistung (kWp)** | jede Ertragsumrechnung, Performance Ratio | keine Prognose; Daten-Checker meldet „Anlagenleistung fehlt" |
| **Anschaffungs-/Stilllegungsdatum je Komponente** | Prognose je Tag (Rückbau/Erweiterung), Amortisationskurve | ohne Anschaffungsdatum zählt die Komponente auch vor der Anschaffung mit — der Daten-Checker meldet es als **Fehler** |
| **Ausrichtung & Neigung je String** | korrekte GTI-Projektion | Default Süd/35° → systematische Schieflage |
| **Systemverluste** (Solarprognose-Eintrag) | Ertragshöhe | Default 14 %; bei PR > 1,1 Hinweis im Daten-Checker |
| **Zugeordnete PV-Zähler (IST)** | IST-Spalte, Lernfaktor, Korrekturprofil, Prognosegüte, Spanne | alles Lern-/Vergleichsbezogene bleibt leer |
| **≥ 7 Tage mit IST > 0,5 kWh** | eedc-Lernfaktor (auch der Ersatzweg, wenn die Wetterprognose ausfällt) | eedc rechnet ohne Lernfaktor; fällt zusätzlich die Wetterprognose aus, zeigt die eedc-Spalte „—" und einen Status-Hinweis |
| **Solcast-Integration in Home Assistant** (optional) | Solcast-Spalte | eedc rechnet mit der eigenen Prognose und sagt es an der Stelle; ist Solcast die gewählte Quelle und Home Assistant verbunden, nennt der Daten-Checker es (Hinweis [„Die gewählte Prognosequelle … liefert keine Werte“](HANDBUCH_DATEN_CHECKER.md#prognosequelle_liefert_nicht), Knopf **„Anlage bearbeiten“**) |
| **Verbundenes Home Assistant mit SFML bzw. NoxCast** (optional) | Prognosequelle SFML bzw. NoxCast, ihre Zeilen in der Prognosegüte | Option nicht in der Liste (der Satz unter dem Feld sagt warum); eine gewählte Quelle fällt auf eedc zurück, der Daten-Checker nennt es |
| **≥ 60 Tage mit Prognose und gemessenem Ertrag** | Spanne der eedc-Prognose (für morgen: 60 Tage Mitschrift) | keine Spanne |
| **Wettermodell** (pro Anlage) | Mehrtagessicht | `auto` = sinnvoller Default |

Kurz: **Stammdaten (kWp, Koordinaten, Ausrichtung) + zugeordnete PV-Zähler** sind die Pflicht. Solcast, SFML und NoxCast sind Kür. Stammdaten pflegst du unter [Einstellungen → Stammdaten](HANDBUCH_EINSTELLUNGEN.md#2-stammdaten), die Zähler-Zuordnung unter [Einstellungen → Datenquellen](HANDBUCH_EINSTELLUNGEN.md#7-datenquellen--feld-zentrische-zuordnung).

---

## 8. Bekannte Probleme & Fehlerbilder

| Symptom | Ursache | Was tun |
|---------|---------|---------|
| **eedc-Spalte leer, Status-Hinweis „eedc-Prognose nicht verfügbar"** | die Wetterprognose ist gerade nicht abrufbar (keine Koordinaten, keine PV, Abruf ausgefallen), und der Ersatzweg über den Lernfaktor hat noch keine 7 verwertbaren IST-Tage | Koordinaten und PV-Leistung in den Stammdaten prüfen, später neu laden; prüfen, dass der PV-Zähler zugeordnet ist. |
| **eedc in der Prognosegüte deutlich schlechter als Solcast** | im Stand „Abend" enthält Solcast (über die Home-Assistant-Integration) die Satelliten-Nachführung des Tages — eedc nicht | auf den Stand **Vortag** umschalten: dort vergleichen beide gleich lange Vorlaufzeiten. Der Stand **Mittag** zeigt, wo eedc mit dem gemessenen Vormittag steht. |
| **Kopfzeile „Korrektur ausgesetzt"** | die gelernte Korrektur war in den letzten 30 Tagen schlechter als die rohe Wetterprognose | nichts zu tun — eedc zeigt so lange die rohe Prognose und schaltet die Korrektur von selbst wieder ein, sobald sie wieder hilft ([§5.3](#53-das-korrekturprofil-sonnenstand--wetter)). |
| **Prognose systematisch zu hoch/niedrig** | falsche Ausrichtung/Neigung, oder Lernfaktor noch im Aufbau | Ausrichtung/Neigung je String korrekt pflegen; die Schieflage in der Prognosegüte beobachten — das Korrekturprofil zieht nach. |
| **Vormittags daneben, Tagessumme stimmt** | OpenMeteo-Tagesgang-Versatz; ein Skalar korrigiert nur die Summe | das Sonnenstand-×-Wetter-Korrekturprofil greift hier — sichtbar in „Sonnenbahn und Korrekturprofil" und im Stundenvergleich. |
| **Performance Ratio > 1** | nur bei alten Versionen (GHI statt GTI) | auf aktuelle Version updaten; danach betroffene Tage neu aggregieren. |
| **Prognose-/IST-Linien um eine Stunde versetzt** | Slot-Versatz zwischen Quellen (Backward-Konvention) | in aktuellen Versionen einheitlich; nach Update auf v3.20.0 ggf. einmal den Verlauf neu berechnen. Die IST-Kurve in Cockpit → Live „Wetter heute" ist seit v4.0.6 behoben; an Tagen aus den gespeicherten Stundenwerten aus Home Assistant lag die gemessene Kurve im Stundenvergleich bis zu dieser Version eine Stunde vor der Prognose, und die Abweichungs-Ampel meldete am Vormittag zu viel (N-784) — jetzt liegt jede Stunde auf ihrem Prognose-Wert. |
| **„Rest heute" kleiner (oder größer) als die Summe der restlichen Stunden im Stundenprofil** | die Nachführung: der Rest folgt dem gemessenen Vormittag, das Stundenprofil von „PV-Prognose heute" bleibt die Prognose | kein Fehler — das Attribut `nachfuehr_faktor` sagt, um wie viel; `rest_modell_kwh` ist der Rest ohne Nachführung ([§5.3](#rest-heute--nachgeführt-aus-dem-gemessenen-vormittag)). „Speicher voll um" folgt demselben Faktor, die Tagesprognose mit Batteriesimulation in *Cockpit → Aussicht* rechnet mit dem Stundenprofil. |
| **Solcast-Spalte fehlt** | kein Home Assistant verbunden (Standalone; einen eigenen Schlüssel kann man in eedc nicht eintragen, [§2.3](#23-solcast--optional-dritte-meinung)) / Solcast-Integration in Home Assistant nicht da oder ohne Werte — oder Solcast kommt aus Home Assistant und gehört zu einer anderen Anlage (mehrere Anlagen, [§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)) | Status-Hinweis bzw. Satz „… gehört zu keiner bestimmten Anlage …" im Block beachten; in Home Assistant prüfen, ob die Solcast-Integration läuft und ihre Sensoren Werte zeigen. Bei mehreren Anlagen zählt Solcast aus Home Assistant nur an der Anlage, an der es als Prognosequelle gewählt ist. |
| **SFML- oder NoxCast-Zeile fehlt in der Prognosegüte** | die Quelle hat für den Zeitraum und Stand noch keine mitgeschriebenen Stände (erst ab dem Update auf v4.4.0), oder sie gehört zu einer anderen Anlage | abwarten bzw. den Satz „… nicht gezählt" unter der Tabelle lesen ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)). |
| **„Prognosegüte" und „Quellen-Vergleich" zählen verschieden viele Tage** | jede Tabelle zählt über ihre eigenen gemeinsamen Tage; eine Quelle mit wenigen Tagen kürzt nur den Quellen-Vergleich | kein Fehler ([§6.3](#63-gemeinsame-tage--jede-tabelle-zählt-über-ihre-eigenen)). |
| **Ein Tag ohne Ertrag („—“), obwohl die Sonne schien** | der PV-Zähler hat für den Tag keine Stundenwerte geliefert; eedc setzt keine 0 ein, die Menge steht an der ersten Stunde, für die der Zähler wieder eine Zeile führt | der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#pv_zaehler_ohne_stundenwerte) nennt den Zähler („PV-Zähler … liefert seit … keine Stundenwerte"); die Lücke wird an der Quelle behoben ([§9](#9-grenzen--was-eedc-nicht-vorhersagt-oder-nicht-misst)). |
| **IST-Lücken im Tagesverlauf** | PV-Stundenwert fehlt (kein Zähler / HA-Neustart) | betroffenen Tag über die [Reparatur-Werkbank](HANDBUCH_ENERGIEPROFIL.md#4-reparatur--pflege) neu aggregieren. |
| **Keine Prognose, „keine Koordinaten"** | Standort fehlt in den Stammdaten | Koordinaten unter [Einstellungen → Stammdaten → Anlage](HANDBUCH_EINSTELLUNGEN.md#21-anlage) eintragen. |
| **Die 14-Tage-Balken sind seit dem Update kleiner** | sie zeigen jetzt die **kalibrierte** eedc-Prognose statt der rohen Wetterdienst-Zahl | kein Fehler — die Balken stimmen jetzt mit dem Prognosen-Vergleich und den HA-Sensoren überein. Typisch 5–15 % niedriger, je nach gelernter Korrektur. |
| **Hinweis „nur N von M Teilanlagen geliefert"** | ein Wetterabruf für eine Ausrichtung ist ausgefallen | neu laden; die Prognose ist meist beim nächsten Versuch vollständig. Der angezeigte Wert ist echt, aber zu niedrig. |
| **Stundenwerte weichen von früher ab (mehrere Ausrichtungen)** | Ersatz-Rechenweg und Roh-Kurve fächern seit v4.0.1 je Ausrichtung auf, statt die Gesamtleistung auf *eine* Dachfläche zu rechnen | kein Fehler — Kurve, Summenzeile und Tageswert sind jetzt deckungsgleich. Anlagen mit einer Ausrichtung sehen keinen Unterschied. |

### Robustheit

Die Vergleichssicht ruft alle Quellen **parallel** ab. Hängt eine Quelle (Solcast-Timeout, OpenMeteo langsam), bricht nicht der ganze Tab ab — die betroffene Spalte bleibt einfach leer, die übrigen werden angezeigt.

> **Zusammenhang im Blick behalten:** Prognose-Probleme haben oft ihre Wurzel im IST. Wenn die Genauigkeit unerklärlich schlecht ist, lohnt der Blick ins [Energieprofil](HANDBUCH_ENERGIEPROFIL.md) und den [Daten-Checker](HANDBUCH_DATEN_CHECKER.md) — stimmt das IST nicht, kann auch die beste Prognose nicht „richtig" aussehen.


---

## 9. Grenzen — was eedc nicht vorhersagt oder nicht misst

Was hier steht, ist kein Fehler deiner Daten, sondern eine Grenze von eedc. eedc zeigt und rechnet nur mit Werten, die in Home Assistant bzw. der Quelle nachvollziehbar sind; eine Lücke der Quelle wird weder überbrückt noch geschätzt noch berichtigt.

**Was eedc nicht vorhersagt**

- **Die Erzeugung eines sonstigen Erzeugers** (BHKW, Windrad, als Gerät „Sonstiges" der Kategorie Erzeuger): die Prognose kennt nur PV-Module und Balkonkraftwerke; Überschuss-Prognose, Fenster und Speicher-Vorschau rechnen ohne ihn ([§5.3](#woraus-eedc-lernt--nur-die-pv)). An Tagen der älteren Tagesart (Tage, die eedc aus seinen eigenen Stundenwerten gebildet hat), an denen ein sonstiger Erzeuger mitgeliefert hat, trennen die Stundenwerte ihn nicht von der PV — eedc zeigt dann auf *Cockpit → Aussicht* keine gemessenen PV-Stunden und keinen Lage-Satz.
- **Ein Fenster je Wärmepumpe:** bei mehreren Wärmepumpen, auch Wärmepumpe und Klimagerät, zeigt jedes Gerät dasselbe Heizfenster — eedc kennt den Heizstrom nur als Summe.
- **Überschuss für morgen** gibt es nur, wenn die Börsenpreise für morgen vorliegen (ab etwa 13 Uhr) und das Verbrauchsprofil für den Tagestyp von morgen gelernt ist.
- **Die Speicher-Vorschau** („Speicher voll um", „Speicher leer um", „Speicher reicht bis Mitternacht") endet um Mitternacht, rechnet ohne Laden aus dem Netz und mit einer anderen Verbrauchsannahme als der Überschuss; ihr Ladestand ist bis zu 15 Minuten alt. Eine Anlage, die ihre Werte nur über MQTT bekommt, hat keine Speicher-Vorschau.
- **Was eedc nicht plant:** kein Lade-Fenster für das Auto, kein Nachhalten der Werte von „Heute steuern" am Abend (was tatsächlich geschah), keine Einspeisegrenze am Netzanschluss, kein Rückspeisen aus dem Auto ins Haus.
- **Was rechtlich gilt:** eedc sagt, womit es rechnet — nicht, was für deinen Tarif, deinen Netzanschluss oder deine Anlage rechtlich gilt.

**Was eedc nur mit Einschränkung zeigt**

- **Die Spanne** gibt es nur für heute und morgen und erst ab 60 Tagen mit Prognose und gemessenem Ertrag; für morgen braucht sie 60 Tage Mitschrift, also frühestens rund zwei Monate nach dem Update auf v4.4.0. Sie beschreibt die letzten 90 Tage und trifft am Tag selbst seltener als an vier von fünf Tagen — an der Anlage, an der eedc das gemessen hat, an rund sieben von zehn Tagen, im Herbst seltener. Sie ist keine Zusage.
- **Die Mitschrift** (die stündlichen Stände aller Quellen) beginnt mit dem Update auf v4.4.0 und fehlt für Stunden, in denen eedc nicht lief. Ein fehlender Stand wird nicht nachgefüllt.
- **SFML und NoxCast** gibt es nur mit verbundenem Home Assistant und ohne Rückschau: Home Assistant hält ihre früheren Prognosen nicht vor, eedc kennt nur, was es selbst mitgeschrieben hat ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).
- **NoxCast und „heute":** *Cockpit → Live* zeigt NoxCasts „Prognose heute" (am frühen Morgen festgeschrieben), die Mitschrift und damit die Prognosegüte und die Zeile „am Morgen" NoxCasts „Erwartung heute" (mit dem schon Gemessenen); nur der Stand „Abend" der Prognosegüte zählt die „Prognose heute". Beide Zahlen können voneinander abweichen.
- **Quellen aus Home Assistant bei mehreren Anlagen:** SFML, NoxCast und Solcast über die Home-Assistant-Integration zählen an einer Anlage nur, wenn sie die einzige Anlage ist, für die eedc Stände mitschreibt (eine Demo-Anlage zählt nicht mit), oder wenn die Quelle dort als „PV-Prognose-Quelle" gewählt ist. Bei mehreren Anlagen zählt an jeder Anlage also höchstens eine Quelle aus Home Assistant — die dort gewählte. Mit nur einer Anlage ändert sich nichts ([§2.5](#25-sfml-und-noxcast--prognosen-aus-home-assistant)).

**Was das Diagramm „Sonnenbahn und Korrekturprofil" nicht behauptet** ([§5.3](#sonnenbahn-und-korrekturprofil--das-diagramm))

- **Keine Verschattungs-Rechnung.** Ein Faktor unter 1 heißt nur: in diesen Stunden lieferte die Anlage weniger, als die rohe Open-Meteo-Prognose erwartet hatte. Der Grund kann Schatten sein, ebenso Schnee, Dunst, das Wettermodell oder eine falsch gepflegte Ausrichtung. Das Diagramm zeigt die Lage am Himmel, nicht die Ursache.
- **Keine Ertragsaussage.** Bahn, Horizont und PV-Dreiecke sagen nicht, wie viel die Anlage erzeugt; dafür stehen die Prognosen und der Tagesverlauf.
- **Das Horizontprofil von PVGIS ist Gelände.** PVGIS rechnet es aus einem Höhenmodell; Häuser und Bäume fehlen darin, außer du lädst eine eigene Datei. Abgerufen ändert es die Prognose praktisch nicht — PVGIS rechnet ohne Profil mit demselben Gelände. eedc legt die Werte so an die Himmelsrichtungen, wie PVGIS die Liste liest (gleichmäßig verteilt, beginnend bei Nord, dazwischen linear).
- **Ein vor 4.4.0 hochgeladenes Horizontprofil** kann in falschen Richtungen gespeichert sein; die Richtungen lassen sich nicht wiederherstellen. Der Daten-Checker nennt es („Das hochgeladene Horizontprofil ist vielleicht in falschen Richtungen gespeichert") — neu hochladen oder löschen, dann die PVGIS-Prognose neu abrufen ([Einstellungen §2.3](HANDBUCH_EINSTELLUNGEN.md#23-solarprognose)).
- **×1,30 heißt „mindestens 1,30".** Die Faktoren sind auf 0,5 bis 1,3 begrenzt; an der Grenze sagt es der Tooltip.
- **Für Mitteleuropa gebaut.** Auf der Südhalbkugel steht Nord in der Mitte, in hohen Breiten oder zwischen den Wendekreisen kann eine Bahn am Rand brechen; eine eigene Darstellung dafür gibt es nicht.

**Was eedc als Ertrag zählt**

- **Prognosegüte und Spanne halten die Prognose gegen den Ertrag, den Home Assistant führt.** Liefert ein PV-Zähler keine Stundenwerte, haben die Tage der Lücke keinen Ertrag („—“) und zählen nicht; die Menge der Lücke steht am ersten Tag, für den der Zähler wieder eine Zeile führt. Den ersten Tag des Ausfalls (mit dem Teil bis zum Ausfall) und den Tag der Rückkehr (mit der Menge der Lücke) zeigt eedc wie Home Assistant, für Prognosegüte, Spanne, Lernfaktor und Korrekturprofil sind sie aber kein Vergleichstag; ein Tag mit einer kurzen Lücke mitten am Tag zählt weiter. eedc überbrückt, schätzt oder berichtigt die Lücke nicht. Den Ausfall nennt der [Daten-Checker](HANDBUCH_DATEN_CHECKER.md#pv_zaehler_ohne_stundenwerte) als Hinweis „PV-Zähler … liefert seit … keine Stundenwerte" mit dem Knopf „Zur Zuordnung"; behoben wird er an der Quelle (Statistik des Sensors in Home Assistant bzw. MQTT-Publisher).
- **Fällt einer von mehreren PV-Zählern aus,** zählt die Summe der übrigen als Ertrag.
- **Eine Anlage, deren PV nur über den Anlagenzähler läuft, ohne gepflegtes PV-Modul,** hat in Prognosegüte und Spanne keinen Ertrag.

---

*Letzte Aktualisierung: 2026-12-17 (NoxCast am Stand „Abend" mit „Prognose heute", §6.4; Kopfzeile der Tabellen mit gezählten Tagen und Stand, §6.3; Wahl im Vollbild „Quellen-Vergleich", §6); 2026-12-12 (v4.4.0: „Sonnenbahn und Korrekturprofil" als eigener Block, Horizontprofil wie PVGIS es liest, Grenzen in §9; „Sonnenbahn und Korrekturprofil" — Diagramm und Kaskade mit der Stufe „Monat × Stunde" in §5.3, Grenzen in §9); 2026-12-11 (v4.4.0: fünf Quellen mit NoxCast, SFML zählt wie jede Quelle, Horizont „Heute" der Aussicht, Prognosegüte ersetzt das Genauigkeits-Tracking, neuer Abschnitt „Grenzen"); 2026-12-10 (sonstiger Erzeuger: eedc sagt seine Erzeugung nicht voraus); 2026-12-09 (Rest heute nachgeführt: „bisher erzeugt" ohne sonstige Erzeuger; Mittagsstände mit BHKW zwischen v4.3.7 und v4.4.0; Korrekturprofil lernt nur aus der PV, einmaliges Leeren an Anlagen mit Erzeuger „Sonstiges")*
