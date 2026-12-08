"""Ejemplo sintético para demostrar el software sin datos privados.

Todo es inventado: calles, cruce, fechas (2000-2002), unidades y posiciones.
La historia imita la estructura del caso real (un cierre y una reapertura)
para que el visor y la presentación funcionen igual en un clon público.
"""

import csv
import hashlib
import json
import os
import random
from datetime import date, datetime, timedelta, timezone
from math import cos, hypot, radians, sin
from pathlib import Path

LON0, LAT0 = -111.0, 29.08
KY = 111195.0
KX = KY * cos(radians(LAT0))
GIRO = radians(18)  # la avenida principal corre de noroeste a sureste
CIERRE, REAPERTURA = date(2001, 1, 2), date(2002, 1, 25)

CASO = {
    "sintetico": True,
    "titulo": "Cruce de ejemplo",
    "lugar": "ciudad inventada",
    "sentido": "hacia el sur",
    "cruce": {"nombre": "Cruce ficticio"},
    "eventos": [
        {"id": "cierre", "fecha": CIERRE.isoformat(), "nombre": "Cierre ficticio del cruce"},
        {"id": "reapertura", "fecha": REAPERTURA.isoformat(), "nombre": "Reapertura ficticia"},
    ],
    "etapas": ["Antes del cierre", "Durante la obra", "Tras la reapertura"],
    "fuente_eventos": "",
    "calles": "Calles inventadas por ejemplo.py; no corresponden a ningún lugar.",
    "calles_url": "",
}


def lonlat(u, v):
    """u avanza hacia el norte por la avenida; v hacia el este."""
    x = -u * sin(GIRO) + v * cos(GIRO)
    y = u * cos(GIRO) + v * sin(GIRO)
    return round(LON0 + x / KX, 6), round(LAT0 + y / KY, 6)


def meses(n):
    first = date(2000, 12, 15)
    return [date(first.year + (first.month - 1 + i) // 12, (first.month - 1 + i) % 12 + 1, 15) for i in range(n)]


def trazo(dia, pasada):
    """Polilínea (u, v) en metros de una pasada de norte a sur."""
    inicio = 650 if not (dia.month == 9 and pasada == 2) else 380  # cobertura parcial
    if CIERRE <= dia < REAPERTURA:
        lado = -220 if (dia.month in (6, 7) and pasada == 2) else 220
        return [(inicio, 0), (210, 0), (210, lado), (-210, lado), (-210, 0), (-650, 0)]
    return [(inicio, 0), (-650, 0)]


def muestrear(linea, paso):
    """Posiciones cada `paso` metros a lo largo de la polilínea, más el final."""
    acumulado = [0.0]
    for (u0, v0), (u1, v1) in zip(linea, linea[1:]):
        acumulado.append(acumulado[-1] + hypot(u1 - u0, v1 - v0))
    puntos, d, i = [], 0.0, 0
    while d < acumulado[-1]:
        while acumulado[i + 1] < d:
            i += 1
        t = (d - acumulado[i]) / (acumulado[i + 1] - acumulado[i])
        (u0, v0), (u1, v1) = linea[i], linea[i + 1]
        puntos.append((u0 + (u1 - u0) * t, v0 + (v1 - v0) * t))
        d += paso
    if acumulado[-1] - (d - paso) > paso / 3:
        puntos.append(linea[-1])
    return puntos


def calles():
    features = []

    def calle(a, b, clase="local"):
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "LineString", "coordinates": [lonlat(*a), lonlat(*b)]},
                "properties": {"clase": clase},
            }
        )

    for v in (-660, -440, -220, 220, 440, 660):
        calle((-900, v), (900, v))
    for k in (-4, -3, -2, -1, 1, 2, 3, 4):
        calle((210 * k, -760), (210 * k, 760))
    calle((-950, 0), (950, 0), "principal")
    calle((0, -800), (0, 800), "principal")
    return {"type": "FeatureCollection", "features": features}


def generar(dest, n=15):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=True)
    hashes = {}
    cruce = dict(CASO["cruce"])
    cruce["lon"], cruce["lat"] = lonlat(0, 0)
    for dia in meses(n):
        rng = random.Random(dia.isoformat())
        # Cadencia de 30 s; más espaciada en los últimos meses, como en el caso real.
        segundos = 30 if dia < date(2001, 11, 1) else 75
        f = dest / (dia.strftime("%Y%m%d") + ".csv")
        with f.open("w", newline="", encoding="utf8") as stream:
            w = csv.writer(stream, lineterminator="\n")
            w.writerow(["ruta", "unidad", "observado_utc", "lon", "lat"])
            for pasada, hora in ((1, 14), (2, 20)):
                t0 = datetime(dia.year, dia.month, dia.day, hora, rng.randint(0, 40), tzinfo=timezone.utc)
                puntos = muestrear(trazo(dia, pasada), 7.0 * segundos)
                for k, (u, v) in enumerate(puntos):
                    lon, lat = lonlat(u + rng.uniform(-8, 8), v + rng.uniform(-8, 8))
                    instante = (t0 + timedelta(seconds=segundos * k)).isoformat()
                    w.writerow([1, f"F{pasada}", instante, lon, lat])
        hashes[f.name] = hashlib.sha256(f.read_bytes()).hexdigest()
    (dest / "manifiesto.json").write_text(json.dumps(hashes, indent=2), encoding="utf8")
    (dest / "catalogo.csv").write_text(
        "ruta,nombre,ciudad\n1,Ruta de ejemplo (sintética),Ciudad inventada\n", encoding="utf8"
    )
    (dest / "revision.csv").write_text("lote,ruta,fecha,revisor,decision,nota\n", encoding="utf8")
    (dest / "calles.geojson").write_text(json.dumps(calles()), encoding="utf8")
    (dest / "caso.json").write_text(json.dumps({**CASO, "cruce": cruce}, ensure_ascii=False), encoding="utf8")
    return dest


def fuente(state):
    configured = os.getenv("UNE_DATOS")
    return Path(configured) if configured else generar(state / "ejemplo")
