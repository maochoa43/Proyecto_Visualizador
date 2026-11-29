# -*- coding: utf-8 -*-
"""Servidor local: entrega la lista y bloquea accesos indebidos."""
import http.client
import json
import os
import threading
import unittest

import _raiz
import servidor


@unittest.skipUnless(os.path.isdir(_raiz.CARPETA_FICHAS_ROTAS), "no existe pruebas/datos_validador/")
class Servidor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        servidor.Manejador.log_message = lambda *a: None   # sin registro en pantalla
        cls.srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)  # puerto libre
        cls.srv.base = os.path.realpath(_raiz.CARPETA_FICHAS_ROTAS)
        cls.puerto = cls.srv.server_address[1]
        cls.hilo = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.hilo.start()

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()

    def pedir(self, ruta, metodo="GET", host=None):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        con.request(metodo, ruta, body=b"x" if metodo != "GET" else None,
                    headers={"Host": host or "127.0.0.1:%d" % self.puerto})
        resp = con.getresponse()
        cuerpo = resp.read()
        con.close()
        return resp.status, cuerpo

    def test_pagina_y_archivos_web(self):
        for ruta in ("/", "/web/app.js", "/web/estilo.css"):
            self.assertEqual(self.pedir(ruta)[0], 200, ruta)

    def test_lista_de_reacciones(self):
        estado, cuerpo = self.pedir("/api/reacciones")
        self.assertEqual(estado, 200)
        datos = json.loads(cuerpo)
        carpetas = {r["carpeta"] for r in datos["reacciones"]}
        self.assertIn("MAO-I-03_yaml-roto", carpetas)
        rota = next(r for r in datos["reacciones"] if r["carpeta"] == "MAO-I-03_yaml-roto")
        self.assertTrue(rota["errores"])   # la ficha rota aparece con su error, no rompe la lista

    def test_rutas_bloqueadas(self):
        for ruta in ("/datos/../CLAUDE.md", "/datos/..%2f..%2fCLAUDE.md", "/web/../servidor.py",
                     "/CLAUDE.md", "/datos/MAO-I-03_yaml-roto/ficha.yaml",
                     "/datos/..%5c/esquema.png", "/datos/C:%5cWindows/esquema.png"):
            self.assertIn(self.pedir(ruta)[0], (403, 404), ruta)

    def test_host_ajeno_rechazado(self):
        self.assertEqual(self.pedir("/api/reacciones", host="malicioso.com")[0], 403)

    def test_sin_clave_no_hay_acciones(self):
        # POST exige la clave de sesión (este servidor de prueba no tiene ninguna).
        self.assertEqual(self.pedir("/api/subir", metodo="POST")[0], 403)
        self.assertEqual(self.pedir("/api/abrir-carpeta", metodo="POST")[0], 403)
        for metodo in ("PUT", "DELETE"):
            self.assertEqual(self.pedir("/api/reacciones", metodo=metodo)[0], 405, metodo)


if __name__ == "__main__":
    unittest.main()
