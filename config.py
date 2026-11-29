# -*- coding: utf-8 -*-
"""
config.py

Configuración del proyecto en un solo lugar. Si algo de esto cambia
(por ejemplo, las iniciales del código), se cambia acá y lo toman todos
los programas: nueva_reaccion.py, validar_fichas.py y servidor.py.
"""

import re

# Código de reacción: INICIALES-CUADERNO(romano)-NÚMERO(2 dígitos). Ej.: MAO-I-01
INICIALES = "MAO"
PATRON_CODIGO = re.escape(INICIALES) + r"-([IVXLCDM]+)-(\d{2})"
EJEMPLO_CODIGO = INICIALES + "-I-01"


def formato_codigo(romano, numero):
    """('I', 3) -> 'MAO-I-03'."""
    return "%s-%s-%02d" % (INICIALES, romano, numero)


# Carpetas de datos (dentro del proyecto).
CARPETA_PRUEBAS = "Reacciones_prueba"
CARPETA_REAL = "Reacciones"

# Tipos de archivo de cada reacción (secciones de la página de detalle).
# - subcarpeta: carpeta dentro de la reacción.
# - titulo: lo que se ve en la página.
# - requiere_imagen: si no hay PNG/JPG/PDF, se avisa "No procesado".
# - columnas: (carpeta interna, título). Cada columna tiene su botón de subida y
#   guarda en <subcarpeta>/<columna>/. Lista vacía = una sola columna.
# PARA AGREGAR UN TIPO NUEVO (ej. IR): sumar un diccionario más. La página muestra
# su sección y nueva_reaccion.py crea la subcarpeta en las reacciones nuevas.
SECCIONES_ARCHIVOS = (
    {"subcarpeta": "RMN", "titulo": "RMN", "requiere_imagen": True, "columnas": []},
    {"subcarpeta": "CGMS", "titulo": "CG-MS", "requiere_imagen": True,
     "columnas": [("cromatograma", "Cromatograma"), ("espectro_masas", "Espectro de masas")]},
    {"subcarpeta": "otros", "titulo": "Otros", "requiere_imagen": False, "columnas": []},
)
SUBCARPETAS = tuple(s["subcarpeta"] for s in SECCIONES_ARCHIVOS)


def seccion(subcarpeta):
    """Configuración de una sección por su subcarpeta, o None."""
    return next((s for s in SECCIONES_ARCHIVOS if s["subcarpeta"] == subcarpeta), None)


def columnas_de(subcarpeta):
    """Nombres de carpeta de las columnas de una sección ([] si no tiene)."""
    s = seccion(subcarpeta)
    return [c for c, _ in s["columnas"]] if s else []

# Archivos que la página de detalle puede mostrar.
EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg")
EXTENSIONES_PDF = (".pdf",)
MAX_ARCHIVOS_POR_SECCION = 100

# Subida de archivos desde la página: extensión -> subcarpeta fija
# (None = se guarda en la sección desde donde se sube).
EXTENSIONES_SUBIDA = {
    ".mnova": "RMN",
    ".qgd": "CGMS",
    ".pdf": None,
    ".png": None,
}
# Firma (primeros bytes) que debe tener cada tipo de archivo para aceptarlo.
FIRMAS = {
    ".pdf": (b"%PDF-",),
    ".png": (b"\x89PNG\r\n\x1a\n",),
    ".mnova": (b"Mestrelab Research",),
    ".qgd": (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1",),
}
TAMANO_MAXIMO_MB = 200

# Archivos que se pueden abrir con su programa desde la página (texto del botón).
# Windows usa el programa asociado a la extensión (como un doble clic).
ABRIR_CON = {
    ".mnova": "MestReNova",
    ".qgd": "GCMSsolution",
}

# Valores permitidos en la ficha.
ATMOSFERAS = ("aire", "N2", "Ar", "CO2", "O2")
ATMOSFERA_POR_DEFECTO = "aire"
ESTADOS = ("planificada", "en curso", "completada", "fallida")
ESTADO_POR_DEFECTO = "en curso"

# Servidor local: solo esta PC.
HOST = "127.0.0.1"
PUERTO = 8000
