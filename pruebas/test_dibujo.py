# -*- coding: utf-8 -*-
"""Reparto del texto alrededor de la flecha (plantillas 1 y 2)."""
import unittest

import _raiz  # noqa: F401
from dibujar_reaccion import valores_flecha
from plantillas import _unir_linea, repartir_plantilla1


def params(n):
    return [("P%d" % i, False) for i in range(1, n + 1)]


class RepartoPlantilla1(unittest.TestCase):
    def test_sin_parametros(self):
        self.assertEqual(repartir_plantilla1([]), ([], []))

    def test_uno_va_arriba(self):
        self.assertEqual(repartir_plantilla1(params(1)), (["P1"], []))

    def test_impar_mayoria_arriba(self):
        # 5 parámetros -> 3 arriba y 2 abajo
        self.assertEqual(repartir_plantilla1(params(5)), (["P1, P2, P3"], ["P4, P5"]))

    def test_seis_una_linea_por_lado(self):
        arriba, abajo = repartir_plantilla1(params(6))
        self.assertEqual((len(arriba), len(abajo)), (1, 1))

    def test_siete_pasa_a_lineas_de_dos(self):
        arriba, abajo = repartir_plantilla1(params(7))
        self.assertEqual(arriba, ["P1, P2", "P3, P4"])
        self.assertEqual(abajo, ["P5, P6", "P7"])

    def test_diez_tres_lineas_arriba_dos_abajo(self):
        arriba, abajo = repartir_plantilla1(params(10))
        self.assertEqual(len(arriba), 3)
        self.assertEqual(len(abajo), 2)
        self.assertTrue(all(linea.count(",") == 1 for linea in arriba + abajo))

    def test_no_se_pierde_ningun_parametro(self):
        for n in range(0, 15):
            arriba, abajo = repartir_plantilla1(params(n))
            texto = ", ".join(arriba + abajo)
            for i in range(1, n + 1):
                self.assertIn("P%d" % i, texto.split(", "))


class UnirLinea(unittest.TestCase):
    def test_reactivos_con_mas_y_condiciones_con_coma(self):
        items = [("Acetofenona", True), ("KOtBu", True), ("DMSO", False), ("N2", False)]
        self.assertEqual(_unir_linea(items), "+ Acetofenona + KOtBu, DMSO, N2")

    def test_reactivo_despues_de_condicion(self):
        self.assertEqual(_unir_linea([("DMSO", False), ("KOtBu", True)]), "DMSO, + KOtBu")


class ValoresFlecha(unittest.TestCase):
    DATOS = {"solvente": "DMSO", "atmosfera": "N2", "temperatura": "100 C", "tiempo": "24 h"}

    def test_plantilla2_reactivos_primera_linea_abajo(self):
        arriba, abajo = valores_flecha(self.DATOS, ["KOtBu", "MeOH"], 2)
        self.assertEqual(arriba, [])
        self.assertEqual(abajo, ["KOtBu, MeOH", "DMSO, N2, 100 C, 24 h"])

    def test_plantilla2_sin_reactivos_extra(self):
        self.assertEqual(valores_flecha(self.DATOS, [], 2), ([], ["DMSO, N2, 100 C, 24 h"]))

    def test_plantilla1_cinco_parametros(self):
        arriba, abajo = valores_flecha(self.DATOS, ["Acetofenona"], 1)
        self.assertEqual(arriba, ["+ Acetofenona, DMSO, N2"])
        self.assertEqual(abajo, ["100 C, 24 h"])


if __name__ == "__main__":
    unittest.main()
