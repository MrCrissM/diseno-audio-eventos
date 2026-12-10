import json
import re
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from audiodesign import dashboard, editor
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
    ([set_(["energia", "x"], 1)], "seccion"),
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


def test_catalog_figures_cannot_be_overridden_for_catalog_speakers(session):
    with pytest.raises(EditError, match="catalogo"):
        session.apply([set_(["altavoces", 0, "spl_max_db"], 130)])
    session.apply([set_(["altavoces", 0, "ref"], ""), set_(["altavoces", 0, "sensibilidad_db"], 97), set_(["altavoces", 0, "potencia_rms_w"], 400),
                   set_(["altavoces", 0, "spl_max_db"], 120)])
    sp = raw(session)["altavoces"][0]
    assert "ref" not in sp and sp["potencia_rms_w"] == 400


def test_changing_the_catalog_model_drops_the_old_overrides(session):
    session.apply([set_(["altavoces", 0, "modelo"], "Nombre propio")])
    assert raw(session)["altavoces"][0]["modelo"] == "Nombre propio"
    session.apply([set_(["altavoces", 0, "ref"], "jbl-eon612")])
    sp = raw(session)["altavoces"][0]
    assert sp["ref"] == "jbl-eon612" and "modelo" not in sp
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
    session.apply([{"op": "insert", "path": ["altavoces"], "value": {"id": "FILL-1", "ref": "jbl-eon612", "rol": "front_fill", "pos_m": [35, 8]}}])
    assert raw(session)["altavoces"][-1] == {"id": "FILL-1", "ref": "jbl-eon612", "rol": "front_fill", "cantidad": 1, "pos_m": [35.0, 8.0]}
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
    assert t["speakers"]["rows"][0][8] == "30.6" and len(t["speakers"]["head"]) == len(t["speakers"]["rows"][0]) == 10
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
