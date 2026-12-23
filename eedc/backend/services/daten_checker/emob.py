"""
Daten-Checker — E-Mob-Pool-Pflege & Sensor-Doppelmapping (`EmobChecks`).

Reiner Move aus dem früheren Modul `daten_checker.py` (Tier-4 Achse C).
"""

import math
from datetime import date, timedelta
from typing import Optional

from sqlalchemy import select

from backend.models.anlage import Anlage

from .gruppen import je_geraet_begrenzt
from .kategorien import (
    Aktion, CheckErgebnis, CheckKategorie, CheckSeverity,
)
from .ziele import (
    ziel_datenquelle, ziel_komponente,
    ziel_monat,
)
from backend.core import zustands_kanon
from backend.core.field_definitions import get_emob_pv_netz_kwh, ist_text_feld
from backend.core.investition_parameter import kennung_in_steuerung
from backend.core.zahlenformat import fmt_zahl

#: Ziel des Handgriffs «Kennung am E-Auto eintragen» (P-433-2b K2a): das Formular des E-Autos (`ziele.ziel_komponente`).


def _meldungen_wallbox_ladung_ungleich(
    ungleich: list[tuple[int, str, int, int, float, float, float]], kat: str,
) -> list[CheckErgebnis]:
    """Befund ``emob_wallbox_ladung_ungleich_pv_netz`` (Regel an ``EmobChecks._check_emob_pv_ueber_gesamt``).

    Datums-Listen absteigend (Regel 0a), höchstens 10 Monate je Gerät, die übrigen als ``weitere`` an seiner Gruppenzeile.
    """
    ungleich = sorted(ungleich, key=lambda t: (-t[2], -t[3], t[1]))
    auswahl, weitere = je_geraet_begrenzt(ungleich, 10)
    return [
        CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value, code="emob_wallbox_ladung_ungleich_pv_netz",
            meldung=(
                f"{name}: Ladung passt nicht zu PV + Netz ({monat:02d}/{jahr}: Ladung {fmt_zahl(gesamt_f, 1)} kWh, "
                f"PV {fmt_zahl(pv_f, 1)} kWh, Netz {fmt_zahl(netz_f, 1)} kWh)"
            ),
            details=(
                "Für diesen Monat sind Ladung, PV-Ladung und Netz-Ladung gespeichert, aber PV + Netz ergibt nicht "
                "die Ladung. eedc zeigt als Ladung des Monats PV + Netz (etwa in der Spalte «Wallbox Ladung» der "
                "Monatsdaten), nicht die gespeicherte Ladung. Prüfe «Ladung gesamt» und «Ladung PV» und speichere den "
                "Monat — eedc setzt die Netz-Ladung dann auf Ladung gesamt minus Ladung PV."
            ),
            ziel=ziel_monat(jahr, monat, geraet=inv_id, feld="ladung_kwh"),
            investition_id=inv_id, werte={"weitere": weitere[inv_id]} if weitere[inv_id] else None,
        )
        for inv_id, name, jahr, monat, gesamt_f, pv_f, netz_f in auswahl
    ]


def _erstes_gemessenes_auto(e, doppel) -> int | None:
    """E4 (Sprung aufs Feld): das erste Auto (kleinste Id) mit Zahl je Auto an „Heim: …" im Monat — Gerät des Sprungs."""
    from backend.services.eauto_wirtschaftlichkeit import ART_GEMESSEN

    autos = [i for i, a in e.je_auto.items() if a.art == ART_GEMESSEN and i not in doppel]
    autos += [i for i in e.dienstwagen_gemessen if i not in doppel]
    return min(autos) if autos else None


class EmobChecks:
    """Diagnose für parallel gepflegte Wallbox-/E-Auto-Investitionen."""

    async def _check_emob_zustand_wert(self, anlage: Anlage) -> list[CheckErgebnis]:
        """P-433-2b K1 (E12-Muster): ein zugeordneter E-Mob-Zustand liefert einen Wert, den eedc nicht kennt.

        Gelesen wird der **aktuelle** Wert — derselbe Weg wie der Live-Leser (`betriebsmodus_live._emob_quellen`): ein
        Feld mit HA-Entität über ``ha_state_service`` (ohne Zahlencodes), sonst der MQTT-Inbound-Cache (mit Codes).
        Keine Meldung ohne Wert, bei ``unknown``/``unavailable`` und für bekannte Werte ohne Aussage. Benannte Grenze
        wie beim Betriebsmodus: ein Wert, der nur zeitweise fremd ist, fällt nur auf, wenn er beim Prüfen ansteht.

        P-433-2b K2a: ein **Textfeld** (`ist_text_feld`, Fahrzeug am Ladepunkt) hat keinen Kanon und damit keinen
        «fremden Wert» — es ist hier ausgenommen; einen Namen ohne passende Kennung meldet
        `_check_emob_kennung_unbekannt`.
        """
        from backend.models.investition import Investition
        from backend.services.betriebsmodus_live import _EMOB_ZUSTAENDE, _emob_quellen

        heute = date.today()
        invs = (await self.db.execute(
            select(Investition).where(
                Investition.anlage_id == anlage.id, Investition.typ.in_(sorted(_EMOB_ZUSTAENDE)),
            )
        )).scalars().all()
        aktiv = [inv for inv in invs if _EMOB_ZUSTAENDE.get(inv.typ) and inv.ist_aktiv_an(heute)]
        if not aktiv:
            return []
        ha, mqtt = _emob_quellen(anlage, {inv.id: inv.typ for inv in aktiv})
        funde: list[tuple[int, str, str, str]] = []   # (inv_id, feld, roh, herkunft)
        funde += await self._emob_zustand_ha_fremd(ha)
        funde += self._emob_zustand_mqtt_fremd(anlage, mqtt)
        name = {inv.id: inv.bezeichnung for inv in aktiv}
        return [_meldung_emob_zustand(name[i], i, feld, roh, herkunft) for i, feld, roh, herkunft in funde]

    @staticmethod
    async def _emob_zustand_ha_fremd(ha: dict) -> list[tuple[int, str, str, str]]:
        """Fremde Werte der HA-Entitäten — ohne erreichbares HA keine Meldung."""
        if not ha:
            return []
        from backend.services.ha_state_service import get_ha_state_service

        svc = get_ha_state_service()
        if not svc.is_available:
            return []
        try:
            zustaende = await svc.get_zustand_states_batch(list(ha))
        except Exception:  # noqa: BLE001 — HA nicht lesbar: keine Meldung statt einer, die niemand auflösen kann
            return []
        out = []
        for entity, ziele in ha.items():
            roh = (zustaende.get(entity) or (None,))[0]
            for inv_id, feld in ziele:
                if ist_text_feld(feld):
                    continue
                if not zustands_kanon.ist_kein_zustand(roh) and not zustands_kanon.ist_bekannter_wert(feld, roh):
                    out.append((inv_id, feld, str(roh), f"Der Sensor {entity}"))
        return out

    @staticmethod
    def _emob_zustand_mqtt_fremd(anlage: Anlage, mqtt: list) -> list[tuple[int, str, str, str]]:
        """Fremde Werte aus dem MQTT-Inbound-Cache (Kanon-Wort oder Zahlencode gelten)."""
        if not mqtt:
            return []
        from backend.services.mqtt_inbound_service import get_mqtt_inbound_service

        svc = get_mqtt_inbound_service()
        if svc is None:
            return []
        werte = svc.cache.get_all_live_inv(anlage.id)
        out = []
        for inv_id, feld in mqtt:
            if ist_text_feld(feld):
                continue
            roh = (werte.get(str(inv_id)) or {}).get(feld)
            if not zustands_kanon.ist_kein_zustand(roh) and not zustands_kanon.ist_bekannter_wert(feld, roh, codes=True):
                out.append((inv_id, feld, str(roh), "Das MQTT-Topic"))
        return out

    async def _check_emob_kennung_unbekannt(self, anlage: Anlage) -> list[CheckErgebnis]:
        """P-433-2b K2a (Bauplan K2 K2-10, P8): die Steuerung meldet am Ladepunkt einen Fahrzeugnamen, den kein E-Auto
        der Anlage als «Kennung in der Steuerung» trägt.

        Die Wallbox-Karte sagt dann nur «Fahrzeug der Steuerung unbekannt» (D2: der Rohtext steht nicht auf der Karte) —
        der Rohtext und der Handgriff stehen hier. Gelesen wird der **aktuelle** Wert über denselben Weg wie der
        Live-Leser (`betriebsmodus_live._erhebe_emob`, ohne Takt): HA-Entität, sonst MQTT-Inbound-Cache. Keine Meldung
        ohne Antwort und für einen leeren Text (das ist der Gast, kein Pflegefehler). Vergleich getrimmt und ohne
        Groß/Klein (`zustands_kanon.text_schluessel`).
        """
        from backend.models.investition import Investition
        from backend.services.betriebsmodus_live import _erhebe_emob

        heute = date.today()
        invs = (await self.db.execute(
            select(Investition).where(
                Investition.anlage_id == anlage.id, Investition.typ.in_(("wallbox", "e-auto")),
            )
        )).scalars().all()
        aktiv = [inv for inv in invs if inv.ist_aktiv_an(heute)]
        wallboxen = {inv.id: inv for inv in aktiv if inv.typ == "wallbox"}
        if not wallboxen:
            return []
        kennungen = {k for inv in aktiv if inv.typ == "e-auto" and (k := kennung_in_steuerung(inv)) is not None}
        # E6.D D3: das Feld «Kennung in der Steuerung» steht am E-Auto, nicht an der Wallbox — der Sprung zeigt auf das
        # einzige aktive E-Auto; mit mehreren (oder keinem) kennt der Erzeuger das Auto nicht ⇒ Komponenten-Übersicht.
        eautos = [inv.id for inv in aktiv if inv.typ == "e-auto"]
        eauto_id = eautos[0] if len(eautos) == 1 else None
        werte = await _erhebe_emob(anlage, {inv_id: "wallbox" for inv_id in wallboxen})
        out: list[CheckErgebnis] = []
        for (inv_id, feld), text in sorted(werte.items()):
            if not ist_text_feld(feld, "wallbox") or text == "":
                continue
            if zustands_kanon.text_schluessel(text) not in kennungen:
                out.append(_meldung_emob_kennung_unbekannt(wallboxen[inv_id].bezeichnung, inv_id, text, eauto_id))
        return out

    # ⭐ N-555 Stufe 2 (Konzept Heimladung/Fahrverbrauch 7.2, Regel 7): die Pflegeprüfung
    # der E-Mobilität fragt nicht mehr „tragen Wallbox UND Auto Heimladung?" — nach
    # Regel 2 ist das der Normalfall (ein Auto mit Zahl je Auto trägt sie, die Wallbox
    # den Rest). Sie fragt zwei Dinge, beide aus dem Monats-Entscheid der EINEN Funktion
    # (`entscheide_emob_heimladung`), nicht aus einer eigenen Faltung.
    #
    #: Unterhalb dieser Menge je Monat ist ein Überschuss Zählerauflösung, kein Befund.
    EMOB_POOL_MIN_KWH_PRO_MONAT = 10.0
    #: … und unterhalb dieses Anteils an der Wallbox auch (zwei Messpunkte desselben
    #: Flusses, Sitzung über den Monatswechsel bis Stufe 3). Toleranz = max(beide).
    EMOB_POOL_UEBERSCHUSS_ANTEIL = 0.10
    EMOB_POOL_FENSTER_MONATE = 12        # Beobachtungsfenster

    @staticmethod
    def _emob_doppel_entity_eautos(anlage: Anlage) -> set[int]:
        """E-Autos, deren Sensor-Entity auch an einer Wallbox hängt (s. Doppelmapping)."""
        mapping = (anlage.sensor_mapping or {}).get("investitionen", {}) or {}
        typ_by_id = {str(i.id): i.typ for i in anlage.investitionen}
        entity_use: dict[str, set[str]] = {}
        for inv_id, inv_data in mapping.items():
            if not isinstance(inv_data, dict):
                continue
            entities: set[str] = set()
            live = inv_data.get("live")
            if isinstance(live, dict):
                entities.update(str(v) for v in live.values() if v)
            felder = inv_data.get("felder")
            if isinstance(felder, dict):
                for cfg in felder.values():
                    if (isinstance(cfg, dict) and cfg.get("strategie") == "sensor"
                            and cfg.get("sensor_id")):
                        entities.add(str(cfg["sensor_id"]))
            for eid in entities:
                entity_use.setdefault(eid, set()).add(str(inv_id))
        doppel: set[int] = set()
        for inv_ids in entity_use.values():
            if any(typ_by_id.get(i) == "wallbox" for i in inv_ids):
                doppel.update(int(i) for i in inv_ids if typ_by_id.get(i) == "e-auto")
        return doppel

    def _fenster_monate(self, heute: date) -> list[tuple[int, int]]:
        return [
            (heute.year + ((heute.month - 1 - o) // 12), ((heute.month - 1 - o) % 12) + 1)
            for o in range(self.EMOB_POOL_FENSTER_MONATE)
        ]

    async def _emob_bloecke_fuer_pflege(
        self, anlage: Anlage, heute: "date | None" = None,
    ) -> dict:
        """N-555 Stufe 3: die geltenden Ladeblöcke des Beobachtungsfensters (W-C geprüft).

        Regel 7 vergleicht damit dieselbe Größe wie die Rechnung — Σ der monatsverteilten
        Sprünge je Auto gegen den Wallbox-Monatswert (Konzept 7.2 Regel 9 Punkt 3, W3).
        """
        from backend.core.investition_parameter import ist_dienstlich
        from backend.services.energie_profil.monats_aus_tagen import emob_je_auto_monate

        invs = list(anlage.investitionen)
        if not any(i.typ == "wallbox" and not ist_dienstlich(i) for i in invs):
            return {}
        return await emob_je_auto_monate(
            self.db, anlage.id, invs, self._fenster_monate(heute or date.today()),
            heute=heute,
        )

    def _check_emob_pool_pflege(
        self, anlage: Anlage, heute: "date | None" = None, bloecke: "dict | None" = None,
    ) -> list[CheckErgebnis]:
        """Regel 7: „Autos zusammen mehr als die Wallbox" und „Heimladung am Dienstwagen fehlt".

        (a) **Warnung** — die Zahlen je Auto (privat und Dienstwagen)
            übersteigen die Summe der privaten Wallboxen um mehr als
            max(``EMOB_POOL_MIN_KWH_PRO_MONAT``, ``EMOB_POOL_UEBERSCHUSS_ANTEIL`` × Wallbox)
            — nur wenn die Wallbox einen Wert trägt (auch 0). Gerichtet: die frühere
            Ähnlichkeitsregel (min/max ≥ 0,3) schwieg genau im groben Fall. eedc rechnet
            mit den erfassten Werten weiter (E2).
        (b) **Hinweis** (E7) — die private Wallbox hat geladen, ein Dienstwagen ist
            gefahren, es gibt keine dienstliche Wallbox in Betrieb, und der Dienstwagen
            hat keine eigene Messung. Eine 0 am Dienstwagen ist eine Messung und schaltet
            ab; ein „Akzeptiert" gibt es bewusst nicht.

        Nicht mehr gemeldet: „Ladewerte am E-Auto neben der Wallbox" (Regel 2: der
        Normalfall). Ein alter Gesamtwert mit „Herkunft unbekannt" ist keine Messung
        (Regel 8) und zählt in (a) nicht; ein Auto, dessen Sensor auch an der Wallbox
        hängt, meldet schon `_check_emob_sensor_doppelmapping` — es zählt hier nicht.

        ``heute`` (Probe) legt das Fenster fest; ohne ihn die Uhr des Prozesses.
        ``bloecke`` (N-555 Stufe 3): ``(jahr, monat) → {inv_id: BlockMonat}`` der geltenden
        Ladeblöcke (``_emob_bloecke_fuer_pflege``) — die Messung eines Autos mit Zähler ist
        dann Σ seiner monatsverteilten Sprünge (Regel 9 Punkt 3), dieselbe Größe wie in der
        Rechnung; so meldet ein Ladevorgang über den Monatswechsel nicht mehr.
        """
        from backend.core.field_definitions import ist_heim_gesamt
        from backend.core.investition_parameter import ist_dienstlich, ist_gast_eauto, ist_privates_eauto
        from backend.services.eauto_wirtschaftlichkeit import (
            ART_GEMESSEN,
            entscheide_emob_heimladung,
        )

        kat = CheckKategorie.EMOB_POOL_PFLEGE.value
        ergebnisse: list[CheckErgebnis] = []

        emob = [i for i in anlage.investitionen if i.typ in ("e-auto", "wallbox")]
        privat_wb = [i for i in emob if i.typ == "wallbox" and not ist_dienstlich(i)]
        if not privat_wb:
            return ergebnisse  # ohne private Wallbox gibt es keinen Rest und keinen Widerspruch
        doppel = self._emob_doppel_entity_eautos(anlage)

        heute = heute or date.today()
        ueberschuss_monate: list[tuple[int, int, float, float, int | None]] = []
        dienstwagen_monate: dict[int, list[tuple[int, int]]] = {}
        name = {i.id: i.bezeichnung for i in emob}
        for offset in range(self.EMOB_POOL_FENSTER_MONATE):
            jahr = heute.year + ((heute.month - 1 - offset) // 12)
            monat = ((heute.month - 1 - offset) % 12) + 1
            in_betrieb = [i for i in emob if i.ist_aktiv_im_monat(jahr, monat)]
            if not any(i in privat_wb for i in in_betrieb):
                continue
            zeilen: dict[int, dict] = {}
            heim_gesamt: set[int] = set()
            for inv in in_betrieb:
                for imd in inv.monatsdaten:
                    if imd.jahr == jahr and imd.monat == monat:
                        zeilen[inv.id] = imd.verbrauch_daten or {}
                        if inv.typ == "e-auto" and ist_heim_gesamt(
                            zeilen[inv.id], imd.source_provenance,
                        ):
                            heim_gesamt.add(inv.id)
            # E-15: ein Gastfahrzeug ist kein Auto des Haushalts — seine Zahl wird vom Rest abgezogen (E-19 Satz 2).
            eautos = [i for i in in_betrieb if ist_privates_eauto(i)]
            gaeste = [i for i in in_betrieb if ist_gast_eauto(i)]
            dienstwagen = [i for i in in_betrieb if i.typ == "e-auto" and ist_dienstlich(i)]
            dwb = [i for i in in_betrieb if i.typ == "wallbox" and ist_dienstlich(i)]
            e = entscheide_emob_heimladung(
                eauto_je_inv={i.id: zeilen[i.id] for i in eautos if i.id in zeilen},
                wallbox_zeilen=[zeilen[w.id] for w in privat_wb if w.id in zeilen],
                wallbox_in_betrieb=True,
                dienstwagen_je_inv={i.id: zeilen[i.id] for i in dienstwagen if i.id in zeilen},
                dienstliche_wallbox_je_inv={i.id: zeilen.get(i.id, {}) for i in dwb},
                dienstliche_wallbox_in_betrieb=bool(dwb),
                heim_gesamt=heim_gesamt,
                wallbox_ids={w.id for w in privat_wb},
                eauto_in_betrieb=[i.id for i in eautos],
                dienstwagen_in_betrieb=[i.id for i in dienstwagen],
                bloecke=(bloecke or {}).get((jahr, monat)),
                gast_je_inv={i.id: zeilen[i.id] for i in gaeste if i.id in zeilen} or None,
            )
            wallbox = e.wallbox_summe.ladung_kwh
            # (a) Autos zusammen mehr als die Wallbox
            if e.wallbox_hat_wert:
                messung = sum(
                    a.ladung_kwh for i, a in e.je_auto.items()
                    if a.art == ART_GEMESSEN and i not in doppel
                ) + sum(
                    e.dienstlich_je_inv[i].pv_kwh + e.dienstlich_je_inv[i].netz_kwh
                    for i in e.dienstwagen_gemessen if i not in doppel
                ) + sum(a.ladung_kwh for i, a in e.gast_je_auto.items() if i not in doppel)
                toleranz = max(
                    self.EMOB_POOL_MIN_KWH_PRO_MONAT,
                    self.EMOB_POOL_UEBERSCHUSS_ANTEIL * wallbox,
                )
                if messung - wallbox > toleranz:
                    ueberschuss_monate.append((jahr, monat, messung, wallbox, _erstes_gemessenes_auto(e, doppel)))
            # (b) Heimladung am Dienstwagen fehlt (E7)
            if wallbox > 0 and not e.dienstliche_wallbox_in_betrieb:
                for i in e.dienstwagen_ungemessen:
                    if float((zeilen.get(i) or {}).get("km_gefahren") or 0) > 0:
                        dienstwagen_monate.setdefault(i, []).append((jahr, monat))

        if ueberschuss_monate:
            beispiele = "; ".join(
                f"{m:02d}/{j}: Autos {fmt_zahl(a, 0)} kWh, Wallbox {fmt_zahl(w, 0)} kWh"
                for j, m, a, w, _ in ueberschuss_monate[:3]
            )
            ergebnisse.append(CheckErgebnis(
                kategorie=kat,
                schwere=CheckSeverity.WARNING.value, code="emob_autos_mehr_als_wallbox", ziel=ziel_monat(ueberschuss_monate[0][0], ueberschuss_monate[0][1], geraet=ueberschuss_monate[0][4], feld="ladung_kwh"),
                meldung="Die Autos haben zusammen mehr zu Hause geladen, als die Wallbox gemessen hat",
                details=(
                    f"In {len(ueberschuss_monate)} Monaten der letzten "
                    f"{self.EMOB_POOL_FENSTER_MONATE} übersteigen die Heimlade-Werte "
                    f"der Autos die Wallbox ({beispiele}). Mögliche Ursachen: Die Wallbox trägt "
                    "nicht alle Ladungen (zum Beispiel ein von Hand erfasster Monatswert, der nur "
                    "eines der Autos enthält), Streudaten am Auto, eine Quelle an „Heim: gesamt“, die "
                    "auch das Laden unterwegs zählt, oder ein Auto, das an der Steckdose statt an der "
                    "Wallbox geladen hat. eedc rechnet "
                    "mit den erfassten Werten weiter; der Rest der Wallbox ist in diesen "
                    "Monaten 0. Prüfe für diese Monate zuerst „Ladung gesamt“ der Wallbox — sie ist die "
                    "Summe aller Ladungen an ihr —, dann die Werte an „Heim: gesamt“ der Autos."
                ),
            ))
        for i, monate in sorted(dienstwagen_monate.items()):
            liste = ", ".join(f"{m:02d}/{j}" for j, m in monate[:3])
            ergebnisse.append(CheckErgebnis(
                kategorie=kat,
                schwere=CheckSeverity.INFO.value, code="emob_dienstwagen_heimladung_fehlt", ziel=ziel_monat(monate[-1][0], monate[-1][1], geraet=i, feld="ladung_kwh"),
                meldung=f"Heimladung am Dienstwagen „{name.get(i, i)}“ fehlt",
                details=(
                    f"Die private Wallbox hat geladen und der Dienstwagen ist gefahren "
                    f"({liste}), aber am Dienstwagen ist keine Heimladung erfasst. Lädt er zu "
                    "Hause, zählt seine Ladung sonst privat und dienstlich. Trage seine "
                    "Heimladung am Dienstwagen ein („Heim: gesamt“ oder „Heim: PV/Netz“). "
                    "Wer ihn nur beim Arbeitgeber lädt, trägt 0 ein — 0 ist ein Wert, dann "
                    "schweigt dieser Hinweis."
                ),
            ))
        return ergebnisse

    async def _check_eauto_km_oder_ladung_fehlt(self, anlage: Anlage, heute: "date | None" = None) -> list[CheckErgebnis]:
        """N-873 (Issue #453, R5): ein privates E-Auto hat in einem abgeschlossenen Monat Ladung (Heim oder Extern) oder
        Fahrverbrauch, aber keine km — oder km ohne jede Energiemenge. Ein solches Auto zählt in «Verbrauch»
        (kWh/100 km) der Anlage nicht mit (`core/berechnungen/emob.py::eauto_effizienz_anlage`); der Hinweis sagt es,
        er sperrt nichts. Je Auto eine Zeile, Ziel der jüngste Monat. Liest die Monats-Fakten des Laufs (dieselben wie
        die Rechnung; Dienstwagen stehen dort nicht). Der laufende Monat zählt nicht — dort fehlen km oft nur bis
        zum Monatsabschluss."""
        heute = heute or date.today()
        name = {i.id: i.bezeichnung for i in anlage.investitionen}
        ohne_km: dict[int, list[tuple[int, int]]] = {}
        ohne_energie: dict[int, list[tuple[int, int]]] = {}
        for f in await self._monats_fakten(anlage):
            if (f.jahr, f.monat) >= (heute.year, heute.month):
                continue
            e = f.emob
            mit_energie = {i for i, v in e.fahrverbrauch_je_fahrzeug.items() if v > 0}
            mit_energie |= {i for i, a in e.je_auto.items() if a.ladung_kwh > 0}
            mit_energie |= {i for i, v in e.extern_je_fahrzeug.items() if v > 0}
            mit_km = {i for i, v in e.km_je_fahrzeug.items() if v > 0}
            # E-19 Satz 3: ein Plug-in-Hybrid ohne erfasste km ist kein fehlender Wert — er zeigt Ladung ohne Ersparnis
            # und ohne Verbrauch (ein Gastfahrzeug steht ohnehin nicht in diesen Mengen).
            for i in mit_energie - mit_km - e.km_nicht_erfasst:
                ohne_km.setdefault(i, []).append((f.jahr, f.monat))
            for i in mit_km - mit_energie:
                ohne_energie.setdefault(i, []).append((f.jahr, f.monat))
        return [
            _meldung_eauto_km_oder_ladung(name.get(i, i), i, ohne_km.get(i, []), ohne_energie.get(i, []))
            for i in sorted(set(ohne_km) | set(ohne_energie))
        ]

    # N-201: Ab welcher Abweichung ist `ladung_pv_kwh > ladung_kwh` ein
    # Widerspruch und nicht Rundung? Beide Werte werden in kWh mit einer
    # Nachkommastelle gepflegt bzw. importiert; 0,1 kWh deckt die Rundung ab,
    # ohne einen echten Fall zu verschlucken (der gemessene Anlassfall liegt
    # 14,5 kWh auseinander).
    EMOB_PV_UEBERHANG_TOLERANZ_KWH = 0.1

    def _check_emob_pv_ueber_gesamt(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Eine Monatszeile, in der die PV-Ladung größer ist als die Ladung (N-201).

        **Was hier schiefsteht.** ``ladung_pv_kwh`` ist ein *Teil* von
        ``ladung_kwh`` — es kann nicht mehr Strom aus PV geladen worden sein,
        als insgesamt geladen wurde. An Anlage 1 stand für 06/2026 real
        ``100,5 kWh PV`` bei ``86,0 kWh Gesamt``.

        **Warum trotzdem nirgends eine falsche Zahl steht.** Die Rechenkette
        fängt den Widerspruch strukturell ab: ``summiere_emob_quelle``
        konstruiert ``ladung_kwh`` als ``pv + netz``, statt das Feld zu lesen,
        und ``get_emob_pv_netz_kwh`` klemmt den abgeleiteten Netz-Anteil mit
        ``max(0, total − pv)``. Damit gilt ``ladung_kwh ≥ pv`` immer (#262,
        gewächtert in ``test_n314_pv_ladeanteil_spanne.py``).

        ⭐ **Und genau das ist der Grund, warum es eine Meldung braucht.** Die
        Garantie repariert die *Rechnung*, nicht die *Zeile*: Der gepflegte Wert
        ``ladung_kwh = 86,0`` wird dabei stillschweigend verworfen und durch
        ``pv + netz`` ersetzt. Der Anwender sieht eine Gesamtladung, die er nie
        eingetragen hat, und erfährt nie, dass einer seiner beiden Werte falsch
        ist. ``monats_fakten.pv_ladeanteil_prozent`` hält das im Docstring als
        offene Lücke fest — diese Prüfung schließt sie.

        **WARNING, nicht ERROR** und ohne Reparatur-Knopf: eedc kann nicht
        wissen, welcher der beiden Werte der richtige ist — raten wäre hier
        dasselbe wie beim Reihenbruch eines Zählerstands. Der Weg steht daneben
        (``feedback_kein_grosser_heiler_knopf``).

        ⚠ **Nur wenn BEIDE Felder gepflegt sind.** Fehlt ``ladung_kwh``, ist die
        Zeile unvollständig, nicht widersprüchlich — das ist die Frage der
        Vollständigkeits-Prüfungen, kein zweiter Turm darüber.

        **Zweiter Befund derselben Zeile, ``emob_wallbox_ladung_ungleich_pv_netz``
        (20.12.2026).** Eine Wallbox-Zeile mit gespeicherter Netz-Zahl, in der PV +
        Netz nicht die Ladung ergibt (etwa aus einem Import mit eigener Netz-Spalte):
        die Heimladung der Monats-Fakten ist PV + Netz, nicht die gespeicherte
        Ladung. Gemeldet wird nur, was die Sicht wirklich anders zeigt — die
        Sicht-Zahl kommt aus demselben Leser (``get_emob_pv_netz_kwh``); misst die
        Zeile den «Netzbezug zum Wallbox-Tarif», gilt der Zähler und die Zeile
        schweigt. Kein Doppel: meldet der Monat schon PV > Ladung, bleibt es bei
        diesem Befund. Speichern des Monats zieht die Netz-Zahl als Rest nach
        (Nachtrag N8, ``services/emob_netz_rest.py``). E-Auto-Zeilen nicht (dort ist
        «Heim: Netz» ein Formularfeld, N8 zieht nicht nach). Beide Befunde in dieser
        einen Schleife, weil nur diese Funktion die Rohzeilen lesen darf
        (``P10_FALT_SCHREIBEN_IMPORT_CHECKER``).
        """
        kat = CheckKategorie.MONATSDATEN_PLAUSIBILITAET.value
        ergebnisse: list[CheckErgebnis] = []

        # Checker-Pfad: liest die Rohzeile bewusst selbst (ADR-002/P10 nimmt
        # Schreib-, Import- und Checker-Pfade aus). Der Sinn dieser Prüfung ist
        # ja gerade, den Zustand VOR der SoT-Auflösung zu sehen — über die
        # Fakten-Schicht gelesen wäre der Widerspruch bereits weggeklemmt.
        treffer: list[tuple[int, str, int, int, float, float]] = []
        ungleich: list[tuple[int, str, int, int, float, float, float]] = []
        for inv in anlage.investitionen:
            if inv.typ not in ("wallbox", "e-auto"):
                continue
            name = inv.bezeichnung or f"#{inv.id}"
            for imd in inv.monatsdaten:
                daten = imd.verbrauch_daten or {}
                gesamt = daten.get("ladung_kwh")
                pv = daten.get("ladung_pv_kwh")
                if gesamt is None or pv is None:
                    continue
                try:
                    gesamt_f, pv_f = float(gesamt), float(pv)
                except (TypeError, ValueError):
                    continue
                if pv_f > gesamt_f + self.EMOB_PV_UEBERHANG_TOLERANZ_KWH:
                    treffer.append(
                        (inv.id, name, imd.jahr, imd.monat, gesamt_f, pv_f)
                    )
                elif inv.typ == "wallbox" and (netz_f := self._wallbox_netz_ungleich(daten, gesamt_f)) is not None:
                    ungleich.append((inv.id, name, imd.jahr, imd.monat, gesamt_f, pv_f, netz_f))

        ergebnisse.extend(_meldungen_wallbox_ladung_ungleich(ungleich, kat))
        if not treffer:
            return ergebnisse

        # Datums-Listen absteigend (Regel 0a), Gerät als zweites Kriterium.
        treffer.sort(key=lambda t: (-t[2], -t[3], t[1]))
        # E5 V2 + E6.B N5: höchstens 10 Monate je Gerät, die übrigen als `weitere` an seiner Gruppenzeile.
        auswahl, weitere = je_geraet_begrenzt(treffer, 10)
        for inv_id, name, jahr, monat, gesamt_f, pv_f in auswahl:
            ergebnisse.append(CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.WARNING.value, code="emob_pv_ladung_groesser_gesamt",
                meldung=(
                    f"{name}: PV-Ladung größer als Gesamtladung "
                    f"({monat:02d}/{jahr}: {fmt_zahl(pv_f, 1)} kWh von {fmt_zahl(gesamt_f, 1)} kWh)"
                ),
                details=(
                    "Die PV-Ladung ist ein Teil der Gesamtladung und kann nicht "
                    "größer sein. eedc rechnet deshalb mit PV + Netz weiter und "
                    f"legt die eingetragenen {fmt_zahl(gesamt_f, 1)} kWh beiseite — die "
                    "Zahl, die du siehst, ist dann nicht die, die du erfasst "
                    "hast. Welcher der beiden Werte stimmt, kann eedc nicht "
                    "wissen: Trage den Monat noch einmal nach."
                ),
                ziel=ziel_monat(jahr, monat, geraet=inv_id, feld="ladung_pv_kwh"),
                investition_id=inv_id, werte={"weitere": weitere[inv_id]} if weitere[inv_id] else None,
            ))

        return ergebnisse

    def _wallbox_netz_ungleich(self, daten: dict, gesamt_f: float) -> Optional[float]:
        """Die gespeicherte Netz-Zahl einer Wallbox-Zeile, wenn die Sicht deshalb eine andere Ladung zeigt; sonst ``None``.

        Die Sicht-Zahl ist PV + Netz aus dem Leser der Sichten (``get_emob_pv_netz_kwh``): misst die Zeile den
        «Netzbezug zum Wallbox-Tarif», ergibt sie die Ladung, und die gespeicherte Netz-Zahl zählt nicht.
        """
        netz = daten.get("ladung_netz_kwh")
        if netz is None:
            return None
        try:
            netz_f = float(netz)
        except (TypeError, ValueError):
            return None
        sicht = sum(get_emob_pv_netz_kwh(daten, total_kwh=gesamt_f))
        if math.isclose(sicht, gesamt_f, abs_tol=self.EMOB_PV_UEBERHANG_TOLERANZ_KWH):
            return None
        return netz_f

    def _check_emob_sensor_doppelmapping(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Gleiche Sensor-Entity an Wallbox UND E-Auto gemappt → Doppelzählung.

        Ist dieselbe HA-Entity (Live-`leistung_w` oder ein kWh-Zähler) sowohl
        einer Wallbox- als auch einer E-Auto-Investition zugeordnet, messen beide
        denselben Ladestrom. Der Live-Energiefluss dedupliziert das (Wallbox-
        Priorität), aber die Monats-/Stunden-Aggregation poolt nur über
        `parent_investition_id` — ohne gesetzten Link zählte sie die Ladung
        DOPPELT (#314-Untersuchung); seit N-555 (Regel 2,
        `emob_heimladung_phasen._rest_der_wallbox`) einmal, aber dem falschen
        Gerät zugeteilt (E6.D D2). Deterministische Diagnose aus dem
        `sensor_mapping`: lenkt den Anwender darauf, eine der beiden Zuordnungen
        zu entfernen. Brücke vor Phase 2a (kanonische Quelle), Archiv
        docs/archive/KONZEPT-WALLBOX-EAUTO-2026-08-28.md; heute docs/EMOBILITAET.md §4.1.
        """
        kat = CheckKategorie.EMOB_POOL_PFLEGE.value
        mapping = anlage.sensor_mapping or {}
        inv_mapping = mapping.get("investitionen", {}) or {}
        typ_by_id = {str(i.id): i.typ for i in anlage.investitionen}
        name_by_id = {str(i.id): i.bezeichnung for i in anlage.investitionen}

        # Alle einer Investition zugeordneten Entity-IDs einsammeln (Live-Strings
        # + Zähler-`sensor_id`), dann Entity → nutzende Investitionen invertieren.
        entity_use: dict[str, set[str]] = {}
        for inv_id, inv_data in inv_mapping.items():
            if not isinstance(inv_data, dict):
                continue
            entities: set[str] = set()
            live = inv_data.get("live")
            if isinstance(live, dict):
                entities.update(str(v) for v in live.values() if v)
            felder = inv_data.get("felder")
            if isinstance(felder, dict):
                for cfg in felder.values():
                    if (isinstance(cfg, dict) and cfg.get("strategie") == "sensor"
                            and cfg.get("sensor_id")):
                        entities.add(str(cfg["sensor_id"]))
            for eid in entities:
                entity_use.setdefault(eid, set()).add(str(inv_id))

        ergebnisse: list[CheckErgebnis] = []
        for eid, inv_ids in entity_use.items():
            typen = {typ_by_id.get(iid) for iid in inv_ids}
            if "wallbox" not in typen or "e-auto" not in typen:
                continue
            wb = sorted(name_by_id.get(i, i) for i in inv_ids
                        if typ_by_id.get(i) == "wallbox")
            ea = sorted(name_by_id.get(i, i) for i in inv_ids
                        if typ_by_id.get(i) == "e-auto")
            ergebnisse.append(CheckErgebnis(
                kategorie=kat,
                schwere=CheckSeverity.WARNING.value, code="emob_gleicher_sensor_wallbox_eauto", ziel=ziel_datenquelle(geraet=int(min((i for i in inv_ids if typ_by_id.get(i) == "e-auto"), key=int)), feld="ladung_kwh"),
                meldung="Gleicher Sensor an Wallbox und E-Auto zugeordnet",
                details=(
                    f"Die Entity „{eid}“ ist sowohl der Wallbox "
                    f"({', '.join(wb)}) als auch dem E-Auto ({', '.join(ea)}) "
                    "zugeordnet — beide messen denselben Ladestrom. In Monat "
                    "und Jahr zählt eedc die Ladung einmal (das E-Auto trägt "
                    "seine Messung, für die Wallbox bleibt kein Rest); die "
                    "Zuordnung ist trotzdem falsch: ein weiteres Auto ohne "
                    "eigene Messung bekommt von dieser Wallbox keine Heimladung, "
                    "und die Sichten je Gerät zeigen denselben Ladestrom an "
                    "beiden. Bitte die Zuordnung an einer der beiden "
                    "Investitionen entfernen — Faustregel: die Wallbox misst den "
                    "Stromfluss, das E-Auto trägt Nutzung/Kilometer."
                ),
            ))
        return ergebnisse

    # ── N-186: die Alt-Tage von F-14 ────────────────────────────────────────
    #: Unterhalb dieser Schwelle ist die Überschneidung Krümel (Rundung,
    #: Standby) und kein doppelt gezählter Ladevorgang.
    EMOB_DOPPEL_MIN_KWH_PRO_TAG = 1.0
    #: Fenster der Rückschau — dieselbe Größenordnung wie der Drift-Check.
    EMOB_DOPPEL_FENSTER_TAGE = 180

    async def _check_emob_doppelzaehlung_tage(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Gespeicherte Tage, an denen Wallbox UND E-Auto dieselbe Ladung tragen.

        F-14 (#356) hat die strukturelle Quellen-Regel gebaut: trägt eine
        Wallbox die Ladeenergie, ist sie die Quelle. Das gilt für **neue**
        Tage. Was vorher geschrieben wurde, steht weiter in
        ``TagesZusammenfassung.komponenten_kwh`` — an Gernots Anlage am
        2026-08-06 mit 29,32 statt 12,00 kWh.

        ⚠ **Warum ein Checker und keine Start-Migration:** die Heilung
        überschreibt Tages- und Stundenwerte. Ein Lauf, der beim Hochfahren
        ungefragt Messwerte ersetzt, ist genau der „große Heiler-Knopf", den
        dieses Projekt nicht will ([[feedback_kein_grosser_heiler_knopf]] ·
        [[feedback_reparatur_statt_loesch_features]]). Der Anwender sieht den
        Befund, die betroffenen Tage und entscheidet.

        ⚠ **Kein Befund heißt hier nicht „geprüft und sauber", sondern
        „geprüft, soweit Tageswerte vorliegen"** — Tage ohne
        ``komponenten_kwh`` kann diese Prüfung nicht bewerten.
        """
        from backend.models.tages_energie_profil import TagesZusammenfassung
        from backend.services.daten_checker.datenquelle.neu_aufbau import aktion_tage, liste_text, tagesliste

        kat = CheckKategorie.EMOB_DOPPELZAEHLUNG_TAGE.value

        eautos = [i for i in anlage.investitionen if i.typ == "e-auto"]
        wallboxen = [i for i in anlage.investitionen if i.typ == "wallbox"]
        if not eautos or not wallboxen:
            return []

        bis = date.today()
        von = bis - timedelta(days=self.EMOB_DOPPEL_FENSTER_TAGE)
        rows = (await self.db.execute(
            select(TagesZusammenfassung).where(
                TagesZusammenfassung.anlage_id == anlage.id,
                TagesZusammenfassung.datum >= von,
                TagesZusammenfassung.datum <= bis,
            ).order_by(TagesZusammenfassung.datum)
        )).scalars().all()

        wb_keys = {f"wallbox_{w.id}" for w in wallboxen}
        ea_keys = {f"eauto_{e.id}" for e in eautos}
        # HA-Bauform S5 (E-S5-2, Bauplan §5; E-S5-3 §10h 6): die Komponenten über die Lesestelle. An einem Kanal-Tag mit
        # E-Mob-Wahl `kanal` kommen ``wallbox_<id>``/``eauto_<id>`` aus den Kanälen (die Zähler des Tages, Wallbox-Regel
        # N-555) — eine gespeicherte Doppelzählung der Tageszeile zählt dort nicht mehr; der Schreiber lässt die Schlüssel
        # an Kanal-Tagen leer (S5-R2). An Bestandstagen prüft die Regel die Tageszeile wie bisher. Lade-Hinweis (E-S5-3
        # Nachzug M-1): die Regel liest nur ``wallbox_*``/``eauto_*`` — die E-Mob-Gruppe (und die Bilanz, die immer mischt).
        from backend.services.energie_profil.kanal_stunden import gruppen_der_schluessel, komponenten_der_tage

        komp_je_tag = await komponenten_der_tage(self.db, anlage.id, von, bis,
                                                 gruppen=gruppen_der_schluessel(wb_keys | ea_keys))

        befunde: list[tuple[date, float, float]] = []
        for tz in rows:
            komp = komp_je_tag.get(tz.datum) or {}
            # Senken stehen negativ im JSON (Butterfly-Konvention) — der Betrag
            # ist die Energie. Genau diese Vorzeichenfrage hat bei #356 eine
            # Invariante blind gemacht, deshalb hier ausdrücklich `abs`.
            wb = sum(abs(v) for k, v in komp.items()
                     if k in wb_keys and isinstance(v, (int, float)))
            ea = sum(abs(v) for k, v in komp.items()
                     if k in ea_keys and isinstance(v, (int, float)))
            if min(wb, ea) >= self.EMOB_DOPPEL_MIN_KWH_PRO_TAG:
                befunde.append((tz.datum, wb, ea))
        befunde = await _ohne_tag_der_grenze(self.db, anlage, befunde)

        if not befunde:
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="emob_doppelzaehlung_ok",
                meldung=(
                    f"Keine doppelt gezählten Ladetage in den letzten "
                    f"{self.EMOB_DOPPEL_FENSTER_TAGE} Tagen"
                ),
            )]

        summe_zuviel = sum(min(wb, ea) for _d, wb, ea in befunde)
        aeltester, neuester = befunde[0][0], befunde[-1][0]
        # C2 («Ein Sensor je Feld»): Tagesliste (höchstens 31 je Lauf), ohne heute und ohne gehaltene Tage.
        liste, rest_aelter, n_gehalten = await tagesliste(self.db, anlage, [d for d, _w, _e in befunde])

        details = (
            f"An {len(befunde)} Tag(en) tragen Wallbox und E-Auto beide eine "
            f"Ladung — insgesamt rund {fmt_zahl(summe_zuviel, 0)} kWh, die im "
            f"Tagesverlauf doppelt erscheinen. eedc zählt eine Ladung "
            f"inzwischen nur noch einmal (die Wallbox ist die Quelle); diese Tage "
            f"wurden vorher geschrieben und bleiben stehen, bis sie neu "
            f"berechnet werden. " + liste_text(liste, rest_aelter, n_gehalten)
        )
        details += (
            " Reichweite: der Lauf heilt Tages- und Stundenwerte, NICHT die "
            "Monatswerte."
        )

        beispiele = ", ".join(
            f"{d.isoformat()} (Wallbox {fmt_zahl(wb, 1)} + E-Auto {fmt_zahl(ea, 1)} kWh)"
            for d, wb, ea in sorted(befunde, key=lambda x: min(x[1], x[2]),
                                    reverse=True)[:3]
        )
        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value, code="emob_doppelzaehlung_tage",
            meldung=(
                f"{len(befunde)} Tag(e) zählen dieselbe Ladung doppelt "
                f"({aeltester.isoformat()} … {neuester.isoformat()})"
            ),
            details=f"{details} Größte Fälle: {beispiele}.",
            action=aktion_tage(liste),
        )]

    async def _check_vergleichspreis_fehlt(self, anlage: Anlage) -> list[CheckErgebnis]:
        """Monatszeilen ohne Ø-Benzinpreis — der E-Auto-Vergleich rechnet dann still weiter.

        **Der Melder-Fall (Discussion #394, gruaGit, 23.08.2026):** Er fragte
        nach historischen Benzinpreisen für die Amortisation, bekam die Antwort
        „eedc trägt jeden Monat ohne Preis automatisch nach" — und fand für
        Juni 2026 ein leeres Feld. Die Automatik gab es, sie lief nur
        **wöchentlich** und ohne Startlauf; eine Monatszeile, die zwischen zwei
        Läufen entsteht (Monatsabschluss, Import, Erst-Einrichtung), blieb
        solange leer. Der Takt ist mit demselben Paket täglich geworden, der
        Startlauf ist dazugekommen — **diese Prüfung ist die zweite Hälfte**:
        Sie sagt es, wenn es doch einmal fehlt, statt es den Anwender an einem
        leeren Feld raten zu lassen.

        **Warum das kein kosmetischer Befund ist:** Ohne Monatspreis fällt
        ``resolve_eauto_benzinpreis`` auf den Investitions-Parameter bzw.
        1,65 €/L zurück — ohne Kennzeichnung. Der Fortschritt behauptet dann
        eine Messung und liefert ein Modell.

        **Nur mit E-Auto** (``typ == "e-auto"``, auch dienstlich — der Vergleich
        ist dort ebenso hinterlegt): ohne E-Auto ist das Feld bedeutungslos, und
        eine Warnung, die niemanden betrifft, ist genau die Sorte, die man nie
        wieder los wird.

        **Erst ab dem Anschaffungsmonat des ältesten E-Autos.** Zwei
        Datums-Ebenen, zwei Fragen: hier zählt „ab wann ist dieses Gerät
        dabei?", also ``anschaffungsdatum`` der Investition — nicht
        ``Anlage.installationsdatum``, das filtert keine Auswertung.

        **Und erst ab 2005:** Weiter zurück reicht das Oil Bulletin nicht. Ein
        Monat davor wäre eine wahre Warnung ohne Weg — die kennen wir aus #389.
        """
        from backend.models.monatsdaten import Monatsdaten
        from backend.services.kraftstoff_preis_service import kraftstoffpreis_ab_monat

        kat = CheckKategorie.VERGLEICHSPREIS_FEHLT.value

        # ⭐ Geteilter SoT mit der SCHREIB-Seite (``backfill_*_kraftstoffpreise``).
        # Bis 17.09.2026 stand die Bedingung nur hier, und der wöchentliche
        # Backfill-Job füllte ungefragt jede Anlage — ein Melder ohne E-Auto
        # bekam dadurch einen Quellen-Konflikt auf ``kraftstoffpreis_euro``
        # gemeldet (Forum simon42 T89667, PN rapahl). Versprechen und Schreiben
        # benutzen jetzt dieselbe Funktion, wie ``erwartete_komponenten_keys``
        # es für die Komponenten-Menge tut.
        ab = kraftstoffpreis_ab_monat(anlage.investitionen)
        if ab is None:
            return []
        ab_jahr, ab_monat = ab

        rows = (await self.db.execute(
            select(Monatsdaten).where(
                Monatsdaten.anlage_id == anlage.id,
                Monatsdaten.kraftstoffpreis_euro.is_(None),
            ).order_by(Monatsdaten.jahr, Monatsdaten.monat)
        )).scalars().all()

        offen = [
            md for md in rows
            if (md.jahr, md.monat) >= (ab_jahr, ab_monat)
        ]

        if not offen:
            return [CheckErgebnis(
                kategorie=kat, schwere=CheckSeverity.OK.value, code="vergleichspreis_ok",
                meldung="Alle Monate mit E-Auto tragen einen Ø-Benzinpreis",
            )]

        def _mm(md) -> str:
            return f"{md.monat:02d}/{md.jahr}"

        beispiele = ", ".join(_mm(md) for md in offen[:3])
        if len(offen) > 3:
            beispiele += f" … {_mm(offen[-1])}"

        return [CheckErgebnis(
            kategorie=kat, schwere=CheckSeverity.WARNING.value, code="vergleichspreis_fehlt",
            meldung=(
                f"{len(offen)} Monat(e) ohne Ø-Benzinpreis "
                f"({_mm(offen[0])} … {_mm(offen[-1])})"
            ),
            details=(
                "Der Monatsdurchschnitt aus dem EU Weekly Oil Bulletin ist die "
                "Grundlage des E-Auto-Vergleichs. Wo er fehlt, rechnet eedc mit "
                "dem Modellwert aus den Investitions-Parametern weiter — die "
                "Ersparnis dieser Monate trägt dann den heutigen Preis statt "
                "des damaligen. Nachpflegen holt die Wochenpreise für alle "
                "offenen Monate; bestehende Werte bleiben unberührt. "
                f"Betroffen: {beispiele}."
            ),
            action=Aktion("kraftstoffpreis_backfill", {"scope": "monats"}),
        )]


def _meldung_eauto_km_oder_ladung(name, inv_id: int, ohne_km: list, ohne_energie: list) -> CheckErgebnis:
    """N-873 (R5): die Zeile je Auto — welche Monate, was fehlt; Sprung in den jüngsten Monat ans fehlende Feld."""
    def liste(monate):
        return ", ".join(f"{m:02d}/{j}" for j, m in sorted(monate)[-3:])

    teile = []
    if ohne_km:
        teile.append(f"In {len(ohne_km)} Monaten ({liste(ohne_km)}) hat es geladen oder einen Fahrverbrauch, aber keine "
                     "gefahrenen Kilometer.")
    if ohne_energie:
        teile.append(f"In {len(ohne_energie)} Monaten ({liste(ohne_energie)}) ist es gefahren, aber weder Ladung noch "
                     "Fahrverbrauch sind erfasst.")
    juengster = max(ohne_km + ohne_energie)
    if ohne_km and ohne_energie:
        meldung = f"E-Auto „{name}“: Kilometer oder Ladung fehlen in einzelnen Monaten"
    elif ohne_km:
        meldung = f"E-Auto „{name}“ hat geladen, aber keine Kilometer"
    else:
        meldung = f"E-Auto „{name}“ ist gefahren, aber ohne Ladung"
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_POOL_PFLEGE.value, schwere=CheckSeverity.INFO.value,
        code="eauto_km_oder_ladung_fehlt", ziel=ziel_monat(
            juengster[0], juengster[1], geraet=inv_id, feld="km_gefahren" if juengster in ohne_km else "ladung_kwh"),
        meldung=meldung,
        details=(
            " ".join(teile) + " In diesen Monaten zählt das Auto beim Verbrauch je 100 km der Anlage nicht mit; "
            "eedc rechnet ihn über die Autos, die beides haben. Fehlen die Kilometer, ordne den Kilometerstand-Sensor "
            "zu oder trage die Kilometer im Monatsabschluss ein. Gehört das Fahrzeug nicht zum Haushalt, wähle bei ihm die "
            "Fahrzeugart „Gastfahrzeug“."
        ),
    )


def _meldung_emob_zustand(name: str, inv_id: int, feld: str, roh: str, herkunft: str) -> CheckErgebnis:
    """Das INFO je Gerät und Feld — die Werte-Liste kommt aus dem Kanon (`werte_klartext`), nicht aus diesem Text."""
    from backend.core.field_definitions import FELD_LABELS

    feld_label = FELD_LABELS.get(feld, feld)
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_ZUSTAND_WERT.value, schwere=CheckSeverity.INFO.value, code="emob_zustand_wert_unbekannt",
        meldung=f"„{name}“: {feld_label} liefert „{roh}“ — diesen Wert kennt eedc nicht",
        details=(
            f"{herkunft} für „{feld_label}“ liefert gerade „{roh}“. Diesen Wert kennt eedc nicht und zeigt deshalb "
            f"keinen Zustand an. Verstanden werden: {zustands_kanon.werte_klartext(feld)}. Groß-/Kleinschreibung ist "
            f"egal. Der Weg: in Home Assistant einen Template-Sensor anlegen, der aus deinen Werten eines dieser Wörter "
            f"macht, und ihn hier zuordnen (Werte-Tabelle im Handbuch „Einstellungen“, Abschnitt „Zustand und Sitzung (E-Mobilität)“)."
        ),
        investition_id=inv_id,
    )


def _meldung_emob_kennung_unbekannt(name: str, inv_id: int, text: str, eauto_id: Optional[int] = None) -> CheckErgebnis:
    """Das INFO je Wallbox (P-433-2b K2a, K2-10): Rohtext der Steuerung + Handgriff «Kennung am E-Auto eintragen».

    Der Befund gehört zur Wallbox (``investition_id``), der Sprung zum E-Auto (E6.D D3, Wächter W-14): mit genau einem
    aktiven E-Auto dessen Formular am Feld, sonst die Komponenten-Übersicht."""
    return CheckErgebnis(
        kategorie=CheckKategorie.EMOB_KENNUNG_UNBEKANNT.value, schwere=CheckSeverity.INFO.value, code="emob_kennung_unbekannt",
        meldung=f"„{name}“: die Steuerung meldet „{text}“ — kein E-Auto trägt diese Kennung",
        details=(
            f"Die Steuerung an „{name}“ meldet gerade das Fahrzeug „{text}“. Kein E-Auto dieser Anlage trägt diesen "
            f"Namen als „Kennung in der Steuerung“, deshalb zeigt die Wallbox-Karte nur „Fahrzeug der Steuerung "
            f"unbekannt“. Der Weg: beim passenden E-Auto die „Kennung in der "
            f"Steuerung“ genau so eintragen, wie die Steuerung das Fahrzeug nennt (Groß-/Kleinschreibung ist egal). "
            f"Ist es ein fremdes Fahrzeug, ist nichts zu tun."
        ),
        ziel=(ziel_komponente(eauto_id, parameter="kennung_in_steuerung", typ="e-auto") if eauto_id is not None
              else ziel_komponente()),
        investition_id=inv_id,
    )


async def _ohne_tag_der_grenze(db, anlage, befunde: list) -> list:
    """K1 «Keine», Abschnitt 2l: am Tag des Wechsels der Wallbox auf «Keine» (Antwort ``bis_grenze``) tragen Wallbox und
    E-Auto getrennte Stunden derselben Kategorie (``feld_bis_grenze.zaehlt_das_eauto``) — keine Doppelzählung. Ohne Zeile
    «Keine» an der Anlage dieselbe Liste."""
    from backend.services.snapshot.feld_bis_grenze import grenzen, mapping_am_tag
    from backend.services.snapshot.komponenten_beitraege import BIS_GRENZE, wallbox_deckung

    if not befunde or not (g := await grenzen(db, anlage.id)):
        return befunde
    return [b for b in befunde if wallbox_deckung(
        anlage.investitionen, mapping_am_tag(anlage.sensor_mapping or {}, g, b[0]), datum=b[0]).art != BIS_GRENZE]
