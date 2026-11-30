"""Exportación de gráficos a PNG (Cyclothing).

Usa fig.savefig (matplotlib). Sin plt.show(). Compatible con entornos sin
pantalla: los scripts standalone usan backend 'Agg'; la app Tkinter guarda las
figuras embebidas sin abrir ventanas adicionales.
"""
from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path


def ensure_dir(output_dir: str | os.PathLike = "outputs") -> Path:  # noqa: F821
    p = Path(output_dir)
    p.mkdir(parents=True, exist_ok=True)
    return p


def export_figure(fig, output_dir: str | os.PathLike = "outputs",  # noqa: F821
                  name: str = "grafico", dpi: int = 150, tight: bool = True) -> Path:
    """Guarda una Figure de matplotlib como PNG. Devuelve la ruta."""
    out_dir = ensure_dir(output_dir)
    safe = "".join(ch if ch.isalnum() or ch in ("-", "_", ".") else "_" for ch in name)
    path = out_dir / f"{safe}.png"
    if tight:
        try:
            fig.tight_layout()
        except Exception:
            pass
    fig.savefig(path, dpi=dpi)
    return path


def export_figure_timestamp(fig, output_dir: str | os.PathLike = "outputs",  # noqa: F821
                            name: str = "grafico", dpi: int = 150) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return export_figure(fig, output_dir, f"{name}_{stamp}", dpi=dpi)
