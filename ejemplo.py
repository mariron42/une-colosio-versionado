"""Dos lotes inventados para demostrar el software sin datos privados."""
from pathlib import Path
import csv
import hashlib
import json
import os

def generar(dest):
    dest.mkdir(parents=True,exist_ok=True)
    hashes={}
    for idx,day in enumerate(["20010115","20010215"]):
        f=dest/(day+".csv")
        with f.open("w",newline="",encoding="utf8") as stream:
            w=csv.writer(stream,lineterminator="\n")
            w.writerow(["ruta","unidad","observado_utc","lon","lat"])
            for n in range(12):
                w.writerow([1,"FICTICIA",f"2001-0{idx+1}-15T12:{n:02}:00+00:00",round(-111+n*.001,5),29.08+(.002 if idx and 3<=n<=8 else 0)])
        hashes[f.name]=hashlib.sha256(f.read_bytes()).hexdigest()
    (dest/"manifiesto.json").write_text(json.dumps(hashes))
    (dest/"catalogo.csv").write_text("ruta,nombre,ciudad\n1,Ejemplo sintético,Hermosillo\n",encoding="utf8")
    (dest/"revision.csv").write_text("lote,ruta,fecha,revisor,decision,nota\n")
    (dest/"calles.geojson").write_text('{"type":"FeatureCollection","features":[]}')
    return dest

def fuente(state):
    configured=os.getenv("UNE_DATOS")
    return Path(configured) if configured else generar(state/"ejemplo")
