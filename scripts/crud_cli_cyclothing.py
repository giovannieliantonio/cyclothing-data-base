"""CLI CRUD para Cyclothing (cliente, ropa, subasta, pedido, reserva, direccion, despacho).

Capa fina sobre crud_cyclothing. **Cualquier escritura requiere --confirm.**
Conexión por variables de entorno (ver .env.example). Sin credenciales en la línea de comandos.
Requiere aplicar schema/migration_qa.sql (baja lógica `activo`) para operaciones de baja/edición.

Ejemplos:
  python scripts/crud_cli_cyclothing.py cliente add --rut 1-9 --nombre Ana --apellido Pérez --confirm
  python scripts/crud_cli_cyclothing.py ropa add --marca 1 --tipo 1 --precio 10000 --estado Disponible --confirm
  python scripts/crud_cli_cyclothing.py subasta add --codigo-prenda 1 --precio-base 5000 --inicio 2026-01-01 --fin 2026-01-10 --estado Activa --confirm
  python scripts/crud_cli_cyclothing.py pedido add --rut 1-9 --metodo-pago 1 --modo-entrega 2 \
        --estado Completado --linea 1:10000 --descuento 0 --confirm
  python scripts/crud_cli_cyclothing.py reserva add --rut 1-9 --codigo-prenda 1 --monto 1000 --confirm
  python scripts/crud_cli_cyclothing.py reserva confirmar --id 1 --confirm
  python scripts/crud_cli_cyclothing.py cliente baja --rut 1-9 --confirm
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import crud_cyclothing as crud  # noqa: E402
import db_cyclothing as db  # noqa: E402


def _print(obj) -> None:
    print(json.dumps(obj, ensure_ascii=False, indent=2, default=str))


def _need_confirm(args) -> None:
    if not getattr(args, "confirm", False):
        raise SystemExit("Escritura no confirmada. Re-ejecuta con --confirm. Nada se modificó.")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="CRUD Cyclothing (--confirm para escribir)")
    sub = ap.add_subparsers(dest="entity", required=True)

    # ---------- cliente ----------
    c = sub.add_parser("cliente")
    cs = c.add_subparsers(dest="action", required=True)
    a = cs.add_parser("add"); a.add_argument("--rut", required=True); a.add_argument("--nombre", required=True); a.add_argument("--apellido", required=True); a.add_argument("--confirm", action="store_true")
    e = cs.add_parser("edit"); e.add_argument("--rut", required=True); e.add_argument("--nombre"); e.add_argument("--apellido"); e.add_argument("--confirm", action="store_true")
    b = cs.add_parser("baja"); b.add_argument("--rut", required=True); b.add_argument("--confirm", action="store_true")
    r = cs.add_parser("reactivar"); r.add_argument("--rut", required=True); r.add_argument("--confirm", action="store_true")

    # ---------- ropa ----------
    ro = sub.add_parser("ropa")
    rs = ro.add_subparsers(dest="action", required=True)
    a = rs.add_parser("add"); a.add_argument("--marca", type=int, required=True); a.add_argument("--tipo", type=int, required=True); a.add_argument("--precio", required=True); a.add_argument("--estado", required=True); a.add_argument("--confirm", action="store_true")
    e = rs.add_parser("edit"); e.add_argument("--codigo-prenda", type=int, required=True); e.add_argument("--marca", type=int); e.add_argument("--tipo", type=int); e.add_argument("--precio"); e.add_argument("--estado"); e.add_argument("--confirm", action="store_true")
    b = rs.add_parser("baja"); b.add_argument("--codigo-prenda", type=int, required=True); b.add_argument("--confirm", action="store_true")

    # ---------- subasta ----------
    s = sub.add_parser("subasta")
    ss = s.add_subparsers(dest="action", required=True)
    a = ss.add_parser("add"); a.add_argument("--codigo-prenda", type=int, required=True); a.add_argument("--precio-base", required=True); a.add_argument("--inicio", required=True); a.add_argument("--fin", required=True); a.add_argument("--estado", required=True); a.add_argument("--confirm", action="store_true")
    e = ss.add_parser("edit"); e.add_argument("--id", type=int, required=True); e.add_argument("--codigo-prenda", type=int); e.add_argument("--precio-base"); e.add_argument("--inicio"); e.add_argument("--fin"); e.add_argument("--estado"); e.add_argument("--confirm", action="store_true")
    b = ss.add_parser("baja"); b.add_argument("--id", type=int, required=True); b.add_argument("--confirm", action="store_true")

    # ---------- pedido ----------
    p = sub.add_parser("pedido")
    ps = p.add_subparsers(dest="action", required=True)
    a = ps.add_parser("add")
    a.add_argument("--rut", required=True); a.add_argument("--metodo-pago", type=int, required=True); a.add_argument("--modo-entrega", type=int, required=True)
    a.add_argument("--estado", required=True); a.add_argument("--descuento", default="0"); a.add_argument("--fecha")
    a.add_argument("--linea", action="append", required=True, help="codigo_prenda:precio_venta (repetible)")
    a.add_argument("--confirm", action="store_true")
    e = ps.add_parser("edit"); e.add_argument("--id", type=int, required=True); e.add_argument("--metodo-pago", type=int); e.add_argument("--modo-entrega", type=int); e.add_argument("--estado"); e.add_argument("--descuento"); e.add_argument("--fecha"); e.add_argument("--confirm", action="store_true")
    b = ps.add_parser("baja"); b.add_argument("--id", type=int, required=True); b.add_argument("--confirm", action="store_true")

    # ---------- reserva ----------
    rv = sub.add_parser("reserva")
    rvs = rv.add_subparsers(dest="action", required=True)
    a = rvs.add_parser("add"); a.add_argument("--rut", required=True); a.add_argument("--codigo-prenda", type=int, required=True); a.add_argument("--monto", required=True); a.add_argument("--confirmada", action="store_true"); a.add_argument("--confirm", action="store_true")
    e = rvs.add_parser("edit"); e.add_argument("--id", type=int, required=True); e.add_argument("--monto"); e.add_argument("--confirmada", dest="confirmacion", type=_strbool); e.add_argument("--confirm", action="store_true")
    b = rvs.add_parser("baja"); b.add_argument("--id", type=int, required=True); b.add_argument("--confirm", action="store_true")
    cf = rvs.add_parser("confirmar"); cf.add_argument("--id", type=int, required=True); cf.add_argument("--confirm", action="store_true")

    # ---------- direccion ----------
    d = sub.add_parser("direccion")
    ds = d.add_subparsers(dest="action", required=True)
    a = ds.add_parser("add"); a.add_argument("--rut", required=True); a.add_argument("--calle"); a.add_argument("--numero"); a.add_argument("--ciudad"); a.add_argument("--region"); a.add_argument("--confirm", action="store_true")

    args = ap.parse_args(argv)

    try:
        return _dispatch(args)
    except (crud.ValidationError, crud.ForeignKeyError) as e:
        _print({"ok": False, "error": str(e)})
        return 2
    except Exception as e:  # psycopg2.IntegrityError, etc.
        _print({"ok": False, "error": crud.explain_pg_error(e)})
        return 3


def _strbool(v: str) -> bool:
    return str(v).strip().lower() in ("1", "true", "t", "si", "sí", "yes", "y")


def _dispatch(args) -> int:
    ent, act = args.entity, args.action

    if ent == "cliente":
        if act == "add":
            _need_confirm(args)
            with db.transaction() as con:
                rut = crud.create_cliente(args.rut, args.nombre, args.apellido, con=con)
            _print({"ok": True, "rut_cliente": rut}); return 0
        if act == "edit":
            _need_confirm(args)
            with db.transaction() as con:
                crud.update_cliente(args.rut, nombre=args.nombre, apellido=args.apellido, con=con)
            _print({"ok": True}); return 0
        if act == "baja":
            _need_confirm(args)
            with db.transaction() as con:
                crud.soft_delete_cliente(args.rut, con=con)
            _print({"ok": True, "activo": False}); return 0
        if act == "reactivar":
            _need_confirm(args)
            with db.transaction() as con:
                crud.reactivar_cliente(args.rut, con=con)
            _print({"ok": True, "activo": True}); return 0

    if ent == "ropa":
        if act == "add":
            _need_confirm(args)
            with db.transaction() as con:
                cod = crud.create_ropa(args.marca, args.tipo, args.precio, args.estado, con=con)
            _print({"ok": True, "codigo_prenda": cod}); return 0
        if act == "edit":
            _need_confirm(args)
            with db.transaction() as con:
                crud.update_ropa(args.codigo_prenda, id_marca=args.marca, id_tipo_ropa=args.tipo, precio=args.precio, estado=args.estado, con=con)
            _print({"ok": True}); return 0
        if act == "baja":
            _need_confirm(args)
            with db.transaction() as con:
                crud.soft_delete_ropa(args.codigo_prenda, con=con)
            _print({"ok": True, "activo": False}); return 0

    if ent == "subasta":
        if act == "add":
            _need_confirm(args)
            with db.transaction() as con:
                ids = crud.create_subasta(args.codigo_prenda, args.precio_base, args.inicio, args.fin, args.estado, con=con)
            _print({"ok": True, "id_subasta": ids}); return 0
        if act == "edit":
            _need_confirm(args)
            with db.transaction() as con:
                crud.update_subasta(args.id, codigo_prenda=args.codigo_prenda, precio_base=args.precio_base, fecha_inicio=args.inicio, fecha_fin=args.fin, estado=args.estado, con=con)
            _print({"ok": True}); return 0
        if act == "baja":
            _need_confirm(args)
            with db.transaction() as con:
                crud.soft_delete_subasta(args.id, con=con)
            _print({"ok": True, "activo": False}); return 0

    if ent == "pedido":
        if act == "add":
            _need_confirm(args)
            lineas = []
            for raw in args.linea:
                cod, _, precio = raw.partition(":")
                lineas.append({"codigo_prenda": int(cod), "precio_venta": precio})
            with db.transaction() as con:
                idp = crud.create_pedido(args.rut, args.metodo_pago, args.modo_entrega, args.estado, lineas, descuento_monto=args.descuento, fecha_pedido=args.fecha, con=con)
            _print({"ok": True, "id_pedido": idp}); return 0
        if act == "edit":
            _need_confirm(args)
            with db.transaction() as con:
                crud.update_pedido(args.id, id_metodo_pago=args.metodo_pago, id_modo_entrega=args.modo_entrega, estado_pedido=args.estado, descuento_monto=args.descuento, fecha_pedido=args.fecha, con=con)
            _print({"ok": True}); return 0
        if act == "baja":
            _need_confirm(args)
            with db.transaction() as con:
                crud.soft_delete_pedido(args.id, con=con)
            _print({"ok": True, "activo": False}); return 0

    if ent == "reserva":
        if act == "add":
            _need_confirm(args)
            with db.transaction() as con:
                idr = crud.create_reserva(args.rut, args.codigo_prenda, args.monto, confirmacion=args.confirmada, con=con)
            _print({"ok": True, "id_reserva": idr}); return 0
        if act == "edit":
            _need_confirm(args)
            with db.transaction() as con:
                crud.update_reserva(args.id, monto=args.monto, confirmacion=args.confirmacion, con=con)
            _print({"ok": True}); return 0
        if act == "baja":
            _need_confirm(args)
            with db.transaction() as con:
                crud.soft_delete_reserva(args.id, con=con)
            _print({"ok": True, "activo": False}); return 0
        if act == "confirmar":
            _need_confirm(args)
            with db.transaction() as con:
                crud.confirmar_reserva(args.id, con=con)
            _print({"ok": True, "confirmacion": True}); return 0

    if ent == "direccion" and act == "add":
        _need_confirm(args)
        with db.transaction() as con:
            idd = crud.create_direccion(args.rut, calle=args.calle, numero=args.numero, ciudad=args.ciudad, region=args.region, con=con)
        _print({"ok": True, "id_direccion": idd}); return 0

    raise SystemExit(f"acción no soportada: {ent} {act}")


if __name__ == "__main__":
    raise SystemExit(main())
