# Regel — was eedc sagt, wenn ein Messwert fehlt

> ## **Status (gemessen 2026-08-29): die Regel gilt, ist gewächtert und liefert ihre Provenance aus**
>
> **Was hier steht:** wie eedc mit einem fehlenden Messwert umgeht — und warum es ihn **nicht**
> durch 0 ersetzt. §3 ist die tragende Regel; **23 Stellen im Code zitieren sie**, dazu
> [BERECHNUNGEN.md](BERECHNUNGEN.md). §6 nennt die Regressionen und den Wächter, die sie halten.
>
> ⭐ **Am 2026-08-29 geschlossen: das Provenance-Flag hat seine Leser.** §2.4 nannte
> `pv_vollstaendig` den schärfsten Einzelbefund der Inventur — gesetzt, getestet, von keiner
> Route gelesen. Es erreicht jetzt die Monatstabelle (je Zeile), Cockpit → Monat und
> Cockpit → Jahr (als `hinweise`, P4-Form), und **Wächter W1** hält den Zustand: ein
> Domänen-Flag ohne Zugriff unter `backend/api/` macht die Suite rot.
>
> **Auslöser:** Rainer (PN 89905), gefunden an coolxmads Screenshot, nicht an der eigenen Anlage:
> fällt ein Sensor aus, verschwindet der **abgeleitete** Wert (Gesamtverbrauch) ganz, obwohl Netz
> und Batterie weiter messen.
>
> **Sein Lösungsvorschlag „fehlend → 0" wird nicht gebaut.** Er verstößt gegen die 0-Werte-Regel
> (`is not None`, nicht `if val`) und gegen „HA-Werte sind SoT, kein stiller Fallback". Eine 0
> macht aus *unbekannt* ein *war nichts* — der Gesamtverbrauch stünde dadurch zu hoch, ohne dass es
> jemand sieht. Das ist schlimmer als eine Lücke.
>
> **Verhältnis zu ADR-002/P4:** P4 gilt für die Wetter-/Prognose-Abrufe (zwei Response-Verträge,
> `tests/test_wurzelmuster_p4_teilsumme.py`). Dieses Dokument dehnt dieselbe Regel auf
> **abgeleitete Energiegrößen** aus.
>
> ⚑ **Der Bauplan steht nicht mehr hier.** Paket-Schnitt und Wächter-Vorschlag sind am 2026-08-28
> herausgelöst worden — ein öffentliches Dokument beschreibt den gebauten Zustand, keinen
> Arbeitsvorrat. §2 nennt weiterhin die Stellen, an denen die 0 im Code steht; das ist die
> **Begründung** der Regel und keine Aufgabenliste.

---

## §1 Der Befund

**Beide Verwechslungen kommen vor, und beide sind still.**

| Richtung | Was passiert | Folge |
| --- | --- | --- |
| **unbekannt → 0** | ein fehlender Summand wird als 0 eingesetzt | die Zahl steht da, **sieht gültig aus** und ist falsch |
| **0 → unbekannt** | eine gemessene 0 wird zu `null` | die Anzeige zeigt „—", der Nutzer sucht einen Fehler, den es nicht gibt |

Ein Konzept, das nur eine Richtung regelt, ist halb. Die vier Fälle aus der
v4.0.6-Startmenge belegen beide (N-47 · N-48 → Richtung 1, N-52 → Richtung 2,
89905 → eine dritte Form: **Totalunterdrückung**).

**Die entscheidende Beobachtung der Inventur:** eedc behandelt Lücken heute an
**jeder** Stelle anders, und die Unterschiede sind nirgends als Entscheidung
aufgeschrieben. Am schärfsten sichtbar in **einer einzigen Funktion** —
`services/live_power_service.py::_calc_tages_ev_hv` (`:388-401`) wendet auf vier
Sensoren **drei** verschiedene Regeln an:

```python
if pv is None or einsp is None:
    return None, None                                   # (1) Totalunterdrückung
bat_ladung = sum(v for k, v in kwh.items() if k.endswith("_ladung") and v)   # (2) unbekannt → 0
…
hausverbrauch = … if bezug is not None or eigenverbrauch > 0 else None       # (3) `bezug or 0`
```

Fehlt die PV, verschwindet **auch** der Gesamtverbrauch, den Netz und Batterie
tragen würden — das ist Rainers Meldung, wörtlich. Fehlt die Batterie, wird sie
still als 0 gerechnet und der Direktverbrauch zu hoch. Fehlt der Netzbezug, wird
der Gesamtverbrauch **zu niedrig** ausgeliefert, ohne Kennzeichnung. Drei
Fehlerrichtungen, eine Funktion, keine davon dokumentiert.

---

## §2 Inventur

Erhoben per baumweitem Grep über `.py`/`.ts`/`.tsx` ohne Glob-Einschränkung
(ein Fund über eine Lücke braucht den Negativbeweis); Tests, Seed-Skripte und
Doku-Treffer ausgenommen. **Die Startmenge des Auftrags war unvollständig** — vier
Stellen unten (`live_komponenten_builder`, `live_dashboard`, `crud`, `types.ts`)
standen in keinem Register.

### §2.1 Wo die Lücke vernichtet wird (Richtung 1: unbekannt → 0)

| Stelle | Ausprägung |
| --- | --- |
| `core/berechnungen/verbrauch.py:66-71` | **Der Kern.** `berechne_verbrauchs_kennzahlen` nimmt sechs `float` und macht aus jedem `None` per `or 0.0` eine 0. Die **Signatur hat keinen Platz für „unbekannt"** — ab hier ist die Information weg, für alle fünf Aufrufer |
| ~~`services/monats_fakten/`: `einspeisung_kwh=(monatsdaten.einspeisung_kwh or 0.0) …`~~ | ⛔ **Am 2026-08-29 am Code widerlegt — die Begründung stimmte nicht.** Hier stand „Die NULL-Spalte in `Monatsdaten` **weiß** es; die Schicht wirft es hier weg". Gemessen: `einspeisung_kwh` und `netzbezug_kwh` sind `nullable=False, default=0` — im Modell **und** in drei echten Datenbanken (`NOT NULL`, 0 NULL-Zeilen). Das `or 0.0` kann dort nichts wegwerfen. Was tatsächlich Information verliert, ist der andere Zweig — `if monatsdaten else 0.0`, also ein Monat **ohne Zählerzeile** —, und **den führt die Schicht bereits**: `MetaFakten.hat_zaehlerzeile`, gelesen von acht Stellen unter `backend/api/`. *Eine Inventur-Zeile, die eine Spalte für nullable hält, ohne ins Modell zu sehen*. ⚠ **Am 2026-10-12 nachgemessen (N-734): auch die Annahme „nur der Monat ohne Zählerzeile verliert Information" hält nicht.** Eine Zeile, die ein Import ohne Netzfelder angelegt hat (z. B. nur Wallbox-Daten), **existiert** (`hat_zaehlerzeile` wahr) und trägt trotzdem keine Zählerwerte — die 0 ist der DB-Default. Ob eine 0 geliefert wurde, sagt nur `source_provenance`; seit N-734 entscheidet das `monats_fakten.netzfeld_ist_erfasst` (Eintrag vorhanden oder Wert ≠ 0) für Cockpit → Monat und den Daten-Checker. `ZaehlerFakten` selbst trägt die 0 weiter (kein Feld für „nicht erfasst") — **seit N-736** sagt es `MetaFakten.netzbezug_erfasst`/`einspeisung_erfasst`/`netz_erfasst` (gesetzt in `bau.py`; ein nicht erfasstes Feld füllt die Tagesebene, wo sie es erfasst), und die Fakten-Sichten nehmen einen solchen Monat aus der Bilanz-Grundmenge (`hat_zaehlerzeile and netz_erfasst and erzeuger_aktiv`) |
| ~~`services/monats_fakten/bau.py::_baue_fakt`~~ | ✅ **Entschieden und gebaut 04.10.2026 (Gernot, N-626).** War: `pv_kwh = (pv_modul_summe or 0.0) + roh.bkw_erzeugung` — fehlte einem Modul der Wert ohne Gesamtwert, war `pv_modul_summe` `None` und mit ihr fielen **alle** Modulwerte aus der Summe (gemessen: Süd 360 + Balkonkraftwerk 90 ⇒ 90 statt 450, Eigenverbrauch 0). Jetzt trägt die Summe die vorhandenen Werte (`pv_monatswerte.pv_teilsumme_je_monat`, in `pv_module_kwh`), `pv_vollstaendig` bleibt `False` — die additive Teilsumme wird **beschriftet** (§3), nicht vernichtet und nicht unterdrückt. Entscheid s. §3 |
| `services/monats_fakten/ableitungen.py::kennzahlen_aus_fakten` | `kennzahlen_aus_fakten` summiert über Monate; ein Monat ohne Zählerzeile geht als 0 ein |
| `core/calculations.py:157-161` | Legacy-Pfad, gar keine Guards |
| `api/routes/cockpit/uebersicht.py:328` · `ha_export.py:389` · `monatsdaten.py:504` · `core/berechnungen/finanz_aggregat.py:120` | die vier Aufrufer des Kerns — erben dessen Blindheit unverändert |
| `services/pdf/builders/jahresbericht.py:285-296` · `:346-347` | `gesamt = ev + netz` ohne Guard |
| `services/live_power_service.py:395-400` | Batterie- und Netzbezugs-Lücke → 0 (s. §1) |
| `services/live_komponenten_builder.py:356` | `(einspeisung_w or 0)` im Live-Direktverbrauch |
| `api/routes/live_dashboard.py:133` | `eigenverbrauch = pv_kw - einsp_kw` ohne Guard |
| `api/routes/monatsdaten.py:749-751` | **Schreibpfad**, und der einzige, der eine Lücke **persistiert**: `(md.batterie_ladung_kwh or 0)` bzw. `(… entladung … or 0)` landen in der DB. Zwei Einschränkungen, die die Tragweite senken und deshalb hier stehen: der wichtigste Summand **ist** geschützt (`if md.pv_erzeugung_kwh is not None`), und Ziel sind die **Legacy**-Felder des computed-Trios, die neuer Code nicht mehr liest (CLAUDE.md Prinzip 3) |
| `frontend/src/pages/auswertung/types.ts:140-147` | **Der Client hebt die Ehrlichkeit des Backends wieder auf:** vier `\|\| 0` hintereinander, und `md.autarkie_prozent ?? calcAutarkie(…)` rechnet die vom Backend bewusst als `null` gelieferte Quote aus 0-ersetzten Summanden **neu aus** |

### §2.2 Wo eine gemessene Null verschwindet (Richtung 2)

| Stelle | Ausprägung |
| --- | --- |
| ~~`api/routes/prognosen.py`~~ | ✅ **gebaut 2026-08-29 (N-52).** War: `if ist_heute_kwh > 0 else None` — jede gemessene Null (Nacht, Winter, Schnee) wurde zu „—". Träger ist jetzt `StundenProfil.hat_messung`. ⛔ **Nicht** `is not None`, wie es hier zuerst vorgeschlagen war: `ist_profil` liefert `tageswert_kwh` **nie** als `None` (die Summe startet bei 0.0), die Regel wäre immer wahr gewesen und hätte eine Anlage ganz ohne PV-Zähler mit „0,0 kWh IST" beschriftet. *Aus einem zu strengen Prüfer wäre ein falscher Wert geworden* |
| `services/live_verbrauchsprofil_service.py:491` | `max(0.0, v_end - v_start)` macht aus einem Counter-Reset eine gemessene Null (**N-47**) |
| `services/live_verbrauchsprofil_service.py:615` | `tage >= 2` zählt **Tage statt Abdeckung** — ein „Tag" entsteht aus einer einzigen Stunde (**N-48**) |

### §2.3 Wo es bereits richtig gemacht wird — die Referenzformen

Das ist der wichtigste Teil der Inventur: **eedc hat die Muster schon.** Sie sind
nur nicht als Regel aufgeschrieben und deshalb nicht durchgesetzt.

| Stelle | Form |
| --- | --- |
| `api/routes/solar_prognose.py:402-408` | **Der geltende P4-Vertrag.** Wert bleibt stehen, wird beschriftet, **mit Umfang** („nur 3 von 4 Teilanlagen"). Ausdrücklich: „kein Ersatz durch Schätzung, keine Kappung" |
| `services/daten_checker/monatsdaten.py:531-544` | Dreifacher `is not None`-Guard, sonst wird die Prüfung übersprungen — „eine Prüfung, die schlicht nicht prüfbar ist" |
| `api/routes/aktueller_monat/vergleich.py::_load_vorjahr` | **Gestufte** Unterdrückung: ohne Einspeisung kein Eigenverbrauch; ohne Netzbezug zusätzlich kein Gesamtverbrauch und keine Autarkie — aber der Eigenverbrauch **bleibt**. Die feinste Behandlung im Baum |
| `core/berechnungen/tagesbilanz.py:92-115` | NULL-Stunden zählen nicht als 0; Quoten `None` statt 0, „damit die UI '—' statt '0 %' zeigt" |
| `api/routes/import_export/csv_operations.py::_bilanz` | Import setzt `eigenverbrauch = None` vor, rechnet nur im Guard |
| `services/monats_fakten/fakten.py::ErzeugungFakten` | `ErzeugungFakten.pv_module_kwh: Optional[float]` — im Docstring steht die richtige Regel wörtlich: „Wer summiert, behandelt `None` als Lücke, **nie** als 0" |

### §2.4 Der schärfste Einzelbefund: ein Flag ohne Leser

`monats_fakten/` **hat** bereits ein Provenance-Flag. Es wird gesetzt
(`:667`), in die Meta-Gruppe gereicht (`:752`) und von zwei Tests geprüft. Der
baumweite Grep, **ohne Glob, über beide Repo-Hälften**:

```
eedc/backend/services/monats_fakten/fakten.py::ErzeugungFakten   pv_vollstaendig: bool = True     ← Definition
eedc/backend/services/monats_fakten/fakten.py::MetaFakten        pv_vollstaendig: bool = True     ← Definition
eedc/backend/services/monats_fakten/bau.py::_baue_fakt           pv_vollstaendig=…                ← gesetzt
eedc/backend/services/monats_fakten/bau.py::_baue_fakt           pv_vollstaendig=…                ← gesetzt
eedc/backend/tests/test_monats_fakten_schicht.py:146,166,167                  ← geprüft
```

**Kein einziger Konsument las es** — keine Route, kein Schema, keine Zeile im
Frontend. Das Flag war vollständig implementiert, getestet und **erreichte die
Antwort nie**.

> ✅ **Behoben am 2026-08-29.** `pv_unvollstaendig_hinweis()` in
> `services/monats_fakten/` ist die eine Stelle, die aus dem Flag einen Satz
> macht; ausgeliefert wird er als `hinweise` (P4-Form, wie
> `SolarPrognoseResponse`) in **Cockpit → Monat** und **Cockpit → Jahr**, und als
> Feld `pv_vollstaendig` **je Zeile** in `/monatsdaten/aggregiert` — dort ist die
> Zeile der Monat, ein Satz auf Seitenebene verlöre die Zuordnung.
> **Wächter W1** (`backend/tests/test_konformitaet_provenance_flag_hat_leser.py`)
> hält es: ein boolesches `*_vollstaendig`-Feld der Domänen-Schicht ohne
> Attributzugriff unter `backend/api/` macht die Suite rot.

**Wo die Teilsumme wirklich sichtbar wurde — gemessen 2026-08-29, denn die
Fundstellen unterscheiden sich:**

| Sicht | Verhalten VOR dem Bau |
| --- | --- |
| Cockpit → **Jahr** (`cockpit/uebersicht.py`) | `sum(f.erzeugung.pv_kwh …)` **ohne Guard** — die Kopfzahl war still zu niedrig, und daran hängen spezifischer Ertrag und SOLL/IST |
| Monatstabelle (`/monatsdaten/aggregiert`) | zeigte **schon** „—" (`hat_pv_imd` verlangt `pv_module_kwh is not None`) — das Flag ersetzt die Unterdrückung hier nicht, es **erklärt** sie |
| Monatstabelle **mit Balkonkraftwerk** | ⛔ der schlimmste Fall: `hat_pv_imd` wird durch das BKW wahr, die Antwort liefert `pv_erzeugung_kwh` = **nur BKW** und `pv_module_kwh` = **0,0** — eine Zahl, die wie eine Messung aussieht. Gegengerechnet: 500 kWh gemessener String-Ertrag fehlen in beiden Zahlen |

### §2.5 Die Klasse, die keine Registerzeile hatte: Differenzen aus Teilsummen

`core/berechnungen/tagesbilanz.py` überspringt NULL-Stunden korrekt (§2.3) — und
rechnet in `:117` trotzdem:

```python
eigenverbrauch = pv_sum - einspeisung_sum
```

**Zwei Teilsummen mit möglicherweise verschiedener Abdeckung werden voneinander
abgezogen.** Fehlen der Einspeisung sechs Stunden und der PV keine, ist der
Eigenverbrauch zu hoch — um genau die nicht gemessene Einspeisung. Das Feld
`stunden: int` (`:65`) zählt **Rows, nicht Feld-Abdeckung** und kann die Frage
nicht beantworten. Dieselbe Differenz steht in
`api/routes/energie_profil/views.py:590` und `:1400`.

Das ist keine Nachlässigkeit einer Stelle, sondern eine **eigene Fehlerklasse**:
richtige NULL-Behandlung je Summand schützt die Summen, aber nicht die aus ihnen
gebildete Differenz.

> ✅ **Seit 2026-08-22 gebaut (N-92) — dieser Abschnitt beschrieb bis zum
> 29.08. einen Zustand, den es nicht mehr gab.** `TagesBilanz` führt die
> **Abdeckung je Achse in Stunden** (`pv_stunden` · `verbrauch_stunden` ·
> `einspeisung_stunden` · `netzbezug_stunden`) und dazu die beiden
> Paar-Abdeckungen; `eigenverbrauch` und `autarkie` werden **unterdrückt**,
> sobald die Grundlagen auseinanderlaufen. `energie_profil/monat.py::get_monatsauswertung`
> trägt dieselbe Regel (der frühere Befund `views.py:590`; seit 18.09.2026 in `monat.py`).
>
> ⚠ Die zweite genannte Stelle (`views.py:1400`, heute `prognose.py::get_tagesprognose`) gehört **nicht**
> zu dieser Klasse: sie summiert eine **Prognose**, kein Messfeld — dort gibt es
> keine Abdeckungsfrage. Am 29.08. gemessen und abgegrenzt.
>
> ⭐ **Seit „Zählerlücken wie HA" (26.09.2026) gilt N-92 nur noch für den Altbestand** — Tage
> ohne Regelmarke. Für neu aggregierte Tage ist eine fehlende Zähler-Stunde keine Teilsumme mehr
> (die Energie steht in der Folgestunde), s. §3a.

---

## §3 Was die ehrliche Anzeige ist — Empfehlung

Der Auftrag stellt drei Kandidaten gegeneinander. **Keiner gewinnt global**, und
das ist keine Ausflucht, sondern folgt aus einer Eigenschaft der Formel:

> **Die Frage ist nicht „Wert oder kein Wert", sondern: kennt man die Richtung
> des Fehlers?**

| Formelform | Teilergebnis ist | Empfehlung |
| --- | --- | --- |
| **additive Summe** (PV über Strings, Σ über Stunden) | **richtungssicher zu niedrig** — nie zu hoch (für die PV-Summe eines Monats eingeschränkt: war das Modul ohne Wert wirklich außer Betrieb, stimmt sie — s. „Entschieden für die PV-Summe eines Monats" unten, Gernot 04.10.2026) | **beschriften** (Kandidat b) |
| **Differenz** (`PV − Einspeisung − Ladung`) | Richtung **unbestimmt**: fehlt die Einspeisung, zu hoch; fehlt die PV, zu niedrig | **unterdrücken** (Kandidat a) |
| **Quotient** (Autarkie, EV-Quote) | Zähler und Nenner können verschiedene Abdeckung haben | **unterdrücken** |

**Begründung.** Eine beschriftete Teilsumme ist brauchbar, weil der Nutzer weiß,
in welche Richtung er korrigieren muss („mindestens so viel"). Eine beschriftete
**Differenz** ist es nicht: ihre Fehlerrichtung hängt davon ab, *welcher*
Summand fehlt, und diese Information müsste man ohnehin mitliefern — dann kann
man den Wert auch gleich weglassen. Ein Wert, dessen Fehlerrichtung niemand
kennt, ist schlechter als eine Lücke, weil er Vertrauen beansprucht, das er nicht
verdient.

**Das erklärt rückwirkend den bestehenden Baum.** `solar_prognose` ist additiv
und beschriftet (richtig). `aktueller_monat` ist eine Differenz und unterdrückt
(richtig). `berechne_verbrauchs_kennzahlen` ist eine Differenz und unterdrückt
**nicht** (falsch). Die drei haben nie widersprüchlich gehandelt — es fehlte nur
der Satz, der sie zusammenhält.

**Kandidat (c), Unter-/Obergrenze, wird verworfen.** Er bräuchte eine zweite,
unabhängig gemessene Größe als Schranke — die es für den Gesamtverbrauch nicht
gibt — und verdoppelt jede Kachel. Für den einzigen Fall, in dem eedc eine echte
Schranke hat (PV gegen PVGIS-SOLL), ist das bereits eine Plausibilitätsprüfung im
Daten-Checker und keine Anzeigefrage.

**Ergänzend, gegen Richtung 2:** Unterdrückung wird **nur** an `is not None`
entschieden, nie an `> 0`. Eine gemessene 0 ist eine Aussage und wird als „0"
angezeigt, nicht als „—".

**Stand der Umsetzung „gemessene 0" in *Cockpit → Monat* (04.10.2026).** Die Sammler des laufenden
Monats und des abgeschlossenen Monats ohne Abschluss ließen nur Werte über 0 durch; ein autarker Monat
verlor Gesamtverbrauch, Autarkie, Stromrechnung und Ergebnis und bekam den Rat „Zähler zuordnen". Seither
trägt ein Feld, für das eine Quelle **gemessen** hat, auch eine 0 — gemessen heißt bei der HA-Statistik
mindestens ein Intervall (`SensorMonatswert.intervalle ≥ 1`; eine einzelne Zeile misst nichts), bei der
Tagesebene mindestens eine Stunde mit Wert (`TagesMonatsSumme.*_erfasst`). Umgesetzt für Einspeisung,
Netzbezug, den Anlagen-PV-Zähler und die Gerätefelder von Speicher, Balkonkraftwerk, Wallbox und E-Auto aus
der HA-Statistik, auf der Tagesebene für Einspeisung und Netzbezug. Bis 17.12.2026 wirkte sie im abgeschlossenen Monat mit Abschluss nur über die HA-Statistik: trug die gespeicherte Zeile für das Feld 0, zeigte das Feld 0,0 mit Herkunft Home Assistant — oder, wenn HA mehr meldete, den HA-Wert; eine gespeicherte Zahl über 0 wurde nie verdrängt. **Nachgezogen:** die Wärmepumpe (HA-Bauform E4d, mit der Darstellungsregel „kein Betrieb"); am 17.12.2026
(N-881, Grundregel Quellentreue) jedes übrige Zählerfeld jedes Geräts aus HA-Statistik und MQTT, darunter die
einzelnen PV-Strings — eine String-0 gilt, der Anlagenzähler füllt nur Quellen ohne Wert (bis dahin hier
„offen", weil die String-0 dem String seinen Rest nahm) —, und der Monatsabschluss-Vorschlag (HA, MQTT,
Connector). **Nachgezogen am 17.12.2026 (N-881 Teil 2, Gernot: «Wenn der Monatsabschluss (manuell oder Import) = 0
ist, dann zeigt Monat und Jahr 0»):** (1) die `> 0`-Schranke der gespeicherten Zeile — im **abgeschlossenen** Monat
trägt eine gespeicherte 0 den Wert 0 mit Herkunft «gespeichert», keine andere Quelle füllt sie; «0» und «fehlt»
trennt die Marke `MetaFakten.mengen_mit_wert` (PV, Speicher, Balkonkraftwerk, E-Auto-Kilometer und -Verbrauch,
Sonstiges), bei der Wärmepumpe `WpFakten.strom_gemessen`/`waerme_gemessen` (Leser
`quellen_leser._collect_saved_data(…, null_ist_wert=True)`). Im **laufenden** Monat bleibt die gespeicherte 0
durchlässig — dort ist die Zeile ein Zwischenstand, die frischere Quelle gewinnt. Ohne Marke, aber mit derselben Folge:
die Heimladung (Wallbox, «Heim: gesamt/PV/Netz» am E-Auto, «Ladung PV») entscheidet der Pool
(`aggregation.emob_heimladung_pool`), und dort gilt die gespeicherte 0 im abgeschlossenen Monat (gemessen: Wallbox 0 im
Abschluss bei 100 kWh aus Home Assistant zeigt 0); Kühlanteil und Kosten externer Ladung eines abgeschlossenen Monats
kommen nur aus dem Abschluss (gemessen: 80 kWh bzw. 50 € aus Home Assistant erscheinen in keiner Zahl, der Kühlanteil
zeigt die gespeicherte 0). **Nachgezogen am 18.12.2026 (N-881 Teil 3):** die Marken `eauto_v2h` und aus dem Topf der
Heimladung `emob_extern_kwh`, `emob_extern_euro`, `emob_ladevorgaenge` — *Cockpit → Monat* (abgeschlossener Monat: V2H,
externe Ladung kWh), *Cockpit → Jahr* und *Auswertungen → Tabelle* (auch externe Ladung €, Ladevorgänge, Fahrverbrauch)
zeigen eine gespeicherte 0 als 0, ein leeres Feld als «—». Weicht der Abschluss vom Monatswert in Home Assistant ab, gilt
der Abschluss, und der Daten-Checker nennt es (`md_weicht_von_ha_ab`). **Offen:** die
Gerätefelder der Tagesebene (PV, Speicher, Balkonkraftwerk bleiben bei «über 0») — die Marke «eine Stunde mit Wert»
trägt dort keine Messung: eine Anlage ohne Speicher führt `batterie_kw = 0` in jeder Stunde, und ein Kanal-Monat ohne
Statistik-Zeilen meldet jede Achse als erfasst (gemessen an Arbeitskopien, 17.12.2026). Proben: `test_n585_gemessene_null.py`,
`test_mqtt_zaehlerstand_ist_keine_monatsmenge.py`, `test_c1c_aktueller_monat_monats_fakten.py`,
`test_monats_fakten_schicht.py`.

**Kein Wert ohne Zeile, eine 0 mit Zeile (Harte Regel «Zähler und HA-Parität», [HA-PARITAET.md](HA-PARITAET.md) HP-1 und §5;
Etappe 1, 18./19.12.2026).** Führt die Quelle für einen Tag keine Zeile, hat der Tag keinen Wert («—»), und eine Summe zählt
die vorhandenen Werte; führt sie eine Zeile mit 0, gilt 0. Seit Lauf 4 auch: der Speicher-Hub (ein Monat ohne Entladung in
seiner Zeile hat weder Entladung noch Vollzyklen; Kopf und Jahresbilanz summieren die Monate mit Wert, ohne einen davon kein
Wert und kein Verlust), der Jahreswert eines PV-Strings ohne einen Monat mit Wert («—», ohne Abweichung und spezifischen
Ertrag), Überschuss und Defizit an Tageszeilen von vor Lauf 3 (0 nur, wenn die Stunden des Tages die Größe mit Wert und
Summe 0 führen; sonst wie gespeichert) und der MQTT-Schreiber (eine Nicht-Zahl oder ein getrennter Broker schreibt keinen
Stand — BERECHNUNGEN «MQTT-Zählerstände»). Den Ausfall nennt der Daten-Checker mit Lösungsweg an der Quelle:
`pv_zaehler_ohne_stundenwerte` für PV, `zaehler_ohne_tageswerte` für die übrigen Zähler. Proben:
`test_n641_n645_hub_monatsreihe.py`, `test_n613_pv_strings_abtretung_je_monat.py`, `test_s5_e3_schreiber.py`,
`test_p433_2b_k3_mitschrift.py`, `test_n662_pv_zaehler_steht.py`.

**Entschieden für die PV-Summe eines Monats (Gernot, 04.10.2026):** *„Ein möglicher
Modul-Ausfall kann ja auch korrekt sein. Ich habe an sich immer darauf bestanden, dass
der Daten-Checker darauf hinweisen muss. Das reicht imo zur Lösung."* Fehlt einem Modul
der Monatswert und gibt es keinen Gesamtwert, nimmt die **Anzeige-Summe** die vorhandenen
Werte (ein fehlender trägt nichts bei). Gesagt wird es zweifach, ohne neue Kennzeichnung:
`pv_vollstaendig=False` mit dem bestehenden Hinweis „Teilsumme" (`pv_unvollstaendig_hinweis`)
und der Daten-Checker („PV-Erzeugung unvollständig in N Monat(en) … kein Gesamtwert zum
Verteilen hinterlegt", mit Link zum Monat). Die **Prüf-Leser** (Daten-Checker-PV-Map,
Import-Vorschau, `gesamt_pv_kwh`) bleiben bei „nur vollständig" — eine Prüfung gegen eine
Teilsumme meldete Abweichungen, die es nicht gibt. Damit ist die frühere Regel N42
(„Teil-Lücke ohne Aggregat ist Lücke, keine Teilsumme") für die Anzeige-Summe aufgehoben;
sie war die Ausnahme zu diesem Abschnitt, nicht seine Folge.

**Ein Fall mit bekannter Richtung: die Zähler-Rechnung eines Erfassungs-Stillstands (N-799, 16.11.2026).** Direktverbrauch,
Überschuss und Defizit eines Tages entstehen je Stunde aus PV und Verbrauch. Steht die Erfassung (HA-Host aus) und trägt
danach **eine** Stunde die Mengen mehrerer, gibt es für diese Stunden keine Stundenwerte — die Paarung der Mehr-Stunden-Menge
als eine Stunde wäre falsch, und zwar in unbekannter Höhe (12.11.2026: Überschuss 0 bei 8,3 kWh Einspeisung). eedc rechnet
diese Stunden stattdessen aus den Zählerständen: Überschuss = min(PV, Einspeisung + Ladung), Direktverbrauch = PV − Überschuss,
Defizit = Verbrauch − Direktverbrauch (`BERECHNUNGEN.md` «Eingefrorener Stand»). Ihre **Fehlerrichtung ist bekannt**: innerhalb
des Fensters wird nicht saldiert, Überschuss und Defizit liegen höchstens zu hoch, der Direktverbrauch höchstens zu niedrig;
Netzladung im Fenster erhöht Überschuss und Defizit um denselben Betrag. Nach der Tabelle oben wird ein solcher Wert also
**beschriftet**, nicht unterdrückt (Gernot 16.11.2026: «so wenig „—" wie möglich, außer wo Werte tatsächlich fehlen;
abgeleitete Werte zeigen einen Wert und bekommen einen Daten-Checker-Hinweis»): das Zeichen `geschaetzt` an der Zahl, der Satz
sichtbar darunter, der Link auf den Befund im Daten-Checker. **Unterdrückt** («—») bleibt nur, wo die Richtung unbekannt ist —
die Zähler haben ihre Mengen nicht für dieselben Stunden nachgetragen (verschiedene Spannen), oder Ladung und Entladung liegen
nur saldiert vor. Eine Monatssumme nennt beides im Fuß: «enthält n Tage mit Zähler-Rechnung» bzw. «n Tage sind … nicht enthalten, weil für
einzelne Stunden die Zähler nicht zusammenpassen». Ein reines PV-Bündel (Wechselrichter ohne Nachtzeilen, Tageszähler) und
ein Bündel mit PV ≤ 0,1 kWh stellen keinen Tag auf «—» (Korrekturrunde S2, K1).

**Zwei Regeln, die aus §2.5 und §2.4 folgen:**

1. **Eine Differenz erbt die Unvollständigkeit jedes Summanden.** Wer aus zwei
   Teilsummen eine Differenz bildet, prüft die Abdeckung **beider**.
2. **Ein Provenance-Flag ohne Leser ist kein Provenance.** Wer eines einführt,
   liefert es im selben Schritt aus.

**Wie „beschriftet" aussieht, wenn die Quelle keine Zeile führt (Gernot 18.12.2026).** Ein Wert, der fehlt, weil der
zugeordnete Zähler im Zeitraum keine Zeile führt, steht als «—»; die Beschriftung ist das Symbol «siehe Daten-Checker» am
Wert mit einer Zeile beim Überfahren bzw. Antippen und dem Sprung auf den Befund — kein Satz auf der Seite
([KONZEPT-STYLE-GUIDE.md](KONZEPT-STYLE-GUIDE.md) A7, [HA-PARITAET.md](HA-PARITAET.md) HP-2 «Beschriftung»). Das Symbol
steht nur, wo ein Befund den Fall deckt; dieselbe Funktion entscheidet, ob der Befund den Tag nennt und ob das Symbol am
Wert steht (`services/daten_checker/verweis.py`). Gebaut in *Cockpit → Tag* an PV-Erzeugung, Einspeisung und Netzbezug
(19.12.2026). Seit 20.12.2026 auch in *Cockpit → Monat* an denselben drei Feldern: das Symbol steht am «—», wenn der Befund
`zaehler_ohne_monatswert` oder `md_feld_nicht_erfasst` den Monat nennt (`services/daten_checker/zaehler_ohne_monatswert.py`,
`MonatsDeckung.verweis`); vor dem ersten Wert des Zählers und im laufenden Monat steht «—» ohne Symbol und ohne Satz.
Ein Feld mit Symbol trägt keinen Grund-Satz daneben (Symbol statt Satz, auch für `md_feld_nicht_erfasst` an einem Feld
ohne Zähler); ein Feld ohne Symbol behält seinen Satz.
*Cockpit → Jahr* trägt das Symbol über dem Vergleich mit der Beschriftung «Summe unvollständig» — mehrere Befunde zeigen
ein Symbol mit ihrer Anzahl und je Befund eine Zeile ([KONZEPT-STYLE-GUIDE.md](KONZEPT-STYLE-GUIDE.md) A7); der Satz
«… ohne Wert» bleibt nur für einen Monat ganz ohne Wert, an dem kein Feld ein Symbol trägt und mindestens ein Feld
weder ein Symbol hat noch vor dem ersten Wert seines Zählers liegt (etwa ein Feld ohne Zähler); trägt ein Feld des
Monats ein Symbol, entfällt er.
Derselbe Abschnitt gilt am Speicher-Hub: trägt eine Monatszeile keine Ladung oder keine Entladung, zählen die Summen die
vorhandenen Werte. Wirkungsgrad, Verlust, Ersparnis, PV-Anteil, Arbitrage-Gewinn und IST-Wirkungsgrad rechnen über genau
die Monate, die Ladung und Entladung tragen (R-Q in docs/HA-PARITAET.md §5, Entscheid 22.12.2026), wie Cockpit → Jahr,
ROI und der HA-Sensor; die Zyklen je Monat teilen durch die Monate, deren Entladung zählt. Der Wert trägt das Symbol
«siehe Daten-Checker», wenn ein Befund den Monat nennt; «—» steht nur, wenn kein Monat beide Werte trägt. Der
PDF-Jahresbericht rechnet den Wirkungsgrad seines Speicher-Abschnitts ebenso und schreibt «unvollständig» an die
Speicher-Kennzahlen, wenn ein Monat nicht zählt.

### §3a Zählerlücken wie HA — wann eine Zähler-Stunde gar keine Teilsumme ist (26.09.2026)

§3 setzt voraus, dass eine fehlende Stunde **Energie verliert**. Für Mengen aus **kumulativen
Zählern** stimmt das nicht mehr: Fehlt in Home Assistant eine Stundenzeile, trägt die erste Zeile
danach die Energie der Lücke (Stand minus letzter *vorhandener* Stand, beliebig weit zurück) — so
zeigt es das HA-Energie-Dashboard, und so legt eedc es seit diesem Umbau ab (Vorlage
„Zählerlücken wie HA", Regeln R1–R10). Die Summe der Stunden ist dann **vollständig**; nur die
Verteilung auf die Stunden ist gröber. Daraus folgt:

| Früher (§2.5, N-92) | Jetzt, für Tage mit Regelmarke |
| --- | --- |
| Achsen mit verschiedener Stunden-Abdeckung ⇒ EV/Autarkie unterdrückt | EV/Autarkie/Gesamtverbrauch stehen; **unterdrückt nur im Total-Fall** (eine Achse hat am Tag gar keinen Wert) oder wenn eedc auf der Achse etwas **verworfen** hat |
| Tagesverbrauch = Σ Stundenverbrauch (nur Stunden mit allen Achsen) | **HA-Formel** über den Tag: Σ PV + Σ Netzbezug + Σ Entladung − Σ Einspeisung − Σ Ladung, ≥ 0 |
| Monat zählt Stunden mit eigener N-92-Abdeckung | Monat faltet **Tagesbilanzen** (R8, symmetrisch): ein Total-Fall-Tag propagiert nicht, ein `verworfen`-Tag nimmt dem Monat die betroffene Kennzahl |
| Eigenverbrauch konnte negativ werden (Einspeisung ohne PV-Messung) | EV = max(0, ΣPV − ΣEinsp), **einmal geklemmt** wie der Gesamtverbrauch; den Widerspruch der Eingänge meldet der Daten-Checker — je Tag („Einspeisung über Erzeugung", Entladung ins Netz erlaubt) und je Monat („Einspeisung > PV-Erzeugung") |

**Was „verworfen" heißt.** `TagesZusammenfassung.verworfen` ist Markierung **und** Regelmarke
zugleich: `{}` = neue Regel, nichts verworfen; `{"pv": 37.0}` = eedc hat auf der Achse PV 37 kWh
weggelassen (Zähler-Rücksprung, R4, oder Sprung über `kWp × 1,5 × Fenster`, R3 — Fenster = Zeit
seit der letzten Änderung des Standes, nie unter n); NULL = Altbestand, der
N-92 rechnet, bis er neu aggregiert wird (E6). Der Daten-Checker nennt diese Tage und bietet die
Reparatur an (E7). Nur `verworfen` auf PV oder Batterie löst den Hinweis „Verfügbare Energie" in der
Stundentabelle aus (N-94 neu) — eine fehlende Stunde allein nicht mehr.

**Leser — ein Grundsatz, zwei Merkmale.** Die Energie zählt in **jeder Summe**. Wer *Stunde gegen
Stunde* stellt (Korrekturprofil, Verbrauchsprofil, Grundlast, Speicher-Simulation, Spitzen), lässt
Zeilen mit `spannen[achse] > 1` als Stichprobe aus. Wer *Tag gegen Tag* stellt (Lernfaktor,
Prognose-Genauigkeit, PR-Check), lässt **beide** Tage um ein Mitternachtsbündel mit Energie aus
(`core/berechnungen/spannen.py`).

**Benannte Abweichungen.** (1) *Live-Tageskacheln* (`live_history_service`) rechnen weiter ihren
eigenen Tageswert und weichen von *Cockpit → Tag* um jedes Mitternachtsbündel ab. (2) Das
Tagesfenster `[Vortag 23:00, 23:00)` bleibt für **Bestandstage** (N-434); ein **Kanal-Tag** ist seit HA-Bauform S4 (R-3)
HAs Kalendertag `[00:00, 24:00)`, seine Stunden tragen ihren Beginn. (3) Ein
eingefrorener HA-Stand (Zeilen mit gleichem `sum`, danach der Nachtrag in **einer** Stunde) ist
nach R2 keine Lücke (n = 1, die Nullzeilen bleiben Nullstunden, die Menge steht wie in HA in der
Nachtragsstunde). Der Deckel rechnet dort mit der Zeit, in der der Stand unverändert war (Lab
24.05.2026: +37 kWh nach drei eingefrorenen Stunden bleibt Menge). Grenze: nach einer Nacht mit
echten Nullen passiert ein Sprung bis Schwelle × (Nullstunden + 1). Der Tag sieht die Nullfolge nur ab dem Anker
(Vortag 22:00) — im Winter etwa 10 Stunden, also rund 150 kWh bei 10 kWp bzw. 185 kWh bei 12,32 kWp; der Monat kennt
keine Tagesgrenze und kappt die Nullfolge bei 24 Stunden, also 360 bzw. 444 kWh. Ein Sprung zwischen beiden Grenzen wird
am Tag verworfen, im Monat genommen (benannte Asymmetrie; am Lab in 24 Monaten kein solcher Sprung, gemessen 26.09.2026).

---

## §4 Verhältnis zum Daten-Checker

Der Auftrag warnt vor „doppelten Meldewegen als neue Drift-Quelle". Die Inventur
zeigt: **die Drift existiert bereits, und zwar in verschärfter Form.** Der Checker
meldet die Fälle heute schon — wörtlich (`daten_checker/monatsdaten.py:306-319`):

- „Einspeisung nicht erfasst" — ERROR, Detail: *„ohne Einspeisung sind
  Eigenverbrauch und Autarkie **nicht berechenbar**"*
- „Netzbezug nicht erfasst" — ERROR, Detail: *„ohne Netzbezug sind Gesamtverbrauch
  und Stromkosten **nicht berechenbar**"*
- „Batterie-Ladung nicht erfasst (Speicher vorhanden)" — WARNING, Detail: *„Ohne
  Batterie-Daten wird der Gesamtverbrauch **falsch berechnet**"*

**eedc sagt an einer Stelle „nicht berechenbar" und zeigt zwei Klicks weiter eine
Zahl.** Das Papier führt also keinen zweiten Meldeweg ein — es bringt den
bestehenden mit der Anzeige in Übereinstimmung.

**Zuständigkeitsgrenze (keine Überschneidung):**

| | Daten-Checker | Die Sicht selbst |
| --- | --- | --- |
| **Frage** | „Was musst du nachtragen?" | „Worauf beruht *diese* Zahl?" |
| **Umfang** | anlagenweit, alle Monate | genau der gezeigte Zeitraum |
| **Anlass** | der Nutzer sucht Arbeit | der Nutzer liest eine Zahl |
| **Form** | Befundliste mit Link/Action | Beschriftung am Wert bzw. „—" |

Der Text der Beschriftung wird **nicht** neu erfunden: die Detail-Sätze oben sind
bereits formuliert und geprüft. Sie sind die Quelle für den Hinweis am Wert.

---

## §5 Grenze zum Reparatur-Pfad

Die Grenze ist im Code bereits gezogen und muss nur benannt werden.
`CheckErgebnis` (`daten_checker/kategorien.py:107-119`) trägt **beide** Wege:

| Feld | Wann | Heutige Nutzung |
| --- | --- | --- |
| `link` | der Wert kann **nur vom Menschen** kommen (Zählerstand ablesen, Monatsabschluss pflegen) | die Pflichtfeld-Meldungen aus §4 → `/monatsabschluss/…` |
| `action_kind` | die Maschine kann ihn **aus vorhandenen Rohdaten neu ableiten** | heute genau eine: `reaggregate_day` |

**Die Regel daraus:** Ausweisen ist immer richtig — es ist die Aussage über die
Zahl, nicht das Angebot einer Lösung. Ein **Reparatur-Angebot** kommt nur dazu,
wenn die Rohdaten die Lücke tatsächlich schließen können (Snapshots/LTS
vorhanden, nur die Aggregation fehlt). Fehlt der Messwert selbst, gibt es
**keinen** Knopf, sondern den Link zur Eingabe.

Die Regel gilt unverändert: kein globaler
Heiler-Lauf, der über alle Monate „repariert". Und die HA-LTS-Grenze bleibt —
Home Assistant ist keine Zeitmaschine: was HA nie gespeichert hat, kann eedc
nicht rekonstruieren, und ein Reparatur-Knopf, der das suggeriert, wäre eine
Lüge in Knopfform.

---
## §6 Wächter — was heute prüft

Für die allgemeine Form gibt es bewusst **keinen** Grep-Wächter: `except → return 0` ist im
Connector-/Wetter-Layer die **richtige** Form (rund 40 Stellen) und im Wert-Pfad die falsche —
der Unterschied liegt nicht im Ausdruck. Das steht so schon in ADR-002.

Geprüft wird am Ergebnis — **und seit 2026-08-29 zusätzlich strukturell**, dort wo es geht:

> **W1 — kein Provenance-Flag ohne Weg in die Antwort**
> (`backend/tests/test_konformitaet_provenance_flag_hat_leser.py`, Baseline 0).
> Jedes **boolesche** `*_vollstaendig`/`*_unvollstaendig`-Feld unter `services/`
> oder `core/` braucht einen **Attributzugriff** unter `backend/api/`.
>
> ⛔ **Attributzugriff, nicht Textsuche — am eigenen Prüfer gelernt.** Die erste
> Fassung suchte den Namen als Text und blieb bei der Gegenprobe **grün**,
> obwohl die Auslieferung testweise zurückgebaut war: eine Kommentarzeile nannte
> den Namen, eine **gleichnamige Funktion** an anderer Stelle
> (`pv_monatswerte.ist_vollstaendig`) zählte als Leser eines gleichnamigen
> Response-Feldes, und die TypeScript-Typdeklaration des Clients zählte
> ebenfalls. *Ein Prüfer, der bei zurückgebautem Fix grün bleibt, hat nichts
> gemessen.* Die Gegenprobe steht seither als eigener Test in der Datei.
>
> **Schema-Felder unter `api/` sind nicht Gegenstand** — sie *sind* die Antwort;
> ihr Konsument sitzt im Client. Dafür ist W3 zuständig (Regression je Endpoint).

Dazu die Regressionen am Ergebnis (gemessen 2026-08-29):

- `backend/tests/test_unvollstaendige_werte_b1_b3.py` — **beide Richtungen an einem Ort**:
  eine PV-Teilsumme bleibt stehen und sagt es (Richtung 1), eine gemessene Null bleibt
  eine 0 (Richtung 2). Enthält die Negativprobe gegen `is not None`, die den ursprünglich
  vorgeschlagenen Fix als Regression entlarvt hätte.

- `backend/tests/test_tagesbilanz_pv_nicht_erfasst.py` — eine additive Größe ohne Messung wird
  unterdrückt statt als 0 geführt.
- `backend/tests/test_n585_gemessene_null.py` — *Cockpit → Monat* mit produktivem Datenstand
  (HA-Statistik + Tageszeilen): ein flacher Zähler ist 0, nicht „—" (Netzbezug, Einspeisung,
  Volleinspeiser, Speicher, Balkonkraftwerk, Wallbox, Anlagen-PV-Zähler, Standalone); ein nicht
  zugeordneter Zähler, einer ohne Zeilen und eine einzelne Zeile ohne Anker bleiben `None`.
- `backend/tests/test_live_tageswerte_luecken.py` — der Auslöserfall (Rainer): fällt ein Summand
  aus, verschwindet die Differenz, statt zu hoch zu stehen.
- `backend/tests/test_monatsauswertung_abdeckung_n92.py` — eine Summe darf 0 bleiben, eine
  Differenz nicht.
- `backend/tests/test_n121_monate_ohne_db_spur.py` — was aus Tageswerten stammt, sagt es.
- Im Frontend `TagWerteTabelle.test.tsx` und `JahrVerlaufChart.test.tsx` — unterdrückte Werte
  tragen „—" und der Tooltip nennt den Grund. **Seit 29.08. zusätzlich die Subtrahenden**
  (N-95): `erfassteSenken` trennt „Gerät gibt es nicht" von „diese Stunde fehlt", indem es
  den **Tag** fragt statt den Einzelwert — dieselbe Träger-Idee wie `TagesBilanz.*_erfasst`.
  Die additive Schwester „Verfügbare Energie" wird **beschriftet** statt unterdrückt (N-94).
