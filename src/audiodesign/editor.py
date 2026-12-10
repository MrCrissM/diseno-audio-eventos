"""Editor local del proyecto.

Levanta un servidor en 127.0.0.1 que sirve el dashboard con edicion. Cada cambio se valida, se guarda en el JSON del proyecto
(sin tocar los datos que vienen del catalogo) y el dashboard se regenera, de modo que tablas, graficos, informe y 3D se
actualizan juntos. Solo se puede editar desde este equipo: la web publicada es de solo lectura.
"""

from __future__ import annotations

import copy
import hmac
import json
import os
import re
import secrets
import subprocess
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Callable
from urllib.parse import parse_qs, unquote, urlsplit

from . import cabling, catalog, dashboard, model, reports, rules, site

SECTIONS = ("meta", "recinto", "consola", "stagebox", "red_audio", "entradas", "altavoces", "pendientes", "enlaces", "iem")
LISTS = {"entradas", "altavoces", "pendientes", "enlaces"}
INT_FIELDS = {"ch", "stagebox_in", "cantidad", "audiencia", "canales_usados", "cantidad_por_canal", "mezclas", "amplificadores_individuales",
              "cantidad_amplificadores", "uds"}
NUM_FIELDS = {"cable_m", "cable_instrumento_m", "longitud_m", "distancia_a_principal_m", "ancho_m", "fondo_m", "altura_m", "x_m", "y_m",
              "distancia_min_audiencia_m", "distancia_max_audiencia_m", "foh_a_pulpito_m", "sensibilidad_db", "potencia_rms_w", "potencia_pico_w",
              "spl_max_db", "impedancia_ohm"}
BOOL_FIELDS = {"phantom", "autoamplificado", "estimado", "fisico"}
POINT_FIELDS = {"pos_m", "pulpito_m", "foh_m"}
REQUIRED_TEXT = {"id", "fuente"}
CATALOG_KEYS = {"sensibilidad_db", "potencia_rms_w", "potencia_pico_w", "spl_max_db", "impedancia_ohm", "autoamplificado"}
TIPOS_ENTRADA = ("mic", "mic_condensador", "di")
MAX_TEXT = 2000
UNDO_LIMIT = 50
MAX_BODY = 1_000_000
HOSTS = ("127.0.0.1", "localhost")
CSP = ("default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; media-src 'self'; "
       "connect-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'")


class EditError(Exception):
    """Cambio rechazado. `errors` lleva los motivos en lenguaje claro para mostrarlos tal cual."""

    def __init__(self, errors: list[str] | str):
        self.errors = [errors] if isinstance(errors, str) else list(errors)
        super().__init__("; ".join(self.errors))


# ---- archivo -----------------------------------------------------------------------------------------------------------

def _detect_format(text: str) -> tuple[int, str]:
    nl = "\r\n" if "\r\n" in text else "\n"
    m = re.search(r"^( +)\"", text.replace("\r\n", "\n"), flags=re.M)
    return (len(m.group(1)) if m else 2), nl


def _dump(data: dict[str, Any], indent: int, nl: str) -> str:
    return (json.dumps(data, ensure_ascii=False, indent=indent) + "\n").replace("\n", nl)


def _write_atomic(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


# ---- operaciones ------------------------------------------------------------------------------------------------------------

def _label(kind: str, path: list[Any]) -> str:
    return ".".join(str(x) for x in path) or kind


def _check_path(path: Any) -> list[Any]:
    if not isinstance(path, list) or not path or len(path) > 6:
        raise EditError("Ruta de edicion invalida.")
    if path[0] not in SECTIONS:
        raise EditError(f"No se puede editar la seccion '{path[0]}' desde aqui.")
    for k in path:
        if isinstance(k, bool) or not isinstance(k, (str, int)):
            raise EditError("Ruta de edicion invalida.")
        if isinstance(k, str) and (not re.fullmatch(r"[A-Za-z0-9_]+", k)):
            raise EditError(f"Nombre de campo no permitido: {k!r}.")
    return path


def _child(cur: Any, key: Any, create: bool, nxt: Any) -> Any:
    if isinstance(cur, list):
        if not isinstance(key, int) or not 0 <= key < len(cur):
            raise EditError("La fila que intentas editar ya no existe. Recarga la pagina.")
        return cur[key]
    if not isinstance(cur, dict) or not isinstance(key, str):
        raise EditError("Ruta de edicion invalida.")
    if key not in cur or cur[key] is None:
        if not create:
            raise EditError(f"No existe '{key}'.")
        cur[key] = [] if isinstance(nxt, int) else {}
    return cur[key]


def _parent(data: dict[str, Any], path: list[Any], create: bool) -> Any:
    cur: Any = data
    for i, key in enumerate(path[:-1]):
        cur = _child(cur, key, create, path[i + 1])
    return cur


def _coerce(path: list[Any], value: Any) -> Any:
    """Valida el tipo del valor segun el campo y lo normaliza. None significa quitar el campo."""
    leaf = path[-1]
    name = leaf if isinstance(leaf, str) else str(path[-2])
    where = _label("", path)
    if value is None:
        return None
    if name in POINT_FIELDS:
        if not (isinstance(value, list) and len(value) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in value)):
            raise EditError(f"'{where}' necesita dos numeros (x, y) en metros.")
        return [int(v) if float(v).is_integer() else round(float(v), 3) for v in value]
    if name in BOOL_FIELDS:
        if not isinstance(value, bool):
            raise EditError(f"'{where}' debe ser si o no.")
        return value
    if name in INT_FIELDS:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or int(value) != value:
            raise EditError(f"'{where}' debe ser un numero entero.")
        if value < (0 if name in ("audiencia", "mezclas", "amplificadores_individuales", "cantidad_amplificadores") else 1):
            raise EditError(f"'{where}' no puede ser {int(value)}.")
        return int(value)
    if name in NUM_FIELDS:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or value != value or abs(value) > 1e7:
            raise EditError(f"'{where}' debe ser un numero.")
        if value < 0:
            raise EditError(f"'{where}' no puede ser negativo.")
        return round(float(value), 3) if value != int(value) else int(value)
    if not isinstance(value, str):
        raise EditError(f"'{where}' debe ser texto.")
    value = value.strip()
    if len(value) > MAX_TEXT:
        raise EditError(f"'{where}' es demasiado largo (maximo {MAX_TEXT} caracteres).")
    return value


def _set(data: dict[str, Any], path: list[Any], value: Any, notes: list[str]) -> None:
    path = _check_path(path)
    leaf = path[-1]
    value = _coerce(path, value)
    sect = path[0]
    if sect == "altavoces" and len(path) == 3 and leaf in CATALOG_KEYS:
        sp = data["altavoces"][path[1]] if isinstance(path[1], int) and 0 <= path[1] < len(data["altavoces"]) else None
        if sp and sp.get("ref"):
            raise EditError(f"{sp.get('id')}: '{leaf}' viene del catalogo ({sp['ref']}). Cambia el modelo del catalogo en lugar de la cifra.")
    parent = _parent(data, path, True)
    if isinstance(parent, list):
        if not 0 <= leaf < len(parent):
            raise EditError("La fila que intentas editar ya no existe. Recarga la pagina.")
        if value is None or value == "":
            raise EditError("Esta casilla no puede quedar vacia: usa 'Quitar' para borrar la fila.")
        parent[leaf] = value
        return
    if leaf in REQUIRED_TEXT or (sect == "meta" and leaf == "nombre"):
        if not value:
            raise EditError(f"'{_label('', path)}' es obligatorio.")
    if sect == "entradas" and leaf == "tipo" and value not in TIPOS_ENTRADA:
        raise EditError(f"El tipo de canal debe ser uno de: {', '.join(TIPOS_ENTRADA)}.")
    if sect == "meta":
        parent[leaf] = "" if value is None else value
        return
    if sect == "altavoces" and len(path) == 3 and leaf == "id":
        old = parent.get("id")
        if old and old != value:
            moved = 0
            for other in data["altavoces"]:
                if other.get("alimentado_desde") == old:
                    other["alimentado_desde"] = value
                    moved += 1
            if moved:
                notes.append(f"Se actualizo la cadena THRU de {moved} altavoz(ces) que dependian de {old}.")
    if sect == "altavoces" and len(path) == 3 and leaf == "ref" and (value or None) != parent.get("ref"):
        if value and not catalog.get("altavoces", value):
            raise EditError(f"El modelo '{value}' no existe en el catalogo.")
        for key in CATALOG_KEYS | {"modelo"}:
            parent.pop(key, None)
    if value is None or value == "":
        parent.pop(leaf, None)
    else:
        parent[leaf] = value


def _find_label(cat: str, text: str) -> str | None:
    low = text.strip().lower()
    for iid, item in catalog.load(cat).items():
        if low and (catalog.label(item).lower() == low or iid.lower() == low):
            return iid
    return None


def _equipo(data: dict[str, Any], index: Any, text: Any) -> None:
    rows = data.get("entradas", [])
    if not isinstance(index, int) or not 0 <= index < len(rows) or not isinstance(text, str):
        raise EditError("La fila que intentas editar ya no existe. Recarga la pagina.")
    row = rows[index]
    text = text.strip()
    if len(text) > MAX_TEXT:
        raise EditError("El nombre del equipo es demasiado largo.")
    kind, cat = ("di", "di") if row.get("tipo") == "di" else ("microfono", "microfonos")
    row.pop(kind, None)
    row.pop(f"{kind}_ref", None)
    if not text:
        return
    hit = _find_label(cat, text)
    if hit:
        row[f"{kind}_ref"] = hit
    else:
        row[kind] = text


def _insert(data: dict[str, Any], path: list[Any], value: Any) -> None:
    path = _check_path(path)
    if len(path) != 1 or path[0] not in LISTS:
        raise EditError("Solo se pueden agregar filas a canales, altavoces y pendientes.")
    sect = path[0]
    rows = data.setdefault(sect, [])
    if sect == "pendientes":
        if not isinstance(value, str) or not value.strip():
            raise EditError("Escribe el texto del pendiente.")
        rows.append(value.strip()[:MAX_TEXT])
        return
    if not isinstance(value, dict):
        raise EditError("Datos de la nueva fila invalidos.")
    item: dict[str, Any] = {}
    for k, v in value.items():
        _check_path([sect, 0, k])
        item[k] = _coerce([sect, 0, k], v)
        if item[k] is None or item[k] == "":
            item.pop(k)
    if sect == "entradas":
        item.setdefault("ch", max([e.get("ch", 0) for e in rows if isinstance(e.get("ch"), int)] + [0]) + 1)
        item.setdefault("stagebox_in", item["ch"])
        item.setdefault("tipo", "mic")
        if not item.get("fuente"):
            raise EditError("Escribe el nombre de la fuente (por ejemplo, Voz 3).")
    if sect == "altavoces":
        if not item.get("id"):
            raise EditError("Escribe un id para el altavoz (por ejemplo, MAIN-C).")
        if item.get("ref") and not catalog.get("altavoces", item["ref"]):
            raise EditError(f"El modelo '{item['ref']}' no existe en el catalogo.")
        item.setdefault("cantidad", 1)
        item.setdefault("rol", "main")
    rows.append(item)


def _delete(data: dict[str, Any], path: list[Any], notes: list[str]) -> None:
    path = _check_path(path)
    if len(path) != 2 or path[0] not in LISTS or not isinstance(path[1], int):
        raise EditError("Solo se pueden quitar filas de canales, altavoces y pendientes.")
    rows = data.get(path[0], [])
    if not 0 <= path[1] < len(rows):
        raise EditError("La fila que intentas quitar ya no existe. Recarga la pagina.")
    gone = rows.pop(path[1])
    if path[0] == "altavoces" and isinstance(gone, dict):
        fixed = 0
        for other in rows:
            if other.get("alimentado_desde") == gone.get("id"):
                other.pop("alimentado_desde")
                fixed += 1
        if fixed:
            notes.append(f"Se quito la conexion THRU de {fixed} altavoz(ces) que recibian la senal de {gone.get('id')}: revisa la cadena.")


def apply_ops(data: dict[str, Any], ops: list[dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """Aplica las operaciones sobre una copia del JSON original. Devuelve (datos, avisos) o lanza EditError."""
    if not isinstance(ops, list) or not ops:
        raise EditError("No hay cambios que guardar.")
    if len(ops) > 500:
        raise EditError("Demasiados cambios a la vez.")
    out = copy.deepcopy(data)
    notes: list[str] = []
    for op in ops:
        if not isinstance(op, dict):
            raise EditError("Cambio invalido.")
        kind = op.get("op")
        if kind == "set":
            _set(out, op.get("path"), op.get("value"), notes)
        elif kind == "equipo":
            _equipo(out, op.get("index"), op.get("value"))
        elif kind == "insert":
            _insert(out, op.get("path"), op.get("value"))
        elif kind == "delete":
            _delete(out, op.get("path"), notes)
        else:
            raise EditError(f"Operacion desconocida: {kind!r}.")
    check(out)
    return out, notes


def _chain_errors(data: dict[str, Any]) -> list[str]:
    """La cadena THRU (alimentado_desde) debe apuntar a una caja que existe y no puede dar la vuelta sobre si misma."""
    speakers = {s.get("id"): s for s in data.get("altavoces", [])}
    errors = []
    for sid, sp in speakers.items():
        seen, cur = {sid}, sp.get("alimentado_desde")
        while cur:
            if cur not in speakers:
                errors.append(f"{sid}: recibe la senal de '{cur}', que no existe entre los altavoces.")
                break
            if cur in seen:
                errors.append(f"{sid}: la cadena THRU da la vuelta sobre si misma (pasa de nuevo por {cur}).")
                break
            seen.add(cur)
            cur = speakers[cur].get("alimentado_desde")
    return list(dict.fromkeys(errors))


def check(data: dict[str, Any]) -> None:
    """El proyecto debe seguir siendo valido y calculable; si no, el cambio se rechaza con el motivo."""
    resolved = copy.deepcopy(data)
    errors = catalog.resolve_refs(resolved) + model.validate(resolved) + _chain_errors(resolved)
    if errors:
        raise EditError(errors)
    try:
        rules.analyze(resolved)
        cabling.connections(resolved)
        dashboard.dashboard_html(resolved, tour3d=False)
    except EditError:
        raise
    except Exception as exc:  # datos incoherentes que rompen los calculos: se avisa en vez de guardar
        raise EditError(f"Con estos valores el proyecto no se puede calcular ({type(exc).__name__}: {exc}).") from exc


# ---- sesion ------------------------------------------------------------------------------------------------------------------

def catalog_options() -> dict[str, list[dict[str, str]]]:
    def opts(cat: str) -> list[dict[str, str]]:
        return sorted(({"id": iid, "label": catalog.label(item) or item.get("modelo", iid), "estado": catalog.status(item), "rol": item.get("rol", "")}
                       for iid, item in catalog.load(cat).items()), key=lambda o: o["label"].lower())
    return {"altavoces": opts("altavoces"), "microfonos": opts("microfonos"), "di": opts("di")}


class EditSession:
    def __init__(self, project: str | Path, site_dir: str | Path | None = None, tour3d: bool = True):
        self.path = Path(project).resolve()
        if not self.path.is_file():
            raise EditError(f"No existe el proyecto: {self.path}")
        self.site_dir = Path(site_dir).resolve() if site_dir else None
        self.tour3d = tour3d
        self.lock = threading.RLock()
        self.undo_stack: list[str] = []
        self.token = secrets.token_urlsafe(24)
        text = self._read()
        self.indent, self.nl = _detect_format(text)
        bak = self.path.with_name(self.path.name + ".bak")
        if not bak.exists():
            _write_atomic(bak, text)
        self.load()  # falla pronto si el proyecto ya viene roto

    def _read(self) -> str:
        with open(self.path, encoding="utf-8", newline="") as f:
            return f.read()

    def raw(self) -> dict[str, Any]:
        return json.loads(self._read())

    def load(self) -> dict[str, Any]:
        return model.load_project(self.path)

    def apply(self, ops: list[dict[str, Any]]) -> dict[str, Any]:
        with self.lock:
            before = self._read()
            data, notes = apply_ops(json.loads(before), ops)
            after = _dump(data, self.indent, self.nl)
            if after != before:
                self.undo_stack.append(before)
                del self.undo_stack[:-UNDO_LIMIT]
                _write_atomic(self.path, after)
            return {"ok": True, "changed": after != before, "avisos": notes, "puedeDeshacer": bool(self.undo_stack)}

    def undo(self) -> dict[str, Any]:
        with self.lock:
            if not self.undo_stack:
                raise EditError("No hay nada que deshacer.")
            _write_atomic(self.path, self.undo_stack.pop())
            return {"ok": True, "puedeDeshacer": bool(self.undo_stack)}

    def config(self) -> dict[str, Any]:
        raw = self.raw()
        groups = sorted({e.get("grupo") for e in raw.get("entradas", []) if e.get("grupo")})
        return {"token": self.token, "archivo": self.path.name, "puedeDeshacer": bool(self.undo_stack), "catalogo": catalog_options(),
                "grupos": groups, "stageboxes": sorted(b for b in {raw.get("stagebox", {}).get("nombre"), *[x.get("nombre") or x.get("modelo") for x in raw.get("stageboxes_extra", [])]} if b),
                "tiposEntrada": list(TIPOS_ENTRADA), "roles": list(model.ROLES_ALTAVOZ), "tipos": list(model.TIPOS)}

    def render(self) -> str:
        project = self.load()
        return dashboard.dashboard_html(project, tour3d=self.tour3d, media=dashboard.detect_media(self.path.parent), edit=self.config())

    def media_file(self, name: str) -> Path | None:
        allowed = {m["file"] for m in dashboard.detect_media(self.path.parent)}
        return self.path.parent / name if name in allowed else None

    # ---- publicar ----------------------------------------------------------------------------------------------------------
    def _git(self, *args: str, timeout: int = 240) -> subprocess.CompletedProcess[str]:
        env = {**os.environ, "GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never"}
        return subprocess.run(["git", "-C", str(self.path.parent), *args], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=timeout, env=env)

    def repo(self) -> Path | None:
        try:
            res = self._git("rev-parse", "--show-toplevel", timeout=15)
        except (OSError, subprocess.SubprocessError):
            return None
        return Path(res.stdout.strip()) if res.returncode == 0 and res.stdout.strip() else None

    def publish_info(self) -> dict[str, Any]:
        root = self.repo()
        if not root:
            return {"ok": False, "error": "Esta carpeta no es un repositorio git, asi que no se puede publicar desde aqui."}
        site_dir = self.site_dir or root / "docs_site"
        remote = self._git("remote", "get-url", "origin", timeout=15).stdout.strip()
        stale = [m["file"] for m in dashboard.detect_media(self.path.parent)
                 if m["kind"] == "video" and (self.path.parent / m["file"]).stat().st_mtime < self.path.stat().st_mtime]
        m = re.search(r"github\.com[:/]([^/]+)/([^/.]+)", remote)
        return {"ok": True, "remote": remote, "sitio": str(site_dir.relative_to(root)) if site_dir.is_relative_to(root) else str(site_dir),
                "url": f"https://{m.group(1).lower()}.github.io/{m.group(2)}/" if m else "", "videosDesactualizados": stale}

    def publish(self, message: str = "Actualizar los datos del proyecto desde el editor") -> dict[str, Any]:
        with self.lock:
            info = self.publish_info()
            if not info["ok"]:
                return {**info, "log": []}
            root = self.repo()
            assert root is not None
            site_dir = self.site_dir or root / "docs_site"
            log: list[str] = []
            project = self.load()
            reports.write_all(project, self.path.parent)
            log.append(f"Documentos regenerados en {self.path.parent.name}/")
            site.build_site(project, site_dir, self.path.parent, tour3d=self.tour3d)
            log.append(f"Sitio regenerado en {info['sitio']}/")
            self._git("add", "-A", "--", str(self.path.parent), str(site_dir))
            if self._git("diff", "--cached", "--quiet", timeout=60).returncode == 0:
                return {"ok": True, "publicado": False, "log": log + ["No hay cambios nuevos que publicar."], "url": info["url"]}
            commit = self._git("commit", "-m", message)
            if commit.returncode != 0:
                return {"ok": False, "log": log + [_clean(commit.stdout + commit.stderr)], "error": "No se pudo crear el commit."}
            log.append("Cambios guardados en git.")
            push = self._git("push", "origin", "HEAD")
            if push.returncode != 0:
                return {"ok": False, "log": log + [_clean(push.stdout + push.stderr)], "url": info["url"],
                        "error": "Los cambios quedaron guardados en git pero no se pudieron subir. Ejecuta 'git push' en una terminal."}
            log.append("Subido a GitHub. La web se actualiza en 1 o 2 minutos.")
            return {"ok": True, "publicado": True, "log": log, "url": info["url"]}


def _clean(text: str) -> str:
    return "\n".join(l for l in text.splitlines() if l.strip() and not l.startswith("warning: in the working copy"))[-1500:]


# ---- servidor -------------------------------------------------------------------------------------------------------------------

def _make_handler(session: EditSession, port: int) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "AudiodesignEditor"

        def log_message(self, *args: Any) -> None:
            return

        def _send(self, status: int, body: bytes, ctype: str, extra: dict[str, str] | None = None) -> None:
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Content-Security-Policy", CSP)
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def _json(self, status: int, payload: dict[str, Any]) -> None:
            self._send(status, json.dumps(payload, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _host_ok(self) -> bool:
            host = (self.headers.get("Host") or "").lower()
            if host not in {f"{h}:{port}" for h in HOSTS}:
                return False
            origin = self.headers.get("Origin")
            return origin is None or origin.lower() in {f"http://{h}:{port}" for h in HOSTS}

        def _cookie_ok(self) -> bool:
            for part in (self.headers.get("Cookie") or "").split(";"):
                k, _, v = part.strip().partition("=")
                if k == "ed" and hmac.compare_digest(v, session.token):
                    return True
            return False

        def _token_ok(self) -> bool:
            return hmac.compare_digest(self.headers.get("X-Editor-Token") or "", session.token)

        def _body(self) -> Any:
            if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
                raise EditError("Peticion invalida.")
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0 or n > MAX_BODY:
                raise EditError("Peticion invalida.")
            try:
                return json.loads(self.rfile.read(n).decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise EditError("Peticion invalida.") from exc

        def do_HEAD(self) -> None:
            self.do_GET()

        def do_GET(self) -> None:
            if not self._host_ok():
                return self._json(403, {"ok": False, "errors": ["Acceso no permitido."]})
            url = urlsplit(self.path)
            if url.path == "/api/publish-info":
                if not self._token_ok():
                    return self._json(403, {"ok": False, "errors": ["Acceso no permitido."]})
                return self._json(200, session.publish_info())
            if url.path in ("/", "/index.html", "/dashboard.html"):
                key = (parse_qs(url.query).get("k") or [""])[0]
                if not (hmac.compare_digest(key, session.token) or self._cookie_ok()):
                    return self._send(403, "Abre el editor con el enlace que muestra la terminal (incluye una clave).".encode("utf-8"), "text/plain; charset=utf-8")
                try:
                    page = session.render()
                except Exception as exc:
                    return self._send(500, f"No se pudo generar el dashboard: {exc}".encode("utf-8"), "text/plain; charset=utf-8")
                return self._send(200, page.encode("utf-8"), "text/html; charset=utf-8",
                                  {"Set-Cookie": f"ed={session.token}; HttpOnly; SameSite=Strict; Path=/"})
            if not self._cookie_ok():
                return self._send(403, b"", "text/plain")
            file = session.media_file(unquote(url.path.lstrip("/")))
            if not file or not file.is_file():
                return self._send(404, b"", "text/plain")
            return self._file(file)

        def _file(self, file: Path) -> None:
            size = file.stat().st_size
            ctype = {".mp4": "video/mp4", ".svg": "image/svg+xml", ".csv": "text/csv; charset=utf-8", ".html": "text/html; charset=utf-8"}.get(file.suffix, "application/octet-stream")
            start, end, status = 0, size - 1, 200
            m = re.fullmatch(r"bytes=(\d*)-(\d*)", self.headers.get("Range") or "")
            if m and (m.group(1) or m.group(2)):
                if m.group(1):
                    start = int(m.group(1))
                    end = int(m.group(2)) if m.group(2) else size - 1
                else:
                    start = max(0, size - int(m.group(2)))
                end = min(end, size - 1)
                if start > end:
                    return self._send(416, b"", "text/plain", {"Content-Range": f"bytes */{size}"})
                status = 206
            self.send_response(status)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Length", str(end - start + 1))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Content-Security-Policy", CSP)
            if status == 206:
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
            self.end_headers()
            if self.command == "HEAD":
                return
            try:
                with open(file, "rb") as f:
                    f.seek(start)
                    left = end - start + 1
                    while left > 0:
                        chunk = f.read(min(1 << 16, left))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        left -= len(chunk)
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self) -> None:
            if not self._host_ok() or not self._token_ok():
                return self._json(403, {"ok": False, "errors": ["Acceso no permitido."]})
            route = urlsplit(self.path).path
            try:
                if route == "/api/ops":
                    body = self._body()
                    return self._json(200, session.apply(body.get("ops") if isinstance(body, dict) else None))
                if route == "/api/undo":
                    return self._json(200, session.undo())
                if route == "/api/publish":
                    return self._json(200, session.publish())
            except EditError as exc:
                return self._json(422, {"ok": False, "errors": exc.errors})
            except Exception as exc:
                return self._json(500, {"ok": False, "errors": [f"Error inesperado: {exc}"]})
            return self._json(404, {"ok": False, "errors": ["No existe."]})

    return Handler


def make_server(session: EditSession, port: int = 8765) -> ThreadingHTTPServer:
    last: Exception | None = None
    for p in ([port] if port == 0 else range(port, port + 30)):
        try:
            srv = ThreadingHTTPServer(("127.0.0.1", p), BaseHTTPRequestHandler)
        except OSError as exc:
            last = exc
            continue
        real = srv.server_address[1]
        srv.RequestHandlerClass = _make_handler(session, real)
        return srv
    raise EditError(f"No hay un puerto libre desde {port}: {last}")


def serve(project: str | Path, port: int = 8765, open_browser: bool = True, site_dir: str | Path | None = None, tour3d: bool = True,
          log: Callable[[str], None] = lambda m: print(m, flush=True)) -> None:
    session = EditSession(project, site_dir, tour3d)
    srv = make_server(session, port)
    url = f"http://127.0.0.1:{srv.server_address[1]}/?k={session.token}"
    log(f"Editor listo para {session.path.name}: {url}")
    log("Solo este equipo puede abrirlo. Cierra con Ctrl+C. Copia de seguridad inicial: " + session.path.name + ".bak")
    if open_browser:
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        log("Editor cerrado.")
    finally:
        srv.server_close()
