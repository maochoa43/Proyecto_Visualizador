# -*- coding: utf-8 -*-
"""
subidas.py

Reglas para subir archivos de espectros a una reacción (las usa servidor.py).

- Solo extensiones de config.EXTENSIONES_SUBIDA (.mnova, .qgd, .pdf, .png).
- El contenido debe empezar con la firma de su tipo (config.FIRMAS) y no
  puede parecer un programa o un script.
- Solo AGREGA: nunca reemplaza un archivo existente (si el nombre ya está, se
  usa _2, _3...) y nunca borra nada, salvo el archivo a medio copiar que
  esta misma función acaba de crear si la copia falla.
"""

import os
import re
import unicodedata

import config

TAMANO_MAXIMO = config.TAMANO_MAXIMO_MB * 1024 * 1024
TAMANO_BLOQUE = 1024 * 1024          # se copia de a 1 MB
BYTES_A_REVISAR = 4096               # inicio del archivo que se revisa

# Extensiones peligrosas que no pueden aparecer "escondidas" antes de la final
# (ej. informe.exe.pdf).
EXTENSIONES_PELIGROSAS = {
    "exe", "bat", "cmd", "com", "ps1", "vbs", "vbe", "js", "jse", "wsf", "msi",
    "dll", "scr", "lnk", "hta", "jar", "cpl", "reg", "pif", "sh",
}
# Inicios que delatan un programa o un script.
INICIOS_EJECUTABLES = (b"MZ", b"\x7fELF", b"#!")
MARCAS_SCRIPT = (b"<script", b"@echo", b"<?php")


class Rechazo(Exception):
    """La subida no cumple una regla; el mensaje explica cuál, en castellano."""


def separar_nombre(nombre):
    """Valida el nombre original y devuelve (base, extension_en_minusculas)."""
    nombre = (nombre or "").strip()
    if not nombre or any(c in nombre for c in "/\\:") or nombre in (".", ".."):
        raise Rechazo("El nombre del archivo no es válido.")
    base, ext = os.path.splitext(nombre)
    ext = ext.lower()
    if ext not in config.EXTENSIONES_SUBIDA:
        raise Rechazo("Tipo de archivo no permitido (%s). Permitidos: %s."
                      % (ext or "sin extensión", ", ".join(sorted(config.EXTENSIONES_SUBIDA))))
    escondidas = {p.lower() for p in base.split(".")[1:]}
    if escondidas & EXTENSIONES_PELIGROSAS:
        raise Rechazo("El nombre tiene una extensión escondida sospechosa (%s)." % nombre)
    return base, ext


def nombre_seguro(base, ext):
    """'Espectro 1H (día 2)' + '.pdf' -> 'Espectro_1H_dia_2.pdf'."""
    texto = unicodedata.normalize("NFKD", base)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^A-Za-z0-9_-]+", "_", texto).strip("_-")
    return (texto or "archivo") + ext


def subcarpeta_destino(ext, seccion, columna=""):
    """Carpeta (relativa a la reacción, con '/') donde se guarda el archivo.

    - .mnova -> RMN y .qgd -> CGMS siempre (datos crudos, en la raíz de la sección).
    - .pdf/.png -> la sección elegida; si la sección tiene columnas (ej. CG-MS:
      cromatograma / espectro de masas), hay que indicar una columna válida.
    """
    if seccion not in config.SUBCARPETAS:
        raise Rechazo("La sección '%s' no existe." % seccion)
    fija = config.EXTENSIONES_SUBIDA.get(ext)
    if fija:
        return fija
    columnas = config.columnas_de(seccion)
    if columnas:
        if columna not in columnas:
            raise Rechazo("Elegí en qué columna va el archivo (%s)." % ", ".join(columnas))
        return seccion + "/" + columna
    if columna:
        raise Rechazo("La sección '%s' no tiene columnas." % seccion)
    return seccion


def revisar_contenido(ext, inicio):
    """Rechaza si el inicio del archivo no tiene la firma de su tipo o parece un programa."""
    if inicio.startswith(INICIOS_EJECUTABLES):
        raise Rechazo("El contenido parece un programa, no un archivo de datos.")
    if any(marca in inicio[:1024].lower() for marca in MARCAS_SCRIPT):
        raise Rechazo("El contenido parece un script, no un archivo de datos.")
    firmas = config.FIRMAS.get(ext, ())
    if firmas and not inicio.startswith(firmas):
        raise Rechazo("El contenido no corresponde a un archivo %s." % ext)


def _crear_sin_reemplazar(carpeta, nombre):
    """Crea el archivo nuevo (nombre, nombre_2, ...) y devuelve (descriptor, ruta)."""
    base, ext = os.path.splitext(nombre)
    banderas = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    for n in range(1, 1000):
        candidato = nombre if n == 1 else "%s_%d%s" % (base, n, ext)
        ruta = os.path.join(carpeta, candidato)
        try:
            return os.open(ruta, banderas, 0o666), ruta
        except FileExistsError:
            continue
    raise Rechazo("Hay demasiados archivos con ese nombre.")


def guardar(carpeta_destino, nombre, inicio, leer_resto, largo_total):
    """Guarda el archivo sin reemplazar ninguno; devuelve la ruta final.

    inicio: primeros bytes ya leídos (y revisados).
    leer_resto(n): devuelve hasta n bytes más del archivo.
    largo_total: tamaño anunciado; si llegan menos bytes, se borra lo copiado.
    """
    os.makedirs(carpeta_destino, exist_ok=True)
    descriptor, ruta = _crear_sin_reemplazar(carpeta_destino, nombre)
    copiados = 0
    try:
        with os.fdopen(descriptor, "wb") as fh:
            fh.write(inicio)
            copiados = len(inicio)
            while copiados < largo_total:
                bloque = leer_resto(min(TAMANO_BLOQUE, largo_total - copiados))
                if not bloque:
                    break
                fh.write(bloque)
                copiados += len(bloque)
        if copiados != largo_total:
            raise Rechazo("La subida se cortó antes de terminar.")
    except BaseException:
        # Solo se borra el archivo que esta función acaba de crear.
        try:
            os.remove(ruta)
        except OSError:
            pass
        raise
    return ruta
