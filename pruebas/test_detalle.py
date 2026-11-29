# -*- coding: utf-8 -*-
"""Página de detalle: cálculos, datos de la reacción y entrega de espectros (solo lectura)."""
import http.client
import json
import os
import threading
import unittest
from urllib.parse import quote

import _raiz
import calculos
import servidor

DATOS_DETALLE = os.path.join(_raiz.RAIZ, "pruebas", "datos_detalle")
EJEMPLO = "MAO-I-01_ejemplo-detalle"


class Estequiometria(unittest.TestCase):
    def test_limitante_y_producto(self):
        datos = {"reactivos": [
            {"nombre": "A", "equivalentes": 1.0, "mmol": 1.0},
            {"nombre": "B", "equivalentes": 3.0, "mmol": 2.4},     # 0,8 -> limitante
            {"nombre": "C", "equivalentes": None, "mmol": 5.0},
        ], "rendimiento": "50 %"}
        c = calculos.estequiometria(datos)
        self.assertEqual(c["limitante"], "B")
        self.assertEqual([r["limitante"] for r in c["reactivos"]], [False, True, False])
        self.assertAlmostEqual(c["escala"], 0.8)
        self.assertAlmostEqual(c["mmol_producto"], 0.4)

    def test_empate_gana_el_de_menos_equivalentes(self):
        # Caso real de MAO-I-01: los tres dan mmol/eq = 1; el limitante es el de 1 eq,
        # aunque no sea el primero de la lista.
        datos = {"reactivos": [
            {"nombre": "Acetofenona", "equivalentes": 3.1, "mmol": 3.1},
            {"nombre": "2-bromoanilina", "equivalentes": 1.0, "mmol": 1.0},
            {"nombre": "terbutoxido de potasio", "equivalentes": 3.3, "mmol": 3.3},
        ]}
        c = calculos.estequiometria(datos)
        self.assertEqual(c["limitante"], "2-bromoanilina")
        self.assertEqual(sum(r["limitante"] for r in c["reactivos"]), 1)   # uno solo
        self.assertAlmostEqual(c["escala"], 1.0)

    def test_sin_empate_manda_la_relacion(self):
        # La anilina en 1 eq pero con menos mmol de los que corresponden a otro reactivo.
        datos = {"reactivos": [
            {"nombre": "A", "equivalentes": 2.0, "mmol": 1.0},     # 0,5 -> limitante
            {"nombre": "B", "equivalentes": 1.0, "mmol": 1.0},
        ]}
        self.assertEqual(calculos.estequiometria(datos)["limitante"], "A")

    def test_rendimiento_formatos(self):
        self.assertAlmostEqual(calculos.fraccion_rendimiento("45%"), 0.45)
        self.assertAlmostEqual(calculos.fraccion_rendimiento(0.45), 0.45)
        self.assertAlmostEqual(calculos.fraccion_rendimiento("125%"), 1.0)   # se limita a 100 %
        self.assertIsNone(calculos.fraccion_rendimiento("trazas"))

    def test_sin_datos(self):
        c = calculos.estequiometria({})
        self.assertEqual((c["reactivos"], c["limitante"], c["escala"], c["mmol_producto"]),
                         ([], None, None, None))


class DatosDeLaReaccion(unittest.TestCase):
    def test_detalle_del_ejemplo(self):
        d = servidor.detalle_reaccion(DATOS_DETALLE, EJEMPLO)
        self.assertEqual(d["ficha"]["codigo"], "MAO-I-01")
        self.assertEqual(d["calculo"]["limitante"], "2-bromoanilina")
        self.assertEqual(d["imagen"], "esquema_skill.png")
        secciones = {s["subcarpeta"]: s for s in d["secciones"]}
        self.assertEqual([s["subcarpeta"] for s in d["secciones"]], list(servidor.config.SUBCARPETAS))
        rmn = secciones["RMN"]
        self.assertIn({"ruta": "1H.png", "tipo": "imagen"}, rmn["archivos"])
        self.assertIn({"ruta": "1H.pdf", "tipo": "pdf"}, rmn["archivos"])
        self.assertIn("muestra.mnova", rmn["otros"])
        self.assertIn("10/", rmn["otros"])                    # carpeta cruda tipo Bruker
        self.assertTrue(rmn["procesado"])
        cgms = secciones["CGMS"]
        columnas = {c["columna"]: c for c in cgms["columnas"]}
        self.assertEqual(columnas["cromatograma"]["archivos"],
                         [{"ruta": "cromatograma/cromatograma.pdf", "tipo": "pdf"}])
        self.assertEqual(columnas["espectro_masas"]["archivos"],
                         [{"ruta": "espectro_masas/EM_producto.png", "tipo": "imagen"}])
        self.assertEqual(cgms["archivos"], [])                # nada sin clasificar
        self.assertEqual(cgms["otros"], ["muestra.qgd"])      # las carpetas de columna no se listan
        self.assertTrue(cgms["procesado"])
        self.assertEqual(servidor.pendientes(d["secciones"]), [])
        json.dumps(d)                                         # se puede mandar como JSON

    def test_reaccion_inexistente_o_nombre_invalido(self):
        for malo in ("no-existe", "..", "../pruebas", "", "MAO-I-01_ejemplo-detalle/RMN"):
            self.assertIsNone(servidor.detalle_reaccion(DATOS_DETALLE, malo), malo)


class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        servidor.Manejador.log_message = lambda *a: None
        cls.srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        cls.srv.base = os.path.realpath(DATOS_DETALLE)
        cls.puerto = cls.srv.server_address[1]
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def pedir(self, ruta, host=None):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        con.request("GET", ruta, headers={"Host": host or "127.0.0.1:%d" % self.puerto})
        resp = con.getresponse()
        cuerpo = resp.read()
        con.close()
        return resp.status, resp.getheader("Content-Type"), cuerpo

    def test_pagina_de_detalle(self):
        for ruta in ("/reaccion?c=" + EJEMPLO, "/web/detalle.js"):
            self.assertEqual(self.pedir(ruta)[0], 200, ruta)

    def test_api_reaccion(self):
        estado, tipo, cuerpo = self.pedir("/api/reaccion?c=" + EJEMPLO)
        self.assertEqual(estado, 200)
        self.assertEqual(json.loads(cuerpo)["carpeta"], EJEMPLO)
        self.assertEqual(self.pedir("/api/reaccion?c=no-existe")[0], 404)
        self.assertEqual(self.pedir("/api/reaccion?c=" + quote("../pruebas"))[0], 404)

    def test_entrega_espectros_con_su_tipo(self):
        estado, tipo, cuerpo = self.pedir("/archivo/%s/RMN/1H.png" % EJEMPLO)
        self.assertEqual((estado, tipo), (200, "image/png"))
        self.assertTrue(cuerpo.startswith(b"\x89PNG"))
        estado, tipo, cuerpo = self.pedir("/archivo/%s/CGMS/cromatograma/cromatograma.pdf" % EJEMPLO)
        self.assertEqual((estado, tipo), (200, "application/pdf"))
        self.assertTrue(cuerpo.startswith(b"%PDF-"))

    def test_bloquea_accesos_indebidos(self):
        bloqueadas = [
            "/archivo/%s/RMN/muestra.mnova" % EJEMPLO,          # extensión no mostrable
            "/archivo/%s/RMN/10/fid" % EJEMPLO,
            "/archivo/%s/RMN/../ficha.yaml" % EJEMPLO,
            "/archivo/%s/RMN/..%%2F..%%2F..%%2FCLAUDE.md" % EJEMPLO,
            "/archivo/%s/RMN/..%%5C..%%5Cesquema_skill.png" % EJEMPLO,
            "/archivo/%s/secreto/1H.png" % EJEMPLO,             # subcarpeta fuera de la lista
            "/archivo/../RMN/1H.png",
            "/archivo/%s/RMN/no-existe.png" % EJEMPLO,
        ]
        for ruta in bloqueadas:
            self.assertIn(self.pedir(ruta)[0], (403, 404), ruta)

    def test_host_ajeno(self):
        self.assertEqual(self.pedir("/archivo/%s/RMN/1H.png" % EJEMPLO, host="malicioso.com")[0], 403)


if __name__ == "__main__":
    unittest.main()
