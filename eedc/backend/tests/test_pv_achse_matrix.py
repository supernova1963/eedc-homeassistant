"""Abnahme-Matrix der PV-Achse — eine Probe für alle Zuordnungsformen, Datenstände, Sichten.

Baustein (Formen, Seed, Schreibwege, Messfunktionen, Soll-Regel): ``pv_achse_matrix.py``.

**Was eine Zelle ist.** Form (F01–F16, 23 Ausprägungen) × Weg × Invariante (I1–I6). Weg ist
entweder ein **Datenstand** — ``HA`` (HA-Statistik + Tageszeilen) oder ``SA`` (Standalone,
Snapshot-Pfad) — für den Tag und den laufenden Monat, oder ein **Schreibweg** des
abgeschlossenen Monats — ``S1`` „Aus HA laden", ``S2`` HA-Statistik-Sammelimport, ``S3``
Handeingabe ohne HA. Jede Zelle prüft ALLE Sichten ihrer Invariante; was sie zählt, steht in
``bewerte``.

**Rote Zellen** stehen im Register ``URSACHE``/``ROT`` (zusammengeführt in ``BEKANNT``) — mit der Menge
der roten Sichten, dem Grund und der Zuordnung. Heute sind es nur noch **benannte Grenzen**, die bewusst
bestehen bleiben (``ABSCHLUSS-BESTAND-VS-KANAL-TAGE``, 6 Zellen; ``W2-R5-KLEMME``, 2 Zellen). Eine Zelle,
deren rote Sichten **exakt** dem Register entsprechen, zählt **grün** und schreibt die Zeile
„benannte Grenze <Ursache>" (sichtbar mit ``pytest -rP``/``-rA``). Jede Abweichung ist rot: eine weitere
Sicht kippt („neu rot"), oder ein Bau heilt eine registrierte Sicht („geheilt (Markierung entfernen)") —
dann ist der Register-Eintrag zu streichen. Seit dem Päckchen «Summenzeile sauber» (24.10.2026) gibt es
kein ``xfail`` mehr: die Summenzeile der Suite nennt nur ``N passed`` (``docs/DEVELOPMENT.md`` → Tests &
Gates). **„Soll unklar"** (``SOLL_UNKLAR``) heißt: die Regel legt das Soll dieser Sicht in dieser Form
nicht eindeutig fest — die Sicht wird gemessen und gezeigt, aber nicht bewertet;
``test_soll_unklar_ist_noch_eine_messung`` hält die Liste ehrlich (leer = Zielzustand, die Probe ist grün).

**Schwesterdateien** — die Einzelproben, die diese Matrix nicht ersetzt, sondern umfasst:
``test_n587_pv_strings_vor_anlagenzaehler.py`` (laufender Monat, ohne Tageszeilen),
``test_n611_anlagenwert_alle_pv_quellen.py``, ``test_n613_pv_strings_abtretung_je_monat.py``,
``test_n621_bkw_anteil_am_anlagenwert.py``, ``test_n622_ha_monatswerte_pv_gesamtzaehler.py``,
``test_bkw_pv_achse_laufender_monat.py``, ``test_n536_bkw_traegt_nur_den_rest.py``.

**Laufzeit.** Eine Form kostet rund 5 s (HA-Teil ≈ 2 s mit S1+S2 auf einer kopierten
Datenbank, Standalone-Teil ≈ 3 s — der Snapshot-Pfad liest 25 Stände je Zähler und Tag). Die
Messung wird je Lauf und Form-Teil EINMAL gemacht und von allen Zellen geteilt, auch über die
xdist-Prozesse hinweg (``_messung``); die Zellen stehen form-weise hintereinander.

**Wie eine Zelle zu lesen ist.** I1 vergleicht jede Sicht mit einer Referenz (abgeschlossener
Monat: die Monats-Fakten; laufender Monat: Cockpit → Monat) — eine rote I1-Sicht heißt „weicht
von der Referenz ab", wer von beiden falsch liegt, sagt I3. I2 vergleicht Zeitebenen (Σ Tage,
vor/nach dem Abschluss), I3 das Soll der Regel (``pv_achse_matrix.soll_tag``/``soll_monat``),
I4 die Geräte (seit N-638 auch *Komponenten → Balkonkraftwerk → Verlauf*, Sichten ``bkw_hub:*``: Monatsreihe =
Kopfzahl = Monats-Fakten-Anteil), I5 Eigenverbrauch und Autarkie gegen die PV derselben Sicht, I6 „keine Sicht
nennt keine PV, wo eine andere eine nennt".
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import pytest

try:
    import fcntl
except ImportError:  # pragma: no cover — Windows: dann misst jeder Prozess selbst
    fcntl = None  # type: ignore[assignment]

from backend.tests import pv_achse_matrix as mx
from backend.tests.matrix_haltewerte import PV_HALTEWERTE

# ── Messung je Lauf einmal ──────────────────────────────────────────────────
#
# Eine Form kostet rund 5 s; ihre 30 Zellen teilen eine Messung. Unter `-n 3` verteilt xdist
# die Zellen einer Form auf mehrere Prozesse — ohne gemeinsamen Speicher maß jeder Prozess
# dieselbe Form noch einmal (gemessen 04.10.: 231 s CPU statt rund 118 s). Deshalb legt der
# erste Prozess die Messung als JSON neben die Temp-Ordner der Prozesse
# (`tmp_path_factory.getbasetemp().parent` ist unter xdist für alle Prozesse eines Laufs
# derselbe, pytest räumt ihn wie jeden Basistemp-Ordner selbst weg); die anderen warten per
# Dateisperre und lesen sie. Ohne xdist bleibt es beim Prozess-Speicher.

_MESSUNGEN: dict[tuple[str, str], mx.Messung] = {}


@pytest.fixture(scope="session")
def _matrix_ordner(tmp_path_factory) -> Optional[Path]:
    if not os.environ.get("PYTEST_XDIST_WORKER") or fcntl is None:
        return None
    ordner = tmp_path_factory.getbasetemp().parent / "pv-achse-matrix"
    ordner.mkdir(exist_ok=True)
    return ordner


async def _miss(fid: str, teil: str) -> mx.Messung:
    m = mx.Messung(mx.MATRIX_FORMEN[fid])
    if teil == "HA":
        await mx.messe_ha(m.form, m)
    else:
        await mx.messe_sa(m.form, m)
    return m


async def _messung(fid: str, teil: str, ordner: Optional[Path]) -> mx.Messung:
    schluessel = (fid, teil)
    if schluessel in _MESSUNGEN:
        return _MESSUNGEN[schluessel]
    if ordner is None:
        _MESSUNGEN[schluessel] = await _miss(fid, teil)
        return _MESSUNGEN[schluessel]
    datei = ordner / f"{fid}-{teil}.json"
    with open(ordner / f"{fid}-{teil}.lock", "w") as sperre:
        fcntl.flock(sperre, fcntl.LOCK_EX)
        try:
            if not datei.exists():
                neu = await _miss(fid, teil)
                datei.write_text(json.dumps({"tage": neu.tage, "laufend": neu.laufend, "vor": neu.vor,
                                             "nach": neu.nach, "nutzlast": neu.nutzlast}, default=str),
                                 encoding="utf-8")
            # Auch der messende Prozess liest die Datei: jede Zelle bewertet dieselben Bytes.
            d = json.loads(datei.read_text(encoding="utf-8"))
            m = mx.Messung(mx.MATRIX_FORMEN[fid], d["tage"], d["laufend"], d["vor"], d["nach"], d["nutzlast"])
        finally:
            fcntl.flock(sperre, fcntl.LOCK_UN)
    _MESSUNGEN[schluessel] = m
    return m


def _teil(weg: str) -> str:
    return "HA" if weg in ("HA", "S1", "S2") else "SA"


# ── Bewertung ───────────────────────────────────────────────────────────────


@dataclass
class Zelle:
    sicht: str
    ist: Any
    soll: Any
    status: str  # "ok" | "rot" — „Soll unklar" entscheidet das Register, nicht die Zelle
    notiz: str = ""


def _tol(soll: Optional[float]) -> float:
    """Rundungsrest einer Einzelzahl: Tages-Keys und Monatswerte runden auf 0,01. ⚠ Nicht
    lockern: die kleinste fachliche Abweichung der Matrix ist 0,06 kWh am Tag (F04, Balkon
    1,56 statt 1,50 — N-623); Summen über Tage haben ihre eigene Toleranz (``_TOL_TAGE``)."""
    return max(0.05, 0.001 * abs(soll or 0.0))


#: Σ über 30 Tage aus je Gerät auf 0,01 gerundeten Tages-Keys: bis 0,005 × Geräte × Tage.
_TOL_TAGE = 0.6


def _gleich(ist, soll, tol: Optional[float] = None) -> bool:
    if ist is None or soll is None:
        return ist is None and soll is None
    return abs(float(ist) - float(soll)) <= (tol if tol is not None else _tol(soll))


def _z(sicht, ist, soll, *, tol=None, notiz="") -> Zelle:
    return Zelle(sicht, ist, soll, "ok" if _gleich(ist, soll, tol) else "rot", notiz)


def _pv(d: Optional[dict]) -> Optional[float]:
    return None if d is None else d.get("pv")


def _tage_stand(m: mx.Messung, weg: str) -> dict:
    return m.tage["HA" if _teil(weg) == "HA" else "SA"]


def _juni_summe_stunden(m: mx.Messung, weg: str) -> float:
    return round(sum((_tage_stand(m, weg)[t.isoformat()]["stunden_pv"] or 0.0) for t in mx.TAGE_JUNI), 4)


def _tage_zellen(sicht: str, m: mx.Messung, stand: str, tage, wert_fn, soll_fn, tol=None) -> Zelle:
    """Eine Zelle über viele Tage: rot, sobald ein Tag abweicht; gezeigt wird der erste."""
    abw = []
    for t in tage:
        ist, soll = wert_fn(m.tage[stand][t.isoformat()], t), soll_fn(t)
        if not _gleich(ist, soll, tol):
            abw.append((t.isoformat(), ist, soll))
    if not abw:
        t0 = tage[0]
        return Zelle(sicht, wert_fn(m.tage[stand][t0.isoformat()], t0), soll_fn(t0), "ok", f"{len(tage)} Tage")
    t, ist, soll = abw[0]
    return Zelle(sicht, ist, soll, "rot", f"{len(abw)} von {len(tage)} Tagen, erster {t}")


def _je_geraet_soll(soll: mx.Soll) -> dict[str, float]:
    out = dict(soll.je_geraet)
    for g in soll.ohne_key:
        out.setdefault(g, 0.0)
    return out


def _je_geraet_zellen(prefix: str, ist: dict, soll: mx.Soll, form: mx.Form) -> list[Zelle]:
    """Je Gerät der Form eine Zelle; ein Gerät ohne Eintrag hat 0 (None = 0 für Geräte, die die
    Sicht nicht führen darf)."""
    out = []
    erwartet = _je_geraet_soll(soll)
    for g in form.geraete:
        s = erwartet.get(g.name)
        if s is None:
            continue
        i = ist.get(g.name)
        out.append(_z(f"{prefix}:{g.name}", 0.0 if i is None else i, s))
    return out


def _folge(sicht: str, d: Optional[dict], einsp: float, netz: float, *, volleinspeiser: bool = False) -> list[Zelle]:
    """I5 für eine Sicht mit PV, EV, Autarkie: EV = max(0, PV − Einspeisung), Autarkie =
    EV / (EV + Netzbezug); bei PV > 0 weder None noch 0 (in allen Formen ist PV ≫ Einspeisung)."""
    if d is None or not d.get("pv"):
        return [Zelle(sicht, None if d is None else d.get("pv"), "PV > 0", "rot", "keine PV, keine Folgekennzahl")]
    pv = d["pv"]
    e = d.get("einsp") if d.get("einsp") is not None else einsp
    n = d.get("netz") if d.get("netz") is not None else netz
    ev_soll = max(0.0, pv - e)
    aut_soll = 100.0 * ev_soll / (ev_soll + n) if (ev_soll + n) else None
    out = [_z(f"{sicht}:ev", d.get("ev"), ev_soll)]
    if "autarkie" in d:
        out.append(_z(f"{sicht}:autarkie", d.get("autarkie"), aut_soll, tol=0.15))
    if d.get("ev") is not None and d["ev"] <= 0 and not volleinspeiser:   # Volleinspeiser: EV 0 ist richtig
        out.append(Zelle(f"{sicht}:ev>0", d.get("ev"), "> 0", "rot", f"PV {pv}, EV 0"))
    return out


#: Formen, deren Geld-Sichten bewertet werden — N-588 (Vorlage Fassung 2 B4, Entscheide Master 10.10.2026): der
#: Messpunkt-Vertrag erfüllt (F13a, W2-V), nichts abzuziehen (F13b, F15), der Vertrag fällt (W2-D, W2-B, W2-B7).
GELD_SICHTEN_FORMEN = ("F13a", "F13b", "F15", "W2-V", "W2-D", "W2-B", "W2-B7")

#: HA-Bauform E4b: Formen, deren Wandlungsverluste (`miss_fakten`, Kanal-Leser) gemessen und bewertet werden —
#: Σ Strings > Anlagenzähler (F13a, Juni 36,0), Σ Strings < Anlagenzähler (F13b, 0) und der Volleinspeiser (W2-V).
WANDLUNGSVERLUSTE_FORMEN = ("F13a", "F13b", "W2-V")

#: N-588: Der erwartete Grund, warum die Verluste der Form NICHT bewertet werden (``None`` = bewertet bzw. keine) —
#: eine Tabelle, weil er aus der Konstruktion der Form folgt, nicht aus einer Rechnung (Kommentar an `FORMEN_N588`).
VERLUSTE_GRUND_SOLL: dict[str, Optional[str]] = {
    "F13a": None, "F13b": None, "F15": None, "W2-V": None,
    "W2-D": "dc_speicher", "W2-B": "ueber_schwelle", "W2-B7": "bkw_ausserhalb",
}
#: N-588 F5: die Regeln der Kategorie „Messpunkt", die für den abgeschlossenen Juni melden (mit Kanälen: HA, S1, S2).
MESSPUNKT_SOLL: dict[str, list[str]] = {
    "F13a": [], "F13b": ["b"], "F15": [], "W2-V": [], "W2-D": ["c'"], "W2-B": ["a", "a'"], "W2-B7": ["a'"],
}
#: Preis der Formen (Tarif 30 ct) und Strommix-Faktor (DI-2) — die Matrix rechnet das Soll unabhängig nach.
_PREIS, _CO2 = 0.30, 0.38


def _abzug(fid: str, weg: str, tage: tuple) -> float:
    """Die bewertbaren Wandlungsverluste eines Zeitraums nach der Regel: Verluste der Form (unabhängig aus den
    Zählerreihen, `soll_wandlungsverluste`), wenn der Datenstand Kanäle hat (`mx.kanal_wege()`: HA, S1, S2 und seit
    Nachbau 2 SA, S3 — Patch (a) aus E-S3-4b, a-G) und der Vertrag hält."""
    if weg not in mx.kanal_wege() or VERLUSTE_GRUND_SOLL[fid] is not None:
        return 0.0
    return mx.soll_wandlungsverluste(mx.MATRIX_FORMEN[fid], tage, weg) or 0.0


def _geld_sichten(fid: str, weg: str, nach: dict) -> list[Zelle]:
    """N-588: Ersparnis und CO₂ je Sicht auf dem Eigenverbrauch OHNE die bewertbaren Wandlungsverluste (F1, DI-2: eine
    Eingabe) — der Eigenverbrauch der Sicht selbst ist Bilanz (F2) und prüft I5 `_folge`. F13a S1/S2: (450 − 36) ×
    30 ct = 124,20 €, × 0,38 = 157,32 kg; S3 ohne Kanäle 135,00 € / 171 kg (F3). ROI: die PV-Zeile rechnet die Monate
    der Form auf zwölf hoch (ein Monat ⇒ × 12) und zieht die bewertbaren Verluste vor der Hochrechnung ab; ihr CO₂
    rechnet seit B7 (N-647) aus dem Kanon auf derselben Menge."""
    out = []
    abzug = _abzug(fid, weg, mx.TAGE_JUNI)
    for k in ("monat", "uebersicht", "tabelle", "pdf", "ha_export"):
        d = nach[k] or {}
        ev = d.get("ev")
        soll = None if ev is None else round(max(0.0, ev - abzug) * _PREIS, 2)
        out.append(_z(f"geld:{k}:ev_ersparnis", d.get("ev_ersparnis"), soll, notiz=f"(EV − {abzug:g}) × 30 ct"))
    ev_fakt = (nach["fakten"] or {}).get("ev")
    for k in ("uebersicht", "ha_export", "community"):
        soll = None if ev_fakt is None else max(0.0, ev_fakt - abzug) * _CO2
        if k == "community" and ev_fakt is not None and ev_fakt <= 0:
            soll = None   # die Community-Nutzlast trägt ohne Eigenverbrauch keine CO₂-Zahl
        out.append(_z(f"geld:{k}:co2", (nach[k] or {}).get("co2"), soll, tol=0.06,
                      notiz=f"(EV − {abzug:g}) × 0,38"))
    roi = nach.get("roi") or {}
    if roi.get("ev_kwh_jahr") is not None:
        ev_roi = max(0.0, roi["ev_kwh_jahr"] - abzug * 12)
        out.append(_z("geld:roi:ev_ersparnis", roi.get("ev_ersparnis"), round(ev_roi * _PREIS, 2), tol=0.2,
                      notiz=f"(EV-Jahr − {abzug:g} × 12) × 30 ct"))
        # N-647 (B7): CO₂ der ROI-Zeile aus dem Kanon auf derselben Menge — die Zeile rechnet nur die Module (das
        # Balkonkraftwerk hat eine eigene Zeile): F13a (360 − 36) × 12 × 0,38 = 1 477,44 kg, nicht 157,32 × 12. Die
        # Detail-kWh sind auf 1 kWh gerundet ⇒ Toleranz 0,5 × 0,38.
        out.append(_z("geld:roi:co2", roi.get("co2"), round(ev_roi * _CO2, 1), tol=0.25,
                      notiz=f"(EV-Jahr − {abzug:g} × 12) × 0,38"))
    # BKW-Hub (Entscheid Master 10.10.2026, F-1 (A)): Eigenverbrauch/Einspeisung bleiben der Bilanz-Anteil (I4,
    # `_bkw_hub_zellen`); Ersparnis und CO₂ der Kopfzahlen bewerten den Anteil am Eigenverbrauch OHNE die Verluste.
    from backend.core.berechnungen import bkw_eigenverbrauch_anteil

    form = mx.MATRIX_FORMEN[fid]
    hub = nach.get("bkw_hub") or {}
    kx = hub.get("kontext") or {}
    von, bis = mx._tagesfenster_dt(mx.TAGE_JUNI[0])[0], mx._tagesfenster_dt(mx.TAGE_JUNI[-1])[1]
    for b in (g for g in form.geraete if g.typ == "balkonkraftwerk" and g.zaehler):
        d = (hub.get("geraete") or {}).get(b.name) or {}
        erz = mx.zaehler_delta(form, b.sensor_id, von, bis) if form.w2 else mx.tagesmenge(b.rate) * 30
        ev_g = kx.get("ev_gesamt")
        a = bkw_eigenverbrauch_anteil(
            bkw_erzeugung_kwh=erz, bkw_eigenverbrauch_gemessen_kwh=0.0,
            erzeugung_hinter_zaehler_kwh=kx.get("hinter_zaehler"),
            eigenverbrauch_gesamt_kwh=None if ev_g is None else max(0.0, ev_g - abzug),
            hat_zaehlerzeile=bool(kx.get("hat_zaehlerzeile")))
        out.append(_z(f"geld:bkw_hub:{b.name}:ersparnis", d.get("kopf_ersparnis"), round(a.kwh * _PREIS, 2),
                      tol=0.011, notiz="Anteil am EV ohne Verluste × 30 ct"))
        out.append(_z(f"geld:bkw_hub:{b.name}:co2", d.get("kopf_co2"), round(a.kwh * _CO2, 1), tol=0.051))
    return out


def _messpunkt_zelle(fid: str, weg: str, nach: dict) -> Zelle:
    """N-588 F5: welche Regeln der Kategorie „Messpunkt" melden — der abgeschlossene Juni mit Kanälen: S1/S2 und, seit der
    SA-Datenstand Kanäle trägt (Nachbau 2, Patch (a) aus E-S3-4b, a-M), S3."""
    ist = (nach.get("checker") or {}).get("messpunkt")
    soll = sorted(MESSPUNKT_SOLL[fid]) if weg in ("S1", "S2") or (mx.SA_KANAELE and weg == "S3") else []
    return Zelle("checker:messpunkt", ist, soll, "ok" if ist == soll else "rot")


def _geld_tag(fid: str, weg: str, m: mx.Messung, tage) -> Zelle:
    """N-588: Cockpit → Tag, Ersparnis je Tag = (Eigenverbrauch − bewertbare Verluste des Tages) × 30 ct — W2-V am
    Schattentag 0,00 statt 0,15 (Untergrenze der echten Verluste, Entscheid W1); F13a 13,8 × 0,30 = 4,14 je
    Sonnentag."""
    def soll(t):
        ev = m.tage[weg][t.isoformat()]["tw_eigenverbrauch"]
        return None if ev is None else round(max(0.0, ev - _abzug(fid, weg, (t,))) * _PREIS, 2)

    return _tage_zellen("geld:tag:ev_ersparnis", m, weg, tage, lambda d, t: d["tw_ev_ersparnis"], soll, tol=0.011)


#: Kopfzahlen der BKW-Route runden auf 0,1 kWh — Σ der ungerundeten Monatsreihe liegt höchstens 0,05 daneben.
_TOL_KOPF = 0.051


def _bkw_hub_zellen(form: mx.Form, nach: dict) -> list[Zelle]:
    """N-638, Komponenten → Balkonkraftwerk → Verlauf (I4: Hub-Reihe = Kopfzahl = Monats-Fakten-Anteil).

    Erzeugung des Juni = die eigene Messung des BKW laut Form; seit K4 (N-664/N-671, Entscheid Gernot 10.10.2026:
    der Hub verfährt wie die anderen Hubs) für ein BKW **ohne** eigenen Zähler sein kWp-Anteil am Anlagenzähler und
    für ein an Modul-Kinder **abgetretenes** BKW 0 — beides der Wert der Monats-Fakten, hier aus der Regel
    (``soll_monat``; die I4-Sicht ``fakten`` hält Fakten = Regel). Eigenverbrauch = ``bkw_eigenverbrauch_anteil`` auf
    dieser Erzeugung und dem Anlagen-Kontext der Monats-Fakten (dieselbe Formel ist erlaubt — sie ist der SoT,
    ADR-001); nicht bewertbar ⇒ ``None``. Einspeisung = Erzeugung − Eigenverbrauch (die Formen messen keine
    BKW-Einspeisung). Σ Reihe = Kopf; ``juni_erzeugung_quelle`` = gemessen · kwp_anteil · abgetreten."""
    from backend.core.berechnungen import bkw_eigenverbrauch_anteil

    hub = nach.get("bkw_hub") or {}
    kx = hub.get("kontext") or {}
    out: list[Zelle] = []
    von, bis = mx._tagesfenster_dt(mx.TAGE_JUNI[0])[0], mx._tagesfenster_dt(mx.TAGE_JUNI[-1])[1]
    regel_juni = mx.soll_monat(form, mx.TAGE_JUNI)
    for b in (g for g in form.geraete if g.typ == "balkonkraftwerk"):
        d = (hub.get("geraete") or {}).get(b.name)
        if d is None:
            out.append(Zelle(f"bkw_hub:{b.name}", None, "Eintrag je BKW", "rot", "die Route nennt das Gerät nicht"))
            continue
        juni = d["juni"] or {}
        abgetreten = bool(b.zaehler and mx._kinder_von(form, b, mx.TAGE_JUNI[-1]))
        if abgetreten:
            erz_soll, erz_quelle = 0.0, "abgetreten"
        elif not b.zaehler:
            erz_soll, erz_quelle = regel_juni.je_geraet.get(b.name, 0.0), "kwp_anteil"
        elif form.w2:
            erz_soll = mx.zaehler_delta(form, b.sensor_id, von, bis)
        else:
            erz_soll = mx.tagesmenge(b.rate) * len(mx.TAGE_JUNI)
        if b.zaehler and not abgetreten:
            erz_quelle = "gemessen"
        a = bkw_eigenverbrauch_anteil(
            bkw_erzeugung_kwh=erz_soll, bkw_eigenverbrauch_gemessen_kwh=0.0,
            erzeugung_hinter_zaehler_kwh=kx.get("hinter_zaehler"), eigenverbrauch_gesamt_kwh=kx.get("ev_gesamt"),
            hat_zaehlerzeile=bool(kx.get("hat_zaehlerzeile")))
        ev_soll = None if a.quelle == "nicht_bewertbar" else a.kwh
        ev_ist = juni.get("ev") if d["juni"] is not None else 0.0
        einsp_soll = None if ev_soll is None else max(0.0, erz_soll - ev_soll)
        einsp_ist = juni.get("einsp") if d["juni"] is not None else 0.0
        out += [
            _z(f"bkw_hub:{b.name}:juni_erzeugung", juni.get("erzeugung") or 0.0, erz_soll,
               notiz=f"Monats-Fakten ({erz_quelle})"),
            _z(f"bkw_hub:{b.name}:juni_ev", ev_ist, ev_soll, notiz=f"Monats-Fakten-Anteil ({a.quelle})"),
            _z(f"bkw_hub:{b.name}:juni_einspeisung", einsp_ist, einsp_soll, notiz="Erzeugung − Eigenverbrauch"),
            _z(f"bkw_hub:{b.name}:Σreihe=kopf_erzeugung", d["reihe_erzeugung"], d["kopf_erzeugung"], tol=_TOL_KOPF),
            _z(f"bkw_hub:{b.name}:Σreihe=kopf_ev", d["reihe_ev"], d["kopf_ev"], tol=_TOL_KOPF),
            _z(f"bkw_hub:{b.name}:Σreihe=kopf_einspeisung", d["reihe_einsp"], d["kopf_einsp"], tol=_TOL_KOPF),
        ]
        if d["juni"] is not None:
            out.append(Zelle(f"bkw_hub:{b.name}:juni_quelle", juni.get("ev_quelle"), a.quelle,
                             "ok" if juni.get("ev_quelle") == a.quelle else "rot"))
            out.append(Zelle(f"bkw_hub:{b.name}:juni_erzeugung_quelle", juni.get("erz_quelle"), erz_quelle,
                             "ok" if juni.get("erz_quelle") == erz_quelle else "rot"))
    return out


def bewerte(fid: str, weg: str, inv: str, m: mx.Messung) -> list[Zelle]:  # noqa: C901 — eine Tafel, kein Algorithmus
    form = mx.MATRIX_FORMEN[fid]
    # HA-Bauform S4 (E-S4-1): die Soll-Fenster der Kanal-Wege sind Kalendertag und Kalendermonat (`kanal_wege()`).
    juni = mx.soll_monat(form, mx.TAGE_JUNI, weg=weg)
    juli = mx.soll_monat(form, mx.TAGE_JULI, weg=weg)
    e_juni, n_juni = mx.soll_einspeisung(form, 30, weg), mx.soll_netzbezug(30, form)
    e_juli, n_juli = mx.soll_einspeisung(form, 3, weg), mx.soll_netzbezug(3, form)
    z: list[Zelle] = []

    # ── Datenstand: Tag und laufender Monat ──
    if weg in ("HA", "SA"):
        lf = m.laufend[weg]
        tage = mx.TAGE_JUNI + mx.TAGE_JULI
        juli_std = round(sum((m.tage[weg][t.isoformat()]["stunden_pv"] or 0.0) for t in mx.TAGE_JULI), 4)
        if inv == "I1":
            ref = _pv(lf["monat"])
            # Cockpit → Tag: „PV-Anlage" + „Balkonkraftwerk" ist die Erzeugung des Tages.
            z.append(_tage_zellen("tag:cockpit:pv_anlage+bkw", m, weg, tage,
                                  lambda d, t: round((d["tw_pv_anlage"] or 0.0) + (d["tw_bkw"] or 0.0), 4),
                                  lambda t, w=weg: m.tage[w][t.isoformat()]["tw_erzeugung"]))
            z += [_z("laufend:cockpit_jahr", _pv(lf["jahr"]), ref),
                  _z("laufend:jahr_verlauf", _pv(lf["verlauf"]), ref),
                  _z("laufend:jahr_verlauf_segmente", (lf["verlauf"] or {}).get("segmente"), ref)]
        elif inv == "I2":
            z += [_z("laufend:cockpit_monat=Σtage", _pv(lf["monat"]), juli_std),
                  _z("laufend:jahr_verlauf=Σtage", _pv(lf["verlauf"]), juli_std)]
        elif inv == "I3":
            z += [_tage_zellen("tag:stunden", m, weg, tage, lambda d, t: d["stunden_pv"],
                               lambda t: mx.soll_tag(form, t, weg).summe),
                  # HA-Bauform S5b (E-S5-3, §10h 7): `tag:keys` liest den Endpunkt (die Tageskomponenten der Tagesliste,
                  # `miss_tage`) — an einem Kanal-Tag die Kanäle; Soll wie Cockpit → Tag (bis E-S5-2: die gespeicherte
                  # Zeile im Bestands-Fenster, `soll_tag(form, t)`).
                  _tage_zellen("tag:keys", m, weg, tage, lambda d, t: d["summe_keys"],
                               lambda t: mx.soll_tag(form, t, weg).summe),
                  _tage_zellen("tag:cockpit", m, weg, tage, lambda d, t: d["tw_erzeugung"],
                               lambda t: mx.soll_tag(form, t, weg).summe),
                  _z("laufend:cockpit_monat", _pv(lf["monat"]), juli.summe)]
        elif inv == "I4":
            # HA-Bauform E4a-2 (Weg 2, Bauplan §6b): Cockpit → Tag liest im HA-Datenstand die Kanäle — der Tag folgt
            # der Monatsregel P7 auf das Tages-Δ (W2-R2: die Modul-Kinder eines Balkonkraftwerks sind dessen Lücke, am
            # Tag wie im Monat; das BKW trägt keinen Schlüssel). Die gespeicherte Tageszeile (`tag:keys`) schreibt
            # weiter der Bestand (Regel E4) — ihr Soll bleibt `soll_tag`. Seit Nachbau 2 trägt auch SA Kanäle (Patch (a) aus
            # E-S3-4b, a-B: Cockpit → Tag liest dann die Kanäle).
            def soll_kanal_tag(t):
                kanal = weg == "HA" or (mx.SA_KANAELE and weg == "SA")
                return mx.soll_monat(form, (t,), weg=weg) if (kanal and not form.w2) else mx.soll_tag(form, t, weg)

            def _soll(t, g, quelle):
                s = quelle(t)
                return s.je_geraet.get(g.name, 0.0 if (g.name in s.ohne_key or not mx._aktiv(g, t)) else None)

            for g in form.geraete:
                # HA-Bauform S5b (E-S5-3, §10h 7): `tag:keys:<Erzeuger>` liest den Endpunkt (Tagesliste) — Soll wie
                # Cockpit → Tag (`soll_kanal_tag`); bis E-S5-2 die gespeicherte Zeile (`mx.soll_tag(form, t)`).
                z.append(_tage_zellen(f"tag:keys:{g.name}", m, weg, tage,
                                      lambda d, t, g=g: d["keys"].get(g.name, 0.0),
                                      lambda t, g=g: _soll(t, g, soll_kanal_tag)))
                z.append(_tage_zellen(f"tag:cockpit:{g.name}", m, weg, tage,
                                      lambda d, t, g=g: d["tw_erzeuger"].get(g.name, 0.0),
                                      lambda t, g=g: _soll(t, g, soll_kanal_tag)))
            z.append(_tage_zellen("tag:Σkeys=stunden", m, weg, tage, lambda d, t: d["summe_keys"],
                                  lambda t, w=weg: m.tage[w][t.isoformat()]["stunden_pv"]))
            bkw_namen = {g.name for g in form.geraete if g.typ == "balkonkraftwerk"}
            z.append(_tage_zellen("tag:cockpit:pv_anlage", m, weg, tage, lambda d, t: d["tw_pv_anlage"] or 0.0,
                                  lambda t: sum(v for n, v in soll_kanal_tag(t).je_geraet.items()
                                                if n not in bkw_namen)))
            if bkw_namen:
                z.append(_tage_zellen("tag:cockpit:bkw", m, weg, tage, lambda d, t: d["tw_bkw"] or 0.0,
                                      lambda t: sum(v for n, v in soll_kanal_tag(t).je_geraet.items()
                                                    if n in bkw_namen)))
            bkw = next((g for g in form.geraete if g.typ == "balkonkraftwerk"), None)
            if bkw is not None:
                # Die eigene Zeile nennt nur Gemessenes (N-628), und ein im Monat an seine Modul-Kinder
                # abgetretenes BKW keine (N-627, ADR-002/P11 — der Monat tritt ab, auch der laufende).
                abgetreten = bool(mx._kinder_von(form, bkw, mx.TAGE_JULI[-1]))
                eigen = mx.tagesmenge(bkw.rate) * 3 if (bkw.zaehler and not abgetreten) else 0.0
                z.append(_z("laufend:cockpit_monat:bkw_eigen", (lf["monat"] or {}).get("bkw") or 0.0, eigen))
        elif inv == "I5":
            for t in tage:
                d = m.tage[weg][t.isoformat()]
                f = _folge(f"tag:{t.isoformat()}", {"pv": d["tw_erzeugung"], "ev": d["tw_eigenverbrauch"],
                                                    "einsp": d["tw_einspeisung"], "netz": d["tw_netzbezug"],
                                                    "autarkie": d["tw_autarkie"]},
                           mx.soll_einspeisung(form, 1), mx.soll_netzbezug(1, form), volleinspeiser=form.volleinspeiser)
                rot = [x for x in f if x.status == "rot"]
                if rot:
                    z.append(Zelle("tag:cockpit:folge", rot[0].ist, rot[0].soll, "rot", f"erster {t}: {rot[0].sicht}"))
                    break
            else:
                z.append(Zelle("tag:cockpit:folge", "EV/Autarkie je Tag", "folgen der PV", "ok"))
            if form.volleinspeiser:
                # Ein Volleinspeiser verbraucht nichts selbst. Die BILANZ nennt am Schattentag Σ Strings (DC) minus
                # AC-Einspeisung = 0,504 (F2: sie trägt die Wandlungsverluste — `_folge` oben prüft das); in GELD ist es
                # seit N-588 0 (der Abzug, Entscheid W1). Bis 10.10.2026 stand hier `tag:volleinspeiser:ev=0` als rote
                # Zelle mit Ursache N-588 („Bewertung nach dem Umbau").
                z.append(_tage_zellen("tag:volleinspeiser:ev_ersparnis=0", m, weg, tage,
                                      lambda d, t: d["tw_ev_ersparnis"] or 0.0, lambda t: 0.0, tol=0.005))
            if fid in GELD_SICHTEN_FORMEN:
                z.append(_geld_tag(fid, weg, m, tage))
            z += _folge("laufend:cockpit_monat", lf["monat"], e_juli, n_juli, volleinspeiser=form.volleinspeiser)
            z += _folge("laufend:cockpit_jahr", lf["jahr"], e_juli, n_juli, volleinspeiser=form.volleinspeiser)
            z += _folge("laufend:jahr_verlauf", lf["verlauf"], e_juli, n_juli, volleinspeiser=form.volleinspeiser)
        elif inv == "I6":
            leer = [t.isoformat() for t in tage
                    if not m.tage[weg][t.isoformat()]["tz_vorhanden"]
                    or not m.tage[weg][t.isoformat()]["stunden_pv"]
                    or not m.tage[weg][t.isoformat()]["summe_keys"]
                    or not m.tage[weg][t.isoformat()]["tw_erzeugung"]]
            z.append(Zelle("tag:alle_tage_mit_pv", len(leer), 0, "ok" if not leer else "rot",
                           f"ohne PV: {leer[:3]}" if leer else ""))
            werte = {"laufend:cockpit_monat": _pv(lf["monat"]), "laufend:cockpit_jahr": _pv(lf["jahr"]),
                     "laufend:jahr_verlauf": _pv(lf["verlauf"])}
            if any(v for v in werte.values()):
                z += [Zelle(k, v, "> 0", "ok" if v else "rot") for k, v in werte.items()]
        return z

    # ── Schreibweg: abgeschlossener Monat ──
    vor, nach = m.vor[weg], m.nach[weg]
    fk = nach["fakten"] or {}
    if inv == "I1":
        ref = fk.get("pv")
        sichten = {
            "cockpit_monat": _pv(nach["monat"]), "cockpit_uebersicht": _pv(nach["uebersicht"]),
            "cockpit_jahr": _pv(nach["jahr"]), "tabelle": _pv(nach["tabelle"]),
            "jahr_verlauf": _pv(nach["verlauf"]), "jahr_verlauf_segmente": (nach["verlauf"] or {}).get("segmente"),
            "pv_strings_jahr": nach["pv_strings"]["jahr_summe"],
            "pv_strings_gesamtlaufzeit": nach["pv_strings"]["gesamt_summe"],
            "komponenten_verlauf_erzeugung": nach["komp_verlauf"]["erzeugung"],
            "komponenten_verlauf_verwendung": nach["komp_verlauf"]["verwendung"],
            "pdf_monatstabelle": nach["pdf"]["pv"], "pdf_string_vergleich": nach["pdf"]["string_summe"],
            "ha_export": nach["ha_export"]["pv"], "community": nach["community"]["pv"],
        }
        # Die PV-Map des Daten-Checkers führt nur vollständig auflösbare Monate (N42,
        # `daten_checker/_helpers.py::_get_pv_erzeugung_map`): ist der Monat nach der Regel eine
        # Teilsumme, ist ihr Soll „kein Eintrag".
        if juni.vollstaendig:
            sichten["daten_checker"] = nach["checker"]["pv"]
        else:
            z.append(_z("daten_checker:teilsumme_ohne_eintrag", nach["checker"]["pv"], None))
        if "vorschau" in nach and form.gesamt is not None:
            # Die Vorschau nennt den lokalen Gesamtwert nur, wenn ein Anlagenzähler zugeordnet ist.
            sichten["import_vorschau_lokal"] = nach["vorschau"]["pv"]
        z += [_z(k, v, ref, notiz="Referenz: Monats-Fakten") for k, v in sichten.items()]
    elif inv == "I2":
        z += [_z("cockpit_monat:vor=nach", _pv(vor["monat"]), _pv(nach["monat"])),
              _z("jahr_verlauf:vor=nach", _pv(vor["verlauf"]), _pv(nach["verlauf"]), tol=_TOL_TAGE),
              _z("fakten:tageswert=gespeichert", _pv(vor["fakten_tw"]), fk.get("pv"), tol=_TOL_TAGE),
              _z("Σtage_juni=cockpit_monat", _juni_summe_stunden(m, weg), _pv(nach["monat"]), tol=_TOL_TAGE)]
    elif inv == "I3":
        z += [_z("cockpit_monat:vor", _pv(vor["monat"]), juni.summe),
              _z("cockpit_monat:nach", _pv(nach["monat"]), juni.summe),
              _z("fakten", fk.get("pv"), juni.summe),
              # Cockpit → Jahr, Kopf: Juni (abgeschlossen) + Juli (läuft, drei Tage).
              _z("cockpit_jahr:kopf", nach.get("jahr_kopf"), juni.summe + juli.summe, tol=_TOL_TAGE),
              Zelle("fakten:vollstaendig", fk.get("vollstaendig"), juni.vollstaendig,
                    "ok" if fk.get("vollstaendig") == juni.vollstaendig else "rot")]
        if fid in WANDLUNGSVERLUSTE_FORMEN:
            # E4b: die Verluste kommen aus den Kanälen — mit HA (S1/S2) vor UND nach dem Abschluss; S3 trägt den Wert, seit
            # der SA-Datenstand Kanäle hat (Nachbau 2, Patch (a) aus E-S3-4b, a-V; ohne Kanäle liefert der Bestand keinen).
            mit_kanaelen = weg in ("S1", "S2") or (mx.SA_KANAELE and weg == "S3")
            v_soll = mx.soll_wandlungsverluste(form, mx.TAGE_JUNI, weg) if mit_kanaelen else None
            z += [_z("fakten:wandlungsverluste", fk.get("wandlungsverluste"), v_soll),
                  _z("fakten_tw:wandlungsverluste", (vor["fakten_tw"] or {}).get("wandlungsverluste"), v_soll)]
    elif inv == "I4":
        bkws = [g for g in form.geraete if g.typ == "balkonkraftwerk"]
        je = dict(fk.get("je_geraet") or {})
        for b in bkws:   # eine BKW ohne eigenen Wert führt ihren Anteil in `bkw_aus_anlagenwert_kwh`
            if not b.zaehler and fk.get("bkw_anteil"):
                je[b.name] = (je.get(b.name) or 0.0) + fk["bkw_anteil"]
        z += _je_geraet_zellen("fakten", je, juni, form)
        z += _je_geraet_zellen("pv_strings", nach["pv_strings"]["juni_je_geraet"], juni, form)
        z += _je_geraet_zellen("pdf_string_vergleich", nach["pdf"]["string_je_geraet"], juni, form)
        # Tageswert-Rückfall (vor dem Abschluss): die Fakten führen dort keine Werte je Modul, nur
        # die Gruppen Module (`pv_module_kwh`) und Balkonkraftwerk (`bkw_kwh`) — Soll ist die
        # Σ der Tages-Keys nach der Tagesregel (E4: ein BKW-Key trägt den Rest seiner Kinder).
        # Ein im Monat abgetretenes BKW (Kinder aktiv) gibt sein Segment an die Module — die
        # Monatsregel gilt auch hier (Bauplan PV-Achse T4, Zusatz Master: vor = nach dem Abschluss).
        tw = vor["fakten_tw"] or {}
        bkw_namen = {g.name for g in form.geraete if g.typ == "balkonkraftwerk"
                     and not mx._kinder_von(form, g, mx.TAGE_JUNI[-1])}
        soll_bkw = sum(v for t in mx.TAGE_JUNI for n, v in mx.soll_tag(form, t).je_geraet.items() if n in bkw_namen)
        soll_mod = sum(v for t in mx.TAGE_JUNI for n, v in mx.soll_tag(form, t).je_geraet.items() if n not in bkw_namen)
        if form.w2:
            # Weg 2: ein Monat, dessen Kanäle ihn decken, ist EIN Δ über den Monat (W2-R5: die Untergrenze greift
            # einmal je Zeitraum — Σ Tage ≠ Monat in der Aufteilung an Klemmtagen), nicht die Σ der Tage.
            soll_bkw = sum(v for n, v in juni.je_geraet.items() if n in bkw_namen)
            soll_mod = sum(v for n, v in juni.je_geraet.items() if n not in bkw_namen)
        z.append(_z("fakten_tageswert:module", tw.get("pv_module") or 0.0, soll_mod, tol=_TOL_TAGE))
        if any(g.typ == "balkonkraftwerk" for g in form.geraete):
            z.append(_z("fakten_tageswert:bkw", tw.get("bkw") or 0.0, soll_bkw, tol=_TOL_TAGE))
        z.append(_z("fakten:Σgeraete=summe", round(sum(v or 0.0 for v in je.values()), 4), fk.get("pv")))
        z.append(_z("pv_strings:Σgeraete=summe",
                    round(sum(v or 0.0 for v in nach["pv_strings"]["juni_je_geraet"].values()), 4),
                    nach["pv_strings"]["jahr_summe"]))
        for b in bkws:
            eigen = mx.tagesmenge(b.rate) * 30 if (b.zaehler and not mx._kinder_von(form, b, mx.TAGE_JUNI[-1])) else 0.0
            z.append(_z("cockpit_monat:bkw_eigen", (nach["monat"] or {}).get("bkw") or 0.0, eigen))
            z.append(_z("community:bkw_eigen", nach["community"]["bkw"] or 0.0, eigen))
        # N-638: Komponenten → Balkonkraftwerk → Verlauf liest die bewertete Monatsreihe der Route.
        z += _bkw_hub_zellen(form, nach)
    elif inv == "I5":
        z += _folge("cockpit_monat:vor", vor["monat"], e_juni, n_juni, volleinspeiser=form.volleinspeiser)
        z += _folge("jahr_verlauf:vor", vor["verlauf"], e_juni, n_juni, volleinspeiser=form.volleinspeiser)
        for k in ("monat", "uebersicht", "jahr", "tabelle", "verlauf", "pdf", "ha_export", "community"):
            z += _folge(k, nach[k], e_juni, n_juni, volleinspeiser=form.volleinspeiser)
        z.append(_z("ha_export:spez=uebersicht", nach["ha_export"]["spez"], nach["uebersicht"]["spez"], tol=0.15))
        if fid in GELD_SICHTEN_FORMEN:
            z += _geld_sichten(fid, weg, nach)
            z.append(_messpunkt_zelle(fid, weg, nach))
    elif inv == "I6":
        werte = {"vor:cockpit_monat": _pv(vor["monat"]), "vor:jahr_verlauf": _pv(vor["verlauf"]),
                 "vor:fakten_tageswert": _pv(vor["fakten_tw"])}
        werte.update({f"nach:{k}": _pv(nach[k]) for k in
                      ("monat", "fakten", "uebersicht", "jahr", "tabelle", "verlauf", "pdf",
                       "ha_export", "community", "checker")})
        werte["nach:pv_strings"] = nach["pv_strings"]["jahr_summe"]
        if not juni.vollstaendig:
            werte.pop("nach:checker")   # N42: eine Teilsumme hat in der PV-Map keinen Eintrag (I1 prüft das)
        if any(v for v in werte.values()):
            z += [Zelle(k, v, "> 0", "ok" if v else "rot") for k, v in werte.items()]
        if form.n640:
            # N-640 (Frank85): derselbe abgeschlossene Monat nennt in der Monatsleiste (Cockpit → Monat/Jahr,
            # `inkl_ohne_zaehlerzeile` + `inkl_nur_tageswerte`), im Kopf (`get_aktueller_monat`) und in der Tabelle
            # (strenge Liste) EINE PV — welche, entscheidet I1/I3; hier zählt nur, dass es eine ist.
            leiste, kopf, tabelle = _pv(nach["verlauf"]), _pv(nach["monat"]), _pv(nach["tabelle"])
            z += [_z("n640:leiste=kopf", leiste, kopf), _z("n640:leiste=tabelle", leiste, tabelle),
                  _z("n640:kopf=tabelle", kopf, tabelle)]
    return z


# ── Register: rote Zellen gegen HEAD und „Soll unklar" ─────────────────────


@dataclass(frozen=True)
class Mangel:
    sichten: frozenset[str]
    zuordnung: str   # Klartext der Ursache (`URSACHE[…].zuordnung`)
    grund: str
    ursachen: tuple[str, ...]   # Kennungen aus ``ROT`` (für die Zeile „benannte Grenze …")


@dataclass(frozen=True)
class Ursache:
    zuordnung: str
    grund: str


#: Die Ursachen der roten Zellen — Stand nach dem Bau der PV-Achse (Bauplan
#: ``~/.claude/plans/bauplan-pv-achse-regelfehler.md``, T1–T7, 04.10.2026; Bericht
#: ``~/.claude/plans/opus-berichte/PV-ACHSE-BAU.md``). Gegen ``737f476d`` waren es 242 Zellen mit
#: neun Ursachen; geheilt sind N-623 (Tag im Aggregat-Fall), N-624 (Teilzeitraum-Marke), K1/N-625
#: (Leistungs-Summe neben der Zählertabelle), K2/N-626 (Teilsumme), „HA-Bauform (c)" + K3/N-627
#: (der Monat tritt ab), K4/N-629 (Vorschau ohne Modul) und K5/N-628 (BKW-Zeile nur gemessen).
#: Erhebung je Zelle: ``opus-berichte/PV-ACHSE-MATRIX.md`` (vorher) und ``PV-ACHSE-BAU.md`` (nachher).
URSACHE: dict[str, Ursache] = {
    # ── HA-Bauform E4a-2: die neuen Formen nach Weg 2 (Markierung bei NEUEN Formen, Freigabe Master 06.10.2026) ──
    "W2-BESTAND-SPEICHER": Ursache(
        "HA-Bauform S5 (gespeicherte Tages-/Stundenzeilen) — seit S5b (E-S5-3) geheilt; keine Zelle mehr",
        "Seit S5b (E-S5-3) liest die Sicht den Endpunkt; die gespeicherte Zeile trägt an Kanal-Tagen keine Mengen. Bis "
        "E-S5-2 schrieb `aggregate_day` die Tageszeile (`komponenten_kwh`) und die Stundenzeilen nach den Regeln des "
        "Bestandspfads (#406/N-623, Abgleich, Deckel), der Kanal ersetzte sie nur beim Lesen, und `tag:keys`/"
        "`tag:stunden` lasen die Zeilen roh",
    ),
    "W2-SA-BESTAND": Ursache(
        "Lesart 1 (Bauplan §3b) — Standalone ohne Kanäle — seit HA-Bauform S4 E-S4-3 geheilt (Nachbau 2); keine Zelle mehr",
        "Der Standalone-Datenstand der Matrix hatte keine Kanäle (Seed nur `sensor_snapshots`): die Quellenwahl nahm den "
        "Bestand, der Tag rechnete #406/N-623 (Abgleich bzw. kWp-Anteil), nicht Weg 2",
    ),
    "W2-R5-KLEMME": Ursache(
        "Benannte Grenze W2-R5-KLEMME (HA-Bauform S5; N-760 widerlegt, Entscheid Gernot 22.10.2026) — kein Fund",
        "Untergrenze 0 einmal je Zeitraum (W2-Regel 5) — Σ Tage ≠ Monat in PV-Summe und Wandlungsverlusten an Tagen, an "
        "denen der Rest des Anlagenzählers für ein Gerät ohne Kanal klemmt (W2-V Juli: Tag 3 Rest 12,096 − 12,6 < 0 ⇒ 0, "
        "Σ Tage 47,16, Monat 46,656); keine zweite Komposition — Tag und Monat rufen `komponiere_bilanz_zeitraum`; "
        "Entscheid Gernot 22.10.2026 (N-760 widerlegt, benannte Grenze)",
    ),
    "ABSCHLUSS-BESTAND-VS-KANAL-TAGE": Ursache(
        "Benannte Naht S4-R-3c-Klasse (HA-Bauform S5b, E-S5-3, Entscheid Master H-3 → B) — kein Fund",
        "Der gespeicherte Monatsabschluss stammt aus dem Bestand (Σ der gespeicherten Tageszeilen, Rückwärtsfenster, Deckel), "
        "die Tage lesen seit S3/S4 die Kanal-Stunden (Beginn-Raster, Mitternachtsbündel des BKW-Zählers im Folgetag); ein "
        "gespeicherter Abschluss gilt vor gerechneten Werten (Entscheid Gernot) — die Identität Σ Tage = Monat gilt nur für "
        "Monate, die der Kanal rechnet (laufend/ohne Abschluss). Reichweite: jeder vor 4.1.8 abgeschlossene Monat mit "
        "Kanal-Tagen; benannte Naht S4-R-3c-Klasse, kein Fund",
    ),
    "W2-SA-VOR": Ursache(
        "wie „Soll unklar\" SA vor dem Abschluss (N-472/N-121, N-677) — seit N-758 geheilt (17.10.2026); keine Zelle mehr",
        "Cockpit → Monat las die Bilanz-Kanäle eines vergangenen Monats ohne HA nicht (die fünfte Quelle nur im laufenden "
        "Monat, N-472; der Kanal-Ersatz nur auf dem HA-Weg) — Monats-Fakten und Jahr-Verlauf nannten den Juni aus den "
        "Kanälen. Seit N-758 (Konzept R-11/E6) nimmt ein voll gedeckter Kanal-Monat ohne HA-Antwort die fünfte Quelle "
        "(`aktueller_monat._summen_der_tagesebene`, Wahl der Monats-Fakten)",
    ),
}

#: ``Ursache → {(Form, Weg, Invariante): rote Sichten}`` — gemessen, nicht hergeleitet.
ROT: dict[str, dict[tuple[str, str, str], tuple[str, ...]]] = {
    # 'SAMMELIMPORT' (24 Zellen F01/F04/F05/F09a-G/F09b-G/F12/W2-L auf S2) — GEHEILT mit HA-Bauform E4b Teil A
    # (06.10.2026): der Sammelimport speichert den Anlagen-PV-Zähler als Anlagenwert wie „Aus HA laden" (N-622).
    # 'N-588' (W2-V HA I5 `tag:volleinspeiser:ev=0`) — GEHEILT mit N-588 (10.10.2026): die Bilanz trägt die Verluste
    # (F2, geprüft von `_folge`), die Geld-Zelle `tag:volleinspeiser:ev_ersparnis=0` ist grün.
    # W2-BESTAND-SPEICHER: seit HA-Bauform S5b (E-S5-3, §10h 7, S5-E5 a) geheilt — die acht Zellen W2-V/W2-L HA/SA I3/I4
    # grün: seit S5b (E-S5-3) liest die Sicht den Endpunkt (`tag:keys`/`tag:keys:<Erzeuger>` die Tageskomponenten der
    # Tagesliste, `tag:stunden` Σ `/stunden`); die gespeicherte Zeile trägt an Kanal-Tagen keine Mengen. Keine Zelle mehr.
    'W2-BESTAND-SPEICHER': {},
    # HA-Bauform S5b (E-S5-3, Entscheid Master H-3 → B, 19.10.2026): der gespeicherte Juni-Abschluss (Bestand) gegen Σ der
    # Juni-Tage am Endpunkt (Kanal-Stunden; Σ `tage-werte` W2-L 639,0, W2-V 471,6 nachgerechnet) — benannte Naht, kein Fund.
    # HA-Bauform S5 (N-760, Entscheid Gernot 22.10.2026): als Verdacht registriert (E-S5-3 H-4), in E-S5-4 analysiert und
    # widerlegt — Tag und Monat komponieren mit derselben Funktion, die Differenz ist die Klemme je Zeitraum (W2-R5).
    'W2-R5-KLEMME': {
        ('W2-V', 'HA', 'I2'): ('laufend:cockpit_monat=Σtage', 'laufend:jahr_verlauf=Σtage'),
        ('W2-V', 'SA', 'I2'): ('laufend:cockpit_monat=Σtage', 'laufend:jahr_verlauf=Σtage'),
    },
    'ABSCHLUSS-BESTAND-VS-KANAL-TAGE': {
        ('W2-V', 'S1', 'I2'): ('Σtage_juni=cockpit_monat',),
        ('W2-V', 'S2', 'I2'): ('Σtage_juni=cockpit_monat',),
        ('W2-V', 'S3', 'I2'): ('Σtage_juni=cockpit_monat',),
        ('W2-L', 'S1', 'I2'): ('Σtage_juni=cockpit_monat',),
        ('W2-L', 'S2', 'I2'): ('Σtage_juni=cockpit_monat',),
        ('W2-L', 'S3', 'I2'): ('Σtage_juni=cockpit_monat',),
    },
    # W2-SA-BESTAND: seit HA-Bauform S4 E-S4-3 geheilt (Nachbau 2) — `W2-L-S3-I4` grün, die Tages-Sichten der vier SA-Zellen
    # grün; deren gespeicherte Zeilen stehen oben unter W2-BESTAND-SPEICHER. Keine Zelle mehr.
    'W2-SA-BESTAND': {},
    # W2-SA-VOR: seit N-758 geheilt (17.10.2026) — die acht Zellen W2-V/W2-L S3 I2/I3/I5/I6 grün. Keine Zelle mehr.
    'W2-SA-VOR': {},
}


def _baue_bekannt() -> dict[tuple[str, str, str], Mangel]:
    """Je Zelle die Vereinigung der roten Sichten aller Ursachen, die sie treffen."""
    sichten: dict[tuple[str, str, str], set[str]] = {}
    kennungen: dict[tuple[str, str, str], list[str]] = {}
    for kennung, zellen in ROT.items():
        for zelle, rote in zellen.items():
            sichten.setdefault(zelle, set()).update(rote)
            kennungen.setdefault(zelle, []).append(kennung)
    return {
        zelle: Mangel(
            frozenset(sichten[zelle]),
            " + ".join(URSACHE[k].zuordnung for k in kennungen[zelle]),
            " ‖ ".join(URSACHE[k].grund for k in kennungen[zelle]),
            tuple(kennungen[zelle]),
        )
        for zelle in sichten
    }


#: ``(Form, Weg, Invariante) → Mangel``.
BEKANNT: dict[tuple[str, str, str], Mangel] = _baue_bekannt()

#: ``(Form, Weg, Invariante, Sicht) → Grund``: die Regel legt das Soll dieser Sicht nicht fest.
SOLL_UNKLAR: dict[tuple[str, str, str, str], str] = {}

# N-758 (17.10.2026, Konzept R-11/E6, Freigabe Master): die S3-Vor-Regel `_U_SA_VOR` (N-472/N-677 — ohne HA hatte ein
# vergangener Monat vor dem Abschluss in Cockpit → Monat keine PV, 29 Formen × I2/I3/I5/I6 als „Soll unklar" mit Haltewert)
# ist entfallen: ein voll gedeckter Kanal-Monat trägt die Sicht wie die Monats-Fakten, sie hat das Soll der normalen Regel
# (vorher gemessen alt/neu/Fakten: `~/claude/eedc-werkzeug-daten/ha-bauform-werkzeug/fund-n758/haltewerte_alt_neu.md`, 0 rot).
# N-640 Variante 1 (Frank85): Soll seit dem Entscheid Master 08.10.2026 wie Variante 2 — 540 in allen Sichten, der
# kWp-Anteil des BKW an den Tagen ist keine zweite Quelle (Bauplan §6b W2-R2, `monats_fakten/bau.py`). Keine Markierung.
# N-588 (10.10.2026): die 24 Geld-Sichten von F13a haben ein Soll (`_geld_sichten`) — `_U_N588` ist entfallen; mit
# N-647 (B7) auch das CO₂ der ROI-Zeile (`_U_N647` und seine 21 Haltewerte sind entfallen).
# N-638 (Option b, 07.10.2026) hatte die Hub-Sicht `bkw_hub:*` für zwei Formklassen ohne Soll gelassen (BKW ohne eigenen
# Zähler, an Modul-Kinder abgetretenes BKW). Seit K4 (N-664/N-671, Entscheid Gernot 10.10.2026: „BKW-Hub sollte mit den
# anderen Hubs verfahren") ist das Soll der Wert der Monats-Fakten (`_bkw_hub_zellen`); `_U_BKW_HUB_OHNE_ZAEHLER`,
# `_U_BKW_HUB_ABGETRETEN` und ihre 126 Haltewerte sind entfallen.
# „Soll unklar 2" (BKW-Zeile im laufenden Monat bei Modul-Kindern) ist seit dem Bau der PV-Achse
# (Bauplan T4, 04.10.2026) festes Soll 0: der Monat tritt ab, auch der laufende (N-627) — in `bewerte`.


WEGE = ("HA", "S1", "S2", "SA", "S3")
INVARIANTEN = ("I1", "I2", "I3", "I4", "I5", "I6")


def _zellen_params():
    for fid in mx.MATRIX_FORMEN:
        for weg in WEGE:
            for inv in INVARIANTEN:
                yield pytest.param(fid, weg, inv, id=f"{fid}-{weg}-{inv}")


def _rot(fid, weg, inv, zellen: list[Zelle]) -> dict[str, Zelle]:
    out = {}
    for x in zellen:
        if (fid, weg, inv, x.sicht) in SOLL_UNKLAR:
            continue
        if x.status == "rot":
            out[x.sicht] = x
    return out


def _bericht(zellen) -> str:
    return "\n".join(f"  {x.sicht}: ist {x.ist} · soll {x.soll} {('· ' + x.notiz) if x.notiz else ''}"
                     for x in zellen.values())


@pytest.mark.parametrize("fid,weg,inv", list(_zellen_params()))
async def test_zelle(fid, weg, inv, _matrix_ordner):
    """Grün, wenn die roten Sichten der Zelle **exakt** dem Register entsprechen — keine (der Normalfall) oder
    genau die einer benannten Grenze (dann eine Zeile „benannte Grenze <Ursache>" in der Ausgabe). Rot bei jeder
    Abweichung: „neu rot" (eine weitere Sicht kippt) oder „geheilt (Markierung entfernen)" (Register zu streichen)."""
    m = await _messung(fid, _teil(weg), _matrix_ordner)
    zellen = bewerte(fid, weg, inv, m)
    assert zellen, "Eine Zelle ohne Prüfung misst nichts."
    rot = _rot(fid, weg, inv, zellen)
    mangel = BEKANNT.get((fid, weg, inv))
    erwartet = mangel.sichten if mangel else frozenset()
    if set(rot) != set(erwartet):
        geheilt = sorted(erwartet - set(rot))
        neu = sorted(set(rot) - erwartet)
        raise AssertionError(
            f"{fid} {weg} {inv}: rote Sichten weichen vom Register ab.\n"
            f" neu rot: {neu}\n geheilt (Markierung entfernen): {geheilt}\n" + _bericht(rot)
        )
    if rot:
        print(f"benannte Grenze {' + '.join(mangel.ursachen)}: {fid} {weg} {inv} — rote Sichten exakt wie im "
              f"Register ({mangel.zuordnung})\n" + _bericht(rot))


async def test_soll_unklar_ist_noch_eine_messung(_matrix_ordner):
    """Jede „Soll unklar"-Sicht muss es in ihrer Zelle noch geben — sonst ist der Eintrag tot.

    Leer = kein Soll-unklar-Eintrag, das ist der Zielzustand (seit N-758, 17.10.2026); die Probe ist dann grün. Bis zum
    24.10.2026 war sie über ``SOLL_UNKLAR`` parametrisiert und meldete bei leerer Liste «got empty parameter set» als Skip."""
    tot = []
    for schluessel in sorted(SOLL_UNKLAR):
        fid, weg, inv, sicht = schluessel
        m = await _messung(fid, _teil(weg), _matrix_ordner)
        if sicht not in {x.sicht for x in bewerte(fid, weg, inv, m)}:
            tot.append(schluessel)
    assert not tot, f"„Soll unklar“-Einträge messen nichts mehr: {tot}"


def _haltewert_gleich(ist, gehalten) -> bool:
    if ist is None or gehalten is None:
        return ist is None and gehalten is None
    return abs(float(ist) - float(gehalten)) <= 1e-6


async def test_soll_unklar_haltewert(_matrix_ordner):
    """Haltewert (HA-Bauform E0): jede „Soll unklar"-Sicht misst, was am 05.10.2026 gemessen wurde
    (``matrix_haltewerte.PV_HALTEWERTE``) — der Umbau ändert sie nicht still. Kein Soll, ein Festwert.

    Leer = kein Soll-unklar-Eintrag, das ist der Zielzustand; die Probe ist dann grün (bis 24.10.2026 ein Skip
    «got empty parameter set», wie ``test_soll_unklar_ist_noch_eine_messung``)."""
    ohne = [k for k in sorted(SOLL_UNKLAR) if k not in PV_HALTEWERTE]
    assert not ohne, f"„Soll unklar“ ohne Haltewert: {ohne}"
    abweichend = []
    for schluessel in sorted(SOLL_UNKLAR):
        fid, weg, inv, sicht = schluessel
        m = await _messung(fid, _teil(weg), _matrix_ordner)
        ist = {x.sicht: x.ist for x in bewerte(fid, weg, inv, m)}.get(sicht)
        if not _haltewert_gleich(ist, PV_HALTEWERTE[schluessel]):
            abweichend.append(f"{schluessel}: gemessen {ist}, festgehalten {PV_HALTEWERTE[schluessel]}")
    assert not abweichend, "\n".join(abweichend)


def test_haltewerte_nur_fuer_soll_unklar():
    """Jeder Haltewert gehört zu einer „Soll unklar"-Sicht — fällt sie heraus, fällt ihr Haltewert mit."""
    assert set(PV_HALTEWERTE) == set(SOLL_UNKLAR), sorted(set(PV_HALTEWERTE) ^ set(SOLL_UNKLAR))


def test_register_zeigt_nur_auf_bestehende_zellen():
    zellen = {(f, w, i) for f in mx.MATRIX_FORMEN for w in WEGE for i in INVARIANTEN}
    assert set(BEKANNT) <= zellen
    assert {k[:3] for k in SOLL_UNKLAR} <= zellen
