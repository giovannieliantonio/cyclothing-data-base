"""Persistencia de preferencias de UI (Cyclothing).

Guarda tema, idioma (español), tamaño de ventana y últimos filtros en un archivo
local JSON. Los datos de negocio persisten en PostgreSQL; aquí solo preferencias.

Ubicación por defecto: ~/.cyclothing/prefs.json  (CYCLOTHING_PREFS_PATH para cambiar).
No guarda credenciales.
"""
from __future__ import annotations

import json
import os
from copy import deepcopy
from pathlib import Path

DEFAULT_PREFS = {
    "theme": "claro",        # 'claro' | 'oscuro'
    "language": "es",        # solo español por ahora
    "window": "1050x720",
    "filters": {
        "mes": None, "anio": None, "estado": "Todos",
        "fecha_desde": "", "fecha_hasta": "",
        "marca": "Todas", "tipo": "Todos", "rut": "",
        "todo_historial": False,
    },
}


def prefs_path() -> Path:
    env = os.environ.get("CYCLOTHING_PREFS_PATH")
    if env:
        return Path(env)
    return Path.home() / ".cyclothing" / "prefs.json"


def _merge(base: dict, override: dict) -> dict:
    out = deepcopy(base)
    for k, v in (override or {}).items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def load_prefs(path: Path | None = None) -> dict:
    p = path or prefs_path()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return deepcopy(DEFAULT_PREFS)
    return _merge(DEFAULT_PREFS, data)


def save_prefs(prefs: dict, path: Path | None = None) -> Path:
    p = path or prefs_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    merged = _merge(DEFAULT_PREFS, prefs)
    p.write_text(json.dumps(merged, ensure_ascii=False, indent=2), encoding="utf-8")
    return p


def set_value(key: str, value, path: Path | None = None) -> dict:
    prefs = load_prefs(path)
    prefs[key] = value
    save_prefs(prefs, path)
    return prefs
