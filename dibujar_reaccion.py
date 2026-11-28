#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dibuja el esquema usando el skill rdkit-chemdraw-cdxml:
build_reaction_scheme.py + Indigo. Genera esquema_skill.cdxml y
esquema_skill.png al lado de la ficha.
"""

from __future__ import print_function, unicode_literals

import html
import io
import os
import re
import shutil
import sys
import unicodedata

import yaml
import database_reactivos as db
from abreviaturas import abreviar
from build_reaction_scheme import build_scheme

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except AttributeError:
    pass


def ascii_(texto):
    """El skill pide texto Latin-1; quitamos tildes y caracteres exoticos."""
    texto = unicodedata.normalize("NFKD", texto or "")
    return "".join(c for c in texto if not unicodedata.combining(c))


def leer_ficha(ruta):
    with io.open(ruta, "r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _smiles_de(nombre, explicito="", consultar_internet=None):
    if explicito and explicito.strip():
        return explicito.strip()
    dato = db.buscar(nombre)
    if dato and dato["smiles"]:
        return dato["smiles"]
    dato = db.buscar_o_obtener(nombre, consultar_internet=consultar_internet)
    return dato["smiles"]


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
        grupos = [items[:mitad], items[mitad:]]
        grupos = [g for g in grupos if g]
        n_arriba = 1
    else:
        grupos = [items[i:i + PARAMETROS_POR_LINEA]
                  for i in range(0, len(items), PARAMETROS_POR_LINEA)]
        n_arriba = (len(grupos) + 1) // 2
    lineas = [_unir_linea(g) for g in grupos]
    return lineas[:n_arriba], lineas[n_arriba:]


def valores_flecha(datos, reactivos_texto, plantilla):
    """Devuelve (lineas_arriba, lineas_abajo) de texto junto a la flecha.

    reactivos_texto: reactivos que van escritos (ya abreviados), no dibujados.
    """
    parametros = []
    for clave in ("solvente", "atmosfera", "temperatura", "tiempo"):
        valor = datos.get(clave)
        if valor:
            parametros.append(ascii_(valor))

    if plantilla == 1:
        items = [(r, True) for r in reactivos_texto] + [(p, False) for p in parametros]
        return repartir_plantilla1(items)

    # Plantilla 2: un reactivo va dibujado sobre la flecha. Debajo, primera
    # línea con los demás reactivos (3.º, 4.º...) y segunda con las condiciones.
    abajo = []
    if reactivos_texto:
        abajo.append(", ".join(reactivos_texto))
    if parametros:
        abajo.append(", ".join(parametros))
    return [], abajo


def lineas_html(datos, otros_reactivos):
    """Leyenda con etiquetas para el fragmento HTML (fuera de la imagen)."""
    lineas = []
    if otros_reactivos:
        lineas.append("+ " + " + ".join(otros_reactivos))
    for etiqueta, clave in [
        ("Solvente", "solvente"), ("Atmosfera", "atmosfera"),
        ("Temperatura", "temperatura"), ("Tiempo", "tiempo"),
    ]:
        valor = datos.get(clave)
        if valor:
            lineas.append("%s: %s" % (etiqueta, ascii_(valor)))
    return lineas


def _numero(valor):
    """Convierte '1,5' o 1.5 a float; devuelve None si no hay numero."""
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    encontrado = re.search(r"-?\d+(?:\.\d+)?", str(valor).strip().replace(",", "."))
    return float(encontrado.group()) if encontrado else None


def _fraccion_rendimiento(valor):
    if valor is None:
        return None
    texto = str(valor)
    numero = _numero(texto)
    if numero is None:
        return None
    if "%" in texto or numero > 1:
        numero = numero / 100.0
    return max(0.0, min(numero, 1.0))


def _fmt(valor):
    return "-" if valor is None else "%g" % valor


def lineas_calculo(datos):
    """Reactivos con eq/mmol, limitante y mmol de producto (estequiometria 1:1)."""
    lineas = []
    escala = None
    limitante = None
    for reactivo in datos.get("reactivos") or []:
        nombre = ascii_(reactivo.get("nombre", ""))
        eq = _numero(reactivo.get("equivalentes"))
        mmol = _numero(reactivo.get("mmol"))
        lineas.append("Reactivo: %s -- %s eq, %s mmol" % (nombre, _fmt(eq), _fmt(mmol)))
        if eq and eq > 0 and mmol is not None:
            relacion = mmol / eq
            if escala is None or relacion < escala:
                escala = relacion
                limitante = nombre

    fraccion = _fraccion_rendimiento(datos.get("rendimiento"))
    if limitante is not None:
        lineas.append("Limitante: %s (%s mmol)" % (limitante, _fmt(escala)))
    if fraccion is None:
        lineas.append("Rendimiento: -")
    elif escala is None:
        lineas.append("Rendimiento: %s %%" % _fmt(fraccion * 100))
    else:
        lineas.append("Producto: %s mmol (rendimiento %s %%)"
                      % (_fmt(escala * fraccion), _fmt(fraccion * 100)))
    return lineas


ARCHIVOS_SALIDA = ("esquema_skill.cdxml", "esquema_skill.png", "esquema.html")


def respaldar(ruta):
    """Copia 'ruta' a ruta.bak (o .bak2, .bak3... si ya existe). Devuelve la copia."""
    destino = ruta + ".bak"
    n = 2
    while os.path.exists(destino):
        destino = "%s.bak%d" % (ruta, n)
        n += 1
    shutil.copy2(ruta, destino)
    return destino


def dibujar(ruta, plantilla=2, sobrescribir=False, consultar_internet=None):
    """Dibuja el esquema de la ficha.

    sobrescribir: si ya hay un esquema, por defecto NO se toca nada; con True
    se guarda antes una copia .bak de cada archivo y se reemplaza.
    consultar_internet: función que autoriza consultas a PubChem para SMILES
    que falten (None = nunca consultar).
    """
    datos = leer_ficha(ruta)
    codigo = datos.get("codigo", "")
    nombre = datos.get("nombre", "")

    carpeta = os.path.dirname(os.path.abspath(ruta))
    ruta_cdxml = os.path.join(carpeta, "esquema_skill.cdxml")
    ruta_png = os.path.join(carpeta, "esquema_skill.png")
    existentes = [os.path.join(carpeta, a) for a in ARCHIVOS_SALIDA
                  if os.path.exists(os.path.join(carpeta, a))]
    if existentes and not sobrescribir:
        print("Aviso: %s ya tiene esquema (%s); no se modificó nada."
              % (codigo or carpeta, ", ".join(os.path.basename(e) for e in existentes)))
        print("  Para reemplazarlo: python dibujar_reaccion.py ficha.yaml [1|2] --sobrescribir")
        return None

    print("Dibujando con el skill (plantilla %d): %s - %s" % (plantilla, codigo, nombre))

    reactivos = datos.get("reactivos") or []
    producto = datos.get("producto_esperado") or {}
    if not reactivos:
        raise ValueError("La ficha no tiene reactivos")

    def smiles_de(nombre_, explicito=""):
        return _smiles_de(nombre_, explicito, consultar_internet)

    smi_principal = smiles_de(reactivos[0].get("nombre", ""))
    smi_producto = smiles_de(producto.get("nombre", ""), producto.get("smiles", ""))
    if not smi_principal or not smi_producto:
        raise ValueError("Faltan SMILES para dibujar la reaccion")

    # Nombres completos para el HTML.
    otros = [ascii_(r.get("nombre", "")) for r in reactivos[1:] if r.get("nombre")]

    # Plantilla 2: se dibuja sobre la flecha el primer reactivo (desde el 2.º)
    # que tenga SMILES; todos los demás van escritos, abreviados si se puede.
    above_smiles = ""
    dibujado = None
    if plantilla == 2:
        for indice, r in enumerate(reactivos[1:], 1):
            smi = smiles_de(r.get("nombre", ""))
            if smi:
                above_smiles = smi
                dibujado = indice
                break
    reactivos_texto = [ascii_(abreviar(r.get("nombre", "")))
                       for indice, r in enumerate(reactivos[1:], 1)
                       if r.get("nombre") and indice != dibujado]

    rendimiento = datos.get("rendimiento")
    lineas_arriba, lineas_abajo = valores_flecha(datos, reactivos_texto, plantilla)
    pasos = [
        {"smiles": smi_principal, "name": ascii_(reactivos[0].get("nombre", ""))},
        {"smiles": smi_producto, "name": ascii_(producto.get("nombre", "")),
         "subname": ascii_(rendimiento) if rendimiento else "",
         "conditions": lineas_arriba},
    ]

    for archivo in existentes:   # solo llega acá con sobrescribir=True
        print("  Copia de respaldo: %s" % respaldar(archivo))

    titulo = ascii_("%s: %s" % (codigo, nombre))
    build_scheme(pasos, ruta_cdxml, out_png=ruta_png, title=titulo, cols=2,
                 plantilla=plantilla, above_smiles=above_smiles,
                 conditions_below=lineas_abajo)
    print("  CDXML: %s" % ruta_cdxml)
    print("  Image: %s" % ruta_png)

    lineas = lineas_html(datos, otros) + lineas_calculo(datos)
    estado = datos.get("estado")
    partes = [
        '<div class="esquema-reaccion">',
        '  <h3>%s - %s</h3>' % (html.escape(ascii_(codigo)), html.escape(ascii_(nombre))),
        '  <img src="esquema_skill.png" alt="Esquema de la reaccion %s">' % html.escape(codigo),
        '  <p style="font-size: 2em;">',
    ]
    partes += ["    %s<br>" % html.escape(linea) for linea in lineas]
    partes += ["  </p>"]
    if estado:
        partes += ['  <p class="estado" style="font-size: 2em;">Estado: %s</p>'
                   % html.escape(ascii_(estado))]
    partes += ["</div>", ""]
    with io.open(os.path.join(carpeta, "esquema.html"), "w",
                 encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(partes))
    return ruta_png


def main():
    opciones = [a for a in sys.argv[1:] if a.startswith("--")]
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    ruta = args[0] if args else ""
    plantilla = 2
    if len(args) > 1 and args[1] in ("1", "2"):
        plantilla = int(args[1])
    if not ruta or not os.path.isfile(ruta) or set(opciones) - {"--sobrescribir"}:
        print("Uso: python dibujar_reaccion.py ruta/a/ficha.yaml [1|2] [--sobrescribir]")
        return 1
    try:
        dibujar(ruta, plantilla=plantilla, sobrescribir="--sobrescribir" in opciones,
                consultar_internet=db.preguntar_en_consola)
    except Exception as exc:
        print("Error al dibujar: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
