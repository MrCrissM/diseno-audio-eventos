import json
import shutil
import subprocess
from pathlib import Path

import pytest

from audiodesign import dashboard, video3d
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
