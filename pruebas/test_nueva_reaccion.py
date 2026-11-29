# -*- coding: utf-8 -*-
"""Funciones de nueva_reaccion.py, con respuestas simuladas (no crea nada)."""
import os
import unittest
from unittest import mock

import yaml

import _raiz  # noqa: F401
import nueva_reaccion as nr


def responder(*respuestas):
    """Simula lo que el usuario escribe en la terminal."""
    return mock.patch("builtins.input", side_effect=list(respuestas))


class Plantilla(unittest.TestCase):
    def test_argumento_valido_no_pregunta(self):
        with responder():
            self.assertEqual(nr.pedir_plantilla("1"), 1)

    def test_enter_usa_la_por_defecto(self):
        with responder(""), mock.patch("builtins.print"):
            self.assertEqual(nr.pedir_plantilla(), 2)

    def test_argumento_invalido_pregunta(self):
        with responder("9", "1"), mock.patch("builtins.print"):
            self.assertEqual(nr.pedir_plantilla("5"), 1)


class SoloDatosReales(unittest.TestCase):
    def test_guarda_siempre_en_reacciones_sin_preguntar(self):
        d = nr.preparar_datos("C:/proyecto")
        self.assertEqual(os.path.normpath(d["base"]), os.path.normpath("C:/proyecto/Reacciones"))
        self.assertEqual(d["carpeta_datos"], "Reacciones")
        self.assertNotIn("Carpeta de datos", [titulo for titulo, _ in nr.PASOS])
        self.assertFalse(hasattr(nr, "pedir_carpeta_datos"))


class Codigos(unittest.TestCase):
    def test_siguiente_numero(self):
        existentes = {"MAO-I-01", "MAO-I-02", "MAO-II-01"}
        self.assertEqual(nr.siguiente_numero(existentes, "I"), 3)
        self.assertEqual(nr.siguiente_numero(existentes, "III"), 1)

    def test_romanos(self):
        self.assertTrue(nr.es_romano_valido("IV"))
        self.assertFalse(nr.es_romano_valido("IIV"))


class Ficha(unittest.TestCase):
    def datos(self):
        return {
            "codigo": "MAO-I-01", "descripcion": "Bromación", "nombre_carpeta": "MAO-I-01_bromacion",
            "nombre": "bromación \"rápida\"", "fecha": "2026-11-28", "producto": "Indol",
            "sinonimos": ["Indole"], "smiles": "c1ccc2[nH]ccc2c1",
            "reactivos": [{"nombre": "NBS", "equivalentes": 1.0, "mmol": None}],
            "solvente": "DMSO", "atmosfera": "N2", "temperatura": "", "tiempo": "",
            "rendimiento": "", "estado": "en curso", "otro_comentario": "", "plantilla": 1,
        }

    def test_yaml_se_lee_igual(self):
        leido = yaml.safe_load(nr.construir_yaml(self.datos()))
        self.assertEqual(leido["plantilla"], 1)
        self.assertEqual(leido["nombre"], "bromación \"rápida\"")
        self.assertEqual(leido["reactivos"][0]["mmol"], None)
        self.assertEqual(leido["producto_esperado"]["sinonimos"], ["Indole"])


if __name__ == "__main__":
    unittest.main()
