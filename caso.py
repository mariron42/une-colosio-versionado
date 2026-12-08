"""Hechos públicos del caso y reglas derivadas para el visor.

El dataset privado no trae este archivo: el contrato de datos no cambia. El
ejemplo sintético escribe su propio ``caso.json`` en la carpeta de origen.
"""

import json
from datetime import date

COLOSIO = {
    "sintetico": False,
    "titulo": "Cruce Colosio–Solidaridad",
    "lugar": "Hermosillo, Sonora",
    "sentido": "hacia el sur",
    "cruce": {
        "nombre": "Paso a desnivel Colosio–Solidaridad",
        "lon": -110.9861451,
        "lat": 29.0852174,
    },
    "eventos": [
        {"id": "cierre", "fecha": "2025-01-02", "nombre": "Cierre del cruce"},
        {
            "id": "reapertura",
            "fecha": "2026-01-25",
            "nombre": "Inauguración del paso a desnivel",
        },
    ],
    "etapas": ["Antes del cierre", "Durante la obra", "Tras la inauguración"],
    "fuente_eventos": "https://www.hermosillo.gob.mx/noticias2018/imprimir.aspx?a=17097&template=print-article.htm",
    "calles": "Calles © colaboradores de OpenStreetMap (ODbL), estado del 15 de diciembre de 2024.",
    "calles_url": "https://www.openstreetmap.org/copyright",
}


def leer(source):
    path = source / "caso.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf8"))
    return COLOSIO


def fecha_lote(lote):
    digits = lote[:8]
    return date(int(digits[:4]), int(digits[4:6]), int(digits[6:8]))


def etapa(caso, lote):
    """Índice de etapa: cuántos eventos ocurrieron antes de la fecha del lote."""
    day = fecha_lote(lote)
    return sum(date.fromisoformat(e["fecha"]) <= day for e in caso["eventos"])


def atajos(caso, versiones):
    """Para cada evento, la última versión anterior y la primera posterior."""
    result = []
    for evento in caso["eventos"]:
        day = date.fromisoformat(evento["fecha"])
        antes = [v for v in versiones if fecha_lote(v["lote"]) < day]
        despues = [v for v in versiones if fecha_lote(v["lote"]) >= day]
        if antes and despues:
            result.append(
                {
                    "id": evento["id"],
                    "evento": evento["nombre"],
                    "fecha": evento["fecha"],
                    "origen": antes[-1]["id"],
                    "destino": despues[0]["id"],
                }
            )
    return result
