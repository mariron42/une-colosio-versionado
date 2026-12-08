import argparse
import csv
import hashlib
import io
import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import duckdb
import caso as casos
from ejemplo import fuente

from geometria import TOL, candidato, comparar

ROOT = Path(__file__).resolve().parent
METHOD = "segmentos-gps-v1"
FIELDS = ["ruta", "unidad", "observado_utc", "lon", "lat"]


def now():
    return datetime.now(timezone.utc)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def huella_gold(db):
    """SHA-256 del contenido de todas las tablas gold, en orden estable."""
    tables = db.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema='gold' ORDER BY 1"
    ).fetchall()
    rows = [db.execute(f"SELECT * FROM gold.{name} ORDER BY ALL").fetchall() for (name,) in tables]
    return digest(json.dumps(rows, default=str).encode())


LOAD = {}


def setup(db):
    for schema in ("bronze", "silver", "gold", "ops"):
        db.execute(f"CREATE SCHEMA IF NOT EXISTS {schema}")
    for path in sorted((ROOT / "sql").glob("*.sql")):
        ddl, insert = path.read_text(encoding="utf8").split("-- carga")
        db.execute(ddl)
        LOAD[insert.split()[2].split("(")[0]] = insert.strip()


def quality(db):
    tests = (ROOT / "calidad.sql").read_text(encoding="utf8").split(";")
    for idx, query in enumerate(filter(str.strip, tests), 1):
        if db.execute(query).fetchone():
            raise ValueError(f"Prueba de calidad {idx}: hay filas inválidas")


def parse(row, routes):
    if row["ruta"] not in routes or not row["unidad"]:
        raise ValueError("ruta o unidad desconocida")
    t = datetime.fromisoformat(row["observado_utc"])
    if t.tzinfo is None:
        raise ValueError("instante sin zona horaria")
    x, y = float(row["lon"]), float(row["lat"])
    if not (-112 < x < -110 and 28 < y < 30):
        raise ValueError("posición fuera de Hermosillo")
    return row["ruta"], row["unidad"], t.astimezone(timezone.utc), x, y


def fragmentos(points):
    track = []
    for point in sorted(points):
        if track and (point[0] - track[-1][0]).total_seconds() > 150:
            if len(track) >= 2:
                yield track
            track = []
        track.append(point)
    if len(track) >= 2:
        yield track


def load(db, source, batch, fingerprint, catalog, context):
    run = str(uuid.uuid4())
    events = []
    step = "checkpoint"
    start = now()

    def record(read, written, rejected=0, status="ok", detail=""):
        events.append(
            [run, batch, step, start, now(), read, written, rejected, status, detail]
        )

    db.begin()
    try:
        old = db.execute(
            "SELECT huella, contexto FROM bronze.lote WHERE nombre=?", [batch]
        ).fetchone()
        if old:
            if old != (fingerprint, context):
                raise ValueError(
                    "El lote publicado es inmutable. Declare una nueva revisión."
                )
            record(0, 0, status="omitido", detail=f"lote ya publicado; huella gold {huella_gold(db)}")
        else:
            step, start = "ingesta", now()
            raw = (source / batch).read_bytes()
            if digest(raw) != fingerprint:
                raise ValueError("La huella del CSV difiere del manifiesto")
            reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))
            if reader.fieldnames != FIELDS:
                raise ValueError("Cabecera GPS incompatible")
            rows = list(reader)
            if not rows:
                raise ValueError("Lote vacío")
            db.executemany(
                LOAD["bronze.crudo"],
                [(batch, i, json.dumps(r)) for i, r in enumerate(rows, 1)],
            )
            record(len(rows), len(rows))
            step, start = "catalogo", now()
            routes = {r["ruta"] for r in catalog}
            before = db.execute("SELECT count(*) FROM silver.ruta").fetchone()[0]
            db.executemany(
                LOAD["silver.ruta"],
                [(r["ruta"], r["nombre"], r["ciudad"]) for r in catalog],
            )
            record(
                len(catalog),
                db.execute("SELECT count(*) FROM silver.ruta").fetchone()[0] - before,
            )
            step, start = "limpieza", now()
            groups = defaultdict(list)
            rejects = 0
            for i, r in enumerate(rows, 1):
                try:
                    route, unit, t, x, y = parse(r, routes)
                    if not db.execute(
                        LOAD["silver.posicion"], [route, unit, t, x, y, batch, i]
                    ).fetchone():
                        raise ValueError("observación duplicada")
                except (ValueError, TypeError) as err:
                    db.execute(LOAD["silver.rechazo"], [batch, i, str(err)])
                    rejects += 1
                    continue
                groups[route, unit].append((t, x, y))
            record(len(rows), len(rows) - rejects, rejects)
            step, start = "trayectorias", now()
            evidence = defaultdict(list)
            for (route, unit), points in sorted(groups.items()):
                for j, track in enumerate(fragmentos(points)):
                    coords = [p[1:] for p in track]
                    if len(set(coords)) < 2:
                        continue
                    tid = digest(json.dumps([batch, route, unit, j]).encode())[:20]
                    db.execute(
                        LOAD["silver.trayectoria"],
                        [
                            tid,
                            batch,
                            route,
                            unit,
                            track[0][0],
                            track[-1][0],
                            len(track),
                            json.dumps({"type": "LineString", "coordinates": coords}),
                        ],
                    )
                    evidence[route].append((tid, track[0][0], coords))
            record(len(rows) - rejects, sum(map(len, evidence.values())))
            step, start = "versionado", now()
            comparaciones = []
            for route, tracks in sorted(evidence.items()):
                shape = candidato([x[2] for x in tracks])
                instant = min(x[1] for x in tracks)
                previous = db.execute(
                    "SELECT id, instante, geometria FROM gold.version WHERE ruta=? ORDER BY instante DESC LIMIT 1",
                    [route],
                ).fetchone()
                if previous and previous[1] >= instant:
                    raise ValueError(
                        "Lote tardío: reconstruir el historial en orden cronológico"
                    )
                vid = digest(
                    json.dumps(
                        [route, fingerprint, context, METHOD, TOL, shape],
                        sort_keys=True,
                    ).encode()
                )[:20]
                db.execute(
                    LOAD["gold.version"],
                    [
                        vid,
                        previous[0] if previous else None,
                        route,
                        batch,
                        instant,
                        METHOD,
                        TOL,
                        "candidata",
                        json.dumps(shape),
                    ],
                )
                db.execute(LOAD["gold.evidencia"], [vid])
                if previous:
                    comparaciones.append(
                        (previous[0], vid, json.loads(previous[2]), shape)
                    )
            record(
                sum(map(len, evidence.values())),
                len(evidence) + sum(map(len, evidence.values())),
            )
            step, start = "comparacion", now()
            for origin, target, a, b in comparaciones:
                added, removed, diff = comparar(a, b)
                db.execute(
                    LOAD["gold.comparacion"],
                    [origin, target, TOL, added, removed, json.dumps(diff)],
                )
            record(2 * len(comparaciones), len(comparaciones))
            step, start = "revision", now()
            with (source / "revision.csv").open(encoding="utf8") as stream:
                reviews = [r for r in csv.DictReader(stream) if r["lote"] == batch]
            for r in reviews:
                db.execute(LOAD["gold.revision"], [r["fecha"], r["revisor"], r["decision"], r["nota"], batch, r["ruta"]])
            written = db.execute("SELECT count(*) FROM gold.revision r JOIN gold.version v ON v.id=r.version WHERE lote=?", [batch]).fetchone()[0]
            if written != len(reviews):
                raise ValueError("Revisión sin versión candidata")
            record(len(reviews), written)
            step, start = "calidad", now()
            quality(db)
            record(len(rows), 0, detail="Filas de entrada del lote; 10 consultas globales sin infracciones")
            step, start = "checkpoint", now()
            db.execute(LOAD["bronze.lote"], [batch, fingerprint, context])
            record(1, 1, detail=f"huella gold {huella_gold(db)}")
        db.executemany(LOAD["ops.bitacora"], events)
        db.commit()
    except Exception as exc:
        db.rollback()
        for event in events:
            event[8] = "revertido"
        record(0, 0, status="error", detail=str(exc))
        db.executemany(LOAD["ops.bitacora"], events)
        raise


def records(db, query, params=()):
    res = db.execute(query, params)
    cols = [c[0] for c in res.description]
    return [dict(zip(cols, row)) for row in res.fetchall()]


ASSETS = ("visor.html", "presentacion.html", "mapa.js")
# Avisos oficiales del cierre, opcionales: se copian si existen.
IMAGENES = ("desviacion-oficial.png", "cierre-vial.png")


def export(db, source, site, vista="principal"):
    caso = casos.leer(source)
    versions = records(
        db,
        """SELECT v.*,r.nombre, count(e.trayectoria) AS trayectorias,
        count(distinct t.unidad) AS unidades, sum(t.puntos) AS puntos, max(t.fin) AS fin
        FROM gold.version v JOIN silver.ruta r USING(ruta)
        JOIN gold.evidencia e ON e.version=v.id JOIN silver.trayectoria t ON t.id=e.trayectoria
        GROUP BY ALL ORDER BY instante""",
    )
    diffs = records(db, "SELECT * FROM gold.comparacion ORDER BY destino")
    features = []
    for v in versions:
        v["geometria"] = json.loads(v["geometria"])
        v["etapa"] = casos.etapa(caso, v["lote"])
        # Las pasadas que respaldan la versión: sus vértices son las posiciones GPS.
        v["pasadas"] = [
            {**t, "geometria": json.loads(t["geometria"])}
            for t in records(
                db,
                """SELECT t.unidad, t.inicio, t.fin, t.puntos, t.geometria
                FROM gold.evidencia e JOIN silver.trayectoria t ON t.id=e.trayectoria
                WHERE e.version=? ORDER BY t.inicio""",
                [v["id"]],
            )
        ]
        features.append(
            {
                "type": "Feature",
                "properties": {k: w for k, w in v.items() if k not in ("geometria", "pasadas")},
                "geometry": v["geometria"],
            }
        )
    for d in diffs:
        d["diferencias"] = json.loads(d["diferencias"])
        d["consecutiva"] = True
        for f in d["diferencias"]["features"]:
            features.append(
                {
                    **f,
                    "properties": {
                        **f["properties"],
                        "origen": d["origen"],
                        "destino": d["destino"],
                    },
                }
            )
    # Las tablas gold conservan el linaje consecutivo. El visor también puede
    # contrastar dos meses distantes sin alterar ese historial.
    pares = {(d["origen"], d["destino"]) for d in diffs}
    alternativas = []
    for i, actual in enumerate(versions):
        for anterior in versions[:i]:
            if anterior["ruta"] != actual["ruta"] or (anterior["id"], actual["id"]) in pares:
                continue
            alta, baja, geometria = comparar(anterior["geometria"], actual["geometria"])
            alternativas.append(dict(origen=anterior["id"],destino=actual["id"],tolerancia_m=TOL,
                                     agregados_m=alta,retirados_m=baja,diferencias=geometria,
                                     consecutiva=False))
    site.mkdir(parents=True, exist_ok=True)
    payload = {
        "vista": vista,
        "caso": caso,
        "tolerancia_m": TOL,
        "metodo": METHOD,
        "huella_gold": huella_gold(db),
        "versiones": versions,
        "atajos": casos.atajos(caso, versions),
        "comparaciones": diffs + alternativas,
        "revisiones": records(db, "SELECT * FROM gold.revision ORDER BY fecha,version"),
        "rechazos": db.execute("SELECT count(*) FROM silver.rechazo").fetchone()[0],
        "conteos": {
            f"{schema}.{name}": db.execute(f"SELECT count(*) FROM {schema}.{name}").fetchone()[0]
            for schema, name in db.execute(
                "SELECT table_schema, table_name FROM information_schema.tables "
                "WHERE table_schema IN ('bronze','silver','gold','ops') ORDER BY 1, 2"
            ).fetchall()
        },
        "pasos": records(
            db, "SELECT * FROM ops.bitacora ORDER BY inicio DESC LIMIT 400"
        ),
        "calles": json.loads((source / "calles.geojson").read_text(encoding="utf8")),
    }
    for name, data in [
        ("mapa.json", payload),
        ("versiones.geojson", {"type": "FeatureCollection", "features": features}),
    ]:
        temp = site / (name + ".tmp")
        temp.write_text(
            json.dumps(data, default=str, ensure_ascii=False), encoding="utf8"
        )
        temp.replace(site / name)
    for name in ASSETS:
        target = "index.html" if name == "visor.html" else name
        (site / target).write_bytes((ROOT / name).read_bytes())
    for name in IMAGENES:
        if (ROOT / name).exists():
            (site / name).write_bytes((ROOT / name).read_bytes())


def run(source, state, only=None, web=None, vista="principal"):
    state.mkdir(parents=True, exist_ok=True)
    with duckdb.connect(str(state / "rutas.duckdb")) as db:
        db.execute("SET TimeZone='UTC'")
        setup(db)
        manifest = json.loads((source / "manifiesto.json").read_text())
        catalog_bytes = (source / "catalogo.csv").read_bytes()
        catalog = list(csv.DictReader(io.StringIO(catalog_bytes.decode("utf8"))))
        context = digest(catalog_bytes + METHOD.encode() + str(TOL).encode())
        if only and only not in manifest:
            raise ValueError("Lote desconocido")
        for batch, fingerprint in sorted(manifest.items()):
            if not only or batch == only:
                load(db, source, batch, fingerprint, catalog, context)
        export(db, source, web or state / "web", vista)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("modo", choices=["load", "serve"], default="load", nargs="?")
    p.add_argument("--lote")
    p.add_argument("--muestra", type=Path)
    p.add_argument("--estado", type=Path, default=ROOT / "estado")
    args = p.parse_args()
    run(args.muestra or fuente(args.estado), args.estado, args.lote)
    if args.modo == "serve":
        print("Mapa disponible en http://localhost:8765", flush=True)
        ThreadingHTTPServer(
            ("0.0.0.0", 8765),
            partial(SimpleHTTPRequestHandler, directory=args.estado / "web"),
        ).serve_forever()
