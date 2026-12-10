"""CLI: python -m audiodesign <comando> ..."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import acoustics as ac
from . import catalog, reports, rules
from .model import ProjectError, load_project, save_project

TEMPLATES = Path(__file__).resolve().parents[2] / "templates"


def _cmd_new(args: argparse.Namespace) -> int:
    src = TEMPLATES / f"{args.tipo}.json"
    dst = Path(args.salida)
    if dst.exists():
        print(f"Ya existe {dst}", file=sys.stderr)
        return 1
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    print(f"Proyecto creado: {dst}")
    return 0


def _cmd_check(args: argparse.Namespace) -> int:
    findings = rules.analyze(load_project(args.proyecto))
    for f in findings:
        print(f)
    return 1 if any(f.level == rules.ERROR for f in findings) else 0


def _cmd_report(args: argparse.Namespace) -> int:
    p = load_project(args.proyecto)
    for path in reports.write_all(p, args.salida):
        print(f"Generado: {path}")
    return 0


def _cmd_dashboard(args: argparse.Namespace) -> int:
    from . import dashboard

    out = Path(args.salida)
    out.mkdir(parents=True, exist_ok=True)
    path = out / "dashboard.html"
    path.write_text(dashboard.dashboard_html(load_project(args.proyecto), tour3d=not args.sin_3d, media=dashboard.detect_media(out)), encoding="utf-8")
    print(f"Generado: {path}")
    if args.abrir:
        import webbrowser

        webbrowser.open(path.resolve().as_uri())
    return 0


def _cmd_editar(args: argparse.Namespace) -> int:
    from . import editor

    try:
        editor.serve(args.proyecto, port=args.puerto, open_browser=not args.no_abrir, site_dir=args.sitio, tour3d=not args.sin_3d)
    except (editor.EditError, ProjectError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_aplicar(args: argparse.Namespace) -> int:
    from . import editor

    project = args.proyecto
    if not project:
        found = sorted(Path("proyectos").glob("*/*.json"))
        if len(found) != 1:
            print("Error: indica el proyecto con --proyecto (hay " + str(len(found)) + " candidatos en proyectos/).", file=sys.stderr)
            return 2
        project = str(found[0])
    try:
        editor.apply_pending(project, args.ediciones, args.sitio, tour3d=not args.sin_3d)
    except (editor.EditError, ProjectError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    return 0


def _cmd_publicar(args: argparse.Namespace) -> int:
    from . import site

    proj = load_project(args.proyecto)
    source = Path(args.origen) if args.origen else Path(args.proyecto).resolve().parent
    files = site.build_site(proj, args.salida, source, with_mp4=not args.sin_mp4, tour3d=not args.sin_3d)
    total = sum(p.stat().st_size for p in files)
    for path in files:
        print(f"Generado: {path}")
    print(f"Sitio listo en {args.salida} ({total / 1e6:.1f} MB)")
    return 0


def _cmd_video(args: argparse.Namespace) -> int:
    from . import video

    if args.listar_voces:
        from . import narration

        try:
            voices = narration.list_voices(args.motor)
            default = narration.pick_voice(voices, engine=args.motor)
        except narration.NarrationError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        for v in voices:
            mark = "  <- por defecto" if v == default else ""
            print(f"{v['name']:<20} {v.get('engine', 'windows'):<8} {v['lang']:<6} {v['gender']}{mark}")
        return 0
    proj = load_project(args.proyecto)
    out = Path(args.salida)
    if args.tres_d:
        from . import video3d

        out.mkdir(parents=True, exist_ok=True)
        try:
            if args.solo_html:
                video3d.build_bundle()
                (out / "video_3d.html").write_text(video3d.page3d(proj), encoding="utf-8")
                print(f"Generado: {out / 'video_3d.html'}")
                return 0
            stills = [float(x) for x in args.fotogramas.split(",")] if args.fotogramas else None
            res = video3d.render_video3d(proj, out, fps=args.fps, scale=args.escala, stills=stills, narrate=not args.sin_voz,
                                         voice=args.voz, rate=args.ritmo, engine=args.motor, gpu=args.gpu)
        except video3d.Video3DError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 2
        print(f"Generado: {res}")
        return 0
    if args.solo_html:
        out.mkdir(parents=True, exist_ok=True)
        (out / "video.html").write_text(video.video_html(proj), encoding="utf-8")
        print(f"Generado: {out / 'video.html'}")
        return 0
    try:
        stills = [float(x) for x in args.fotogramas.split(",")] if args.fotogramas else None
        res = video.render_video(proj, out, fps=args.fps, scale=args.escala, stills=stills, narrate=not args.sin_voz, voice=args.voz, rate=args.ritmo, engine=args.motor)
    except video.VideoError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    print(f"Generado: {res}")
    return 0


def _cmd_delays(args: argparse.Namespace) -> int:
    for d in rules.compute_delays(load_project(args.proyecto)):
        print(f"{d['id']:<12} {d['rol']:<10} {d['distancia_m']:>7} m  {d['delay_ms']:>7} ms  {d['nota']}")
    return 0


def _cmd_calc(args: argparse.Namespace) -> int:
    if args.que == "spl":
        print(f"{ac.spl_at_distance(args.sens, args.watts, args.dist, args.n):.1f} dB SPL")
    elif args.que == "potencia":
        print(f"{ac.required_power_w(args.spl, args.sens, args.dist, args.headroom, args.n):.0f} W por caja")
    elif args.que == "delay":
        print(f"{ac.delay_ms(args.dist, args.temp):.1f} ms")
    elif args.que == "pagnag":
        pag = ac.pag_db(args.d0, args.d1, args.d2, args.d4, args.nom)
        nag = ac.nag_db(args.d0, args.d3)
        print(f"PAG {pag:.1f} dB | NAG {nag:.1f} dB | margen {pag - nag:+.1f} dB")
    elif args.que == "rt60":
        print(f"{ac.rt60_sabine(args.volumen, args.absorcion):.2f} s")
    return 0


def _cmd_catalogo(args: argparse.Namespace) -> int:
    acc = args.accion
    if acc == "listar":
        if not args.categoria:
            for cat in catalog.CATEGORIAS:
                print(f"{cat:<16} {len(catalog.load(cat)):>4}")
            return 0
        for item in catalog.load(args.categoria).values():
            print(f"{item['id']:<36} {catalog.label(item) or item.get('modelo', '')}  [{catalog.status(item)}]")
        return 0
    if acc == "buscar":
        hits = catalog.search(" ".join(args.texto), args.categoria)
        for cat, item in hits:
            print(f"{cat:<15} {item['id']:<36} {catalog.label(item) or item.get('modelo', '')}")
        print(f"{len(hits)} resultado(s)")
        return 0 if hits else 1
    if acc == "ver":
        item = catalog.get(args.categoria, args.id)
        if not item:
            print(f"No existe {args.categoria}/{args.id}", file=sys.stderr)
            return 1
        print(json.dumps({**item, "_estado": catalog.status(item)}, ensure_ascii=False, indent=2))
        return 0
    if acc == "validar":
        errs = catalog.validate_catalog()
        for e in errs:
            print(f"[ERROR] {e}")
        print("Catalogo valido" if not errs else f"{len(errs)} error(es)")
        return 1 if errs else 0
    if acc == "estado":
        print(f"{'categoria':<16} {'verificado':>10} {'a_verificar':>12} {'orientativo':>12}")
        for cat, c in catalog.status_summary().items():
            print(f"{cat:<16} {c['verificado']:>10} {c['a_verificar']:>12} {c['orientativo']:>12}")
        return 0
    if acc == "importar":
        if bool(args.fuente_url) != bool(args.fecha):
            print("--fuente-url y --fecha deben indicarse juntos", file=sys.stderr)
            return 2
        res = catalog.import_items(args.categoria, args.archivo, args.fuente_url, args.fecha, args.actualizar, args.simular)
        for k, v in res.items():
            print(f"{k}: {len(v)}" + (f"  {', '.join(v[:8])}{' ...' if len(v) > 8 else ''}" if v else ""))
        if args.simular:
            print("(simulacion: no se escribio nada)")
        return 1 if res["errores"] else 0
    return 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="audiodesign", description="Diseno de sistemas de audio para conciertos y conferencias")
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("new", help="crear proyecto desde plantilla")
    s.add_argument("tipo", choices=["concierto", "conferencia"])
    s.add_argument("salida")
    s.set_defaults(fn=_cmd_new)

    for name, fn, hlp in (("check", _cmd_check, "validar diseno"), ("delays", _cmd_delays, "calcular retardos")):
        s = sub.add_parser(name, help=hlp)
        s.add_argument("proyecto")
        s.set_defaults(fn=fn)

    s = sub.add_parser("report", help="generar documentos")
    s.add_argument("proyecto")
    s.add_argument("-o", "--salida", default="salida")
    s.set_defaults(fn=_cmd_report)

    s = sub.add_parser("dashboard", help="generar el dashboard interactivo (un solo HTML)")
    s.add_argument("proyecto")
    s.add_argument("-o", "--salida", default="salida")
    s.add_argument("--abrir", action="store_true", help="abrir en el navegador")
    s.add_argument("--sin-3d", action="store_true", help="no incluir el recorrido 3D (no requiere Node.js; el archivo pesa mucho menos)")
    s.set_defaults(fn=_cmd_dashboard)

    s = sub.add_parser("editar", help="abrir el dashboard en modo edicion (solo en este equipo): cambia datos y se actualiza todo el proyecto")
    s.add_argument("proyecto")
    s.add_argument("--puerto", type=int, default=8765, help="puerto local (por defecto 8765; si esta ocupado se prueba el siguiente)")
    s.add_argument("--sitio", help="carpeta del sitio publicable (por defecto docs_site en la raiz del repositorio)")
    s.add_argument("--sin-3d", action="store_true", help="no incluir el recorrido 3D (no requiere Node.js)")
    s.add_argument("--no-abrir", action="store_true", help="no abrir el navegador automaticamente")
    s.set_defaults(fn=_cmd_editar)

    s = sub.add_parser("aplicar", help="aplicar al proyecto las ediciones enviadas desde la web publicada (lo usa el workflow de GitHub)")
    s.add_argument("--proyecto", help="JSON del proyecto (por defecto, el unico de proyectos/)")
    s.add_argument("--ediciones", default=".ediciones", help="carpeta con los lotes de cambios (por defecto .ediciones)")
    s.add_argument("--sitio", default="docs_site", help="carpeta del sitio a regenerar (por defecto docs_site)")
    s.add_argument("--sin-3d", action="store_true", help="no incluir el recorrido 3D")
    s.set_defaults(fn=_cmd_aplicar)

    s = sub.add_parser("publicar", help="generar un sitio estatico (index.html) para publicar online gratis")
    s.add_argument("proyecto")
    s.add_argument("-o", "--salida", default="docs_site", help="carpeta del sitio (por defecto docs_site)")
    s.add_argument("--origen", help="carpeta con video.mp4 y video_3d.mp4 ya generados (por defecto, la del proyecto)")
    s.add_argument("--sin-mp4", action="store_true", help="no incluir los MP4 (el sitio pesa mucho menos)")
    s.add_argument("--sin-3d", action="store_true", help="no incluir el recorrido 3D interactivo (no requiere Node.js)")
    s.set_defaults(fn=_cmd_publicar)

    s = sub.add_parser("video", help="video explicativo del proyecto (MP4); requiere Node, ffmpeg y tools/video")
    s.add_argument("proyecto")
    s.add_argument("-o", "--salida", default="salida")
    s.add_argument("--fps", type=int, default=30)
    s.add_argument("--escala", type=float, default=1.5, help="1 = 1280x720, 1.5 = 1920x1080")
    s.add_argument("--solo-html", action="store_true", help="solo generar video.html (se reproduce en el navegador)")
    s.add_argument("--fotogramas", help="segundos separados por comas: guarda PNG sueltos en vez del video")
    s.add_argument("--3d", dest="tres_d", action="store_true", help="genera el recorrido 3D (video_3d.mp4) en vez del video 2D")
    s.add_argument("--gpu", action="store_true", help="con --3d: usa la GPU del equipo en lugar del render por software (mas rapido)")
    s.add_argument("--sin-voz", action="store_true", help="video sin narracion")
    s.add_argument("--voz", help="nombre de la voz (ver --listar-voces); por defecto ef_dora si la voz neuronal esta instalada, si no Laura")
    s.add_argument("--motor", choices=("kokoro", "windows"), help="motor de voz: kokoro (neuronal, local) o windows (voces del sistema)")
    s.add_argument("--ritmo", type=float, default=None, help="velocidad de la voz; por defecto 1.0 con kokoro y 1.15 con windows")
    s.add_argument("--listar-voces", action="store_true", help="muestra las voces instaladas y termina")
    s.set_defaults(fn=_cmd_video)

    s = sub.add_parser("calc", help="calculadoras rapidas")
    cs = s.add_subparsers(dest="que", required=True)
    c = cs.add_parser("spl")
    c.add_argument("--sens", type=float, required=True)
    c.add_argument("--watts", type=float, required=True)
    c.add_argument("--dist", type=float, required=True)
    c.add_argument("--n", type=int, default=1)
    c = cs.add_parser("potencia")
    c.add_argument("--spl", type=float, required=True)
    c.add_argument("--sens", type=float, required=True)
    c.add_argument("--dist", type=float, required=True)
    c.add_argument("--headroom", type=float, default=8.0)
    c.add_argument("--n", type=int, default=1)
    c = cs.add_parser("delay")
    c.add_argument("--dist", type=float, required=True)
    c.add_argument("--temp", type=float, default=20.0)
    c = cs.add_parser("pagnag")
    for k in ("d0", "d1", "d2", "d3", "d4"):
        c.add_argument(f"--{k}", type=float, required=True)
    c.add_argument("--nom", type=int, default=1)
    c = cs.add_parser("rt60")
    c.add_argument("--volumen", type=float, required=True)
    c.add_argument("--absorcion", type=float, required=True)
    s.set_defaults(fn=_cmd_calc)

    s = sub.add_parser("catalogo", help="consultar y mantener el catalogo de equipos")
    cs = s.add_subparsers(dest="accion", required=True)
    c = cs.add_parser("listar", help="categorias o items de una categoria")
    c.add_argument("categoria", nargs="?", choices=catalog.CATEGORIAS)
    c = cs.add_parser("buscar", help="buscar por texto")
    c.add_argument("texto", nargs="+")
    c.add_argument("-c", "--categoria", choices=catalog.CATEGORIAS)
    c = cs.add_parser("ver", help="mostrar un item")
    c.add_argument("categoria", choices=catalog.CATEGORIAS)
    c.add_argument("id")
    cs.add_parser("validar", help="validar integridad del catalogo")
    cs.add_parser("estado", help="resumen verificado / a verificar / orientativo")
    c = cs.add_parser("importar", help="importar items desde CSV o JSON")
    c.add_argument("categoria", choices=catalog.CATEGORIAS)
    c.add_argument("archivo")
    c.add_argument("--fuente-url", help="URL de la hoja de datos del fabricante")
    c.add_argument("--fecha", help="fecha de verificacion AAAA-MM-DD")
    c.add_argument("--actualizar", action="store_true", help="actualizar ids existentes")
    c.add_argument("--simular", action="store_true", help="no escribir, solo informar")
    s.set_defaults(fn=_cmd_catalogo)
    return ap


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.fn(args)
    except (ProjectError, catalog.CatalogError) as exc:
        print(exc, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
