"""Preparación opcional de la muestra desde el laboratorio privado. Requiere pyarrow y shapely."""

import argparse
import csv
import json
import hashlib
import math
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pyarrow.parquet as pq
import pyarrow.compute as pc
from shapely import from_wkb
from shapely.geometry import box, mapping

def main(data,dest):
    coords=[(float(r["lon"]), float(r["lat"])) for f in dest.glob("[0-9]*.csv") for r in csv.DictReader(f.open(encoding="utf8"))]
    xs, ys = zip(*coords)
    extent = box(min(xs) - 0.002, min(ys) - 0.002, max(xs) + 0.002, max(ys) + 0.002)
    date = datetime(2024, 12, 15, tzinfo=timezone.utc)
    roads = []
    table = pq.read_table(
        data / "external/osm_historico/ohsome/hermosillo.parquet",
        columns=[
            "osm_id",
            "bbox",
            "edit_timestamp",
            "valid_to_timestamp",
            "geom_type",
            "geom",
        ],
    )
    xmin, ymin, xmax, ymax = extent.bounds
    b = table["bbox"]
    keep = pc.and_(
        pc.less_equal(pc.struct_field(b, "xmin"), xmax),
        pc.greater_equal(pc.struct_field(b, "xmax"), xmin),
    )
    keep = pc.and_(keep, pc.less_equal(pc.struct_field(b, "ymin"), ymax))
    keep = pc.and_(keep, pc.greater_equal(pc.struct_field(b, "ymax"), ymin))
    for r in table.filter(keep).to_pylist():
        if (
            r["edit_timestamp"] <= date < r["valid_to_timestamp"]
            and r["geom_type"] == "LineString"
        ):
            line = from_wkb(r["geom"]).intersection(extent)
            if (
                line.geom_type in ("LineString", "MultiLineString")
                and not line.is_empty
            ):
                roads.append(
                    {
                        "type": "Feature",
                        "geometry": mapping(line),
                        "properties": {"id": r["osm_id"]},
                    }
                )
    (dest / "calles.geojson").write_text(
        json.dumps(
            {"type": "FeatureCollection", "features": roads}, separators=(",", ":")
        ),
        encoding="utf8",
    )

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("data",type=Path)
    parser.add_argument("dest",type=Path)
    args=parser.parse_args()
    main(args.data,args.dest)

