# -*- coding: utf-8 -*-
"""Pone la carpeta del proyecto en sys.path para que las pruebas importen sus módulos."""
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)

CARPETA_FICHAS_ROTAS = os.path.join(RAIZ, "pruebas_validador")
