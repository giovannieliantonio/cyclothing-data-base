# PyInstaller spec — Cyclothing (one-file, Windows).
# Sin credenciales embebidas. La conexión a PostgreSQL se configura por variables
# de entorno / .env en runtime (ver .env.example). No se incluye `.env`.
#
# Build (Windows PowerShell):
#   python -m pip install -r requirements.txt
#   pyinstaller cyclothing.spec
#
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

block_cipher = None

hiddenimports = (
    collect_submodules("matplotlib.backends")
    + collect_submodules("psycopg2")
    + ["psycopg2._psycopg", "tkinter", "tkinter.ttk"]
)

datas = collect_data_files("matplotlib")

# Nuestros módulos en scripts/ (app + servicios). La app importa por nombre plano.
datas += [
    ("scripts/db_cyclothing.py", "."),
    ("scripts/export_cyclothing.py", "."),
    ("scripts/prefs_cyclothing.py", "."),
    ("scripts/qa_cyclothing.py", "."),
    ("scripts/crud_cyclothing.py", "."),
    (".env.example", "."),
]

a = Analysis(
    ["scripts/app_cyclothing.py"],
    pathex=["scripts"],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="Cyclothing",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,        # windowed
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    onefile=True,         # one-file
    icon=None,            # poner ruta a .ico si se desea
)
