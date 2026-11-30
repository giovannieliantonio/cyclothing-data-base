"""Módulo de control de calidad de datos (Cyclothing).

Eleva las auditorías existentes a un módulo reutilizable:

  1. inventario sin estado 'Vendido'
     (prendas vendidas en detalle_pedido cuyo ropa.estado no es 'Vendido')
  2. Cambia_precio vs puja ganadora
     (cambia_precio.precio_nuevo debe coincidir con puja.monto_ofertado
      de la puja ganadora; tolerancia 0.5; y toda puja ganadora debe tener
       cambia_precio; sin cambia_precio de pujas no ganadoras)

Política: **solo lectura**. Devuelve hallazgos + SQL sugerido para corregir,
pero **no modifica la base de datos**. Las correcciones sugeridas van entre
transacción, con backup previo, y requieren revisión humana.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

# Tolerancia usada por la app original para comparar precios numeric(10,2)
TOLERANCIA_PRECIO = 0.5
ESTADO_VENDIDO = "Vendido"

SQL_HEADER = (
    "-- SQL sugerido (REVISAR antes de aplicar; NO se aplica automáticamente).\n"
    "-- Hacer backup; ejecutar dentro de BEGIN; ... COMMIT; en staging primero.\n"
)


@dataclass
class Finding:
    rule: str                 # id estable de la regla
    title: str                # título legible
    severity: str             # 'error' | 'warning' | 'info'
    count: int                # número de filas afectadas
    description: str
    sample: list[tuple] = field(default_factory=list)   # muestra (máx 50)
    suggested_sql: list[str] = field(default_factory=list)
    base_rule: bool = False   # ¿es una de las 2 reglas base?


def _rows(cur, sql: str, params=()):
    cur.execute(sql, params)
    return cur.fetchall()


# ---------------- Regla base 1: inventario sin estado 'Vendido' ----------------
def check_inventario_sin_vendido(cur, sample_limit: int = 50) -> Finding:
    sold_not_vendido = _rows(
        cur,
        """
        SELECT dp.id_pedido, dp.codigo_prenda, r.estado
        FROM detalle_pedido dp
        JOIN ropa r ON r.codigo_prenda = dp.codigo_prenda
        WHERE lower(trim(r.estado)) <> lower(%s)
        ORDER BY 1, 2
        """,
        (ESTADO_VENDIDO,),
    )
    codigos = sorted({int(r[1]) for r in sold_not_vendido})
    suggested = []
    if codigos:
        arr = ", ".join(str(c) for c in codigos)
        suggested.append(
            "BEGIN;\n"
            f"UPDATE ropa SET estado = 'Vendido' WHERE codigo_prenda = ANY (ARRAY[{arr}]);\n"
            "-- revisar; COMMIT;"
        )
    return Finding(
        rule="inventario_sin_vendido",
        title="Inventario sin estado 'Vendido'",
        severity="error" if sold_not_vendido else "info",
        count=len(sold_not_vendido),
        description=(
            "Prendas que aparecen en detalle_pedido (vendidas) pero ropa.estado no es "
            f"'{ESTADO_VENDIDO}' (comparación insensible a mayúsculas/espacios)."
        ),
        sample=sold_not_vendido[:sample_limit],
        suggested_sql=suggested,
        base_rule=True,
    )


# ------------- Regla base 2: Cambia_precio vs puja ganadora -------------
def check_cambia_precio_vs_puja(cur, sample_limit: int = 50) -> list[Finding]:
    findings: list[Finding] = []

    # 2a) precio_nuevo != monto_ofertado de la puja ganadora
    mismatch = _rows(
        cur,
        """
        SELECT pg.id_puja_ganadora, pg.id_puja, cp.id_cambia_precio,
               cp.precio_nuevo, p.monto_ofertado, (cp.precio_nuevo - p.monto_ofertado) AS dif
        FROM puja_ganadora pg
        JOIN puja p ON p.id_puja = pg.id_puja
        JOIN cambia_precio cp ON cp.id_puja = pg.id_puja
        WHERE abs(cp.precio_nuevo - p.monto_ofertado) >= %s
        ORDER BY 1
        """,
        (TOLERANCIA_PRECIO,),
    )
    sugg = []
    if mismatch:
        sugg.append(
            "BEGIN;\n"
            "UPDATE cambia_precio cp SET precio_nuevo = p.monto_ofertado\n"
            "FROM puja p\n"
            "WHERE p.id_puja = cp.id_puja\n"
            "  AND cp.id_puja IN (SELECT id_puja FROM puja_ganadora)\n"
            f"  AND abs(cp.precio_nuevo - p.monto_ofertado) >= {TOLERANCIA_PRECIO};\n"
            "-- revisar precio_anterior; COMMIT;"
        )
    findings.append(Finding(
        rule="cambia_precio_vs_puja_ganadora",
        title="Cambia_precio no coincide con la puja ganadora",
        severity="error" if mismatch else "info",
        count=len(mismatch),
        description=(
            "cambia_precio.precio_nuevo debe coincidir con puja.monto_ofertado de la "
            f"puja ganadora (tolerancia {TOLERANCIA_PRECIO})."
        ),
        sample=mismatch[:sample_limit],
        suggested_sql=sugg,
        base_rule=True,
    ))

    # 2b) puja ganadora sin cambia_precio (la app actual las oculta con INNER JOIN)
    no_cp = _rows(
        cur,
        """
        SELECT pg.id_puja_ganadora, pg.id_puja, p.monto_ofertado, s.precio_base
        FROM puja_ganadora pg
        JOIN puja p ON p.id_puja = pg.id_puja
        JOIN subasta s ON s.id_subasta = p.id_subasta
        WHERE NOT EXISTS (SELECT 1 FROM cambia_precio cp WHERE cp.id_puja = pg.id_puja)
        ORDER BY 1
        """,
    )
    sugg = []
    if no_cp:
        sugg.append(
            "BEGIN;\n"
            "INSERT INTO cambia_precio (id_puja, precio_anterior, precio_nuevo, fecha_cambio)\n"
            "SELECT pg.id_puja, s.precio_base, p.monto_ofertado, pg.fecha_cierre\n"
            "FROM puja_ganadora pg\n"
            "JOIN puja p ON p.id_puja = pg.id_puja\n"
            "JOIN subasta s ON s.id_subasta = p.id_subasta\n"
            "WHERE NOT EXISTS (SELECT 1 FROM cambia_precio cp WHERE cp.id_puja = pg.id_puja);\n"
            "-- revisar precio_anterior; COMMIT;"
        )
    findings.append(Finding(
        rule="puja_ganadora_sin_cambia_precio",
        title="Puja ganadora sin registro en cambia_precio",
        severity="warning" if no_cp else "info",
        count=len(no_cp),
        description=(
            "Toda puja ganadora debería tener un registro en cambia_precio; "
            "la app actual las descarta con INNER JOIN."
        ),
        sample=no_cp[:sample_limit],
        suggested_sql=sugg,
        base_rule=True,
    ))

    # 2c) cambia_precio de pujas NO ganadoras
    extra_cp = _rows(
        cur,
        """
        SELECT cp.id_cambia_precio, cp.id_puja, cp.precio_nuevo
        FROM cambia_precio cp
        WHERE NOT EXISTS (SELECT 1 FROM puja_ganadora pg WHERE pg.id_puja = cp.id_puja)
        ORDER BY 1
        """,
    )
    sugg = []
    if extra_cp:
        sugg.append(
            "BEGIN;\n"
            "DELETE FROM cambia_precio cp\n"
            "WHERE NOT EXISTS (SELECT 1 FROM puja_ganadora pg WHERE pg.id_puja = cp.id_puja);\n"
            "-- revisar; COMMIT;"
        )
    findings.append(Finding(
        rule="cambia_precio_sin_puja_ganadora",
        title="cambia_precio de puja no ganadora",
        severity="warning" if extra_cp else "info",
        count=len(extra_cp),
        description="Registros en cambia_precio cuya puja no es la puja ganadora.",
        sample=extra_cp[:sample_limit],
        suggested_sql=sugg,
        base_rule=True,
    ))
    return findings


# --------------------- Chequeos extra (no base) ---------------------
def check_extra(cur, sample_limit: int = 50) -> list[Finding]:
    out: list[Finding] = []

    pedidos_en_proceso = _rows(
        cur,
        """
        SELECT p.id_pedido, p.estado_pedido
        FROM pedido p
        WHERE lower(trim(p.estado_pedido)) = 'en proceso'
          AND EXISTS (
              SELECT 1 FROM detalle_pedido dp
              JOIN ropa r ON r.codigo_prenda = dp.codigo_prenda
              WHERE dp.id_pedido = p.id_pedido AND lower(trim(r.estado)) = 'vendido')
        ORDER BY 1
        """,
    )
    sugg = []
    if pedidos_en_proceso:
        ids = ", ".join(str(int(p[0])) for p in pedidos_en_proceso)
        sugg.append(
            "BEGIN;\n"
            "-- revisar: si la prenda está vendida y despachada, marcar el pedido como completado\n"
            f"UPDATE pedido SET estado_pedido = 'Completado' WHERE id_pedido = ANY (ARRAY[{ids}]);\n"
            "-- o revisar ropa.estado / despacho.estado; COMMIT;"
        )
    out.append(Finding(
        rule="pedido_en_proceso_con_ropa_vendida",
        title="Pedido 'En proceso' con prenda 'Vendido'",
        severity="warning" if pedidos_en_proceso else "info",
        count=len(pedidos_en_proceso),
        description=(
            "Pedidos no completados cuyas prendas ya figuran como 'Vendido'. "
            "Revisar estado del pedido (no es una de las 2 reglas base)."
        ),
        sample=pedidos_en_proceso[:sample_limit],
        suggested_sql=sugg,
    ))

    reservas_vendido = _rows(
        cur,
        """
        SELECT r.id_reserva, r.codigo_prenda, r.confirmacion
        FROM reserva r JOIN ropa rpa ON rpa.codigo_prenda = r.codigo_prenda
        WHERE lower(trim(rpa.estado)) = 'vendido'
        ORDER BY 1
        """,
    )
    sugg = []
    if reservas_vendido:
        ids = ", ".join(str(int(r[0])) for r in reservas_vendido)
        sugg.append(
            "BEGIN;\n"
            "-- revisar negocio: confirmar o dar de baja lógica reservas obsoletas\n"
            f"-- UPDATE reserva SET confirmacion = true WHERE id_reserva = ANY (ARRAY[{ids}]);\n"
            f"-- o: UPDATE reserva SET activo = false WHERE id_reserva = ANY (ARRAY[{ids}]);  -- requiere schema/migration_qa.sql\n"
            "-- COMMIT;"
        )
    out.append(Finding(
        rule="reserva_sobre_ropa_vendida",
        title="Reserva sobre ropa ya 'Vendido'",
        severity="warning" if reservas_vendido else "info",
        count=len(reservas_vendido),
        description="Reservas sobre prendas que ya están vendidas (no base).",
        sample=reservas_vendido[:sample_limit],
        suggested_sql=sugg,
    ))

    sin_confirmar = _rows(cur, "SELECT id_reserva FROM reserva WHERE confirmacion = false ORDER BY 1")
    out.append(Finding(
        rule="reserva_sin_confirmar",
        title="Reserva sin confirmar",
        severity="info",
        count=len(sin_confirmar),
        description="Reservas con confirmacion=false (no base).",
        sample=sin_confirmar[:sample_limit],
    ))
    return out


def run_quality_checks(con, include_extra: bool = True) -> list[Finding]:
    """Ejecuta todas las auditorías en modo solo lectura y devuelve hallazgos."""
    con.set_session(readonly=True, autocommit=True)
    findings: list[Finding] = []
    with con.cursor() as cur:
        findings.append(check_inventario_sin_vendido(cur))
        findings.extend(check_cambia_precio_vs_puja(cur))
        if include_extra:
            findings.extend(check_extra(cur))
    return findings


def findings_to_markdown(findings: list[Finding]) -> str:
    lines = ["# Control de calidad de datos — Cyclothing", "",
             "Modo: **solo lectura**; SQL sugerido NO aplicado.", ""]
    total_err = sum(1 for f in findings if f.severity == "error" and f.count)
    lines.append(f"**Hallazgos con inconsistencias:** {sum(1 for f in findings if f.count)} "
                 f"| **Errores (reglas base):** {total_err}")
    lines.append("")
    for f in findings:
        icon = {"error": "❌", "warning": "⚠️", "info": "ℹ️"}.get(f.severity, "•")
        base = " *(regla base)*" if f.base_rule else ""
        lines.append(f"## {icon} {f.title}{base}")
        lines.append(f"- regla: `{f.rule}` · severidad: `{f.severity}` · afectadas: **{f.count}**")
        lines.append(f"- {f.description}")
        if f.sample:
            lines.append("")
            lines.append("```")
            for row in f.sample:
                lines.append(repr(tuple(row)))
            lines.append("```")
        if f.suggested_sql:
            lines.append("")
            lines.append("**SQL sugerido (revisar, NO aplicado):**")
            for s in f.suggested_sql:
                lines.append("```sql")
                lines.append(s)
                lines.append("```")
        lines.append("")
    return "\n".join(lines)


def findings_to_sql(findings: list[Finding]) -> str:
    chunks = [SQL_HEADER]
    for f in findings:
        for s in f.suggested_sql:
            chunks.append(f"-- [{f.rule}] {f.title} · {f.count} afectadas\n{s}\n")
    return "\n".join(chunks)
