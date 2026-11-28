# -*- coding: utf-8 -*-
"""Moléculas repetidas en database.csv: detección y prevención (no escribe archivos)."""
import unittest
from unittest import mock

import _raiz  # noqa: F401
import database_reactivos as db
import nueva_reaccion as nr
import validar_fichas as vf

FILAS = [
    ["nombre", "smiles", "sinonimos"],
    ["anilina", "C1=CC=C(C=C1)N", "aniline;fenilamina"],
    ["Acetofenona", "CC(=O)c1ccccc1"],                 # fila sin columna de sinónimos
]


class BusquedaYComparacion(unittest.TestCase):
    def setUp(self):
        parche = mock.patch.object(db, "leer_filas", return_value=[list(f) for f in FILAS])
        parche.start()
        self.addCleanup(parche.stop)

    def test_buscar_sin_espacios_ni_guiones(self):
        self.assertEqual(db.buscar("Fenil-amina")["nombre"], "anilina")
        self.assertEqual(db.buscar("ANILINE")["nombre"], "anilina")

    def test_buscar_fila_sin_sinonimos_no_falla(self):
        self.assertEqual(db.buscar("acetofenona")["sinonimos"], [])

    def test_buscar_por_smiles_escrito_distinto(self):
        self.assertEqual(db.buscar_por_smiles("Nc1ccccc1")["nombre"], "anilina")
        self.assertIsNone(db.buscar_por_smiles("Nc1ccccc1Br"))      # otra molécula
        self.assertIsNone(db.buscar_por_smiles("esto no es smiles"))

    def test_agregar_rechaza_molecula_repetida(self):
        with mock.patch("io.open") as abrir:
            self.assertFalse(db.agregar("bencenamina", "Nc1ccccc1"))
            abrir.assert_not_called()                                # no tocó el archivo


class AgregarSinonimo(unittest.TestCase):
    def test_suma_sin_quitar_nada(self):
        nuevas, cambio = db.con_sinonimo(FILAS, "anilina", "bencenamina")
        self.assertTrue(cambio)
        self.assertEqual(nuevas[1][2], "aniline;fenilamina;bencenamina")
        self.assertEqual(FILAS[1][2], "aniline;fenilamina")          # el original no cambia
        self.assertEqual(nuevas[2], FILAS[2])

    def test_no_duplica(self):
        for repetido in ("Aniline", "anilina", "fenil amina"):
            self.assertFalse(db.con_sinonimo(FILAS, "anilina", repetido)[1], repetido)

    def test_fila_sin_columna_de_sinonimos(self):
        nuevas, cambio = db.con_sinonimo(FILAS, "acetofenona", "acetophenone")
        self.assertTrue(cambio)
        self.assertEqual(nuevas[2], ["Acetofenona", "CC(=O)c1ccccc1", "acetophenone"])

    def test_fila_inexistente(self):
        self.assertFalse(db.con_sinonimo(FILAS, "no existe", "x")[1])


class AlCargarUnaReaccion(unittest.TestCase):
    def setUp(self):
        for parche in (mock.patch("builtins.print"),
                       mock.patch.object(db, "leer_filas", return_value=[list(f) for f in FILAS]),
                       mock.patch.object(db, "agregar")):
            parche.start()
            self.addCleanup(parche.stop)
        self.agregar_sinonimo = mock.patch.object(db, "agregar_sinonimo").start()
        self.addCleanup(mock.patch.stopall)

    def test_molecula_repetida_queda_como_sinonimo_pendiente(self):
        pendientes = {}
        # nombre nuevo -> ¿PubChem? n -> SMILES de anilina -> ¿agregar como sinónimo? s
        with mock.patch("builtins.input", side_effect=["n", "Nc1ccccc1", "s"]):
            dato = nr.resolver_nombre("bencenamina", pendientes)
        self.assertEqual(dato["nombre"], "anilina")                 # usa la fila existente
        self.assertEqual(pendientes["bencenamina"]["sinonimo_de"], "anilina")
        db.agregar.assert_not_called()
        self.agregar_sinonimo.assert_not_called()                   # todavía no se escribe

        d = {"producto": "bencenamina", "reactivos": [], "pendientes_csv": pendientes}
        nr.escribir_pendientes(d)                                   # al guardar
        self.agregar_sinonimo.assert_called_once_with("anilina", "bencenamina")
        db.agregar.assert_not_called()                              # nunca una fila repetida

    def test_si_no_quiere_el_sinonimo_no_se_escribe_nada(self):
        pendientes = {}
        with mock.patch("builtins.input", side_effect=["n", "Nc1ccccc1", "n"]):
            dato = nr.resolver_nombre("bencenamina", pendientes)
        self.assertEqual(dato["nombre"], "anilina")
        self.assertEqual(pendientes, {})


class Validador(unittest.TestCase):
    def test_avisa_molecula_repetida(self):
        filas = [list(FILAS[0]), ["anilina", "C1=CC=C(C=C1)N", ""], ["aniline", "Nc1ccccc1", ""]]
        rep = vf.revisar_filas_csv("database.csv", filas, ("nombre", "smiles", "sinonimos"), 1)
        self.assertTrue(any("misma molécula" in a for a in rep.avisos))


if __name__ == "__main__":
    unittest.main()
