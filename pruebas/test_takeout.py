# -*- coding: utf-8 -*-
"""Takeout: respaldo en .zip de las reacciones elegidas (solo lectura).

Las reacciones de prueba se crean SOLO en pruebas/_subidas_tmp/ y se borran al terminar."""
import hashlib
import http.client
import io
import os
import shutil
import threading
import unittest
import uuid
import zipfile
from unittest import mock
from urllib.parse import urlencode

import _raiz
import servidor

CARPETA_TMP = os.path.join(_raiz.RAIZ, "pruebas", "_subidas_tmp")
TOKEN = "clave-de-prueba"
ARCHIVOS = {
    "MAO-I-01_uno/ficha.yaml": b'codigo: "MAO-I-01"\n',
    "MAO-I-01_uno/RMN/1H.pdf": b"%PDF-1.4\n" + b"x" * 3000,
    "MAO-I-01_uno/CGMS/cromatograma/TIC.png": b"\x89PNG\r\n\x1a\n" + b"\x00" * 50,
    "MAO-I-02_dos/ficha.yaml": b'codigo: "MAO-I-02"\n',
    "MAO-I-02_dos/RMN/muestra.mnova": b"Mestrelab Research" + b"\x00" * 30,
    "MAO-I-03_tres/ficha.yaml": b'codigo: "MAO-I-03"\n',
}


def huella(carpeta):
    """Resumen del contenido de una carpeta (para comprobar que no cambió)."""
    h = hashlib.sha256()
    for actual, carpetas, archivos in sorted(os.walk(carpeta)):
        for nombre in sorted(archivos):
            ruta = os.path.join(actual, nombre)
            h.update(os.path.relpath(ruta, carpeta).encode())
            with open(ruta, "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


class Takeout(unittest.TestCase):
    def setUp(self):
        self.base = os.path.join(CARPETA_TMP, uuid.uuid4().hex)
        for rel, contenido in ARCHIVOS.items():
            ruta = os.path.join(self.base, *rel.split("/"))
            os.makedirs(os.path.dirname(ruta), exist_ok=True)
            with open(ruta, "wb") as fh:
                fh.write(contenido)
        self.huella_antes = huella(self.base)
        servidor.Manejador.log_message = lambda *a: None
        self.srv = servidor.ThreadingHTTPServer(("127.0.0.1", 0), servidor.Manejador)
        self.srv.base = os.path.realpath(self.base)
        self.srv.token = TOKEN
        self.puerto = self.srv.server_address[1]
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.stderr = mock.patch("sys.stderr")
        self.stderr.start()
        self.tmp_takeout = os.path.join(servidor.RAIZ, "_takeout_tmp")
        self.temporales_antes = set(os.listdir(self.tmp_takeout)) if os.path.isdir(self.tmp_takeout) else set()

    def tearDown(self):
        self.stderr.stop()
        self.srv.shutdown()
        self.srv.server_close()
        assert os.path.realpath(self.base).startswith(os.path.realpath(CARPETA_TMP))
        shutil.rmtree(self.base, ignore_errors=True)

    def pedir(self, carpetas, base=False, token=TOKEN, origen=None):
        campos = [("token", token)] + [("c", c) for c in carpetas]
        if base:
            campos.append(("base", "1"))
        cuerpo = urlencode(campos).encode()
        encabezados = {"Host": "127.0.0.1:%d" % self.puerto,
                       "Content-Type": "application/x-www-form-urlencoded",
                       "Content-Length": str(len(cuerpo))}
        if origen:
            encabezados["Origin"] = origen
        con = http.client.HTTPConnection("127.0.0.1", self.puerto, timeout=20)
        con.request("POST", "/api/takeout", body=cuerpo, headers=encabezados)
        resp = con.getresponse()
        datos = resp.read()
        disposicion = resp.getheader("Content-Disposition") or ""
        con.close()
        return resp.status, disposicion, datos

    def nombres_zip(self, datos):
        with zipfile.ZipFile(io.BytesIO(datos)) as zf:
            self.assertIsNone(zf.testzip())                   # zip sano
            return sorted(zf.namelist())

    def test_dos_reacciones(self):
        estado, disposicion, datos = self.pedir(["MAO-I-01_uno", "MAO-I-02_dos"])
        self.assertEqual(estado, 200)
        self.assertIn("attachment", disposicion)
        self.assertRegex(disposicion, r"takeout_[0-9a-f]+_\d{4}-\d{2}-\d{2}_\d{4}\.zip")
        nombres = self.nombres_zip(datos)
        self.assertEqual(nombres, sorted([
            "MAO-I-01_uno/ficha.yaml", "MAO-I-01_uno/RMN/1H.pdf",
            "MAO-I-01_uno/CGMS/cromatograma/TIC.png",
            "MAO-I-02_dos/ficha.yaml", "MAO-I-02_dos/RMN/muestra.mnova",
            "takeout.txt"]))
        self.assertFalse(any(".." in n or n.startswith("/") for n in nombres))
        with zipfile.ZipFile(io.BytesIO(datos)) as zf:
            self.assertEqual(zf.read("MAO-I-01_uno/RMN/1H.pdf"), ARCHIVOS["MAO-I-01_uno/RMN/1H.pdf"])
            nota = zf.read("takeout.txt").decode()
            self.assertIn("MAO-I-02_dos", nota)
            self.assertNotIn("MAO-I-03_tres", nota)

    def test_con_base_de_reactivos(self):
        estado, _, datos = self.pedir(["MAO-I-03_tres"], base=True)
        self.assertEqual(estado, 200)
        nombres = self.nombres_zip(datos)
        self.assertIn("base_de_reactivos/database.csv", nombres)
        self.assertIn("base_de_reactivos/abreviaturas.csv", nombres)

    def test_rechazos(self):
        casos = [
            dict(carpetas=[]),
            dict(carpetas=["no-existe"]),
            dict(carpetas=["MAO-I-01_uno", ".."]),
            dict(carpetas=["../" + os.path.basename(self.base)]),
            dict(carpetas=["MAO-I-01_uno"], token="mala"),
            dict(carpetas=["MAO-I-01_uno"], origen="http://malicioso.com"),
        ]
        for caso in casos:
            estado, disposicion, _ = self.pedir(**caso)
            self.assertIn(estado, (400, 403), caso)
            self.assertNotIn("attachment", disposicion, caso)

    def test_no_modifica_nada_ni_deja_temporales(self):
        self.pedir(["MAO-I-01_uno", "MAO-I-02_dos", "MAO-I-03_tres"], base=True)
        self.assertEqual(huella(self.base), self.huella_antes)
        despues = set(os.listdir(self.tmp_takeout)) if os.path.isdir(self.tmp_takeout) else set()
        self.assertEqual(despues, self.temporales_antes)

    def test_la_lista_informa_el_tamano(self):
        reacciones = {r["carpeta"]: r for r in servidor.listar_reacciones(self.base)}
        esperado = sum(len(c) for rel, c in ARCHIVOS.items() if rel.startswith("MAO-I-01_uno/"))
        self.assertEqual(reacciones["MAO-I-01_uno"]["tamano"], esperado)


if __name__ == "__main__":
    unittest.main()
