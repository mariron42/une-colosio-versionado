"""Proyección local equirectangular para diferencias dentro de Hermosillo."""

from math import cos, radians
from shapely.affinity import affine_transform
from shapely.geometry import LineString, mapping, shape
from shapely.ops import unary_union

X0, Y0 = -110.97, 29.09
KY = 111195.0
KX = KY * cos(radians(Y0))
TOL = 40.0


def metros(g):
    return affine_transform(g, [KX, 0, 0, KY, -X0 * KX, -Y0 * KY])


def lonlat(g):
    return affine_transform(g, [1 / KX, 0, 0, 1 / KY, X0, Y0])


def lineas(g):
    if g.geom_type == "LineString" and g.length:
        yield g
    elif hasattr(g, "geoms"):
        for part in g.geoms:
            yield from lineas(part)


def candidato(tracks):
    lines = [metros(LineString(t)) for t in tracks]
    # El corredor del lote conserva el soporte observado en cada fragmento.
    return mapping(lonlat(unary_union(lines)))


def comparar(prev, actual):
    a, b = metros(shape(prev)), metros(shape(actual))
    features, lengths = [], []
    for tipo, line, ref in [("añadido", b, a), ("retirado", a, b)]:
        parts = list(lineas(line.difference(ref.buffer(TOL))))
        lengths.append(sum(p.length for p in parts))
        for p in parts:
            features.append(
                {
                    "type": "Feature",
                    "geometry": mapping(lonlat(p)),
                    "properties": {"tipo": tipo, "metros": round(p.length, 1)},
                }
            )
    return *lengths, {"type": "FeatureCollection", "features": features}
