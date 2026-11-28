# -*- coding: utf-8 -*-
"""Abreviaturas de reactivos (abreviaturas.csv)."""
import unittest

import _raiz  # noqa: F401
from abreviaturas import abreviar


class Abreviar(unittest.TestCase):
    def test_nombres_conocidos(self):
        casos = {
            "terbutoxido de potasio": "KOtBu",
            "Metanol": "MeOH",
            "N-bromosuccinimida": "NBS",
            "carbonato de potasio": "K2CO3",
            "Tetrahidrofurano": "THF",
            "acetato de etilo": "AcOEt",
        }
        for nombre, esperado in casos.items():
            self.assertEqual(abreviar(nombre), esperado, nombre)

    def test_sin_importar_tildes_ni_mayusculas(self):
        self.assertEqual(abreviar("METANOL"), "MeOH")
        self.assertEqual(abreviar("éter dietílico"), "Et2O")

    def test_la_abreviatura_queda_igual(self):
        self.assertEqual(abreviar("NBS"), "NBS")

    def test_desconocido_queda_igual(self):
        self.assertEqual(abreviar("Tiourea"), "Tiourea")
        self.assertEqual(abreviar("compuesto inventado xyz"), "compuesto inventado xyz")

    def test_vacio(self):
        self.assertEqual(abreviar(""), "")


if __name__ == "__main__":
    unittest.main()
