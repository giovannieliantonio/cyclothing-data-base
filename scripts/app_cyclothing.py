"""
Cyclothing - Panel de ventas
Muestra: ventas del mes, prenda más vendida y clientes.

Requisitos:  pip install psycopg2-binary matplotlib
Ejecutar:    python app_cyclothing.py
"""
import os
import tkinter as tk
from datetime import date
from tkinter import messagebox, ttk

import psycopg2
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from db_cyclothing import db_config
import export_cyclothing as export
import prefs_cyclothing as prefs

# Conexión por variables de entorno; sin credenciales hardcodeadas. Ver .env.example.
DB_CONFIG = db_config()

MESES = [
    "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
    "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre",
]


# === FUNCIONES AUXILIARES ===
def consultar(sql, params=()):
    """Ejecuta un SELECT y devuelve todas las filas."""
    con = psycopg2.connect(**DB_CONFIG)
    try:
        with con.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchall()
    finally:
        con.close()


def clp(valor):
    """Formatea un número como pesos chilenos: $12.345"""
    return "$" + f"{float(valor or 0):,.0f}".replace(",", ".")


def rango_mes(anio, mes):
    """Devuelve (primer día del mes, primer día del mes siguiente)."""
    inicio = date(anio, mes, 1)
    fin = date(anio + 1, 1, 1) if mes == 12 else date(anio, mes + 1, 1)
    return inicio, fin


def crear_tabla(parent, columnas):
    """Crea un Treeview con scrollbar. columnas = [(id, titulo, ancho, anchor)]"""
    frame = ttk.Frame(parent)
    tree = ttk.Treeview(
        frame, columns=[c[0] for c in columnas], show="headings", height=8
    )
    for col_id, titulo, ancho, anchor in columnas:
        tree.heading(col_id, text=titulo)
        tree.column(col_id, width=ancho, anchor=anchor)
    scroll = ttk.Scrollbar(frame, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=scroll.set)
    tree.pack(side="left", fill="both", expand=True)
    scroll.pack(side="right", fill="y")
    return frame, tree


def llenar_tabla(tree, filas, tags=None):
    """Llena el Treeview. tags (opcional) = lista paralela a filas con el tag de cada fila."""
    tree.delete(*tree.get_children())
    for i, fila in enumerate(filas):
        tag = (tags[i],) if tags and tags[i] else ()
        tree.insert("", tk.END, values=fila, tags=tag)


# === APLICACIÓN ===
class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Cyclothing - Panel de ventas")
        self._prefs = prefs.load_prefs()
        self.geometry(self._prefs.get("window") or "1050x720")
        self.output_dir = os.environ.get("CYCLOTHING_OUTPUT_DIR", "outputs")
        self._style = ttk.Style(self)

        self._crear_menubar()
        self._crear_barra_periodo()

        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self._crear_tab_ventas()
        self._crear_tab_prendas()
        self._crear_tab_clientes()
        self._crear_tab_detalle()
        self._crear_tab_subastas()
        self._crear_tab_multitelefono()
        self._crear_tab_reservas()
        self._crear_tab_qa()

        self._cargar_estados()
        self._cargar_catalogos_filtros()
        self._apply_theme(self._prefs.get("theme", "claro"))
        self.actualizar_todo()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------- Menú, tema, persistencia, exportación ----------
    def _crear_menubar(self):
        menubar = tk.Menu(self)
        m_archivo = tk.Menu(menubar, tearoff=0)
        m_archivo.add_command(label="Exportar gráficos PNG", command=self.exportar_png)
        m_archivo.add_separator()
        m_archivo.add_command(label="Salir", command=self._on_close)
        menubar.add_cascade(label="Archivo", menu=m_archivo)

        m_ver = tk.Menu(menubar, tearoff=0)
        self._var_tema = tk.StringVar(value=self._prefs.get("theme", "claro"))
        m_ver.add_radiobutton(label="Tema claro", variable=self._var_tema, value="claro",
                              command=lambda: self._apply_theme("claro"))
        m_ver.add_radiobutton(label="Tema oscuro", variable=self._var_tema, value="oscuro",
                              command=lambda: self._apply_theme("oscuro"))
        menubar.add_cascade(label="Ver", menu=m_ver)
        # idioma: solo español por ahora (preferencia persistida)
        self.config(menu=menubar)

    def _apply_theme(self, theme: str):
        self._var_tema.set(theme)
        try:
            self._style.theme_use("clam")
        except tk.TclError:
            pass
        if theme == "oscuro":
            bg, fg, field = "#2b2b2b", "#f0f0f0", "#3c3f41"
        else:
            bg, fg, field = "#f0f0f0", "#000000", "#ffffff"
        self.configure(bg=bg)
        self._style.configure(".", background=bg, foreground=fg, fieldbackground=field)
        self._style.configure("TLabel", background=bg, foreground=fg)
        self._style.configure("TFrame", background=bg)
        self._style.configure("TLabelframe", background=bg, foreground=fg)
        self._style.configure("TLabelframe.Label", background=bg, foreground=fg)
        self._style.configure("TNotebook", background=bg)
        self._style.configure("TNotebook.Tab", background=bg, foreground=fg)
        self._style.configure("Treeview", background=field, foreground=fg, fieldbackground=field)
        self._prefs["theme"] = theme
        # persistir inmediatamente
        try:
            prefs.save_prefs(self._prefs)
        except OSError:
            pass

    def exportar_png(self):
        """Exporta todos los gráficos embebidos a PNG (matplotlib savefig), sin abrir ventanas."""
        figs = [
            ("ventas_por_dia", self.fig_ventas),
            ("top_tipos_por_monto", self.fig_pie),
            ("precio_base_vs_venta", self.fig_det),
            ("subasta_base_vs_final", self.fig_sub),
        ]
        rutas = []
        try:
            for name, fig in figs:
                rutas.append(str(export.export_figure(fig, self.output_dir, name)))
            messagebox.showinfo("Exportación PNG", "Gráficos guardados en:\n" + "\n".join(rutas))
        except Exception as e:
            messagebox.showerror("Error al exportar PNG", str(e))

    def _on_close(self):
        try:
            self._prefs["window"] = self.winfo_geometry()
            self._prefs["theme"] = self._var_tema.get()
            f = dict(self._prefs.get("filters", {}))
            f.update(self._leer_filtros())
            self._prefs["filters"] = f
            prefs.save_prefs(self._prefs)
        except Exception:
            pass
        self.destroy()

    def _leer_filtros(self):
        return {
            "mes": self.cmb_mes.get() if hasattr(self, "cmb_mes") else None,
            "anio": self.spn_anio.get() if hasattr(self, "spn_anio") else None,
            "estado": self.cmb_estado.get() if hasattr(self, "cmb_estado") else "Todos",
            "fecha_desde": self.ent_desde.get() if hasattr(self, "ent_desde") else "",
            "fecha_hasta": self.ent_hasta.get() if hasattr(self, "ent_hasta") else "",
            "marca": self.cmb_marca.get() if hasattr(self, "cmb_marca") else "Todas",
            "tipo": self.cmb_tipo.get() if hasattr(self, "cmb_tipo") else "Todos",
            "rut": self.ent_rut.get() if hasattr(self, "ent_rut") else "",
        }

    # ---------- Barra superior: mes / año / estado ----------
    def _crear_barra_periodo(self):
        barra = ttk.LabelFrame(self, text=" Período ")
        barra.pack(fill="x", padx=10, pady=10)

        hoy = date.today()
        ttk.Label(barra, text="Mes:").pack(side="left", padx=(10, 2), pady=8)
        self.cmb_mes = ttk.Combobox(barra, values=MESES, state="readonly", width=12)
        self.cmb_mes.current(hoy.month - 1)
        self.cmb_mes.pack(side="left")
        self.cmb_mes.bind("<<ComboboxSelected>>", lambda e: self.actualizar_todo())

        ttk.Label(barra, text="Año:").pack(side="left", padx=(15, 2))
        self.spn_anio = ttk.Spinbox(
            barra, from_=2000, to=2100, width=6, command=lambda: self.actualizar_todo()
        )
        self.spn_anio.set(hoy.year)
        self.spn_anio.pack(side="left")
        self.spn_anio.bind("<Return>", lambda e: self.actualizar_todo())

        ttk.Label(barra, text="Estado del pedido:").pack(side="left", padx=(15, 2))
        self.cmb_estado = ttk.Combobox(barra, values=["Todos"], state="readonly", width=16)
        self.cmb_estado.current(0)
        self.cmb_estado.pack(side="left")
        self.cmb_estado.bind("<<ComboboxSelected>>", lambda e: self.actualizar_todo())

        ttk.Button(barra, text="Actualizar", command=self.actualizar_todo).pack(
            side="left", padx=15
        )

        # --- Filtros más ricos (fila 2) ---
        filtros = self._prefs.get("filters", {})
        barra2 = ttk.Frame(barra)
        barra2.pack(side="left", fill="x", padx=10, pady=(0, 8))

        ttk.Label(barra2, text="Desde (YYYY-MM-DD):").pack(side="left", padx=(0, 2))
        self.ent_desde = ttk.Entry(barra2, width=12)
        self.ent_desde.insert(0, filtros.get("fecha_desde") or "")
        self.ent_desde.pack(side="left")
        self.ent_desde.bind("<Return>", lambda e: self.actualizar_todo())

        ttk.Label(barra2, text="Hasta:").pack(side="left", padx=(8, 2))
        self.ent_hasta = ttk.Entry(barra2, width=12)
        self.ent_hasta.insert(0, filtros.get("fecha_hasta") or "")
        self.ent_hasta.pack(side="left")
        self.ent_hasta.bind("<Return>", lambda e: self.actualizar_todo())

        ttk.Label(barra2, text="Marca:").pack(side="left", padx=(8, 2))
        self.cmb_marca = ttk.Combobox(barra2, values=["Todas"], state="readonly", width=14)
        self.cmb_marca.current(0)
        self.cmb_marca.pack(side="left")
        self.cmb_marca.bind("<<ComboboxSelected>>", lambda e: self.actualizar_todo())

        ttk.Label(barra2, text="Tipo:").pack(side="left", padx=(8, 2))
        self.cmb_tipo = ttk.Combobox(barra2, values=["Todos"], state="readonly", width=14)
        self.cmb_tipo.current(0)
        self.cmb_tipo.pack(side="left")
        self.cmb_tipo.bind("<<ComboboxSelected>>", lambda e: self.actualizar_todo())

        ttk.Label(barra2, text="RUT:").pack(side="left", padx=(8, 2))
        self.ent_rut = ttk.Entry(barra2, width=12)
        self.ent_rut.insert(0, filtros.get("rut") or "")
        self.ent_rut.pack(side="left")
        self.ent_rut.bind("<Return>", lambda e: self.actualizar_todo())

    def _cargar_estados(self):
        """Llena el combo de estados con los valores que existan en la BD."""
        try:
            filas = consultar(
                "SELECT DISTINCT estado_pedido FROM pedido "
                "WHERE estado_pedido IS NOT NULL ORDER BY 1"
            )
            self.cmb_estado["values"] = ["Todos"] + [f[0] for f in filas]
        except Exception as e:
            messagebox.showerror("Error de conexión", f"No se pudo conectar a la base de datos:\n{e}")

    def _periodo(self):
        mes = MESES.index(self.cmb_mes.get()) + 1
        try:
            anio = int(self.spn_anio.get())
        except ValueError:
            anio = date.today().year
        return anio, mes

    def _cargar_catalogos_filtros(self):
        """Llena combos de marca / tipo desde la BD."""
        try:
            marcas = consultar("SELECT nombre_marca FROM marca ORDER BY nombre_marca")
            self.cmb_marca["values"] = ["Todas"] + [m[0] for m in marcas]
            self.cmb_marca.current(0)
        except Exception:
            pass
        try:
            tipos = consultar("SELECT nombre_tipo FROM tipo_ropa ORDER BY nombre_tipo")
            self.cmb_tipo["values"] = ["Todos"] + [t[0] for t in tipos]
            self.cmb_tipo.current(0)
        except Exception:
            pass

    def _filtros_extra_pedidos(self):
        """Filtros ricos adicionales sobre pedido p (RUT + marca/tipo vía EXISTS). Devuelve (conds, params)."""
        cond, params = [], []
        rut = self.ent_rut.get().strip() if hasattr(self, "ent_rut") else ""
        if rut:
            cond.append("p.rut_cliente ILIKE %s")
            params.append(f"%{rut}%")
        marca = self.cmb_marca.get() if hasattr(self, "cmb_marca") else "Todas"
        if marca and marca != "Todas":
            cond.append(
                "EXISTS (SELECT 1 FROM detalle_pedido dp2 JOIN ropa r2 ON r2.codigo_prenda=dp2.codigo_prenda "
                "JOIN marca m2 ON m2.id_marca=r2.id_marca WHERE dp2.id_pedido=p.id_pedido AND m2.nombre_marca=%s)"
            )
            params.append(marca)
        tipo = self.cmb_tipo.get() if hasattr(self, "cmb_tipo") else "Todos"
        if tipo and tipo != "Todos":
            cond.append(
                "EXISTS (SELECT 1 FROM detalle_pedido dp3 JOIN ropa r3 ON r3.codigo_prenda=dp3.codigo_prenda "
                "JOIN tipo_ropa t3 ON t3.id_tipo_ropa=r3.id_tipo_ropa WHERE dp3.id_pedido=p.id_pedido AND t3.nombre_tipo=%s)"
            )
            params.append(tipo)
        return cond, params

    def _rango_fechas(self):
        """Rango desde/hasta (YYYY-MM-DD). Si hay alguno, anula mes/año. Devuelve (conds, params) sobre p.fecha_pedido."""
        desde = self.ent_desde.get().strip() if hasattr(self, "ent_desde") else ""
        hasta = self.ent_hasta.get().strip() if hasattr(self, "ent_hasta") else ""
        cond, params = [], []
        if desde:
            cond.append("p.fecha_pedido >= %s"); params.append(desde)
        if hasta:
            cond.append("p.fecha_pedido < (%s::date + INTERVAL '1 day')"); params.append(hasta)
        return cond, params, bool(desde or hasta)

    def _filtro_pedidos(self, todo_historial=False):
        """Arma el WHERE (período + estado + rango + marca/tipo + RUT) sobre tabla pedido (alias p)."""
        cond, params = [], []
        rango_cond, rango_params, rango_activo = self._rango_fechas()
        if rango_activo:
            cond += rango_cond; params += rango_params
        elif not todo_historial:
            anio, mes = self._periodo()
            ini, fin = rango_mes(anio, mes)
            cond.append("p.fecha_pedido >= %s AND p.fecha_pedido < %s")
            params += [ini, fin]
        estado = self.cmb_estado.get()
        if estado and estado != "Todos":
            cond.append("p.estado_pedido = %s")
            params.append(estado)
        extra_cond, extra_params = self._filtros_extra_pedidos()
        cond += extra_cond; params += extra_params
        where = ("WHERE " + " AND ".join(cond)) if cond else ""
        return where, params

    def _filtro_fecha(self, columna, todo_historial):
        """WHERE para filtrar una columna de fecha por el mes/año de la barra superior."""
        if todo_historial:
            return "", []
        anio, mes = self._periodo()
        ini, fin = rango_mes(anio, mes)
        return f"WHERE {columna} >= %s AND {columna} < %s", [ini, fin]

    def _texto_periodo(self, todo_historial):
        if todo_historial:
            return "todo el historial"
        anio, mes = self._periodo()
        return f"{MESES[mes - 1]} {anio}"

    def actualizar_todo(self):
        """Recarga todas las pestañas; si una falla, las demás se siguen cargando."""
        cargas = [
            ("Ventas del mes", self.cargar_ventas),
            ("Prenda más vendida", self.cargar_prendas),
            ("Clientes", self.cargar_clientes),
            ("Compras por cliente", self.cargar_detalle),
            ("Subastas finalizadas", self.cargar_subastas),
            ("Clientes con +1 teléfono", self.cargar_multitelefono),
            ("Reservas", self.cargar_reservas),
            ("Calidad de datos", self.cargar_qa),
        ]
        errores = []
        for nombre, cargar in cargas:
            try:
                cargar()
            except psycopg2.OperationalError as e:
                # Problema de conexión
                errores.append(f"No se pudo conectar a la base de datos:\n{e}")
                break
            except Exception as e:
                errores.append(f"[{nombre}] {e}")
        if errores:
            messagebox.showerror("Error", "\n\n".join(errores))

    # ---------- Pestaña 1: Ventas del mes ----------
    def _crear_tab_ventas(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Ventas del mes  ")

        resumen = ttk.Frame(tab)
        resumen.pack(fill="x", padx=10, pady=10)
        self.lbl_total = ttk.Label(resumen, text="Total: -", font=("Segoe UI", 14, "bold"))
        self.lbl_total.pack(side="left", padx=(0, 30))
        self.lbl_pedidos = ttk.Label(resumen, text="Pedidos: -", font=("Segoe UI", 11))
        self.lbl_pedidos.pack(side="left", padx=(0, 30))
        self.lbl_promedio = ttk.Label(resumen, text="Ticket promedio: -", font=("Segoe UI", 11))
        self.lbl_promedio.pack(side="left")

        self.fig_ventas = Figure(figsize=(8, 2.6), dpi=100)
        self.ax_ventas = self.fig_ventas.add_subplot(111)
        self.canvas_ventas = FigureCanvasTkAgg(self.fig_ventas, master=tab)
        self.canvas_ventas.get_tk_widget().pack(fill="x", padx=10)

        columnas = [
            ("id", "N° Pedido", 80, "center"),
            ("fecha", "Fecha", 100, "center"),
            ("cliente", "Cliente", 220, "w"),
            ("estado", "Estado", 110, "center"),
            ("subtotal", "Subtotal", 110, "e"),
            ("descuento", "Descuento", 100, "e"),
            ("total", "Total", 110, "e"),
        ]
        frame, self.tree_ventas = crear_tabla(tab, columnas)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

    def cargar_ventas(self):
        where, params = self._filtro_pedidos()
        sql = f"""
            SELECT p.id_pedido,
                   p.fecha_pedido,
                   c.nombre || ' ' || c.apellido AS cliente,
                   p.estado_pedido,
                   COALESCE(SUM(dp.precio_venta), 0) AS subtotal,
                   COALESCE(p.descuento_monto, 0)    AS descuento
            FROM pedido p
            INNER JOIN cliente c ON c.rut_cliente = p.rut_cliente
            LEFT JOIN detalle_pedido dp ON dp.id_pedido = p.id_pedido
            {where}
            GROUP BY p.id_pedido, p.fecha_pedido, c.nombre, c.apellido,
                     p.estado_pedido, p.descuento_monto
            ORDER BY p.fecha_pedido, p.id_pedido
        """
        filas = consultar(sql, params)

        filas_tabla, total_mes, ventas_dia = [], 0, {}
        for id_p, fecha, cliente, estado, subtotal, descuento in filas:
            total = float(subtotal) - float(descuento)
            total_mes += total
            ventas_dia[fecha.day] = ventas_dia.get(fecha.day, 0) + total
            filas_tabla.append(
                (id_p, fecha.strftime("%d-%m-%Y"), cliente, estado,
                 clp(subtotal), clp(descuento), clp(total))
            )
        llenar_tabla(self.tree_ventas, filas_tabla)

        n = len(filas)
        self.lbl_total.config(text=f"Total: {clp(total_mes)}")
        self.lbl_pedidos.config(text=f"Pedidos: {n}")
        self.lbl_promedio.config(text=f"Ticket promedio: {clp(total_mes / n if n else 0)}")

        # Gráfico de ventas por día
        anio, mes = self._periodo()
        ini, fin = rango_mes(anio, mes)
        dias = (fin - ini).days
        self.ax_ventas.clear()
        self.ax_ventas.bar(
            range(1, dias + 1), [ventas_dia.get(d, 0) for d in range(1, dias + 1)],
            color="#4CAF50",
        )
        self.ax_ventas.set_title(f"Ventas por día - {MESES[mes - 1]} {anio}", fontsize=10)
        self.ax_ventas.set_xlabel("Día del mes", fontsize=8)
        self.ax_ventas.set_xlim(0, dias + 1)
        self.ax_ventas.tick_params(labelsize=8)
        self.fig_ventas.tight_layout()
        self.canvas_ventas.draw()

    # ---------- Pestaña 2: Prenda más vendida ----------
    def _crear_tab_prendas(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Prenda más vendida  ")

        arriba = ttk.Frame(tab)
        arriba.pack(fill="x", padx=10, pady=10)
        self.lbl_top = ttk.Label(arriba, text="Más vendida: -", font=("Segoe UI", 14, "bold"))
        self.lbl_top.pack(side="left")
        self.var_historico = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            arriba, text="Ver todo el historial (ignorar mes)",
            variable=self.var_historico, command=self.cargar_prendas,
        ).pack(side="right")

        centro = ttk.Frame(tab)
        centro.pack(fill="both", expand=True, padx=10)

        izq = ttk.Frame(centro)
        izq.pack(side="left", fill="both", expand=True)
        ttk.Label(izq, text="Por tipo de ropa", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        cols_tipo = [
            ("tipo", "Tipo de ropa", 150, "w"),
            ("cant", "Unidades", 70, "center"),
            ("monto", "Monto vendido", 110, "e"),
        ]
        f1, self.tree_tipos = crear_tabla(izq, cols_tipo)
        f1.pack(fill="both", expand=True, pady=(0, 10))

        ttk.Label(izq, text="Por marca", font=("Segoe UI", 10, "bold")).pack(anchor="w")
        cols_marca = [
            ("marca", "Marca", 150, "w"),
            ("cant", "Unidades", 70, "center"),
            ("monto", "Monto vendido", 110, "e"),
        ]
        f2, self.tree_marcas = crear_tabla(izq, cols_marca)
        f2.pack(fill="both", expand=True)

        self.fig_pie = Figure(figsize=(4.5, 4), dpi=100)
        self.ax_pie = self.fig_pie.add_subplot(111)
        self.canvas_pie = FigureCanvasTkAgg(self.fig_pie, master=centro)
        self.canvas_pie.get_tk_widget().pack(side="right", fill="both", expand=True, padx=(10, 0))

    def cargar_prendas(self):
        where, params = self._filtro_pedidos(self.var_historico.get())
        base = f"""
            FROM detalle_pedido dp
            INNER JOIN pedido p     ON p.id_pedido = dp.id_pedido
            INNER JOIN ropa r       ON r.codigo_prenda = dp.codigo_prenda
            INNER JOIN tipo_ropa tr ON tr.id_tipo_ropa = r.id_tipo_ropa
            INNER JOIN marca m      ON m.id_marca = r.id_marca
            {where}
        """
        tipos = consultar(
            f"SELECT tr.nombre_tipo, COUNT(*), SUM(dp.precio_venta) {base} "
            "GROUP BY tr.nombre_tipo ORDER BY 2 DESC, 3 DESC",
            params,
        )
        marcas = consultar(
            f"SELECT m.nombre_marca, COUNT(*), SUM(dp.precio_venta) {base} "
            "GROUP BY m.nombre_marca ORDER BY 2 DESC, 3 DESC",
            params,
        )

        llenar_tabla(self.tree_tipos, [(t, c, clp(m)) for t, c, m in tipos])
        llenar_tabla(self.tree_marcas, [(t, c, clp(m)) for t, c, m in marcas])

        if tipos:
            self.lbl_top.config(text=f"Más vendida: {tipos[0][0]} ({tipos[0][1]} unidades)")
        else:
            self.lbl_top.config(text="Más vendida: sin ventas en este período")

        # Gráfico circular: top 5 por monto 
        self.ax_pie.clear()
        top5 = sorted(tipos, key=lambda x: x[2] or 0, reverse=True)[:5]
        if top5:
            self.ax_pie.pie(
                [float(t[2]) for t in top5], labels=[t[0] for t in top5],
                autopct="%1.1f%%", startangle=140,
                wedgeprops={"edgecolor": "white", "linewidth": 1.5},
                textprops={"fontsize": 8},
            )
            self.ax_pie.set_title("Top 5 tipos de ropa por monto", fontsize=10, fontweight="bold")
        else:
            self.ax_pie.text(0.5, 0.5, "Sin datos", ha="center", va="center")
            self.ax_pie.axis("off")
        self.fig_pie.tight_layout()
        self.canvas_pie.draw()

    # ---------- Pestaña 3: Clientes ----------
    def _crear_tab_clientes(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Clientes  ")

        barra = ttk.Frame(tab)
        barra.pack(fill="x", padx=10, pady=10)
        ttk.Label(barra, text="Buscar (nombre, apellido o RUT):").pack(side="left")
        self.txt_buscar = ttk.Entry(barra, width=30)
        self.txt_buscar.pack(side="left", padx=8)
        self.txt_buscar.bind("<Return>", lambda e: self.cargar_clientes())
        ttk.Button(barra, text="Buscar", command=self.cargar_clientes).pack(side="left")
        self.lbl_n_clientes = ttk.Label(barra, text="")
        self.lbl_n_clientes.pack(side="right")

        columnas = [
            ("rut", "RUT", 110, "center"),
            ("nombre", "Nombre", 140, "w"),
            ("apellido", "Apellido", 140, "w"),
            ("telefonos", "Teléfonos", 180, "w"),
            ("pedidos", "Pedidos", 70, "center"),
            ("gastado", "Total gastado", 120, "e"),
        ]
        frame, self.tree_clientes = crear_tabla(tab, columnas)
        frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def cargar_clientes(self):
        patron = f"%{self.txt_buscar.get().strip()}%"
        sql = """
            SELECT c.rut_cliente, c.nombre, c.apellido,
                   (SELECT string_agg(t.numero::text, ', ')
                      FROM telefono t WHERE t.rut_cliente = c.rut_cliente) AS telefonos,
                   (SELECT COUNT(*)
                      FROM pedido p WHERE p.rut_cliente = c.rut_cliente) AS pedidos,
                   (SELECT COALESCE(SUM(dp.precio_venta), 0)
                      FROM pedido p
                      INNER JOIN detalle_pedido dp ON dp.id_pedido = p.id_pedido
                     WHERE p.rut_cliente = c.rut_cliente) AS gastado
            FROM cliente c
            WHERE c.nombre ILIKE %s OR c.apellido ILIKE %s OR c.rut_cliente::text ILIKE %s
            ORDER BY c.apellido, c.nombre
        """
        filas = consultar(sql, (patron, patron, patron))
        llenar_tabla(
            self.tree_clientes,
            [(r, n, a, tel or "-", ped, clp(g)) for r, n, a, tel, ped, g in filas],
        )
        self.lbl_n_clientes.config(text=f"{len(filas)} clientes")


    # ---------- Pestaña 4: Compras por cliente 
    def _crear_tab_detalle(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Compras por cliente  ")

        resumen = ttk.Frame(tab)
        resumen.pack(fill="x", padx=10, pady=10)
        self.lbl_det_lineas = ttk.Label(resumen, text="Prendas vendidas: -", font=("Segoe UI", 11, "bold"))
        self.lbl_det_lineas.pack(side="left", padx=(0, 30))
        self.lbl_det_rebaja = ttk.Label(resumen, text="Rebaja acumulada: -", font=("Segoe UI", 11))
        self.lbl_det_rebaja.pack(side="left", padx=(0, 30))
        self.lbl_det_inventario = ttk.Label(resumen, text="", font=("Segoe UI", 11, "bold"))
        self.lbl_det_inventario.pack(side="left")
        self.var_det_hist = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            resumen, text="Ver todo el historial (ignorar mes)",
            variable=self.var_det_hist, command=self.cargar_detalle,
        ).pack(side="right")

        self.fig_det = Figure(figsize=(8, 2.6), dpi=100)
        self.ax_det = self.fig_det.add_subplot(111)
        self.canvas_det = FigureCanvasTkAgg(self.fig_det, master=tab)
        self.canvas_det.get_tk_widget().pack(fill="x", padx=10)

        columnas = [
            ("pedido", "Pedido", 60, "center"),
            ("nombre", "Nombre", 100, "w"),
            ("apellido", "Apellido", 100, "w"),
            ("rut", "RUT", 95, "center"),
            ("codigo", "Código", 80, "center"),
            ("prenda", "Prenda", 110, "w"),
            ("base", "Precio base", 95, "e"),
            ("nuevo", "Precio venta", 95, "e"),
            ("dif", "Diferencia", 90, "e"),
            ("estado", "Estado prenda", 100, "center"),
        ]
        frame, self.tree_det = crear_tabla(tab, columnas)
        self.tree_det.tag_configure("alerta", foreground="#C62828")
        frame.pack(fill="both", expand=True, padx=10, pady=10)

    def cargar_detalle(self):
        hist = self.var_det_hist.get()
        where, params = self._filtro_fecha("Pedido.fecha_pedido", hist)
        sql = f"""
            SELECT Pedido.id_pedido,
                   Cliente.nombre,
                   Cliente.apellido,
                   Cliente.rut_cliente,
                   Ropa.codigo_prenda,
                   Tipo_ropa.nombre_tipo AS prenda,
                   Ropa.precio AS precio_base,
                   Detalle_Pedido.precio_venta AS precio_nuevo,
                   Ropa.estado
            FROM Pedido
            JOIN Cliente ON Cliente.rut_cliente = Pedido.rut_cliente
            JOIN Detalle_Pedido ON Detalle_Pedido.id_pedido = Pedido.id_pedido
            JOIN Ropa ON Ropa.codigo_prenda = Detalle_Pedido.codigo_prenda
            JOIN Tipo_ropa ON Tipo_ropa.id_tipo_ropa = Ropa.id_tipo_ropa
            {where}
            ORDER BY Pedido.id_pedido
        """
        filas = consultar(sql, params)

        tabla, tags = [], []
        rebaja_total, inconsistentes = 0.0, 0
        por_tipo = {}  # tipo -> [suma_base, suma_venta, n]
        for id_p, nom, ape, rut, cod, prenda, base, nuevo, estado in filas:
            base_f, nuevo_f = float(base or 0), float(nuevo or 0)
            rebaja_total += base_f - nuevo_f
            # Control de inventario: una prenda vendida debe figurar como "Vendido"
            alerta = (estado or "").strip().lower() != "vendido"
            inconsistentes += alerta
            acum = por_tipo.setdefault(prenda, [0.0, 0.0, 0])
            acum[0] += base_f
            acum[1] += nuevo_f
            acum[2] += 1
            tabla.append((id_p, nom, ape, rut, cod, prenda, clp(base_f), clp(nuevo_f),
                          clp(nuevo_f - base_f), estado))
            tags.append("alerta" if alerta else None)
        llenar_tabla(self.tree_det, tabla, tags)

        self.lbl_det_lineas.config(text=f"Prendas vendidas: {len(filas)}")
        self.lbl_det_rebaja.config(text=f"Rebaja acumulada: {clp(rebaja_total)}")
        if inconsistentes:
            self.lbl_det_inventario.config(
                text=f"⚠ {inconsistentes} prenda(s) vendida(s) sin estado 'Vendido'", foreground="#C62828")
        else:
            self.lbl_det_inventario.config(text="✔ Inventario consistente", foreground="#2E7D32")

        # Gráfico: precio base vs precio de venta promedio por tipo de prenda
        self.ax_det.clear()
        if por_tipo:
            tipos = sorted(por_tipo)
            xs = range(len(tipos))
            ancho = 0.38
            self.ax_det.bar([x - ancho / 2 for x in xs], [por_tipo[t][0] / por_tipo[t][2] for t in tipos],
                            ancho, label="Precio base", color="#90A4AE")
            self.ax_det.bar([x + ancho / 2 for x in xs], [por_tipo[t][1] / por_tipo[t][2] for t in tipos],
                            ancho, label="Precio de venta", color="#4CAF50")
            self.ax_det.set_xticks(list(xs))
            self.ax_det.set_xticklabels(tipos, fontsize=8)
            self.ax_det.legend(fontsize=8)
            self.ax_det.set_title(
                f"Precio base vs precio de venta por tipo de prenda - {self._texto_periodo(hist)}",
                fontsize=10,
            )
            self.ax_det.tick_params(labelsize=8)
        else:
            self.ax_det.text(0.5, 0.5, f"Sin ventas ({self._texto_periodo(hist)})", ha="center", va="center")
            self.ax_det.axis("off")
        self.fig_det.tight_layout()
        self.canvas_det.draw()

    # ---------- Pestaña 5: Subastas finalizadas 
    def _crear_tab_subastas(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Subastas finalizadas  ")

        resumen = ttk.Frame(tab)
        resumen.pack(fill="x", padx=10, pady=10)
        self.lbl_sub_n = ttk.Label(resumen, text="Subastas: -", font=("Segoe UI", 11, "bold"))
        self.lbl_sub_n.pack(side="left", padx=(0, 30))
        self.lbl_sub_inc = ttk.Label(resumen, text="Ganancia sobre base: -", font=("Segoe UI", 11))
        self.lbl_sub_inc.pack(side="left", padx=(0, 30))
        self.lbl_sub_aud = ttk.Label(resumen, text="", font=("Segoe UI", 11, "bold"))
        self.lbl_sub_aud.pack(side="left")
        self.var_sub_hist = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            resumen, text="Ver todo el historial (ignorar mes)",
            variable=self.var_sub_hist, command=self.cargar_subastas,
        ).pack(side="right")

        self.fig_sub = Figure(figsize=(8, 2.8), dpi=100)
        self.ax_sub = self.fig_sub.add_subplot(111)
        self.canvas_sub = FigureCanvasTkAgg(self.fig_sub, master=tab)
        self.canvas_sub.get_tk_widget().pack(fill="x", padx=10)

        columnas = [
            ("puja", "Puja gan.", 65, "center"),
            ("nombre", "Nombre", 90, "w"),
            ("apellido", "Apellido", 90, "w"),
            ("rut", "RUT", 90, "center"),
            ("codigo", "Código", 75, "center"),
            ("prenda", "Prenda", 100, "w"),
            ("base", "Valor base", 90, "e"),
            ("nuevo", "Valor nuevo", 90, "e"),
            ("final", "Valor final", 90, "e"),
            ("aud", "Auditoría", 80, "center"),
        ]
        frame, self.tree_sub = crear_tabla(tab, columnas)
        self.tree_sub.tag_configure("alerta", foreground="#C62828")
        frame.pack(fill="both", expand=True, padx=10, pady=10)

    def cargar_subastas(self):
        hist = self.var_sub_hist.get()
        where, params = self._filtro_fecha("Puja_ganadora.fecha_cierre", hist)
        sql = f"""
            SELECT Cliente.nombre,
                   Cliente.apellido,
                   Cliente.rut_cliente,
                   Ropa.codigo_prenda,
                   Tipo_ropa.nombre_tipo AS prenda_subastada,
                   Puja_ganadora.id_puja_ganadora,
                   Subasta.precio_base AS valor_base,
                   Cambia_precio.precio_nuevo AS valor_nuevo,
                   Puja.monto_ofertado AS valor_final
            FROM Puja_ganadora
            JOIN Puja ON Puja.id_puja = Puja_ganadora.id_puja
            JOIN Cliente ON Cliente.rut_cliente = Puja.rut_cliente
            JOIN Subasta ON Subasta.id_subasta = Puja.id_subasta
            JOIN Ropa ON Ropa.codigo_prenda = Subasta.codigo_prenda
            JOIN Tipo_ropa ON Tipo_ropa.id_tipo_ropa = Ropa.id_tipo_ropa
            JOIN Cambia_precio ON Cambia_precio.id_puja = Puja.id_puja
            {where}
            ORDER BY Puja_ganadora.id_puja_ganadora
        """
        filas = consultar(sql, params)

        tabla, tags = [], []
        total_base = total_final = 0.0
        descuadres = 0
        for nom, ape, rut, cod, prenda, id_pg, base, nuevo, final in filas:
            base_f, nuevo_f, final_f = float(base or 0), float(nuevo or 0), float(final or 0)
            total_base += base_f
            total_final += final_f
            # Auditoría: el precio registrado en Cambia_precio debe coincidir con la puja ganadora
            ok = abs(nuevo_f - final_f) < 0.5
            descuadres += not ok
            tabla.append((id_pg, nom, ape, rut, cod, prenda, clp(base_f), clp(nuevo_f), clp(final_f),
                          "✔ OK" if ok else "✖ No coincide"))
            tags.append(None if ok else "alerta")
        llenar_tabla(self.tree_sub, tabla, tags)

        self.lbl_sub_n.config(text=f"Subastas finalizadas: {len(filas)}")
        if total_base > 0:
            pct = (total_final - total_base) / total_base * 100
            self.lbl_sub_inc.config(
                text=f"Ganancia sobre base: {clp(total_final - total_base)} ({pct:+.1f}%)")
        else:
            self.lbl_sub_inc.config(text="Ganancia sobre base: -")
        if descuadres:
            self.lbl_sub_aud.config(text=f"⚠ {descuadres} registro(s) no coinciden", foreground="#C62828")
        else:
            self.lbl_sub_aud.config(text="✔ Precios auditados OK", foreground="#2E7D32")

        # Gráfico: valor base vs valor final de las últimas 15 subastas
        self.ax_sub.clear()
        ultimas = filas[-15:]
        if ultimas:
            xs = range(len(ultimas))
            ancho = 0.38
            self.ax_sub.bar([x - ancho / 2 for x in xs], [float(f[6] or 0) for f in ultimas],
                            ancho, label="Valor base", color="#90A4AE")
            self.ax_sub.bar([x + ancho / 2 for x in xs], [float(f[8] or 0) for f in ultimas],
                            ancho, label="Valor final", color="#FF9800")
            self.ax_sub.set_xticks(list(xs))
            self.ax_sub.set_xticklabels([f"{f[3]}" for f in ultimas], rotation=45, ha="right", fontsize=8)
            self.ax_sub.set_xlabel("Código de prenda", fontsize=8)
            self.ax_sub.legend(fontsize=8)
            self.ax_sub.set_title(
                f"Valor base vs valor final (últimas {len(ultimas)} subastas) - {self._texto_periodo(hist)}",
                fontsize=10,
            )
            self.ax_sub.tick_params(axis="y", labelsize=8)
        else:
            self.ax_sub.text(
                0.5, 0.5, f"Sin subastas finalizadas ({self._texto_periodo(hist)})",
                ha="center", va="center",
            )
            self.ax_sub.axis("off")
        self.fig_sub.tight_layout()
        self.canvas_sub.draw()

    # ---------- Pestaña 6: Clientes con más de un teléfono 
    def _crear_tab_multitelefono(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Clientes con +1 teléfono  ")

        self.lbl_multi = ttk.Label(tab, text="", font=("Segoe UI", 11, "bold"))
        self.lbl_multi.pack(anchor="w", padx=10, pady=10)

        columnas = [
            ("nombre", "Nombre", 160, "w"),
            ("apellido", "Apellido", 160, "w"),
            ("rut", "RUT", 120, "center"),
            ("cant", "Cantidad de teléfonos", 150, "center"),
        ]
        frame, self.tree_multi = crear_tabla(tab, columnas)
        frame.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def cargar_multitelefono(self):
        sql = """
            SELECT Cliente.nombre,
                   Cliente.apellido,
                   Cliente.rut_cliente,
                   COUNT(Telefono.id_telefono) AS cantidad_telefonos
            FROM Cliente
            JOIN Telefono ON Telefono.rut_cliente = Cliente.rut_cliente
            GROUP BY Cliente.rut_cliente, Cliente.nombre, Cliente.apellido
            HAVING COUNT(Telefono.id_telefono) > 1
            ORDER BY Cliente.apellido
        """
        filas = consultar(sql)
        llenar_tabla(self.tree_multi, filas)
        self.lbl_multi.config(text=f"{len(filas)} cliente(s) con más de un número de teléfono")

    # ---------- Pestaña 7: Reservas (tabla no explotada + CRUD mínimo) ----------
    def _crear_tab_reservas(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Reservas  ")

        barra = ttk.Frame(tab)
        barra.pack(fill="x", padx=10, pady=10)
        ttk.Button(barra, text="Confirmar reserva", command=self._confirmar_reserva).pack(side="left", padx=5)
        ttk.Button(barra, text="Baja lógica", command=self._baja_reserva).pack(side="left", padx=5)
        ttk.Button(barra, text="Actualizar", command=self.cargar_reservas).pack(side="left", padx=5)
        self.lbl_reservas = ttk.Label(barra, text="")
        self.lbl_reservas.pack(side="right")

        columnas = [
            ("id", "ID", 60, "center"),
            ("rut", "RUT", 110, "center"),
            ("cliente", "Cliente", 180, "w"),
            ("codigo", "Código", 80, "center"),
            ("prenda", "Prenda", 120, "w"),
            ("monto", "Monto", 100, "e"),
            ("conf", "Confirmada", 90, "center"),
            ("fecha", "Fecha", 120, "center"),
        ]
        frame, self.tree_reservas = crear_tabla(tab, columnas)
        frame.pack(fill="both", expand=True, padx=10, pady=10)

    def cargar_reservas(self):
        sql = """
            SELECT r.id_reserva, r.rut_cliente,
                   c.nombre || ' ' || c.apellido AS cliente,
                   r.codigo_prenda, COALESCE(tr.nombre_tipo, ''),
                   r.monto, r.confirmacion, r.fecha_reserva
            FROM reserva r
            LEFT JOIN cliente c ON c.rut_cliente = r.rut_cliente
            LEFT JOIN ropa ro ON ro.codigo_prenda = r.codigo_prenda
            LEFT JOIN tipo_ropa tr ON tr.id_tipo_ropa = ro.id_tipo_ropa
            ORDER BY r.id_reserva
        """
        filas = consultar(sql)
        llenar_tabla(
            self.tree_reservas,
            [(i, rut, cli, cod, prenda, clp(m), "Sí" if conf else "No",
              fecha.strftime("%d-%m-%Y %H:%M") if fecha else "-")
             for i, rut, cli, cod, prenda, m, conf, fecha in filas],
        )
        self.lbl_reservas.config(text=f"{len(filas)} reserva(s)")

    def _reserva_seleccionada(self):
        sel = self.tree_reservas.selection()
        if not sel:
            messagebox.showwarning("Reserva", "Selecciona una reserva.")
            return None
        return int(self.tree_reservas.item(sel[0], "values")[0])

    def _confirmar_reserva(self):
        id_reserva = self._reserva_seleccionada()
        if id_reserva is None:
            return
        if not messagebox.askyesno("Confirmar", f"¿Confirmar reserva {id_reserva}?"):
            return
        try:
            import crud_cyclothing as crud
            with _con_escritura() as con:
                crud.confirmar_reserva(id_reserva, con=con)
            self.cargar_reservas()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def _baja_reserva(self):
        id_reserva = self._reserva_seleccionada()
        if id_reserva is None:
            return
        if not messagebox.askyesno("Baja lógica", f"¿Dar de baja la reserva {id_reserva}? (activo=false; no se borra)"):
            return
        try:
            import crud_cyclothing as crud
            with _con_escritura() as con:
                crud.soft_delete_reserva(id_reserva, con=con)
            self.cargar_reservas()
        except Exception as e:
            messagebox.showerror("Error", str(e))

    # ---------- Pestaña 8: Control de calidad de datos (QA) ----------
    def _crear_tab_qa(self):
        tab = ttk.Frame(self.notebook)
        self.notebook.add(tab, text="  Calidad de datos  ")

        barra = ttk.Frame(tab)
        barra.pack(fill="x", padx=10, pady=10)
        ttk.Button(barra, text="Re-auditar", command=self.cargar_qa).pack(side="left", padx=5)
        self.lbl_qa = ttk.Label(barra, text="", font=("Segoe UI", 11, "bold"))
        self.lbl_qa.pack(side="left", padx=10)

        txt_frame = ttk.Frame(tab)
        txt_frame.pack(fill="both", expand=True, padx=10, pady=10)
        self.txt_qa = tk.Text(txt_frame, wrap="none", font=("Consolas", 9))
        yscroll = ttk.Scrollbar(txt_frame, orient="vertical", command=self.txt_qa.yview)
        self.txt_qa.configure(yscrollcommand=yscroll.set)
        self.txt_qa.pack(side="left", fill="both", expand=True)
        yscroll.pack(side="right", fill="y")

    def cargar_qa(self):
        """Ejecuta el módulo QA en solo lectura; muestra hallazgos + SQL sugerido (no aplica)."""
        try:
            import qa_cyclothing as qa
            con = psycopg2.connect(**DB_CONFIG)
            con.set_session(readonly=True, autocommit=True)
            try:
                findings = qa.run_quality_checks(con, include_extra=True)
            finally:
                con.close()
        except Exception as e:
            messagebox.showerror("Error QA", f"No se pudo auditar la base de datos:\n{e}")
            return
        n_issue = sum(1 for f in findings if f.count)
        base_err = sum(1 for f in findings if f.base_rule and f.severity == "error" and f.count)
        self.lbl_qa.config(
            text=f"{len(findings)} reglas · {n_issue} con inconsistencias · {base_err} error(es) en reglas base",
            foreground="#C62828" if base_err else "#2E7D32",
        )
        self.txt_qa.delete("1.0", tk.END)
        self.txt_qa.insert(tk.END, qa.findings_to_markdown(findings))
        self.txt_qa.insert(tk.END, "\n\n" + "=" * 60 + "\nSQL SUGERIDO (NO APLICADO)\n" + "=" * 60 + "\n")
        self.txt_qa.insert(tk.END, qa.findings_to_sql(findings))

    def actualizar_todo_qa(self):
        self.cargar_qa()


def _con_escritura():
    """Contexto de conexión con transacción para CRUD (commit/rollback)."""
    from db_cyclothing import transaction
    return transaction()


if __name__ == "__main__":
    App().mainloop()