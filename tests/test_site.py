import re
from pathlib import Path

from audiodesign import site
from audiodesign.model import load_project

ROOT = Path(__file__).resolve().parents[1]
PROJ = ROOT / "proyectos" / "amplificacion_rukakura" / "amplificacion_rukakura.json"


def test_site_is_static_and_links_resolve(tmp_path):
    files = site.build_site(load_project(PROJ), tmp_path, PROJ.parent, with_mp4=False)
    names = {p.name for p in files}
    assert {"index.html", "dashboard.html", "informe.html", ".nojekyll"} <= names
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert not re.search(r"https?://|<script", index)
    for href in re.findall(r'href="([^"]+)"', index):
        assert (tmp_path / href).is_file(), href
    assert not list(tmp_path.glob("*.mp4"))


def test_site_skips_missing_videos(tmp_path):
    site.build_site(load_project(PROJ), tmp_path, tmp_path / "vacio")
    index = (tmp_path / "index.html").read_text(encoding="utf-8")
    assert "video_3d.html" not in index and "<video" not in index
