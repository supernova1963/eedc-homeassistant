"""
Daten-Checker — Stammdaten, Strompreise & Investitionen (`StammdatenChecks`).

Reiner Move aus dem früheren Modul `daten_checker.py` (Tier-4 Achse C).
"""

from datetime import date, timedelta
from typing import Optional

from backend.models.anlage import Anlage
from backend.models.monatsdaten import Monatsdaten
from backend.models.pvgis_prognose import PVGISPrognose
from backend.utils.investition_filter import sort_investitionen_nach_typ
from backend.core.berechnungen.spez_ertrag import PV_ERZEUGER_TYPEN
from backend.core.investition_parameter import (
    PARAM_PV_MODULE,
    ist_dienstlich,
    ist_gastfahrzeug,
)
from backend.core.wirtschaftlichkeit_defaults import EINSPEISEVERGUETUNG_DEFAULT_CENT, NETZBEZUG_DEFAULT_CENT
from backend.core.investition_parameter import PARAM_SONSTIGES as _PARAM_SONSTIGES
from backend.core.investition_kennwerte import (
    get_pv_kwp,
    get_wr_grenze_kw,
)

from .kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from .ziele import (
    ziel_anlage, ziel_block, ziel_datenquelle,
    ziel_komponente, ziel_tarif,
)
from backend.core.zahlenformat import fmt_zahl

# RF-19: die Phasen von `_check_investitionen` (Mixin, s. dort).
from .stammdaten_investitionen import StammdatenInvestitionenChecks

# Ab diesem DC/AC-Verhältnis meldet der Stammdaten-Check. Bewusst weit oberhalb
# der üblichen Auslegung (1,1–1,3; Ost/West bis ~1,5, #354-Melder 1,38): bis
# dahin ist Überbelegung eine Entwurfsentscheidung, darüber wahrscheinlicher
# ein Pflegefehler. Entscheid Gernot 2026-08-04.
DC_AC_MELDESCHWELLE = 2.0

# Ab dieser auf ein Jahr hochgerechneten Einspeisemenge weist der Checker darauf
# hin, dass ein Tarif mit 0 ct/kWh rechnet (F-38, #382). Darunter schweigt er:
# Ein Nulleinspeisungs-System (BKW mit AC-Grenze ≤ Hausverbrauch) speist nur die
# Regelungstoleranz seines Wechselrichters ein — beim Melder ~5 kWh in fünf
# Monaten, also gut 12 kWh/Jahr. Die Schwelle liegt bewusst darüber und
# gleichzeitig weit unter jeder Anlage, bei der ein vergessener Vergütungssatz
# Geld kostet: 50 kWh sind bei üblichen 8 ct rund 4 € im Jahr.
EINSPEISUNG_MELDESCHWELLE_KWH_JAHR = 50.0


# Ab dieser Abweichung meldet der Checker, dass die gepflegte Anlagenleistung
# nicht zur Summe der Erzeuger-Investitionen passt (F-58, NoahPaulick T89667
# #188). 0,1 kWp ist dieselbe Toleranz, die die Modul-Detail-Rechenprobe
# darunter benutzt — sie fängt Rundung, nicht Pflege.
#
# ⚠ Verglichen wird gegen ZWEI Summen: mit und ohne Balkonkraftwerk. Passt der
# gepflegte Wert zu einer von beiden, schweigt der Checker. Grund: fachlich ist
# ein BKW eine eigene Anlage und gehört nicht in die kWp der Hauptanlage
# (N-76 Stufe 1, Entscheid Gernot 2026-08-04) — wer es trotzdem eingerechnet
# hat, hat aber nichts Falsches gemessen, sondern eine andere Konvention
# gewählt. Nur eine Zahl, die zu KEINER der beiden passt, ist ein Pflegefehler.
# Ohne diese Zweiseitigkeit bekäme jeder BKW-Anwender wieder die Meldung, die
# Stufe 1 gerade abgeschafft hat ([[feedback_daten_checker_kein_akzeptiert]]).
ANLAGENLEISTUNG_TOLERANZ_KWP = 0.1


def _tarif_verwendungen(strompreise) -> set[str]:
    """Die Verwendungen der hinterlegten Tarife — F12 (N-770/N-771 E6): ein gemeinsamer Tarif «Wärmepumpe und Wallbox»
    (``waermepumpe_wallbox``) ist der Tarif beider Verwendungen."""
    verwendungen = {s.verwendung for s in strompreise}
    if "waermepumpe_wallbox" in verwendungen:
        verwendungen |= {"waermepumpe", "wallbox"}
    return verwendungen


def _wp_feld_zugeordnet(inv_id, sensor_mapping: dict, feld: str) -> bool:
    """Ist ``feld`` an der Investition ``inv_id`` zugeordnet? (N-774-Nachbar, seit Päckchen R von zwei Checks geteilt.)

    «Zugeordnet» wie in ``kuehl_zaehler.hat_kuehl_zaehler``: eine Quellenwahl der Datenquellen-Fläche entscheidet
    (``keine`` = nicht zugeordnet), sonst ein HA-Sensor im Mapping; Innengeräte-Kopien (``…-3``) zählen über
    ``basis_feld_key`` mit.
    """
    from backend.core.field_definitions import basis_feld_key

    inv_id = str(inv_id)
    quellen = (sensor_mapping or {}).get("quellen") or {}
    eintrag = ((sensor_mapping or {}).get("investitionen") or {}).get(inv_id)
    felder = (eintrag.get("felder") or {}) if isinstance(eintrag, dict) else {}
    praefix = f"inv_energy_{inv_id}_"
    gewaehlt = {
        k[len(praefix):]: (q or {}).get("quelle") if isinstance(q, dict) else None
        for k, q in quellen.items()
        if isinstance(k, str) and k.startswith(praefix) and basis_feld_key(k[len(praefix):]) == feld
    }
    for k, m in felder.items():
        if basis_feld_key(k) != feld:
            continue
        if k in gewaehlt:
            continue  # die Quellenwahl entscheidet (unten)
        if isinstance(m, dict) and m.get("strategie") == "sensor" and m.get("sensor_id"):
            return True
    return any(q and q != "keine" for q in gewaehlt.values())


class StammdatenChecks(StammdatenInvestitionenChecks):
    """Prüfungen für Stammdaten, Strompreise und Investitions-Stammwerte."""

    # ─── Stammdaten ──────────────────────────────────────────────────────

    def _check_stammdaten(
        self,
        anlage: Anlage,
        pvgis_prognose: Optional[PVGISPrognose] = None,
        pr: float = 1.0,
        pr_count: int = 0,
    ) -> list[CheckErgebnis]:
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.STAMMDATEN

        # Installationsdatum
        # ⚑ FEHLER, nicht Warnung (Bewertungsgrenze E4c, 2026-08-16): Dieses Datum
        # ist der Anker dafür, ab wann eedc überhaupt Zählerwerte erwartet. Fehlt
        # er, fällt der Erwartungsrahmen auf die Erzeuger bzw. auf die vorhandenen
        # Daten selbst zurück (`core/monats_luecken.ermittle_start_anker`) — eine
        # Lücke am Anfang kann dann niemand mehr sehen, weil der Anfang aus der
        # Lücke abgeleitet wird.
        if anlage.installationsdatum is None:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="installationsdatum_fehlt",
                meldung="Installationsdatum nicht gesetzt",
                details=(
                    "Ohne dieses Datum weiß eedc nicht, ab wann es Zählerwerte für "
                    "Einspeisung und Netzbezug erwarten darf — eine fehlende Zeile "
                    "am Anfang der Historie fällt dann nicht auf. Trage die "
                    "Inbetriebnahme deiner Anlage ein."
                ),
                ziel=ziel_anlage("installationsdatum"),
            ))
        else:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="installationsdatum_ok",
                meldung="Installationsdatum vorhanden",
            ))

        # N-243: Erzeuger, der ÄLTER ist als das Installationsdatum der Anlage.
        # Dann gab es Erzeugung, bevor die Anlage laut Stammdaten existierte —
        # eines der beiden Daten stimmt nicht, und der erwartete Monatsbereich
        # beginnt zu spät (der Anker ist seit N-243 das Installationsdatum).
        # ⚠ Dieser WARNUNGS-Befund bleibt bewusst auf Erzeuger beschränkt: Nur bei
        # ihnen stimmt wirklich eines der beiden Daten nicht (es gab Erzeugung,
        # bevor es die Anlage gab). Eine Wallbox, ein E-Auto oder eine Heizung aus
        # der Zeit vor der PV-Anlage ist dagegen der Normalfall und völlig korrekt
        # gepflegt — als Defekt gemeldet wäre das die F-30-Klasse und würde
        # Anwender zum Umdatieren drängen; genau das hat fridolin22 (Forum T77723
        # #773) getan und dabei die echte Historie seines Fahrzeugs verloren.
        #
        # ⚑ Ergänzt 2026-08-16 (Bewertungsgrenze E4b): Die anderen Typen bekommen
        # jetzt trotzdem eine Zeile — aber als INFO und mit umgekehrter Richtung
        # ("pflege Zählerwerte nach bzw. korrigiere das Anlagendatum", NICHT
        # "datiere das Gerät um"). Der Zustand ist zulässig und bleibt es; was ihn
        # erwähnenswert macht, ist die Auskunft, dass für die Zeit davor keine
        # Bilanz existiert. Siehe den Block direkt darunter.
        if anlage.installationsdatum is not None:
            fruehere = [
                inv for inv in (anlage.investitionen or [])
                if inv.typ in PV_ERZEUGER_TYPEN
                and inv.anschaffungsdatum is not None
                and inv.anschaffungsdatum < anlage.installationsdatum
            ]
            if fruehere:
                aeltester = min(fruehere, key=lambda i: i.anschaffungsdatum)
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.WARNING, code="erzeuger_aelter_als_anlage",
                    meldung=(
                        f"Erzeuger älter als die Anlage: "
                        f"{aeltester.anschaffungsdatum.strftime('%d.%m.%Y')}"
                    ),
                    details=(
                        f"„{aeltester.bezeichnung}“ wurde laut Anschaffungsdatum am "
                        f"{aeltester.anschaffungsdatum.strftime('%d.%m.%Y')} angeschafft, "
                        f"die Anlage ist aber erst ab dem "
                        f"{anlage.installationsdatum.strftime('%d.%m.%Y')} eingetragen"
                        + (f" ({len(fruehere)} Erzeuger betroffen)" if len(fruehere) > 1 else "")
                        + ". Für die Monate dazwischen fragt eedc keine Zählerwerte ab, "
                        "obwohl dort bereits Strom erzeugt wurde. Korrigiere das Datum, "
                        "das nicht stimmt — meist das Installationsdatum der Anlage."
                    ),
                    ziel=ziel_anlage("installationsdatum"),
                ))

            # E4b: Geräte, die KEINE Erzeuger sind und älter als die Anlage. Das
            # ist zulässig und häufig — deshalb INFO (Auskunft), nicht WARNING
            # (Defekt). Gemeldet wird nicht das Gerät, sondern die Datenlage: Für
            # die Zeit vor der Anlage gibt es keine Einspeisungs- und
            # Netzbezugswerte und damit keine Bilanz; eedc kann für diese Monate
            # nicht sagen, ob der Strom gekauft oder selbst erzeugt war.
            aeltere_geraete = [
                inv for inv in (anlage.investitionen or [])
                if inv.typ not in PV_ERZEUGER_TYPEN
                and inv.anschaffungsdatum is not None
                and inv.anschaffungsdatum < anlage.installationsdatum
            ]
            if aeltere_geraete:
                aeltestes = min(aeltere_geraete, key=lambda i: i.anschaffungsdatum)
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.INFO, code="geraet_aelter_als_anlage",
                    meldung=(
                        f"Gerät älter als die Anlage: „{aeltestes.bezeichnung}“ seit "
                        f"{aeltestes.anschaffungsdatum.strftime('%d.%m.%Y')}"
                    ),
                    details=(
                        f"Deine Anlage ist seit dem "
                        f"{anlage.installationsdatum.strftime('%d.%m.%Y')} eingetragen"
                        + (
                            f" ({len(aeltere_geraete)} Geräte betroffen)"
                            if len(aeltere_geraete) > 1 else ""
                        )
                        + ". Das ist normal: Ein Auto oder eine Heizung aus der Zeit "
                        "vor der PV-Anlage ist der Regelfall. Für die Monate davor "
                        "liegen keine Einspeisungs- und Netzbezugswerte vor — eedc "
                        "kann dort nicht sagen, ob der Strom gekauft oder selbst "
                        "erzeugt war. Hast du Zählerwerte aus dieser Zeit, pflege sie "
                        "nach; stimmt das Datum der Anlage nicht, korrigiere dieses. "
                        "Datiere nicht das Gerät um — die Anschaffungshistorie ginge "
                        "verloren."
                    ),
                    ziel=ziel_anlage("installationsdatum"),
                ))

        # Leistung kWp
        if not anlage.leistung_kwp or anlage.leistung_kwp <= 0:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="anlagenleistung_fehlt",
                meldung="Anlagenleistung fehlt oder ist 0",
                details="Leistung in kWp ist für alle Berechnungen erforderlich",
                ziel=ziel_anlage("leistung_kwp"),
            ))
        else:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="anlagenleistung_ok",
                meldung=f"Anlagenleistung: {anlage.leistung_kwp} kWp",
            ))

        ergebnisse.extend(_standort_befund(anlage, kat))

        # PV-Module vorhanden. Filter respektiert Stilllegungsdatum (#608
        # MartyBr): String-Verlegung zwischen Wechselrichtern wird über
        # stilllegungsdatum-Setzen + neue Investition erfasst — der alte
        # String soll dann nicht mehr zur Σ aktiver kWp beitragen.
        heute = date.today()
        pv_module = [i for i in anlage.investitionen if i.typ == "pv-module" and i.ist_aktiv_an(heute)]
        hat_bkw = any(i.typ == "balkonkraftwerk" and i.ist_aktiv_an(heute) for i in anlage.investitionen)
        if not pv_module:
            # N-526 (Kai2, T89667 #345): hier stand seit #37 (22.03.) ein
            # INFO-Hinweis "Nur Balkonkraftwerk, keine PV-Module angelegt -
            # PVGIS-Prognose und String-Vergleich sind ohne PV-Module nicht
            # verfuegbar". Beides ist seit #367 (v4.0.9) bzw. F-10 (07.08.)
            # falsch: ein Balkonkraftwerk bekommt sein eigenes PVGIS-SOLL und
            # ist im Vergleich eine Zeile wie ein String. Ein Anwender las den
            # Satz als "deine Module fehlen". Es fehlt nichts, also keine
            # Meldung - kein Ersatztext, eedc ist nicht die PV-Polizei
            # (Gernot, 18.09.2026). Der ERROR darunter bleibt fuer Anlagen ohne
            # jeden Erzeuger.
            if not hat_bkw:
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.ERROR, code="keine_pv_module",
                    meldung="Keine PV-Module als Investition angelegt",
                    details="PV-Module werden für Erzeugungs-Auswertung benötigt",
                    ziel=ziel_komponente(neu="pv-module"),
                ))
        else:
            # Σ der installierten Modulleistung (DC) — **ohne** Balkonkraftwerk.
            #
            # Ein BKW ist fachlich eine EIGENE Anlage mit eigener
            # MaStR-Registrierung; seine Wp gehören nicht in die kWp der
            # Hauptanlage. Solange es mitgezählt wurde, bekam **jeder** Anwender
            # mit BKW hier eine Abweichungs-Meldung, ohne dass etwas falsch
            # gepflegt gewesen wäre — am eigenen Demo-Bestand 20,8 gegen 20,0
            # ([[feedback_daten_checker_kein_akzeptiert]], N-76).
            #
            # kWp über den SoT-Helper (#229-Klasse, N66): wer die Nennleistung
            # nur im Detail-Feld (`parameter`) gepflegt hat, hat in der Spalte
            # NULL stehen. Der frühere Spalten-Direktzugriff las dort 0 und
            # meldete eine Abweichung, die es nicht gibt.
            summe_kwp = sum(get_pv_kwp(m) for m in pv_module)
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK, code="pv_module_ok",
                meldung=f"PV-Module: {fmt_zahl(summe_kwp, 1)} kWp ({len(pv_module)} Modul-Gruppen)",
                details=(
                    "Das Feld „Anlagenleistung“ meint die installierte "
                    "Modulleistung (DC). Ein Balkonkraftwerk zählt nicht mit — "
                    "es ist eine eigene Anlage."
                ),
            ))

            ergebnisse.extend(
                self._check_anlagenleistung_gegen_module(anlage, summe_kwp, heute)
            )

            ergebnisse.extend(self._check_dc_ac_verhaeltnis(anlage, pv_module, heute))

            # Ursache benennen statt nur die Summe (R22-2b, PN 89782 Rainer):
            # die Summenregel oben sagt „Anlagenleistung passt nicht zu den
            # Modulen" und lässt den Nutzer alle Strings durchsuchen. Wo
            # Modul-Details gepflegt sind, ist die Rechenprobe eindeutig — sie
            # zeigt den verursachenden String. Ergänzung, kein Ersatz: ohne
            # Modul-Details (optionale Felder) bleibt die Summenregel die
            # einzige Prüfung.
            for modul in pv_module:
                params = modul.parameter or {}
                anzahl = params.get(PARAM_PV_MODULE["ANZAHL_MODULE"])
                wp = params.get(PARAM_PV_MODULE["MODUL_LEISTUNG_WP"])
                if not anzahl or not wp:
                    continue
                berechnet = float(anzahl) * float(wp) / 1000
                gepflegt = get_pv_kwp(modul)
                if gepflegt and abs(berechnet - gepflegt) > 0.1:
                    ergebnisse.append(CheckErgebnis(
                        kategorie=kat, schwere=CheckSeverity.WARNING, code="modul_details_passen_nicht",
                        meldung=f"{modul.bezeichnung}: Modul-Details passen nicht zur Leistung",
                        details=(
                            f"{int(anzahl)} Module × {int(wp)} Wp = {fmt_zahl(berechnet, 2)} kWp, "
                            f"eingetragen: {fmt_zahl(gepflegt, 2)} kWp"
                        ),
                        ziel=ziel_komponente(modul.id, parameter="anzahl_module", typ="pv-module"),
                    ))

        # Performance Ratio Hinweis (PVGIS-Systemverluste ggf. zu hoch)
        if pr_count >= 6 and pr > 1.1 and pvgis_prognose:
            system_losses = pvgis_prognose.system_losses if pvgis_prognose.system_losses is not None else 14
            abweichung_pct = round((pr - 1) * 100)
            # Der Hinweis nannte bis 02.08. Befund und Handlung, aber nicht die
            # Folge — dietmar1968 (#89667/87): „Für den ersten Hinweis bräuchte
            # ich eine Erklärung." Ohne die Folge ist die angebotene Handlung
            # nicht zu bewerten: die Systemverluste sind eine ANNAHME der
            # Prognose, und sie zu senken hebt das SOLL. Damit fallen Performance
            # Ratio und jede SOLL-Erfüllung (Prognose-vs-IST, Jahresbericht),
            # ohne dass sich ein einziger IST-Wert ändert.
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="pvgis_systemverluste_hoch",
                meldung=f"PVGIS-Systemverluste ggf. zu hoch ({fmt_zahl(system_losses, 0)}%)",
                details=(
                    f"Anlage produziert Ø {abweichung_pct}% mehr als die PVGIS-Prognose "
                    f"(Performance Ratio: {fmt_zahl(pr, 2)} über {pr_count} Monate). Die "
                    f"{fmt_zahl(system_losses, 0)}% sind eine Annahme der Prognose, keine Messung. "
                    f"Wirksam wird eine Änderung erst mit einem neuen PVGIS-Abruf "
                    f"(in der Solarprognose „Neue Prognose abrufen“, dann „Speichern & Aktivieren“). "
                    f"Folge: das SOLL steigt, deshalb sinken Performance Ratio und "
                    f"SOLL-Erfüllung in Prognose-vs-IST und im Jahresbericht — die "
                    f"IST-Werte bleiben unverändert. Die bisherige Prognose bleibt als "
                    f"Historie erhalten und lässt sich wieder aktivieren. Wer die "
                    f"Prognose bewusst als konservative Untergrenze behält, lässt sie "
                    f"stehen."
                ),
                ziel=ziel_block("stammdaten", "solarprognose", feld="system_losses"),
            ))

        return ergebnisse

    def _check_anlagenleistung_gegen_module(
        self, anlage: Anlage, summe_pv_kwp: float, heute: date,
    ) -> list[CheckErgebnis]:
        """Passt die gepflegte Anlagenleistung zur Summe der Erzeuger? (F-58)

        **Warum es diese Prüfung wieder gibt.** `Anlage.leistung_kwp` ist der
        Nenner jeder spezifischen Kennzahl — spezifischer Ertrag, Performance
        Ratio, Auslastung, Doppelerfassungs-Verdacht. Bis zum 04.08. hielt ein
        Summenvergleich ihn gegen die Investitionen; mit N-76 Stufe 1 ist er
        entfallen, und danach hielt ihn **nichts** mehr. Der Setup-Wizard
        erzeugt die PV-Module *aus* diesem Feld — sie stimmen also anfangs
        überein und laufen erst auseinander, wenn jemand die Investitionen
        korrigiert.

        Genau das ist NoahPaulick passiert (T89667 #188, v4.0.26): Er hat eine
        ursprünglich gemeinsam erfasste Anlage getrennt und die PV-Module
        korrigiert. Der Referenzwert blieb stehen, und der Daten-Checker meldete
        ihm vier Tage „PV-Doppelerfassung" bei einem spezifischen Ertrag, der um
        den Faktor 2 danebenlag — während derselbe Checker die abweichende
        Anlagenleistung eine Zeile darüber als „OK" bestätigte.

        **Der Anwender behält seine Eingabe** (Entscheid Gernot 2026-08-24):
        eedc leitet den Wert nicht ab und überschreibt ihn nicht, es sagt nur,
        dass zwei seiner Angaben nicht zusammenpassen — und welche.

        Zur Zweiseitigkeit des Vergleichs siehe `ANLAGENLEISTUNG_TOLERANZ_KWP`.
        """
        from backend.core.berechnungen.anlagen_kwp import summe_erzeuger_kwp

        gepflegt = anlage.leistung_kwp or 0
        if gepflegt <= 0:
            return []  # der ERROR eine Prüfung darüber deckt das schon ab

        # Beide zulässigen Konventionen. `summe_pv_kwp` kommt vom Aufrufer und
        # ist bereits ohne BKW gerechnet — die zweite Summe holt es dazu.
        mit_bkw = summe_erzeuger_kwp(anlage.investitionen, heute, mit_bkw=True)
        if summe_pv_kwp <= 0 and mit_bkw <= 0:
            return []  # keine gepflegten Erzeuger — nichts zu vergleichen

        for summe in (summe_pv_kwp, mit_bkw):
            if summe > 0 and abs(gepflegt - summe) <= ANLAGENLEISTUNG_TOLERANZ_KWP:
                return []

        bkw_zusatz = (
            f" (mit Balkonkraftwerk {fmt_zahl(mit_bkw, 2)} kWp)"
            if mit_bkw > summe_pv_kwp + ANLAGENLEISTUNG_TOLERANZ_KWP else ""
        )
        return [CheckErgebnis(
            kategorie=CheckKategorie.STAMMDATEN.value,
            schwere=CheckSeverity.WARNING, code="anlagenleistung_passt_nicht_zu_modulen",
            meldung=(
                f"Anlagenleistung {fmt_zahl(gepflegt, 2)} kWp passt nicht zu den "
                f"Modulen ({fmt_zahl(summe_pv_kwp, 2)} kWp)"
            ),
            details=(
                f"Unter „Anlage“ stehen {fmt_zahl(gepflegt, 2)} kWp, die Summe der "
                f"angelegten PV-Module ergibt {fmt_zahl(summe_pv_kwp, 2)} kWp"
                f"{bkw_zusatz}. eedc rechnet den spezifischen Ertrag, die "
                "Performance Ratio und die Plausibilitätsprüfungen mit der "
                "Summe der Erzeuger (Module und Balkonkraftwerke); auch der "
                "Community-Vergleich teilt den Ertrag durch diese Leistung, "
                "die eedc mit jedem Monat sendet. Die "
                "Anlagenleistung bestimmt dort die Größenklasse, mit der du "
                "verglichen wirst. Solange beide auseinanderlaufen, stehst du "
                "dort in der Gruppe einer anderen Anlagengröße als der, die du "
                "auswertest. Korrigiere den Wert, der nicht stimmt: "
                "die Anlagenleistung der Anlage oder die "
                "Leistung der einzelnen PV-Module in den Komponenten."
            ),
            ziel=ziel_anlage("leistung_kwp"),
        )]

    def _check_dc_ac_verhaeltnis(
        self, anlage: Anlage, pv_module: list, heute: date,
    ) -> list[CheckErgebnis]:
        """DC/AC-Verhältnis je Wechselrichter — meldet erst bei Unplausiblem.

        **Überbelegung ist der Normalfall, kein Mangel** (Entscheid Gernot
        2026-08-04, #354). Mehr Modulleistung als Wechselrichter-Leistung ist
        gewollte Auslegung: man tauscht Ertrag in der Mittagsspitze gegen
        Ertrag im Schwachlicht. Üblich sind 1,1–1,3, bei Ost/West bis etwa 1,5;
        der Melder von #354 liegt bei 1,38. Ein Check, der das anmeckert,
        erzieht den Anwender dazu, falsche Zahlen einzutragen, damit Ruhe ist.

        Gemeldet wird deshalb erst oberhalb von `DC_AC_MELDESCHWELLE` — dort ist
        die wahrscheinlichste Erklärung nicht mehr die Auslegung, sondern ein
        Pflegefehler: die Wechselrichter-Leistung steht im kWp-Feld des Strings
        (genau der Fall aus #354) oder umgekehrt.

        Die Prüfung trat 2026-08-04 an die Stelle des früheren Abgleichs
        „Σ Module ≠ Anlagenleistung", der Überbelegung gar nicht kannte und beim
        Balkonkraftwerk zusätzlich falsch-positiv meldete (N-76).

        ⚠ Sie ersetzt ihn **nicht** — das war der Fehler. DC/AC misst Module
        gegen Wechselrichter; niemand hielt danach die Anlagenleistung noch
        gegen irgendetwas, obwohl sie der Nenner jeder spezifischen Kennzahl
        ist. Den Abgleich selbst führt seit F-58 wieder
        {@link _check_anlagenleistung_gegen_module}, jetzt beidseitig (mit und
        ohne BKW) statt einseitig.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.STAMMDATEN

        wechselrichter = [
            i for i in anlage.investitionen
            if i.typ == "wechselrichter" and i.ist_aktiv_an(heute)
        ]
        if not wechselrichter:
            return ergebnisse

        for wr in wechselrichter:
            grenze_kw = get_wr_grenze_kw(wr)
            if not grenze_kw:
                continue
            dc_kwp = sum(
                get_pv_kwp(m) for m in pv_module
                if getattr(m, "parent_investition_id", None) == wr.id
            )
            if dc_kwp <= 0:
                continue
            verhaeltnis = dc_kwp / grenze_kw
            if verhaeltnis <= DC_AC_MELDESCHWELLE:
                continue
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="wr_modulleistung_vielfach",
                meldung=f"{wr.bezeichnung}: Modulleistung ist mehr als das "
                        f"{fmt_zahl(DC_AC_MELDESCHWELLE, 0)}-fache der Wechselrichter-Leistung",
                details=(
                    f"{fmt_zahl(dc_kwp, 2)} kWp Module an {fmt_zahl(grenze_kw, 2)} kW "
                    f"(Verhältnis {fmt_zahl(verhaeltnis, 2)}). Überbelegung ist normal, "
                    f"dieses Verhältnis aber ungewöhnlich hoch — steht in einem "
                    f"„Leistung (kWp)“-Feld versehentlich die Wechselrichter-"
                    f"Leistung statt der Modulleistung?"
                ),
                ziel=ziel_komponente(wr.id, parameter="max_leistung_kw", typ="wechselrichter"),
            ))

        return ergebnisse

    # ─── Strompreise ─────────────────────────────────────────────────────

    def _check_strompreise(
        self,
        anlage: Anlage,
        monatsdaten: list | None = None,
        *,
        hat_stundenwerte: bool = True,
    ) -> list[CheckErgebnis]:
        """Prüfungen rund um die Tarifliste.

        ``hat_stundenwerte`` (N-267) wird vom **async** Aufrufer erhoben und
        hereingereicht — diese Methode bleibt bewusst synchron. Vorbelegung
        ``True`` heißt „keine Meldung": ein unbekannter Zustand darf keinen
        Hinweis erzeugen, den der Anwender nicht auflösen kann.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.STROMPREISE

        # Nur allgemeine Tarife prüfen
        tarife = sorted(
            [s for s in anlage.strompreise if s.verwendung == "allgemein"],
            key=lambda s: s.gueltig_ab,
        )

        if not tarife:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.ERROR, code="kein_strompreis",
                meldung="Kein Strompreis vorhanden",
                details="Strompreise sind für Finanz-Auswertungen und ROI-Berechnungen erforderlich",
                ziel=ziel_tarif(neu=True),
            ))
            return ergebnisse

        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.OK, code="strompreise_ok",
            meldung=f"{len(tarife)} Strompreis-Tarif(e) vorhanden",
        ))

        # ── Tarif ohne Einspeisevergütung, obwohl eingespeist wird ───────────
        # Seit 08.08.2026 belegt eedc das Feld mit **0** vor, statt einen
        # EEG-Satz aus der Anlagengröße zu raten (die Sätze ändern sich
        # laufend; den geltenden kennt nur der Betreiber). Damit die 0 nicht
        # still bleibt, meldet sie der Checker — aber nur, wenn tatsächlich
        # eingespeist wurde: 0 ct ist bei Volleinspeisung ohne Vergütung oder
        # nach dem Ende der EEG-Förderung ein richtiger Wert, und ein Hinweis,
        # den niemand abstellen kann, ist die P-6-Falle.
        # F-38 (#382 azywietz-web): Zwei Korrekturen an dieser Regel.
        #
        # (1) **Eine Schwelle.** Sie löste bei JEDER erfassten Kilowattstunde
        #     aus. Ein Balkonkraftwerk mit Nulleinspeisung (AC-Grenze ≤
        #     Hausverbrauch) speist trotzdem eine Regelungstoleranz ein — beim
        #     Melder ~5 kWh in fünf Monaten — und 0 ct ist dort der RICHTIGE
        #     Wert. Ohne Schwelle war das ein Hinweis, den nur ein FALSCHER
        #     Vergütungssatz abstellt: die P-6-Falle, vor der der Kommentar
        #     unter dieser Regel seit dem 08.08. selbst warnt.
        # (2) **Der Text fordert nicht mehr, er nennt die Rechenfolge.**
        #     Maßgabe Gernots (18.08.): „Was der Benutzer einträgt, wird
        #     gerechnet." Eine 0 im Feld ist eine Angabe, keine Nachlässigkeit
        #     — eedc bewertet sie nicht (`feedback_eedc_ist_nicht_die_strom_
        #     polizei`). Deshalb INFO statt WARNING: es liegt kein Datenfehler
        #     vor, sondern eine Folge der Eingabe.
        #
        # Was die Meldung trotzdem rechtfertigt: seit dem 08.08. belegt eedc das
        # Feld mit 0 VOR (statt einen EEG-Satz zu raten, Forum T89667 #122) —
        # „nie angefasst" und „bewusst 0" sind im Feld nicht unterscheidbar. Die
        # Zeile ist der Ersatz für diese fehlende Unterscheidung, nicht eine
        # Aufforderung.
        # #392: Tarife mit variabler Vergütung ausgenommen — dort ist der
        # Stammwert nur der Fallback, der Satz des Monats steht in
        # `Monatsdaten.einspeise_durchschnittspreis_cent`. Ein 0-ct-Stammwert
        # ist bei so einem Tarif keine „0-ct-Rechnung", und die Meldung wäre
        # durch keine richtige Eingabe abstellbar (P-6-Falle).
        gratis_tarife = [
            t for t in tarife
            if not t.einspeiseverguetung_cent_kwh
            and not getattr(t, "einspeisung_variabel", False)
        ]
        gratis_monate = [
            m for m in (monatsdaten or [])
            if (m.einspeisung_kwh or 0) > 0
            # Stichtag ist der Monatserste, wie bei `baue_finanz_zeile` —
            # über das geteilte P8-Prädikat statt handgeschriebener Vergleiche.
            and any(t.gilt_am(date(m.jahr, m.monat, 1)) for t in gratis_tarife)
        ]
        einspeisung_kwh = sum((m.einspeisung_kwh or 0) for m in gratis_monate)
        # Auf ein Jahr hochgerechnet, damit die Schwelle nicht von der Länge des
        # erfassten Zeitraums abhängt: fünf Monate mit 5 kWh sind dieselbe Lage
        # wie zwölf mit 12.
        jahres_einspeisung = (
            einspeisung_kwh * 12 / len(gratis_monate) if gratis_monate else 0.0
        )
        if gratis_monate and jahres_einspeisung >= EINSPEISUNG_MELDESCHWELLE_KWH_JAHR:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="einspeisung_null_cent",
                meldung=(
                    f"{len(gratis_tarife)} Tarif(e) rechnen die Einspeisung mit "
                    f"0 ct/kWh"
                ),
                details=(
                    "eedc rechnet den Einspeise-Erlös dieser Zeiträume mit 0 ct/kWh — "
                    "so, wie es im Tarif steht; in Cockpit, ROI und Jahresbericht "
                    "bleibt er damit 0 €. Richtig ist das bei Nulleinspeisung, bei "
                    "unvergüteter Volleinspeisung und nach dem Ende der EEG-Förderung. "
                    "Wer eine Vergütung bekommt, trägt seinen Satz ein — bei "
                    "gestaffelter EEG-Vergütung den nach kWp gewichteten Mischsatz, "
                    "denn eedc rechnet flat mit dem Wert."
                ),
                ziel=ziel_tarif(gratis_tarife[0].id, feld="einspeiseverguetung_cent_kwh"),
            ))

        # ── Monate MIT DATEN vor dem ersten Tarif ────────────────────────────
        # Diese rechnen still mit der Vorbelegung (NETZBEZUG_DEFAULT_CENT).
        # Der Fall entsteht regelmäßig bei Neuinstallationen: erst Monate aus
        # der HA-Statistik importieren, danach den Tarif anlegen — dessen
        # Formular schlägt „heute" als Gültigkeitsbeginn vor (Forum simon42
        # #89667/60). Bewusst an den DATEN gemessen, nicht am
        # `installationsdatum`: das ist nullable, und genau bei frischen
        # Installationen leer — die Prüfung wurde dann komplett übersprungen.
        erster_tarif_ab = tarife[0].gueltig_ab
        monate_ohne_tarif = [
            m for m in (monatsdaten or [])
            # Stichtag ist der Monatserste (`baue_finanz_zeile`): ein Tarif ab
            # dem 15. gilt erst für den Folgemonat.
            if erster_tarif_ab > date(m.jahr, m.monat, 1)
        ]
        if monate_ohne_tarif:
            aeltester = min((m.jahr, m.monat) for m in monate_ohne_tarif)
            ergebnisse.append(CheckErgebnis(
                # ERROR statt WARNING (Gernot, 2026-08-15): Der Fallback auf die
                # Vorbelegung ist als *Rechenweg* in Ordnung — eedc muss mit
                # irgendetwas rechnen —, aber das Ergebnis ist ein **geratener
                # Preis auf gemessenen Mengen**. Netto-Ertrag, ROI und
                # Jahresbericht dieser Monate tragen damit eine Zahl, die nicht
                # aus den Daten des Betreibers stammt; das ist ein Fehler und
                # keine Randnotiz. Auflösbar ist er in einem Schritt (Gültig-ab
                # des ältesten Tarifs zurückziehen), deshalb keine P-6-Falle.
                kategorie=kat, schwere=CheckSeverity.ERROR, code="monate_vor_erstem_tarif",
                meldung=(
                    f"{len(monate_ohne_tarif)} Monat(e) mit Daten liegen vor dem "
                    f"ersten Tarif ({erster_tarif_ab.strftime('%m/%Y')})"
                ),
                # Handgriff L3 (12.10.2026): der Satz nennt BEIDE Preisseiten der Vorbelegung — bis dahin nur die
                # 30 ct, obwohl der Netzbezug mit einem gepflegten Monats-Ø und die Einspeisung mit 8,2 ct rechnet.
                details=(
                    f"Ab {aeltester[1]:02d}/{aeltester[0]} sind Werte erfasst, aber kein "
                    f"Strompreis hinterlegt — diese Monate rechnen mit der Vorbelegung: "
                    f"Netzbezug {fmt_zahl(NETZBEZUG_DEFAULT_CENT, 0)} ct/kWh (bzw. dem gepflegten "
                    f"Monats-Ø), Einspeisung {fmt_zahl(EINSPEISEVERGUETUNG_DEFAULT_CENT, 1)} ct/kWh "
                    f"(bzw. dem gepflegten Monatssatz). Beim ältesten Tarif das "
                    f"Gültig-ab-Datum auf den Beginn der Daten zurücksetzen; die "
                    f"Auswertungen rechnen sofort neu."
                ),
                ziel=ziel_tarif(tarife[0].id, feld="gueltig_ab"),
            ))

        # ── Lücken ZWISCHEN Tarifen ──────────────────────────────────────────
        # Anker ist der früheste bekannte Betriebsbeginn: Inbetriebnahme oder
        # der erste Monat mit Daten, je nachdem was früher liegt.
        anker = [d for d in (
            anlage.installationsdatum,
            date(*min((m.jahr, m.monat) for m in monatsdaten), 1) if monatsdaten else None,
        ) if d]
        if anker:
            start = min(anker)
            for tarif in tarife:
                # Der führende Fall ist oben schon (präziser) gemeldet.
                if tarif.gueltig_ab > start and not (
                    monate_ohne_tarif and tarif.gueltig_ab == erster_tarif_ab
                ):
                    ergebnisse.append(CheckErgebnis(
                        kategorie=kat, schwere=CheckSeverity.WARNING, code="strompreis_luecke",
                        meldung=f"Strompreis-Lücke: {start.strftime('%d.%m.%Y')} bis {tarif.gueltig_ab.strftime('%d.%m.%Y')}",
                        ziel=ziel_tarif(neu_art="allgemein", ab=start.isoformat()),
                    ))
                # Nächster erwarteter Start (Tag nach gueltig_bis)
                if tarif.gueltig_bis:
                    start = tarif.gueltig_bis + timedelta(days=1)
                else:
                    start = date.today()  # Offenes Ende = aktuell gültig

        # ── Zeittarif ohne Stundenwerte (N-267) ─────────────────────────────
        # Ein Zeitfenster wird über die GEMESSENEN Stundenwerte gewichtet. Wo es
        # keine gibt — handgetragene Monate, kein zugeordneter Netzbezugs-Sensor
        # —, rechnet eedc mit dem Hochtarif. Das ist die richtige Rechnung (nie
        # erfunden), aber es ist zu viel, und ohne diesen Satz merkt es niemand:
        # der Tarif ist gepflegt, die Fenster stehen da, und die Zahl sieht
        # plausibel aus.
        #
        # ⛔ KEINE eigene Kategorie und KEIN zweiter Melder: der Hinweis haengt
        # an der bestehenden Strompreis-Prüfung. Die fehlende Stundenabdeckung
        # als solche meldet `_check_energieprofil_abdeckung` bereits — hier geht
        # es um die FOLGE für den Preis, die dort nicht vorkommt (Tor 3, zweiter
        # Ausgang: „meldet es, aber nennt die Folge nicht" ⇒ Fund am Text).
        mit_fenstern = [t for t in tarife if getattr(t, "zeitfenster", None)]
        if mit_fenstern and monatsdaten and not hat_stundenwerte:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="zeittarif_ohne_stundenwerte",
                meldung="Zeittarif hinterlegt, aber keine Stundenwerte vorhanden",
                details=(
                    "Ein Zeitfenster (HT/NT) wird über die gemessenen Stundenwerte "
                    "gewichtet — die gibt es nur, wo der Netzbezug über einen "
                    "zugeordneten Sensor läuft. Ohne sie rechnet eedc mit dem "
                    "Arbeitspreis aus den Stammdaten, also mit dem Hochtarif: deine "
                    "Stromkosten stehen damit zu hoch, und Ersparnis und "
                    "Amortisation entsprechend zu niedrig. Abhilfe: den Netzbezug "
                    "als Sensor zuordnen. Steht der Tarif auf der Vertragsart "
                    "„Dynamischer Tarif\", zeigt der Monatsabschluss zusätzlich das Feld "
                    "„Ø Strompreis (dynamisch)\" — dort gilt der Durchschnittspreis aus "
                    "deiner Abrechnung vor dem Tarif."
                ),
                ziel=ziel_datenquelle(feld="netzbezug_kwh"),
            ))

        # ── Zwei Tarife derselben Verwendung mit IDENTISCHEM Gültig-ab ───────
        # B6 (#392-Rest, Prüfbericht 2026-08-22): `lade_tarife_fuer_anlage`
        # sortiert `gueltig_ab DESC` und nimmt den ersten je Verwendung — bei
        # Gleichstand entscheidet die DB-Reihenfolge, welcher Satz rechnet:
        # ein stummer Münzwurf. NUR dieser Gleichstand ist die Anomalie. Die
        # normale Tarif-Folge (neuer Satz beginnt, der alte bleibt offen) ist
        # der gestützte Weg — der jüngere gewinnt deterministisch ab seinem
        # Beginn — und bleibt bewusst ohne Meldung: eine Überlappungs-Warnung
        # darauf wäre eine Dauer-Meldung auf funktionierenden Anlagen
        # (P-6-Falle; gemessen 22.08.: kein Auto-Schließen beim Anlegen).
        nach_start: dict[tuple[str, date], list] = {}
        for t in anlage.strompreise:
            nach_start.setdefault(
                (t.verwendung or "allgemein", t.gueltig_ab), []
            ).append(t)
        for (verwendung, ab), gleich in sorted(nach_start.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            if len(gleich) < 2:
                continue
            namen = ", ".join(
                t.tarifname or f"{fmt_zahl(t.netzbezug_arbeitspreis_cent_kwh, 1)} ct"
                for t in gleich
            )
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING, code="tarife_gleicher_tag",
                meldung=(
                    f"{len(gleich)} Tarife ({verwendung}) beginnen am selben Tag "
                    f"({ab.strftime('%d.%m.%Y')})"
                ),
                details=(
                    f"Betroffen: {namen}. Bei gleichem Gültig-ab-Datum ist nicht "
                    "bestimmt, welcher der Sätze rechnet — eedc nimmt einen der "
                    "beiden, ohne dass eine Regel entscheidet. Einen der Tarife "
                    "löschen oder sein Gültig-ab-Datum anpassen; danach ist die "
                    "Wahl eindeutig."
                ),
                ziel=ziel_tarif(gleich[0].id),
            ))

        # ⛔ **Hier stand am 11.09.2026 zwischenzeitlich ein Hinweis
        # „Strompreis-Sensor zugeordnet, Tarif nicht als dynamisch geführt".
        # Er ist zurückgenommen, und der Grund gehört hierher, damit ihn
        # niemand erneut baut:**
        #
        # Der Zuordnungs-Slot für diesen Sensor ist selbst nur bei
        # `vertragsart == "dynamisch"` sichtbar (`datenquellen.py`, begründet
        # mit Forum #89667/54). Der gemeldete Zustand entsteht deshalb fast nur
        # nach einem **Tarifwechsel** dynamisch → fest, bei dem das Mapping
        # stehen bleibt — also nach einer **bewussten** Handlung des Anwenders.
        # Ihm dann zu melden, seine Vertragsart stehe nicht auf dynamisch, ist
        # eine Meldung über einen Zustand **ohne Folge**: eedc rechnet seit
        # #412 ohnehin mit den gemessenen Stundenpreisen, wo es welche gibt.
        #
        # ⚑ Dieselbe Linie wie beim Wärmestrom-Hinweis weiter unten
        # (dietmar1968, #89667/87): Ein Hinweis, den keine Eingabe abstellt und
        # der nichts bewirkt, ist Rauschen.

        # Spezialtarife prüfen (WP / E-Auto)
        verwendungen = _tarif_verwendungen(anlage.strompreise)
        heute = date.today()
        hat_wp = any(i.typ == "waermepumpe" and i.ist_aktiv_an(heute) for i in anlage.investitionen)
        hat_eauto = any(i.typ == "e-auto" and i.ist_aktiv_an(heute) for i in anlage.investitionen)
        # Wer einen Einheitstarif hat — der Normalfall —, kann diesen Hinweis
        # durch keine Eingabe abstellen; genau deshalb kam die Bitte ums
        # Quittieren (dietmar1968, Forum #89667/87). Quittieren ist
        # ausgeschlossen ([[feedback_daten_checker_kein_akzeptiert]]), und eine
        # schärfere Bedingung gibt es nicht: ein Wärmestrom-Tarif ist unabhängig
        # von jedem anderen Parameter, „habe ich nicht" ist im Datenmodell nicht
        # von „noch nicht eingetragen" zu unterscheiden. Also sagt der Hinweis,
        # was ohne ihn passiert, und dass Nichtstun in Ordnung ist — wie der
        # Ladetarif-Hinweis darunter. Die Meldung beschreibt seither einen
        # Zustand statt einen Mangel zu behaupten.
        if hat_wp and "waermepumpe" not in verwendungen:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="wp_allgemeiner_tarif",
                meldung="Wärmepumpe rechnet mit dem allgemeinen Tarif",
                details=(
                    "Es ist kein Tarif mit Verwendung „Wärmepumpe“ hinterlegt — "
                    "der WP-Strom wird deshalb mit dem allgemeinen Arbeitspreis "
                    "bewertet. Wer einen eigenen Wärmestrom-Tarif hat (§14a, "
                    "separater Zähler), ergänzt ihn hier. Wer einen Einheitstarif "
                    "hat, muss nichts tun: die Rechnung stimmt dann bereits, und "
                    "dieser Hinweis bleibt als Information stehen."
                ),
            ))
        # Ladetarif hängt an der Verwendung `wallbox` — „e-auto" gibt es als
        # Verwendung nicht (`Strompreis.verwendung`: allgemein | waermepumpe |
        # wallbox), das Formular bietet sie nicht an und
        # `resolve_strompreis_for_komponente` kennt sie auch nicht. Der Hinweis
        # war damit unerfüllbar: er stand bei jedem E-Auto dauerhaft, ohne dass
        # ihn irgendeine Eingabe hätte abstellen können. Was ein Anwender
        # wirklich hinterlegen kann und was gelesen wird, ist der Wallbox-Tarif
        # — beide Dashboards ziehen ihn („E-Auto lädt über Wallbox",
        # investitionen/dashboard_eauto.py, dashboard_wallbox.py). Wallbox ohne E-Auto zählt genauso: der
        # Ladetarif hängt am Ladepunkt.
        hat_wallbox = any(i.typ == "wallbox" and i.ist_aktiv_an(heute) for i in anlage.investitionen)
        if (hat_eauto or hat_wallbox) and "wallbox" not in verwendungen:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="kein_ladetarif",
                meldung="Kein Ladetarif hinterlegt",
                details="E-Auto/Wallbox vorhanden – bei eigenem Ladetarif einen "
                        "Strompreis mit Verwendung „Wallbox“ ergänzen. Ohne ihn "
                        "rechnet eedc die Ladung mit dem allgemeinen Tarif. Wer keinen "
                        "eigenen Ladetarif hat, muss nichts tun — die Rechnung stimmt dann bereits.",
            ))

        # Plausibilität der Werte
        for tarif in tarife:
            name = tarif.tarifname or f"ab {tarif.gueltig_ab.strftime('%d.%m.%Y')}"
            preis = tarif.netzbezug_arbeitspreis_cent_kwh
            if preis is not None and (preis < 5 or preis > 80):
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.WARNING, code="arbeitspreis_ungewoehnlich",
                    meldung=f"Arbeitspreis ungewöhnlich: {fmt_zahl(preis, 1)} ct/kWh ({name})",
                    details="Erwarteter Bereich: 5–80 ct/kWh",
                    ziel=ziel_tarif(tarif.id, feld="netzbezug_arbeitspreis_cent_kwh"),
                ))

            verg = tarif.einspeiseverguetung_cent_kwh
            if verg is not None and (verg < 0 or verg > 30):
                ergebnisse.append(CheckErgebnis(
                    kategorie=kat, schwere=CheckSeverity.WARNING, code="einspeiseverguetung_ungewoehnlich",
                    meldung=f"Einspeisevergütung ungewöhnlich: {fmt_zahl(verg, 1)} ct/kWh ({name})",
                    details="Erwarteter Bereich: 0–30 ct/kWh",
                    ziel=ziel_tarif(tarif.id, feld="einspeiseverguetung_cent_kwh"),
                ))

        return ergebnisse

    # ─── Investitionen ───────────────────────────────────────────────────

    def _check_speicher_kapazitaet_einheit(
        self, inv, name: str, kap_kwh, alle_invs
    ) -> list[CheckErgebnis]:
        """Wh statt kWh — erkannt am **Widerspruch**, nicht an einer Schwelle (N-235).

        Das Balkonkraftwerk fragt seine Akku-Kapazität in **Wh**
        (`BalkonkraftwerkFelder.tsx`, „z.B. 1600 Wh für Anker SOLIX"), die
        Speicher-Investition daneben in **kWh** (`SpeicherFelder.tsx`). Wer den
        Zahlenwert von oben nach unten überträgt, liegt um **Faktor 1000**
        daneben — und nichts fiel bisher auf: Vollzyklen, Auslastung,
        Speicher-ROI und die Ladeprognose rechnen still gegen einen Nenner,
        den es nicht gibt. Real eingetreten bei azywietz-web (Discussion #366,
        11.08.2026): Anker Solarbank 3 mit 5.376 **Wh**, in eedc als 5.376
        **kWh** geführt.

        **Warum keine absolute Obergrenze** (Entscheid Gernot 11.08.2026): Eine
        Grenze „mehr als X kWh ist unplausibel" wäre geraten und meldete bei
        einer echten Großanlage dauerhaft falsch — und eine Meldung, die man
        nicht wegklicken kann, muss richtig sein
        ([[feedback_daten_checker_kein_akzeptiert]]). Hier braucht es keine:
        Zwei gepflegte Felder desselben Geräts tragen **denselben Zahlenwert**
        in zwei Einheiten. Ein Speicher mit 5.376 kWh neben einem
        Balkonkraftwerk mit 5.376 Wh existiert nicht.

        Gemeldet wird nur, was der Anwender selbst auflösen kann — mit der
        Zahl, die er eintragen soll. **Kein stiller Umbau seiner Daten.**
        """
        ergebnisse: list[CheckErgebnis] = []
        if kap_kwh is None or kap_kwh <= 0:
            return ergebnisse

        parent_id = getattr(inv, "parent_investition_id", None)
        if not parent_id:
            return ergebnisse

        # Wie in `_check_bkw_akku_erfassungsweg`: über die bereits geladene
        # Liste, NICHT über die `parent`-Beziehung — die ist nicht eager
        # geladen, ein Zugriff wäre im Async-Kontext ein MissingGreenlet.
        parent = next(
            (p for p in (alle_invs or []) if p.id == parent_id and p.typ == "balkonkraftwerk"),
            None,
        )
        if parent is None:
            return ergebnisse

        roh_wh = (parent.parameter or {}).get("speicher_kapazitaet_wh")
        try:
            wh = float(roh_wh)
        except (TypeError, ValueError):
            return ergebnisse
        if wh <= 0:
            return ergebnisse

        # Derselbe Zahlenwert in zwei Einheiten. Toleranz nur gegen
        # Tipp-/Rundungsnähe (5376 vs. 5375), nicht als Schwelle.
        if abs(wh - kap_kwh) > max(1.0, wh * 0.01):
            return ergebnisse

        def _de(wert: float, nachkomma: int) -> str:
            return fmt_zahl(wert, nachkomma)

        ergebnisse.append(CheckErgebnis(
            kategorie=CheckKategorie.INVESTITIONEN,
            schwere=CheckSeverity.WARNING, code="kapazitaet_wh_statt_kwh",
            meldung=f"{name}: Kapazität vermutlich in Wh statt kWh eingetragen",
            details=(
                f"„{parent.bezeichnung}“ nennt {_de(wh, 0)} Wh, dieser Speicher "
                f"{_de(kap_kwh, 0)} kWh — derselbe Zahlenwert in zwei Einheiten. "
                f"Gemeint sind vermutlich {_de(wh / 1000.0, 3)} kWh. Solange die "
                "Kapazität tausendfach zu groß ist, rechnen Vollzyklen, Auslastung "
                "und die Wirtschaftlichkeit des Speichers gegen einen Nenner, den "
                "es nicht gibt."
            ),
            ziel=ziel_komponente(inv.id, parameter="kapazitaet_kwh", typ="speicher"),
            investition_id=inv.id,
        ))
        return ergebnisse

    def _check_wp_heizbetrieb_und_strom_heizen(
        self, inv, name: str, sensor_mapping: dict,
    ) -> list[CheckErgebnis]:
        """«Strom Heizbetrieb» und «Strom Heizen» beide zugeordnet — der Betriebsart-Zähler hat Vorrang.

        Die Regel steht in ``core/berechnungen/betriebsart_gemessen.py::modus_strom_zeile``: misst ein
        Betriebsart-Zähler den Heizbetrieb (``betriebsart_strom_heizen_kwh``), zählt eedc nur ihn, und der
        Summand ``strom_heizen_kwh`` geht nicht in die Heizen-Zahl ein (Handbuch Einstellungen §7, «Der
        Betriebsart-Zähler im Block Heizen»). Bei richtiger Zuordnung ist das gewollt; liegt im Betriebsart-Feld
        aber ein anderer Zähler (Melderfall pipp086 #438: Heizen zeigte den Kühlwert), sieht der Anwender ohne
        diesen Hinweis nicht, warum sein «Strom Heizen» nicht zählt (Triage 3.11.2026, Gernot: bauen).

        ⚠ **Nur Heizen.** Die Summanden sind ``strom_heizen_kwh`` und ``strom_warmwasser_kwh``
        (``FEINE_STROM_FELDER``), die Betriebsart-Zähler Heizen · Kühlen · Lüften · Entfeuchten
        (``BETRIEBSART_STROM_FELD``, kein Warmwasser) — nur bei Heizen stehen zwei Felder für dieselbe Menge.

        «Zugeordnet» wie in ``kuehl_zaehler.hat_kuehl_zaehler``: eine Quellenwahl der Datenquellen-Fläche
        entscheidet (``keine`` = nicht zugeordnet), sonst ein HA-Sensor im Mapping; Innengeräte-Kopien
        (``…-3``) zählen über ``basis_feld_key`` mit.
        """
        from backend.core.betriebsmodus import BETRIEBSART_STROM_FELD, HEIZEN

        def _zugeordnet(feld: str) -> bool:
            return _wp_feld_zugeordnet(inv.id, sensor_mapping, feld)

        if not (_zugeordnet(BETRIEBSART_STROM_FELD[HEIZEN]) and _zugeordnet("strom_heizen_kwh")):
            return []
        return [CheckErgebnis(
            kategorie=CheckKategorie.INVESTITIONEN, schwere=CheckSeverity.WARNING, code="wp_strom_heizbetrieb_und_heizen_belegt",
            meldung=f"{name}: „Strom Heizbetrieb“ und „Strom Heizen“ beide belegt",
            details=(
                "Der Betriebsart-Zähler „Strom Heizbetrieb“ hat Vorrang — „Strom Heizen“ wird nicht gezählt. "
                "Misst der Betriebsart-Zähler wirklich den Heizbetrieb, ist das richtig und nichts zu tun. "
                "Wer Heizen und Warmwasser getrennt misst, lässt den Betriebsart-Zähler leer. Liegt dort ein "
                "anderer Zähler (etwa der Kühlbetrieb), zeigt eedc unter Heizen dessen Wert."
            ),
            ziel=ziel_datenquelle(geraet=inv.id),
        )]

    def _check_wp_strom_felder_ohne_schalter(
        self, inv, name: str, param: dict, sensor_mapping: dict,
    ) -> list[CheckErgebnis]:
        """«Strom Heizen»/«Strom Warmwasser» zugeordnet, der Schalter «Getrennte Strommessung» aber aus (Melder pipp086 #463).

        Die beiden Felder sind die **Summanden** der getrennten Strommessung — die Registry bietet sie nur mit dem
        Kennzeichen an (``bedingung: getrennte_strommessung``, hart), und ohne es rechnet der Monat den Gerätestrom allein
        aus dem Gesamtzähler; die feinen Felder sind dann keine Teile des Stroms (``wp_strom.get_wp_strom_kwh``,
        Nicht-getrennt-Zweig). Eine Zuordnung an diesen Feldern bei ausgeschaltetem Kennzeichen ist also eine Messung, die
        eedc nicht als Aufteilung liest: Heizen bleibt leer, der ganze Strom steht unter «nicht aufgeteilt» — ohne dass
        eine Fläche den Grund nennt. Kein Umschalten durch eedc (der Schalter ist eine Aussage des Anwenders über seine
        Messung); «zugeordnet» wie im Nachbarn ``_check_wp_heizbetrieb_und_strom_heizen`` (``_wp_feld_zugeordnet``).
        """
        if param.get("getrennte_strommessung"):
            return []
        belegt = [label for feld, label in (("strom_heizen_kwh", "Strom Heizen"), ("strom_warmwasser_kwh", "Strom Warmwasser"))
                  if _wp_feld_zugeordnet(inv.id, sensor_mapping, feld)]
        if not belegt:
            return []
        felder = " und ".join(f"„{b}“" for b in belegt)
        return [CheckErgebnis(
            kategorie=CheckKategorie.INVESTITIONEN, schwere=CheckSeverity.WARNING, code="wp_strom_zugeordnet_getrennte_messung_aus",
            meldung=f"{name}: Strom Heizen/Warmwasser zugeordnet, aber „Getrennte Strommessung“ ist aus",
            details=(
                f"Zugeordnet: {felder}. Diese Zähler zählt eedc erst als Teile des Wärmepumpen-Stroms, wenn der Schalter "
                "„Getrennte Strommessung (Heizen / Warmwasser)“ an ist — bis dahin bleibt Heizen/Warmwasser leer und der "
                f"ganze Strom erscheint als „nicht aufgeteilt“. Einschalten in der Wärmepumpe "
                f"„{inv.bezeichnung or name}“. "
                "Wer bewusst nur den Gesamtzähler nutzt, löst die beiden Zuordnungen stattdessen."
            ),
            ziel=ziel_komponente(inv.id, parameter="getrennte_strommessung", typ="waermepumpe"),
        )]

    def _check_wechselrichter_pv_altbestand(
        self, inv, name: str, sensor_mapping: dict,
    ) -> list[CheckErgebnis]:
        """Eine alte PV-Zuordnung am Wechselrichter — und wohin sie gehoert.

        Der Wechselrichter ist **kein PV-Erzeuger** (Entscheid 24.08.2026,
        Begruendung in `core/field_definitions.py`). Sein `pv_erzeugung_kwh`
        traegt seither `nur_bestand`: nicht mehr pflegbar, nur noch sichtbar,
        solange eine Zuordnung daran haengt.

        ⚠ **Warum WARNING und nicht INFO** — anders als beim BKW-Akku
        (`_check_bkw_akku_erfassungsweg`, dort INFO): Dort liegen die Werte
        vor und werden angezeigt, nur eben monatlich. Hier wird der Sensor
        **von niemandem gelesen**, und schlimmer: solange er hing, meldete die
        Zuordnungs-Flaeche die PV als abgedeckt (er besetzte die Gruppe
        `pv_energie`). Die Live-Kachel fiel dadurch auf die Hochrechnung aus der
        Leistung zurueck — beim Melder von #388 rund 31 % zu hoch. Das ist ein
        Defekt in seinen Zahlen, keine Auskunft.

        Gemeldet wird beides, was es geben kann: eine **Sensor-Zuordnung** und
        ein von Hand gepflegter **Monatswert**. Nichts wird angefasst
        ([[feedback_kein_grosser_heiler_knopf]]); der Text nennt die Handlung.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.INVESTITIONEN

        inv_map = ((sensor_mapping or {}).get("investitionen") or {})
        eintrag = inv_map.get(str(inv.id)) or inv_map.get(inv.id) or {}
        felder = (eintrag.get("felder") or {}) if isinstance(eintrag, dict) else {}
        zuordnung = felder.get("pv_erzeugung_kwh")
        hat_zuordnung = bool(
            zuordnung.get("entity_id") if isinstance(zuordnung, dict) else zuordnung
        )

        monate = sorted(
            (imd.jahr, imd.monat)
            for imd in (inv.monatsdaten or [])
            if (imd.verbrauch_daten or {}).get("pv_erzeugung_kwh") is not None
        )
        if not hat_zuordnung and not monate:
            return ergebnisse

        teile: list[str] = []
        if hat_zuordnung:
            teile.append(
                "Am Wechselrichter haengt ein PV-Zaehler. Er wird nicht "
                "ausgewertet: eedc fuehrt die PV-Erzeugung an den PV-Modulen "
                "und -- fuer die ganze Anlage -- unter Anlage (Basis) als "
                "PV-Erzeugung Zaehlerstand."
            )
        if monate:
            von = f"{monate[0][1]:02d}/{monate[0][0]}"
            bis = f"{monate[-1][1]:02d}/{monate[-1][0]}"
            zeitraum = von if len(monate) == 1 else f"{von} bis {bis}"
            teile.append(
                f"Fuer {len(monate)} Monate ({zeitraum}) ist hier ausserdem ein "
                "PV-Monatswert von Hand gepflegt. Auch er zaehlt nirgends mit."
            )
        teile.append(
            "So gehoert es zugeordnet: Misst du je String, dann am jeweiligen "
            "PV-Modul. Hast du nur einen Zaehler fuer die ganze Anlage, dann "
            "in den Datenquellen in der Gruppe Anlage (Basis) "
            "bei PV-Erzeugung Zaehlerstand -- eedc verteilt die Menge dann "
            "nach kWp auf deine Module. "
            "Die alte Zuordnung kannst du danach entfernen; sie bleibt so "
            "lange sichtbar, bis du sie loeschst."
        )
        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING, code="wr_pv_zuordnung_nicht_ausgewertet",
            meldung=f"{name}: PV-Zuordnung am Wechselrichter wird nicht ausgewertet",
            details=" ".join(teile),
            ziel=ziel_datenquelle(geraet=inv.id, feld="pv_erzeugung_kwh"),
        ))
        return ergebnisse

    def _check_abgabe_kandidat(self, inv, name: str) -> list[CheckErgebnis]:
        """§9.2 (05.09.2026): Ein *Sonstiges/Erzeuger*, der aussieht wie eine Abgabe.

        Der Fall, an dem der dritte Weg aufging (#402, N-378): zwei Übergabe-
        Wechselrichter standen als *Erzeuger*, mit Einspeise-Zähler und Erlös,
        und ihre „Erzeugung" war das Integral der abgegebenen Leistung — eedc
        zählte sie als Eigenverbrauch des Hauses. Beleglage statt Bauart: gemeldet
        wird ein Erzeuger, dessen gepflegte Monate **Einspeisung UND Erlös**
        tragen und dessen Erzeugung nie über der Einspeisung liegt (also nichts
        davon im Haus bleibt). INFO, freiwillig — eedc stellt nichts um
        ([[feedback_kein_grosser_heiler_knopf]]); die Kategorie wählt der Anwender.
        """
        ergebnisse: list[CheckErgebnis] = []
        kategorie = (inv.parameter or {}).get(_PARAM_SONSTIGES["KATEGORIE"])
        if inv.typ != "sonstiges" or kategorie != "erzeuger":
            return ergebnisse
        treffer = 0
        for imd in (inv.monatsdaten or []):
            d = imd.verbrauch_daten or {}
            einsp = float(d.get("einspeisung_kwh") or 0)
            erloes = float(d.get("einspeise_erloes_euro") or 0)
            erz = float(d.get("erzeugung_kwh") or 0)
            if einsp > 0 and erloes > 0 and erz <= einsp + 1e-6:
                treffer += 1
        if not treffer:
            return ergebnisse
        ergebnisse.append(CheckErgebnis(
            kategorie=CheckKategorie.INVESTITIONEN, schwere=CheckSeverity.INFO, code="geraet_abgabe_an_dritte_frage",
            meldung=f"{name}: Gibt dieses Gerät Strom an Dritte ab?",
            details=(
                f"In {treffer} Monat(en) trägt der Erzeuger Einspeisung und Erlös, "
                "aber keine Erzeugung über die Einspeisung hinaus — so sieht eine "
                "Abgabe an Dritte aus (Mieterstrom, Allgemeinstrom, Nachbarhaus). "
                "Als Erzeuger zählt diese Energie zum Eigenverbrauch deines Hauses "
                "und hebt Autarkie und Eigenverbrauchsquote an. Wenn ein Zähler an "
                "der Übergabestelle sitzt: Kategorie auf „Abgabe an Dritte“ umstellen "
                "und den Zähler als „Abgabe“ zuordnen — eedc zieht die Menge dann "
                "vom Eigenverbrauch ab. Der Erlös bleibt dein Feld."
            ),
            ziel=ziel_komponente(inv.id, parameter="kategorie", typ="sonstiges"),
        ))
        return ergebnisse

    def _check_bkw_akku_erfassungsweg(self, inv, name: str, alle_invs) -> list[CheckErgebnis]:
        """Weist Weg-B-Altbestand auf den Kanon hin — mit benannter Handlung.

        Ein BKW-Akku wird als **eigene Speicher-Investition mit Parent
        Balkonkraftwerk** erfasst (Kanon seit 2026-07-31): nur so hat er
        Live-Leistung, Ladestand, Energiefluss-Knoten und Tages-/Stundenwerte.
        Die BKW-eigenen Felder `speicher_ladung_kwh`/`speicher_entladung_kwh`
        kennen nur einen Monatswert und sind seither `nur_manuell` — erfassbar,
        aber nicht mehr zuordenbar (`core/field_definitions.py`).

        Gemeldet wird NUR, wer die alten Felder tatsächlich gepflegt hat und
        noch kein Speicher-Kind am BKW hängen hat. Kein stiller Umbau seiner
        Daten ([[feedback_kein_grosser_heiler_knopf]]), sondern ein Hinweis mit
        Handlung ([[feedback_reparatur_statt_loesch_features]]) — die gepflegten
        Werte bleiben unangetastet und weiter sichtbar.
        """
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.INVESTITIONEN

        # Hängt schon ein Speicher am BKW? Dann ist der Anwender auf Weg A.
        # Bewusst über die bereits geladene Investitions-Liste statt über die
        # `children`-Backref: die ist NICHT eager-geladen (`__init__.py` lädt
        # `Anlage.investitionen` + `Investition.monatsdaten`), ein Zugriff wäre
        # im Async-Kontext ein Lazy-Load und damit ein MissingGreenlet-Fehler.
        if any(
            k.typ == "speicher" and k.parent_investition_id == inv.id
            for k in (alle_invs or [])
        ):
            return ergebnisse

        monate = sorted(
            (imd.jahr, imd.monat)
            for imd in (inv.monatsdaten or [])
            if any(
                (imd.verbrauch_daten or {}).get(f) is not None
                for f in ("speicher_ladung_kwh", "speicher_entladung_kwh")
            )
        )
        if not monate:
            return ergebnisse

        von = f"{monate[0][1]:02d}/{monate[0][0]}"
        bis = f"{monate[-1][1]:02d}/{monate[-1][0]}"
        zeitraum = von if len(monate) == 1 else f"{von} bis {bis}"
        ergebnisse.append(CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.INFO, code="akku_werte_nur_monatswert",
            meldung=f"{name}: Akku-Werte nur als Monatswert erfasst",
            details=(
                f"Für {len(monate)} Monate ({zeitraum}) sind Lade-/Entlademengen "
                "direkt am Balkonkraftwerk gepflegt. In dieser Form gibt es sie "
                "nur monatlich — im Live-Dashboard, im Tagesverlauf und im "
                "Energiefluss fehlt der Akku. "
                "Empfohlen: den Akku zusätzlich als eigene Investition vom Typ "
                "„Speicher“ anlegen und unter „Gehört zu“ "
                "dieses Balkonkraftwerk wählen; die Lade-/Entladesensoren "
                "dann dort zuordnen. "
                "Die bereits gepflegten Monatswerte bleiben erhalten und werden "
                "weiter angezeigt — es geht nichts verloren."
            ),
            ziel=ziel_datenquelle(geraet=inv.id),
        ))
        return ergebnisse

    def _check_investitionen(self, anlage: Anlage, monatsdaten: list[Monatsdaten]) -> list[CheckErgebnis]:
        ergebnisse: list[CheckErgebnis] = []
        kat = CheckKategorie.INVESTITIONEN

        # Reihenfolge nach Typ (#214 detLAN: WP vor Wallbox), nicht DB-ID.
        # Stilllegungsdatum-Filter via `ist_aktiv_an` (#608 Sweep): stillgelegte
        # Investitionen brauchen keine Stamm-Daten-Pflege mehr — Ausrichtung,
        # kWp, Anschaffungskosten sind dann historisch fixiert oder irrelevant.
        heute = date.today()
        aktive = sort_investitionen_nach_typ(i for i in anlage.investitionen if i.ist_aktiv_an(heute))
        # F-64: verdrängt eine Wallbox die Heimladungs-Felder am Fahrzeug?
        # Gleiche Erhebung wie `energieprofil.py::_check_tages_zusatzfelder`.
        hat_wallbox = any(
            i.typ == "wallbox" and i.ist_aktiv_an(heute) for i in anlage.investitionen
        )
        if not aktive:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.INFO, code="keine_aktiven_investitionen",
                meldung="Keine aktiven Investitionen vorhanden",
                ziel=ziel_komponente(neu="pv-module"),
            ))
            return ergebnisse

        # PV-Erzeugung anlagenweit prüfen (kWp-Verteilung-Etappe): gemessen=OK,
        # über Aggregat verteilt=INFO, Teil-Lücke=WARNING, gar keine PV-Quelle=
        # ERROR. Ersetzt die frühere Pro-Modul-„fehlt"-WARNING — ein einzelner
        # Gesamtwert (Monatsdaten.pv_erzeugung_kwh) deckt jetzt alle Strings ab.
        ergebnisse.extend(self._check_pv_erzeugung(anlage, monatsdaten))

        for inv in aktive:
            name = f"{inv.bezeichnung} ({inv.typ})"
            param = inv.parameter or {}
            # IA-V4 #243: alle in diesem Durchlauf erzeugten Befunde (inkl. der
            # _check_*_monatsdaten-Helper) dieser Investition zuordnen — der
            # Komponenten-Hub filtert darauf. Tagging am Schleifenende, da das
            # anlagenweite _check_pv_erzeugung VOR der Schleife läuft.
            _start = len(ergebnisse)
            ergebnisse.extend(self._check_abgabe_kandidat(inv, name))

            # Typ-spezifische Prüfungen
            if inv.typ == "pv-module":
                ergebnisse.extend(self._check_typ_pv_module(kat, inv, name))
            elif inv.typ == "balkonkraftwerk":
                ergebnisse.extend(self._check_typ_balkonkraftwerk(kat, inv, name, param, anlage, monatsdaten))
            elif inv.typ == "speicher":
                ergebnisse.extend(self._check_typ_speicher(kat, inv, name, param, anlage, monatsdaten))
            elif inv.typ == "e-auto":
                # Dienstwagen: keine PV-Ladungs-/ROI-Checks (kein PV-Bezug, kein Invest)
                if ist_dienstlich(param):
                    continue
                # E-15 (Stufe 2b): ein Gastfahrzeug hat keine Fahrleistung, keinen Vergleich und keine Kosten — die
                # Fragen dieses Prüfers stellen sich nicht (die allgemeinen Prüfungen darunter laufen weiter).
                if not ist_gastfahrzeug(param):
                    ergebnisse.extend(self._check_typ_e_auto(kat, inv, name, param, monatsdaten, hat_wallbox))
            elif inv.typ == "wallbox":
                ergebnisse.extend(self._check_typ_wallbox(kat, inv, name, param, monatsdaten))
            elif inv.typ == "wechselrichter":
                ergebnisse.extend(self._check_typ_wechselrichter(kat, inv, name, param, anlage))
            elif inv.typ == "waermepumpe":
                ergebnisse.extend(self._check_typ_waermepumpe(kat, inv, name, param, monatsdaten))
                ergebnisse.extend(self._check_wp_heizbetrieb_und_strom_heizen(inv, name, anlage.sensor_mapping or {}))
                ergebnisse.extend(self._check_wp_strom_felder_ohne_schalter(inv, name, param, anlage.sensor_mapping or {}))

            # Allgemeine Prüfungen für alle Typen
            ergebnisse.extend(self._check_alle_typen(kat, inv, name, param))

            for _e in ergebnisse[_start:]:
                _e.investition_id = inv.id

        return ergebnisse


def _standort_befund(anlage, kat) -> list[CheckErgebnis]:
    """Standort: Koordinaten (PVGIS) und Ort/PLZ (Community-Vergleich) — E5 V3 (Teil B Nr 132 + 133): eine Zeile."""
    ohne_koord = anlage.latitude is None or anlage.longitude is None
    ohne_ort = not anlage.standort_ort and not anlage.standort_plz
    if not (ohne_koord or ohne_ort):
        return []
    gruende = [g for g, fehlt in (
        ("Koordinaten werden für die PVGIS-Solarprognose benötigt", ohne_koord),
        ("Ort/PLZ wird für den Community-Benchmark-Vergleich nach Region benötigt", ohne_ort),
    ) if fehlt]
    return [CheckErgebnis(
        kategorie=kat, schwere=CheckSeverity.INFO, code="standort_fehlt",
        meldung=("Kein Standort hinterlegt (Koordinaten, Ort/PLZ)" if ohne_koord and ohne_ort
                 else "Keine Koordinaten hinterlegt" if ohne_koord else "Kein Standort hinterlegt (Ort/PLZ)"),
        details=("Wird für den Community-Benchmark-Vergleich nach Region benötigt" if not ohne_koord
                 else "; ".join(gruende)),
        ziel=ziel_anlage(feld="latitude" if ohne_koord else "standort_ort"),
    )]
