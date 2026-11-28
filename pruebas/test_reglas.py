# -*- coding: utf-8 -*-
"""reglas.py, validación al cargar y revisión de los CSV."""
import datetime
import os
import unittest
from unittest import mock

import _raiz
import nueva_reaccion as nr
import reglas
import validar_fichas as vf


class Reglas(unittest.TestCase):
    def test_fecha(self):
        self.assertEqual(reglas.fecha_valida("2026-11-28"), datetime.date(2026, 11, 28))
        self.assertEqual(reglas.fecha_valida(datetime.date(2026, 1, 1)), datetime.date(2026, 1, 1))
        for mala in ("2026-13-45", "28/11/2026", "ayer", ""):
            self.assertIsNone(reglas.fecha_valida(mala), mala)

    def test_rendimiento(self):
        self.assertEqual(reglas.valor_rendimiento("85%"), 85.0)
        self.assertEqual(reglas.valor_rendimiento("85,5 %"), 85.5)
        self.assertIsNone(reglas.valor_rendimiento("trazas"))
        self.assertTrue(reglas.rendimiento_en_rango(""))
        self.assertTrue(reglas.rendimiento_en_rango("trazas"))
        self.assertTrue(reglas.rendimiento_en_rango("100%"))
        self.assertFalse(reglas.rendimiento_en_rango("125%"))
        self.assertFalse(reglas.rendimiento_en_rango("-5"))

    def test_romanos(self):
        self.assertEqual(reglas.roman_a_int("XL"), 40)
        self.assertIsNone(reglas.roman_a_int("XXXX"))


def responder(*respuestas):
    return mock.patch("builtins.input", side_effect=list(respuestas))


class ValidarAlCargar(unittest.TestCase):
    def setUp(self):
        parche = mock.patch("builtins.print")
        parche.start()
        self.addCleanup(parche.stop)

    def test_fecha_enter_es_hoy(self):
        with responder(""):
            self.assertEqual(nr.pedir_fecha(), datetime.date.today().isoformat())

    def test_fecha_invalida_vuelve_a_preguntar(self):
        with responder("28/11/2026", "2026-02-30", "2026-02-27"):
            self.assertEqual(nr.pedir_fecha(), "2026-02-27")

    def test_fecha_futura_pide_confirmar(self):
        futura = (datetime.date.today() + datetime.timedelta(days=30)).isoformat()
        with responder(futura, "n", "2026-01-05"):
            self.assertEqual(nr.pedir_fecha(), "2026-01-05")
        with responder(futura, "s"):
            self.assertEqual(nr.pedir_fecha(), futura)

    def test_rendimiento(self):
        with responder("85 %"):
            self.assertEqual(nr.pedir_rendimiento(), "85 %")
        with responder("125%", "n", "80%"):
            self.assertEqual(nr.pedir_rendimiento(), "80%")
        with responder("125%", "s"):
            self.assertEqual(nr.pedir_rendimiento(), "125%")
        with responder(""):
            self.assertEqual(nr.pedir_rendimiento(), "")


COLUMNAS = ("nombre", "smiles", "sinonimos")


class RevisarCSV(unittest.TestCase):
    def revisar(self, filas):
        return vf.revisar_filas_csv("prueba.csv", [list(COLUMNAS)] + filas, COLUMNAS, 1)

    def test_correcto(self):
        rep = self.revisar([["Acetofenona", "CC(=O)c1ccccc1", "acetophenone"]])
        self.assertEqual((rep.errores, rep.avisos), ([], []))

    def test_smiles_invalido(self):
        rep = self.revisar([["Carbonato de potasio", "C(=O)([O-])[O-].[K+].[K+])", ""]])
        self.assertTrue(any("no es válido" in e for e in rep.errores))

    def test_columnas_de_mas(self):
        rep = self.revisar([["1,3 dibromo propano", "BrCCCBr", "x", "sobra"]])
        self.assertTrue(any("columnas" in e for e in rep.errores))

    def test_repetido_y_sin_smiles_son_avisos(self):
        rep = self.revisar([["Anilina", "Nc1ccccc1", ""], ["anilina", "", ""]])
        self.assertEqual(rep.errores, [])
        avisos = " ".join(rep.avisos)
        self.assertIn("repetido", avisos)
        self.assertIn("Sin SMILES", avisos)

    def test_encabezado_incorrecto(self):
        rep = vf.revisar_filas_csv("x.csv", [["a", "b", "c"]], COLUMNAS, 1)
        self.assertTrue(rep.errores)

    def test_archivos_reales_sin_errores(self):
        for nombre, columnas, col, avisar in vf.ARCHIVOS_CSV:
            rep = vf.revisar_archivo_csv(os.path.join(_raiz.RAIZ, nombre), columnas, col, avisar)
            self.assertEqual(rep.errores, [], nombre)


if __name__ == "__main__":
    unittest.main()
