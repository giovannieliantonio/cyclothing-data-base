"""CLI headless del módulo de control de calidad (Cyclothing).

Uso:
    python scripts/qc_cyclothing.py [--output-dir reports] [--no-extra]

Lee conexión de variables de entorno (ver .env.example). Solo lectura.
Genera reporte JSON + Markdown + SQL sugerido. NO modifica la base de datos.
Compatible con entornos sin pantalla.
"""
from __future__ import annotations

import argparse
import dataclasses
import json
import sys
from datetime import datetime
from pathlib import Path

# permitir `python scripts/qc_cyclothing.py` sin instalar paquete
sys.path.insert(0, str(Path(__file__).resolve().parent))

import db_cyclothing as db  # noqa: E402
import qa_cyclothing as qa  # noqa: E402


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Control de calidad de datos Cyclothing (solo lectura)")
    ap.add_argument("--output-dir", default="reports", help="carpeta de salida (default: reports)")
    ap.add_argument("--no-extra", action="store_true", help="solo las 2 reglas base")
    args = ap.parse_args(argv)

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")

    con = db.connect(readonly=True, autocommit=True)
    try:
        findings = qa.run_quality_checks(con, include_extra=not args.no_extra)
    finally:
        con.close()

    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "readonly": True,
        "findings": [dataclasses.asdict(f) for f in findings],
    }
    (out_dir / f"qa_{stamp}.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    md = qa.findings_to_markdown(findings)
    (out_dir / f"qa_{stamp}.md").write_text(md, encoding="utf-8")
    (out_dir / f"qa_{stamp}.sql").write_text(qa.findings_to_sql(findings), encoding="utf-8")

    # resumen en consola (sin datos sensibles)
    n_issue = sum(1 for f in findings if f.count)
    print(md.split("**Hallazgos")[1].split("\n")[0].strip() if "**Hallazgos" in md else "")
    print(f"[QA] {len(findings)} reglas; {n_issue} con inconsistencias.")
    print(f"[QA] salida: {out_dir / ('qa_' + stamp + '.json')}, .md, .sql")
    # código de salida 1 si hay errores en reglas base (útil en CI), sin modificar datos
    base_err = any(f.base_rule and f.severity == "error" and f.count for f in findings)
    return 1 if base_err else 0


if __name__ == "__main__":
    raise SystemExit(main())
