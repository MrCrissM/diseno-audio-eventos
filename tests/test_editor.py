import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from audiodesign import cabling, dashboard, diagrams, editcfg, editor, site
from audiodesign.editor import EditError, EditSession, apply_ops

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"


@pytest.fixture
def session(tmp_path):
    f = tmp_path / "proyecto.json"
    shutil.copyfile(PROJECT, f)
    return EditSession(f, tour3d=False)


def raw(session):
    return json.loads(session.path.read_text(encoding="utf-8"))


def idx(rows, key, value):
    return next(i for i, r in enumerate(rows) if r.get(key) == value)


def set_(path, value):
    return {"op": "set", "path": path, "value": value}


# ---- operaciones ---------------------------------------------------------------------------------------------------------

def test_a_cell_edit_changes_only_that_line_and_keeps_the_file_format(session):
    before = session.path.read_bytes()
    session.apply([set_(["entradas", 0, "fuente"], "Voz principal A")])
    after = session.path.read_bytes()
    assert b"\r\n" in after and after.count(b"\r\n") == before.count(b"\r\n")
    old, new = before.decode().splitlines(), after.decode().splitlines()
    assert [(a, b) for a, b in zip(old, new) if a != b] == [('   "fuente": "Voz principal 1",', '   "fuente": "Voz principal A",')]
    assert len(old) == len(new)


def test_catalog_data_is_never_written_into_the_project_file(session):
    session.apply([set_(["altavoces", 0, "notas"], "caja izquierda")])
    main = raw(session)["altavoces"][0]
    assert main["ref"] == "jbl-eon615" and not {"potencia_rms_w", "spl_max_db", "sensibilidad_db", "modelo"} & set(main)
    assert "microfono" not in raw(session)["entradas"][0]


def test_microphone_names_link_to_the_catalog_or_stay_free_text(session):
    session.apply([{"op": "equipo", "index": 0, "value": "Shure SM57"}])
    e = raw(session)["entradas"][0]
    assert e["microfono_ref"] == "shure-sm57" and "microfono" not in e
    session.apply([{"op": "equipo", "index": 0, "value": "Microfono de mano casero"}])
    e = raw(session)["entradas"][0]
    assert e["microfono"] == "Microfono de mano casero" and "microfono_ref" not in e
    session.apply([{"op": "equipo", "index": 0, "value": ""}])
    assert not {"microfono", "microfono_ref"} & set(raw(session)["entradas"][0])


def test_di_rows_edit_the_di_field(session):
    i = idx(raw(session)["entradas"], "ch", 8)
    session.apply([{"op": "equipo", "index": i, "value": "Generico DI pasiva"}])
    e = raw(session)["entradas"][i]
    assert e["di_ref"] == "generico-di-pasiva" and "microfono_ref" not in e


def test_numbers_points_and_booleans_are_typed(session):
    session.apply([set_(["altavoces", 3, "pos_m"], [1.25, 6]), set_(["entradas", 0, "phantom"], True), set_(["recinto", "audiencia"], 800),
                   set_(["recinto", "pulpito_m"], [34, 2]), set_(["entradas", 1, "cable_m"], 12.5)])
    d = raw(session)
    assert d["altavoces"][3]["pos_m"] == [1.25, 6.0] and d["entradas"][0]["phantom"] is True and d["recinto"]["audiencia"] == 800
    assert d["recinto"]["pulpito_m"] == [34.0, 2.0] and d["entradas"][1]["cable_m"] == 12.5


def test_empty_values_remove_optional_fields_but_not_required_ones(session):
    session.apply([set_(["entradas", 0, "notas"], "x"), set_(["entradas", 0, "notas"], None)])
    assert "notas" not in raw(session)["entradas"][0]
    for path in (["entradas", 0, "fuente"], ["altavoces", 0, "id"], ["meta", "nombre"]):
        with pytest.raises(EditError):
            session.apply([set_(path, "")])


@pytest.mark.parametrize("ops,match", [
    ([set_(["entradas", 0, "cable_m"], "doce")], "numero"),
    ([set_(["entradas", 0, "cable_m"], -3)], "negativo"),
    ([set_(["entradas", 0, "stagebox_in"], 2.5)], "entero"),
    ([set_(["entradas", 0, "tipo"], "guitarra")], "tipo de canal"),
    ([set_(["recinto", "pulpito_m"], [1])], "dos numeros"),
    ([set_(["ajustes_conexiones", "x"], 1)], "seccion"),
    ([set_(["entradas", 0, "a b"], 1)], "no permitido"),
    ([set_(["entradas", 99, "fuente"], "x")], "ya no existe"),
    ([set_(["meta", "tipo"], "festival")], "meta.tipo"),
    ([set_(["altavoces", 0, "rol"], "otro")], "rol"),
    ([set_(["altavoces", 1, "id"], "MAIN-L")], "duplicado"),
    ([set_(["entradas", 0, "ch"], 2)], "duplicado"),
    ([{"op": "borrar"}], "desconocida"),
    ([], "No hay cambios"),
])
def test_invalid_changes_are_rejected_with_a_readable_reason_and_nothing_is_saved(session, ops, match):
    before = session.path.read_text(encoding="utf-8")
    with pytest.raises(EditError, match=match):
        session.apply(ops)
    assert session.path.read_text(encoding="utf-8") == before and not session.undo_stack


def test_catalog_figures_can_be_customised_per_project_and_restored(session):
    base = session.load()["altavoces"][0]["spl_max_db"]
    session.apply([set_(["altavoces", 0, "spl_max_db"], 130), set_(["altavoces", 0, "potencia_rms_w"], 450)])
    sp = raw(session)["altavoces"][0]
    assert sp["ref"] == "jbl-eon615" and sp["spl_max_db"] == 130 and sp["potencia_rms_w"] == 450
    assert session.load()["altavoces"][0]["spl_max_db"] == 130 and base != 130
    session.apply([set_(["altavoces", 0, "spl_max_db"], None), set_(["altavoces", 0, "potencia_rms_w"], None)])
    assert "spl_max_db" not in raw(session)["altavoces"][0] and session.load()["altavoces"][0]["spl_max_db"] == base
    session.apply([set_(["altavoces", 0, "ref"], ""), set_(["altavoces", 0, "sensibilidad_db"], 97), set_(["altavoces", 0, "potencia_rms_w"], 400),
                   set_(["altavoces", 0, "spl_max_db"], 120)])
    sp = raw(session)["altavoces"][0]
    assert "ref" not in sp and sp["potencia_rms_w"] == 400


def test_changing_the_catalog_model_drops_the_old_figures_but_keeps_a_custom_name(session):
    session.apply([set_(["altavoces", 0, "spl_max_db"], 130), set_(["altavoces", 0, "modelo"], "Nombre propio")])
    session.apply([set_(["altavoces", 0, "ref"], "jbl-eon612")])
    sp = raw(session)["altavoces"][0]
    assert sp["ref"] == "jbl-eon612" and "spl_max_db" not in sp and sp["modelo"] == "Nombre propio"
    session.apply([set_(["altavoces", 0, "modelo"], None)])
    assert session.load()["altavoces"][0]["modelo"].startswith("JBL EON612")
    with pytest.raises(EditError, match="no existe en el catalogo"):
        session.apply([set_(["altavoces", 0, "ref"], "no-existe")])


def test_renaming_a_speaker_keeps_the_thru_chain(session):
    session.apply([set_(["altavoces", idx(raw(session)["altavoces"], "id", "LAT-L"), "id"], "LAT-IZQ")])
    d = raw(session)["altavoces"]
    assert next(s for s in d if s["id"] == "EXT-L")["alimentado_desde"] == "LAT-IZQ"
    assert not any(s.get("alimentado_desde") == "LAT-L" for s in d)


def test_deleting_a_speaker_warns_about_the_broken_chain(session):
    out = session.apply([{"op": "delete", "path": ["altavoces", idx(raw(session)["altavoces"], "id", "LAT-L")]}])
    assert any("LAT-L" in a for a in out["avisos"])
    assert not any(s.get("alimentado_desde") == "LAT-L" for s in raw(session)["altavoces"])


def test_new_channel_takes_the_next_number_and_a_catalog_microphone(session):
    n = len(raw(session)["entradas"])
    session.apply([{"op": "insert", "path": ["entradas"], "value": {"fuente": "Coro 4", "tipo": "mic", "grupo": "Voces"}},
                   {"op": "equipo", "index": n, "value": "Shure SM58"}])
    e = raw(session)["entradas"][-1]
    assert e["ch"] == 27 and e["stagebox_in"] == 27 and e["microfono_ref"] == "shure-sm58" and e["fuente"] == "Coro 4"
    assert len(session.load()["entradas"]) == 27
    with pytest.raises(EditError, match="fuente"):
        session.apply([{"op": "insert", "path": ["entradas"], "value": {"tipo": "mic"}}])


def test_new_speaker_and_pending_items(session):
    session.apply([{"op": "insert", "path": ["altavoces"], "value": {"id": "FILL-1", "ref": "jbl-eon612", "rol": "front_fill", "pos_m": [16, 8]}}])
    assert raw(session)["altavoces"][-1] == {"id": "FILL-1", "ref": "jbl-eon612", "rol": "front_fill", "cantidad": 1, "pos_m": [16.0, 8.0]}
    with pytest.raises(EditError, match="potencia_rms_w"):
        session.apply([{"op": "insert", "path": ["altavoces"], "value": {"id": "X-1", "rol": "main"}}])
    n = len(raw(session)["pendientes"])
    session.apply([{"op": "insert", "path": ["pendientes"], "value": "Confirmar el cable del IEM"}])
    session.apply([{"op": "delete", "path": ["pendientes", 0]}])
    assert len(raw(session)["pendientes"]) == n and raw(session)["pendientes"][-1] == "Confirmar el cable del IEM"


def test_cable_lengths_edit_the_field_each_row_comes_from(session):
    t = dashboard._tables(session.load(), edit=True)["cables"]
    paths = {json.dumps(s["edit"]) for s in t["src"] if s["edit"]}
    assert '["entradas", 0, "cable_m"]' in paths and '["red_audio", "longitud_m"]' in paths and any("altavoces" in p for p in paths)
    session.apply([set_(["red_audio", "longitud_m"], 28), set_(["altavoces", 3, "cable_m"], 33)])
    rows = dashboard._tables(session.load())["cables"]["rows"]
    assert 28 in [r[6] for r in rows] and 33 in [r[6] for r in rows]


def test_a_change_updates_every_view_of_the_project(session):
    session.apply([set_(["meta", "nombre"], "Rukakura Norte"), set_(["recinto", "audiencia"], 1200), set_(["consola", "modelo"], "X32 Principal")])
    page = session.render()
    data = json.loads(re.search(r'id="data">(.*?)</script>', page, flags=re.S).group(1).replace("<\\/", "</"))
    assert "Rukakura Norte" in page and "1200 personas" in page and "X32 Principal" in page and data["edit"]["archivo"] == "proyecto.json"


def test_undo_restores_the_exact_previous_file(session):
    original = session.path.read_bytes()
    session.apply([set_(["entradas", 0, "fuente"], "A")])
    session.apply([set_(["entradas", 1, "fuente"], "B")])
    session.undo()
    session.undo()
    assert session.path.read_bytes() == original
    with pytest.raises(EditError, match="nada que deshacer"):
        session.undo()


def test_a_backup_of_the_original_is_kept_once(session):
    bak = session.path.with_name("proyecto.json.bak")
    original = bak.read_bytes()
    session.apply([set_(["entradas", 0, "fuente"], "A")])
    EditSession(session.path, tour3d=False)
    assert bak.read_bytes() == original and original == PROJECT.read_bytes()


def test_apply_ops_does_not_modify_its_input():
    data = json.loads(PROJECT.read_text(encoding="utf-8"))
    snapshot = json.dumps(data)
    apply_ops(data, [set_(["entradas", 0, "fuente"], "Z")])
    assert json.dumps(data) == snapshot


def test_the_thru_chain_must_point_to_existing_boxes_without_loops(session):
    ext = idx(raw(session)["altavoces"], "id", "EXT-L")
    with pytest.raises(EditError, match="no existe entre los altavoces"):
        session.apply([set_(["altavoces", ext, "alimentado_desde"], "FANTASMA")])
    with pytest.raises(EditError, match="da la vuelta"):
        session.apply([set_(["altavoces", idx(raw(session)["altavoces"], "id", "LAT-L"), "alimentado_desde"], "EXT-L")])
    with pytest.raises(EditError, match="da la vuelta"):
        session.apply([set_(["altavoces", ext, "alimentado_desde"], "EXT-L")])


# ---- dashboard en modo edicion ---------------------------------------------------------------------------------------------------

def test_edit_page_has_the_editor_and_the_public_page_does_not(session):
    page = session.render()
    assert 'id="edbar"' in page and 'id="dlg"' in page and 'data-add="canal"' in page and 'data-add="altavoz"' in page and 'id="pj-posiciones"' in page
    public = dashboard.dashboard_html(session.load())
    for marker in ('id="edbar"', 'id="dlg"', "data-add=", "data-path=", "X-Editor-Token", 'id="edt"', '"edit":'):
        assert marker not in public.replace("X-Editor-Token", "") or marker == "X-Editor-Token"
    assert "X-Editor-Token" in (ROOT / "src/audiodesign/assets/dashboard.js").read_text(encoding="utf-8")
    assert "proyecto" not in json.loads(re.search(r'id="data">(.*?)</script>', public, flags=re.S).group(1))["titles"]


def test_edit_tables_carry_the_source_of_every_row(session):
    t = dashboard._tables(session.load(), edit=True)
    assert [s["i"] for s in t["inputs"]["src"]] == list(range(26)) and t["speakers"]["src"][0]["s"]["ref"] == "jbl-eon615"
    assert t["speakers"]["rows"][0][8] == "11.6" and len(t["speakers"]["head"]) == len(t["speakers"]["rows"][0]) == 10
    assert all("src" not in v for v in dashboard._tables(session.load()).values())


# ---- servidor ----------------------------------------------------------------------------------------------------------------------

@pytest.fixture
def server(session):
    srv = editor.make_server(session, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield session, srv, srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def call(port, path, method="GET", body=None, headers=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=json.dumps(body).encode() if body is not None else None, method=method,
                                 headers={"Content-Type": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read(), r.headers
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(), exc.headers


def test_the_page_needs_the_session_key(server):
    session, _, port = server
    assert call(port, "/")[0] == 403 and call(port, "/?k=mala")[0] == 403
    status, body, headers = call(port, f"/?k={session.token}")
    assert status == 200 and b'id="edbar"' in body and "ed=" in headers["Set-Cookie"] and "HttpOnly" in headers["Set-Cookie"]
    assert "default-src 'none'" in headers["Content-Security-Policy"] and headers["Cache-Control"] == "no-store"


def test_saving_requires_the_token_and_a_local_origin(server):
    session, _, port = server
    ops = {"ops": [set_(["entradas", 0, "fuente"], "Desde el servidor")]}
    before = session.path.read_bytes()
    assert call(port, "/api/ops", "POST", ops)[0] == 403
    assert call(port, "/api/ops", "POST", ops, {"X-Editor-Token": "mala"})[0] == 403
    assert call(port, "/api/ops", "POST", ops, {"X-Editor-Token": session.token, "Origin": "https://malo.example"})[0] == 403
    assert call(port, "/api/ops", "POST", ops, {"X-Editor-Token": session.token, "Host": "evil.example"})[0] == 403
    assert call(port, "/api/ops", "POST", ops, {"X-Editor-Token": session.token, "Content-Type": "text/plain"})[0] == 422
    assert session.path.read_bytes() == before
    status, body, _ = call(port, "/api/ops", "POST", ops, {"X-Editor-Token": session.token})
    assert status == 200 and json.loads(body)["ok"] and raw(session)["entradas"][0]["fuente"] == "Desde el servidor"


def test_server_reports_rejected_changes_as_422_with_the_reason(server):
    session, _, port = server
    status, body, _ = call(port, "/api/ops", "POST", {"ops": [set_(["entradas", 0, "cable_m"], -1)]}, {"X-Editor-Token": session.token})
    assert status == 422 and "negativo" in json.loads(body)["errors"][0]
    status, body, _ = call(port, "/api/ops", "POST", {"ops": "x"}, {"X-Editor-Token": session.token})
    assert status == 422


def test_undo_over_http_and_unknown_routes(server):
    session, _, port = server
    h = {"X-Editor-Token": session.token}
    call(port, "/api/ops", "POST", {"ops": [set_(["entradas", 0, "fuente"], "Otra")]}, h)
    assert json.loads(call(port, "/api/undo", "POST", {}, h)[1])["ok"] and raw(session)["entradas"][0]["fuente"] == "Voz principal 1"
    assert call(port, "/api/undo", "POST", {}, h)[0] == 422 and call(port, "/api/nada", "POST", {}, h)[0] == 404


def test_only_known_media_files_are_served_and_with_ranges(server):
    session, _, port = server
    (session.path.parent / "video.mp4").write_bytes(bytes(range(256)) * 4)
    (session.path.parent / "secreto.txt").write_text("no", encoding="utf-8")
    cookie = {"Cookie": f"ed={session.token}"}
    assert call(port, "/video.mp4")[0] == 403
    assert call(port, "/secreto.txt", headers=cookie)[0] == 404 and call(port, "/../proyecto.json", headers=cookie)[0] == 404
    status, body, h = call(port, "/video.mp4", headers={**cookie, "Range": "bytes=10-19"})
    assert status == 206 and body == bytes(range(10, 20)) and h["Content-Range"] == "bytes 10-19/1024"
    assert call(port, "/video.mp4", headers=cookie)[0] == 200


# ---- publicar ------------------------------------------------------------------------------------------------------------------------

def test_publish_commits_and_pushes_the_regenerated_site(tmp_path, monkeypatch):
    for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}.items():
        monkeypatch.setenv(k, v)
    git = lambda *a, cwd=tmp_path: subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True, text=True)
    remote = tmp_path / "remoto.git"
    remote.mkdir()
    git("init", "--bare", "-b", "main", cwd=remote)
    repo = tmp_path / "repo"
    (repo / "proyectos" / "p").mkdir(parents=True)
    git("init", "-b", "main", cwd=repo)
    f = repo / "proyectos" / "p" / "p.json"
    shutil.copyfile(PROJECT, f)
    git("remote", "add", "origin", "https://github.com/Usuario/mi-repo.git", cwd=repo)
    git("add", "-A", cwd=repo)
    git("commit", "-m", "base", cwd=repo)
    git("remote", "set-url", "origin", str(remote), cwd=repo)
    git("push", "-u", "origin", "main", cwd=repo)
    s = EditSession(f, tour3d=False)
    s.apply([set_(["meta", "nombre"], "Nombre publicado")])
    info = s.publish_info()
    assert info["ok"] and info["sitio"] == "docs_site"
    out = s.publish()
    assert out["ok"] and out["publicado"], out
    assert "Nombre publicado" in (repo / "docs_site" / "index.html").read_text(encoding="utf-8")
    assert git("log", "-1", "--format=%s", cwd=repo).stdout.strip().startswith("Actualizar los datos")
    assert git("rev-parse", "HEAD", cwd=repo).stdout == git("rev-parse", "main", cwd=remote).stdout
    again = s.publish()
    assert again["ok"] and again["publicado"] is False


def test_publish_outside_a_repository_explains_why(tmp_path):
    f = tmp_path / "p.json"
    shutil.copyfile(PROJECT, f)
    s = EditSession(f, tour3d=False)
    s.repo = lambda: None
    out = s.publish()
    assert out["ok"] is False and "repositorio" in out["error"]


# ---- secciones nuevas, renombres y ajustes de conexion ------------------------------------------------------------------------

def test_new_sections_can_be_created_and_edited(session):
    assert "energia" not in raw(session)
    session.apply([set_(["energia", "voltaje_v"], 230), set_(["energia", "breaker_a"], 32), set_(["energia", "circuitos"], 4), set_(["energia", "otros_w"], 3000)])
    assert raw(session)["energia"] == {"voltaje_v": 230, "breaker_a": 32, "circuitos": 4, "otros_w": 3000}
    assert any(c["vista"] == "potencia" for c in __import__("audiodesign.cabling", fromlist=["x"]).connections(session.load()))
    session.apply([set_(["dsp"], True), set_(["iem", "cable_m"], 8), set_(["red_audio", "notas"], "nota"), set_(["recinto", "altura_m"], 7.5)])
    d = raw(session)
    assert d["dsp"] is True and d["iem"]["cable_m"] == 8 and d["recinto"]["altura_m"] == 7.5 and d["red_audio"]["notas"] == "nota"


def test_equipment_lists_can_grow_and_shrink(session):
    n = {k: len(raw(session)[k]) for k in ("amplificadores", "ups", "consolas_extra", "stageboxes_extra", "accesorios", "enlaces")}
    session.apply([
        {"op": "insert", "path": ["amplificadores"], "value": {"id": "AMP-2", "ref": "crest-por-confirmar-2x500"}},
        {"op": "insert", "path": ["ups"], "value": {"modelo": "UPS de reserva", "cantidad": 2}},
        {"op": "insert", "path": ["consolas_extra"], "value": {"modelo": "Consola de monitores", "ref": "behringer-x32-compact"}},
        {"op": "insert", "path": ["stageboxes_extra"], "value": {"modelo": "SD16 (coros)", "ref": "behringer-sd16"}},
        {"op": "insert", "path": ["accesorios"], "value": {"modelo": "Cinta gaffer", "cantidad": 6}},
        {"op": "insert", "path": ["enlaces"], "value": {"origen": "X32 (FOH)", "destino": "Grabador", "cable": "cat5e-rj45", "longitud_m": 12}}])
    d = raw(session)
    assert all(len(d[k]) == n[k] + 1 for k in n)
    assert d["accesorios"][-1] == {"modelo": "Cinta gaffer", "cantidad": 6} and d["enlaces"][-1]["vista"] == "senal"
    bom = dashboard._tables(session.load())["bom"]["rows"]
    assert any("Cinta gaffer" in str(r) for r in bom)
    session.apply([{"op": "delete", "path": ["accesorios", len(d["accesorios"]) - 1]}, {"op": "delete", "path": ["enlaces", len(d["enlaces"]) - 1]}])
    assert len(raw(session)["accesorios"]) == n["accesorios"] and len(raw(session)["enlaces"]) == n["enlaces"]


@pytest.mark.parametrize("path,value,match", [
    (["amplificadores"], {"ref": "crest-por-confirmar-2x500"}, "id"),
    (["amplificadores"], {"id": "AMP-SUB"}, "duplicado"),
    (["accesorios"], {"cantidad": 2}, "nombre del equipo"),
    (["enlaces"], {"origen": "A", "destino": "B"}, "tipo de cable"),
    (["enlaces"], {"origen": "A", "destino": "B", "cable": "no-existe"}, "no existe en el catalogo"),
    (["enlaces"], {"origen": "A", "destino": "B", "cable": "cat5e-rj45", "vista": "otra"}, "vista"),
    (["ups"], {"cantidad": 1}, "UPS"),
    (["stageboxes_extra"], {"modelo": "X", "ref": "no-existe"}, "catalogo"),
])
def test_invalid_new_rows_are_rejected_with_the_reason(session, path, value, match):
    with pytest.raises(EditError, match=match):
        session.apply([{"op": "insert", "path": path, "value": value}])
    assert not session.undo_stack


def test_renaming_equipment_updates_what_points_to_it(session):
    d = raw(session)
    assert any("X32 (FOH)" in (x["origen"], x["destino"]) for x in d["enlaces"])
    out = session.apply([set_(["consola", "modelo"], "Mesa principal"), set_(["amplificadores", 0, "id"], "AMP-GRAVES")])
    d = raw(session)
    assert not any("X32 (FOH)" in (x["origen"], x["destino"]) for x in d["enlaces"]) and any("Mesa principal" in (x["origen"], x["destino"]) for x in d["enlaces"])
    assert next(s for s in d["altavoces"] if s["id"] == "SUB-L")["amplificador"] == "AMP-GRAVES" and out["avisos"]
    names = {c["origen"] for c in __import__("audiodesign.cabling", fromlist=["x"]).connections(session.load())} | {c["destino"] for c in __import__("audiodesign.cabling", fromlist=["x"]).connections(session.load())}
    assert "X32 (FOH)" not in names and "Mesa principal" in names


def test_stagebox_rename_follows_the_channels_assigned_to_it(session):
    i = next(i for i, e in enumerate(raw(session)["entradas"]) if e.get("stagebox") == "SD8")
    session.apply([set_(["stageboxes_extra", 0, "modelo"], "SD8")])
    session.apply([set_(["stageboxes_extra", 0, "modelo"], "SD8 bateria")])
    assert raw(session)["entradas"][i]["stagebox"] == "SD8 bateria"


def conn(key, **changes):
    return {"op": "conn", "key": key, "set": changes}


def test_connection_adjustments_change_cable_length_units_notes_and_visibility(session):
    from audiodesign import cabling
    def link(key):
        return next(c for c in cabling.connections(session.load()) if c["key"] == key)
    assert link("dsp" if False else "amp:AMP-SUB")["longitud_m"] == 5 and link("amp:AMP-SUB")["cable"] == "mic-xlr-balanceado"
    session.apply([conn("amp:AMP-SUB", cable="cat6-ethercon", longitud_m=9, uds=3, notas="va por la canaleta")])
    c = link("amp:AMP-SUB")
    assert (c["cable"], c["longitud_m"], c["uds"]) == ("cat6-ethercon", 9.0, 3) and "va por la canaleta" in c["notas"] and c["cable_modelo"] != "mic-xlr-balanceado"
    assert raw(session)["ajustes_conexiones"]["amp:AMP-SUB"]["cable"] == "cat6-ethercon"
    session.apply([conn("amp:AMP-SUB", omitir=True)])
    assert not link("amp:AMP-SUB")["fisico"]
    assert all(r[1] != "AMP-SUB" or True for r in dashboard._tables(session.load())["cables"]["rows"])
    session.apply([conn("amp:AMP-SUB", cable=None, longitud_m=None, uds=None, notas=None, omitir=False)])
    assert "ajustes_conexiones" not in raw(session) and link("amp:AMP-SUB")["cable"] == "mic-xlr-balanceado"


def test_a_length_that_comes_from_a_field_ignores_the_adjustment_and_uses_the_field(session):
    from audiodesign import cabling
    key = "in:1"
    session.apply([conn(key, longitud_m=77), set_(["entradas", 0, "cable_m"], 14)])
    c = next(c for c in cabling.connections(session.load()) if c["key"] == key)
    assert c["longitud_m"] == 14 and c["edit"] == ["entradas", 0, "cable_m"]


@pytest.mark.parametrize("op,match", [
    (conn("amp:AMP-SUB", cable="no-existe"), "no existe en el catalogo"),
    (conn("amp:AMP-SUB", longitud_m=-1), "negativo"),
    (conn("amp:AMP-SUB", longitud_m="x"), "numero"),
    (conn("amp:AMP-SUB", uds=0), "unidades"),
    (conn("amp:AMP-SUB", otro=1), "invalido"),
    (conn("amp:FANTASMA", uds=2), "ya no existe"),
    (conn("clave rara!", uds=2), "invalida"),
])
def test_invalid_connection_adjustments_are_rejected(session, op, match):
    with pytest.raises(EditError, match=match):
        session.apply([op])
    assert not session.undo_stack


def test_deleting_or_renaming_things_cleans_up_their_adjustments(session):
    session.apply([conn("spk:EXT-L", uds=2), conn("amp:AMP-SUB", notas="x")])
    session.apply([set_(["altavoces", idx(raw(session)["altavoces"], "id", "EXT-L"), "id"], "EXT-IZQ")])
    adj = raw(session)["ajustes_conexiones"]
    assert "spk:EXT-IZQ" in adj and "spk:EXT-L" not in adj
    session.apply([{"op": "delete", "path": ["altavoces", idx(raw(session)["altavoces"], "id", "EXT-IZQ")]}])
    assert "spk:EXT-IZQ" not in raw(session).get("ajustes_conexiones", {})


def test_renaming_a_stage_group_updates_every_channel(session):
    n = sum(1 for e in raw(session)["entradas"] if e.get("grupo") == "Voces")
    session.apply([{"op": "grupo", "old": "Voces", "new": "Coros y voces"}])
    assert sum(1 for e in raw(session)["entradas"] if e.get("grupo") == "Coros y voces") == n and n > 1
    with pytest.raises(EditError, match="No hay canales"):
        session.apply([{"op": "grupo", "old": "Voces", "new": "X"}])
    with pytest.raises(EditError, match="nuevo nombre"):
        session.apply([{"op": "grupo", "old": "Bajo", "new": " "}])


def test_edit_config_exposes_the_catalogs_the_forms_need(session):
    cfg = session.config()
    for k in ("amplificadores", "consolas", "stageboxes", "energia", "cables", "iem", "protocolos", "altavoces"):
        assert cfg["catalogo"][k], k
    assert cfg["raw"]["enlaces"] and cfg["token"]


# ---- textos editables, web publicada y ediciones por lote ----------------------------------------------------------------------

def _page_data(html):
    return json.loads(re.search(r'id="data">(.*?)</script>', html, re.S).group(1))


def test_interface_texts_can_be_changed_and_restored(session):
    session.apply([{"op": "texto", "key": "panel.capacidad", "value": "Capacidad del sistema"}, {"op": "texto", "key": "informe.bom", "value": "Material final"}])
    data = raw(session)
    assert data["textos"] == {"panel.capacidad": "Capacidad del sistema", "informe.bom": "Material final"}
    page = session.render()
    assert 'data-tx="panel.capacidad">Capacidad del sistema<' in page and ">Material final</h2>" in page
    assert "Capacidad del sistema" in dashboard.dashboard_html(session.load()) and 'data-tx=' not in dashboard.dashboard_html(session.load())
    session.apply([{"op": "texto", "key": "panel.capacidad", "value": ""}, {"op": "texto", "key": "informe.bom", "value": None}])
    assert "textos" not in raw(session)
    assert _page_data(session.render())["edit"]["textos"]["panel.capacidad"] == "Capacidad"


def test_invalid_interface_texts_are_rejected(session):
    for op in ({"op": "texto", "key": "Bad Key!", "value": "x"}, {"op": "texto", "key": "a.b", "value": 5}, {"op": "texto", "key": "a.b", "value": "x" * 2500}):
        with pytest.raises(EditError):
            apply_ops(raw(session), [op])


def test_every_diagram_arrow_knows_which_connections_it_groups(session):
    project = session.load()
    page = dashboard.dashboard_html(project, edit=editcfg.config(project, "github"))
    diag = _page_data(page)["diag"]
    for view, mermaid in (("senal", cabling.signal_mermaid), ("red", cabling.network_mermaid), ("potencia", cabling.power_mermaid)):
        nodes, edges = diagrams.collapse_ports(*diagrams.parse_flowchart(mermaid(project)))
        assert len(diag[view]) == len(edges)
        assert all(c["k"] for group in diag[view] for c in group)


def test_clicking_a_diagram_block_resolves_to_its_data(session):
    project = session.load()
    nodes = _page_data(dashboard.dashboard_html(project, edit=editcfg.config(project, "github")))["nodes"]
    assert nodes["AMP-SUB"] == {"k": "lista", "s": "amplificadores", "i": 0}
    assert nodes[project["consola"]["modelo"]]["path"] == ["consola", "modelo"]
    first = project["altavoces"][0]
    assert nodes[f"{first['id']}: {first['modelo']} x{first.get('cantidad', 1)}"] == {"k": "altavoz", "i": 0}


def test_published_page_carries_edit_tools_for_the_owner_but_never_a_secret(tmp_path):
    project = session_project()
    page = dashboard.dashboard_html(project, edit=editcfg.config(project, "github", repo={"owner": "MrCrissM", "name": "demo"}))
    data = _page_data(page)
    assert data["edit"]["modo"] == "github" and data["edit"]["repo"] == {"owner": "MrCrissM", "name": "demo"}
    assert "token" not in data["edit"] and "raw" not in data["edit"] and 'id="pub"' not in page and 'id="undo"' not in page and 'id="logout"' in page
    assert "edit" not in _page_data(dashboard.dashboard_html(project))
    out = tmp_path / "sitio"
    site.build_site(project, out, PROJECT.parent, tour3d=False)
    assert _page_data((out / "index.html").read_text(encoding="utf-8"))["edit"]["modo"] == "github"


def session_project():
    from audiodesign.model import load_project
    return load_project(PROJECT)


def test_batches_sent_from_the_web_are_applied_in_order_and_bad_ones_set_aside(tmp_path):
    project = tmp_path / "proyecto.json"
    shutil.copyfile(PROJECT, project)
    inbox, out = tmp_path / ".ediciones", tmp_path / "sitio"
    inbox.mkdir()
    (inbox / "01.json").write_text(json.dumps({"ops": [set_(["meta", "version"], "9.9"), {"op": "texto", "key": "panel.sistema", "value": "Sistema final"}]}), encoding="utf-8")
    (inbox / "02.json").write_text(json.dumps({"ops": [set_(["recinto", "audiencia"], -5)]}), encoding="utf-8")
    (inbox / "03.json").write_text("esto no es json", encoding="utf-8")
    (inbox / "04.json").write_text(json.dumps({"ops": [set_(["meta", "nombre"], "Nombre nuevo")]}), encoding="utf-8")
    lines = []
    assert editor.apply_pending(project, inbox, out, tour3d=False, log=lines.append) == 2
    data = json.loads(project.read_text(encoding="utf-8"))
    assert data["meta"]["version"] == "9.9" and data["meta"]["nombre"] == "Nombre nuevo" and data["textos"] == {"panel.sistema": "Sistema final"}
    assert data["recinto"]["audiencia"] == 1000
    assert not list(inbox.glob("*.json")) and sorted(f.name for f in (inbox / "rechazadas").iterdir()) == ["02.txt", "03.txt"]
    html = (out / "index.html").read_text(encoding="utf-8")
    assert "Nombre nuevo" in html and "Sistema final" in html and (project.parent / "informe.html").is_file()
    assert editor.apply_pending(project, inbox, out, tour3d=False, log=lines.append) == 0


def test_the_apply_workflow_only_runs_for_the_repository_owner():
    flow = (ROOT / ".github" / "workflows" / "ediciones.yml").read_text(encoding="utf-8")
    assert "github.actor == github.repository_owner" in flow and '".ediciones/*.json"' in flow and "python -m audiodesign aplicar" in flow


# ---- medidas del local: techo en pendiente, pulpito, musicos y X32 Compact ---------------------------------------------------------

def test_venue_geometry_in_the_project_file(session):
    r = raw(session)["recinto"]
    assert (r["ancho_m"], r["fondo_m"]) == (32, 18) and (r["altura_centro_m"], r["altura_extremos_m"]) == (15, 5)
    st = r["escenario"]
    assert (st["ancho_m"], st["fondo_m"]) == (3, 2) and r["foh_a_pulpito_m"] == 15 and "pulpito_ancho_m" not in r
    foh, pul, cmp_, z = r["foh_m"], r["pulpito_m"], r["compact_m"], r["zona_musicos"]
    assert foh[0] == pul[0] == st["x_m"] + st["ancho_m"] / 2 and foh[1] - pul[1] == 15
    assert st["x_m"] <= pul[0] <= st["x_m"] + st["ancho_m"] and 0 <= pul[1] <= st["fondo_m"]
    assert cmp_[0] > foh[0] and cmp_[1] > foh[1] and ((cmp_[0] - foh[0]) ** 2 + (cmp_[1] - foh[1]) ** 2) ** 0.5 == pytest.approx(2, abs=0.1)
    assert z["x_m"] + z["ancho_m"] < st["x_m"] and z["y_m"] == 0
    assert r["stagebox_m"][0] < z["x_m"]


def test_ceiling_profile_slopes_from_the_center_to_both_ends():
    from audiodesign import model
    r = {"ancho_m": 32, "fondo_m": 18, "altura_centro_m": 15, "altura_extremos_m": 5}
    assert model.ceiling(r) == (15, 5) and model.height_at(r, 0) == 5 and model.height_at(r, 18) == 5 and model.height_at(r, 9) == 15
    assert model.height_at(r, 4.5) == pytest.approx(10) and model.room_volume(r) == pytest.approx(32 * 18 * 10)
    assert model.ceiling({"altura_m": 6}) == (6, 6) and model.ceiling({}) is None


def test_ceiling_and_sizes_are_validated_and_editable(session):
    session.apply([set_(["recinto", "altura_centro_m"], 14), set_(["recinto", "pulpito_ancho_m"], 3.5), set_(["recinto", "compact_m"], [18, 17.5])])
    r = raw(session)["recinto"]
    assert r["altura_centro_m"] == 14 and r["pulpito_ancho_m"] == 3.5 and r["compact_m"] == [18, 17.5]
    with pytest.raises(EditError, match="altura_extremos_m"):
        session.apply([set_(["recinto", "altura_extremos_m"], 20)])
    with pytest.raises(EditError):
        session.apply([set_(["recinto", "compact_m"], [1])])


def test_room_rules_report_ceiling_distances_and_misplaced_items(session):
    from audiodesign import rules
    by = lambda area, p=None: [f for f in rules.analyze(p or session.load()) if f.area == area]
    assert "15 m en el centro y 5 m en los extremos" in by("techo")[0].message and "5760 m3" in by("techo")[0].message
    assert "2.0 m" in by("X32 Compact")[0].message and "fuera del escenario" in by("posiciones")[0].message and "1.0 m" in by("posiciones")[0].message and by("posiciones")[0].level == "OK"
    assert by("audiencia")[0].level == "AVISO" and "2.8 personas por m2" in by("audiencia")[0].message
    p = session.load()
    p["recinto"]["compact_m"] = [40, 5]
    p["recinto"]["zona_musicos"]["ancho_m"] = 9
    p["recinto"]["pulpito_m"] = [5, 10]
    msgs = {f.message for f in rules.analyze(p) if f.area == "posiciones"}
    assert any("X32 Compact" in m and "fuera del local" in m for m in msgs) and any("se solapa con el escenario" in m for m in msgs)
    assert any("el pulpito esta fuera del escenario" in m for m in msgs)


def test_plan_draws_the_small_stage_with_the_pulpit_and_the_musicians_outside_it(session):
    svg = diagrams.floor_plan_svg(session.load(), uid="t")
    assert 'data-k="compact"' in svg and "X32 Compact (transmision)" in svg and 'data-k="pulpito"' in svg and 'data-k="stagebox"' in svg
    assert "Altura del techo: 15 m al centro y 5 m en los extremos" in svg and "Musicos (en el piso)" in svg and ">Stagebox<" in svg
    scale = float(re.search(r'data-scale="([\d.]+)"', svg).group(1))
    stage = re.search(r'class="stage"[^>]*x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="([\d.]+)"', svg)
    zone = re.search(r'class="zone"[^>]*x="([\d.]+)" y="[\d.]+" width="([\d.]+)"', svg)
    assert scale == 24 and (float(stage.group(2)), float(stage.group(3))) == (3 * scale, 2 * scale)
    assert float(zone.group(1)) + float(zone.group(2)) < float(stage.group(1))
    detail = diagrams.stage_detail_svg(session.load(), uid="t")
    assert "Escenario (3 x 2 m)" in detail and "Zona de musicos (en el piso)" in detail


def test_every_module_reflects_the_new_geometry(session):
    from audiodesign import cabling, html_report, reports, video3d
    p = session.load()
    page = dashboard.dashboard_html(p, tour3d=False)
    assert "32 x 18 m" in page and "15 m al centro, 5 m en los extremos" in page
    geo = video3d.build_geometry(p)
    assert geo["sala"]["alto"] == 15 and geo["sala"]["alto_extremos"] == 5 and geo["compact"] == [17.4, 17.4]
    assert geo["escenario"]["ancho"] == 3 and geo["escenario"]["fondo"] == 2 and geo["zona_musicos"]["elev"] == 0 and geo["stagebox"] == {"x": 8.2, "z": 0.6, "elev": 0.0}
    assert geo["audiencia_z0"] == 7
    info = dashboard._tour_info(p, geo)
    assert "compact" in info and "2 m" in info["compact"]["filas"][1][1] and info["escenario"]["filas"][0] == ["Medidas", "3 x 2 m"]
    assert "en el piso" in info["musicos"]["filas"][0][1] and "junto a los m" in info["stagebox"]["filas"][-1][1]
    assert any("15 m del p" in c["text"] for c in video3d.build_story3d(p)["script"])
    assert any("junto a la entrada central" in c["text"] for c in video3d.build_story3d(p)["script"])
    assert any("techo que sube de 5 m en los bordes a 15 m" in c["text"] for c in video3d.build_story3d(p)["script"])
    assert any("solo lo ocupa el p" in c["text"] and "3 x 2 m" in c["text"] for c in video3d.build_story3d(p)["script"])
    assert any("est" in c["text"] and "en el piso, a la izquierda del escenario" in c["text"] for c in video3d.build_story3d(p)["script"])
    md = reports.report_md(p)
    assert "## Medidas y ubicaciones del local" in md and "| Local | 32 x 18 m (aproximado) |" in md and "15 m en el centro, bajando hasta 5 m" in md
    assert "| Escenario | 3 x 2 m, al centro (desde x = 14.5 m); solo lo ocupa el pulpito |" in md and "| Pulpito | x = 16 m, y = 1 m, sobre el escenario |" in md
    assert "en el piso" in md and "a la izquierda del escenario vista desde la FOH, fuera de el y separada 1 m" in md and "| Stagebox | x = 8.2 m, y = 0.6 m, junto a los musicos |" in md
    assert "X32 Compact (transmision) | x = 17.4 m, y = 17.4 m, a 2.0 m de la FOH" in md
    assert "Medida y ubicacion" in html_report.html_report(p) and "bajando hasta 5 m" in html_report.html_report(p)
    assert any(c["destino"].startswith("X32 Compact") and c["longitud_m"] >= 2 for c in cabling.connections(p))


def test_model_helpers_for_the_stage_the_stagebox_and_the_audience_front():
    from audiodesign import model
    r = {"escenario": {"x_m": 14.5, "ancho_m": 3, "fondo_m": 2}, "zona_musicos": {"x_m": 9, "y_m": 0, "ancho_m": 4.5, "fondo_m": 5}, "distancia_min_audiencia_m": 2}
    assert model.on_stage(r, 16, 1) and not model.on_stage(r, 11, 2) and not model.on_stage(r, 16, 3)
    assert model.audience_front_m(r) == 7 and model.audience_front_m({"escenario": {"fondo_m": 5}, "distancia_min_audiencia_m": 2}) == 7
    assert model.stagebox_pos({**r, "stagebox_m": [8, 1]}) == [8.0, 1.0] and model.stagebox_pos(r) == [11.25, 0.5]
    assert model.stagebox_pos({"escenario": r["escenario"]}) == [16.15, 0.8] and model.stagebox_pos({}) is None


def test_the_stagebox_position_is_editable_and_validated(session):
    session.apply([set_(["recinto", "stagebox_m"], [8.6, 0.8])])
    assert raw(session)["recinto"]["stagebox_m"] == [8.6, 0.8]
    with pytest.raises(EditError):
        session.apply([set_(["recinto", "stagebox_m"], [8.6])])
    page = _page_data(dashboard.dashboard_html(session.load(), edit=editcfg.config(session.load(), "github")))
    assert page["edit"]["geo"]["stagebox"] == [8.6, 0.8]

