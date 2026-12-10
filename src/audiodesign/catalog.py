"""Catalogo de equipos (JSON en audiodesign/data/): carga, busqueda, validacion y resolucion de referencias."""

from __future__ import annotations

import copy
import csv
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

DATA_DIR = Path(__file__).resolve().parent / "data"

CATEGORIAS = (
    "microfonos", "di", "inalambricos", "consolas", "stageboxes", "procesadores", "altavoces",
    "amplificadores", "iem", "cables", "conectores", "redes", "stands", "energia",
)

REQUIRED = {
    "microfonos": ("fabricante", "modelo", "tipo", "patron"),
    "di": ("fabricante", "modelo"),
    "inalambricos": ("fabricante", "modelo", "tipo"),
    "consolas": ("fabricante", "modelo", "entradas"),
    "stageboxes": ("fabricante", "modelo", "entradas", "protocolo"),
    "procesadores": ("fabricante", "modelo"),
    "altavoces": ("fabricante", "modelo", "rol", "sensibilidad_db", "potencia_rms_w", "impedancia_ohm"),
    "amplificadores": ("fabricante", "modelo", "canales", "potencia_por_canal_w", "impedancia_min_ohm"),
    "iem": ("fabricante", "modelo"),
    "cables": ("modelo", "tipo"),
    "conectores": ("modelo",),
    "redes": ("modelo", "medio"),
    "stands": ("modelo", "tipo"),
    "energia": ("modelo", "tipo"),
}


class CatalogError(Exception):
    pass


def status(item: dict[str, Any]) -> str:
    """verificado: tiene fuente_url y fecha_verificacion; a_verificar: marcado asi; orientativo: resto."""
    if item.get("fuente_url") and item.get("fecha_verificacion"):
        return "verificado"
    if item.get("verificar"):
        return "a_verificar"
    return "orientativo"


@lru_cache(maxsize=None)
def load(category: str, data_dir: str | None = None) -> dict[str, dict[str, Any]]:
    """Devuelve {id: item} de una categoria."""
    if category not in CATEGORIAS:
        raise CatalogError(f"categoria desconocida '{category}'; validas: {', '.join(CATEGORIAS)}")
    path = Path(data_dir) / f"{category}.json" if data_dir else DATA_DIR / f"{category}.json"
    if not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    items: dict[str, dict[str, Any]] = {}
    for item in raw.get("items", []):
        items[item["id"]] = item
    return items


def get(category: str, item_id: str) -> dict[str, Any] | None:
    return load(category).get(item_id)


def search(text: str, category: str | None = None) -> list[tuple[str, dict[str, Any]]]:
    """Busca por subcadena (sin distinguir mayusculas) en id, fabricante, modelo, tags y notas."""
    needle = text.lower().split()
    cats = [category] if category else list(CATEGORIAS)
    found: list[tuple[str, dict[str, Any]]] = []
    for cat in cats:
        for item in load(cat).values():
            hay = " ".join(str(v) for v in item.values()).lower()
            if all(w in hay for w in needle):
                found.append((cat, item))
    return found


def label(item: dict[str, Any]) -> str:
    parts = [item.get("fabricante"), item.get("modelo")]
    return " ".join(str(p) for p in parts if p)


def validate_catalog() -> list[str]:
    """Comprueba ids unicos, campos obligatorios y referencias cruzadas."""
    errors: list[str] = []
    for cat in CATEGORIAS:
        path = DATA_DIR / f"{cat}.json"
        if not path.exists():
            errors.append(f"{cat}: falta {path.name}")
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            errors.append(f"{cat}: JSON invalido: {exc}")
            continue
        seen: set[str] = set()
        for item in raw.get("items", []):
            iid = item.get("id")
            if not iid:
                errors.append(f"{cat}: item sin id ({item.get('modelo')})")
                continue
            if iid in seen:
                errors.append(f"{cat}: id duplicado {iid}")
            seen.add(iid)
            for key in REQUIRED.get(cat, ()):
                if item.get(key) in (None, ""):
                    errors.append(f"{cat}/{iid}: falta '{key}'")
            if cat == "amplificadores":
                for z, w in item.get("potencia_por_canal_w", {}).items():
                    if not str(z).isdigit() or not isinstance(w, (int, float)) or w <= 0:
                        errors.append(f"{cat}/{iid}: potencia_por_canal_w invalida ({z}: {w})")
            if cat == "altavoces":
                for key in ("sensibilidad_db", "potencia_rms_w", "impedancia_ohm"):
                    v = item.get(key)
                    if v is not None and (not isinstance(v, (int, float)) or v <= 0):
                        errors.append(f"{cat}/{iid}: '{key}' debe ser > 0")
    cables = load("cables")
    conns = load("conectores")
    for cid, c in cables.items():
        for key in ("conector_a", "conector_b"):
            ref = c.get(key)
            if ref and ref not in conns:
                errors.append(f"cables/{cid}: {key} '{ref}' no existe en conectores")
    return errors


# --- Resolucion de referencias desde un proyecto -------------------------------------------

def _fill(target: dict[str, Any], defaults: dict[str, Any]) -> None:
    for k, v in defaults.items():
        if v is not None and k not in target:
            target[k] = copy.deepcopy(v)


def _amp_total_w(item: dict[str, Any]) -> float:
    pw = item.get("potencia_por_canal_w", {})
    if not pw:
        return 0.0
    best = pw[min(pw, key=lambda z: int(z))]
    return float(best) * int(item.get("canales", 1))


def resolve_refs(project: dict[str, Any]) -> list[str]:
    """Completa campos del proyecto desde el catalogo (los del proyecto siempre ganan). Devuelve errores."""
    errors: list[str] = []

    def lookup(cat: str, ref: str, where: str) -> dict[str, Any] | None:
        item = get(cat, ref)
        if item is None:
            errors.append(f"{where}: ref '{ref}' no existe en catalogo '{cat}'")
        return item

    for key, cat in (("consola", "consolas"), ("stagebox", "stageboxes")):
        sec = project.get(key)
        if isinstance(sec, dict) and sec.get("ref"):
            item = lookup(cat, sec["ref"], key)
            if item:
                _fill(sec, {"modelo": label(item), "nombre": label(item), "entradas": item.get("entradas"),
                            "salidas": item.get("salidas"), "protocolo": item.get("protocolo")})

    for key, cat in (("consolas_extra", "consolas"), ("stageboxes_extra", "stageboxes"), ("ups", "energia")):
        for sec in project.get(key, []):
            if isinstance(sec, dict) and sec.get("ref"):
                item = lookup(cat, sec["ref"], f"{key}/{sec['ref']}")
                if item:
                    _fill(sec, {"modelo": label(item) or item.get("modelo"), "entradas": item.get("entradas"),
                                "salidas": item.get("salidas"), "protocolo": item.get("protocolo")})

    for a in project.get("amplificadores", []):
        if a.get("ref"):
            item = lookup("amplificadores", a["ref"], f"ampli {a.get('id')}")
            if item:
                _fill(a, {"modelo": label(item), "canales": item.get("canales"),
                          "potencia_por_canal_w": item.get("potencia_por_canal_w"),
                          "impedancia_min_ohm": item.get("impedancia_min_ohm"),
                          "potencia_total_w": _amp_total_w(item)})

    for s in project.get("altavoces", []):
        if s.get("ref"):
            item = lookup("altavoces", s["ref"], f"altavoz {s.get('id')}")
            if item:
                _fill(s, {"modelo": label(item), "rol": item.get("rol"),
                          "sensibilidad_db": item.get("sensibilidad_db"),
                          "potencia_rms_w": item.get("potencia_rms_w"),
                          "potencia_pico_w": item.get("potencia_pico_w"),
                          "spl_max_db": item.get("spl_max_db"),
                          "impedancia_ohm": item.get("impedancia_ohm"),
                          "autoamplificado": item.get("autoamplificado")})

    for e in project.get("entradas", []):
        if e.get("microfono_ref"):
            item = lookup("microfonos", e["microfono_ref"], f"CH{e.get('ch')}")
            if item:
                _fill(e, {"microfono": label(item)})
                if item.get("tipo") == "condensador":
                    e.setdefault("tipo", "mic_condensador")
                    if item.get("phantom"):
                        e.setdefault("phantom", True)
                else:
                    e.setdefault("tipo", "mic")
        if e.get("di_ref"):
            item = lookup("di", e["di_ref"], f"CH{e.get('ch')}")
            if item:
                _fill(e, {"di": label(item)})
                e.setdefault("tipo", "di")
    return errors


# --- Estado e importacion ---------------------------------------------------------------------

def status_summary() -> dict[str, dict[str, int]]:
    out: dict[str, dict[str, int]] = {}
    for cat in CATEGORIAS:
        counts = {"verificado": 0, "a_verificar": 0, "orientativo": 0}
        for item in load(cat).values():
            counts[status(item)] += 1
        out[cat] = counts
    return out


def _coerce(value: str) -> Any:
    v = value.strip()
    if v == "":
        return None
    low = v.lower()
    if low in ("true", "si", "yes"):
        return True
    if low in ("false", "no"):
        return False
    try:
        return int(v)
    except ValueError:
        pass
    try:
        return float(v)
    except ValueError:
        pass
    if v[0] in "[{":
        try:
            return json.loads(v)
        except json.JSONDecodeError:
            return v
    return v


def read_rows(path: str | Path) -> list[dict[str, Any]]:
    """Lee filas de un CSV (cabecera = campos) o JSON (lista o {'items': [...]})."""
    p = Path(path)
    if not p.exists():
        raise CatalogError(f"No existe el archivo: {p}")
    if p.suffix.lower() == ".json":
        raw = json.loads(p.read_text(encoding="utf-8"))
        rows = raw.get("items", []) if isinstance(raw, dict) else raw
        return [dict(r) for r in rows]
    if p.suffix.lower() == ".csv":
        with p.open(encoding="utf-8-sig", newline="") as fh:
            sample = fh.read(2048)
            fh.seek(0)
            dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample else csv.excel
            rows = []
            for r in csv.DictReader(fh, dialect=dialect):
                rows.append({k.strip(): _coerce(v) for k, v in r.items() if k and v is not None and v.strip() != ""})
            return rows
    raise CatalogError("formato no soportado; usa .csv o .json")


def import_items(category: str, path: str | Path, source_url: str | None = None, verified_on: str | None = None,
                 update: bool = False, dry_run: bool = False) -> dict[str, list[str]]:
    """Importa items a data/<categoria>.json. Sin update no sobrescribe ids existentes.
    Si se da source_url y verified_on, los items nuevos quedan como 'verificado'."""
    if category not in CATEGORIAS:
        raise CatalogError(f"categoria desconocida '{category}'")
    rows = read_rows(path)
    target = DATA_DIR / f"{category}.json"
    raw = json.loads(target.read_text(encoding="utf-8")) if target.exists() else {"_meta": {"categoria": category}, "items": []}
    existing = {i["id"]: i for i in raw["items"]}
    result: dict[str, list[str]] = {"nuevos": [], "actualizados": [], "omitidos": [], "errores": []}
    for row in rows:
        iid = row.get("id")
        if not iid:
            result["errores"].append(f"fila sin id: {row.get('modelo')}")
            continue
        missing = [k for k in REQUIRED.get(category, ()) if row.get(k) in (None, "") and not (iid in existing and update and existing[iid].get(k))]
        if missing:
            result["errores"].append(f"{iid}: faltan {', '.join(missing)}")
            continue
        if source_url and verified_on:
            row["fuente_url"], row["fecha_verificacion"] = source_url, verified_on
            row.pop("verificar", None)
        if iid in existing:
            if update:
                existing[iid].update(row)
                result["actualizados"].append(iid)
            else:
                result["omitidos"].append(iid)
        else:
            existing[iid] = row
            result["nuevos"].append(iid)
    if not dry_run and (result["nuevos"] or result["actualizados"]):
        raw["items"] = list(existing.values())
        target.write_text(json.dumps(raw, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        load.cache_clear()
    return result
