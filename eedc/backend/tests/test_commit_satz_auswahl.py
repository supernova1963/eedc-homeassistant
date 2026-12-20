"""Proben zur Auswahl des Commit-Satzes (``commit_satz_auswahl``, Test-Index Stufe 3, Teil E; Hilfsdatei-Regel Entscheid Gernot
1.12.2026).

Was gilt: im Commit-Lauf (``EEDC_COMMIT_SATZ=1``) fehlen nur die Tests der Nacht-Liste (jeder gemessene Test ab der
Dauer-Schwelle, außer Wächter-Liste und Gegenproben — ``scripts/commit_satz.py``, Projekt-Hygiene Stufe 1, 20.12.2026); immer
dabei sind geänderte Testdateien und die Testdateien, die eine geänderte Hilfsdatei direkt einbinden (auch ihre Nacht-Tests).
Eine geänderte Datei der Test-Infrastruktur (``INFRASTRUKTUR``) zieht nichts, sie wird nur genannt. Die Proben rechnen an
Attrappen der Sammlung und einer kleinen JUnit — kein echter Lauf.

Schwesterdateien: commit_satz_auswahl.py, conftest.py (hängt das Modul ein), scripts/commit_satz.py (Erzeuger der Liste).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from backend.tests import commit_satz_auswahl as C


def _baum(tmp_path: Path) -> Path:
    (tmp_path / "hilfe.py").write_text("WERT = 1\n")
    (tmp_path / "test_a.py").write_text("from backend.tests.hilfe import WERT\n\ndef test_t1():\n    assert WERT\n")
    (tmp_path / "test_b.py").write_text("import backend.tests.test_a as A  # noqa\n\ndef test_t2():\n    pass\n")
    (tmp_path / "test_c.py").write_text("def test_t3():\n    pass\n")
    return tmp_path


def _items(*nodeids: str) -> list:
    return [SimpleNamespace(nodeid=n) for n in nodeids]


NACHT = {"backend/tests/test_a.py::test_t1", "backend/tests/test_b.py::test_t2", "backend/tests/test_c.py::test_t3"}


def test_geaenderte_hilfsdatei_zieht_die_nacht_tests_der_einbindenden_datei(tmp_path):
    tests = _baum(tmp_path)
    gezogen, hilfen, infra = C.hilfsdateien_ziehen({"backend/tests/hilfe.py"}, tests, NACHT)
    assert gezogen == {"backend/tests/test_a.py"} and hilfen == [("hilfe.py", 1, 1)] and infra == []
    behalten, weg = C.auswaehlen(_items(*sorted(NACHT)), NACHT, gezogen, lambda _it: False)
    assert [i.nodeid for i in behalten] == ["backend/tests/test_a.py::test_t1"]
    assert len(weg) == 2


def test_testdatei_als_hilfe_zieht_nur_direkte_einbinder(tmp_path):
    """``test_a.py`` geändert: sie selbst läuft (geänderte Testdatei) und ``test_b.py``, das sie einbindet — keine Kette zu
    ``hilfe.py``s anderen Einbindern, ``test_c.py`` bleibt draußen."""
    tests = _baum(tmp_path)
    gezogen, hilfen, _infra = C.hilfsdateien_ziehen({"backend/tests/test_a.py"}, tests, NACHT)
    assert gezogen == {"backend/tests/test_b.py"} and hilfen == [("test_a.py", 1, 1)]


def test_infrastruktur_zieht_nichts_und_wird_genannt(tmp_path, monkeypatch):
    gezogen, hilfen, infra = C.hilfsdateien_ziehen({"backend/tests/conftest.py"}, _baum(tmp_path), NACHT)
    assert (gezogen, hilfen, infra) == (set(), [], ["conftest.py"])
    monkeypatch.setenv(C.SCHALTER, "1")
    monkeypatch.setattr(C, "_STAND", {"ausgelassen": 3, "liste": 3, "geaendert": 0, "hilfen": [], "infrastruktur": infra})
    assert "Test-Infrastruktur geändert: conftest.py — volle Suite fährt der Nachtlauf" in C.zeilen()


def test_einbindung_am_echten_baum():
    einb = C.einbindungen(Path(C.__file__).parent)
    assert "backend/tests/test_kanal_spiegel.py" in einb["ha_lts_helfer.py"]
    assert "backend/tests/test_ein_sensor_je_feld_2d.py" in einb["welt_stundenlauf.py"]


# ── Nacht-Liste aus den Dauern (Projekt-Hygiene Stufe 1, 20.12.2026) ─────────────────────────────────────────────────────────
_SKRIPT = Path(__file__).resolve().parents[3] / "scripts" / "commit_satz.py"

_JUNIT = """<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" timestamp="2026-12-18T01:31:02.5+01:00">
<testcase classname="backend.tests.test_x" name="test_teuer[a-b]" file="backend/tests/test_x.py" line="3" time="2.5" />
<testcase classname="backend.tests.test_x" name="test_billig" file="backend/tests/test_x.py" line="9" time="0.4" />
<testcase classname="backend.tests.test_x.TestK" name="test_grenze" file="backend/tests/test_x.py" line="12" time="2.0" />
<testcase classname="backend.tests.test_y_waechter" name="test_w" file="backend/tests/test_y_waechter.py" line="1" time="9" />
<testcase classname="backend.tests.test_x" name="test_gegenprobe" file="backend/tests/test_x.py" line="20" time="30" />
<testcase classname="backend.tests.test_x" name="test_weg" file="backend/tests/test_x.py" line="30" time="5" />
<testcase classname="backend.tests.test_x" name="test_zelle[1]" file="backend/tests/test_x.py" line="40" time="0.5" />
<testcase classname="backend.tests.test_x" name="test_zelle[2]" file="backend/tests/test_x.py" line="40" time="0.1" />
<testcase classname="backend.tests.test_x" name="test_zelle[3]" file="backend/tests/test_x.py" line="40" time="0.1" />
<testcase classname="backend.tests.test_x" name="test_knapp[1]" file="backend/tests/test_x.py" line="50" time="0.1" />
<testcase classname="backend.tests.test_x" name="test_b[1]" file="backend/tests/test_x.py" line="60" time="0.2" />
</testsuite></testsuites>"""


def _satz(*faelle: str) -> str:
    """Satz-Messung (Gate-Lauf mit JUnit): ``name=sekunden`` je Test aus test_x, ``waechter=s`` für test_y_waechter::test_w,
    ``rot`` hängt einen Test mit failure an, ``sammelfehler`` einen Sammelfehler-Eintrag (file keine .py)."""
    zeilen = []
    for fall in faelle:
        name, _, t = fall.partition("=")
        if name == "waechter":
            zeilen.append(f'<testcase classname="backend.tests.test_y_waechter" name="test_w" file="backend/tests/test_y_waechter.py" time="{t}" />')
        elif name == "rot":
            zeilen.append('<testcase classname="backend.tests.test_x" name="test_billig" file="backend/tests/test_x.py" time="1">'
                          '<failure message="x" /></testcase>')
        elif name == "sammelfehler":
            zeilen.append('<testcase classname="" name="backend/tests/nacht_tests.txt::nacht_liste_verwaist" '
                          'file="backend/tests/nacht_tests.txt" time="0"><failure message="verwaist" /></testcase>')
        else:
            zeilen.append(f'<testcase classname="backend.tests.test_x" name="{name}" file="backend/tests/test_x.py" time="{t}" />')
    return ('<?xml version="1.0" encoding="utf-8"?><testsuites><testsuite name="pytest" timestamp="2026-12-19T12:00:00.1+01:00">'
            + "".join(zeilen) + "</testsuite></testsuites>")


def _skript():
    import importlib.util
    import sys

    spec = importlib.util.spec_from_file_location("commit_satz_probe", _SKRIPT)
    modul = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modul
    spec.loader.exec_module(modul)
    return modul


def test_nacht_liste_aus_den_dauern_und_ihr_stand(tmp_path):
    """Regel: jeder gemessene Test ab der Schwelle (2,0 s zählt), außer Wächter-Liste, Gegenproben und Tests, die die heutige
    Sammlung nicht mehr kennt; der Kopf trägt Messung und Schwelle, die Zeile «Nacht-Liste» zählt laufende Tests ohne Messung."""
    import datetime as dt

    junit = tmp_path / "2026-12-18_0130_an.xml"
    junit.write_text(_JUNIT, encoding="utf-8")
    d = C.junit_dauern(junit)
    assert d["backend/tests/test_x.py::TestK::test_grenze"] == 2.0 and d["backend/tests/test_x.py::test_teuer[a-b]"] == 2.5
    (tmp_path / "gegen.txt").write_text("# Kopf\nbackend/tests/test_x.py::test_gegenprobe\tGegenprobe\n", encoding="utf-8")
    (tmp_path / "sammlung.txt").write_text("\n".join(t for t in d if not t.endswith("test_weg")) + "\n\n5 tests collected\n",
                                           encoding="utf-8")
    liste = tmp_path / "nacht.txt"
    S = _skript()
    assert S.main(["commit_satz.py", "erzeugen", "--junit", str(junit), "--gegenproben", str(tmp_path / "gegen.txt"),
                   "--sammlung", str(tmp_path / "sammlung.txt"), "--aus", str(liste), "--schwelle", "2"]) == 0
    assert C.lies_liste(liste) == ["backend/tests/test_x.py::TestK::test_grenze", "backend/tests/test_x.py::test_teuer[a-b]"]
    kopf = C.lies_kopf(liste)
    assert (kopf["Schwelle"], kopf["Gemessen"], C.messung_im_kopf(kopf)) == ("2 s", "2026-12-18T01:31:02", junit)
    laufend = ["backend/tests/test_x.py::test_billig", "backend/tests/test_neu.py::test_n"]
    stand = C.stand_der_liste(laufend, kopf, heute=dt.date(2026, 12, 20))
    assert stand["ohne_messung"] == 1 and stand["gemessen"] == "2026-12-18 (vor 2 Tagen)"
    assert C.stand_der_liste(laufend, {**kopf, "Messung": str(tmp_path / "fehlt.xml")})["ohne_messung"] is None

    # Regel 2 — geteilte Welt: test_zelle braucht im Satz zusammen 20,8 s mehr (≥ 20) ⇒ alle Instanzen, auch [1] ohne Satz-Dauer
    # und [4] nur in der Sammlung; test_knapp 19,9 s bleibt; die Wächter-Funktion bleibt trotz +40 s.
    sammlung = tmp_path / "sammlung.txt"
    sammlung.write_text(sammlung.read_text(encoding="utf-8").replace("\n\n", "\nbackend/tests/test_x.py::test_zelle[4]\n\n", 1),
                        encoding="utf-8")
    satz1, satz2 = tmp_path / "runde1.xml", tmp_path / "runde2.xml"
    satz1.write_text(_satz("test_zelle[2]=15", "test_zelle[3]=6", "test_knapp[1]=20", "waechter=49", "test_billig=0.4"), encoding="utf-8")
    satz2.write_text(_satz("test_b[1]=25.2", "test_billig=0.4"), encoding="utf-8")
    basis = ["commit_satz.py", "erzeugen", "--junit", str(junit), "--gegenproben", str(tmp_path / "gegen.txt"),
             "--sammlung", str(sammlung), "--aus", str(liste)]
    zelle = [f"backend/tests/test_x.py::test_zelle[{i}]" for i in (1, 2, 3, 4)]
    assert S.main(basis + ["--satz-messung", str(satz1)]) == 0
    assert C.lies_liste(liste) == ["backend/tests/test_x.py::TestK::test_grenze", "backend/tests/test_x.py::test_teuer[a-b]", *zelle]
    welt = S.lies_welt(liste)
    assert welt["mehrzeit"] == 20 and list(welt["welt"]) == ["backend/tests/test_x.py::test_zelle"]
    assert welt["welt"]["backend/tests/test_x.py::test_zelle"][1] == 1 and "Runde 1" in welt["satz"][0]
    # Regel 3 — kein Pendeln: Neu-Erzeugung ohne Satz-Messung (hier höhere Schwelle) behält den Abschnitt
    assert S.main(basis + ["--schwelle", "3"]) == 0
    assert C.lies_liste(liste) == zelle and S.lies_welt(liste) == welt
    # Regel 5 — zweite Runde vereinigt beide, eine dritte wird abgelehnt
    assert S.main(basis + ["--satz-messung", str(satz1), "--satz-messung", str(satz2)]) == 0
    assert {f: r for f, (_m, r) in S.lies_welt(liste)["welt"].items()} == {"backend/tests/test_x.py::test_zelle": 1,
                                                                           "backend/tests/test_x.py::test_b": 2}
    assert "backend/tests/test_x.py::test_b[1]" in C.lies_liste(liste)
    with pytest.raises(SystemExit, match="Höchstens 2"):
        S.main(basis + ["--satz-messung", str(satz1)] * 3)
    # Regel 6 — rote Satz- oder Nacht-Messung: klare Meldung statt ValueError; das Plugin bleibt bei «nicht lesbar»
    for fall in ("rot", "sammelfehler"):
        rot = tmp_path / f"{fall}.xml"
        rot.write_text(_satz("test_zelle[2]=15", fall), encoding="utf-8")
        with pytest.raises(SystemExit, match="Messung abgelehnt"):
            S.main(basis + ["--satz-messung", str(rot)])
        with pytest.raises(SystemExit, match="Messung abgelehnt"):
            S.main(["commit_satz.py", "erzeugen", "--junit", str(rot), "--aus", str(tmp_path / "x.txt")])
    assert C.stand_der_liste(laufend, {**kopf, "Messung": str(tmp_path / "sammelfehler.xml")})["ohne_messung"] is None
    # der Schalter verwirft den Abschnitt
    assert S.main(basis + ["--ohne-geteilte-welt"]) == 0
    assert S.lies_welt(liste) is None and C.lies_liste(liste) == ["backend/tests/test_x.py::TestK::test_grenze",
                                                                  "backend/tests/test_x.py::test_teuer[a-b]"]
