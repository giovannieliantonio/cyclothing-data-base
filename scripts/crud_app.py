"""CRUD Tkinter para Cyclothing (cliente, ropa, subasta, pedido, reserva).

Usa la capa transaccional crud_cyclothing. Toda escritura pide confirmación.
Requiere aplicar schema/migration_qa.sql (baja lógica `activo`) y permisos de escritura.
Conexión por variables de entorno (ver .env.example). No contiene credenciales.

Uso:
    python scripts/crud_app.py
"""
from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk

import psycopg2

import crud_cyclothing as crud
from db_cyclothing import connect, transaction

# Sin pantalla no se puede abrir esta UI; los scripts headless usan QA/gráficos/CLI.


def _err(fn):
    try:
        fn()
    except (crud.ValidationError, crud.ForeignKeyError) as e:
        messagebox.showwarning("Dato inválido", str(e))
    except Exception as e:  # psycopg2.IntegrityError, OperationalError...
        messagebox.showerror("Error de base de datos", crud.explain_pg_error(e))


class CrudApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cyclothing - CRUD")
        self.geometry("1000x650")
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=10)
        self._tab_cliente()
        self._tab_ropa()
        self._tab_subasta()
        self._tab_pedido()
        self._tab_reserva()
        self.recargar_todo()

    # ---------- helpers ----------
    def recargar_todo(self):
        self._cargar_clientes(); self._cargar_ropa(); self._cargar_subastas()
        self._cargar_pedidos(); self._cargar_reservas(); self._cargar_catalogos()

    def _cargar_catalogos(self):
        try:
            con = connect(readonly=True, autocommit=True)
            try:
                marcas = crud.list_marca(con); tipos = crud.list_tipo_ropa(con)
                mp = crud.list_metodo_pago(con); me = crud.list_modo_entrega(con)
            finally:
                con.close()
            self.cmb_ropa_marca["values"] = [f"{i} — {n}" for i, n in marcas]
            self.cmb_ropa_tipo["values"] = [f"{i} — {n}" for i, n in tipos]
            self.cmb_ped_metodo["values"] = [f"{i} — {n}" for i, n in mp]
            self.cmb_ped_modo["values"] = [f"{i} — {n}" for i, n in me]
        except Exception:
            pass

    @staticmethod
    def _id_sel(combo):
        v = combo.get()
        return int(v.split(" — ")[0]) if v else None

    @staticmethod
    def _sel_id(tree):
        sel = tree.selection()
        return int(tree.item(sel[0], "values")[0]) if sel else None

    # ---------- cliente ----------
    def _tab_cliente(self):
        tab = ttk.Frame(self.notebook); self.notebook.add(tab, text="Cliente")
        form = ttk.Frame(tab); form.pack(fill="x", padx=8, pady=8)
        self.e_rut = ttk.Entry(form, width=14); self.e_nom = ttk.Entry(form, width=22); self.e_ape = ttk.Entry(form, width=22)
        ttk.Label(form, text="RUT").grid(row=0, column=0); self.e_rut.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Nombre").grid(row=0, column=2); self.e_nom.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Apellido").grid(row=0, column=4); self.e_ape.grid(row=0, column=5, padx=4)
        btns = ttk.Frame(tab); btns.pack(fill="x", padx=8)
        ttk.Button(btns, text="Alta", command=self._cli_add).pack(side="left", padx=4)
        ttk.Button(btns, text="Editar", command=self._cli_edit).pack(side="left", padx=4)
        ttk.Button(btns, text="Baja lógica", command=self._cli_baja).pack(side="left", padx=4)
        self.tree_cli = self._tree(tab, [("rut", "RUT", 100), ("nombre", "Nombre", 160), ("apellido", "Apellido", 160), ("activo", "Activo", 70)])
        self.tree_cli.bind("<<TreeviewSelect>>", lambda e: self._fill_cli())

    def _fill_cli(self):
        v = self.tree_cli.item(self.tree_cli.selection()[0], "values") if self.tree_cli.selection() else None
        if v:
            self.e_rut.delete(0, tk.END); self.e_rut.insert(0, v[0])
            self.e_nom.delete(0, tk.END); self.e_nom.insert(0, v[1])
            self.e_ape.delete(0, tk.END); self.e_ape.insert(0, v[2])

    def _cargar_clientes(self):
        cols = self._cols("cliente", ["activo"])
        sql = f"SELECT rut_cliente, nombre, apellido{cols} FROM cliente ORDER BY apellido, nombre"
        self._fill(self.tree_cli, sql)

    def _cli_add(self):
        if not messagebox.askyesno("Alta cliente", "¿Crear cliente?"):
            return
        def go():
            with transaction() as con:
                crud.create_cliente(self.e_rut.get(), self.e_nom.get(), self.e_ape.get(), con=con)
            self._cargar_clientes()
        _err(go)

    def _cli_edit(self):
        if not messagebox.askyesno("Editar cliente", "¿Guardar cambios?"):
            return
        def go():
            with transaction() as con:
                crud.update_cliente(self.e_rut.get(), nombre=self.e_nom.get(), apellido=self.e_ape.get(), con=con)
            self._cargar_clientes()
        _err(go)

    def _cli_baja(self):
        rut = self.e_rut.get().strip()
        if not rut or not messagebox.askyesno("Baja lógica", f"¿Dar de baja cliente {rut}? (no se borra)"):
            return
        def go():
            with transaction() as con:
                crud.soft_delete_cliente(rut, con=con)
            self._cargar_clientes()
        _err(go)

    # ---------- ropa ----------
    def _tab_ropa(self):
        tab = ttk.Frame(self.notebook); self.notebook.add(tab, text="Ropa")
        form = ttk.Frame(tab); form.pack(fill="x", padx=8, pady=8)
        self.e_ropa_cod = ttk.Entry(form, width=10); self.e_ropa_precio = ttk.Entry(form, width=12); self.e_ropa_estado = ttk.Entry(form, width=14)
        self.cmb_ropa_marca = ttk.Combobox(form, width=20); self.cmb_ropa_tipo = ttk.Combobox(form, width=18)
        ttk.Label(form, text="Código").grid(row=0, column=0); self.e_ropa_cod.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Marca").grid(row=0, column=2); self.cmb_ropa_marca.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Tipo").grid(row=0, column=4); self.cmb_ropa_tipo.grid(row=0, column=5, padx=4)
        ttk.Label(form, text="Precio").grid(row=1, column=0); self.e_ropa_precio.grid(row=1, column=1, padx=4)
        ttk.Label(form, text="Estado").grid(row=1, column=2); self.e_ropa_estado.grid(row=1, column=3, padx=4)
        btns = ttk.Frame(tab); btns.pack(fill="x", padx=8)
        ttk.Button(btns, text="Alta", command=self._ropa_add).pack(side="left", padx=4)
        ttk.Button(btns, text="Editar", command=self._ropa_edit).pack(side="left", padx=4)
        ttk.Button(btns, text="Baja lógica", command=self._ropa_baja).pack(side="left", padx=4)
        self.tree_ropa = self._tree(tab, [("codigo", "Código", 80), ("marca", "Marca", 140), ("tipo", "Tipo", 130), ("precio", "Precio", 100), ("estado", "Estado", 90), ("activo", "Activo", 70)])

    def _cargar_ropa(self):
        cols = self._cols("ropa", ["activo"])
        sql = f"""
            SELECT r.codigo_prenda, m.nombre_marca, t.nombre_tipo, r.precio, r.estado{cols.replace('activo','r.activo') if cols else ''}
            FROM ropa r JOIN marca m ON m.id_marca=r.id_marca JOIN tipo_ropa t ON t.id_tipo_ropa=r.id_tipo_ropa
            ORDER BY r.codigo_prenda
        """
        # fallback sin columna activo si no existe
        try:
            self._fill(self.tree_ropa, sql)
        except Exception:
            self._fill(self.tree_ropa, sql.replace(", r.activo", ""))

    def _ropa_add(self):
        if not messagebox.askyesno("Alta ropa", "¿Crear prenda?"):
            return
        def go():
            with transaction() as con:
                crud.create_ropa(self._id_sel(self.cmb_ropa_marca), self._id_sel(self.cmb_ropa_tipo),
                                 self.e_ropa_precio.get(), self.e_ropa_estado.get() or "Disponible", con=con)
            self._cargar_ropa()
        _err(go)

    def _ropa_edit(self):
        cod = self._int_or(self.e_ropa_cod.get())
        if cod is None or not messagebox.askyesno("Editar ropa", "¿Guardar cambios?"):
            return
        def go():
            with transaction() as con:
                crud.update_ropa(cod, id_marca=self._id_sel(self.cmb_ropa_marca), id_tipo_ropa=self._id_sel(self.cmb_ropa_tipo),
                                 precio=self.e_ropa_precio.get() or None, estado=self.e_ropa_estado.get() or None, con=con)
            self._cargar_ropa()
        _err(go)

    def _ropa_baja(self):
        cod = self._int_or(self.e_ropa_cod.get())
        if cod is None or not messagebox.askyesno("Baja lógica", f"¿Dar de baja prenda {cod}?"):
            return
        def go():
            with transaction() as con:
                crud.soft_delete_ropa(cod, con=con)
            self._cargar_ropa()
        _err(go)

    # ---------- subasta ----------
    def _tab_subasta(self):
        tab = ttk.Frame(self.notebook); self.notebook.add(tab, text="Subasta")
        form = ttk.Frame(tab); form.pack(fill="x", padx=8, pady=8)
        self.e_sub_cod = ttk.Entry(form, width=10); self.e_sub_base = ttk.Entry(form, width=12)
        self.e_sub_ini = ttk.Entry(form, width=18); self.e_sub_fin = ttk.Entry(form, width=18); self.e_sub_estado = ttk.Entry(form, width=14)
        ttk.Label(form, text="Código prenda").grid(row=0, column=0); self.e_sub_cod.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Precio base").grid(row=0, column=2); self.e_sub_base.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Inicio").grid(row=1, column=0); self.e_sub_ini.grid(row=1, column=1, padx=4)
        ttk.Label(form, text="Fin").grid(row=1, column=2); self.e_sub_fin.grid(row=1, column=3, padx=4)
        ttk.Label(form, text="Estado").grid(row=1, column=4); self.e_sub_estado.grid(row=1, column=5, padx=4)
        self._sub_id = None
        btns = ttk.Frame(tab); btns.pack(fill="x", padx=8)
        ttk.Button(btns, text="Alta", command=self._sub_add).pack(side="left", padx=4)
        ttk.Button(btns, text="Editar", command=self._sub_edit).pack(side="left", padx=4)
        ttk.Button(btns, text="Baja lógica", command=self._sub_baja).pack(side="left", padx=4)
        self.tree_sub = self._tree(tab, [("id", "ID", 60), ("codigo", "Código", 80), ("base", "Precio base", 100), ("ini", "Inicio", 130), ("fin", "Fin", 130), ("estado", "Estado", 100), ("activo", "Activo", 70)])
        self.tree_sub.bind("<<TreeviewSelect>>", lambda e: self._fill_sub())

    def _fill_sub(self):
        sel = self.tree_sub.selection()
        if not sel:
            return
        v = self.tree_sub.item(sel[0], "values")
        self._sub_id = int(v[0])
        self.e_sub_cod.delete(0, tk.END); self.e_sub_cod.insert(0, v[1])
        self.e_sub_base.delete(0, tk.END); self.e_sub_base.insert(0, v[2])
        self.e_sub_estado.delete(0, tk.END); self.e_sub_estado.insert(0, v[5])

    def _cargar_subastas(self):
        cols = self._cols("subasta", ["activo"])
        sql = f"SELECT id_subasta, codigo_prenda, precio_base, fecha_inicio, fecha_fin, estado{cols} FROM subasta ORDER BY id_subasta"
        self._fill(self.tree_sub, sql)

    def _sub_add(self):
        if not messagebox.askyesno("Alta subasta", "¿Crear subasta?"):
            return
        def go():
            with transaction() as con:
                crud.create_subasta(self._int_or(self.e_sub_cod.get()), self.e_sub_base.get(), self.e_sub_ini.get(),
                                    self.e_sub_fin.get(), self.e_sub_estado.get() or "Activa", con=con)
            self._cargar_subastas()
        _err(go)

    def _sub_edit(self):
        if self._sub_id is None or not messagebox.askyesno("Editar subasta", "¿Guardar cambios?"):
            return
        def go():
            with transaction() as con:
                crud.update_subasta(self._sub_id, codigo_prenda=self._int_or(self.e_sub_cod.get()),
                                    precio_base=self.e_sub_base.get() or None, estado=self.e_sub_estado.get() or None, con=con)
            self._cargar_subastas()
        _err(go)

    def _sub_baja(self):
        if self._sub_id is None or not messagebox.askyesno("Baja lógica", "¿Dar de baja subasta?"):
            return
        def go():
            with transaction() as con:
                crud.soft_delete_subasta(self._sub_id, con=con)
            self._cargar_subastas()
        _err(go)

    # ---------- pedido ----------
    def _tab_pedido(self):
        tab = ttk.Frame(self.notebook); self.notebook.add(tab, text="Pedido")
        form = ttk.Frame(tab); form.pack(fill="x", padx=8, pady=8)
        self.e_ped_rut = ttk.Entry(form, width=12); self.cmb_ped_metodo = ttk.Combobox(form, width=18)
        self.cmb_ped_modo = ttk.Combobox(form, width=16); self.e_ped_estado = ttk.Entry(form, width=14)
        self.e_ped_desc = ttk.Entry(form, width=10); self.e_ped_cod = ttk.Entry(form, width=10); self.e_ped_precio = ttk.Entry(form, width=12)
        ttk.Label(form, text="RUT").grid(row=0, column=0); self.e_ped_rut.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Método pago").grid(row=0, column=2); self.cmb_ped_metodo.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Modo entrega").grid(row=0, column=4); self.cmb_ped_modo.grid(row=0, column=5, padx=4)
        ttk.Label(form, text="Estado").grid(row=1, column=0); self.e_ped_estado.grid(row=1, column=1, padx=4)
        ttk.Label(form, text="Descuento").grid(row=1, column=2); self.e_ped_desc.grid(row=1, column=3, padx=4)
        ttk.Label(form, text="1ª prenda código").grid(row=1, column=4); self.e_ped_cod.grid(row=1, column=5, padx=4)
        ttk.Label(form, text="1ª prenda precio").grid(row=1, column=6); self.e_ped_precio.grid(row=1, column=7, padx=4)
        self._ped_id = None
        btns = ttk.Frame(tab); btns.pack(fill="x", padx=8)
        ttk.Button(btns, text="Alta (1 línea)", command=self._ped_add).pack(side="left", padx=4)
        ttk.Button(btns, text="Baja lógica", command=self._ped_baja).pack(side="left", padx=4)
        ttk.Label(btns, text="Pedido multi-línea: usar CLI/servicio", foreground="#666").pack(side="left", padx=10)
        self.tree_ped = self._tree(tab, [("id", "ID", 60), ("fecha", "Fecha", 130), ("rut", "RUT", 100), ("estado", "Estado", 100), ("desc", "Descuento", 90), ("activo", "Activo", 70)])

    def _cargar_pedidos(self):
        cols = self._cols("pedido", ["activo"])
        sql = f"SELECT id_pedido, fecha_pedido, rut_cliente, estado_pedido, descuento_monto{cols} FROM pedido ORDER BY id_pedido"
        self._fill(self.tree_ped, sql)

    def _ped_add(self):
        if not messagebox.askyesno("Alta pedido", "¿Crear pedido con 1 línea?"):
            return
        def go():
            lineas = [{"codigo_prenda": self._int_or(self.e_ped_cod.get()), "precio_venta": self.e_ped_precio.get()}]
            with transaction() as con:
                crud.create_pedido(self.e_ped_rut.get(), self._id_sel(self.cmb_ped_metodo), self._id_sel(self.cmb_ped_modo),
                                   self.e_ped_estado.get() or "Completado", lineas, descuento_monto=self.e_ped_desc.get() or 0, con=con)
            self._cargar_pedidos()
        _err(go)

    def _ped_baja(self):
        idp = self._sel_id(self.tree_ped)
        if idp is None or not messagebox.askyesno("Baja lógica", f"¿Dar de baja pedido {idp}?"):
            return
        def go():
            with transaction() as con:
                crud.soft_delete_pedido(idp, con=con)
            self._cargar_pedidos()
        _err(go)

    # ---------- reserva ----------
    def _tab_reserva(self):
        tab = ttk.Frame(self.notebook); self.notebook.add(tab, text="Reserva")
        form = ttk.Frame(tab); form.pack(fill="x", padx=8, pady=8)
        self.e_res_rut = ttk.Entry(form, width=12); self.e_res_cod = ttk.Entry(form, width=10); self.e_res_monto = ttk.Entry(form, width=12)
        self.var_res_conf = tk.BooleanVar()
        ttk.Label(form, text="RUT").grid(row=0, column=0); self.e_res_rut.grid(row=0, column=1, padx=4)
        ttk.Label(form, text="Código prenda").grid(row=0, column=2); self.e_res_cod.grid(row=0, column=3, padx=4)
        ttk.Label(form, text="Monto").grid(row=0, column=4); self.e_res_monto.grid(row=0, column=5, padx=4)
        ttk.Checkbutton(form, text="Confirmada", variable=self.var_res_conf).grid(row=0, column=6, padx=4)
        btns = ttk.Frame(tab); btns.pack(fill="x", padx=8)
        ttk.Button(btns, text="Alta", command=self._res_add).pack(side="left", padx=4)
        ttk.Button(btns, text="Confirmar", command=self._res_confirmar).pack(side="left", padx=4)
        ttk.Button(btns, text="Baja lógica", command=self._res_baja).pack(side="left", padx=4)
        self.tree_res = self._tree(tab, [("id", "ID", 60), ("rut", "RUT", 100), ("codigo", "Código", 80), ("monto", "Monto", 100), ("conf", "Confirmada", 90), ("activo", "Activo", 70)])

    def _cargar_reservas(self):
        cols = self._cols("reserva", ["activo"])
        sql = f"SELECT id_reserva, rut_cliente, codigo_prenda, monto, confirmacion{cols} FROM reserva ORDER BY id_reserva"
        self._fill(self.tree_res, sql)

    def _res_add(self):
        if not messagebox.askyesno("Alta reserva", "¿Crear reserva?"):
            return
        def go():
            with transaction() as con:
                crud.create_reserva(self.e_res_rut.get(), self._int_or(self.e_res_cod.get()), self.e_res_monto.get(),
                                    confirmacion=self.var_res_conf.get(), con=con)
            self._cargar_reservas()
        _err(go)

    def _res_confirmar(self):
        idr = self._sel_id(self.tree_res)
        if idr is None or not messagebox.askyesno("Confirmar", f"¿Confirmar reserva {idr}?"):
            return
        def go():
            with transaction() as con:
                crud.confirmar_reserva(idr, con=con)
            self._cargar_reservas()
        _err(go)

    def _res_baja(self):
        idr = self._sel_id(self.tree_res)
        if idr is None or not messagebox.askyesno("Baja lógica", f"¿Dar de baja reserva {idr}?"):
            return
        def go():
            with transaction() as con:
                crud.soft_delete_reserva(idr, con=con)
            self._cargar_reservas()
        _err(go)

    # ---------- genéricos ----------
    def _tree(self, parent, cols):
        frame = ttk.Frame(parent); frame.pack(fill="both", expand=True, padx=8, pady=8)
        tree = ttk.Treeview(frame, columns=[c[0] for c in cols], show="headings", height=12)
        for cid, title, width in cols:
            tree.heading(cid, text=title); tree.column(cid, width=width, anchor="w")
        scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=scroll.set)
        tree.pack(side="left", fill="both", expand=True); scroll.pack(side="right", fill="y")
        return tree

    def _fill(self, tree, sql, params=()):
        try:
            con = connect(readonly=True, autocommit=True)
            try:
                with con.cursor() as cur:
                    cur.execute(sql, params); rows = cur.fetchall()
            finally:
                con.close()
        except Exception as e:
            messagebox.showerror("Error", str(e)); return
        tree.delete(*tree.get_children())
        for r in rows:
            tree.insert("", tk.END, values=tuple("" if v is None else str(v) for v in r))

    def _cols(self, table, extra_cols):
        """Devuelve ', col' si la tabla tiene la columna; '' si no. Tolerante a BD sin migración."""
        try:
            con = connect(readonly=True, autocommit=True)
            try:
                with con.cursor() as cur:
                    cur.execute(
                        "SELECT 1 FROM information_schema.columns WHERE table_name=%s AND column_name=%s",
                        (table, extra_cols[0]),
                    )
                    has = cur.fetchone() is not None
            finally:
                con.close()
            return (", " + ", ".join(extra_cols)) if has else ""
        except Exception:
            return ""

    @staticmethod
    def _int_or(v, default=None):
        try:
            return int(str(v).strip())
        except (ValueError, TypeError):
            return default


if __name__ == "__main__":
    CrudApp().mainloop()
