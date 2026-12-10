"""Sitio estatico para publicar el proyecto online (GitHub Pages, Netlify, Cloudflare Pages...): el dashboard es la portada."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from . import cabling, dashboard, editcfg, html_report
from .reports import stage_plot_svg

OBSOLETE = ("video.html", "video_3d.html")
REDIRECT = ('<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Dashboard</title>'
            '<meta http-equiv="refresh" content="0; url=index.html"><link rel="canonical" href="index.html"></head>'
            '<body><p>El dashboard esta en <a href="index.html">index.html</a>.</p></body></html>')


def build_site(p: dict[str, Any], outdir: str | Path, source: str | Path | None = None, *, with_mp4: bool = True,
               tour3d: bool = True) -> list[Path]:
    """Genera el sitio en `outdir`. El dashboard (con el informe completo y el recorrido 3D) es `index.html`.

    Los videos MP4 requieren Node y ffmpeg para crearse, asi que se copian de `source` si ya existen.
    """
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(source) if source else None
    written: list[Path] = []

    def put(name: str, content: str) -> None:
        path = out / name
        path.write_text(content, encoding="utf-8")
        written.append(path)

    for name in ("video_3d.mp4", "video.mp4"):
        if with_mp4 and src and (src / name).is_file():
            shutil.copyfile(src / name, out / name)
            written.append(out / name)
        elif not with_mp4:
            (out / name).unlink(missing_ok=True)
    for name in OBSOLETE:
        (out / name).unlink(missing_ok=True)

    put("stage_plot.svg", stage_plot_svg(p))
    put("bom.csv", cabling.bom_csv(p))
    put("informe.html", html_report.html_report(p))
    put(".nojekyll", "")
    repo = editcfg.repo_from_git(src or out)
    put("index.html", dashboard.dashboard_html(p, tour3d=tour3d, media=dashboard.detect_media(out), edit=editcfg.config(p, "github", repo=repo)))
    put("dashboard.html", REDIRECT)
    return written
