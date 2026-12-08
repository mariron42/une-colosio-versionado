"""Demo incremental en una base propia, separada del visor principal.

Uso dentro del contenedor:
  python demo.py preparar   # base nueva con todos los lotes menos el último
  python demo.py nuevo      # carga el último lote: aparece una versión con padre
  python demo.py repetir    # repite ese lote: 0 posiciones leídas, misma huella gold
  python demo.py            # autoverificación completa en una carpeta temporal

Después de cada paso, el visor de la demo queda en http://localhost:8766/demo/
"""

import argparse
import json
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import duckdb

from ejemplo import fuente
from pipeline import ROOT, huella_gold, run


def inspect(state):
    with duckdb.connect(str(state / "rutas.duckdb")) as db:
        fingerprint = huella_gold(db)
        versions = db.execute("SELECT count(*) FROM gold.version").fetchone()[0]
        latest = db.execute(
            "SELECT corrida FROM ops.bitacora ORDER BY inicio DESC LIMIT 1"
        ).fetchone()[0]
        steps = db.execute(
            """SELECT lote, paso, leidas, escritas, rechazadas, estado
            FROM ops.bitacora WHERE corrida=? ORDER BY inicio""",
            [latest],
        ).fetchall()
    print(f"Corrida {latest[:8]} · {versions} versiones en gold")
    print("Lote | Paso | Leídas | Escritas | Rechazadas | Estado")
    for step in steps:
        print(*step, sep=" | ")
    print("Huella SHA-256 de gold:", fingerprint, flush=True)
    return fingerprint


def lotes(src):
    return sorted(json.loads((src / "manifiesto.json").read_text()))


def autoverificacion():
    with TemporaryDirectory() as temp:
        state = Path(temp)
        src = fuente(state)
        primero, segundo = lotes(src)[:2]
        for etiqueta, batch in [
            ("Lote inicial", primero),
            ("Lote siguiente", segundo),
            ("Repetición", segundo),
        ]:
            print(etiqueta, batch)
            run(src, state, batch)
            result = inspect(state)
            if etiqueta == "Lote siguiente":
                expected = result
        assert expected == result, "La repetición cambió gold"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("paso", nargs="?", choices=["preparar", "nuevo", "repetir"])
    parser.add_argument("--estado", type=Path, default=ROOT / "estado")
    args = parser.parse_args(argv)
    if not args.paso:
        return autoverificacion()
    state, web = args.estado / "demo", args.estado / "web" / "demo"
    if args.paso == "preparar":
        shutil.rmtree(state, ignore_errors=True)
    src = fuente(state)
    todos = lotes(src)
    ultimo = todos[-1]
    if args.paso == "preparar":
        for batch in todos[:-1]:
            run(src, state, batch, web=web, vista="demo")
        print(f"Base de la demo con {len(todos) - 1} lotes. Falta {ultimo}.")
    else:
        if not (state / "rutas.duckdb").exists():
            sys.exit("Primero ejecute: python demo.py preparar")
        with duckdb.connect(str(state / "rutas.duckdb")) as db:
            cargado = db.execute(
                "SELECT count(*) FROM bronze.lote WHERE nombre=?", [ultimo]
            ).fetchone()[0]
        if args.paso == "repetir" and not cargado:
            sys.exit("El lote aún no se carga. Ejecute: python demo.py nuevo")
        print(("Repetición del lote " if cargado else "Lote nuevo ") + ultimo)
        run(src, state, ultimo, web=web, vista="demo")
    inspect(state)
    print("Visor de la demo: http://localhost:8766/demo/?panel=bitacora")


if __name__ == "__main__":
    main()
