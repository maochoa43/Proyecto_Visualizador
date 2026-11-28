#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
servidor.py

Mini servidor local: lista de reacciones con buscador (/) y página de
detalle de cada reacción (/reaccion?c=<carpeta>) con esquema, tablas y espectros.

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
from urllib.parse import parse_qs, quote, unquote, urlparse

import calculos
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
    "detalle.html": "text/html; charset=utf-8",
    "detalle.js": "text/javascript; charset=utf-8",
}
# Imágenes de esquema que se pueden pedir de cada reacción (en orden de preferencia).
IMAGENES_ESQUEMA = ("esquema_skill.png", "esquema.png")

# Tipos de los archivos de espectros que se pueden mostrar.
TIPOS_ARCHIVO = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
                 ".pdf": "application/pdf"}
MOSTRABLES = tuple(config.EXTENSIONES_IMAGEN) + tuple(config.EXTENSIONES_PDF)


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


def a_json(valor):
    """Convierte lo leído del YAML en algo que se pueda mandar como JSON."""
    if isinstance(valor, dict):
        return {str(k): a_json(v) for k, v in valor.items()}
    if isinstance(valor, list):
        return [a_json(v) for v in valor]
    if isinstance(valor, (datetime.date, datetime.datetime)):
        return valor.isoformat()
    if valor is None or isinstance(valor, (bool, int, float, str)):
        return valor
    return str(valor)


def carpeta_reaccion(base, carpeta):
    """Ruta de la carpeta de una reacción existente, o None si el nombre no es válido."""
    if not carpeta or not vf.CARACTERES_CARPETA.match(carpeta):
        return None
    ruta = os.path.join(base, carpeta)
    if not os.path.isdir(ruta) or not dentro_de(ruta, base):
        return None
    return ruta


def archivos_de_seccion(ruta_sub):
    """(mostrables, otros) de una subcarpeta de espectros.

    mostrables: imágenes y PDF (se buscan también en carpetas internas).
    otros: lo que hay en el primer nivel y no se puede mostrar (.mnova, .qgd,
    carpetas crudas de Bruker...)."""
    mostrables, otros = [], []
    if not os.path.isdir(ruta_sub):
        return mostrables, otros
    for actual, carpetas, archivos in os.walk(ruta_sub):
        carpetas.sort()
        for nombre in sorted(archivos):
            if os.path.splitext(nombre)[1].lower() in MOSTRABLES:
                relativo = os.path.relpath(os.path.join(actual, nombre), ruta_sub).replace(os.sep, "/")
                tipo = "pdf" if nombre.lower().endswith(tuple(config.EXTENSIONES_PDF)) else "imagen"
                mostrables.append({"ruta": relativo, "tipo": tipo})
        if len(mostrables) >= config.MAX_ARCHIVOS_POR_SECCION:
            break
    for nombre in sorted(os.listdir(ruta_sub)):
        ruta = os.path.join(ruta_sub, nombre)
        if os.path.isdir(ruta):
            otros.append(nombre + "/")
        elif os.path.splitext(nombre)[1].lower() not in MOSTRABLES:
            otros.append(nombre)
    return mostrables[:config.MAX_ARCHIVOS_POR_SECCION], otros


def detalle_reaccion(base, carpeta):
    """Todo lo que muestra la página de detalle, o None si la reacción no existe."""
    ruta = carpeta_reaccion(base, carpeta)
    if ruta is None:
        return None
    resumen = next((r for r in listar_reacciones(base) if r["carpeta"] == carpeta), None)
    datos = vf.leer_ficha(ruta, vf.Reporte(carpeta)) or {}
    secciones = []
    for sub, titulo in config.SECCIONES_ARCHIVOS:
        mostrables, otros = archivos_de_seccion(os.path.join(ruta, sub))
        secciones.append({"subcarpeta": sub, "titulo": titulo,
                          "archivos": mostrables, "otros": otros})
    return {
        "carpeta": carpeta,
        "ficha": a_json(datos),
        "calculo": calculos.estequiometria(datos),
        "imagen": resumen["imagen"] if resumen else "",
        "errores": resumen["errores"] if resumen else [],
        "avisos": resumen["avisos"] if resumen else [],
        "secciones": secciones,
    }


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

    def enviar(self, codigo, cuerpo, tipo, extra=None):
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        # La página solo puede usar recursos de este mismo servidor; los PDF se
        # pueden incrustar solo en páginas de este servidor (frame-src/ancestors).
        self.send_header("Content-Security-Policy",
                         "default-src 'self'; img-src 'self'; object-src 'none'; "
                         "frame-src 'self'; base-uri 'none'; frame-ancestors 'self'")
        for clave, valor in (extra or {}).items():
            self.send_header(clave, valor)
        self.end_headers()
        self.wfile.write(cuerpo)

    def enviar_json(self, datos):
        self.enviar(200, json.dumps(datos, ensure_ascii=False), "application/json; charset=utf-8")

    def error_texto(self, codigo, mensaje):
        self.enviar(codigo, mensaje, "text/plain; charset=utf-8")

    def enviar_archivo(self, ruta, tipo, extra=None):
        try:
            with io.open(ruta, "rb") as fh:
                contenido = fh.read()
        except (IOError, OSError):
            self.error_texto(404, "No encontrado.")
            return
        self.enviar(200, contenido, tipo, extra)

    # --- pedidos ------------------------------------------------------------

    def do_GET(self):
        # Rechaza pedidos que no vengan dirigidos a este servidor local
        # (protege contra páginas maliciosas que intenten usarlo vía DNS).
        puerto = self.server.server_address[1]
        if self.headers.get("Host", "") not in ("127.0.0.1:%d" % puerto, "localhost:%d" % puerto):
            self.error_texto(403, "Acceso no permitido.")
            return

        direccion = urlparse(self.path)
        partes = [p for p in unquote(direccion.path).split("/") if p]
        consulta = parse_qs(direccion.query)

        if not partes:
            self.enviar_archivo(os.path.join(CARPETA_WEB, "index.html"), ARCHIVOS_WEB["index.html"])
        elif partes == ["reaccion"]:
            self.enviar_archivo(os.path.join(CARPETA_WEB, "detalle.html"), ARCHIVOS_WEB["detalle.html"])
        elif len(partes) == 2 and partes[0] == "web" and partes[1] in ARCHIVOS_WEB:
            self.enviar_archivo(os.path.join(CARPETA_WEB, partes[1]), ARCHIVOS_WEB[partes[1]])
        elif partes == ["api", "reacciones"]:
            self.enviar_json({"carpeta": os.path.basename(self.server.base),
                              "reacciones": listar_reacciones(self.server.base)})
        elif partes == ["api", "reaccion"]:
            carpeta = (consulta.get("c") or [""])[0]
            detalle = detalle_reaccion(self.server.base, carpeta)
            if detalle is None:
                self.error_texto(404, "No existe la reacción '%s'." % carpeta)
            else:
                self.enviar_json(detalle)
        elif len(partes) == 3 and partes[0] == "datos":
            self.enviar_imagen(partes[1], partes[2])
        elif len(partes) >= 4 and partes[0] == "archivo":
            self.enviar_espectro(partes[1], partes[2], partes[3:])
        else:
            self.error_texto(404, "No encontrado.")

    def enviar_espectro(self, carpeta, subcarpeta, resto):
        """Entrega una imagen o PDF de una subcarpeta de espectros de la reacción."""
        ruta_reaccion = carpeta_reaccion(self.server.base, carpeta)
        extension = os.path.splitext(resto[-1])[1].lower()
        if (ruta_reaccion is None or subcarpeta not in config.SUBCARPETAS
                or extension not in MOSTRABLES
                or any(p in (".", "..") or "\\" in p or ":" in p for p in resto)):
            self.error_texto(403, "Acceso no permitido.")
            return
        ruta_sub = os.path.join(ruta_reaccion, subcarpeta)
        ruta = os.path.join(ruta_sub, *resto)
        if not dentro_de(ruta, ruta_sub) or not os.path.isfile(ruta):
            self.error_texto(404, "No encontrado.")
            return
        self.enviar_archivo(ruta, TIPOS_ARCHIVO[extension], {
            "Content-Disposition": "inline; filename*=UTF-8''" + quote(resto[-1])})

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
