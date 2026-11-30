"""Capa de servicio CRUD transaccional para Cyclothing.

Entidades con CRUD: cliente, ropa, subasta, pedido (+detalle_pedido), reserva.
Uso de tablas no explotadas: direccion, despacho, metodo_pago, modo_entrega,
(+ marca/tipo_ropa para ropa, puja/puja_ganadora/cambia_precio leídas por QA).

Principios:
  * Transacciones: todo o nada (with transaction(); commit/rollback).
  * Baja lógica: `activo=false`; no se borra físicamente. Requiere schema/migration_qa.sql.
  * Restricciones FK: se validan referencias antes de escribir y se dejan las FKs
    de PostgreSQL como red de seguridad; errores claros.
  * Validación de precios: numeric(10,2); >= 0; descuento <= subtotal.
  * NO se aplica nada por defecto; este módulo se usa desde la app / CLI con
    confirmación; aquí solo se define la lógica. No contiene credenciales.
"""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any, Iterable, Sequence

import psycopg2

from db_cyclothing import transaction

# ---------------- validación ----------------
MAX_NUMERIC_10_2 = Decimal("99999999.99")


class ValidationError(ValueError):
    """Dato inválido."""


class ForeignKeyError(ValidationError):
    """Referencia inexistente o inactiva."""


def _text(value: Any, field: str, *, required: bool = True, max_len: int | None = None) -> str:
    s = "" if value is None else str(value).strip()
    if required and not s:
        raise ValidationError(f"{field} es obligatorio")
    if max_len is not None and len(s) > max_len:
        raise ValidationError(f"{field} excede {max_len} caracteres")
    return s


def money(value: Any, field: str, *, allow_zero: bool = True) -> Decimal:
    """numeric(10,2): 2 decimales, no negativo, dentro de rango."""
    if value is None or (isinstance(value, str) and not value.strip()):
        raise ValidationError(f"{field} es obligatorio")
    try:
        d = Decimal(str(value).strip().replace(",", "."))
    except (InvalidOperation, ValueError):
        raise ValidationError(f"{field} no es un número válido: {value!r}")
    if d.as_tuple().exponent < -2:
        d = d.quantize(Decimal("0.01"))  # redondeo a 2 decimales
    if not allow_zero and d == 0:
        raise ValidationError(f"{field} debe ser mayor que 0")
    if d < 0:
        raise ValidationError(f"{field} no puede ser negativo")
    if d > MAX_NUMERIC_10_2:
        raise ValidationError(f"{field} excede numeric(10,2)")
    return d


def _as_dt(v) -> datetime | None:
    if v is None:
        return None
    if isinstance(v, datetime):
        return v
    if isinstance(v, date):
        return datetime(v.year, v.month, v.day)
    s = str(v).strip().replace("T", " ")
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            continue
    return None


def _exists(cur, table: str, pk: str, value: Any) -> bool:
    cur.execute(f"SELECT 1 FROM {table} WHERE {pk} = %s", (value,))
    return cur.fetchone() is not None


def _active_exists(cur, table: str, pk: str, value: Any) -> bool:
    """Existe y está activo si la tabla tiene columna activo."""
    cur.execute(f"SELECT 1 FROM {table} WHERE {pk} = %s", (value,))
    if cur.fetchone() is None:
        return False
    cur.execute(
        "SELECT 1 FROM information_schema.columns "
        "WHERE table_name=%s AND column_name='activo'",
        (table,),
    )
    if cur.fetchone() is not None:
        cur.execute(f"SELECT activo FROM {table} WHERE {pk} = %s", (value,))
        row = cur.fetchone()
        return bool(row and row[0])
    return True


def _require(cur, table: str, pk: str, value: Any, *, active: bool = True, what: str | None = None) -> None:
    ok = _active_exists(cur, table, pk, value) if active else _exists(cur, table, pk, value)
    if not ok:
        raise ForeignKeyError(f"{what or table} no existe o está inactivo: {value!r}")


# ---------------- catálogos (lectura) ----------------
def list_metodo_pago(con) -> list[tuple]:
    with con.cursor() as cur:
        cur.execute("SELECT id_metodo_pago, metodo_pago FROM metodo_pago ORDER BY metodo_pago")
        return cur.fetchall()


def list_modo_entrega(con) -> list[tuple]:
    with con.cursor() as cur:
        cur.execute("SELECT id_modo_entrega, modo_entrega FROM modo_entrega ORDER BY modo_entrega")
        return cur.fetchall()


def list_marca(con) -> list[tuple]:
    with con.cursor() as cur:
        cur.execute("SELECT id_marca, nombre_marca FROM marca ORDER BY nombre_marca")
        return cur.fetchall()


def list_tipo_ropa(con) -> list[tuple]:
    with con.cursor() as cur:
        cur.execute("SELECT id_tipo_ropa, nombre_tipo FROM tipo_ropa ORDER BY nombre_tipo")
        return cur.fetchall()


# ===================== CLIENTE =====================
def create_cliente(rut: str, nombre: str, apellido: str, *, con=None) -> str:
    rut = _text(rut, "rut_cliente", max_len=12)
    nombre = _text(nombre, "nombre", max_len=100)
    apellido = _text(apellido, "apellido", max_len=100)

    def _do(c):
        with c.cursor() as cur:
            cur.execute(
                "INSERT INTO cliente (rut_cliente, nombre, apellido) VALUES (%s, %s, %s)",
                (rut, nombre, apellido),
            )
        return rut

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def update_cliente(rut: str, *, nombre: str | None = None, apellido: str | None = None, con=None) -> None:
    rut = _text(rut, "rut_cliente", max_len=12)

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "cliente", "rut_cliente", rut, active=False, what="cliente")
            sets, params = [], []
            if nombre is not None:
                sets.append("nombre = %s"); params.append(_text(nombre, "nombre", max_len=100))
            if apellido is not None:
                sets.append("apellido = %s"); params.append(_text(apellido, "apellido", max_len=100))
            if not sets:
                return
            params.append(rut)
            cur.execute(f"UPDATE cliente SET {', '.join(sets)} WHERE rut_cliente = %s", params)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def soft_delete_cliente(rut: str, *, con=None) -> None:
    """Baja lógica. No borra; pedidos/pujas/reservas siguen referenciando. Requiere migration_qa.sql."""
    rut = _text(rut, "rut_cliente", max_len=12)

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "cliente", "rut_cliente", rut, active=False, what="cliente")
            cur.execute("UPDATE cliente SET activo = false WHERE rut_cliente = %s", (rut,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def reactivar_cliente(rut: str, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            cur.execute("UPDATE cliente SET activo = true WHERE rut_cliente = %s", (rut,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


# ---------- direccion (uso de tabla no explotada) ----------
def create_direccion(rut_cliente: str, *, calle=None, numero=None, ciudad=None, region=None, con=None) -> int:
    rut_cliente = _text(rut_cliente, "rut_cliente", max_len=12)

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "cliente", "rut_cliente", rut_cliente, active=False, what="cliente")
            cur.execute(
                "INSERT INTO direccion (rut_cliente, calle, numero, ciudad, region) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id_direccion",
                (
                    rut_cliente,
                    _text(calle, "calle", required=False, max_len=150) or None,
                    _text(numero, "numero", required=False, max_len=20) or None,
                    _text(ciudad, "ciudad", required=False, max_len=100) or None,
                    _text(region, "region", required=False, max_len=100) or None,
                ),
            )
            return int(cur.fetchone()[0])

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def list_direccion(rut_cliente: str, con) -> list[tuple]:
    with con.cursor() as cur:
        cur.execute(
            "SELECT id_direccion, calle, numero, ciudad, region FROM direccion "
            "WHERE rut_cliente = %s ORDER BY id_direccion",
            (rut_cliente,),
        )
        return cur.fetchall()


# ===================== ROPA =====================
def create_ropa(id_marca: int, id_tipo_ropa: int, precio: Any, estado: str, *, con=None) -> int:
    precio_d = money(precio, "precio")
    estado = _text(estado, "estado", max_len=50)

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "marca", "id_marca", id_marca, active=False, what="marca")
            _require(cur, "tipo_ropa", "id_tipo_ropa", id_tipo_ropa, active=False, what="tipo_ropa")
            cur.execute(
                "INSERT INTO ropa (id_marca, id_tipo_ropa, precio, estado) "
                "VALUES (%s, %s, %s, %s) RETURNING codigo_prenda",
                (id_marca, id_tipo_ropa, precio_d, estado),
            )
            return int(cur.fetchone()[0])

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def update_ropa(codigo_prenda: int, *, id_marca=None, id_tipo_ropa=None, precio=None, estado=None, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=False, what="ropa")
            sets, params = [], []
            if id_marca is not None:
                _require(cur, "marca", "id_marca", id_marca, active=False, what="marca")
                sets.append("id_marca = %s"); params.append(id_marca)
            if id_tipo_ropa is not None:
                _require(cur, "tipo_ropa", "id_tipo_ropa", id_tipo_ropa, active=False, what="tipo_ropa")
                sets.append("id_tipo_ropa = %s"); params.append(id_tipo_ropa)
            if precio is not None:
                sets.append("precio = %s"); params.append(money(precio, "precio"))
            if estado is not None:
                sets.append("estado = %s"); params.append(_text(estado, "estado", max_len=50))
            if not sets:
                return
            params.append(codigo_prenda)
            cur.execute(f"UPDATE ropa SET {', '.join(sets)} WHERE codigo_prenda = %s", params)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def soft_delete_ropa(codigo_prenda: int, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=False, what="ropa")
            cur.execute("UPDATE ropa SET activo = false WHERE codigo_prenda = %s", (codigo_prenda,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


# ===================== SUBASTA =====================
def create_subasta(codigo_prenda: int, precio_base: Any, fecha_inicio, fecha_fin, estado: str, *, con=None) -> int:
    precio_d = money(precio_base, "precio_base")
    estado = _text(estado, "estado", max_len=50)
    ini_dt, fin_dt = _as_dt(fecha_inicio), _as_dt(fecha_fin)
    if ini_dt is not None and fin_dt is not None and fin_dt < ini_dt:
        raise ValidationError("fecha_fin no puede ser anterior a fecha_inicio")

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=False, what="ropa")
            cur.execute(
                "INSERT INTO subasta (codigo_prenda, precio_base, fecha_inicio, fecha_fin, estado) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id_subasta",
                (codigo_prenda, precio_d, fecha_inicio, fecha_fin, estado),
            )
            return int(cur.fetchone()[0])

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def update_subasta(id_subasta: int, *, codigo_prenda=None, precio_base=None,
                   fecha_inicio=None, fecha_fin=None, estado=None, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "subasta", "id_subasta", id_subasta, active=False, what="subasta")
            sets, params = [], []
            if codigo_prenda is not None:
                _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=False, what="ropa")
                sets.append("codigo_prenda = %s"); params.append(codigo_prenda)
            if precio_base is not None:
                sets.append("precio_base = %s"); params.append(money(precio_base, "precio_base"))
            if fecha_inicio is not None:
                sets.append("fecha_inicio = %s"); params.append(fecha_inicio)
            if fecha_fin is not None:
                sets.append("fecha_fin = %s"); params.append(fecha_fin)
            if estado is not None:
                sets.append("estado = %s"); params.append(_text(estado, "estado", max_len=50))
            if not sets:
                return
            # validar coherencia de fechas tras el cambio
            cur.execute("SELECT fecha_inicio, fecha_fin FROM subasta WHERE id_subasta = %s", (id_subasta,))
            cur_ini, cur_fin = cur.fetchone()
            new_ini = fecha_inicio if fecha_inicio is not None else cur_ini
            new_fin = fecha_fin if fecha_fin is not None else cur_fin
            ini_dt, fin_dt = _as_dt(new_ini), _as_dt(new_fin)
            if ini_dt is not None and fin_dt is not None and fin_dt < ini_dt:
                raise ValidationError("fecha_fin no puede ser anterior a fecha_inicio")
            params.append(id_subasta)
            cur.execute(f"UPDATE subasta SET {', '.join(sets)} WHERE id_subasta = %s", params)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def soft_delete_subasta(id_subasta: int, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "subasta", "id_subasta", id_subasta, active=False, what="subasta")
            cur.execute("UPDATE subasta SET activo = false WHERE id_subasta = %s", (id_subasta,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


# ===================== PEDIDO (+ detalle, despacho) =====================
def create_pedido(
    rut_cliente: str,
    id_metodo_pago: int,
    id_modo_entrega: int,
    estado_pedido: str,
    lineas: Sequence[dict],          # [{codigo_prenda, precio_venta}, ...]
    *,
    descuento_monto: Any = 0,
    fecha_pedido=None,
    despacho: dict | None = None,    # {id_direccion?, estado, fecha_envio?, fecha_entrega?}
    con=None,
) -> int:
    """Crea pedido + líneas (+ despacho) en UNA transacción. Valida FK y precios."""
    rut_cliente = _text(rut_cliente, "rut_cliente", max_len=12)
    estado_pedido = _text(estado_pedido, "estado_pedido", max_len=50)
    descuento_d = money(descuento_monto or 0, "descuento_monto")
    if not lineas:
        raise ValidationError("un pedido necesita al menos una línea en detalle_pedido")

    # validar + normalizar líneas; sin codigo_prenda duplicado (PK)
    norm = []
    seen = set()
    subtotal = Decimal("0")
    for i, ln in enumerate(lineas):
        try:
            cod = int(ln["codigo_prenda"])
        except (KeyError, TypeError, ValueError):
            raise ValidationError(f"línea {i}: codigo_prenda inválido")
        if cod in seen:
            raise ValidationError(f"codigo_prenda duplicado en el pedido: {cod}")
        seen.add(cod)
        precio_v = money(ln.get("precio_venta"), f"precio_venta (línea {i})")
        subtotal += precio_v
        norm.append((cod, precio_v))
    if descuento_d > subtotal:
        raise ValidationError("descuento_monto no puede superar el subtotal")

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "cliente", "rut_cliente", rut_cliente, active=True, what="cliente")
            _require(cur, "metodo_pago", "id_metodo_pago", id_metodo_pago, active=False, what="metodo_pago")
            _require(cur, "modo_entrega", "id_modo_entrega", id_modo_entrega, active=False, what="modo_entrega")
            for cod, _ in norm:
                _require(cur, "ropa", "codigo_prenda", cod, active=True, what="ropa")

            if fecha_pedido is not None:
                cur.execute(
                    "INSERT INTO pedido (id_metodo_pago, id_modo_entrega, rut_cliente, estado_pedido, descuento_monto, fecha_pedido) "
                    "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id_pedido",
                    (id_metodo_pago, id_modo_entrega, rut_cliente, estado_pedido, descuento_d, fecha_pedido),
                )
            else:
                cur.execute(
                    "INSERT INTO pedido (id_metodo_pago, id_modo_entrega, rut_cliente, estado_pedido, descuento_monto) "
                    "VALUES (%s, %s, %s, %s, %s) RETURNING id_pedido",
                    (id_metodo_pago, id_modo_entrega, rut_cliente, estado_pedido, descuento_d),
                )
            id_pedido = int(cur.fetchone()[0])

            for cod, precio_v in norm:
                cur.execute(
                    "INSERT INTO detalle_pedido (id_pedido, codigo_prenda, precio_venta) VALUES (%s, %s, %s)",
                    (id_pedido, cod, precio_v),
                )

            if despacho is not None:
                _insert_despacho(cur, id_pedido, despacho, rut_cliente=rut_cliente)
        return id_pedido

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def _insert_despacho(cur, id_pedido: int, despacho: dict, *, rut_cliente: str) -> None:
    estado = _text(despacho.get("estado", "Pendiente"), "despacho.estado", max_len=50)
    id_direccion = despacho.get("id_direccion")
    if id_direccion is not None:
        _require(cur, "direccion", "id_direccion", id_direccion, active=False, what="direccion")
        # la dirección debe pertenecer al cliente del pedido
        cur.execute("SELECT rut_cliente FROM direccion WHERE id_direccion = %s", (id_direccion,))
        owner = cur.fetchone()[0]
        if owner != rut_cliente:
            raise ForeignKeyError("la dirección no pertenece al cliente del pedido")
    cur.execute(
        "INSERT INTO despacho (id_pedido, id_direccion, estado, fecha_envio, fecha_entrega) "
        "VALUES (%s, %s, %s, %s, %s)",
        (id_pedido, id_direccion, estado, despacho.get("fecha_envio"), despacho.get("fecha_entrega")),
    )


def update_pedido(id_pedido: int, *, id_metodo_pago=None, id_modo_entrega=None, estado_pedido=None,
                  descuento_monto=None, fecha_pedido=None, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "pedido", "id_pedido", id_pedido, active=False, what="pedido")
            sets, params = [], []
            if id_metodo_pago is not None:
                _require(cur, "metodo_pago", "id_metodo_pago", id_metodo_pago, active=False, what="metodo_pago")
                sets.append("id_metodo_pago = %s"); params.append(id_metodo_pago)
            if id_modo_entrega is not None:
                _require(cur, "modo_entrega", "id_modo_entrega", id_modo_entrega, active=False, what="modo_entrega")
                sets.append("id_modo_entrega = %s"); params.append(id_modo_entrega)
            if estado_pedido is not None:
                sets.append("estado_pedido = %s"); params.append(_text(estado_pedido, "estado_pedido", max_len=50))
            if descuento_monto is not None:
                d = money(descuento_monto, "descuento_monto")
                cur.execute("SELECT COALESCE(SUM(precio_venta),0) FROM detalle_pedido WHERE id_pedido = %s", (id_pedido,))
                subtotal = cur.fetchone()[0]
                if d > subtotal:
                    raise ValidationError("descuento_monto no puede superar el subtotal")
                sets.append("descuento_monto = %s"); params.append(d)
            if fecha_pedido is not None:
                sets.append("fecha_pedido = %s"); params.append(fecha_pedido)
            if not sets:
                return
            params.append(id_pedido)
            cur.execute(f"UPDATE pedido SET {', '.join(sets)} WHERE id_pedido = %s", params)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def add_detalle(id_pedido: int, codigo_prenda: int, precio_venta: Any, *, con=None) -> None:
    precio_v = money(precio_venta, "precio_venta")

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "pedido", "id_pedido", id_pedido, active=False, what="pedido")
            _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=True, what="ropa")
            cur.execute(
                "INSERT INTO detalle_pedido (id_pedido, codigo_prenda, precio_venta) VALUES (%s, %s, %s)",
                (id_pedido, codigo_prenda, precio_v),
            )
            _recheck_discount(cur, id_pedido)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def remove_detalle(id_pedido: int, codigo_prenda: int, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            cur.execute("DELETE FROM detalle_pedido WHERE id_pedido = %s AND codigo_prenda = %s", (id_pedido, codigo_prenda))
            _recheck_discount(cur, id_pedido)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def _recheck_discount(cur, id_pedido: int) -> None:
    cur.execute("SELECT COALESCE(SUM(precio_venta),0), (SELECT descuento_monto FROM pedido WHERE id_pedido=%s) "
                "FROM detalle_pedido WHERE id_pedido=%s", (id_pedido, id_pedido))
    subtotal, descuento = cur.fetchone()
    if descuento is not None and descuento > subtotal:
        raise ValidationError("descuento_monto superaría el subtotal tras cambiar líneas")


def soft_delete_pedido(id_pedido: int, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "pedido", "id_pedido", id_pedido, active=False, what="pedido")
            cur.execute("UPDATE pedido SET activo = false WHERE id_pedido = %s", (id_pedido,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


# ---------- despacho (uso de tabla no explotada) ----------
def upsert_despacho(id_pedido: int, *, id_direccion=None, estado="Pendiente",
                    fecha_envio=None, fecha_entrega=None, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "pedido", "id_pedido", id_pedido, active=False, what="pedido")
            cur.execute("SELECT rut_cliente FROM pedido WHERE id_pedido = %s", (id_pedido,))
            rut = cur.fetchone()[0]
            _insert_or_update_despacho(cur, id_pedido, rut, id_direccion, estado, fecha_envio, fecha_entrega)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def _insert_or_update_despacho(cur, id_pedido, rut_cliente, id_direccion, estado, fecha_envio, fecha_entrega) -> None:
    estado = _text(estado, "despacho.estado", max_len=50)
    if id_direccion is not None:
        _require(cur, "direccion", "id_direccion", id_direccion, active=False, what="direccion")
        cur.execute("SELECT rut_cliente FROM direccion WHERE id_direccion = %s", (id_direccion,))
        if cur.fetchone()[0] != rut_cliente:
            raise ForeignKeyError("la dirección no pertenece al cliente del pedido")
    cur.execute(
        """
        INSERT INTO despacho (id_pedido, id_direccion, estado, fecha_envio, fecha_entrega)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (id_pedido) DO UPDATE SET
            id_direccion = EXCLUDED.id_direccion,
            estado = EXCLUDED.estado,
            fecha_envio = EXCLUDED.fecha_envio,
            fecha_entrega = EXCLUDED.fecha_entrega
        """,
        (id_pedido, id_direccion, estado, fecha_envio, fecha_entrega),
    )


# ===================== RESERVA =====================
def create_reserva(rut_cliente: str, codigo_prenda: int, monto: Any, *, confirmacion=False, fecha_reserva=None, con=None) -> int:
    rut_cliente = _text(rut_cliente, "rut_cliente", max_len=12)
    monto_d = money(monto, "monto")

    def _do(c):
        with c.cursor() as cur:
            _require(cur, "cliente", "rut_cliente", rut_cliente, active=True, what="cliente")
            _require(cur, "ropa", "codigo_prenda", codigo_prenda, active=True, what="ropa")
            if fecha_reserva is not None:
                cur.execute(
                    "INSERT INTO reserva (rut_cliente, codigo_prenda, confirmacion, monto, fecha_reserva) "
                    "VALUES (%s, %s, %s, %s, %s) RETURNING id_reserva",
                    (rut_cliente, codigo_prenda, bool(confirmacion), monto_d, fecha_reserva),
                )
            else:
                cur.execute(
                    "INSERT INTO reserva (rut_cliente, codigo_prenda, confirmacion, monto) "
                    "VALUES (%s, %s, %s, %s) RETURNING id_reserva",
                    (rut_cliente, codigo_prenda, bool(confirmacion), monto_d),
                )
            return int(cur.fetchone()[0])

    if con is not None:
        return _do(con)
    with transaction() as c:
        return _do(c)


def update_reserva(id_reserva: int, *, confirmacion=None, monto=None, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "reserva", "id_reserva", id_reserva, active=False, what="reserva")
            sets, params = [], []
            if confirmacion is not None:
                sets.append("confirmacion = %s"); params.append(bool(confirmacion))
            if monto is not None:
                sets.append("monto = %s"); params.append(money(monto, "monto"))
            if not sets:
                return
            params.append(id_reserva)
            cur.execute(f"UPDATE reserva SET {', '.join(sets)} WHERE id_reserva = %s", params)

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def soft_delete_reserva(id_reserva: int, *, con=None) -> None:
    def _do(c):
        with c.cursor() as cur:
            _require(cur, "reserva", "id_reserva", id_reserva, active=False, what="reserva")
            cur.execute("UPDATE reserva SET activo = false WHERE id_reserva = %s", (id_reserva,))

    if con is not None:
        _do(con)
    else:
        with transaction() as c:
            _do(c)


def confirmar_reserva(id_reserva: int, *, con=None) -> None:
    update_reserva(id_reserva, confirmacion=True, con=con)


# ---------------- utilidad: traducir errores de PostgreSQL ----------------
def explain_pg_error(exc: Exception) -> str:
    """Mensaje claro para FK / unique / check de PostgreSQL (p. ej. psycopg2.IntegrityError)."""
    if isinstance(exc, psycopg2.IntegrityError):
        diag = getattr(exc, "diag", None)
        code = getattr(exc, "pgcode", "")
        if diag is not None:
            detail = diag.message_detail or diag.message_primary or str(exc)
        else:
            detail = str(exc)
        kind = {
            "23503": "Restricción de clave foránea (referencia inexistente)",
            "23505": "Violación de unicidad",
            "23514": "Violación de CHECK",
            "23502": "NOT NULL violado",
        }.get(code, "Violación de integridad")
        return f"{kind}: {detail}"
    return str(exc)
