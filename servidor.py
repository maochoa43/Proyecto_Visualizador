#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
servidor.py

Mini servidor local: lista de reacciones con buscador (/) y página de
detalle de cada reacción (/reaccion?c=<carpeta>) con esquema, tablas y espectros.

- Solo escucha en 127.0.0.1:8000: nadie de la red ni de internet puede entrar.
- Lo único que escribe es AGREGAR archivos de espectros subidos desde la página
  (ver subidas.py): nunca reemplaza, mueve ni borra nada, ni toca ficha.yaml.
- Puede abrir en el Explorador de Windows la carpeta de una reacción, abrir un
  .mnova/.qgd con su programa (MestReNova/GCMSsolution) y abrir nueva.bat para
  cargar una reacción. Nada más: no ejecuta ningún otro archivo.
- Subir y abrir exigen una clave secreta que se genera al arrancar y solo
  conoce la página servida por este mismo servidor.
- No carga nada de internet ni envía datos a ningún lado.

Uso (terminal en la carpeta del proyecto):
    python servidor.py                    -> muestra Reacciones/
    python servidor.py otra_carpeta       -> muestra esa carpeta (dentro del proyecto)
    python servidor.py --abrir            -> además abre el navegador

Para detenerlo: Ctrl+C en la terminal (o cerrar la ventana).
"""

from __future__ import print_function, unicode_literals

import datetime
import hmac
import io
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, unquote, urlparse

import calculos
import config
import subidas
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
            "pendientes": pendientes(secciones_de(ruta)),
            "tamano": tamano_carpeta(ruta),
        })
    return resultado


def tamano_carpeta(ruta):
    """Bytes que ocupa una carpeta con todo su contenido."""
    total = 0
    for actual, _, archivos in os.walk(ruta):
        for nombre in archivos:
            try:
                total += os.path.getsize(os.path.join(actual, nombre))
            except OSError:
                pass
    return total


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


def resumen_seccion(ruta_reaccion, conf):
    """Archivos de una sección, agrupados por columna, y si está procesada.

    procesado = hay al menos una imagen/PDF (en secciones con columnas, en CADA
    columna). 'archivos' son los mostrables sin columna (en secciones con columnas,
    los que quedaron sueltos: "sin clasificar")."""
    ruta_sub = os.path.join(ruta_reaccion, conf["subcarpeta"])
    mostrables, otros = archivos_de_seccion(ruta_sub)
    nombres_columnas = [c for c, _ in conf["columnas"]]
    columnas = []
    for col, titulo in conf["columnas"]:
        propios = [a for a in mostrables if a["ruta"].startswith(col + "/")]
        columnas.append({"columna": col, "titulo": titulo, "archivos": propios,
                         "procesado": bool(propios),
                         "existe": os.path.isdir(os.path.join(ruta_sub, col))})
    sueltos = [a for a in mostrables if a["ruta"].split("/")[0] not in nombres_columnas
               or "/" not in a["ruta"]]
    otros = [o for o in otros if o.rstrip("/") not in nombres_columnas]
    procesado = all(c["procesado"] for c in columnas) if columnas else bool(mostrables)
    return {"subcarpeta": conf["subcarpeta"], "titulo": conf["titulo"],
            "requiere_imagen": conf["requiere_imagen"], "existe": os.path.isdir(ruta_sub),
            "procesado": procesado, "columnas": columnas, "archivos": sueltos, "otros": otros}


def pendientes(secciones):
    """Etiquetas de lo que falta exportar: ['RMN', 'CG-MS (espectro de masas)', ...]."""
    faltan = []
    for s in secciones:
        if not s["requiere_imagen"] or s["procesado"]:
            continue
        sin = [c["titulo"].lower() for c in s["columnas"] if not c["procesado"]]
        if s["columnas"] and len(sin) < len(s["columnas"]):
            faltan.append("%s (%s)" % (s["titulo"], ", ".join(sin)))
        else:
            faltan.append(s["titulo"])
    return faltan


def secciones_de(ruta_reaccion):
    return [resumen_seccion(ruta_reaccion, conf) for conf in config.SECCIONES_ARCHIVOS]


def detalle_reaccion(base, carpeta):
    """Todo lo que muestra la página de detalle, o None si la reacción no existe."""
    ruta = carpeta_reaccion(base, carpeta)
    if ruta is None:
        return None
    resumen = next((r for r in listar_reacciones(base) if r["carpeta"] == carpeta), None)
    datos = vf.leer_ficha(ruta, vf.Reporte(carpeta)) or {}
    secciones = secciones_de(ruta)
    return {
        "carpeta": carpeta,
        "ruta": ruta,
        "extensiones_subida": sorted(config.EXTENSIONES_SUBIDA),
        "abrir_con": dict(config.ABRIR_CON),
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

    def enviar_json(self, datos, codigo=200):
        self.enviar(codigo, json.dumps(datos, ensure_ascii=False), "application/json; charset=utf-8")

    def enviar_pagina(self, nombre):
        """Entrega una página HTML con la clave secreta de esta sesión incrustada."""
        try:
            with io.open(os.path.join(CARPETA_WEB, nombre), "r", encoding="utf-8") as fh:
                html = fh.read()
        except (IOError, OSError):
            self.error_texto(404, "No encontrado.")
            return
        html = html.replace("{{TOKEN}}", getattr(self.server, "token", ""))
        self.enviar(200, html, ARCHIVOS_WEB[nombre])

    def es_pedido_local(self):
        """Rechaza pedidos que no vengan dirigidos a este servidor local
        (protege contra páginas maliciosas que intenten usarlo vía DNS)."""
        puerto = self.server.server_address[1]
        if self.headers.get("Host", "") not in ("127.0.0.1:%d" % puerto, "localhost:%d" % puerto):
            self.error_texto(403, "Acceso no permitido.")
            return False
        return True

    def es_pedido_autorizado(self, token_recibido=None):
        """Para acciones (subir, abrir, takeout): local, desde esta misma página y con la clave.
        token_recibido: si es None se toma del encabezado X-Token."""
        if not self.es_pedido_local():
            return False
        puerto = self.server.server_address[1]
        origen = self.headers.get("Origin")
        if origen is not None and origen not in ("http://127.0.0.1:%d" % puerto,
                                                  "http://localhost:%d" % puerto):
            self.enviar_json({"ok": False, "motivo": "Pedido desde otra página: rechazado."}, 403)
            return False
        if token_recibido is None:
            token_recibido = self.headers.get("X-Token", "")
        token = getattr(self.server, "token", "")
        if not token or not hmac.compare_digest(token_recibido, token):
            self.enviar_json({"ok": False, "motivo": "Clave de sesión incorrecta. Recargá la página."}, 403)
            return False
        return True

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
        if not self.es_pedido_local():
            return

        direccion = urlparse(self.path)
        partes = [p for p in unquote(direccion.path).split("/") if p]
        consulta = parse_qs(direccion.query)

        if not partes:
            self.enviar_pagina("index.html")
        elif partes == ["reaccion"]:
            self.enviar_pagina("detalle.html")
        elif len(partes) == 2 and partes[0] == "web" and partes[1] in ARCHIVOS_WEB:
            if partes[1].endswith(".html"):
                self.enviar_pagina(partes[1])
            else:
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

    # --- acciones (POST) -----------------------------------------------------

    def do_POST(self):
        direccion = urlparse(self.path)
        partes = [p for p in unquote(direccion.path).split("/") if p]
        if partes == ["api", "takeout"]:
            self.takeout()              # formulario: la clave viaja dentro del formulario
            return
        if not self.es_pedido_autorizado():
            return
        consulta = parse_qs(direccion.query)
        carpeta = (consulta.get("c") or [""])[0]
        seccion = (consulta.get("s") or [""])[0]
        columna = (consulta.get("col") or [""])[0]
        if partes == ["api", "subir"]:
            self.subir_archivo(carpeta, seccion, columna)
        elif partes == ["api", "abrir-carpeta"]:
            self.abrir_carpeta(carpeta, seccion)
        elif partes == ["api", "abrir-archivo"]:
            self.abrir_archivo(carpeta, seccion, (consulta.get("r") or [""])[0])
        elif partes == ["api", "nueva-reaccion"]:
            self.nueva_reaccion()
        else:
            self.enviar_json({"ok": False, "motivo": "Acción desconocida."}, 404)

    def subir_archivo(self, carpeta, seccion, columna=""):
        """Agrega un archivo de espectros a una reacción existente (ver subidas.py)."""
        nombre_original = unquote(self.headers.get("X-Nombre", ""))
        try:
            if self.headers.get("Content-Type", "").split(";")[0].strip() != "application/octet-stream":
                raise subidas.Rechazo("Formato de envío incorrecto.")
            ruta_reaccion = carpeta_reaccion(self.server.base, carpeta)
            if ruta_reaccion is None or not os.path.isfile(os.path.join(ruta_reaccion, "ficha.yaml")):
                self.enviar_json({"ok": False, "motivo": "No existe la reacción '%s'." % carpeta}, 404)
                return
            base, ext = subidas.separar_nombre(nombre_original)
            destino = subidas.subcarpeta_destino(ext, seccion, columna)
            try:
                largo = int(self.headers.get("Content-Length", ""))
            except ValueError:
                raise subidas.Rechazo("Falta el tamaño del archivo.")
            if largo <= 0:
                raise subidas.Rechazo("El archivo está vacío.")
            if largo > subidas.TAMANO_MAXIMO:
                self.close_connection = True       # no se lee el resto del envío
                self.enviar_json({"ok": False, "motivo": "El archivo supera el máximo de %d MB."
                                  % config.TAMANO_MAXIMO_MB}, 413)
                return
            inicio = self.rfile.read(min(largo, subidas.BYTES_A_REVISAR))
            subidas.revisar_contenido(ext, inicio)
            carpeta_destino = os.path.join(ruta_reaccion, *destino.split("/"))
            if not dentro_de(carpeta_destino, ruta_reaccion):
                raise subidas.Rechazo("Destino no permitido.")
            ruta = subidas.guardar(carpeta_destino, subidas.nombre_seguro(base, ext),
                                   inicio, self.rfile.read, largo)
        except subidas.Rechazo as exc:
            self.close_connection = True
            sys.stderr.write("  Subida RECHAZADA (%s / %s): %s\n" % (carpeta, nombre_original, exc))
            self.enviar_json({"ok": False, "motivo": str(exc)}, 400)
            return
        except OSError as exc:
            self.close_connection = True
            self.enviar_json({"ok": False, "motivo": "No se pudo guardar: %s" % exc}, 500)
            return
        guardado = os.path.relpath(ruta, ruta_reaccion).replace(os.sep, "/")
        sys.stderr.write("  Subida GUARDADA: %s/%s\n" % (carpeta, guardado))
        respuesta = {"ok": True, "guardado_como": guardado}
        pedido = seccion + ("/" + columna if columna else "")
        if destino != pedido:
            respuesta["aviso"] = "Los archivos %s se guardan siempre en %s/." % (ext, destino)
        self.enviar_json(respuesta)

    def abrir_carpeta(self, carpeta, seccion):
        """Abre en el Explorador la carpeta de la reacción o una de sus subcarpetas.
        Solo carpetas: nunca abre ni ejecuta archivos."""
        ruta_reaccion = carpeta_reaccion(self.server.base, carpeta)
        if ruta_reaccion is None:
            self.enviar_json({"ok": False, "motivo": "No existe la reacción '%s'." % carpeta}, 404)
            return
        ruta = ruta_reaccion
        if seccion:
            if seccion not in config.SUBCARPETAS:
                self.enviar_json({"ok": False, "motivo": "La sección '%s' no existe." % seccion}, 400)
                return
            ruta = os.path.join(ruta_reaccion, seccion)
        if not dentro_de(ruta, ruta_reaccion) or not os.path.isdir(ruta):
            self.enviar_json({"ok": False, "motivo": "La carpeta todavía no existe."}, 404)
            return
        try:
            abrir_en_explorador(ruta)
        except OSError as exc:
            self.enviar_json({"ok": False, "motivo": "No se pudo abrir: %s" % exc}, 500)
            return
        self.enviar_json({"ok": True})

    def abrir_archivo(self, carpeta, seccion, ruta_relativa):
        """Abre un .mnova / .qgd de la reacción con su programa (MestReNova, GCMSsolution).
        Solo extensiones de config.ABRIR_CON y solo si el contenido tiene la firma real."""
        ruta_reaccion = carpeta_reaccion(self.server.base, carpeta)
        if ruta_reaccion is None:
            self.enviar_json({"ok": False, "motivo": "No existe la reacción '%s'." % carpeta}, 404)
            return
        partes = ruta_relativa.split("/")
        if (seccion not in config.SUBCARPETAS
                or any(p in ("", ".", "..") or "\\" in p or ":" in p for p in partes)):
            self.enviar_json({"ok": False, "motivo": "Archivo no permitido."}, 400)
            return
        ext = os.path.splitext(partes[-1])[1].lower()
        if ext not in config.ABRIR_CON:
            self.enviar_json({"ok": False, "motivo": "Solo se pueden abrir archivos %s."
                              % ", ".join(sorted(config.ABRIR_CON))}, 400)
            return
        ruta_sub = os.path.join(ruta_reaccion, seccion)
        ruta = os.path.join(ruta_sub, *partes)
        if not dentro_de(ruta, ruta_sub) or not os.path.isfile(ruta):
            self.enviar_json({"ok": False, "motivo": "No se encontró el archivo."}, 404)
            return
        with io.open(ruta, "rb") as fh:
            inicio = fh.read(64)
        if not inicio.startswith(config.FIRMAS.get(ext, (b"",))):
            self.enviar_json({"ok": False, "motivo": "El archivo no parece un %s real; no se abre." % ext}, 400)
            return
        try:
            abrir_con_programa(ruta)
        except OSError:
            programa = config.ABRIR_CON[ext]
            self.enviar_json({"ok": False, "motivo": (
                "Windows no pudo abrirlo. Si no tiene programa asignado para %s: clic derecho en "
                "un archivo %s → Abrir con → %s → marcar 'usar siempre'." % (ext, ext, programa))}, 500)
            return
        sys.stderr.write("  Abierto con %s: %s/%s/%s\n" % (config.ABRIR_CON[ext], carpeta, seccion, ruta_relativa))
        self.enviar_json({"ok": True})

    def nueva_reaccion(self):
        """Abre nueva.bat (siempre el mismo, sin parámetros) en una ventana nueva."""
        try:
            lanzar_nueva_reaccion()
        except OSError as exc:
            self.enviar_json({"ok": False, "motivo": "No se pudo abrir nueva.bat: %s" % exc}, 500)
            return
        sys.stderr.write("  Abierto nueva.bat para cargar una reacción.\n")
        self.enviar_json({"ok": True})

    def takeout(self):
        """Respaldo: arma un .zip con las reacciones elegidas y lo manda como descarga.
        SOLO LEE las reacciones. El zip se arma en un temporal que se borra al terminar."""
        try:
            largo = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            largo = 0
        if largo <= 0 or largo > 1024 * 1024:
            self.close_connection = True
            self.error_texto(400, "Pedido de takeout inválido.")
            return
        campos = parse_qs(self.rfile.read(largo).decode("utf-8", "replace"))
        if not self.es_pedido_autorizado((campos.get("token") or [""])[0]):
            return
        carpetas = list(dict.fromkeys(campos.get("c") or []))   # sin repetidas, en orden
        incluir_base = (campos.get("base") or [""])[0] == "1"
        if not carpetas:
            self.error_texto(400, "No elegiste ninguna reacción para el takeout.")
            return
        rutas = []
        for carpeta in carpetas:
            ruta = carpeta_reaccion(self.server.base, carpeta)
            if ruta is None:
                self.error_texto(400, "La reacción '%s' no existe; takeout cancelado." % carpeta)
                return
            rutas.append((carpeta, ruta))

        momento = datetime.datetime.now()
        nombre_zip = "takeout_%s_%s.zip" % (os.path.basename(self.server.base),
                                            momento.strftime("%Y-%m-%d_%H%M"))
        carpeta_tmp = os.path.join(RAIZ, "_takeout_tmp")
        os.makedirs(carpeta_tmp, exist_ok=True)
        descriptor, ruta_zip = tempfile.mkstemp(suffix=".zip", dir=carpeta_tmp)
        os.close(descriptor)
        try:
            armar_zip(ruta_zip, rutas, incluir_base, self.server.base, momento)
            tamano = os.path.getsize(ruta_zip)
            self.send_response(200)
            self.send_header("Content-Type", "application/zip")
            self.send_header("Content-Length", str(tamano))
            self.send_header("Content-Disposition", "attachment; filename=\"%s\"" % nombre_zip)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            with io.open(ruta_zip, "rb") as fh:
                shutil.copyfileobj(fh, self.wfile, 1024 * 1024)
            sys.stderr.write("  Takeout: %d reacciones (%d bytes)\n" % (len(rutas), tamano))
        finally:
            try:
                os.remove(ruta_zip)        # solo el temporal que se acaba de crear
            except OSError:
                pass

    def no_permitido(self):
        self.error_texto(405, "Operación no permitida.")

    do_PUT = do_DELETE = do_PATCH = no_permitido


RUTA_NUEVA_BAT = os.path.join(RAIZ, "nueva.bat")
ARCHIVOS_BASE = ("database.csv", "abreviaturas.csv")


def armar_zip(ruta_zip, rutas, incluir_base, base, momento):
    """Escribe el .zip del takeout: una carpeta por reacción (+ base de reactivos)."""
    with zipfile.ZipFile(ruta_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for carpeta, ruta in rutas:
            for actual, carpetas, archivos in os.walk(ruta):
                carpetas.sort()
                for nombre in sorted(archivos):
                    completo = os.path.join(actual, nombre)
                    relativo = os.path.relpath(completo, ruta).replace(os.sep, "/")
                    zf.write(completo, carpeta + "/" + relativo)
        if incluir_base:
            for nombre in ARCHIVOS_BASE:
                completo = os.path.join(RAIZ, nombre)
                if os.path.isfile(completo):
                    zf.write(completo, "base_de_reactivos/" + nombre)
        nota = ["Takeout del Visualizador de reacciones",
                "Fecha: %s" % momento.strftime("%Y-%m-%d %H:%M"),
                "Carpeta de datos: %s" % os.path.basename(base),
                "Reacciones (%d):" % len(rutas)] + ["  - " + c for c, _ in rutas]
        if incluir_base:
            nota.append("Incluye base de reactivos: " + ", ".join(ARCHIVOS_BASE))
        zf.writestr("takeout.txt", "\r\n".join(nota) + "\r\n")


def abrir_en_explorador(ruta):
    """Abre una CARPETA en el Explorador de Windows."""
    if not os.path.isdir(ruta):
        raise OSError("no es una carpeta")
    os.startfile(ruta)   # en Windows, una carpeta se abre en el Explorador


def abrir_con_programa(ruta):
    """Abre un archivo .mnova/.qgd con el programa que Windows tiene asociado."""
    if not os.path.isfile(ruta) or os.path.splitext(ruta)[1].lower() not in config.ABRIR_CON:
        raise OSError("archivo no permitido")
    os.startfile(ruta)


def lanzar_nueva_reaccion():
    """Abre nueva.bat del proyecto en una ventana de terminal nueva."""
    subprocess.Popen(["cmd.exe", "/c", RUTA_NUEVA_BAT], cwd=RAIZ,
                     creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    abrir = "--abrir" in sys.argv[1:]
    nombre_base = args[0] if args else vf.CARPETA_POR_DEFECTO
    base = os.path.realpath(os.path.join(RAIZ, nombre_base))

    if not dentro_de(base, RAIZ):
        print("La carpeta de datos tiene que estar dentro del proyecto.")
        return 2
    if not os.path.isdir(base):
        if args:                         # carpeta pedida a mano que no existe
            print("No existe la carpeta '%s'." % nombre_base)
            return 2
        os.makedirs(base)                # primera vez: Reacciones/ vacía
        print("Se creó la carpeta de datos vacía: %s" % base)

    try:
        servidor = ThreadingHTTPServer((HOST, PUERTO), Manejador)
    except OSError as exc:
        print("No se pudo iniciar el servidor en %s:%d (%s)." % (HOST, PUERTO, exc))
        print("¿Ya hay otro servidor abierto? Cerralo e intentá de nuevo.")
        return 1
    servidor.base = base
    servidor.token = secrets.token_urlsafe(32)   # clave de esta sesión, para subir/abrir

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
