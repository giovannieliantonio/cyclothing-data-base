# Cyclothing — Panel de ventas + CRUD + Calidad de datos

App de escritorio **Tkinter + PostgreSQL + matplotlib** para la base de datos `cyclothing`.
Reemplaza el README original (que era material genérico de la asignatura y referenciaba
scripts SQL `01..04` y `universidad_db` inexistentes; el esquema real está en `schema/`).

> **Cambios clave respecto a la versión original:**
> - **No más credenciales hardcodeadas**: conexión por variables de entorno / `.env`.
> - **CRUD** transaccional (alta/edición/**baja lógica**) en `cliente`, `pedido`, `subasta`, `ropa` + `reserva`.
> - Uso de tablas no explotadas: `direccion`, `despacho`, `metodo_pago`, `modo_entrega`, `reserva`.
> - **Filtros más ricos** (rango de fechas, marca, tipo, RUT) + **persistencia** de preferencias.
> - **Idioma español** + **tema claro/oscuro**.
> - **Exportación PNG** de gráficos (`fig.savefig`) + scripts **headless** (backend `Agg`).
> - **Módulo de calidad de datos (QA)**: audita inconsistencias + sugiere SQL; **no aplica cambios**.
> - **Empaquetado ejecutable** PyInstaller one-file Windows (`cyclothing.spec`).

## Requisitos

- **Python 3.14+** (Tkinter incluido), **PostgreSQL 14+**
- `pip install -r requirements.txt`
- Una BD `cyclothing`. **Esquema**: aplicar `schema/cyclothing_schema.sql`.
- **Baja lógica / CRUD**: aplicar `schema/migration_qa.sql` (`activo boolean NOT NULL DEFAULT true`).
  Haz **backup** antes. Las apps toleran columnas `activo` ausentes para **lectura**, pero CRUD/QA extras las necesitan.
- **Permisos**: lectura para panel/QA; **escritura** (INSERT/UPDATE) para CRUD. El QA es solo lectura.

## Configuración (variables de entorno; sin secretos en código)

Copia `.env.example` → `.env` (`.env` está en `.gitignore`; **no** lo versiones):

```
CYCLOTHING_DB_HOST=localhost
CYCLOTHING_DB_PORT=5432
CYCLOTHING_DB_NAME=cyclothing
CYCLOTHING_DB_USER=cyclothing_dev
CYCLOTHING_DB_PASSWORD=
# o usar PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD
```

**Seguridad:** no hardcodees contraseñas; rota cualquier credencial que haya quedado en
código o historial git; usa un rol con **permisos mínimos**. (Históricamente este repo tenía
una contraseña hardcodeada en 3 scripts; se eliminó del working tree, pero **rota** esa credencial.)

## Ejecutar

```powershell
# Panel de ventas (solo lectura + PNG + QA + reserva + persistencia + tema + filtros)
python scripts/app_cyclothing.py

# CRUD interactivo
python scripts/crud_app.py
```

El archivo original `scripts/app_cyclothing` se renombró a **`scripts/app_cyclothing.py`**.

## CLI CRUD (toda escritura requiere `--confirm`; salida JSON; sin credenciales en la línea)

```powershell
python scripts/crud_cli_cyclothing.py cliente add --rut 1-9 --nombre Ana --apellido Pérez --confirm
python scripts/crud_cli_cyclothing.py ropa add --marca 1 --tipo 1 --precio 10000 --estado Disponible --confirm
python scripts/crud_cli_cyclothing.py subasta add --codigo-prenda 1 --precio-base 5000 --inicio 2026-01-01 --fin 2026-01-10 --estado Activa --confirm
python scripts/crud_cli_cyclothing.py pedido add --rut 1-9 --metodo-pago 1 --modo-entrega 2 --estado Completado --linea 1:10000 --descuento 0 --confirm
python scripts/crud_cli_cyclothing.py reserva add --rut 1-9 --codigo-prenda 1 --monto 1000 --confirm
python scripts/crud_cli_cyclothing.py reserva confirmar --id 1 --confirm
python scripts/crud_cli_cyclothing.py cliente baja --rut 1-9 --confirm   # baja lógica activo=false
```

Sin `--confirm` **no se modifica nada**. Transacciones: todo o nada. Validación: FK seguras,
precios `numeric(10,2) >= 0`, `descuento <= subtotal`, `fecha_fin >= fecha_inicio`, sin prenda duplicada.

## Control de calidad de datos (QA) — solo lectura

Módulo `scripts/qa_cyclothing.py`. Reglas **base**:

1. **Inventario sin estado 'Vendido'**: prendas en `detalle_pedido` cuyo `ropa.estado` no es `Vendido`.
2. **Cambia_precio vs puja ganadora**: `cambia_precio.precio_nuevo` == `puja.monto_ofertado`
   de la puja ganadora (tolerancia 0.5); toda puja ganadora tiene `cambia_precio`; sin `cambia_precio` no ganador.

**Extra** (no base): pedido `En proceso` con prenda `Vendido`, reserva sobre ropa `Vendido`, reserva sin confirmar.

CLI headless (no necesita pantalla; no modifica datos):

```powershell
python scripts/qc_cyclothing.py --output-dir reports          # JSON + Markdown + SQL sugerido
python scripts/qc_cyclothing.py --no-extra                    # solo 2 reglas base
```

Código de salida `1` si hay **error en reglas base**; `0` si no. **SQL sugerido NO se aplica**;
revisar + backup + aplicar en transacción sobre staging primero.

App: pestaña **Calidad de datos**.

## Gráficos (PNG, sin pantalla)

- App: **Archivo → Exportar gráficos PNG** (o `CYCLOTHING_OUTPUT_DIR`, default `outputs/`).
- Scripts headless `matplotlib.use("Agg")` + **`plt.savefig`**, **sin `plt.show()`**:

```powershell
python scripts/grafico_barras_cyclothing.py --output outputs/ventas_totales_por_mes.png
python scripts/grafico_torta_cyclothing.py   --output outputs/top5_tipos_por_monto.png
```

Compatible con entornos sin pantalla (CI/servidor). Requiere mismas variables de entorno DB.

## Persistencia / tema / idioma / filtros

- Datos de negocio: **PostgreSQL** (CRUD transaccional).
- Preferencias UI locales JSON `~/.cyclothing/prefs.json` (`CYCLOTHING_PREFS_PATH`):
  tema (`claro`/`oscuro`), idioma (`es`), tamaño ventana, últimos filtros. **Sin credenciales.**
- **Idioma: español. Tema claro/oscuro** en menú *Ver*.
- Filtros: período mes/año, estado, **rango de fechas (Desde/Hasta YYYY-MM-DD)**, **marca**, **tipo**, **RUT**.

## Empaquetado ejecutable (Windows, one-file)

```powershell
python -m pip install -r requirements.txt
pyinstaller cyclothing.spec
# o: powershell -File packaging/build_exe.ps1
```

`dist/Cyclothing.exe`. **Sin credenciales embebidas**; `.env`/variables en runtime.
El CRUD app se empaqueta aparte si se desea (`scripts/crud_app.py`).

## Esquema

- `schema/cyclothing_schema.sql` — DDL real extraído read-only (16 tablas, PK/FK, secuencias; FKs al final). Sin datos ni credenciales.
- `schema/migration_qa.sql` — `ALTER TABLE … ADD COLUMN activo …` + índices. **Revisar; no se aplica automáticamente.**

## Estructura

```
app/…            (Tkinter) scripts/app_cyclothing.py  (panel)  +  scripts/crud_app.py (CRUD)
scripts/db_cyclothing.py        conexión env, transacciones
scripts/crud_cyclothing.py      servicio CRUD transaccional + validación
scripts/crud_cli_cyclothing.py  CLI CRUD --confirm
scripts/qa_cyclothing.py        módulo calidad de datos
scripts/qc_cyclothing.py        CLI QA headless
scripts/grafico_*_cyclothing.py gráficos headless PNG
scripts/export_cyclothing.py    fig.savefig PNG
scripts/prefs_cyclothing.py     persistencia JSON
scripts/db_cyclothing.py        env config
schema/                         DDL + migración
docs/                           documentación original (PDF/SVG)
```

## Esquema de datos (resumen; ver schema/cyclothing_schema.sql)

16 tablas. `ropa` prendas **únicas** (sin stock; estado `Vendido`/…; **sin nombre propio**; marca + tipo_ropa).
`pedido` total calculado Σ`detalle_pedido.precio_venta` − `descuento`; `id_metodo_pago`/`id_modo_entrega` NOT NULL;
`detalle_pedido` sin cantidad (1 fila = 1 prenda; PK id_pedido+codigo_prenda; CASCADE).
`subasta`; `puja`; `puja_ganadora`; `cambia_precio`. `direccion`(1:N cliente; sin comuna/CP); `telefono`;
`despacho`(1:1 pedido; `id_direccion` nullable; CASCADE); `reserva`. `metodo_pago`/`modo_entrega`/`marca`/`tipo_ropa` catálogos.
Baja lógica `activo` (migración) no sustituye `ropa.estado`/`*.estado`.

## Notas honestas

- **No se aplicó nada a la base de datos real**; no se ejecutaron escrituras ni `ALTER`. Solo lectura para verificar.
- **No se ha podido ejecutar la UI Tkinter** en este entorno (sin display); se verifica por compilación.
- CRUD **no probado** contra una BD con permisos de escritura + migración; revisar + backup + staging.
- **QA actual snapshot**: 2 reglas base **0 inconsistencias**; extras: 2 pedidos `En proceso` con prenda `Vendido`
  + `despacho` `Entregado`, 13 reservas sobre ropa `Vendido`, 3 reservas sin confirmar. (No se corrige automáticamente.)
- PyInstaller no se ejecuta aquí; `cyclothing.spec` + `packaging/build_exe.ps1` listos.
- Original docs `docs/Documento_diseño_Cyclothing.pdf` no son legibles por el modelo; esquema tomado de la BD real.
