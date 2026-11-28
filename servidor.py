#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
servidor.py

Etapa 2a: mini servidor local que muestra la lista de reacciones con buscador.

- Solo escucha en 127.0.0.1:8000: nadie de la red ni de internet puede entrar.
- SOLO LEE: no tiene ninguna función que escriba, mueva o borre archivos.
- No carga nada de internet ni envía datos a ningún lado.

Uso (terminal en la carpeta del proyecto):
    python servidor.py                    -> muestra Reacciones_prueba/
    python servidor.py Reacciones         -> muestra Reacciones/
    python servidor.py --abrir            -> además abre el navegador

Para detenerlo: Ctrl+C en la terminal (o cerrar la ventana).
"""

from __future__ import print_function, unicode_literals

import datetime
import io
import json
import os
import sys
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

import config
import validar_fichas as vf

HOST = config.HOST
PUERTO = config.PUERTO

RAIZ = os.path.dirname(os.path.realpath(__file__))
CARPETA_WEB = os.path.join(RAIZ, "web")

# Archivos de la página que se pueden pedir, y su tipo.
ARCHIVOS_WEB = {
    "index.html": "text/html; charset=utf-8",
    "app.js": "text/javascript; charset=utf-8",
    "estilo.css": "text/css; charset=utf-8",
}
# Imágenes de esquema que se pueden pedir de cada reacción (en orden de preferencia).
IMAGENES_ESQUEMA = ("esquema_skill.png", "esquema.png")


# --------------------------------------------------------------------------
# Lectura de las reacciones (reutiliza el validador)
# --------------------------------------------------------------------------

def texto(valor):
    """Convierte valores del YAML (fechas, números, None) en texto para la página."""
    if valor is None:
        return ""
    if isinstance(valor, (datetime.date, datetime.datetime)):
        return valor.isoformat()
    return str(valor)


def dentro_de(ruta, carpeta):
    """True si 'ruta' (ya resuelta) queda dentro de 'carpeta'."""
    ruta = os.path.normcase(os.path.realpath(ruta))
    carpeta = os.path.normcase(os.path.realpath(carpeta))
    return os.path.commonpath([ruta, carpeta]) == carpeta


def listar_reacciones(base):
    nombres = [n for n in sorted(os.listdir(base)) if os.path.isdir(os.path.join(base, n))]
    reportes = [vf.revisar_carpeta(base, n) for n in nombres]
    vf.marcar_repetidos(reportes)   # avisa códigos repetidos entre carpetas

    resultado = []
    for nombre, rep in zip(nombres, reportes):
        ruta = os.path.join(base, nombre)
        datos = vf.leer_ficha(ruta, vf.Reporte(nombre)) or {}
        producto = datos.get("producto_esperado")
        if not isinstance(producto, dict):
            producto = {}
        sinonimos = producto.get("sinonimos")
        if not isinstance(sinonimos, list):
            sinonimos = []
        imagen = next((img for img in IMAGENES_ESQUEMA
                       if os.path.isfile(os.path.join(ruta, img))), "")
        resultado.append({
            "carpeta": nombre,
            "codigo": texto(datos.get("codigo")),
            "nombre": texto(datos.get("nombre")),
            "fecha": texto(datos.get("fecha")),
            "producto": texto(producto.get("nombre")),
            "sinonimos": [texto(s) for s in sinonimos],
            "estado": texto(datos.get("estado")),
            "rendimiento": texto(datos.get("rendimiento")),
            "imagen": imagen,
            "errores": rep.errores,
            "avisos": rep.avisos,
        })
    return resultado


# --------------------------------------------------------------------------
# Servidor
# --------------------------------------------------------------------------

class Manejador(BaseHTTPRequestHandler):
    server_version = "VisualizadorReacciones"
    sys_version = ""

    def log_message(self, formato, *args):
        # Registro breve en la terminal: hora, pedido y resultado.
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), formato % args))

    # --- respuestas ---------------------------------------------------------

    def enviar(self, codigo, cuerpo, tipo):
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        # La página solo puede usar recursos de este mismo servidor.
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(cuerpo)

    def error_texto(self, codigo, mensaje):
        self.enviar(codigo, mensaje, "text/plain; charset=utf-8")

    def enviar_archivo(self, ruta, tipo):
        try:
            with io.open(ruta, "rb") as fh:
                contenido = fh.read()
        except (IOError, OSError):
            self.error_texto(404, "No encontrado.")
            return
        self.enviar(200, contenido, tipo)

    # --- pedidos ------------------------------------------------------------

    def do_GET(self):
        # Rechaza pedidos que no vengan dirigidos a este servidor local
        # (protege contra páginas maliciosas que intenten usarlo vía DNS).
        puerto = self.server.server_address[1]
        if self.headers.get("Host", "") not in ("127.0.0.1:%d" % puerto, "localhost:%d" % puerto):
            self.error_texto(403, "Acceso no permitido.")
            return

        partes = [p for p in unquote(urlparse(self.path).path).split("/") if p]

        if not partes:
            self.enviar_archivo(os.path.join(CARPETA_WEB, "index.html"), ARCHIVOS_WEB["index.html"])
        elif len(partes) == 2 and partes[0] == "web" and partes[1] in ARCHIVOS_WEB:
            self.enviar_archivo(os.path.join(CARPETA_WEB, partes[1]), ARCHIVOS_WEB[partes[1]])
        elif partes == ["api", "reacciones"]:
            datos = {"carpeta": os.path.basename(self.server.base),
                     "reacciones": listar_reacciones(self.server.base)}
            self.enviar(200, json.dumps(datos, ensure_ascii=False), "application/json; charset=utf-8")
        elif len(partes) == 3 and partes[0] == "datos":
            self.enviar_imagen(partes[1], partes[2])
        else:
            self.error_texto(404, "No encontrado.")

    def enviar_imagen(self, carpeta, archivo):
        # Solo imágenes de esquema, solo carpetas con nombre válido, siempre dentro de la base.
        if archivo not in IMAGENES_ESQUEMA or not vf.CARACTERES_CARPETA.match(carpeta):
            self.error_texto(403, "Acceso no permitido.")
            return
        ruta = os.path.join(self.server.base, carpeta, archivo)
        if not dentro_de(ruta, self.server.base):
            self.error_texto(403, "Acceso no permitido.")
            return
        self.enviar_archivo(ruta, "image/png")

    def do_POST(self):
        self.error_texto(405, "Este servidor es de solo lectura.")

    do_PUT = do_DELETE = do_PATCH = do_POST


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    abrir = "--abrir" in sys.argv[1:]
    nombre_base = args[0] if args else vf.CARPETA_POR_DEFECTO
    base = os.path.realpath(os.path.join(RAIZ, nombre_base))

    if not dentro_de(base, RAIZ):
        print("La carpeta de datos tiene que estar dentro del proyecto.")
        return 2
    if not os.path.isdir(base):
        print("No existe la carpeta '%s'." % nombre_base)
        return 2

    try:
        servidor = ThreadingHTTPServer((HOST, PUERTO), Manejador)
    except OSError as exc:
        print("No se pudo iniciar el servidor en %s:%d (%s)." % (HOST, PUERTO, exc))
        print("¿Ya hay otro servidor abierto? Cerralo e intentá de nuevo.")
        return 1
    servidor.base = base

    url = "http://%s:%d" % (HOST, PUERTO)
    print("=== Visualizador de reacciones ===")
    print("Mostrando: %s" % base)
    print("Abrí en el navegador: %s" % url)
    print("Para detenerlo: Ctrl+C o cerrar esta ventana.\n")
    if abrir:
        webbrowser.open(url)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        servidor.server_close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
