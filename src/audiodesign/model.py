"""Carga, guardado y validacion basica del proyecto (JSON)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from . import catalog

TIPOS = ("concierto", "conferencia")
ROLES_ALTAVOZ = ("main", "sub", "front_fill", "out_fill", "delay", "monitor", "side_fill", "linea_70v")


class ProjectError(Exception):
    pass


def load_project(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        raise ProjectError(f"No existe el proyecto: {p}")
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ProjectError(f"JSON invalido en {p}: {exc}") from exc
    ref_errors = catalog.resolve_refs(data)
    errors = ref_errors + validate(data)
    if errors:
        raise ProjectError("Proyecto invalido:\n- " + "\n- ".join(errors))
    return data


def save_project(data: dict[str, Any], path: str | Path) -> None:
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def ceiling(r: dict[str, Any]) -> tuple[float, float] | None:
    """Altura del techo (centro, extremos del frente y del fondo): el techo cae en pendiente desde el centro hacia el escenario y hacia el fondo.
    Si solo hay una altura (`altura_m`) el techo es plano."""
    c, e, flat = r.get("altura_centro_m"), r.get("altura_extremos_m"), r.get("altura_m")
    if c is None and e is None:
        return (float(flat), float(flat)) if flat else None
    c = c if c is not None else (flat if flat else e)
    e = e if e is not None else c
    return float(c), float(e)


def height_at(r: dict[str, Any], y: float) -> float | None:
    """Altura del techo a `y` metros de la pared del escenario."""
    ce, d = ceiling(r), r.get("fondo_m")
    if not ce or not d:
        return None
    t = 1 - abs(float(y) - d / 2) / (d / 2)
    return ce[1] + (ce[0] - ce[1]) * max(0.0, min(1.0, t))


def room_volume(r: dict[str, Any]) -> float | None:
    """Volumen aproximado del local: ancho x fondo x altura media del techo en pendiente."""
    ce = ceiling(r)
    if not ce or not r.get("ancho_m") or not r.get("fondo_m"):
        return None
    return float(r["ancho_m"]) * float(r["fondo_m"]) * (ce[0] + ce[1]) / 2


def validate(data: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    meta = data.get("meta", {})
    if not meta.get("nombre"):
        errors.append("meta.nombre es obligatorio")
    tipo = meta.get("tipo")
    if tipo not in TIPOS:
        errors.append(f"meta.tipo debe ser uno de {TIPOS}")
    if "recinto" not in data:
        errors.append("falta la seccion 'recinto'")

    r = data.get("recinto") or {}
    c, e = r.get("altura_centro_m"), r.get("altura_extremos_m")
    for key in ("altura_centro_m", "altura_extremos_m", "pulpito_ancho_m", "pulpito_fondo_m"):
        if key in r and (not isinstance(r[key], (int, float)) or isinstance(r[key], bool) or r[key] <= 0):
            errors.append(f"recinto.{key} debe ser numerico > 0")
    if isinstance(c, (int, float)) and isinstance(e, (int, float)) and e > c:
        errors.append("recinto.altura_extremos_m no puede ser mayor que altura_centro_m (el techo cae desde el centro hacia el frente y el fondo)")
    ids: set[str] = set()
    for sp in data.get("altavoces", []):
        sid = sp.get("id")
        if not sid:
            errors.append("altavoz sin 'id'")
            continue
        if sid in ids:
            errors.append(f"id de altavoz duplicado: {sid}")
        ids.add(sid)
        if sp.get("rol") not in ROLES_ALTAVOZ:
            errors.append(f"altavoz {sid}: rol invalido '{sp.get('rol')}'")
        for key in ("sensibilidad_db", "potencia_rms_w"):
            if not isinstance(sp.get(key), (int, float)) or sp[key] <= 0:
                errors.append(f"altavoz {sid}: '{key}' debe ser numerico > 0")

    amp_ids = {a.get("id") for a in data.get("amplificadores", [])}
    for sp in data.get("altavoces", []):
        amp = sp.get("amplificador")
        if amp and amp not in amp_ids:
            errors.append(f"altavoz {sp.get('id')}: amplificador '{amp}' no existe")

    chans: set[int] = set()
    for inp in data.get("entradas", []):
        ch = inp.get("ch")
        if not isinstance(ch, int):
            errors.append(f"entrada sin 'ch' entero: {inp.get('fuente')}")
            continue
        if ch in chans:
            errors.append(f"canal de entrada duplicado: {ch}")
        chans.add(ch)
    return errors
