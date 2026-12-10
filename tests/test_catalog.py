import json
import shutil

import pytest

from audiodesign import catalog, rules
from audiodesign.model import ProjectError, load_project


@pytest.fixture(autouse=True)
def _clear_cache():
    catalog.load.cache_clear()
    yield
    catalog.load.cache_clear()


def test_catalog_is_valid():
    assert catalog.validate_catalog() == []


def test_catalog_is_extensive():
    total = sum(len(catalog.load(c)) for c in catalog.CATEGORIAS)
    assert total >= 600
    for cat in catalog.CATEGORIAS:
        assert catalog.load(cat), cat


def test_search_and_get():
    hits = catalog.search("sm58")
    assert any(i["id"] == "shure-sm58" for _, i in hits)
    assert catalog.get("microfonos", "shure-sm58")["tipo"] == "dinamico"
    assert catalog.get("microfonos", "no-existe") is None
    assert catalog.search("shure", "microfonos") and all(c == "microfonos" for c, _ in catalog.search("shure", "microfonos"))


def test_unknown_category():
    with pytest.raises(catalog.CatalogError):
        catalog.load("inventada")


def test_status_levels():
    assert catalog.status({"id": "a"}) == "orientativo"
    assert catalog.status({"id": "a", "verificar": True}) == "a_verificar"
    assert catalog.status({"id": "a", "verificar": True, "fuente_url": "https://x", "fecha_verificacion": "2026-01-01"}) == "verificado"
    assert set(catalog.status_summary()) == set(catalog.CATEGORIAS)


def test_condensers_declare_phantom():
    for item in catalog.load("microfonos").values():
        if item["tipo"] == "condensador" and "phantom" not in item:
            pytest.fail(f"{item['id']} sin campo phantom")


def test_resolve_refs_fills_and_project_wins():
    p = {
        "consola": {"ref": "yamaha-cl5"},
        "amplificadores": [{"id": "A", "ref": "crown-xti-4002", "potencia_total_w": 1}],
        "altavoces": [{"id": "S", "ref": "generico-sub-18", "sensibilidad_db": 90}],
        "entradas": [{"ch": 1, "microfono_ref": "shure-ksm137"}, {"ch": 2, "di_ref": "radial-jdi"}],
    }
    assert catalog.resolve_refs(p) == []
    assert p["consola"]["entradas"] == 72
    assert p["amplificadores"][0]["canales"] == 2 and p["amplificadores"][0]["potencia_total_w"] == 1
    assert p["altavoces"][0]["rol"] == "sub" and p["altavoces"][0]["sensibilidad_db"] == 90
    assert p["entradas"][0]["tipo"] == "mic_condensador" and p["entradas"][0]["phantom"] is True
    assert p["entradas"][1]["tipo"] == "di"


def test_resolve_refs_does_not_mutate_catalog():
    p = {"amplificadores": [{"id": "A", "ref": "crown-xti-4002"}]}
    catalog.resolve_refs(p)
    p["amplificadores"][0]["potencia_por_canal_w"]["4"] = 1
    assert catalog.get("amplificadores", "crown-xti-4002")["potencia_por_canal_w"]["4"] != 1


def test_resolve_refs_reports_unknown():
    errs = catalog.resolve_refs({"altavoces": [{"id": "S", "ref": "no-existe"}]})
    assert errs and "no-existe" in errs[0]


def test_load_project_with_catalog_refs(tmp_path):
    p = {
        "meta": {"nombre": "Test", "tipo": "concierto"},
        "recinto": {"genero": "pop_rock", "distancia_max_audiencia_m": 30},
        "consola": {"ref": "yamaha-cl3"},
        "stagebox": {"ref": "yamaha-rio3224-d2"},
        "red_audio": {"protocolo": "Dante"},
        "amplificadores": [{"id": "AMP", "ref": "generico-4x2000", "cantidad": 1}],
        "altavoces": [{"id": "MAIN", "ref": "generico-main-15-2vias", "cantidad": 2, "amplificador": "AMP", "cantidad_por_canal": 1}],
        "entradas": [{"ch": 1, "fuente": "Voz", "microfono_ref": "shure-sm58"}],
        "energia": {"voltaje_v": 230, "breaker_a": 32, "circuitos": 2, "otros_w": 500, "tierra_ohm": 3},
    }
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p), encoding="utf-8")
    loaded = load_project(f)
    assert loaded["consola"]["entradas"] == 64 and loaded["entradas"][0]["microfono"] == "Shure SM58"
    assert not [x for x in rules.analyze(loaded) if x.level == rules.ERROR]


def test_load_project_unknown_ref_raises(tmp_path):
    p = {"meta": {"nombre": "T", "tipo": "concierto"}, "recinto": {}, "consola": {"ref": "zzz"}}
    f = tmp_path / "p.json"
    f.write_text(json.dumps(p), encoding="utf-8")
    with pytest.raises(ProjectError):
        load_project(f)


def test_self_amplified_speaker_has_no_warning():
    p = {
        "meta": {"nombre": "T", "tipo": "concierto"},
        "recinto": {"genero": "voz", "distancia_max_audiencia_m": 10},
        "altavoces": [{"id": "S", "ref": "jbl-eon615", "cantidad": 2}],
    }
    assert catalog.resolve_refs(p) == []
    findings = [f for f in rules.analyze(p) if f.area == "altavoz S"]
    assert findings and all(f.level == rules.OK for f in findings)


def test_import_csv_dry_run_and_real(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    shutil.copy(catalog.DATA_DIR / "microfonos.json", data / "microfonos.json")
    monkeypatch.setattr(catalog, "DATA_DIR", data)
    catalog.load.cache_clear()
    csv_file = tmp_path / "m.csv"
    csv_file.write_text(
        "id;fabricante;modelo;tipo;patron;phantom\n"
        "acme-t1;Acme;T1;condensador;cardioide;si\n"
        "shure-sm58;Shure;SM58;dinamico;cardioide;no\n"
        "sin-modelo;Acme;;dinamico;cardioide;no\n",
        encoding="utf-8",
    )
    before = len(catalog.load("microfonos"))
    dry = catalog.import_items("microfonos", csv_file, dry_run=True)
    assert dry["nuevos"] == ["acme-t1"] and dry["omitidos"] == ["shure-sm58"] and len(dry["errores"]) == 1
    assert len(catalog.load("microfonos")) == before
    res = catalog.import_items("microfonos", csv_file, "https://acme.example/t1", "2026-02-12")
    assert res["nuevos"] == ["acme-t1"]
    item = catalog.get("microfonos", "acme-t1")
    assert item["phantom"] is True and catalog.status(item) == "verificado"
    assert len(catalog.load("microfonos")) == before + 1


def test_import_rejects_unknown_file_and_format(tmp_path):
    with pytest.raises(catalog.CatalogError):
        catalog.import_items("microfonos", tmp_path / "no.csv")
    other = tmp_path / "x.txt"
    other.write_text("a", encoding="utf-8")
    with pytest.raises(catalog.CatalogError):
        catalog.import_items("microfonos", other)


def test_verified_items_carry_source_date_and_fields():
    verified = [(c, i) for c in catalog.CATEGORIAS for i in catalog.load(c).values() if catalog.status(i) == "verificado"]
    assert len(verified) >= 10
    for cat, item in verified:
        assert item["fuente_url"].startswith("https://"), item["id"]
        assert len(item["fecha_verificacion"]) == 10, item["id"]
        assert item.get("campos_verificados"), f"{cat}/{item['id']} sin campos_verificados"


def test_estimated_fields_are_declared():
    for cid in ("jbl-eon615", "jbl-eon612", "jbl-eon610"):
        item = catalog.get("altavoces", cid)
        assert "sensibilidad_db" in item["estimados"] and item["spl_max_db"] >= 124


def test_unconfirmed_model_is_flagged():
    assert catalog.status(catalog.get("amplificadores", "crest-por-confirmar-2x500")) == "a_verificar"


def test_eon510_verified_from_official_page():
    item = catalog.get("altavoces", "jbl-eon510")
    assert catalog.status(item) == "verificado"
    assert item["fuente_url"] == "https://jblpro.com/en-US/products/eon-510"
    assert (item["potencia_rms_w"], item["potencia_pico_w"], item["spl_max_db"]) == (280, 560, 121)
    assert item["descatalogado"] is True and "sensibilidad_db" in item["estimados"]
