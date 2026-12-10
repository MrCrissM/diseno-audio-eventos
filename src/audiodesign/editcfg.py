"""Configuracion de la interfaz de edicion que viaja dentro del dashboard: opciones del catalogo, listas y esquemas de formularios.

El mismo dashboard sirve para leer y para editar. Quien lo abre siempre recibe estas opciones; lo que cambia es el `modo`:
`local` (lo sirve el editor de este equipo) o `github` (pagina publicada: los cambios los aplica un workflow de GitHub y solo el
propietario del repositorio puede lanzarlo).
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

from . import cabling, catalog, model

TIPOS_ENTRADA = ("mic", "mic_condensador", "di")
PROTOCOLOS = ("Dante", "AES50", "AVB", "Milan", "MADI", "Optocore", "GigaACE", "DX", "Twinlane", "Analogico")
VISTAS = {"senal": "Senal", "red": "Red", "potencia": "Potencia"}

_NOTAS = {"f": "notas", "l": "Notas", "t": "textarea"}
_CANT = {"f": "cantidad", "l": "Cantidad", "t": "int"}

# Listas del proyecto que se pueden agregar, editar y quitar desde la vista "Equipamiento".
# f: campo del JSON; t: text|textarea|int|num|bool|ref (modelo del catalogo)|cat:<categoria> (lista del catalogo)|vistas;
# m: "sinref" = solo se pide cuando el equipo no sale del catalogo (si hay ref, esas cifras vienen del catalogo).
COLECCIONES: dict[str, dict[str, Any]] = {
    "amplificadores": {"titulo": "Amplificadores", "uno": "amplificador", "cat": "amplificadores", "campos": [
        {"f": "id", "l": "Identificador (por ejemplo AMP-1)", "t": "text"}, {"f": "ref", "l": "Modelo del catalogo", "t": "ref", "w": 1}, _CANT,
        {"f": "modelo", "l": "Nombre del modelo", "t": "text", "m": "sinref", "w": 1}, {"f": "canales", "l": "Canales", "t": "int", "m": "sinref"},
        {"f": "potencia_total_w", "l": "Potencia total (W)", "t": "num", "m": "sinref"},
        {"f": "impedancia_min_ohm", "l": "Impedancia minima (ohm)", "t": "num", "m": "sinref"}, {**_NOTAS, "w": 1}]},
    "consolas_extra": {"titulo": "Consolas adicionales", "uno": "consola adicional", "cat": "consolas", "campos": [
        {"f": "modelo", "l": "Nombre en los diagramas", "t": "text", "w": 1}, {"f": "ref", "l": "Modelo del catalogo", "t": "ref", "w": 1}, _CANT, {**_NOTAS, "w": 1}]},
    "stageboxes_extra": {"titulo": "Stageboxes adicionales", "uno": "stagebox adicional", "cat": "stageboxes", "campos": [
        {"f": "modelo", "l": "Nombre en los diagramas", "t": "text", "w": 1}, {"f": "ref", "l": "Modelo del catalogo", "t": "ref", "w": 1}, _CANT, {**_NOTAS, "w": 1}]},
    "ups": {"titulo": "UPS", "uno": "UPS", "cat": "energia", "campos": [
        {"f": "modelo", "l": "Nombre (por ejemplo UPS de la consola)", "t": "text", "w": 1}, {"f": "ref", "l": "Modelo del catalogo", "t": "ref", "w": 1}, _CANT,
        {**_NOTAS, "w": 1}]},
    "accesorios": {"titulo": "Accesorios", "uno": "accesorio", "cat": "", "campos": [
        {"f": "modelo", "l": "Descripcion del accesorio", "t": "text", "w": 1}, _CANT, {**_NOTAS, "w": 1}]},
    "enlaces": {"titulo": "Conexiones manuales", "uno": "conexion", "cat": "", "campos": [
        {"f": "origen", "l": "Origen (nombre del equipo)", "t": "text"}, {"f": "destino", "l": "Destino (nombre del equipo)", "t": "text"},
        {"f": "cable", "l": "Tipo de cable", "t": "cat:cables", "w": 1}, {"f": "longitud_m", "l": "Longitud (m)", "t": "num"}, {"f": "uds", "l": "Unidades", "t": "int"},
        {"f": "vista", "l": "Aparece en el diagrama de", "t": "vistas"}, {"f": "fisico", "l": "Es un cable fisico (cuenta en la lista de cables)", "t": "bool"},
        {**_NOTAS, "w": 1}]},
}


def catalog_options() -> dict[str, list[dict[str, str]]]:
    def opts(cat: str) -> list[dict[str, str]]:
        return sorted(({"id": iid, "label": catalog.label(item) or item.get("modelo", iid), "estado": catalog.status(item), "rol": item.get("rol", ""),
                        "tipo": item.get("tipo", "")} for iid, item in catalog.load(cat).items()), key=lambda o: o["label"].lower())
    out = {c: opts(c) for c in ("altavoces", "microfonos", "di", "amplificadores", "consolas", "stageboxes", "energia", "iem", "cables")}
    out["protocolos"] = [{"id": k, "label": k.upper() if len(k) <= 4 else k.capitalize()} for k in sorted(cabling.PROTO_CABLE)]
    return out


def repo_from_git(folder: str | Path) -> dict[str, str] | None:
    """Propietario y nombre del repositorio de GitHub (remote origin) de una carpeta, o None si no es un repo de GitHub."""
    try:
        res = subprocess.run(["git", "-C", str(folder), "remote", "get-url", "origin"], capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    m = re.search(r"github\.com[:/]([^/\s]+)/([^/\s]+?)(?:\.git)?\s*$", res.stdout.strip()) if res.returncode == 0 else None
    return {"owner": m.group(1), "name": m.group(2)} if m else None


def config(p: dict[str, Any], modo: str, *, token: str | None = None, archivo: str = "", puede_deshacer: bool = False,
           raw: dict[str, Any] | None = None, repo: dict[str, str] | None = None) -> dict[str, Any]:
    src = raw if raw is not None else p
    groups = sorted({e.get("grupo") for e in src.get("entradas", []) if e.get("grupo")})
    boxes = sorted(b for b in {src.get("stagebox", {}).get("nombre"), *[x.get("nombre") or x.get("modelo") for x in src.get("stageboxes_extra", [])]} if b)
    cfg: dict[str, Any] = {"modo": modo, "archivo": archivo, "puedeDeshacer": puede_deshacer, "catalogo": catalog_options(), "grupos": groups,
                           "stageboxes": boxes, "tiposEntrada": list(TIPOS_ENTRADA), "roles": list(model.ROLES_ALTAVOZ), "tipos": list(model.TIPOS),
                           "protocolos": list(PROTOCOLOS), "colecciones": COLECCIONES}
    if repo:
        cfg["repo"] = repo
    if token:
        cfg["token"] = token
    if raw is not None:
        cfg["raw"] = raw
    return cfg
