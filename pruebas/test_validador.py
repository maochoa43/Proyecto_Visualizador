# -*- coding: utf-8 -*-
"""Validador de fichas (solo lectura)."""
import datetime
import os
import unittest

import _raiz
import validar_fichas as vf


def reporte_de(datos, carpeta="MAO-I-01_prueba"):
    """Corre las revisiones de contenido sobre un diccionario, sin archivos."""
    rep = vf.Reporte(carpeta)
    vf.revisar_campos(datos, rep)
    vf.revisar_codigo(datos, rep)
    vf.revisar_fecha(datos, rep)
    vf.revisar_opciones(datos, rep)
    vf.revisar_producto(datos, rep)
    vf.revisar_reactivos(datos, rep)
    vf.revisar_rendimiento(datos, rep)
    return rep


def ficha_correcta():
    return {
        "codigo": "MAO-I-01", "nombre": "prueba", "fecha": "2026-11-01",
        "carpeta": "MAO-I-01_prueba",
        "producto_esperado": {"nombre": "Indol", "sinonimos": [], "smiles": "c1ccc2[nH]ccc2c1"},
        "reactivos": [{"nombre": "A", "equivalentes": 1.0, "mmol": 1.0}],
        "atmosfera": "N2", "estado": "completada", "rendimiento": "80%",
    }


class RevisionesDeContenido(unittest.TestCase):
    def test_ficha_correcta_sin_errores_ni_avisos(self):
        rep = reporte_de(ficha_correcta())
        self.assertEqual((rep.errores, rep.avisos), ([], []))

    def test_fecha_invalida(self):
        datos = ficha_correcta()
        datos["fecha"] = "2026-13-45"
        self.assertTrue(any("fecha" in e for e in reporte_de(datos).errores))

    def test_fecha_como_objeto_fecha(self):
        datos = ficha_correcta()
        datos["fecha"] = datetime.date(2026, 1, 1)   # YAML sin comillas
        self.assertEqual(reporte_de(datos).errores, [])

    def test_atmosfera_y_estado(self):
        datos = ficha_correcta()
        datos["atmosfera"] = "oxigeno"
        datos["estado"] = "terminada"
        errores = " ".join(reporte_de(datos).errores)
        self.assertIn("atmósfera", errores)
        self.assertIn("estado", errores)

    def test_codigo_no_coincide_con_carpeta(self):
        datos = ficha_correcta()
        datos["codigo"] = "MAO-I-02"
        self.assertTrue(any("no coincide" in e for e in reporte_de(datos).errores))

    def test_rendimiento_fuera_de_rango_es_aviso(self):
        datos = ficha_correcta()
        datos["rendimiento"] = "125%"
        rep = reporte_de(datos)
        self.assertEqual(rep.errores, [])
        self.assertTrue(any("rendimiento" in a for a in rep.avisos))

    def test_reactivo_con_numeros_malos(self):
        datos = ficha_correcta()
        datos["reactivos"] = [{"nombre": "A", "equivalentes": "uno", "mmol": -2}, {"mmol": 1.0}]
        errores = " ".join(reporte_de(datos).errores)
        self.assertIn("debe ser un número", errores)
        self.assertIn("mayor que cero", errores)
        self.assertIn("falta el nombre", errores)


@unittest.skipUnless(os.path.isdir(_raiz.CARPETA_FICHAS_ROTAS), "no existe pruebas/datos_validador/")
class FichasRotasDeEjemplo(unittest.TestCase):
    def setUp(self):
        base = _raiz.CARPETA_FICHAS_ROTAS
        nombres = sorted(n for n in os.listdir(base) if os.path.isdir(os.path.join(base, n)))
        reportes = [vf.revisar_carpeta(base, n) for n in nombres]
        vf.marcar_repetidos(reportes)
        self.por_carpeta = {r.carpeta: r for r in reportes}

    def errores(self, carpeta):
        return " ".join(self.por_carpeta[carpeta].errores)

    def test_carpeta_sin_ficha_y_nombre_invalido(self):
        texto = self.errores("Bromación sin código")
        self.assertIn("caracteres no permitidos", texto)
        self.assertIn("No hay ficha.yaml", texto)

    def test_yaml_roto(self):
        self.assertIn("error de formato", self.errores("MAO-I-03_yaml-roto"))

    def test_codigo_repetido_en_ambas(self):
        self.assertIn("repetido", self.errores("MAO-I-01_ficha-con-errores"))
        self.assertIn("repetido", self.errores("MAO-I-02_codigo-repetido"))


if __name__ == "__main__":
    unittest.main()
