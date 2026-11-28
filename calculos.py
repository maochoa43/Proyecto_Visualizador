# -*- coding: utf-8 -*-
"""
calculos.py

Cálculos de la reacción a partir de la ficha (estequiometría 1:1):
reactivo limitante y mmol de producto. Los usan el dibujador (esquema.html)
y la página de detalle del servidor, así muestran siempre lo mismo.
"""

import re


def numero(valor):
    """Convierte '1,5' o 1.5 a float; devuelve None si no hay número."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)) and not isinstance(valor, bool):
        return float(valor)
    encontrado = re.search(r"-?\d+(?:\.\d+)?", str(valor).strip().replace(",", "."))
    return float(encontrado.group()) if encontrado else None


def fraccion_rendimiento(valor):
    """'85%' o 85 o 0.85 -> 0.85 (limitado a 0-1); None si no hay número."""
    if valor is None:
        return None
    texto = str(valor)
    n = numero(texto)
    if n is None:
        return None
    if "%" in texto or n > 1:
        n = n / 100.0
    return max(0.0, min(n, 1.0))


def _casi_igual(a, b):
    """Igualdad tolerante a redondeos (3,1/3,1 vs 1,0/1,0)."""
    return abs(a - b) <= 1e-6 * max(abs(a), abs(b), 1.0)


def estequiometria(datos):
    """Devuelve un diccionario con:
    - reactivos: [{nombre, equivalentes, mmol, limitante}]
    - limitante: nombre del reactivo limitante (menor mmol/equivalentes; si hay
      empate, el de menos equivalentes) o None
    - escala: mmol/equivalentes del limitante (= mmol de producto al 100 %) o None
    - fraccion: rendimiento como fracción 0-1, o None
    - mmol_producto: escala x rendimiento, o None
    """
    reactivos = []
    escala = None
    eq_limitante = None
    indice_limitante = None
    for reactivo in datos.get("reactivos") or []:
        if not isinstance(reactivo, dict):
            continue
        eq = numero(reactivo.get("equivalentes"))
        mmol = numero(reactivo.get("mmol"))
        reactivos.append({"nombre": str(reactivo.get("nombre") or ""),
                          "equivalentes": eq, "mmol": mmol, "limitante": False})
        if eq and eq > 0 and mmol is not None:
            relacion = mmol / eq
            if escala is None:
                es_nuevo = True
            elif _casi_igual(relacion, escala):
                # Empate (mmol coherentes con los equivalentes): el limitante es el
                # reactivo de referencia, el de menos equivalentes (normalmente 1 eq).
                es_nuevo = eq < eq_limitante
            else:
                es_nuevo = relacion < escala
            if es_nuevo:
                escala = relacion
                eq_limitante = eq
                indice_limitante = len(reactivos) - 1
    limitante = None
    if indice_limitante is not None:
        reactivos[indice_limitante]["limitante"] = True
        limitante = reactivos[indice_limitante]["nombre"]
    fraccion = fraccion_rendimiento(datos.get("rendimiento"))
    mmol_producto = escala * fraccion if (escala is not None and fraccion is not None) else None
    return {"reactivos": reactivos, "limitante": limitante, "escala": escala,
            "fraccion": fraccion, "mmol_producto": mmol_producto}
