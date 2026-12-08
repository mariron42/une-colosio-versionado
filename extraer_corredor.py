"""Genera el paquete restringido desde particiones ruta-día. Dependencias opcionales: pandas, pyarrow, shapely."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from shapely.geometry import LineString

CX, CY = -110.9861451, 29.0852174

def pasadas(df):
    df = df.sort_values(["unidad","t"]).copy()
    df["x"] = (df.lon-CX)*97300
    df["y"] = (df.lat-CY)*111195
    valid = (~df.ignore.astype(bool) & ~df.conflicto_ruta.astype(bool) & (np.hypot(df.x,df.y)<1300))
    breaks = (~valid) | (df.unidad != df.unidad.shift()) | (df.t.diff()>150)
    result=[]
    for _,g in df[valid].groupby(breaks.cumsum()[valid]):
        if len(g)>=4 and g.y.iloc[0]>600 and g.y.iloc[-1]<-550 and g.t.iloc[-1]-g.t.iloc[0]<1500:
            result.append((g,LineString(zip(g.x,g.y))))
    return result

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("particiones",type=Path)
    ap.add_argument("destino",type=Path)
    args=ap.parse_args()
    dest=args.destino
    dest.mkdir(parents=True,exist_ok=True)
    hashes={}
    for path in sorted(args.particiones.glob("????????.parquet")):
        cand=pasadas(pd.read_parquet(path))
        if not cand:
            raise ValueError(f"Sin pasada norte-sur comparable el {path.stem}")
        # Centro de la distribución de formas del día, sin usar la fecha de la obra.
        scores=[np.median([a.hausdorff_distance(b) for _,b in cand]) for _,a in cand]
        chosen=[]
        for idx in np.argsort(scores,kind="stable"):
            g=cand[idx][0]
            if all(g.unidad.iloc[0]!=other.unidad.iloc[0] for other in chosen):
                chosen.append(g)
            if len(chosen)==2: break
        output=dest/(path.stem+".csv")
        with output.open("w",encoding="utf8",newline="") as f:
            writer=csv.writer(f,lineterminator="\n")
            writer.writerow(["ruta","unidad","observado_utc","lon","lat"])
            for i,g in enumerate(chosen,1):
                for r in g.itertuples():
                    writer.writerow([24,f"U{i}",pd.Timestamp(r.t,unit="s",tz="UTC").isoformat(),r.lon,r.lat])
        hashes[output.name]=hashlib.sha256(output.read_bytes()).hexdigest()
        print(path.stem,len(cand),len(chosen),sum(map(len,chosen)))
    (dest/"manifiesto.json").write_text(json.dumps(hashes,indent=2),encoding="utf8")
    (dest/"catalogo.csv").write_text("ruta,nombre,ciudad\n24,Línea 4 Centro,Hermosillo\n",encoding="utf8")
    (dest/"revision.csv").write_text("lote,ruta,fecha,revisor,decision,nota\n",encoding="utf8")

if __name__=="__main__": main()
