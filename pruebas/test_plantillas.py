# -*- coding: utf-8 -*-
"""Catálogo de plantillas y configuración."""
import re
import unittest

import _raiz  # noqa: F401
import config
import plantillas
import validar_fichas as vf


class Catalogo(unittest.TestCase):
    def test_plantillas_actuales(self):
        self.assertEqual(plantillas.numeros_disponibles(), [1, 2])
        self.assertIn(plantillas.POR_DEFECTO, plantillas.PLANTILLAS)

    def test_cada_plantilla_tiene_lo_necesario(self):
        for numero, p in plantillas.PLANTILLAS.items():
            self.assertEqual(p.numero, numero)
            self.assertTrue(p.nombre and p.descripcion)
            self.assertIsInstance(p.tam_letra, int)
            arriba, abajo = p.repartir(["KOtBu"], ["DMSO", "N2"])
            self.assertIsInstance(arriba, list)
            self.assertIsInstance(abajo, list)
            texto = " ".join(arriba + abajo)
            for valor in ("KOtBu", "DMSO", "N2"):     # no se pierde nada
                self.assertIn(valor, texto)

    def test_solo_la_2_dibuja_reactivo(self):
        self.assertFalse(plantillas.obtener(1).dibuja_reactivo)
        self.assertTrue(plantillas.obtener(2).dibuja_reactivo)

    def test_acepta_numero_o_texto(self):
        self.assertEqual(plantillas.obtener("1").numero, 1)
        self.assertEqual(plantillas.obtener(2).numero, 2)

    def test_plantilla_inexistente_da_error_claro(self):
        for malo in (3, "x", "", None):
            self.assertFalse(plantillas.es_valida(malo))
        with self.assertRaises(ValueError) as ctx:
            plantillas.obtener(3)
        self.assertIn("no existe", str(ctx.exception))

    def test_validador_rechaza_plantilla_inexistente(self):
        rep = vf.Reporte("MAO-I-01_x")
        vf.revisar_opciones({"plantilla": 7}, rep)
        self.assertTrue(any("plantilla" in e for e in rep.errores))
        rep = vf.Reporte("MAO-I-01_x")
        vf.revisar_opciones({"plantilla": 1}, rep)
        self.assertEqual(rep.errores, [])


class Configuracion(unittest.TestCase):
    def test_atmosferas(self):
        self.assertEqual(config.ATMOSFERAS, ("aire", "N2", "Ar", "CO2", "O2"))
        self.assertIn(config.ATMOSFERA_POR_DEFECTO, config.ATMOSFERAS)

    def test_validador_acepta_co2_y_o2(self):
        for atm in ("CO2", "O2"):
            rep = vf.Reporte("MAO-I-01_x")
            vf.revisar_opciones({"atmosfera": atm}, rep)
            self.assertEqual(rep.errores, [], atm)

    def test_formato_codigo(self):
        self.assertEqual(config.formato_codigo("II", 3), config.INICIALES + "-II-03")

    def test_patron_codigo(self):
        self.assertTrue(re.fullmatch(config.PATRON_CODIGO, config.EJEMPLO_CODIGO))
        self.assertIsNone(re.fullmatch(config.PATRON_CODIGO, config.INICIALES + "-I-1"))
        self.assertIsNone(re.fullmatch(config.PATRON_CODIGO, "XYZ-I-01"))


if __name__ == "__main__":
    unittest.main()
