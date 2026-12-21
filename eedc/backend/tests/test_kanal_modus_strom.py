"""Abgeleiteter Kanal „Strom je Betriebsart" der Wärmepumpe (HA-Bauform E4d, Bauplan §8a, Auftrag Punkt 1 und 5).

* **Die Regel der Stunde** (``modus_split.modus_strom_der_stunde``): Menge × Anteil je Betriebsart, Rest = was keinen
  Anteil einer erfassten Betriebsart trägt; Σ = Menge, nichts hochgerechnet.
* **Gleich der Bestands-Faltung auf denselben Stunden** (Auftrag Punkt 5): ``falte_modus_split_tag`` legt die Menge der
  Stunde auf ihren Gewinner. Mit Anteil 1,0 je Stunde (eine Betriebsart je Stunde) sind beide Wege dieselbe Zahl —
  Toleranz 1e-9 (reine Gleitkomma-Reihenfolge). In einer Wechselstunde teilt der Kanal nach Verweildauer, der Bestand
  gibt alles dem länger gelaufenen: Abweichung je Betriebsart höchstens die Menge der Wechselstunden.
* **Die Menge der Stunde** ist K3 (``wp_strom_aufteilung``) auf die Δ der Strom-Kanäle; eine Zählerlücke hat keine
  Betriebsart-Aussage (Rest), und ohne die Zeile eines Gesamtzählers trägt die Stunde nichts (seine nächste Zeile).
* **Der Schreiber** am Datenstand der Achsen-Matrix (M05: Gesamtstrom + Wärmezähler + Etikett; M06: Klima mit
  gemessenen Betriebsart-Zählern; HA-Langzeitstatistik im Recorder-Schema, Spiegel, Mitschrift aus ``aggregate_day``):
  Σ der Kanäle = Strom, die Ankerstunde, der Mitschrift-Verzug, die zwei Einstiege, Neuaufbau bitgleich, Beginn mit dem
  laufenden Monat; seit N-845 (7.12.2026) bekommt auch ein Gerät mit gemessenen Betriebsart-Zählern den Kanal (K2 im
  Schreiber gefallen) — welche Betriebsart ein Zähler ersetzt, entscheidet der Leser.
* **Der WP-Leser, N-845** (rein, ohne Welt): Bedarf-Regel F8 (der abgeleitete Kanal eines Geräts mit Zähler ist nie
  Bedingung der Wahl) und F5 (ein Betriebsart-Zähler ganz nach seiner Grenze «Keine» mit «bleiben» gehört nicht in die Zeile).

Schwesterdateien: test_kanal_abgeleitet.py (Vorbild E4c), test_kanal_wp_leser.py, test_kanal_wp_gleichheit.py,
test_achsen_matrix.py (die Zellen als Richter).
"""

from __future__ import annotations

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
from sqlalchemy import and_, delete, select, text

from backend.core.berechnungen.modus_split import (
    MODUS_STROM_ERFASST,
    ModusStunde,
    falte_modus_split_tag,
    modus_strom_der_stunde,
)
from backend.tests import achsen_matrix as am
from backend.tests import kanal_bilanz_gleichheit as kg
from backend.tests import pv_achse_matrix as mx

TOL = 1e-9


# ── Die Regel der Stunde (rein) ─────────────────────────────────────────────


def test_regel_der_stunde_anteil_menge_und_rest():
    je, rest = modus_strom_der_stunde(0.6, {"heizen": 0.5, "warmwasser": 0.25, "aus": 0.25})
    assert je["heizen"] == pytest.approx(0.3) and je["warmwasser"] == pytest.approx(0.15)
    assert rest == pytest.approx(0.15)                       # `aus` hat keine Menge — Rest
    assert sum(je.values()) + rest == pytest.approx(0.6)
    # keine Mitschrift ⇒ alles Rest; Zählerlücke ⇒ alles Rest; nichts wird hochgerechnet
    assert modus_strom_der_stunde(0.6, None) == ({m: 0.0 for m in MODUS_STROM_ERFASST}, 0.6)
    assert modus_strom_der_stunde(0.6, {"heizen": 1.0}, stunde_eindeutig=False)[1] == 0.6
    je, rest = modus_strom_der_stunde(0.6, {"heizen": 0.5})        # halbe Stunde gesehen
    assert je["heizen"] == pytest.approx(0.3) and rest == pytest.approx(0.3)
    # Lüften/Entfeuchten werden erfasst (Konzept §5.4)
    je, _ = modus_strom_der_stunde(1.0, {"lueften": 0.5, "entfeuchten": 0.5})
    assert (je["lueften"], je["entfeuchten"]) == (0.5, 0.5)


def _gleiche_stunden():
    """Ein Tag wie die Matrix-Form M05: 0,3 kWh je Stunde, 06:00–08:00 Warmwasser, sonst Heizen; 03:00 ohne Signal."""
    out = []
    for h in range(24):
        modus = None if h == 3 else ("warmwasser" if 6 <= h < 8 else "heizen")
        out.append((0.3 + 0.01 * h, modus))
    return out


def test_ableitung_je_stunde_gleich_der_bestands_faltung_auf_denselben_stunden():
    """Auftrag Punkt 5: dieselben Stunden (Menge, Modus) durch beide Wege — eine Betriebsart je Stunde ⇒ gleich."""
    stunden = _gleiche_stunden()
    bestand = falte_modus_split_tag([ModusStunde(kwh=k, modus=m) for k, m in stunden])
    kanal = {m: 0.0 for m in MODUS_STROM_ERFASST}
    rest = abdeckung = 0.0
    for k, m in stunden:
        je, r = modus_strom_der_stunde(k, {m: 1.0} if m else None)
        for mm, v in je.items():
            kanal[mm] += v
        rest += r
        abdeckung += 1.0 if m else 0.0
    for m in ("heizen", "warmwasser", "kuehlen"):
        assert abs(kanal[m] - bestand.teilmenge_kwh(m)) <= TOL, m
    assert abdeckung == bestand.abdeckung_h
    assert abs(sum(kanal.values()) + rest - bestand.bezug_kwh) <= TOL


def test_wechselstunde_weicht_hoechstens_um_die_menge_der_stunde_ab():
    """Eine Stunde mit 40 min Heizen und 20 min Warmwasser: der Bestand gibt dem Gewinner alles, der Kanal teilt."""
    bestand = falte_modus_split_tag([ModusStunde(kwh=0.9, modus="heizen")])
    je, _rest = modus_strom_der_stunde(0.9, {"heizen": 2 / 3, "warmwasser": 1 / 3})
    assert je["heizen"] == pytest.approx(0.6) and je["warmwasser"] == pytest.approx(0.3)
    for m in ("heizen", "warmwasser"):
        assert abs(je[m] - bestand.teilmenge_kwh(m)) <= 0.9


# ── Die Menge der Stunde (K3) ───────────────────────────────────────────────


def _w(change, spanne=3600):
    return SimpleNamespace(change=change, spanne=spanne)


def test_menge_der_stunde_ist_k3():
    from backend.services.kanal.modus_strom import menge_der_stunde

    # Gesamtzähler ist die Menge (K1), die Summanden daneben teilen nur
    z = {"inv:1:stromverbrauch_kwh": _w(1.0), "inv:1:strom_heizen_kwh": _w(0.7), "inv:1:strom_warmwasser_kwh": _w(0.2)}
    assert menge_der_stunde(z, {"getrennte_strommessung": True}) == (1.0, True)
    # ohne Gesamtzähler tragen die Summanden (K3 Regel 3)
    z = {"inv:1:strom_heizen_kwh": _w(0.7), "inv:1:strom_warmwasser_kwh": _w(0.2)}
    assert menge_der_stunde(z, {"getrennte_strommessung": True}) == (pytest.approx(0.9), True)
    # Lücke im Gesamtzähler: die Stunde trägt nichts (seine nächste Zeile trägt sie), keine Aussage
    z = {"inv:1:stromverbrauch_kwh": None, "inv:1:strom_heizen_kwh": _w(0.7)}
    assert menge_der_stunde(z, {"getrennte_strommessung": True}) == (0.0, False)
    # Zeile mit Spanne 2 h: Menge ja, Aussage nein
    assert menge_der_stunde({"inv:1:stromverbrauch_kwh": _w(0.6, 7200)}, {}) == (0.6, False)


def test_kanal_zeile_traegt_die_abgeleitete_heizwaerme_wie_der_abschluss():
    """Wie ``modus_split_schreiben._schreibe_abgeleitete_waerme``: Heizstrom × gepflegte Effizienz, Marke
    ``jaz_modus_split``, nur ohne gemessene Heizwärme und nie aus einem Default."""
    from backend.core.berechnungen.modus_split import heizwaerme_ist_abgeleitet
    from backend.services.monats_fakten import wp_kanal_zeile

    inv = SimpleNamespace(parameter={"effizienz_modus": "gesamt_jaz", "jaz": 3.5})
    daten, herkunft = wp_kanal_zeile(inv, {"stromverbrauch_kwh": 100.0, "modus_strom_heizen_kwh": 80.0,
                                           "modus_abdeckung_h": 720.0})
    assert daten["heizenergie_kwh"] == pytest.approx(280.0) and heizwaerme_ist_abgeleitet(herkunft)
    daten, herkunft = wp_kanal_zeile(inv, {"heizenergie_kwh": 250.0, "modus_strom_heizen_kwh": 80.0})
    assert daten["heizenergie_kwh"] == 250.0 and not heizwaerme_ist_abgeleitet(herkunft)
    daten, _ = wp_kanal_zeile(SimpleNamespace(parameter={}), {"modus_strom_heizen_kwh": 80.0})
    assert "heizenergie_kwh" not in daten


# ── Der Schreiber am Datenstand der Matrix ──────────────────────────────────


async def _reihe(db, key: str) -> list[tuple[int, float]]:
    return [(int(ts), float(s)) for ts, s in (await db.execute(text(
        "SELECT s.start_ts, s.sum FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id "
        "WHERE k.key = :k ORDER BY s.start_ts"), {"k": key})).all()]


async def _kanal(db, key: str):
    from backend.models.kanal import Kanal

    return (await db.execute(select(Kanal).where(Kanal.key == key))).scalar_one_or_none()


async def test_m05_summe_der_kanaele_ist_der_strom_und_die_aufteilung_folgt_dem_etikett():
    from backend.services.kanal.modus_strom import abdeckung_key, modus_strom_key

    async with kg.datenstand("achsen", "M05", "HA") as ds:
        wp = ds.ids["WP"]
        keys = {m: modus_strom_key(wp, m) for m in (*MODUS_STROM_ERFASST, "rest")}
        reihen = {m: await _reihe(ds.db, k) for m, k in keys.items()}
        abd = await _reihe(ds.db, abdeckung_key(wp))
        n = len(abd)
        assert n > 24 * 30 and all(len(r) == n for r in reihen.values())
        # Σ aller Kanäle = Strom 0,3 kWh je Stunde
        gesamt = sum(r[-1][1] for r in reihen.values())
        assert gesamt == pytest.approx(0.3 * n)
        # die Ankerstunde (vor der ersten Mitschrift) ist Rest; danach je Tag 22 h Heizen, 2 h Warmwasser
        assert reihen["rest"][-1][1] == pytest.approx(0.3)
        assert reihen["heizen"][-1][1] == pytest.approx(0.3 * 22 * (n - 1) / 24)
        assert reihen["warmwasser"][-1][1] == pytest.approx(0.3 * 2 * (n - 1) / 24)
        assert reihen["kuehlen"][-1][1] == 0.0 and abd[-1][1] == n - 1
        k = await _kanal(ds.db, keys["heizen"])
        assert k.aufbaubar_ab == abd[0][0]
        # die erste Zeile ist die Stunde VOR der ersten Mitschrift (Stand vor dem ersten gedeckten Zeitraum)
        erste_mitschrift = (await ds.db.execute(text(
            "SELECT min(s.start_ts) FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id "
            "WHERE k.key LIKE :k"), {"k": f"modus:inv:{wp}:%"})).scalar()
        assert abd[0][0] == erste_mitschrift - 3600


async def test_mitschrift_verzug_der_kanal_wartet_auf_die_mitschrift():
    """Die Strom-Kanäle reichen weiter als die Mitschrift: der abgeleitete Kanal endet an der letzten Mitschrift-Zeile
    (am Ende heißt eine fehlende Zeile „noch nicht geschrieben", nicht „nicht hingesehen")."""
    from backend.services.kanal.modus_strom import abdeckung_key

    async with kg.datenstand("achsen", "M05", "HA") as ds:
        wp = ds.ids["WP"]
        letzte_mitschrift = (await ds.db.execute(text(
            "SELECT max(s.start_ts) FROM kanal_statistik s JOIN kanal k ON k.id = s.kanal_id "
            "WHERE k.key LIKE :k"), {"k": f"modus:inv:{wp}:%"})).scalar()
        letzter_strom = (await _reihe(ds.db, f"inv:{wp}:stromverbrauch_kwh"))[-1][0]
        assert letzter_strom > letzte_mitschrift
        assert (await _reihe(ds.db, abdeckung_key(wp)))[-1][0] == letzte_mitschrift


async def test_betriebsart_zaehler_verhindert_den_abgeleiteten_kanal_nicht():
    """N-845 (bis 4.3.6: K2 «gemessene Betriebsart ⇒ kein abgeleiteter Kanal»): das Klimagerät der Form M06 misst seine
    Betriebsart-Ströme und hat keinen Stromzähler — ohne Strom kein Kanal; trägt es zusätzlich einen Gesamtzähler, bekommt
    es den Kanal trotz seiner Betriebsart-Zähler (der Leser ersetzt mit ihnen nur ihre Betriebsart). Die WP mit getrennter
    Strommessung daneben (gleiche Mitschrift, keine Betriebsart-Zähler) bekommt ihn, mit der Menge der Summanden (K3)."""
    from backend.models import Anlage
    from backend.services.kanal.modus_strom import abdeckung_key, modus_strom_key, schreibe_modus_strom

    async with kg.datenstand("achsen", "M06", "HA") as ds:
        n = (await ds.db.execute(text("SELECT count(*) FROM kanal WHERE key LIKE :k"),
                                 {"k": "abgeleitet:inv:%:modus%"})).scalar()
        assert n == 0                                           # ohne Mitschrift ohnehin keiner
        # Mitschrift „heizen" für beide Geräte über die ganze Reihe nachstellen (Seed, wie E1 sie schriebe)
        t, zeilen = int(mx.REIHE_VON.timestamp()), []
        for name in ("WP HW", "Klima"):
            for modus in ("heizen", "kuehlen"):
                kid = (await ds.db.execute(text(
                    "INSERT INTO kanal (anlage_id, key, einheit, art) VALUES (:a, :k, 'Anteil', 'mean') RETURNING id"),
                    {"a": ds.aid, "k": f"modus:inv:{ds.ids[name]}:{modus}"})).scalar()
                ts = t
                while ts < int(mx.REIHE_BIS.timestamp()):
                    zeilen.append({"k": kid, "t": ts, "m": 1.0 if modus == "heizen" else 0.0})
                    ts += 3600
        await ds.db.execute(text("INSERT INTO kanal_statistik (kanal_id, start_ts, mean, familie) "
                                 "VALUES (:k, :t, :m, 'mitschrift')"), zeilen)
        await ds.db.commit()
        anlage = (await ds.db.execute(select(Anlage).where(Anlage.id == ds.aid))).scalar_one()
        await schreibe_modus_strom(ds.db, anlage, mx.JETZT, ab_ts=int(mx.REIHE_VON.timestamp()))
        await ds.db.commit()
        assert await _kanal(ds.db, abdeckung_key(ds.ids["Klima"])) is None      # ohne Strom-Zähler kein Kanal
        # N-845: trüge das Klimagerät zusätzlich einen Gesamtzähler, bekäme es den Kanal — seine Betriebsart-Zähler sind
        # kein Grund mehr dagegen (bis 4.3.6: K2, kein Kanal).
        from backend.models.investition import Investition
        from backend.services.kanal.abgeleitet import verfuegbarkeit
        from backend.services.kanal.modus_strom import abzuleitende_geraete

        echt = await verfuegbarkeit(ds.db, anlage)
        invs = list((await ds.db.execute(select(Investition).where(Investition.anlage_id == ds.aid))).scalars())
        mit_gesamt = lambda inv, f: echt(inv, f) or (inv.id == ds.ids["Klima"] and f == "stromverbrauch_kwh")  # noqa: E731
        geraete = await abzuleitende_geraete(ds.db, anlage, invs, mit_gesamt)
        assert ds.ids["Klima"] in geraete and ds.ids["WP HW"] in geraete
        assert geraete[ds.ids["Klima"]] == ["stromverbrauch_kwh"]
        hw = await _reihe(ds.db, modus_strom_key(ds.ids["WP HW"], "heizen"))
        # Σ Summanden 0,25 + 0,05 je Stunde, jede geschriebene Stunde mit Mitschrift „heizen" (keine Ankerstunde: die
        # Mitschrift beginnt mit der Reihe)
        assert hw and hw[-1][1] == pytest.approx(0.3 * len(hw))


async def test_neuaufbau_nach_verwerfen_ist_bitgleich_und_beide_einstiege_schreiben():
    from backend.models import Anlage
    from backend.services.kanal.abgeleitet import verwerfe_ab
    from backend.services.kanal.modus_strom import alle_keys, schreibe_modus_strom

    async with kg.datenstand("achsen", "M05", "HA") as ds:
        wp = ds.ids["WP"]
        vorher = {k: await _reihe(ds.db, k) for k in alle_keys(wp)}
        grenze = int(datetime(2026, 6, 20, 12).timestamp())
        n = await verwerfe_ab(ds.db, ds.aid, grenze)
        await ds.db.commit()
        assert n == 7 * sum(1 for ts, _ in vorher[alle_keys(wp)[0]] if ts >= grenze)
        anlage = (await ds.db.execute(select(Anlage).where(Anlage.id == ds.aid))).scalar_one()
        # Einstieg 1: der Stundenlauf (über den Schreiber des Laufs, wie `schreibe_kanaele_im_stundenlauf`)
        await schreibe_modus_strom(ds.db, anlage, mx.JETZT)
        await ds.db.commit()
        nachher = {k: await _reihe(ds.db, k) for k in alle_keys(wp)}
        assert nachher == vorher
        # Einstieg 2: die Mitschrift schreibt den Kanal fort (eigener SAVEPOINT) — nach einem zweiten Verwerfen holt der
        # Mitschrift-Lauf eines schon geschriebenen Tages (keine neue Mitschrift-Zeile) den Kanal bitgleich nach.
        from backend.services.energie_profil._helpers import ModusJeStunde
        from backend.services.kanal import schreiber

        await verwerfe_ab(ds.db, ds.aid, grenze)
        await ds.db.commit()
        assert len(await _reihe(ds.db, alle_keys(wp)[0])) < len(vorher[alle_keys(wp)[0]])
        n = await schreiber.schreibe_betriebsart_mitschrift_sicher(
            ds.db, anlage, datetime(2026, 7, 3).date(),
            ModusJeStunde({}, anteile={1: {wp: {"heizen": 1.0}}}, entitaeten={wp: "climate.wp"}),
        )
        await ds.db.commit()
        assert n > 0
        assert {k: await _reihe(ds.db, k) for k in alle_keys(wp)} == vorher


async def test_stundenlauf_einstieg_schreibt_den_kanal_fort():
    from backend.models import Anlage
    from backend.models.kanal import Kanal, KanalStatistik
    from backend.services.kanal.modus_strom import abdeckung_key, alle_keys
    from backend.services.kanal.schreiber import schreibe_kanaele_im_stundenlauf

    async with kg.datenstand("achsen", "M05", "HA") as ds:
        wp = ds.ids["WP"]
        vorher = await _reihe(ds.db, abdeckung_key(wp))
        letzte = vorher[-1][0]
        ids = [k.id for k in (await ds.db.execute(select(Kanal).where(Kanal.key.in_(alle_keys(wp))))).scalars()]
        await ds.db.execute(delete(KanalStatistik).where(and_(
            KanalStatistik.kanal_id.in_(ids), KanalStatistik.start_ts > letzte - 5 * 3600)))
        await ds.db.commit()
        anlage = (await ds.db.execute(select(Anlage).where(Anlage.id == ds.aid))).scalar_one()
        with am.umgebung(am.MATRIX_FORMEN["M05"], ds.svc):
            await schreibe_kanaele_im_stundenlauf(ds.db, anlage, mx.JETZT)
        await ds.db.commit()
        assert await _reihe(ds.db, abdeckung_key(wp)) == vorher


async def test_neuer_kanal_beginnt_mit_dem_laufenden_monat():
    """H-2 aus E4c für den WP-Kanal: ohne ``ab_ts`` beginnt ein neuer Kanal eine Stunde vor dem Monatsfenster des
    laufenden Monats — der Juni (abgeschlossen) wird nicht gedeckt, der Juli schon."""
    from backend.models import Anlage
    from backend.models.kanal import Kanal, KanalQuelle, KanalStatistik
    from backend.services.kanal.fenster import monatsfenster
    from backend.services.kanal.modus_strom import abdeckung_key, alle_keys, schreibe_modus_strom

    async with kg.datenstand("achsen", "M05", "HA") as ds:
        wp = ds.ids["WP"]
        ids = [k.id for k in (await ds.db.execute(select(Kanal).where(Kanal.key.in_(alle_keys(wp))))).scalars()]
        await ds.db.execute(delete(KanalStatistik).where(KanalStatistik.kanal_id.in_(ids)))
        await ds.db.execute(delete(KanalQuelle).where(KanalQuelle.kanal_id.in_(ids)))
        await ds.db.execute(delete(Kanal).where(Kanal.id.in_(ids)))
        await ds.db.commit()
        anlage = (await ds.db.execute(select(Anlage).where(Anlage.id == ds.aid))).scalar_one()
        await schreibe_modus_strom(ds.db, anlage, mx.JETZT)
        await ds.db.commit()
        k = await _kanal(ds.db, abdeckung_key(wp))
        assert k.aufbaubar_ab == monatsfenster(2026, 7)[0] - 3600
        reihe = await _reihe(ds.db, abdeckung_key(wp))
        assert reihe[0][0] == k.aufbaubar_ab and reihe[-1][0] > reihe[0][0] + 24 * 3600
        # S4 E-S4-1: das Monatsfenster ist der Kalendermonat ⇒ 30.06. 23:00 (vorher 22:00); die Zeile trägt den Stand
        # um 01.07. 00:00 — Regel (a) «Stand vor dem Zeitraum» gedeckt.
        assert datetime.fromtimestamp(reihe[0][0]) == datetime(2026, 6, 30, 23) + timedelta(0)


# ── Der WP-Leser, N-845: Bedarf-Regel (F8) und Regel-Null (F5) — rein, ohne Welt ─────────────────────────────────────


def _zr(delta):
    """Ein voll gedeckter Zeitraum mit Δ (``lesen.Zeitraum`` — nur die Felder, die ``gedeckt_delta`` liest)."""
    from backend.services.kanal.lesen import Zeitraum

    return Zeitraum(key="", art="sum", einheit="kWh", von=0, bis=3600, delta=delta, teil_delta=None, gedeckt_von=0,
                    gedeckt_bis=3600, rand_spanne=3600, voll=True, grund=None, laufend=False)


def test_n845_bedarf_regel_der_abgeleitete_kanal_eines_geraets_mit_zaehler_ist_keine_bedingung():
    """F8: Gerät 4 mit Kühl-Zähler. Deckt sein abgeleiteter Kanal den Zeitraum, steht er in der Zeile (Heizen 26,72 aus
    dem Kanal neben dem Zähler); deckt er ihn nicht, bleibt die Gruppe trotzdem ``kanal`` und die Zeile nur gemessen.
    Seit Lauf 14 (docs/HA-PARITAET.md §5) gilt dasselbe für ein Gerät ohne Betriebsart-Zähler (vorher W5: Bestand): nicht
    deckend ⇒ ``kanal``, Zeile nur gemessen; deckend ⇒ die Zeile wie mit Zähler (Gegenprobe). Ohne ein Feld mit Zähler und
    ohne deckenden Kanal bleibt die Gruppe beim Bestand."""
    from backend.services.kanal.modus_strom import abdeckung_key, modus_strom_key
    from backend.services.kanal.wp_leser import _Bedarf, waehle_wp

    direkt = {"inv:4:stromverbrauch_kwh": _zr(31.40), "inv:4:betriebsart_strom_kuehlen_kwh": _zr(0.15)}
    abgeleitet = {modus_strom_key(4, "heizen"): _zr(26.72), modus_strom_key(4, "warmwasser"): _zr(3.39),
                  modus_strom_key(4, "kuehlen"): _zr(0.03), abdeckung_key(4): _zr(24.0)}
    b = _Bedarf(direkt={4: ["stromverbrauch_kwh", "betriebsart_strom_kuehlen_kwh"]}, abgeleitet_wahlweise={4})
    mit = waehle_wp(b, {**direkt, **abgeleitet})
    assert mit.kanal and mit.abgeleitet == frozenset({4})
    assert mit.zeilen[4] == {"stromverbrauch_kwh": 31.40, "betriebsart_strom_kuehlen_kwh": 0.15,
                             "modus_strom_heizen_kwh": 26.72, "modus_strom_warmwasser_kwh": 3.39,
                             "modus_strom_kuehlen_kwh": 0.03, "modus_abdeckung_h": 24.0}
    ohne = waehle_wp(b, direkt)
    assert ohne.kanal and ohne.abgeleitet == frozenset() and set(ohne.zeilen[4]) == {
        "stromverbrauch_kwh", "betriebsart_strom_kuehlen_kwh"}
    ohne_zaehler = _Bedarf(direkt={4: ["stromverbrauch_kwh"]}, abgeleitet={4})
    nur_strom = {"inv:4:stromverbrauch_kwh": _zr(31.40)}
    w = waehle_wp(ohne_zaehler, nur_strom)
    assert w.kanal and w.abgeleitet == frozenset() and w.zeilen[4] == {"stromverbrauch_kwh": 31.40}
    assert w.wahl.gruende == {}
    gedeckt = waehle_wp(ohne_zaehler, {**nur_strom, **abgeleitet})
    assert gedeckt.kanal and gedeckt.abgeleitet == frozenset({4}) and gedeckt.zeilen[4] == {
        "stromverbrauch_kwh": 31.40, "modus_strom_heizen_kwh": 26.72, "modus_strom_warmwasser_kwh": 3.39,
        "modus_strom_kuehlen_kwh": 0.03, "modus_abdeckung_h": 24.0}
    # Ohne Feld mit Zähler: nicht deckend ⇒ Bestand (mit den Gründen des Kanals), deckend ⇒ kanal mit der abgeleiteten Zeile.
    nur_mitschrift = _Bedarf(abgeleitet={4})
    bestand = waehle_wp(nur_mitschrift, {})
    assert not bestand.kanal and set(bestand.wahl.gruende) == set(abgeleitet)
    nur_kanal = waehle_wp(nur_mitschrift, abgeleitet)
    assert nur_kanal.kanal and nur_kanal.abgeleitet == frozenset({4}) and set(nur_kanal.zeilen[4]) == {
        "modus_strom_heizen_kwh", "modus_strom_warmwasser_kwh", "modus_strom_kuehlen_kwh", "modus_abdeckung_h"}


async def test_n845_regel_null_ein_zaehler_ganz_nach_keine_bleiben_gehoert_nicht_in_die_zeile(monkeypatch):
    """F5: «Strom Kühlbetrieb» ab 06.12. 00:00 auf «Keine» mit «Bisherige Werte bleiben». Der 06.12. liegt ganz nach der
    Grenze ⇒ das Feld gehört dort nicht in die Zeile (die gedachte 0 der Regel-Null verdrängt nichts); der 05.12. und ein
    Monat, der die Grenze schneidet, behalten es (echte Werte davor). Andere Felder bleiben unberührt."""
    from backend.services.kanal import wp_leser
    from backend.services.kanal.fenster import tagesfenster
    from backend.services.zuordnung_wechsel import zeitpunkt
    from backend.services.zuordnung_wechsel.zeitpunkt import Wechsel

    key = "inv:4:betriebsart_strom_kuehlen_kwh"
    w = Wechsel(sensor_key=key, ab_ts=datetime(2026, 12, 6), vorher={"art": "eingefroren"}, nachher={"art": "keine"},
                grund="fortsetzung", id=3)

    async def _wechsel(_db, _anlage_id):
        return {key: [w]}
    monkeypatch.setattr(zeitpunkt, "lade_wechsel", _wechsel)
    from datetime import date
    tag6 = await wp_leser._betriebsart_in_regel_null(None, 1, tagesfenster(date(2026, 12, 6)))
    tag5 = await wp_leser._betriebsart_in_regel_null(None, 1, tagesfenster(date(2026, 12, 5)))
    monat = await wp_leser._betriebsart_in_regel_null(
        None, 1, (int(datetime(2026, 12, 1).timestamp()), int(datetime(2027, 1, 1).timestamp())))
    assert tag6(key) is True
    assert tag5(key) is False and monat(key) is False
    assert tag6("inv:4:stromverbrauch_kwh") is False
    assert (await wp_leser._betriebsart_in_regel_null(None, 1, None))(key) is False


async def test_n845_einstufung_im_bedarf_zaehlt_der_zaehler_im_zeitraum(monkeypatch):
    """F8 und F5 an der Einstufung selbst (`wp_leser._bedarf`, Nachmessung B3 iii/iii b/iv b), rein: Gerät 4 mit Stromzähler,
    «Strom Kühlbetrieb» ab 05.12. (davor bewusst leer) und ab 08.12. auf «Keine» mit «bleiben», abgeleiteter Kanal vorhanden.
    - 04.12. (vor dem Beginn): der Zähler zählt nicht ⇒ das Gerät ist eines ohne Zähler; sein Kanal ist seit Lauf 14
      (docs/HA-PARITAET.md §5) keine Bedingung mehr — ohne Kanal bleibt die Gruppe `kanal`, die Zeile nur der Stromzähler
      (vorher: Bestand).
    - 06.12. (Zähler zählt): Kanal wahlweise — ohne Kanal bleibt die Gruppe `kanal`, die Zeile nur gemessen.
    - 09.12. (ganz nach der Grenze): der Zähler gehört nicht in die Zeile (F5), das Gerät ist wieder eines ohne Zähler."""
    from datetime import date
    from types import SimpleNamespace

    from backend.services.kanal import bilanz_adapter, wp_leser
    from backend.services.kanal.fenster import tagesfenster
    from backend.services.zuordnung_wechsel import zeitpunkt
    from backend.services.zuordnung_wechsel.zeitpunkt import Wechsel

    kuehl = "inv:4:betriebsart_strom_kuehlen_kwh"
    beginn = int(datetime(2026, 12, 5).timestamp())

    class _Leer:
        def leer(self, key, von, bis):
            return key == kuehl and bis <= beginn

    async def _bewusst_leer(_db, _aid):
        return _Leer()

    async def _keine_eauto(_db, _aid, _tag):
        return frozenset()

    async def _wechsel(_db, _aid):
        return {kuehl: [Wechsel(sensor_key=kuehl, ab_ts=datetime(2026, 12, 8), vorher={"art": "eingefroren"},
                                nachher={"art": "keine"}, grund="fortsetzung", id=3)]}
    monkeypatch.setattr(bilanz_adapter, "bewusst_leer", _bewusst_leer)
    monkeypatch.setattr(bilanz_adapter, "geloeschte_eauto_felder", _keine_eauto)
    monkeypatch.setattr(zeitpunkt, "lade_wechsel", _wechsel)
    inv = SimpleNamespace(id=4, typ="waermepumpe")
    stamm = wp_leser._WpStamm(
        anlage=SimpleNamespace(id=1, sensor_mapping={}), invs=[inv],
        hat_feld=lambda _i, f: f in ("stromverbrauch_kwh", "betriebsart_strom_kuehlen_kwh"), abzuleiten={4})

    async def _bedarf(tag):
        return await wp_leser._bedarf(None, stamm, lambda _i: True, tagesfenster(tag))
    vor, nach, keine = await _bedarf(date(2026, 12, 4)), await _bedarf(date(2026, 12, 6)), await _bedarf(date(2026, 12, 9))
    assert (vor.direkt[4], vor.abgeleitet, vor.abgeleitet_wahlweise) == (["stromverbrauch_kwh"], {4}, set())
    assert (nach.direkt[4], nach.abgeleitet, nach.abgeleitet_wahlweise) == (
        ["stromverbrauch_kwh", "betriebsart_strom_kuehlen_kwh"], set(), {4})
    assert (keine.direkt[4], keine.abgeleitet, keine.abgeleitet_wahlweise) == (["stromverbrauch_kwh"], {4}, set())
    # Die Wahl ohne abgeleiteten Kanal: vor dem Beginn kanal mit dem Stromzähler, mit zählendem Zähler kanal (nur gemessen).
    ohne_kanal = {"inv:4:stromverbrauch_kwh": _zr(31.40), kuehl: _zr(0.15)}
    v = wp_leser.waehle_wp(vor, ohne_kanal)
    assert v.kanal and v.abgeleitet == frozenset() and v.zeilen[4] == {"stromverbrauch_kwh": 31.40}
    w = wp_leser.waehle_wp(nach, ohne_kanal)
    assert w.kanal and w.abgeleitet == frozenset() and w.zeilen[4] == {"stromverbrauch_kwh": 31.40,
                                                                          "betriebsart_strom_kuehlen_kwh": 0.15}
