"""Proben zur Auswahl des Commit-Satzes (``commit_satz_auswahl``, Test-Index Stufe 3, Teil E; Hilfsdatei-Regel Entscheid Gernot
1.12.2026).

Was gilt: im Commit-Lauf (``EEDC_COMMIT_SATZ=1``) fehlen nur die Tests der Nacht-Liste; immer dabei sind geänderte Testdateien und
die Testdateien, die eine geänderte Hilfsdatei direkt einbinden (auch ihre Nacht-Tests). Eine geänderte Datei der
Test-Infrastruktur (``INFRASTRUKTUR``) zieht nichts, sie wird nur genannt. Die Proben rechnen an Attrappen der Sammlung — kein
echter Lauf.

Schwesterdateien: commit_satz_auswahl.py, conftest.py (hängt das Modul ein).
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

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
    assert "backend/tests/test_ein_sensor_je_feld_2d.py" in einb["test_sensorwechsel_wegb_loeschen_proben.py"]
