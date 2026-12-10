import json
from pathlib import Path

import pytest

from audiodesign import acoustics as ac
from audiodesign import reports, rules
from audiodesign.model import ProjectError, load_project, validate

TEMPLATES = Path(__file__).resolve().parents[1] / "templates"


def test_inverse_square():
    assert ac.attenuation_between(1, 2) == pytest.approx(6.02, abs=0.01)


def test_spl_example():
    assert ac.spl_at_distance(95, 1000, 30) == pytest.approx(95.46, abs=0.05)


def test_required_power_roundtrip():
    w = ac.required_power_w(100, 98, 20, headroom_db=6, n_cabinets=4)
    assert ac.spl_at_distance(98, w, 20, 4) == pytest.approx(106, abs=0.01)


def test_delay():
    assert ac.delay_ms(343.4, 20) == pytest.approx(1000, abs=0.5)
    assert ac.delay_ms(60) == pytest.approx(174.7, abs=0.5)


def test_pag_nag_biamp_example():
    pag = ac.pag_db(6, 4, 3, 0.4, nom=3)
    assert pag == pytest.approx(15.2, abs=0.2)
    assert ac.nag_db(6, 2) == pytest.approx(9.54, abs=0.01)
    assert ac.pag_db(6, 4, 3, 1.5, nom=3) < ac.nag_db(6, 2)


def test_nom_penalty():
    assert ac.nom_penalty_db(2) == pytest.approx(3.01, abs=0.01)
    assert ac.nom_penalty_db(8) == pytest.approx(9.03, abs=0.01)


def test_impedance():
    assert ac.parallel_ohm(8, 8) == 4
    assert ac.series_ohm(8, 8) == 16


def test_line_70v():
    load = ac.line_total_load_w([(16, 20), (8, 10)])
    assert load == 400
    assert ac.line_amp_size_w(load) == 500


def test_rt60():
    assert ac.rt60_sabine(600, 130) == pytest.approx(0.743, abs=0.01)


def test_cable_loss_grows_with_length():
    assert ac.cable_loss_db(50, 2.5, 4) > ac.cable_loss_db(10, 2.5, 4)


@pytest.mark.parametrize("name", ["concierto", "conferencia"])
def test_templates_valid_and_no_errors(name):
    p = load_project(TEMPLATES / f"{name}.json")
    assert not [f for f in rules.analyze(p) if f.level == rules.ERROR]


def test_validation_detects_problems():
    errs = validate({"meta": {"tipo": "otro"}, "altavoces": [{"id": "A", "rol": "x"}]})
    assert any("nombre" in e for e in errs)
    assert any("tipo" in e for e in errs)
    assert any("rol" in e for e in errs)


def test_missing_file():
    with pytest.raises(ProjectError):
        load_project("no_existe.json")


def test_underpowered_conference_flagged():
    p = json.loads((TEMPLATES / "conferencia.json").read_text(encoding="utf-8"))
    p["conferencia"]["d4_m"] = 1.5
    p["conferencia"]["nom"] = 8
    assert any(f.level == rules.ERROR and f.area == "PAG/NAG" for f in rules.analyze(p))


def test_condenser_without_phantom_is_error():
    p = json.loads((TEMPLATES / "concierto.json").read_text(encoding="utf-8"))
    p["entradas"][3]["phantom"] = False
    assert any(f.level == rules.ERROR and "48" in f.message for f in rules.analyze(p))


def test_report_generation(tmp_path):
    p = load_project(TEMPLATES / "concierto.json")
    files = reports.write_all(p, tmp_path)
    assert {f.name for f in files} >= {"informe.md", "stage_plot.svg", "input_list.md"}
    assert "mermaid" in (tmp_path / "informe.md").read_text(encoding="utf-8")
