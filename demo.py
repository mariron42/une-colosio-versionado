"""Demo aislada. Cada invocación empieza con la primera versión en una base temporal."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import duckdb
from pipeline import run,digest
from ejemplo import fuente

def inspect(state):
    with duckdb.connect(str(state/"rutas.duckdb")) as db:
        tables=db.execute("select table_name from information_schema.tables where table_schema='gold' order by 1").fetchall()
        rows=[db.execute(f"select * from gold.{name} order by all").fetchall() for (name,) in tables]
        fingerprint=digest(json.dumps(rows,default=str).encode())
        latest=db.execute("select corrida from ops.bitacora order by inicio desc limit 1").fetchone()[0]
        steps=db.execute("select paso, inicio::varchar, leidas, escritas, rechazadas, estado from ops.bitacora where corrida=? order by inicio",[latest]).fetchall()
        print("Corrida",latest,"·",len(rows[[n for n, in tables].index("version")]),"versiones")
        print("Paso | Inicio | Leídas | Escritas | Rechazadas | Estado")
        for step in steps: print(*step,sep=" | ")
        print("SHA-256 de todas las tablas gold:",fingerprint,flush=True)
        return fingerprint

if __name__=="__main__":
    with TemporaryDirectory() as temp:
        state=Path(temp)
        src=fuente(state)
        lotes=sorted(json.loads((src/"manifiesto.json").read_text()))
        for index,batch in enumerate([lotes[0],lotes[1],lotes[1]]):
            print(["Lote inicial","Lote siguiente","Repetición"][index],batch)
            run(src,state,batch)
            result=inspect(state)
            if index==1: expected=result
        assert expected==result, "La repetición cambió gold"
