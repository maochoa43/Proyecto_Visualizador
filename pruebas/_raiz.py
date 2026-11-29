# -*- coding: utf-8 -*-
"""Pone la carpeta del proyecto en sys.path para que las pruebas importen sus módulos."""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

# Fichas rotas a propósito, para probar el validador y el servidor.
CARPETA_FICHAS_ROTAS = os.path.join(RAIZ, "pruebas", "datos_validador")
