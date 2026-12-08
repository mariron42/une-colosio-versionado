import csv
import hashlib
import json
from ejemplo import generar
import tempfile
import unittest
from pathlib import Path

import duckdb
from pipeline import ROOT, quality, run


class Piloto(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "muestra"
        self.state = self.root / "estado"
        generar(self.src)
        self.first, self.second = sorted(
            json.loads((self.src / "manifiesto.json").read_text())
        )

    def query(self, sql):
        with duckdb.connect(str(self.state / "rutas.duckdb")) as db:
            return db.execute(sql).fetchall()

    def rehash(self):
        path = self.src / "manifiesto.json"
        hashes = json.loads(path.read_text())
        hashes[self.second] = hashlib.sha256(
            (self.src / self.second).read_bytes()
        ).hexdigest()
        path.write_text(json.dumps(hashes))

    def test_incremental_y_repeticion_sin_releer_el_primer_csv(self):
        run(self.src, self.state, self.first)
        initial = self.query("SELECT id FROM gold.version")[0][0]
        (self.src / self.first).unlink()
        run(self.src, self.state)
        versions = self.query("SELECT id,padre FROM gold.version ORDER BY instante")
        self.assertEqual(versions, [(initial, None), (versions[1][0], initial)])
        run(self.src, self.state)
        self.assertEqual(
            versions, self.query("SELECT id,padre FROM gold.version ORDER BY instante")
        )
        self.assertEqual([(24,)], self.query("SELECT count(*) FROM silver.posicion"))
        self.assertEqual(
            [(1,)],
            self.query(
                "SELECT count(*) FROM gold.comparacion WHERE agregados_m>0 AND retirados_m>0"
            ),
        )
        data = json.loads(
            (self.state / "web/versiones.geojson").read_text(encoding="utf8")
        )
        self.assertGreater(len(data["features"]), 2)
        self.assertEqual(
            [(0,)],
            self.query("SELECT sum(leidas) FROM ops.bitacora WHERE estado='omitido'"),
        )

    def test_fallo_y_reintento(self):
        run(self.src, self.state, self.first)
        path = self.src / self.second
        original = path.read_bytes()
        path.write_bytes(original + b"corrupto")
        with self.assertRaisesRegex(ValueError, "huella"):
            run(self.src, self.state)
        self.assertEqual([(1,)], self.query("SELECT count(*) FROM bronze.lote"))
        self.assertEqual([(12,)], self.query("SELECT count(*) FROM bronze.crudo"))
        self.assertEqual(
            [("ingesta",)],
            self.query("SELECT paso FROM ops.bitacora WHERE estado='error'"),
        )
        path.write_bytes(original)
        run(self.src, self.state)
        self.assertEqual([(2,)], self.query("SELECT count(*) FROM gold.version"))

    def test_rechazos_y_rollback_tardio(self):
        run(self.src, self.state, self.first)
        path = self.src / self.second
        with path.open(encoding="utf8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            fields = reader.fieldnames
        with path.open("a", newline="", encoding="utf8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writerows(
                [
                    rows[0],
                    dict(rows[0], lat="999"),
                    dict(rows[0], ruta="999"),
                    dict(rows[0], observado_utc=""),
                    dict(rows[0], unidad=""),
                ]
            )
        self.rehash()
        run(self.src, self.state)
        self.assertEqual([(5,)], self.query("SELECT count(*) FROM silver.rechazo"))
        run(self.src, self.state)
        self.assertEqual([(5,)], self.query("SELECT count(*) FROM silver.rechazo"))
        bad = self.root / "tardio"
        run(self.src, bad, self.second)
        with self.assertRaisesRegex(ValueError, "tardío"):
            run(self.src, bad, self.first)
        with duckdb.connect(str(bad / "rutas.duckdb")) as db:
            self.assertEqual(
                0,
                db.execute(
                    "SELECT count(*) FROM bronze.crudo WHERE lote=?", [self.first]
                ).fetchone()[0],
            )
            quality(db)


if __name__ == "__main__":
    unittest.main()
