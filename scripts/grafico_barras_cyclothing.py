"""Gráfico de ventas totales por mes (Cyclothing).

Guarda PNG con plt.savefig en vez de plt.show().
Compatible con entornos sin pantalla: backend 'Agg'.
Credenciales por variables de entorno (ver .env.example); sin secretos hardcodeados.

Uso:
    python scripts/grafico_barras_cyclothing.py [--output outputs/ventas_totales_por_mes.png]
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

QUERY_BARRAS = """
SELECT
    TO_CHAR(p.fecha_pedido, 'YYYY-MM') AS mes,
    SUM(dp.precio_venta) AS total_ventas
FROM pedido p
JOIN detalle_pedido dp ON p.id_pedido = dp.id_pedido
GROUP BY mes
ORDER BY mes;
"""


def fetch() -> list[tuple[str, float]]:
    con = db.connect(readonly=True, autocommit=True)
    try:
        with con.cursor() as cur:
            cur.execute(QUERY_BARRAS)
            return [(mes, float(total)) for mes, total in cur.fetchall()]
    finally:
        con.close()


def build(data: list[tuple[str, float]], output: Path) -> Path:
    meses = [d[0] for d in data]
    totales = [d[1] for d in data]

    fig, ax = plt.subplots(figsize=(9, 5))
    barras = ax.bar(meses, totales, color="#2b5c8f", width=0.5)
    ax.set_title("Ventas Totales por Mes", fontweight="bold")
    ax.set_xlabel("Mes")
    ax.set_ylabel("Total ($)")
    ax.grid(axis="y", linestyle="--", alpha=0.5)

    max_val = max(totales) if totales else 0
    for barra in barras:
        y = barra.get_height()
        ax.text(
            barra.get_x() + barra.get_width() / 2,
            y + (max_val * 0.02),
            f"${y:,.0f}",
            ha="center",
            fontsize=9,
        )
    ax.set_ylim(0, max_val * 1.15 if max_val > 0 else 1)
    fig.tight_layout()

    output.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(output, dpi=150)
    plt.close(fig)
    return output


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Ventas totales por mes -> PNG (headless)")
    ap.add_argument("--output", default="outputs/ventas_totales_por_mes.png")
    args = ap.parse_args(argv)
    out = build(fetch(), Path(args.output))
    print(f"guardado: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
