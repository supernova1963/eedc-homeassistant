"""Daten-Checker: evcc-Pool-Pflege-Mismatch-Warnung (Wallbox/EAuto-Konzept Phase 2a).

⚑ **Umgestellt mit N-555 Stufe 2 (26.09.2026, Konzept Heimladung/Fahrverbrauch 7.2,
Regel 7).** Die Prüfung meldet nicht mehr „Wallbox und E-Auto tragen beide Heimladung"
(INFO/WARNING „Pflege-Konflikt") — nach Regel 2 ist das der Normalfall: ein Auto mit
eigener Messung trägt sie, die Wallbox den Rest. Sie meldet jetzt, gerichtet, wenn die
Autos zusammen **mehr** geladen haben als die Wallbox gemessen hat (Toleranz max(10 kWh,
10 %)), und den fehlenden Heimladewert am Dienstwagen (E7). Substanz dieser Datei
gehalten: kein Fehlalarm bei nur einer Seite, bei Krümeln, bei gleich großen Werten; ein
echter Widerspruch (#262, Streudaten am Auto) wird gemeldet. Die neuen Fälle stehen in
`test_n555_stufe2_messung_je_auto.py` §S2-6.

Trigger: junky84 #262 hatte ~3.300 kWh Streudaten auf der E-Auto-Investition
zusätzlich zur korrekten Wallbox-Pflege. Seit Phase 2a wählen die Read-Sites
die Quelle strukturell (`get_emob_heimladung_canonical`) und die Migration
konsolidiert in den Wallbox-Slot; was nicht verlustfrei auflösbar ist, bleibt
als Doppel-Pflege stehen. Diese Diagnose erkennt das Pflege-Muster und lenkt
den Anwender auf eine bewusste Entscheidung.

Tests sichern:
- Kein Eintrag wenn nur eine Quelle gepflegt (Normalfall).
- Kein Eintrag bei Krümel-Pflege (eine Quelle dominant, andere < 10 kWh).
- Kein Eintrag bei einmaliger Doppel-Pflege (< 3 Monate).
- INFO bei ≥ 3 doppelten Monaten mit ähnlichen Heimladungs-Summen.
- WARNING wenn zusätzlich PV-Inkonsistenz (> 10 % Differenz).
- `ist_dienstlich`-Filter greift ([[feedback_dienstwagen_alle_checks]]).
"""

from __future__ import annotations

from datetime import date

from backend.models import (
    Anlage,
    Investition,
    InvestitionMonatsdaten,
)
from backend.services.daten_checker import (
    CheckKategorie,
    CheckSeverity,
    DatenChecker,
)
from backend.tests import factories


# ── Helper ──────────────────────────────────────────────────────────────────

async def _seed_anlage(db) -> Anlage:
    return await factories.anlage(db, standort_land="DE")


async def _add_inv(
    db, anlage_id: int, typ: str, *,
    parameter: dict | None = None,
) -> Investition:
    inv = Investition(
        anlage_id=anlage_id,
        typ=typ,
        bezeichnung=f"Test-{typ}",
        anschaffungsdatum=date(2024, 1, 1),
        parameter=parameter or {},
    )
    db.add(inv)
    await db.flush()
    return inv


async def _add_monat(
    db, inv_id: int, jahr: int, monat: int,
    *, ladung_kwh: float, ladung_pv_kwh: float = 0.0,
) -> None:
    db.add(InvestitionMonatsdaten(
        investition_id=inv_id, jahr=jahr, monat=monat,
        verbrauch_daten={
            "ladung_kwh": ladung_kwh,
            "ladung_pv_kwh": ladung_pv_kwh,
        },
    ))


async def _run_check(db, anlage: Anlage):
    """Liest die Anlage frisch (mit Investitionen + Monatsdaten) und ruft die
    Check-Methode direkt. Umgeht den vollen `check_anlage`-Pfad, damit der
    Test nicht von anderen Checks abhängt."""
    from sqlalchemy import select
    from sqlalchemy.orm import selectinload

    result = await db.execute(
        select(Anlage)
        .options(selectinload(Anlage.investitionen).selectinload(Investition.monatsdaten))
        .where(Anlage.id == anlage.id)
    )
    geladen = result.scalar_one()
    checker = DatenChecker(db)
    return checker._check_emob_pool_pflege(geladen)


def _letzte_n_monate(n: int) -> list[tuple[int, int]]:
    """Erzeugt die letzten N (jahr, monat)-Tupel — passt zum Fenster der Check-Logik."""
    heute = date.today()
    out: list[tuple[int, int]] = []
    for offset in range(n):
        jahr = heute.year + ((heute.month - 1 - offset) // 12)
        monat = ((heute.month - 1 - offset) % 12) + 1
        out.append((jahr, monat))
    return out


# ── Tests ───────────────────────────────────────────────────────────────────


async def test_nur_wallbox_kein_eintrag(db):
    """Anwender pflegt nur Wallbox — kein Pflege-Konflikt möglich."""
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    for j, m in _letzte_n_monate(6):
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_nur_eauto_kein_eintrag(db):
    """Anwender pflegt nur E-Auto — kein Pflege-Konflikt möglich."""
    anlage = await _seed_anlage(db)
    ea = await _add_inv(db, anlage.id, "e-auto")
    for j, m in _letzte_n_monate(6):
        await _add_monat(db, ea.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_kruemel_pflege_kein_eintrag(db):
    """WB dominant, EA mit Krümeln (< 10 kWh/Monat) → kein Konflikt.

    Das passiert typisch wenn evcc-Vehicle-Topics nur sporadisch gepflegt
    werden — die Wallbox ist klar die Quelle, kein Fehlalarm.
    """
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    ea = await _add_inv(db, anlage.id, "e-auto")
    for j, m in _letzte_n_monate(6):
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
        await _add_monat(db, ea.id, j, m, ladung_kwh=5.0, ladung_pv_kwh=3.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_einmaliger_doppelmonat_kein_eintrag(db):
    """Eine Monatslücke (Doppel-Pflege nur in 1 Monat) → kein Befund.

    ⚑ N-555 Stufe 2: der Grund ist jetzt ein anderer — die Autos übersteigen die Wallbox
    nicht (Regel 7 ist gerichtet); die frühere Schwelle `EMOB_POOL_MINDEST_MONATE` gibt es
    nicht mehr, ein einzelner Monat mit echtem Überschuss wird gemeldet (§S2-6).
    """
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    ea = await _add_inv(db, anlage.id, "e-auto")
    monate = _letzte_n_monate(6)
    # Nur im ersten Monat Doppel-Pflege.
    await _add_monat(db, wb.id, *monate[0], ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await _add_monat(db, ea.id, *monate[0], ladung_kwh=200.0, ladung_pv_kwh=150.0)
    for j, m in monate[1:]:
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_drei_doppelmonate_konsistent_info(db):
    """≥ 3 Monate Doppel-Pflege mit übereinstimmenden Werten → **kein** Befund mehr.

    ⚑ N-555 Stufe 2 (Konzept Regel 7, „Entfällt"): hier stand eine INFO „die Wallbox ist
    die Quelle". Nach Regel 2 trägt das Auto seine Messung, die Wallbox den Rest (hier 0) —
    kein Widerspruch, nichts zu melden. Name bleibt, damit die Historie auffindbar ist.
    """
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    ea = await _add_inv(db, anlage.id, "e-auto")
    for j, m in _letzte_n_monate(6):
        # Identische Werte: User pflegt dieselben Zahlen doppelt → INFO, kein
        # echter Konflikt, nur Effizienz-Hinweis.
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
        await _add_monat(db, ea.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_pv_inkonsistenz_warning(db):
    """Echter Widerspruch am Auto → WARNING.

    ⚑ N-555 Stufe 2 (Konzept Regel 7): hier stand „PV-Anteile von Wallbox und Auto weichen
    > 10 % ab" — nach Regel 2 misst das Auto seine eigene Ladung, verschiedene PV-Anteile
    sind kein Widerspruch. Der #262-Fall (Streudaten am Auto) ist jetzt gerichtet: die
    Messungen der Autos (300 kWh) übersteigen die Wallbox (200 kWh) um mehr als die
    Toleranz max(10 kWh, 10 %).
    """
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    ea = await _add_inv(db, anlage.id, "e-auto")
    for j, m in _letzte_n_monate(6):
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=160.0)
        db.add(InvestitionMonatsdaten(
            investition_id=ea.id, jahr=j, monat=m,
            verbrauch_daten={"ladung_pv_kwh": 100.0, "ladung_netz_kwh": 200.0},
        ))
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert len(ergebnisse) == 1
    e = ergebnisse[0]
    assert e.kategorie == CheckKategorie.EMOB_POOL_PFLEGE.value
    assert e.schwere == CheckSeverity.WARNING.value
    assert "mehr" in e.meldung


async def test_dienstwagen_wird_ignoriert(db):
    """Dienstwagen mit Heimladung unter der Wallbox → kein Befund.

    ⚑ N-555 Stufe 2: der Dienstwagen zählt jetzt MIT (seine Messung fehlt im Rest der
    Wallbox, Regel 3) — hier übersteigt er die Wallbox nicht („Heim: PV" 150 < 200; der
    alte Gesamtwert 200 ohne Herkunft ist keine Messung), und er hat eine Messung, also
    auch kein Hinweis E7.
    """
    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    ea = await _add_inv(
        db, anlage.id, "e-auto",
        parameter={"ist_dienstlich": True},  # dienstlich → raus
    )
    for j, m in _letzte_n_monate(6):
        await _add_monat(db, wb.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
        await _add_monat(db, ea.id, j, m, ladung_kwh=200.0, ladung_pv_kwh=150.0)
    await db.commit()

    ergebnisse = await _run_check(db, anlage)
    assert ergebnisse == []


async def test_n873_eauto_km_oder_ladung_fehlt(db, monkeypatch):
    """N-873 (Issue #453, R5): ein privates E-Auto mit Ladung ohne km (Gäste-Auto, auch nur Extern) bzw. mit km ohne jede
    Energiemenge ⇒ INFO je Auto, Sprung in den jüngsten Monat ans fehlende Feld. Der Dienstwagen bleibt draußen, der
    laufende Monat zählt nicht. Dieselbe Lage trägt die Anlagen-Zahl kWh/100 km (35,7 statt 37,5) und den Nachweis,
    dass der Lauf die Monats-Fakten einmal lädt. Gegenprobe: mit einem späteren «heute» zählt der Monat mit."""
    from backend.services import monats_fakten as mf_modul
    from backend.services.monats_fakten import eauto_effizienz_des_fakts, lade_monats_fakten

    anlage = await _seed_anlage(db)
    wb = await _add_inv(db, anlage.id, "wallbox")
    id4 = await factories.investition(db, anlage.id, "e-auto", bezeichnung="VW ID.4")
    gast = await factories.investition(db, anlage.id, "e-auto", bezeichnung="Gäste-E-Auto")
    zweit = await factories.investition(db, anlage.id, "e-auto", bezeichnung="Zweitwagen")
    dienst = await factories.investition(db, anlage.id, "e-auto", bezeichnung="Dienstwagen",
                                         parameter={"ist_dienstlich": True})
    zeilen = {
        (2025, 9): {wb: {"ladung_kwh": 126.0}, id4: {"ladung_pv_kwh": 60.0, "ladung_netz_kwh": 60.0, "km_gefahren": 336.0},
                    gast: {"ladung_pv_kwh": 3.0, "ladung_netz_kwh": 3.0}, dienst: {"ladung_pv_kwh": 10.0}},
        (2025, 10): {wb: {"ladung_kwh": 120.0}, id4: {"ladung_pv_kwh": 60.0, "ladung_netz_kwh": 60.0, "km_gefahren": 336.0},
                     gast: {"ladung_extern_kwh": 30.0}, zweit: {"km_gefahren": 164.0}},
        (2025, 11): {wb: {"ladung_kwh": 6.0}, gast: {"ladung_pv_kwh": 3.0, "ladung_netz_kwh": 3.0}},
    }
    for (j, m), je_inv in zeilen.items():
        await factories.monatsdaten(db, anlage.id, j, m)
        for inv, daten in je_inv.items():
            await factories.imd(db, inv.id, j, m, daten)
    await db.commit()

    fakten = {(f.jahr, f.monat): f for f in await lade_monats_fakten(db, anlage.id)}
    for jm in ((2025, 9), (2025, 10)):  # Melder: 37,5 über die Anlagen-Summen, richtig 35,7 (nur das ID.4 hat beides)
        eff = eauto_effizienz_des_fakts(fakten[jm].emob)
        assert (round(eff.wert, 1), eff.quelle, eff.km) == (35.7, "ladung", 336.0), jm

    from sqlalchemy import select
    from sqlalchemy.orm import selectinload
    geladen = (await db.execute(
        select(Anlage).options(selectinload(Anlage.investitionen).selectinload(Investition.monatsdaten))
        .where(Anlage.id == anlage.id))).scalar_one()
    aufrufe = []
    echt = mf_modul.lade_monats_fakten

    async def zaehlend(*a, **k):
        aufrufe.append(1)
        return await echt(*a, **k)

    monkeypatch.setattr(mf_modul, "lade_monats_fakten", zaehlend)
    checker = DatenChecker(db)
    erg = await checker._check_eauto_km_oder_ladung_fehlt(geladen, heute=date(2025, 11, 15))
    await checker._get_pv_erzeugung_map(geladen)
    assert len(aufrufe) == 1
    assert {e.schwere for e in erg} == {CheckSeverity.INFO.value}
    assert {e.code for e in erg} == {"eauto_km_oder_ladung_fehlt"}
    je_auto = {e.ziel.params["geraet"]: e for e in erg}
    assert set(je_auto) == {gast.id, zweit.id}
    assert je_auto[gast.id].ziel.params == {"erfassen": "2025-10", "geraet": gast.id, "feld": "km_gefahren"}
    assert "In 2 Monaten (09/2025, 10/2025)" in je_auto[gast.id].details
    assert je_auto[gast.id].meldung == "E-Auto „Gäste-E-Auto“ hat geladen, aber keine Kilometer"
    assert je_auto[zweit.id].ziel.params == {"erfassen": "2025-10", "geraet": zweit.id, "feld": "ladung_kwh"}
    assert je_auto[zweit.id].meldung == "E-Auto „Zweitwagen“ ist gefahren, aber ohne Ladung"
    # Gegenprobe: ab Dezember ist der November abgeschlossen und zählt mit.
    spaeter = await checker._check_eauto_km_oder_ladung_fehlt(geladen, heute=date(2025, 12, 1))
    gast_spaeter = next(e for e in spaeter if e.ziel.params["geraet"] == gast.id)
    assert "In 3 Monaten (09/2025, 10/2025, 11/2025)" in gast_spaeter.details
    # Stufe 2a (E-15, E-16, E-19 Satz 3): dasselbe Auto als Plug-in-Hybrid ohne erfasste km bzw. als Gastfahrzeug —
    # kein Befund mehr, der Zweitwagen bleibt (Gegenprobe oben: als Elektroauto meldet es der Checker).
    from sqlalchemy.orm.attributes import flag_modified
    for art in ("plug_in_hybrid", "gastfahrzeug"):
        gast.parameter = {"fahrzeugart": art}
        flag_modified(gast, "parameter")
        await db.commit()
        # ein neuer Checker: der Lauf merkt sich die Monats-Fakten (oben: ein Aufruf)
        erg_art = await DatenChecker(db)._check_eauto_km_oder_ladung_fehlt(geladen, heute=date(2025, 11, 15))
        assert {e.ziel.params["geraet"] for e in erg_art} == {zweit.id}, art
