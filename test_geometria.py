import unittest
from shapely.geometry import LineString,mapping
from geometria import comparar

class Comparacion(unittest.TestCase):
    def test_identica_y_cambio_conocido(self):
        a=mapping(LineString([(-111,29),(-110.99,29),(-110.98,29)]))
        b=mapping(LineString([(-111,29),(-110.99,29),(-110.99,29.01)]))
        added,removed,diff=comparar(a,a)
        self.assertEqual((added,removed,diff["features"]),(0,0,[]))
        added,removed,diff=comparar(a,b)
        self.assertTrue(1000<added<1150 and 850<removed<1000)
        self.assertEqual({f["properties"]["tipo"] for f in diff["features"]},{"añadido","retirado"})
