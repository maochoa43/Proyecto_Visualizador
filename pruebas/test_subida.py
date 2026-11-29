# -*- coding: utf-8 -*-
"""Subida de archivos y abrir carpeta.

Las pruebas con el servidor real escriben SOLO dentro de pruebas/_subidas_tmp/
(carpeta ignorada por git) y al terminar borran únicamente la carpeta que crearon.
Abrir carpeta se simula: no se abre ninguna ventana."""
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
import subidas

# Primeros bytes reales de las muestras del usuario (solo la firma, sin datos).
INICIO_MNOVA = b"Mestrelab Research S.L." + b"\x00" * 40
INICIO_QGD = b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\x00" * 40
PDF = b"%PDF-1.4\n% archivo de prueba\n" + b"0" * 5000
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 100

CARPETA_TMP = os.path.join(_raiz.RAIZ, "pruebas", "_subidas_tmp")
REACCION = "MAO-I-01_prueba-subida"
TOKEN = "clave-de-prueba"


class Reglas(unittest.TestCase):
    def test_nombre_seguro(self):
        self.assertEqual(subidas.nombre_seguro("Espectro 1H (día 2)", ".pdf"), "Espectro_1H_dia_2.pdf")
        self.assertEqual(subidas.nombre_seguro("###", ".png"), "archivo.png")

    def test_extensiones_permitidas(self):
        for nombre in ("a.PDF", "b.png", "c.mnova", "d.qgd", "e.v2.pdf"):
            subidas.separar_nombre(nombre)          # no debe rechazar
        for nombre in ("virus.exe", "script.bat", "x.ps1", "foto.jpg", "sin_extension", "datos.zip"):
            with self.assertRaises(subidas.Rechazo, msg=nombre):
                subidas.separar_nombre(nombre)

    def test_doble_extension_y_rutas(self):
        for nombre in ("informe.exe.pdf", "a.BAT.png", "../ficha.pdf", "c:\\x.pdf", "sub/x.pdf", ".."):
            with self.assertRaises(subidas.Rechazo, msg=nombre):
                subidas.separar_nombre(nombre)

    def test_firmas_reales(self):
        subidas.revisar_contenido(".mnova", INICIO_MNOVA)
        subidas.revisar_contenido(".qgd", INICIO_QGD)
        subidas.revisar_contenido(".pdf", PDF)
        subidas.revisar_contenido(".png", PNG)
        for ext, contenido in ((".pdf", PNG), (".png", PDF), (".mnova", INICIO_QGD), (".qgd", b"texto")):
            with self.assertRaises(subidas.Rechazo, msg=ext):
                subidas.revisar_contenido(ext, contenido)

    def test_programas_y_scripts(self):
        for contenido in (b"MZ\x90\x00programa", b"\x7fELF...", b"#!/bin/sh", b"%PDF-1.4 <SCRIPT>", b"@echo off"):
            with self.assertRaises(subidas.Rechazo, msg=contenido):
                subidas.revisar_contenido(".pdf", contenido)

    def test_destino(self):
        self.assertEqual(subidas.subcarpeta_destino(".mnova", "CGMS", "cromatograma"), "RMN")
        self.assertEqual(subidas.subcarpeta_destino(".qgd", "CGMS", "espectro_masas"), "CGMS")
        self.assertEqual(subidas.subcarpeta_destino(".qgd", "otros"), "CGMS")
        self.assertEqual(subidas.subcarpeta_destino(".pdf", "RMN"), "RMN")
        self.assertEqual(subidas.subcarpeta_destino(".png", "CGMS", "espectro_masas"), "CGMS/espectro_masas")
        for seccion, columna in (("secreto", ""), ("CGMS", ""), ("CGMS", "inventada"),
                                 ("CGMS", ".."), ("CGMS", "../RMN"), ("RMN", "cromatograma")):
            with self.assertRaises(subidas.Rechazo, msg=(seccion, columna)):
                subidas.subcarpeta_destino(".pdf", seccion, columna)


class ServidorReal(unittest.TestCase):
    """Sube archivos de verdad a una reacción de mentira en pruebas/_subidas_tmp/."""

    def setUp(self):
        self.base = os.path.join(CARPETA_TMP, uuid.uuid4().hex)
        self.reaccion = os.path.join(self.base, REACCION)
        os.makedirs(self.reaccion)
        with open(os.path.join(self.reaccion, "ficha.yaml"), "w", encoding="utf-8") as fh:
            fh.write('codigo: "MAO-I-01"\n')
        servidor.Manejador.log_message = lambda *a: None
        self.srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        self.srv.base = os.path.realpath(self.base)
        self.srv.token = TOKEN
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.salida_errores = mock.patch("sys.stderr")    # silencia el registro de subidas
        self.salida_errores.start()

    def tearDown(self):
        self.salida_errores.stop()
        self.srv.shutdown()
        self.srv.server_close()
        # Se borra solo la carpeta que creó esta prueba, siempre dentro de _subidas_tmp.
        assert os.path.realpath(self.base).startswith(os.path.realpath(CARPETA_TMP))
        shutil.rmtree(self.base, ignore_errors=True)

    def subir(self, nombre, contenido, seccion="RMN", carpeta=REACCION, token=TOKEN,
              origen=None, tipo="application/octet-stream", largo=None, columna=""):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        encabezados = {"Host": "127.0.0.1:%d" % self.puerto, "X-Token": token,
                       "X-Nombre": quote(nombre), "Content-Type": tipo,
                       "Content-Length": str(len(contenido) if largo is None else largo)}
        if origen:
            encabezados["Origin"] = origen
        url = "/api/subir?c=%s&s=%s" % (quote(carpeta), quote(seccion))
        if columna:
            url += "&col=%s" % quote(columna)
        try:
            con.request("POST", url, body=contenido, headers=encabezados)
            resp = con.getresponse()
            return resp.status, json.loads(resp.read())
        finally:
            con.close()

    def archivos(self):
        encontrados = []
        for actual, _, nombres in os.walk(self.reaccion):
            for n in nombres:
                encontrados.append(os.path.relpath(os.path.join(actual, n), self.reaccion).replace(os.sep, "/"))
        return sorted(encontrados)

    def test_subir_pdf_y_repetido(self):
        estado, r = self.subir("Espectro 1H.pdf", PDF)
        self.assertEqual((estado, r["ok"], r["guardado_como"]), (200, True, "RMN/Espectro_1H.pdf"))
        estado, r = self.subir("Espectro 1H.pdf", PDF + b"distinto")
        self.assertEqual(r["guardado_como"], "RMN/Espectro_1H_2.pdf")
        with open(os.path.join(self.reaccion, "RMN", "Espectro_1H.pdf"), "rb") as fh:
            self.assertEqual(fh.read(), PDF)                  # el original no cambió

    def test_mnova_desde_otra_seccion_va_a_rmn(self):
        estado, r = self.subir("muestra.mnova", INICIO_MNOVA, seccion="CGMS", columna="cromatograma")
        self.assertEqual(r["guardado_como"], "RMN/muestra.mnova")
        self.assertIn("aviso", r)

    def test_columnas_de_cgms_y_no_procesado(self):
        base = self.srv.base
        secciones = servidor.secciones_de(self.reaccion)
        self.assertEqual(servidor.pendientes(secciones), ["RMN", "CG-MS"])     # nada exportado

        self.subir("datos.qgd", INICIO_QGD, seccion="CGMS", columna="cromatograma")
        self.assertEqual(servidor.pendientes(servidor.secciones_de(self.reaccion)),
                         ["RMN", "CG-MS"])                     # un crudo no cuenta como procesado

        estado, r = self.subir("TIC.png", PNG, seccion="CGMS", columna="cromatograma")
        self.assertEqual(r["guardado_como"], "CGMS/cromatograma/TIC.png")
        self.assertEqual(servidor.pendientes(servidor.secciones_de(self.reaccion)),
                         ["RMN", "CG-MS (espectro de masas)"])

        self.subir("EM.pdf", PDF, seccion="CGMS", columna="espectro_masas")
        self.subir("1H.pdf", PDF, seccion="RMN")
        self.assertEqual(servidor.pendientes(servidor.secciones_de(self.reaccion)), [])
        self.assertEqual(servidor.listar_reacciones(base)[0]["pendientes"], [])

        for columna in ("", "inventada", "../RMN"):            # columna obligatoria y válida
            estado, r = self.subir("x.png", PNG, seccion="CGMS", columna=columna)
            self.assertFalse(r["ok"], columna)

    def test_rechazos_no_dejan_nada(self):
        casos = [
            dict(nombre="virus.exe", contenido=b"MZ\x90\x00"),
            dict(nombre="informe.pdf", contenido=b"MZ\x90\x00 programa renombrado"),
            dict(nombre="informe.exe.pdf", contenido=PDF),
            dict(nombre="../../ficha.pdf", contenido=PDF),
            dict(nombre="foto.png", contenido=b"@echo off\r\ndel *.*"),
            dict(nombre="a.pdf", contenido=PDF, token="incorrecta"),
            dict(nombre="a.pdf", contenido=PDF, origen="http://malicioso.com"),
            dict(nombre="a.pdf", contenido=PDF, tipo="text/plain"),
            dict(nombre="a.pdf", contenido=PDF, carpeta="no-existe"),
            dict(nombre="a.pdf", contenido=PDF, carpeta=".."),
            dict(nombre="a.pdf", contenido=PDF, seccion="secreto"),
        ]
        for caso in casos:
            estado, r = self.subir(**caso)
            self.assertFalse(r["ok"], caso)
            self.assertIn(estado, (400, 403, 404), caso)
        self.assertEqual(self.archivos(), ["ficha.yaml"])      # no se escribió nada

    def test_demasiado_grande_se_rechaza_sin_leerlo(self):
        largo = (servidor.config.TAMANO_MAXIMO_MB + 1) * 1024 * 1024
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        con.putrequest("POST", "/api/subir?c=%s&s=RMN" % REACCION, skip_host=True)
        for clave, valor in (("Host", "127.0.0.1:%d" % self.puerto), ("X-Token", TOKEN),
                             ("X-Nombre", "grande.pdf"), ("Content-Type", "application/octet-stream"),
                             ("Content-Length", str(largo))):
            con.putheader(clave, valor)
        con.endheaders()
        con.send(PDF)                                        # solo un pedacito; nunca 201 MB
        resp = con.getresponse()
        self.assertEqual(resp.status, 413)
        con.close()
        self.assertEqual(self.archivos(), ["ficha.yaml"])

    def test_corte_a_mitad_no_deja_archivo_parcial(self):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        con.putrequest("POST", "/api/subir?c=%s&s=RMN" % REACCION, skip_host=True)
        for clave, valor in (("Host", "127.0.0.1:%d" % self.puerto), ("X-Token", TOKEN),
                             ("X-Nombre", "cortado.pdf"), ("Content-Type", "application/octet-stream"),
                             ("Content-Length", str(len(PDF) * 10))):
            con.putheader(clave, valor)
        con.endheaders()
        con.send(PDF)                                        # manda menos de lo anunciado
        con.sock.shutdown(1)                                 # y corta el envío
        # El servidor responde recién después de haber borrado el archivo parcial.
        resp = con.getresponse()
        datos = json.loads(resp.read())
        con.close()
        self.assertFalse(datos["ok"])
        self.assertIn("cortó", datos["motivo"])
        self.assertEqual(self.archivos(), ["ficha.yaml"])


class AbrirCarpeta(ServidorReal):
    def abrir(self, carpeta=REACCION, seccion="", token=TOKEN):
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=10)
        url = "/api/abrir-carpeta?c=%s" % quote(carpeta) + ("&s=%s" % quote(seccion) if seccion else "")
        con.request("POST", url, headers={"Host": "127.0.0.1:%d" % self.puerto, "X-Token": token})
        resp = con.getresponse()
        datos = json.loads(resp.read())
        con.close()
        return resp.status, datos

    def test_abre_solo_carpetas_validas(self):
        os.makedirs(os.path.join(self.reaccion, "RMN"))
        with mock.patch.object(servidor.os, "startfile", create=True) as abrir:
            self.assertEqual(self.abrir()[0], 200)
            self.assertEqual(self.abrir(seccion="RMN")[0], 200)
            llamadas = [os.path.realpath(c.args[0]) for c in abrir.call_args_list]
            self.assertEqual(llamadas, [os.path.realpath(self.reaccion),
                                        os.path.realpath(os.path.join(self.reaccion, "RMN"))])
            abrir.reset_mock()
            self.assertEqual(self.abrir(seccion="CGMS")[0], 404)       # no existe todavía
            self.assertEqual(self.abrir(seccion="secreto")[0], 400)
            self.assertEqual(self.abrir(seccion="../..")[0], 400)
            self.assertEqual(self.abrir(carpeta="no-existe")[0], 404)
            self.assertEqual(self.abrir(carpeta="..")[0], 404)
            self.assertEqual(self.abrir(token="mala")[0], 403)
            abrir.assert_not_called()

    def test_nunca_abre_un_archivo(self):
        with self.assertRaises(OSError):
            servidor.abrir_en_explorador(os.path.join(self.reaccion, "ficha.yaml"))

    # Las pruebas de subida heredadas no hace falta repetirlas aquí.
    test_subir_pdf_y_repetido = None
    test_mnova_desde_otra_seccion_va_a_rmn = None
    test_columnas_de_cgms_y_no_procesado = None
    test_rechazos_no_dejan_nada = None
    test_demasiado_grande_se_rechaza_sin_leerlo = None
    test_corte_a_mitad_no_deja_archivo_parcial = None


class PaginaConClave(unittest.TestCase):
    def test_la_pagina_lleva_la_clave_de_la_sesion(self):
        servidor.Manejador.log_message = lambda *a: None
        srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        srv.base = os.path.join(_raiz.RAIZ, "pruebas", "datos_detalle")
        srv.token = "clave-unica-123"
        threading.Thread(target=srv.serve_forever, daemon=True).start()
        try:
            con = http.client.HTTPConnection("127.0.0.1", srv.server_address[1], timeout=10)
            con.request("GET", "/reaccion?c=x", headers={"Host": "127.0.0.1:%d" % srv.server_address[1]})
            html = con.getresponse().read().decode("utf-8")
            con.close()
            self.assertIn('content="clave-unica-123"', html)
            self.assertNotIn("{{TOKEN}}", html)
        finally:
            srv.shutdown()
            srv.server_close()


if __name__ == "__main__":
    unittest.main()
