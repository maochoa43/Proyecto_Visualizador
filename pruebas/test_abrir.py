# -*- coding: utf-8 -*-
"""Abrir .mnova/.qgd con su programa y abrir nueva.bat desde la página.

Todo simulado: os.startfile y subprocess.Popen se reemplazan, no se abre nada.
Los archivos de prueba se crean SOLO en pruebas/_subidas_tmp/ y se borran al terminar."""
import http.client
import json
import os
import shutil
import threading
import unittest
import uuid
from unittest import mock
from urllib.parse import quote

import _raiz
import servidor

CARPETA_TMP = os.path.join(_raiz.RAIZ, "pruebas", "_subidas_tmp")
REACCION = "MAO-I-01_prueba-abrir"
TOKEN = "clave-de-prueba"
MNOVA = b"Mestrelab Research S.L." + b"\x00" * 40
QGD = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 40


class Abrir(unittest.TestCase):
    def setUp(self):
        self.base = os.path.join(CARPETA_TMP, uuid.uuid4().hex)
        self.reaccion = os.path.join(self.base, REACCION)
        archivos = {
            "ficha.yaml": b'codigo: "MAO-I-01"\n',
            "RMN/1H.mnova": MNOVA,
            "RMN/renombrado.mnova": b"esto no es un mnova",
            "RMN/espectro.pdf": b"%PDF-1.4\n",
            "RMN/script.bat": b"@echo off\n",
            "CGMS/corrida.qgd": QGD,
        }
        for rel, contenido in archivos.items():
            ruta = os.path.join(self.reaccion, *rel.split("/"))
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "wb") as fh:
                fh.write(contenido)
        servidor.Manejador.log_message = lambda *a: None
        self.srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        self.srv.base = os.path.realpath(self.base)
        self.srv.token = TOKEN
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        for parche in (mock.patch("sys.stderr"),):
            parche.start()
        self.startfile = mock.patch.object(servidor.os, "startfile", create=True).start()
        self.popen = mock.patch.object(servidor.subprocess, "Popen").start()
        self.addCleanup(mock.patch.stopall)

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        assert os.path.realpath(self.base).startswith(os.path.realpath(CARPETA_TMP))
        shutil.rmtree(self.base, ignore_errors=True)

    def post(self, url, token=TOKEN, origen=None):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        encabezados = {"Host": "127.0.0.1:%d" % self.puerto, "X-Token": token}
        if origen:
            encabezados["Origin"] = origen
        con.request("POST", url, headers=encabezados)
        resp = con.getresponse()
        datos = json.loads(resp.read())
        con.close()
        return resp.status, datos

    def abrir(self, seccion, ruta, carpeta=REACCION, **kw):
        return self.post("/api/abrir-archivo?c=%s&s=%s&r=%s" % (quote(carpeta), quote(seccion), quote(ruta)), **kw)

    def test_abre_mnova_y_qgd_reales(self):
        self.assertEqual(self.abrir("RMN", "1H.mnova")[0], 200)
        self.assertEqual(self.abrir("CGMS", "corrida.qgd")[0], 200)
        abiertos = [os.path.basename(c.args[0]) for c in self.startfile.call_args_list]
        self.assertEqual(abiertos, ["1H.mnova", "corrida.qgd"])

    def test_rechaza_todo_lo_demas(self):
        casos = [
            ("RMN", "espectro.pdf", {}),            # extensión no habilitada para abrir
            ("RMN", "script.bat", {}),
            ("RMN", "renombrado.mnova", {}),        # no tiene la firma real
            ("RMN", "no-existe.mnova", {}),
            ("RMN", "../ficha.yaml", {}),
            ("RMN", "..\\CGMS\\corrida.qgd", {}),
            ("RMN", "../CGMS/corrida.qgd", {}),
            ("secreto", "1H.mnova", {}),
            ("RMN", "1H.mnova", {"carpeta": "no-existe"}),
            ("RMN", "1H.mnova", {"token": "mala"}),
            ("RMN", "1H.mnova", {"origen": "http://malicioso.com"}),
        ]
        for seccion, ruta, extra in casos:
            estado, r = self.abrir(seccion, ruta, **extra)
            self.assertFalse(r["ok"], (seccion, ruta, extra))
        self.startfile.assert_not_called()

    def test_sin_programa_asociado_explica_que_hacer(self):
        self.startfile.side_effect = OSError("sin asociación")
        estado, r = self.abrir("CGMS", "corrida.qgd")
        self.assertEqual(estado, 500)
        self.assertIn("Abrir con", r["motivo"])
        self.assertIn("GCMSsolution", r["motivo"])

    def test_nueva_reaccion_abre_siempre_el_mismo_bat(self):
        estado, r = self.post("/api/nueva-reaccion?c=otra-cosa&r=calc.exe")   # parámetros ignorados
        self.assertEqual((estado, r["ok"]), (200, True))
        args, kwargs = self.popen.call_args
        self.assertEqual(args[0], ["cmd.exe", "/c", servidor.RUTA_NUEVA_BAT])
        self.assertEqual(kwargs["cwd"], servidor.RAIZ)
        self.assertTrue(servidor.RUTA_NUEVA_BAT.endswith("nueva.bat"))

    def test_nueva_reaccion_exige_clave(self):
        self.assertEqual(self.post("/api/nueva-reaccion", token="mala")[0], 403)
        self.assertEqual(self.post("/api/nueva-reaccion", origen="http://malicioso.com")[0], 403)
        self.popen.assert_not_called()

    def test_funcion_nunca_abre_otros_archivos(self):
        for rel in ("RMN/espectro.pdf", "RMN/script.bat", "ficha.yaml"):
            with self.assertRaises(OSError):
                servidor.abrir_con_programa(os.path.join(self.reaccion, *rel.split("/")))
        self.startfile.assert_not_called()


if __name__ == "__main__":
    unittest.main()
