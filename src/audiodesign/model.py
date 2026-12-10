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
