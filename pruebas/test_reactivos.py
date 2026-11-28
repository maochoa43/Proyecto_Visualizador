# -*- coding: utf-8 -*-
"""database_reactivos: nunca consulta internet sin permiso."""
import unittest
from unittest import mock

import _raiz  # noqa: F401
import database_reactivos as db


class SinPermisoNoHayInternet(unittest.TestCase):
    def setUp(self):
        # Cualquier intento de conexión hace fallar la prueba.
        parche = mock.patch.object(db, "urlopen", side_effect=AssertionError("se intentó usar internet"))
        self.urlopen = parche.start()
        self.addCleanup(parche.stop)

    def test_sin_funcion_de_permiso(self):
        dato = db.buscar_o_obtener("compuesto inventado xyz")
        self.assertEqual(dato["origen"], "sin consultar")
        self.assertEqual(dato["smiles"], "")
        self.urlopen.assert_not_called()

    def test_usuario_responde_que_no(self):
        preguntas = []
        dato = db.buscar_o_obtener("compuesto inventado xyz",
                                   consultar_internet=lambda n: preguntas.append(n) or False)
        self.assertEqual(preguntas, ["compuesto inventado xyz"])
        self.assertEqual(dato["origen"], "sin consultar")
        self.urlopen.assert_not_called()

    def test_si_esta_en_el_csv_ni_pregunta(self):
        preguntas = []
        dato = db.buscar_o_obtener("Acetofenona", consultar_internet=lambda n: preguntas.append(n))
        self.assertEqual(dato["origen"], "database.csv")
        self.assertEqual(preguntas, [])


class PreguntaEnConsola(unittest.TestCase):
    def test_respuestas(self):
        with mock.patch("builtins.input", side_effect=["quizas", "s"]), mock.patch("builtins.print"):
            self.assertTrue(db.preguntar_en_consola("x"))
        with mock.patch("builtins.input", side_effect=["n"]):
            self.assertFalse(db.preguntar_en_consola("x"))
        with mock.patch("builtins.input", side_effect=EOFError):
            self.assertFalse(db.preguntar_en_consola("x"))


if __name__ == "__main__":
    unittest.main()
