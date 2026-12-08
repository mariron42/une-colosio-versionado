import csv
import hashlib
import json
from ejemplo import generar
import tempfile
import unittest
from pathlib import Path

import duckdb
import caso as casos
from pipeline import ROOT, huella_gold, quality, run


class Piloto(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.src = self.root / "muestra"
        self.state = self.root / "estado"
        generar(self.src, n=2)
        self.first, self.second = sorted(
            json.loads((self.src / "manifiesto.json").read_text())
        )

    def query(self, sql):
        with duckdb.connect(str(self.state / "rutas.duckdb")) as db:
            return db.execute(sql).fetchall()

    def filas(self, lote):
        with (self.src / lote).open(encoding="utf8") as f:
            return sum(1 for _ in csv.DictReader(f))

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
        self.assertEqual(self.query("SELECT count(*) FROM bronze.crudo"), self.query("SELECT count(*) FROM silver.posicion"))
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
        self.assertEqual([(self.filas(self.first),)], self.query("SELECT count(*) FROM bronze.crudo"))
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

    def test_repeticion_registra_misma_huella_gold(self):
        run(self.src, self.state)
        run(self.src, self.state, self.second)
        detalles = self.query(
            "SELECT estado, leidas, detalle FROM ops.bitacora WHERE detalle LIKE '%huella gold%' ORDER BY inicio"
        )
        # La repetición (omitido) registra la misma huella que el checkpoint del lote.
        self.assertEqual(detalles[-2][2].split()[-1], detalles[-1][2].split()[-1])
        self.assertEqual(("omitido", 0), detalles[-1][:2])
        with duckdb.connect(str(self.state / "rutas.duckdb")) as db:
            self.assertEqual(detalles[-1][2].split()[-1], huella_gold(db))
        data = json.loads((self.state / "web/mapa.json").read_text(encoding="utf8"))
        self.assertEqual(data["huella_gold"], detalles[-1][2].split()[-1])


class Exportacion(unittest.TestCase):
    """Contrato de mapa.json para el visor y la presentación."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        generar(root / "muestra")
        run(root / "muestra", root / "estado")
        cls.data = json.loads((root / "estado/web/mapa.json").read_text(encoding="utf8"))
        cls.web = root / "estado/web"

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_atajos_de_cierre_y_reapertura(self):
        lote = {v["id"]: v["lote"] for v in self.data["versiones"]}
        pares = {a["id"]: (lote[a["origen"]], lote[a["destino"]]) for a in self.data["atajos"]}
        self.assertEqual(pares, {
            "cierre": ("20001215.csv", "20010115.csv"),
            "reapertura": ("20020115.csv", "20020215.csv"),
        })
        self.assertTrue(self.data["caso"]["sintetico"])

    def test_etapas_pasadas_y_comparaciones(self):
        vs = self.data["versiones"]
        self.assertEqual([v["etapa"] for v in vs], [0] + [1] * 13 + [2])
        for v in vs:
            self.assertEqual(len(v["pasadas"]), v["trayectorias"])
            self.assertEqual(sum(p["puntos"] for p in v["pasadas"]), v["puntos"])
        comps = self.data["comparaciones"]
        self.assertEqual(len(comps), len(vs) * (len(vs) - 1) // 2)
        consecutivas = {(c["origen"], c["destino"]) for c in comps if c["consecutiva"]}
        self.assertEqual(consecutivas, {(v["padre"], v["id"]) for v in vs if v["padre"]})
        self.assertEqual(self.data["conteos"]["gold.version"], len(vs))

    def test_vistas_y_modulo_compartido(self):
        for nombre in ("index.html", "presentacion.html", "mapa.js"):
            self.assertTrue((self.web / nombre).exists(), nombre)


class Caso(unittest.TestCase):
    def test_reglas_del_caso_real(self):
        versiones = [{"id": f"v{m}", "lote": f"{m}.csv"} for m in ("20241215", "20250115", "20260115", "20260215")]
        self.assertEqual(
            [(a["id"], a["origen"], a["destino"]) for a in casos.atajos(casos.COLOSIO, versiones)],
            [("cierre", "v20241215", "v20250115"), ("reapertura", "v20260115", "v20260215")],
        )
        self.assertEqual([casos.etapa(casos.COLOSIO, v["lote"]) for v in versiones], [0, 1, 1, 2])
        self.assertEqual(casos.leer(Path(".no-existe")), casos.COLOSIO)


class Demo(unittest.TestCase):
    def test_preparar_nuevo_y_repetir(self):
        import demo
        with tempfile.TemporaryDirectory() as tmp:
            estado = Path(tmp)
            demo.main(["preparar", "--estado", str(estado)])
            web = estado / "web/demo/mapa.json"
            antes = json.loads(web.read_text(encoding="utf8"))
            self.assertEqual(("demo", 14), (antes["vista"], len(antes["versiones"])))
            demo.main(["nuevo", "--estado", str(estado)])
            nuevo = json.loads(web.read_text(encoding="utf8"))
            demo.main(["repetir", "--estado", str(estado)])
            repetido = json.loads(web.read_text(encoding="utf8"))
            self.assertEqual(15, len(nuevo["versiones"]))
            self.assertEqual(nuevo["huella_gold"], repetido["huella_gold"])
            ultimo = repetido["pasos"][0]
            self.assertEqual(("omitido", 0), (ultimo["estado"], ultimo["leidas"]))


if __name__ == "__main__":
    unittest.main()
