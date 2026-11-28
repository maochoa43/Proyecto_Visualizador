# -*- coding: utf-8 -*-
"""
reglas.py

Reglas que comparten el generador (nueva_reaccion.py) y el validador
(validar_fichas.py), para que los dos acepten y rechacen exactamente lo mismo.
"""

import datetime
import re

VALORES_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}
PATRON_RENDIMIENTO = re.compile(r"^\s*(-?\d+(?:[.,]\d+)?)\s*%?\s*$")


# --- Números romanos ---------------------------------------------------------

def int_a_roman(numero):
    tabla = [
        (1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
        (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
        (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I"),
    ]
    salida = []
    for valor, simbolo in tabla:
        while numero >= valor:
            salida.append(simbolo)
            numero -= valor
    return "".join(salida)


def roman_a_int(romano):
    """Convierte un romano canónico a entero, o devuelve None si no es válido."""
    romano = romano.upper()
    if not re.fullmatch(r"[IVXLCDM]+", romano):
        return None
    total = 0
    anterior = 0
    for ch in reversed(romano):
        valor = VALORES_ROMANOS[ch]
        if valor < anterior:
            total -= valor
        else:
            total += valor
            anterior = valor
    if int_a_roman(total) != romano:   # rechaza "IIV", "VX", etc.
        return None
    return total


def es_romano_valido(texto):
    return roman_a_int(texto) is not None


# --- Fecha y rendimiento -----------------------------------------------------

def fecha_valida(valor):
    """Devuelve la fecha (datetime.date) si es válida AAAA-MM-DD, o None.

    Acepta también fechas que el YAML ya convirtió (sin comillas)."""
    if isinstance(valor, datetime.datetime):
        return valor.date()
    if isinstance(valor, datetime.date):
        return valor
    try:
        return datetime.datetime.strptime(str(valor).strip(), "%Y-%m-%d").date()
    except ValueError:
        return None


def valor_rendimiento(texto):
    """'85%', '85 %', '85,5' -> número; texto libre ('trazas') o vacío -> None."""
    if texto is None:
        return None
    m = PATRON_RENDIMIENTO.match(str(texto))
    return float(m.group(1).replace(",", ".")) if m else None


def rendimiento_en_rango(texto):
    """False solo si es un número fuera de 0-100 %."""
    valor = valor_rendimiento(texto)
    return valor is None or 0 <= valor <= 100
