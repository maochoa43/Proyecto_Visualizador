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

# Subcarpetas que tiene cada reacción.
SUBCARPETAS = ("RMN", "CGMS", "otros")

# Valores permitidos en la ficha.
ATMOSFERAS = ("aire", "N2", "Ar", "CO2", "O2")
ATMOSFERA_POR_DEFECTO = "aire"
ESTADOS = ("planificada", "en curso", "completada", "fallida")
ESTADO_POR_DEFECTO = "en curso"

# Servidor local: solo esta PC.
HOST = "127.0.0.1"
PUERTO = 8000
