"""Gráfico circular: Top 5 tipos de ropa por monto vendido (Cyclothing).

Guarda PNG con plt.savefig en vez de plt.show().
Compatible con entornos sin pantalla: backend 'Agg'.
Credenciales por variables de entorno (ver .env.example); sin secretos hardcodeados.

Uso:
    python scripts/grafico_torta_cyclothing.py [--output outputs/top5_tipos_por_monto.png]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # headless: sin display
import matplotlib.pyplot as plt  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
import db_cyclothing as db  # noqa: E402

QUERY_TORTA = """
SELECT
    tr.nombre_tipo AS producto,
    SUM(dp.precio_venta) AS subtotal
FROM detalle_pedido dp
INNER JOIN ropa r ON dp.codigo_prenda = r.codigo_prenda
INNER JOIN tipo_ropa tr ON r.id_tipo_ropa = tr.id_tipo_ropa
GROUP BY tr.nombre_tipo
ORDER BY subtotal DESC
LIMIT 5;
"""


def fetch() -> list[tuple[str, float]]:
    con = db.connect(readonly=True, autocommit=True)
    try:
        with con.cursor() as cur:
            cur.execute(QUERY_TORTA)
            return [(producto, float(subtotal)) for producto, subtotal in cur.fetchall()]
    finally:
        con.close()


def build(data: list[tuple[str, float]], output: Path) -> Path:
    fig, ax = plt.subplots(figsize=(8, 6))
    if data:
        labels = [d[0] for d in data]
        sizes = [d[1] for d in data]
        ax.pie(
            sizes,
            labels=labels,
            autopct="%1.1f%%",
            startangle=140,
            wedgeprops={"edgecolor": "white", "linewidth": 1.5},
        )
        ax.set_title("Participación del Top 5 Tipos de Ropa Más Vendidos", fontweight="bold")
    else:
        ax.text(0.5, 0.5, "Sin datos", ha="center", va="center")
    ax.axis("equal")
    fig.tight_layout()

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    plt.close(fig)
    return output


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Top 5 tipos de ropa por monto -> PNG (headless)")
    ap.add_argument("--output", default="outputs/top5_tipos_por_monto.png")
    args = ap.parse_args(argv)
    out = build(fetch(), Path(args.output))
    print(f"guardado: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
