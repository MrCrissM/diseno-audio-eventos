import json
import shutil
import subprocess
import threading
from pathlib import Path

import pytest

from audiodesign import dashboard, editcfg, editor, video3d
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"
HAVE_BROWSER = bool(shutil.which("node")) and all((video3d.TOOLS / "node_modules" / m).exists() for m in ("three", "esbuild", "playwright-core"))
pytestmark = pytest.mark.skipif(not HAVE_BROWSER, reason="faltan node, three, esbuild o playwright-core en tools/video")


def test_dashboard_works_in_a_real_browser_with_webgl(tmp_path):
    """Navegacion, filtros, CSV, planta, visor 3D (recorrido, seleccion, capas), informe, busqueda global, modo oscuro, impresion y movil."""
    page = tmp_path / "dashboard.html"
    page.write_text(dashboard.dashboard_html(load_project(PROJECT), tour3d=True), encoding="utf-8")
    res = subprocess.run(["node", str(ROOT / "tests" / "js" / "dashboard_e2e.mjs"), str(page)], capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
    assert res.returncode == 0 and "TODO OK" in res.stdout, res.stdout[-3000:] + res.stderr[-1500:]


def test_templates_without_room_geometry_load_without_errors(tmp_path):
    """Un proyecto sin medidas del local no tiene planta ni recorrido 3D, pero el dashboard debe abrir sin errores de JavaScript."""
    page = tmp_path / "plantilla.html"
    page.write_text(dashboard.dashboard_html(load_project(ROOT / "templates" / "conferencia.json"), tour3d=True), encoding="utf-8")
    probe = tmp_path / "probe.mjs"
    base = (video3d.TOOLS / "node_modules" / "playwright-core" / "index.mjs").as_uri()
    probe.write_text(
        f"import {{ chromium }} from {json.dumps(base)};\n"
        "const b = await chromium.launch({ headless: true });\nconst p = await b.newPage(); const errs = [];\n"
        "p.on('pageerror', e => errs.push(e.message));\n"
        f"await p.goto({json.dumps(page.as_uri())});\n"
        "const views = await p.$$eval('button.nav', (n) => n.map((x) => x.dataset.v));\n"
        "for (const v of views) { await p.click(`button.nav[data-v=\"${v}\"]`); }\n"
        "console.log(JSON.stringify({ views, errs })); await b.close();\n", encoding="utf-8")
    res = subprocess.run(["node", str(probe)], capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout.strip().splitlines()[-1])
    assert out["errs"] == [] and "recorrido" not in out["views"] and "informe" in out["views"]


def test_local_editor_works_end_to_end_in_a_real_browser(tmp_path):
    """Editar celdas, formularios, fichas de altavoz, canales, pendientes y cables; todo se refleja en tablas, informe, planta y 3D; deshacer y solo lectura."""
    copy = tmp_path / "proyecto.json"
    shutil.copyfile(PROJECT, copy)
    session = editor.EditSession(copy, tour3d=True)
    srv = editor.make_server(session, 0)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        url = f"http://127.0.0.1:{srv.server_address[1]}/?k={session.token}"
        res = subprocess.run(["node", str(ROOT / "tests" / "js" / "editor_e2e.mjs"), url], capture_output=True, text=True, timeout=600,
                             encoding="utf-8", errors="replace")
    finally:
        srv.shutdown()
        srv.server_close()
    assert res.returncode == 0 and "TODO OK" in res.stdout, res.stdout[-3500:] + res.stderr[-1500:]
    final = json.loads(copy.read_text(encoding="utf-8"))
    assert final["meta"]["nombre"] == "Rukakura Norte" and final["recinto"]["audiencia"] == 1200 and final["entradas"][0]["fuente"] == "Voz solista"


def test_published_page_edit_button_requires_the_repository_owner(tmp_path):
    """La web publicada tiene boton Editar: solo entra quien tenga un token de GitHub del propietario con permiso de escritura (GitHub simulado)."""
    project = load_project(PROJECT)
    page = tmp_path / "index.html"
    page.write_text(dashboard.dashboard_html(project, tour3d=False, edit=editcfg.config(project, "github", repo={"owner": "MrCrissM", "name": "diseno-audio-eventos"})), encoding="utf-8")
    res = subprocess.run(["node", str(ROOT / "tests" / "js" / "github_e2e.mjs"), str(page)], capture_output=True, text=True, timeout=300, encoding="utf-8", errors="replace")
    assert res.returncode == 0 and "TODO OK" in res.stdout, res.stdout[-3500:] + res.stderr[-1500:]

