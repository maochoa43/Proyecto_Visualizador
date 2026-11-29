# -*- coding: utf-8 -*-
"""Volver a la pregunta anterior con < o atras (respuestas simuladas, no crea nada)."""
import os
import unittest
from unittest import mock

import _raiz
import nueva_reaccion as nr


class ConRespuestas(unittest.TestCase):
    def setUp(self):
        for objetivo in ("builtins.print",):
            parche = mock.patch(objetivo)
            parche.start()
            self.addCleanup(parche.stop)
        # database.csv nunca se escribe en estas pruebas.
        parche = mock.patch.object(nr.db, "agregar")
        self.agregar = parche.start()
        self.addCleanup(parche.stop)

    def correr(self, pasos, respuestas, d=None):
        d = d if d is not None else {"raiz": _raiz.RAIZ, "pendientes_csv": {}}
        with mock.patch("builtins.input", side_effect=list(respuestas)):
            return nr.ejecutar_pasos(pasos, d)


class Motor(ConRespuestas):
    def test_leer_reconoce_las_palabras(self):
        for palabra in ("<", "atras", "Atrás", "  <  "):
            with mock.patch("builtins.input", return_value=palabra):
                with self.assertRaises(nr.Volver):
                    nr.leer("x")

    def test_volver_un_paso(self):
        pasos = [("Nombre", nr.paso_nombre), ("Fecha", nr.paso_fecha)]
        d = self.correr(pasos, ["Primero", "<", "Segundo", "2026-01-10"])
        self.assertEqual(d["nombre"], "Segundo")
        self.assertEqual(d["fecha"], "2026-01-10")

    def test_en_la_primera_pregunta_no_rompe(self):
        d = self.correr([("Nombre", nr.paso_nombre)], ["atras", "Reaccion"])
        self.assertEqual(d["nombre"], "Reaccion")

    def test_volver_desde_guardar(self):
        d = {"raiz": _raiz.RAIZ, "pendientes_csv": {}}
        pasos = [("Comentario", nr.paso_comentario), ("Guardar", lambda d: d.update(guardar=nr.confirmar()))]
        d = self.correr(pasos, ["uno", "<", "dos", "s"], d)
        self.assertEqual(d["otro_comentario"], "dos")
        self.assertTrue(d["guardar"])


class Reactivos(ConRespuestas):
    def test_volver_dentro_de_un_reactivo(self):
        respuestas = [
            "Acetofenona", "1", "<",     # < en mmol -> vuelve a equivalentes
            "2", "3",
            "2-bromoanilina", "<",       # < en equivalentes -> vuelve al nombre
            "<",                         # < en el nombre -> quita Acetofenona
            "Acetofenona", "1", "1",
            "",                          # fin
        ]
        with mock.patch("builtins.input", side_effect=respuestas):
            reactivos = nr.pedir_reactivos({})
        self.assertEqual(reactivos, [{"nombre": "Acetofenona", "equivalentes": 1.0, "mmol": 1.0}])

    def test_sin_reactivos_vuelve_a_la_anterior(self):
        with mock.patch("builtins.input", side_effect=["<"]):
            with self.assertRaises(nr.Volver):
                nr.pedir_reactivos({})

    def test_al_volver_a_reactivos_se_conservan(self):
        d = {"raiz": _raiz.RAIZ, "pendientes_csv": {}}
        pasos = [("Reactivos", nr.paso_reactivos), ("Solvente", nr.paso_solvente)]
        d = self.correr(pasos, ["Acetofenona", "1", "1", "", "<", "", "DMSO"], d)
        self.assertEqual([r["nombre"] for r in d["reactivos"]], ["Acetofenona"])
        self.assertEqual(d["solvente"], "DMSO")


class FlujoCompleto(ConRespuestas):
    def test_de_punta_a_punta_con_varios_volver(self):
        d_inicial = nr.preparar_datos(_raiz.RAIZ)       # siempre Reacciones/, sin preguntar
        base = d_inicial["base"]
        respuestas = [
            "",                              # plantilla -> 2
            "XC", "<", "XCI",                # < en código vuelve al cuaderno
            "",                              # código sugerido
            "Prueba volver",                 # descripción
            "Reaccion X", "<",               # < en fecha vuelve al nombre
            "Reaccion Y", "2026-01-10",
            "2-bromoanilina", "", "",        # producto, sinónimos, SMILES
            "Acetofenona", "1", "1", "",     # reactivos
            "DMSO", "<", "THF",              # < en atmósfera vuelve al solvente
            "N2", "25", "1 h", "80%", "", "ok",
            "<", "ok2",                      # < en ¿Guardar? vuelve al comentario
            "s",
        ]
        d = self.correr(nr.PASOS, respuestas, d_inicial)
        self.assertEqual(os.path.basename(d["base"]), "Reacciones")
        esperado = nr.config.formato_codigo(
            "XCI", nr.siguiente_numero(nr.codigos_existentes(base), "XCI"))
        self.assertEqual(d["codigo"], esperado)
        self.assertEqual(d["nombre"], "Reaccion Y")
        self.assertEqual(d["solvente"], "THF")
        self.assertEqual(d["atmosfera"], "N2")
        self.assertEqual(d["otro_comentario"], "ok2")
        self.assertEqual(d["plantilla"], 2)
        self.assertTrue(d["guardar"])
        self.agregar.assert_not_called()


class PendientesDeDatabaseCsv(ConRespuestas):
    def test_reactivo_nuevo_se_escribe_solo_al_guardar(self):
        d = {"raiz": _raiz.RAIZ, "pendientes_csv": {}}
        pasos = [("Producto", nr.paso_producto)]
        # nombre nuevo -> ¿PubChem? n -> SMILES vacío
        d = self.correr(pasos, ["compuesto inventado xyz", "n", ""], d)
        self.agregar.assert_not_called()                 # todavía no se escribió nada
        self.assertIn("compuesto inventado xyz", d["pendientes_csv"])
        d["reactivos"] = []
        nr.escribir_pendientes(d)                        # esto ocurre al guardar
        self.agregar.assert_called_once()

    def test_nombre_corregido_no_se_escribe(self):
        d = {"raiz": _raiz.RAIZ, "pendientes_csv": {}}
        pasos = [("Producto", nr.paso_producto), ("Sinónimos", nr.paso_sinonimos)]
        respuestas = ["compuesto mal escrito", "n", "",  # nombre con error
                      "<",                               # vuelve al producto
                      "compuesto bien escrito", "n", "", ""]
        d = self.correr(pasos, respuestas, d)
        d["reactivos"] = []
        nr.escribir_pendientes(d)
        self.assertEqual(self.agregar.call_count, 1)
        self.assertEqual(self.agregar.call_args[0][0], "compuesto bien escrito")


if __name__ == "__main__":
    unittest.main()
