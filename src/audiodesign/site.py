"""Sitio estatico para publicar el proyecto online (GitHub Pages, Netlify, Cloudflare Pages...)."""

from __future__ import annotations

import html
import shutil
from pathlib import Path
from typing import Any

from . import cabling, dashboard, html_report, rules
from .reports import stage_plot_svg

PAGES = (
    ("dashboard.html", "Dashboard interactivo", "Resumen, hallazgos, planta, diagramas y tablas con buscador."),
    ("informe.html", "Informe completo", "Documento tecnico imprimible: diseno, cableado, red, electrica y BOM."),
    ("video.html", "Video explicativo (navegador)", "Presentacion 2D con controles y barra de tiempo, sin voz."),
    ("video_3d.html", "Recorrido 3D (navegador)", "Camara 3D por la sala, sin voz. Pesa mas: cargalo con buena conexion."),
)
VIDEOS = (
    ("video.mp4", "Video explicativo con narracion"),
    ("video_3d.mp4", "Recorrido 3D con narracion"),
)
EXTRAS = (
    ("stage_plot.svg", "Stage plot (SVG)"),
    ("bom.csv", "Lista de material (CSV)"),
)

_CSS = """
:root{color-scheme:light dark;--bg:#f6f7f9;--fg:#1c2330;--card:#fff;--bd:#d9dee7;--ac:#1f6feb;--mut:#5b6678}
@media(prefers-color-scheme:dark){:root{--bg:#10151d;--fg:#e6eaf0;--card:#18202b;--bd:#2c3747;--ac:#58a6ff;--mut:#9aa7b8}}
*{box-sizing:border-box}body{margin:0;font:16px/1.5 system-ui,Segoe UI,sans-serif;background:var(--bg);color:var(--fg)}
main{max-width:960px;margin:0 auto;padding:32px 20px 64px}h1{margin:0 0 4px;font-size:2rem}h2{margin:36px 0 12px;font-size:1.2rem}
.sub{color:var(--mut);margin:0 0 20px}.kpi{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 8px}
.kpi span{background:var(--card);border:1px solid var(--bd);border-radius:999px;padding:4px 12px;font-size:.9rem}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:14px}
a.card{display:block;background:var(--card);border:1px solid var(--bd);border-radius:10px;padding:16px;color:inherit;text-decoration:none}
a.card:hover,a.card:focus-visible{border-color:var(--ac);outline:none}a.card b{color:var(--ac)}a.card p{margin:6px 0 0;color:var(--mut);font-size:.92rem}
video{width:100%;max-height:70vh;background:#000;border-radius:10px}figure{margin:0 0 20px}figcaption{margin-top:6px;color:var(--mut);font-size:.9rem}
ul{padding-left:20px}footer{margin-top:40px;color:var(--mut);font-size:.85rem}
"""


def _kpis(p: dict[str, Any], findings: list[rules.Finding]) -> list[str]:
    meta = p.get("meta", {})
    out = []
    if meta.get("tipo"):
        out.append(f"Tipo: {meta['tipo']}")
    rec = p.get("recinto", {})
    if rec.get("audiencia"):
        out.append(f"Audiencia: {rec['audiencia']}")
    out.append(f"Entradas: {len(p.get('entradas', []))}")
    out.append(f"Errores: {sum(f.level == rules.ERROR for f in findings)}")
    out.append(f"Avisos: {sum(f.level == rules.WARN for f in findings)}")
    return out


def index_html(p: dict[str, Any], pages: list[tuple[str, str, str]], videos: list[tuple[str, str]],
               extras: list[tuple[str, str]], findings: list[rules.Finding]) -> str:
    name = html.escape(p.get("meta", {}).get("nombre") or "Proyecto de audio")
    cards = "".join(
        f'<a class="card" href="{html.escape(f)}"><b>{html.escape(t)}</b><p>{html.escape(d)}</p></a>' for f, t, d in pages
    )
    vids = "".join(
        f'<figure><video controls preload="none" src="{html.escape(f)}"></video><figcaption>{html.escape(t)} '
        f'(<a href="{html.escape(f)}">abrir o descargar</a>)</figcaption></figure>' for f, t in videos
    )
    links = "".join(f'<li><a href="{html.escape(f)}">{html.escape(t)}</a></li>' for f, t in extras)
    kpis = "".join(f"<span>{html.escape(k)}</span>" for k in _kpis(p, findings))
    return (
        '<!DOCTYPE html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{name}</title><style>{_CSS}</style></head><body><main>"
        f'<h1>{name}</h1><p class="sub">Diseno de audio, amplificacion e instrumentacion.</p>'
        f'<div class="kpi">{kpis}</div>'
        f'<h2>Documentos</h2><div class="grid">{cards}</div>'
        + (f"<h2>Videos</h2>{vids}" if vids else "")
        + (f"<h2>Descargas</h2><ul>{links}</ul>" if links else "")
        + "<footer>Los datos del catalogo son orientativos y las posiciones, estimadas. "
        "Contrastar con las hojas de datos del fabricante y confirmar en sitio.</footer></main></body></html>"
    )


def build_site(p: dict[str, Any], outdir: str | Path, source: str | Path | None = None, *,
               with_mp4: bool = True) -> list[Path]:
    """Genera el sitio en `outdir`. Los HTML autonomos se regeneran desde el proyecto; los videos
    (que requieren Node/ffmpeg) se copian de `source` si ya existen."""
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    src = Path(source) if source else None
    written: list[Path] = []

    def put(name: str, content: str) -> None:
        path = out / name
        path.write_text(content, encoding="utf-8")
        written.append(path)

    def copy(name: str) -> bool:
        if not src or not (src / name).is_file():
            return False
        shutil.copyfile(src / name, out / name)
        written.append(out / name)
        return True

    put("dashboard.html", dashboard.dashboard_html(p))
    put("informe.html", html_report.html_report(p))
    put("stage_plot.svg", stage_plot_svg(p))
    put("bom.csv", cabling.bom_csv(p))
    put(".nojekyll", "")

    pages = [("dashboard.html", *PAGES[0][1:]), ("informe.html", *PAGES[1][1:])]
    pages += [pg for pg in PAGES[2:] if copy(pg[0])]
    videos = [v for v in VIDEOS if with_mp4 and copy(v[0])]
    put("index.html", index_html(p, pages, videos, list(EXTRAS), rules.analyze(p)))
    return written
