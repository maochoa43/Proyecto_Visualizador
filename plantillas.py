# -*- coding: utf-8 -*-
"""
plantillas.py

Catálogo de plantillas de dibujo del esquema de reacción.

Cada plantilla define:
- nombre y descripción (lo que ve el usuario al elegir);
- tam_letra: tamaño del texto de condiciones;
- dibuja_reactivo: si el 2.º reactivo se dibuja como molécula sobre la flecha;
- repartir(reactivos_texto, parametros) -> (lineas_arriba, lineas_abajo):
  cómo se acomoda el texto alrededor de la flecha.

PARA AGREGAR UNA PLANTILLA NUEVA: escribir su función de reparto y sumar una
entrada en PLANTILLAS. El resto de los programas la toma solo.
"""

# Plantilla 1: hasta este número de parámetros va una sola línea arriba y una
# abajo; si hay más, se usan líneas de PARAMETROS_POR_LINEA parámetros cada una.
MAX_PARAMETROS_DOS_LINEAS = 6
PARAMETROS_POR_LINEA = 2


def _unir_linea(items):
    """Une (texto, es_reactivo): reactivos con ' + ' y el resto con ', '.

    Ej.: [(Acetofenona, R), (KOtBu, R), (DMSO, -)] -> '+ Acetofenona + KOtBu, DMSO'
    """
    texto = ""
    anterior_reactivo = False
    for valor, es_reactivo in items:
        if not texto:
            texto = ("+ " + valor) if es_reactivo else valor
        elif es_reactivo and anterior_reactivo:
            texto += " + " + valor
        elif es_reactivo:
            texto += ", + " + valor
        else:
            texto += ", " + valor
        anterior_reactivo = es_reactivo
    return texto


def repartir_plantilla1(items):
    """Reparte los parámetros arriba/abajo de la flecha (plantilla 1).

    - Hasta MAX_PARAMETROS_DOS_LINEAS: una línea arriba y una abajo, la mitad
      en cada una; si es impar, la mayoría arriba (5 -> 3 arriba, 2 abajo).
    - Más: líneas de PARAMETROS_POR_LINEA parámetros, con la mayoría de las
      líneas arriba (10 -> 5 líneas: 3 arriba y 2 abajo).
    Devuelve (lineas_arriba, lineas_abajo).
    """
    if not items:
        return [], []
    if len(items) <= MAX_PARAMETROS_DOS_LINEAS:
        mitad = (len(items) + 1) // 2
        grupos = [g for g in (items[:mitad], items[mitad:]) if g]
        n_arriba = 1
    else:
        grupos = [items[i:i + PARAMETROS_POR_LINEA]
                  for i in range(0, len(items), PARAMETROS_POR_LINEA)]
        n_arriba = (len(grupos) + 1) // 2
    lineas = [_unir_linea(g) for g in grupos]
    return lineas[:n_arriba], lineas[n_arriba:]


def _reparto_plantilla1(reactivos_texto, parametros):
    items = [(r, True) for r in reactivos_texto] + [(p, False) for p in parametros]
    return repartir_plantilla1(items)


def _reparto_plantilla2(reactivos_texto, parametros):
    """Nada arriba (ahí va la molécula). Abajo: reactivos 3..N y luego condiciones."""
    abajo = []
    if reactivos_texto:
        abajo.append(", ".join(reactivos_texto))
    if parametros:
        abajo.append(", ".join(parametros))
    return [], abajo


class Plantilla(object):
    def __init__(self, numero, nombre, descripcion, tam_letra, dibuja_reactivo, repartir):
        self.numero = numero
        self.nombre = nombre
        self.descripcion = descripcion
        self.tam_letra = tam_letra
        self.dibuja_reactivo = dibuja_reactivo
        self.repartir = repartir


PLANTILLAS = {
    1: Plantilla(
        1, "esquema1",
        "reactivos como texto; condiciones repartidas arriba y abajo de la flecha",
        tam_letra=12, dibuja_reactivo=False, repartir=_reparto_plantilla1),
    2: Plantilla(
        2, "esquema2",
        "2.º reactivo dibujado sobre la flecha; el resto y las condiciones abajo",
        tam_letra=10, dibuja_reactivo=True, repartir=_reparto_plantilla2),
}
POR_DEFECTO = 2


def numeros_disponibles():
    return sorted(PLANTILLAS)


def es_valida(numero):
    """Acepta 2 o '2'."""
    try:
        return int(str(numero).strip()) in PLANTILLAS
    except ValueError:
        return False


def obtener(numero):
    """Devuelve la plantilla; error claro en castellano si no existe."""
    if not es_valida(numero):
        raise ValueError("La plantilla '%s' no existe. Disponibles: %s."
                         % (numero, ", ".join(str(n) for n in numeros_disponibles())))
    return PLANTILLAS[int(str(numero).strip())]
