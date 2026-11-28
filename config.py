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

# Tipos de archivo de cada reacción: (subcarpeta, título en la página).
# PARA AGREGAR UN TIPO NUEVO (ej. IR): sumar ("IR", "IR"). La página de detalle
# muestra su sección y nueva_reaccion.py crea la subcarpeta en las reacciones nuevas.
SECCIONES_ARCHIVOS = (
    ("RMN", "RMN"),
    ("CGMS", "CG-MS"),
    ("otros", "Otros"),
)
SUBCARPETAS = tuple(sub for sub, _ in SECCIONES_ARCHIVOS)

# Archivos que la página de detalle puede mostrar.
EXTENSIONES_IMAGEN = (".png", ".jpg", ".jpeg")
EXTENSIONES_PDF = (".pdf",)
MAX_ARCHIVOS_POR_SECCION = 100

# Valores permitidos en la ficha.
ATMOSFERAS = ("aire", "N2", "Ar", "CO2", "O2")
ATMOSFERA_POR_DEFECTO = "aire"
ESTADOS = ("planificada", "en curso", "completada", "fallida")
ESTADO_POR_DEFECTO = "en curso"

# Servidor local: solo esta PC.
HOST = "127.0.0.1"
PUERTO = 8000
