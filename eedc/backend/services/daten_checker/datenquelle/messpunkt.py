"""Daten-Checker — Messpunkt: Anlagenzähler gegen String-Zähler (N-588 F5, Vorlage Fassung 2, Entscheide 10.10.2026).

**Warum es das gibt.** Seit N-588 bewerten Ersparnis, USt und CO₂ den Eigenverbrauch ohne die Wandlungsverluste
(``Σ String-Zähler − Anlagenzähler``), wenn der **Messpunkt-Vertrag** hält (``core/berechnungen/pv_verteilung.
wandlungsverluste_grund``). Hält er nicht, zieht eedc nichts ab — still wäre das eine Zahl ohne Begründung, und eine
Fehlzuordnung des Anlagenzählers bliebe unentdeckt (Tor 3 von N-588 war ungedeckt: keine Kategorie zu Eigenverbrauch
oder Messpunkt). Diese Kategorie nennt den Grund und den Handgriff; sie rechnet nichts selbst, sie liest die
Komposition der Kanal-Monate (``kanal/bilanz_leser.monate_bilanz``) — dieselbe, aus der die Fakten ihre Verluste haben.

**Die Regeln** (alle nur in abgeschlossenen Kanal-Monaten; (a)–(c') nur, wenn F1 (i) und (ii) gelten — Anlagenzähler
mit voller Deckung, kein Rest des Anlagenzählers an ein Gerät ohne eigenen Zähler verteilt):

* (a) Verluste > ``WANDLUNGSVERLUSTE_SCHWELLE_PROZENT`` der Σ Strings ⇒ WARNING.
* (a') Verluste ≥ ``WANDLUNGSVERLUSTE_BKW_ANTEIL_PROZENT`` der Σ Balkonkraftwerk-Δ bei mindestens einem Balkonkraftwerk
  mit eigenem Δ ⇒ WARNING (der Anlagenzähler misst das Balkonkraftwerk offenbar nicht).
* (b) Σ Strings < Anlagenzähler um mehr als ``MEHR_ALS_STRINGS_PROZENT`` ⇒ INFO (bis N-588 stumm auf 0 geklemmt) —
  **nicht** bei aktivem DC-Speicher (gepflegt oder angenommen, Entscheid Master 10.10.2026): dort läuft die
  Netzladung der Batterie durch den Wechselrichter, und der Anlagenzähler zählt sie beim Entladen mit — mehr als die
  Strings ist dann kein Messpunkt-Fehler (gemessen an der Demo-Anlage, 10–12/2014 +5,3 %).
* (c') DC-gekoppelter Speicher und Anlagenzähler, mit Verlusten ⇒ INFO; ist die Kopplung nur abgeleitet (Speicher am
  Wechselrichter, nicht gepflegt), nennt der Text den Handgriff „Kopplung eintragen".
* (d) Kein Anlagenzähler, und in jedem der letzten drei abgeschlossenen Kanal-Monate ``Σ Strings − Einspeisung ≤ 10 %
  Σ Strings`` ⇒ INFO „Sieht nach Volleinspeisung aus" mit dem Handgriff AC-Ertragszähler als *PV gesamt (kWh)*
  (Entscheid §7.2, zweite Fassung: kein Sensor in zwei Feldern — ``datenquellen_validierung`` bleibt unverändert).
* (e) GitHub #428 (16.10.2026), nur Stammdaten und Zuordnung: Anlagenzähler „PV gesamt“, ein aktives PV-Modul ohne eigenen
  Zähler und ein Balkonkraftwerk mit eigenem Zähler ⇒ INFO (``_messpunkt_pv_gesamt_neben_bkw``) — genau die Lage, in der
  (a)–(c') wegen des verteilten Rests schweigen.

**Nachtrag N6 (Punkt 3, R5): (b) auch im laufenden Monat**, im Zustand «Kanal» aus der Komposition des Monats, im Zustand
«Bestand» (die gespeicherten Stundenwerte decken den Monat nicht) aus der Monatsstatistik der Zähler in Home Assistant
(``_messpunkt_laufend``). Seit Nachtrag N5 zeigt *Cockpit → Monat* die Summe der Tage — ein String, dessen Zähler 0 liefert, nimmt
dem Anlagenzähler dort den Rest (gemessen: 26 Novembertage, *Cockpit → Monat* 234,0, der Anlagenzähler 546; der Checker meldete
nur «3 Erzeuger über den Anlagen-Zählerstand abgedeckt»). Der Satz nennt Anlagenzähler, Summe und Geräte, den String mit 0 kWh,
seit wann sein Zähler in Home Assistant steht, und den Lösungsweg an der Quelle.

⛔ Kein Reparatur-Knopf, keine Schätzung, kein Verlustfaktor (F3). Die Schwellen sind konservativ gesetzt und nicht an
einer realen Anlage gemessen — die Konstanten stehen im Layer neben dem Vertrag, nicht hier.
"""

from __future__ import annotations

import asyncio
from datetime import datetime
from typing import Optional

from backend.core.berechnungen.pv_verteilung import (
    VERLUSTE_GRUND_DC_SPEICHER,
    VERLUSTE_GRUND_DC_SPEICHER_ANGENOMMEN,
    WANDLUNGSVERLUSTE_BKW_ANTEIL_PROZENT,
    WANDLUNGSVERLUSTE_SCHWELLE_PROZENT,
    wandlungsverluste_prozent,
)
from backend.core.zahlenformat import fmt_zahl
from backend.models.anlage import Anlage
from backend.services.daten_checker.kategorien import CheckErgebnis, CheckKategorie, CheckSeverity
from backend.services.daten_checker.ziele import ziel_datenquelle, ziel_komponente

#: (b) Ab dieser Differenz (Prozent der Σ Strings) zählt der Anlagenzähler „mehr als die Strings" — darunter ist es
#: Zählertoleranz und Ablesezeitpunkt.
MEHR_ALS_STRINGS_PROZENT = 2.0
#: (d) Höchstens dieser Anteil der Σ Strings darf in drei Monaten NICHT eingespeist sein, damit die Anlage nach
#: Volleinspeisung aussieht (die Wandlungsverluste eines Volleinspeisers liegen typisch bei wenigen Prozent).
VOLLEINSPEISUNG_REST_PROZENT = 10.0
#: (d) So viele abgeschlossene Kanal-Monate in Folge müssen das Muster zeigen.
VOLLEINSPEISUNG_MONATE = 3
#: Wie viele Monate eine Meldung beim Namen nennt.
BEISPIELE = 6


def _mitternacht(tag) -> int:
    """Wanduhr ``tag`` 00:00 in der Prozesszone als Unix-Sekunden — dieselbe Grenze wie das Tagesfenster der Kanal-Schicht
    (``kanal/fenster.tagesfenster``; die Schicht importiert der Daten-Checker nicht, Wächter ``test_kanal_lesen_waechter``)."""
    from datetime import time

    return int(round(datetime.combine(tag, time()).timestamp()))


def _monat(m: tuple[int, int]) -> str:
    return f"{m[1]:02d}/{m[0]}"


def _liste(eintraege: list[str]) -> str:
    text = ", ".join(eintraege[:BEISPIELE])
    if len(eintraege) > BEISPIELE:
        text += f" (+{len(eintraege) - BEISPIELE} weitere)"
    return text


class MesspunktChecks:
    """Prüfung: Messpunkt-Vertrag der Wandlungsverluste (Anlagenzähler gegen String-Zähler)."""

    async def _check_messpunkt(self, anlage: Anlage) -> list[CheckErgebnis]:
        from backend.services.kanal import bilanz_leser

        heute = datetime.fromtimestamp(bilanz_leser.uhr()).date()
        # #428: Stammdaten-Hinweis, unabhängig von Monatszahlen (auch ohne einen einzigen Kanal-Monat).
        stamm = await self._messpunkt_pv_gesamt_neben_bkw(anlage, heute)
        # Abgeschlossen = vor dem laufenden Monat; der laufende nur für (b) (N6, ``_messpunkt_laufend``).
        bis, jetzt_m = (heute.year - 1, 12) if heute.month == 1 else (heute.year, heute.month - 1), (heute.year, heute.month)
        alle = {m: k for m, k in (await bilanz_leser.kanal_kompositionen(self.db, anlage.id, bis=jetzt_m)).items()
                if k.pv is not None}
        kanal = {m: k for m, k in alle.items() if m <= bis}
        laufend = await self._messpunkt_laufend(anlage, heute, jetzt_m in alle)
        if not kanal and laufend is None:
            return stamm

        ueber, bkw_aussen, mehr, dc_gepflegt, dc_angenommen = [], [], [], [], []
        for m, k in kanal.items():
            pv = k.pv
            if pv.anlagenzaehler_kwh is None or pv.verteilter_rest_kwh > 0:
                continue          # F1 (i)/(ii) gelten nicht — keine Aussage über den Messpunkt
            strings, verluste, az = pv.geraete_kwh, pv.wandlungsverluste_kwh or 0.0, pv.anlagenzaehler_kwh
            quote = wandlungsverluste_prozent(verluste, strings)
            if quote is not None and verluste > 0 and quote > WANDLUNGSVERLUSTE_SCHWELLE_PROZENT:
                ueber.append(f"{_monat(m)} ({fmt_zahl(quote, 1)} %)")
            if pv.bkw_kwh > 0 and verluste > 0 and verluste >= pv.bkw_kwh * WANDLUNGSVERLUSTE_BKW_ANTEIL_PROZENT / 100:
                bkw_aussen.append(f"{_monat(m)} ({fmt_zahl(verluste, 1)} kWh Verluste, "
                                  f"{fmt_zahl(pv.bkw_kwh, 1)} kWh Balkonkraftwerk)")
            if pv.dc_grund is None and strings > 0 and az - strings > strings * MEHR_ALS_STRINGS_PROZENT / 100:
                mehr.append(f"{_monat(m)} (+{fmt_zahl((az - strings) / strings * 100, 1)} %)")
            if verluste > 0 and pv.verluste_grund == VERLUSTE_GRUND_DC_SPEICHER:
                dc_gepflegt.append(_monat(m))
            if verluste > 0 and pv.verluste_grund == VERLUSTE_GRUND_DC_SPEICHER_ANGENOMMEN:
                dc_angenommen.append(_monat(m))

        out: list[CheckErgebnis] = list(stamm)
        if ueber:
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.MESSPUNKT.value,
                schwere=CheckSeverity.WARNING, code="messpunkt_anlagenzaehler_vs_strings",
                meldung=(f"Anlagenzähler und String-Zähler messen verschiedene Dinge — Ersparnis rechnet ohne Abzug "
                         f"({len(ueber)} Monat(e))"),
                details=(
                    f"In diesen Monaten liegt die Summe der String-Zähler um mehr als "
                    f"{fmt_zahl(WANDLUNGSVERLUSTE_SCHWELLE_PROZENT, 0)} % über dem Anlagenzähler (Feld „PV gesamt“): "
                    f"{_liste(ueber)}. Wechselrichterverluste dieser Höhe sind nicht plausibel — meist misst der "
                    "Anlagenzähler nicht dieselbe Anlage wie die Strings (ein String fehlt in ihm, oder er misst nach "
                    "dem Speicher). eedc zeigt die Differenz als Wandlungsverluste, zieht sie aber nicht von Ersparnis, "
                    "USt und CO₂ ab. Prüfe unter Datenquellen, welcher Sensor im Feld „PV gesamt (kWh)“ steht."
                ),
                ziel=ziel_datenquelle(feld="pv_gesamt_kwh"),
            ))
        if bkw_aussen:
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.MESSPUNKT.value,
                schwere=CheckSeverity.WARNING, code="messpunkt_bkw_nicht_im_anlagenzaehler",
                meldung=f"Der Anlagenzähler misst das Balkonkraftwerk offenbar nicht ({len(bkw_aussen)} Monat(e))",
                details=(
                    "In diesen Monaten ist die Differenz zwischen den Zählern der PV-Quellen und dem Anlagenzähler fast "
                    f"so groß wie die Erzeugung des Balkonkraftwerks (mindestens "
                    f"{fmt_zahl(WANDLUNGSVERLUSTE_BKW_ANTEIL_PROZENT, 0)} %): {_liste(bkw_aussen)}. Das Balkonkraftwerk "
                    "speist dann offenbar an einer Stelle ein, die der Anlagenzähler nicht sieht. eedc zieht deshalb "
                    "nichts als Wandlungsverluste ab — sonst wäre die Ersparnis des Balkonkraftwerks weg. Misst dein "
                    "Anlagenzähler das Balkonkraftwerk doch mit, prüfe den Zähler des Balkonkraftwerks."
                ),
                ziel=ziel_datenquelle(feld="pv_gesamt_kwh"),
            ))
        if laufend is not None:
            mehr.append(laufend[0])
        if mehr:
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.MESSPUNKT.value,
                schwere=CheckSeverity.INFO, code="messpunkt_zaehler_mehr_als_strings",
                meldung=f"Anlagenzähler zählt mehr als die Strings — Messpunkt prüfen ({len(mehr)} Monat(e))",
                details=(
                    "In diesen Monaten liegt der Anlagenzähler (Feld „PV gesamt“) über der Summe der String-Zähler: "
                    f"{_liste(mehr)}. Nach dem Wechselrichter kann nicht mehr ankommen, als die Strings davor liefern — "
                    "meist zählt der Anlagenzähler eine weitere Quelle mit (ein Balkonkraftwerk, ein zweiter "
                    "Wechselrichter) oder ein String-Zähler misst zu wenig. eedc rechnet mit der Summe der Strings; "
                    "Wandlungsverluste gibt es in diesen Monaten keine." + (" " + laufend[1] if laufend is not None else "")
                ),
                ziel=ziel_datenquelle(feld="pv_gesamt_kwh"),
            ))
        if dc_gepflegt or dc_angenommen:
            text = (
                "Bei einem DC-gekoppelten Speicher misst der Anlagenzähler (nach dem Wechselrichter) die Ladung und "
                "Entladung der Batterie mit — die Differenz zu den String-Zählern ist dann nicht nur Wandlungsverlust. "
                "eedc zeigt sie an, bewertet sie aber nicht: Ersparnis, USt und CO₂ rechnen ohne Abzug. "
                f"Betroffene Monate: {_liste(dc_gepflegt + dc_angenommen)}."
            )
            if dc_angenommen and not dc_gepflegt:
                text += (
                    " Die Kopplung ist an deinem Speicher nicht eingetragen — eedc nimmt DC an, weil er einem "
                    "Wechselrichter zugeordnet ist. Ist dein Speicher AC-gekoppelt, trage die Kopplung am Speicher "
                    "ein, dann rechnet eedc die Ersparnis ohne Wandlungsverluste."
                )
            out.append(CheckErgebnis(
                kategorie=CheckKategorie.MESSPUNKT.value,
                schwere=CheckSeverity.INFO, code="messpunkt_dc_speicher",
                meldung=("Bei DC-gekoppeltem Speicher misst der AC-Zähler die Batterie mit — Verluste werden "
                         "angezeigt, nicht bewertet"),
                details=text,
                ziel=ziel_komponente(),
            ))
        out.extend(await self._messpunkt_volleinspeisung(anlage, kanal))
        return out

    async def _messpunkt_laufend(self, anlage: Anlage, heute, kanal_zustand: bool) -> Optional[tuple[str, str]]:
        """N6 (Punkt 3): Regel (b) im laufenden Monat — im Zustand «Kanal» aus der Komposition, sonst aus der Statistik der
        Zähler in Home Assistant (``_messpunkt_ha_monat``). Returns ``(Eintrag der Monatsliste, Satz mit Zahlen und Lösungsweg)``
        oder ``None``. **Nachtrag N7 (Q6, Nachmessung 8 S6):** nur die abgeschlossenen Tage (bis gestern, ``_bis_gestern``) —
        am Ersten des Monats nichts. Gemessen vorher: 01.07. 11:30 Anlagenzähler 4,0 gegen Geräte 3,5 ⇒ «+14,3 %»; am 02.07.
        00:30 war der Befund weg (eine Zeitverschiebung der Zähler innerhalb des Tags, kein Vorlauf)."""
        if heute.day == 1:
            return None
        m = (heute.year, heute.month)
        sensoren = await self._pv_zaehler(anlage, m)
        komp = await self._komposition_bis_gestern(anlage, m, heute) if kanal_zustand else None
        if kanal_zustand and komp is None:
            return None
        if komp is not None:
            pv = komp.pv
            if pv.anlagenzaehler_kwh is None or pv.verteilter_rest_kwh > 0 or pv.dc_grund is not None:
                return None
            az, werte = pv.anlagenzaehler_kwh, {int(k): float(v) for k, v in pv.werte.items()}
        else:
            r = await self._messpunkt_ha_monat(anlage, m, sensoren, heute)
            if r is None:
                return None
            az, werte = r
        strings = sum(werte.values())
        if strings <= 0 or az - strings <= strings * MEHR_ALS_STRINGS_PROZENT / 100:
            return None
        namen = {i.id: (i.bezeichnung or f"#{i.id}") for i in (getattr(anlage, "investitionen", None) or [])}
        je = ", ".join(f"{namen.get(i, f'#{i}')} {fmt_zahl(v, 1)} kWh" for i, v in sorted(werte.items(), key=lambda x: -x[1]))
        satz = (f"Im laufenden Monat {_monat(m)} zählt der Anlagenzähler bis gestern {fmt_zahl(az, 1)} kWh, die Zähler deiner "
                f"PV-Geräte zusammen {fmt_zahl(strings, 1)} kWh ({je}); die Monatsansicht im Cockpit zeigt die Summe der Tage, "
                "also die der Geräte.")
        for i in sorted(i for i, v in werte.items() if abs(v) < 0.005):
            seit = await _null_seit((sensoren or {}).get(i), heute)
            satz += (f" {namen.get(i, f'#{i}')} zählt {seit + ' ' if seit else ''}nichts (0 kWh): prüfe den Sensor dieses Strings "
                     "in Home Assistant; liefert er dauerhaft nichts, entferne in den Datenquellen die Zuordnung des Strings — "
                     "dann füllt der Anlagenzähler seinen Anteil.")
        return f"{_monat(m)} (+{fmt_zahl((az - strings) / strings * 100, 1)} %, bis gestern)", satz

    async def _komposition_bis_gestern(self, anlage: Anlage, m: tuple[int, int], heute):
        """N7 (Q6): die Komposition der Bilanz über die abgeschlossenen Tage des laufenden Monats ``[Monatserster 00:00, heute
        00:00)`` mit den Zählern von gestern (``bilanz_leser.zeitraum_bilanz``; die Uhr hinter das Fenster gestellt — es zählt,
        ob die Stunden des Fensters geschrieben sind) — ``None``, wenn die Bilanz dort nicht aus den Kanälen kommt."""
        from datetime import date, timedelta

        from backend.services.kanal import bilanz_leser

        von, bis = _mitternacht(date(*m, 1)), _mitternacht(heute)
        komp = await bilanz_leser.zeitraum_bilanz(self.db, anlage.id, heute - timedelta(days=1), von, bis,
                                                  jetzt=bis + 86400)
        return komp if komp is not None and komp.pv is not None else None

    async def _pv_zaehler(self, anlage: Anlage, m: tuple[int, int]) -> Optional[dict]:
        """Die Sensoren in Home Assistant für Regel (b) im laufenden Monat: ``{"az": Anlagenzähler, <inv_id>: Sensor}`` für jede im
        Monat aktive PV-Quelle (Module, Balkonkraftwerke; ein abgetretenes Balkonkraftwerk zählt über seine Module). ``None``,
        wenn der Anlagenzähler oder eine PV-Quelle keinen Sensor in Home Assistant hat (dann verteilt eedc einen Rest — F1 (ii)
        gilt nicht) oder ein DC-Speicher aktiv ist."""
        from backend.core.berechnungen.erzeuger_traeger import abgetretene_bkw_ids
        from backend.services.kanal.bilanz_leser import _dc_grund
        from backend.services.zuordnung_wechsel.quelle import ART_HA, lade_wirksame_quellen

        invs = list(getattr(anlage, "investitionen", None) or [])

        def aktiv(i) -> bool:
            return bool(i.aktiv) and i.ist_aktiv_im_monat(*m)
        if _dc_grund(invs, aktiv) is not None:
            return None
        pv = [i for i in invs if i.typ in ("pv-module", "balkonkraftwerk") and aktiv(i)]
        abgetreten = abgetretene_bkw_ids(pv)
        wq = await lade_wirksame_quellen(self.db, anlage)

        def eid(key: str) -> Optional[str]:
            q = wq.get(key) or {}
            return q.get("entity_id") if q.get("art") == ART_HA else None
        out: dict = {"az": eid("basis:pv_gesamt")}
        for i in pv:
            if not (i.typ == "balkonkraftwerk" and i.id in abgetreten):
                out[i.id] = eid(f"inv:{i.id}:pv_erzeugung_kwh")
        return out if len(out) > 1 and all(out.values()) else None

    async def _messpunkt_ha_monat(self, anlage: Anlage, m: tuple[int, int], sensoren: Optional[dict], heute):
        """Zustand «Bestand»: der Monat bis gestern (``[Monatserster 00:00, heute 00:00)``, N7 Q6) aus der Statistik der Zähler
        in Home Assistant — dieselbe Zeilenregel wie «Aus HA laden», ein Sensorwechsel im Fenster je Abschnitt
        (``zuordnung_wechsel/monat.abschnitte_des_fensters``). Returns ``(Anlagenzähler, {inv_id: kWh})`` oder ``None``."""
        from datetime import date

        from backend.core.berechnungen.zaehler_naht import monat_aus_abschnitten
        from backend.services.ha_statistics_service import get_ha_statistics_service
        from backend.services.zuordnung_wechsel.monat import abschnitte_des_fensters, live_zeilen

        svc = get_ha_statistics_service()
        if sensoren is None or not svc.is_available:
            return None
        von, bis = _mitternacht(date(*m, 1)), _mitternacht(heute)
        zeilen = await live_zeilen(self.db, anlage.id)
        je = {}
        try:
            for sid in sorted(set(sensoren.values())):
                teile = abschnitte_des_fensters(zeilen.get(sid) or [], von, bis) or [(sid, von, bis, False)]
                da = [w for w in await asyncio.to_thread(svc.get_fensterwerte, teile) if w is not None]
                if da:
                    _s, _e, differenz, _v, intervalle = monat_aus_abschnitten(
                        [(w.start_wert, w.differenz, w.verworfen_kwh, w.intervalle) for w in da])
                    je[sid] = (differenz, intervalle)
        except Exception:  # noqa: BLE001 — ohne Antwort keine Aussage
            return None
        werte = {}
        for k, sid in sensoren.items():
            s = je.get(sid)
            if s is None or s[0] is None or (s[0] == 0 and (s[1] or 0) < 1):
                return None
            werte[k] = float(s[0])
        return werte.pop("az"), werte

    async def _messpunkt_pv_gesamt_neben_bkw(self, anlage: Anlage, heute) -> list[CheckErgebnis]:
        """(e) GitHub #428 (chuck2941, 16.10.2026): Anlagenzähler „PV gesamt“, mindestens ein aktives PV-Modul OHNE eigenen
        Zähler und mindestens ein Balkonkraftwerk MIT eigenem Zähler ⇒ INFO. eedc liest den Anlagenzähler als Zähler der
        ganzen Erzeugung einschließlich Balkonkraftwerk und verteilt seinen Rest auf die Module ohne Zähler — sitzt er am
        Wechselrichter, fehlt das Balkonkraftwerk in „PV gesamt“ (Melder: Tag 11,7 statt 14,5 kWh). Die Regeln (a)–(c')
        schweigen dort absichtlich (``verteilter_rest_kwh > 0``), und aus den Zahlen ist der Messpunkt nicht zu erkennen;
        die Stammdaten und die Zuordnung genügen für den Hinweis. Ein Modul, das einem Balkonkraftwerk gehört (N-266),
        zählt nicht als Modul ohne Zähler — der Zähler des Balkonkraftwerks misst es mit."""
        from backend.core.berechnungen.erzeuger_traeger import abgetretene_bkw_ids
        from backend.services.snapshot.keys import extract_quellen_energy, feld_hat_zaehler
        from backend.services.snapshot.reader import mqtt_zaehler_keys

        aktiv = [i for i in (getattr(anlage, "investitionen", None) or []) if i.aktiv and i.ist_aktiv_an(heute)]
        if not {"balkonkraftwerk", "pv-module"} <= {i.typ for i in aktiv}:
            return []             # ohne beide Typen keine Lage — und keine Abfrage
        mapping = anlage.sensor_mapping if isinstance(anlage.sensor_mapping, dict) else {}
        quellen = extract_quellen_energy(anlage)
        mqtt_keys = await mqtt_zaehler_keys(self.db, anlage.id)
        if not feld_hat_zaehler((mapping.get("basis") or {}).get("pv_gesamt"), "basis:pv_gesamt", quellen, mqtt_keys):
            return []
        inv_map = mapping.get("investitionen") or {}

        def hat_zaehler(inv) -> bool:
            felder = (inv_map.get(str(inv.id)) or {}).get("felder") or {}
            return feld_hat_zaehler(felder.get("pv_erzeugung_kwh"), f"inv:{inv.id}:pv_erzeugung_kwh", quellen, mqtt_keys)

        # P11 (N-266): ein Modul-Kind eines Balkonkraftwerks ist kein Modul ohne Zähler — der Zähler des BKW misst es.
        abgetreten = abgetretene_bkw_ids(aktiv)
        bkw_mit = [i for i in aktiv if i.typ == "balkonkraftwerk" and hat_zaehler(i)]
        module_ohne = [i for i in aktiv if i.typ == "pv-module" and i.parent_investition_id not in abgetreten
                       and not hat_zaehler(i)]
        if not bkw_mit or not module_ohne:
            return []
        return [CheckErgebnis(
            kategorie=CheckKategorie.MESSPUNKT.value,
            schwere=CheckSeverity.INFO, code="messpunkt_pv_gesamt_inkl_bkw",
            meldung="„PV gesamt“ gilt als Zähler der ganzen Erzeugung einschließlich Balkonkraftwerk",
            details=(
                "Der Anlagenzähler „PV gesamt“ gilt als Zähler der ganzen Erzeugung einschließlich Balkonkraftwerk "
                f"({', '.join(sorted(i.bezeichnung or f'#{i.id}' for i in bkw_mit))}); den Rest nach dem Zähler des "
                "Balkonkraftwerks verteilt eedc auf die PV-Module ohne eigenen Zähler "
                f"({', '.join(sorted(i.bezeichnung or f'#{i.id}' for i in module_ohne))}). Misst er nur den "
                "Wechselrichter, ordne ihn in den Datenquellen dem PV-Modul als Erzeugungszähler zu; sonst "
                "fehlt die Erzeugung der Balkonkraftwerke in PV gesamt."
            ),
        )]

    async def _messpunkt_volleinspeisung(self, anlage: Anlage, kanal: dict) -> list[CheckErgebnis]:
        """(d): ohne Anlagenzähler drei abgeschlossene Kanal-Monate in Folge fast ohne Eigenverbrauch."""
        from backend.services.kanal.bilanz_leser import hat_anlagenzaehler_kanal

        if await hat_anlagenzaehler_kanal(self.db, anlage.id):
            return []
        letzte = list(kanal.items())[-VOLLEINSPEISUNG_MONATE:]
        if len(letzte) < VOLLEINSPEISUNG_MONATE:
            return []
        for _m, k in letzte:
            pv = k.pv
            einsp = k.bilanz.einspeisung_kwh if k.bilanz.einspeisung_erfasst else None
            if pv.anlagenzaehler_kwh is not None or pv.fehlt or einsp is None or pv.geraete_kwh <= 0:
                return []
            if pv.geraete_kwh - einsp > pv.geraete_kwh * VOLLEINSPEISUNG_REST_PROZENT / 100:
                return []
        monate = ", ".join(_monat(m) for m, _k in letzte)
        return [CheckErgebnis(
            kategorie=CheckKategorie.MESSPUNKT.value,
            schwere=CheckSeverity.INFO, code="messpunkt_volleinspeisung_ac_zaehler_fehlt",
            meldung="Sieht nach Volleinspeisung aus — der AC-Ertragszähler deines Wechselrichters fehlt",
            details=(
                f"In den letzten {VOLLEINSPEISUNG_MONATE} abgeschlossenen Monaten ({monate}) ging fast die ganze "
                "Erzeugung der String-Zähler ins Netz. Was dazwischen fehlt, sind bei einer Volleinspeisung vor allem "
                "die Verluste im Wechselrichter — die kennt eedc nur mit einem Zähler nach dem Wechselrichter. Ordne "
                "den AC-Ertragszähler deines Wechselrichters (Gesamtertrag nach dem Wechselrichter) als „PV gesamt "
                "(kWh)“ zu, dann kennt eedc die Wandlungsverluste und rechnet keine Ersparnis aus ihnen."
            ),
            ziel=ziel_datenquelle(feld="pv_gesamt_kwh"),
        )]


async def _null_seit(eid: Optional[str], heute) -> Optional[str]:
    """Seit wann der Zähler ``eid`` in Home Assistant steht: die Stunde nach dem letzten Zuwachs der Summe (Halbierung über die
    Stundenzeilen, ``get_stundenzeile_bis``) als «seit dem TT.MM.JJJJ HH:MM Uhr», «seit Beginn seiner Statistik», ohne Home
    Assistant ``None``."""
    from backend.services.ha_statistics_service import get_ha_statistics_service
    from backend.services.ha_statistik_rand import erste_zeile

    svc = get_ha_statistics_service()
    if not eid or not svc.is_available:
        return None
    bis = datetime.combine(heute, datetime.max.time()).timestamp()

    def suche() -> Optional[str]:
        ende, anfang = svc.get_stundenzeile_bis(eid, bis), erste_zeile(svc, eid, bis)
        if not ende or ende.get("sum") is None or not anfang:
            return None
        s = float(ende["sum"])

        def flach(ts: float) -> bool:
            z = svc.get_stundenzeile_bis(eid, ts)
            return z is not None and z.get("sum") is not None and abs(float(z["sum"]) - s) < 1e-6
        lo, hi = float(anfang["start_ts"]), float(ende["start_ts"])
        if flach(lo):
            return "seit Beginn seiner Statistik in Home Assistant"
        while hi - lo > 3600:
            mitte = lo + ((hi - lo) // 7200) * 3600
            lo, hi = (lo, mitte) if flach(mitte) else (mitte, hi)
        return f"seit dem {datetime.fromtimestamp(hi + 3600):%d.%m.%Y %H:%M} Uhr"
    try:
        return await asyncio.to_thread(suche)
    except Exception:  # noqa: BLE001 — ohne Antwort keine Zeitangabe
        return None


__all__ = [
    "BEISPIELE", "MEHR_ALS_STRINGS_PROZENT", "MesspunktChecks", "VOLLEINSPEISUNG_MONATE",
    "VOLLEINSPEISUNG_REST_PROZENT",
]
