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
import sys
import unicodedata

import yaml
import database_reactivos as db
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


def smiles_de(nombre, explicito=""):
    if explicito and explicito.strip():
        return explicito.strip()
    dato = db.buscar(nombre)
    if dato and dato["smiles"]:
        return dato["smiles"]
    dato = db.buscar_o_obtener(nombre)
    return dato["smiles"]


def valores_flecha(datos, otros_reactivos, plantilla):
    """Devuelve (texto_arriba, texto_abajo), con valores separados por comas."""
    parametros = []
    for clave in ("solvente", "atmosfera", "temperatura", "tiempo"):
        valor = datos.get(clave)
        if valor:
            parametros.append(ascii_(valor))

    if plantilla == 1:
        # Mitad arriba (con el reactivo como texto) y mitad abajo.
        mitad = (len(parametros) + 1) // 2
        arriba = []
        if otros_reactivos:
            arriba.append("+ " + " + ".join(otros_reactivos))
        arriba += parametros[:mitad]
        return ", ".join(arriba), ", ".join(parametros[mitad:])

    # Plantilla 2: el reactivo va dibujado sobre la flecha; todo el texto abajo.
    return "", ", ".join(parametros)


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


def dibujar(ruta, automatico=False, plantilla=2):
    datos = leer_ficha(ruta)
    codigo = datos.get("codigo", "")
    nombre = datos.get("nombre", "")
    print("Dibujando con el skill (plantilla %d): %s - %s" % (plantilla, codigo, nombre))

    reactivos = datos.get("reactivos") or []
    producto = datos.get("producto_esperado") or {}
    if not reactivos:
        raise ValueError("La ficha no tiene reactivos")

    smi_principal = smiles_de(reactivos[0].get("nombre", ""))
    smi_producto = smiles_de(producto.get("nombre", ""), producto.get("smiles", ""))
    if not smi_principal or not smi_producto:
        raise ValueError("Faltan SMILES para dibujar la reaccion")

    otros = [ascii_(r.get("nombre", "")) for r in reactivos[1:] if r.get("nombre")]
    above_smiles = ""
    if plantilla == 2:
        for r in reactivos[1:]:
            smi = smiles_de(r.get("nombre", ""))
            if smi:
                above_smiles = smi
                break
    rendimiento = datos.get("rendimiento")
    texto_arriba, texto_abajo = valores_flecha(datos, otros, plantilla)
    pasos = [
        {"smiles": smi_principal, "name": ascii_(reactivos[0].get("nombre", ""))},
        {"smiles": smi_producto, "name": ascii_(producto.get("nombre", "")),
         "subname": ascii_(rendimiento) if rendimiento else "",
         "conditions": [texto_arriba] if texto_arriba else []},
    ]

    carpeta = os.path.dirname(os.path.abspath(ruta))
    ruta_cdxml = os.path.join(carpeta, "esquema_skill.cdxml")
    ruta_png = os.path.join(carpeta, "esquema_skill.png")

    if automatico and os.path.exists(ruta_png):
        print("  Aviso: esquema_skill.png ya existe; no se sobrescribio.")
        return ruta_png

    titulo = ascii_("%s: %s" % (codigo, nombre))
    build_scheme(pasos, ruta_cdxml, out_png=ruta_png, title=titulo, cols=2,
                 plantilla=plantilla, above_smiles=above_smiles,
                 conditions_below=[texto_abajo] if texto_abajo else [])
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
    ruta = sys.argv[1] if len(sys.argv) > 1 else ""
    plantilla = 2
    if len(sys.argv) > 2 and sys.argv[2] in ("1", "2"):
        plantilla = int(sys.argv[2])
    if not ruta or not os.path.isfile(ruta):
        print("Uso: python dibujar_reaccion.py ruta/a/ficha.yaml [1|2]")
        return 1
    try:
        dibujar(ruta, plantilla=plantilla)
    except Exception as exc:
        print("Error al dibujar: %s" % exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
