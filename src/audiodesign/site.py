"""Sitio estatico para publicar el proyecto online (GitHub Pages, Netlify, Cloudflare Pages...): el dashboard es la portada."""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import cabling, dashboard, editcfg, html_report
from .reports import stage_plot_svg

OBSOLETE = ("video.html", "video_3d.html")
REDIRECT = ('<!DOCTYPE html><html lang="es"><head><meta charset="utf-8"><title>Dashboard</title>'
            '<meta http-equiv="refresh" content="0; url=index.html"><link rel="canonical" href="index.html"></head>'
            '<body><p>El dashboard esta en <a href="index.html">index.html</a>.</p></body></html>')


def compress_video(src: Path, dst: Path) -> bool:
    """Recomprime un MP4 para la web (H.264, CRF 28, audio AAC 96 kbps, listo para reproducir sin descargarlo entero). Devuelve False si no hay ffmpeg o falla."""
    from .video import find_ffmpeg

    ff = find_ffmpeg()
    if not ff:
        return False
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    cmd = [ff, "-y", "-loglevel", "error", "-i", str(src), "-c:v", "libx264", "-preset", "slow", "-crf", "28", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", "-c:a", "aac", "-b:a", "96k", str(tmp)]
    try:
        res = subprocess.run(cmd, capture_output=True, timeout=1800)
    except (OSError, subprocess.SubprocessError):
        tmp.unlink(missing_ok=True)
        return False
    if res.returncode != 0 or not tmp.is_file() or tmp.stat().st_size == 0:
        tmp.unlink(missing_ok=True)
        return False
    tmp.replace(dst)
    return True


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
            dst = out / name
            if dst.is_file() and dst.stat().st_mtime >= (src / name).stat().st_mtime:
                pass  # ya esta comprimido y el original no cambio: no se vuelve a generar (evita archivos nuevos en el historial)
            elif not compress_video(src / name, dst):
                shutil.copyfile(src / name, dst)
            written.append(dst)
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
