#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
validar_fichas.py

Etapa 1 del proyecto: revisa las carpetas de reacciones y sus ficha.yaml y
avisa en castellano qué está mal (ERROR) o conviene revisar (AVISO).

SOLO LEE: nunca crea, modifica ni borra nada. Por eso se puede usar también
sobre Reacciones/ (datos reales) sin riesgo.

Uso (terminal en la carpeta del proyecto):
    python validar_fichas.py                  -> revisa Reacciones_prueba/
    python validar_fichas.py Reacciones       -> revisa Reacciones/
    python validar_fichas.py otra_carpeta     -> revisa esa carpeta

Termina con código 1 si encontró algún ERROR (útil para automatizar).
"""

from __future__ import print_function, unicode_literals

import csv
import datetime
import io
import os
import re
import sys
import unicodedata

import config
import plantillas
import reglas
# Las mismas reglas que usa el generador (reglas.py), para que ambos coincidan siempre.
from reglas import es_romano_valido

ESTADOS = config.ESTADOS
fullmatch = re.fullmatch

try:
    import yaml
except ImportError:  # sin pyyaml no se puede leer ninguna ficha
    print("Falta el paquete 'pyyaml'. Usá el Python del proyecto (validar.bat).")
    raise SystemExit(2)

try:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")   # que RDKit no ensucie la pantalla
except ImportError:
    Chem = None


CARPETA_POR_DEFECTO = config.CARPETA_PRUEBAS

PATRON_CODIGO = config.PATRON_CODIGO
PATRON_CARPETA = re.compile(r"^(" + re.escape(config.INICIALES)
                            + r"-[IVXLCDM]+-\d{2})_([A-Za-z0-9-]+)$")
CARACTERES_CARPETA = re.compile(r"^[A-Za-z0-9_-]+$")
CARACTERES_ARCHIVO = re.compile(r"^[A-Za-z0-9._-]+$")
RAIZ = os.path.dirname(os.path.abspath(__file__))
# Archivos de datos que se revisan: (nombre, columnas esperadas, columna del SMILES,
# avisar si falta el SMILES). En abreviaturas.csv el SMILES es opcional.
ARCHIVOS_CSV = (
    ("database.csv", ("nombre", "smiles", "sinonimos"), 1, True),
    ("abreviaturas.csv", ("abreviatura", "nombres", "smiles"), 2, False),
)

ATMOSFERAS = config.ATMOSFERAS
SUBCARPETAS = config.SUBCARPETAS

OBLIGATORIOS = ("codigo", "nombre", "fecha", "producto_esperado",
                "reactivos", "atmosfera", "estado")
CONOCIDOS = set(OBLIGATORIOS) | {
    "descripcion", "carpeta", "solvente", "temperatura", "tiempo",
    "rendimiento", "otro_comentario", "plantilla",
}
CONOCIDOS_PRODUCTO = {"nombre", "sinonimos", "smiles"}
CONOCIDOS_REACTIVO = {"nombre", "equivalentes", "mmol"}

MAX_ARCHIVOS_LISTADOS = 5


# --------------------------------------------------------------------------
# Resultado de la revisión de una carpeta
# --------------------------------------------------------------------------

class Reporte(object):
    def __init__(self, carpeta):
        self.carpeta = carpeta
        self.codigo = None
        self.errores = []
        self.avisos = []

    def error(self, texto):
        self.errores.append(texto)

    def aviso(self, texto):
        self.avisos.append(texto)


def vacio(valor):
    return valor is None or (isinstance(valor, str) and not valor.strip())


def es_numero(valor):
    return isinstance(valor, (int, float)) and not isinstance(valor, bool)


# --------------------------------------------------------------------------
# Revisiones
# --------------------------------------------------------------------------

def revisar_nombre_carpeta(rep):
    nombre = rep.carpeta
    if not CARACTERES_CARPETA.match(nombre):
        rep.error("El nombre de la carpeta tiene caracteres no permitidos "
                  "(solo letras sin tilde, números, - y _).")
    if not PATRON_CARPETA.match(nombre):
        rep.error("El nombre de la carpeta no tiene la forma CODIGO_descripcion "
                  "(ej. %s_bromacion-acetofenona)." % config.EJEMPLO_CODIGO)


def leer_ficha(ruta_carpeta, rep):
    """Devuelve el contenido de ficha.yaml como diccionario, o None si no se puede."""
    ruta = os.path.join(ruta_carpeta, "ficha.yaml")
    if not os.path.isfile(ruta):
        rep.error("No hay ficha.yaml en la carpeta.")
        return None
    try:
        with io.open(ruta, "rb") as fh:
            crudo = fh.read()
    except (IOError, OSError) as exc:
        rep.error("No se pudo abrir ficha.yaml: %s" % exc)
        return None
    if crudo.startswith(b"\xef\xbb\xbf"):
        rep.aviso("ficha.yaml tiene marca BOM al inicio (se lee igual, pero no es lo habitual).")
    try:
        texto = crudo.decode("utf-8-sig")
    except UnicodeDecodeError:
        rep.error("ficha.yaml no está guardada en UTF-8 (probablemente tildes o ñ mal codificadas).")
        return None
    try:
        datos = yaml.safe_load(texto)
    except yaml.YAMLError as exc:
        donde = ""
        marca = getattr(exc, "problem_mark", None)
        if marca is not None:
            donde = " (cerca de la línea %d)" % (marca.line + 1)
        rep.error("ficha.yaml tiene un error de formato%s; no se pudo leer." % donde)
        return None
    if not isinstance(datos, dict):
        rep.error("ficha.yaml está vacía o no tiene la estructura campo: valor.")
        return None
    return datos


def revisar_campos(datos, rep):
    for campo in OBLIGATORIOS:
        if campo not in datos or (campo != "reactivos" and vacio(datos.get(campo))):
            rep.error("Falta el campo obligatorio '%s' (o está vacío)." % campo)
    desconocidos = sorted(set(datos) - CONOCIDOS)
    if desconocidos:
        rep.aviso("Campos que el programa no conoce (¿error de tipeo?): %s."
                  % ", ".join(desconocidos))


def revisar_codigo(datos, rep):
    codigo = datos.get("codigo")
    if vacio(codigo):
        return
    codigo = str(codigo).strip()
    m = fullmatch(PATRON_CODIGO, codigo)
    if not m:
        rep.error("El código '%s' no tiene el formato %s-ROMANO-NN (ej. %s)."
                  % (codigo, config.INICIALES, config.EJEMPLO_CODIGO))
        return
    if not es_romano_valido(m.group(1)):
        rep.error("El cuaderno '%s' del código no es un número romano válido." % m.group(1))
        return
    rep.codigo = codigo

    m_carpeta = PATRON_CARPETA.match(rep.carpeta)
    if m_carpeta and m_carpeta.group(1) != codigo:
        rep.error("El código de la ficha (%s) no coincide con el de la carpeta (%s)."
                  % (codigo, m_carpeta.group(1)))

    carpeta_ficha = datos.get("carpeta")
    if not vacio(carpeta_ficha) and str(carpeta_ficha).strip() != rep.carpeta:
        rep.error("El campo 'carpeta' de la ficha (%s) no coincide con el nombre real de la carpeta."
                  % carpeta_ficha)


def revisar_fecha(datos, rep):
    fecha = datos.get("fecha")
    if vacio(fecha):
        return
    valida = reglas.fecha_valida(fecha)
    if valida is None:
        rep.error("La fecha '%s' no es válida; debe ser AAAA-MM-DD (ej. 2026-11-28)." % fecha)
        return
    fecha = valida
    if fecha > datetime.date.today():
        rep.aviso("La fecha %s está en el futuro." % fecha.isoformat())


def revisar_opciones(datos, rep):
    atm = datos.get("atmosfera")
    if not vacio(atm) and atm not in ATMOSFERAS:
        rep.error("La atmósfera '%s' no es válida; opciones: %s." % (atm, ", ".join(ATMOSFERAS)))
    estado = datos.get("estado")
    if not vacio(estado) and estado not in ESTADOS:
        rep.error("El estado '%s' no es válido; opciones: %s." % (estado, ", ".join(ESTADOS)))
    plantilla = datos.get("plantilla")
    if plantilla is not None and not plantillas.es_valida(plantilla):
        rep.error("La plantilla '%s' no existe; disponibles: %s."
                  % (plantilla, ", ".join(str(n) for n in plantillas.numeros_disponibles())))


def revisar_producto(datos, rep):
    prod = datos.get("producto_esperado")
    if prod is None:
        return
    if not isinstance(prod, dict):
        rep.error("'producto_esperado' debe tener nombre, sinonimos y smiles debajo.")
        return
    if vacio(prod.get("nombre")):
        rep.error("Falta el nombre del producto esperado.")
    sinonimos = prod.get("sinonimos")
    if sinonimos is not None and not isinstance(sinonimos, list):
        rep.error("Los sinónimos del producto deben ser una lista.")
    extra = sorted(set(prod) - CONOCIDOS_PRODUCTO)
    if extra:
        rep.aviso("Campos desconocidos en producto_esperado: %s." % ", ".join(extra))
    smiles = prod.get("smiles")
    if not vacio(smiles) and Chem is not None:
        if Chem.MolFromSmiles(str(smiles)) is None:
            rep.aviso("El SMILES del producto ('%s') no parece correcto (RDKit no lo entiende)."
                      % smiles)


def revisar_reactivos(datos, rep):
    if "reactivos" not in datos:
        return
    reactivos = datos.get("reactivos")
    if reactivos is None or reactivos == []:
        rep.aviso("La ficha no tiene reactivos cargados.")
        return
    if not isinstance(reactivos, list):
        rep.error("'reactivos' debe ser una lista.")
        return
    for i, r in enumerate(reactivos, 1):
        if not isinstance(r, dict):
            rep.error("El reactivo %d no tiene la forma nombre / equivalentes / mmol." % i)
            continue
        nombre = r.get("nombre")
        etiqueta = "Reactivo %d" % i if vacio(nombre) else "Reactivo %d (%s)" % (i, nombre)
        if vacio(nombre):
            rep.error("%s: falta el nombre." % etiqueta)
        for campo in ("equivalentes", "mmol"):
            valor = r.get(campo)
            if valor is None:
                continue
            if not es_numero(valor):
                rep.error("%s: '%s' debe ser un número (está '%s')." % (etiqueta, campo, valor))
            elif valor <= 0:
                rep.error("%s: '%s' debe ser mayor que cero (está %s)." % (etiqueta, campo, valor))
        extra = sorted(set(r) - CONOCIDOS_REACTIVO)
        if extra:
            rep.aviso("%s: campos desconocidos: %s." % (etiqueta, ", ".join(extra)))


def revisar_rendimiento(datos, rep):
    rend = datos.get("rendimiento")
    estado = datos.get("estado")
    if vacio(rend):
        if estado == "completada":
            rep.aviso("La reacción está 'completada' pero no tiene rendimiento.")
        return
    # Texto libre (ej. "trazas") se acepta; solo se avisa si es un número fuera de rango.
    if not reglas.rendimiento_en_rango(rend):
        rep.aviso("El rendimiento %s está fuera de 0–100 %%." % rend)


def revisar_subcarpetas(ruta_carpeta, rep):
    faltan = [s for s in SUBCARPETAS if not os.path.isdir(os.path.join(ruta_carpeta, s))]
    if faltan:
        rep.aviso("Faltan las subcarpetas: %s." % ", ".join(s + "/" for s in faltan))


def revisar_nombres_internos(ruta_carpeta, rep):
    raros = []
    for actual, carpetas, archivos in os.walk(ruta_carpeta):
        for nombre in carpetas + archivos:
            if not CARACTERES_ARCHIVO.match(nombre):
                relativo = os.path.relpath(os.path.join(actual, nombre), ruta_carpeta)
                raros.append(relativo.replace(os.sep, "/"))
    if raros:
        muestra = ", ".join(raros[:MAX_ARCHIVOS_LISTADOS])
        if len(raros) > MAX_ARCHIVOS_LISTADOS:
            muestra += " y %d más" % (len(raros) - MAX_ARCHIVOS_LISTADOS)
        rep.aviso("Nombres con espacios, tildes u otros caracteres raros: %s." % muestra)


def revisar_carpeta(base, nombre):
    rep = Reporte(nombre)
    ruta = os.path.join(base, nombre)
    revisar_nombre_carpeta(rep)
    datos = leer_ficha(ruta, rep)
    if datos is not None:
        revisar_campos(datos, rep)
        revisar_codigo(datos, rep)
        revisar_fecha(datos, rep)
        revisar_opciones(datos, rep)
        revisar_producto(datos, rep)
        revisar_reactivos(datos, rep)
        revisar_rendimiento(datos, rep)
    revisar_subcarpetas(ruta, rep)
    revisar_nombres_internos(ruta, rep)
    return rep


def marcar_repetidos(reportes):
    por_codigo = {}
    for rep in reportes:
        if rep.codigo:
            por_codigo.setdefault(rep.codigo, []).append(rep)
    for codigo, grupo in por_codigo.items():
        if len(grupo) > 1:
            for rep in grupo:
                otras = [r.carpeta for r in grupo if r is not rep]
                rep.error("El código %s está repetido en: %s." % (codigo, ", ".join(otras)))


# --------------------------------------------------------------------------
# Programa principal
# --------------------------------------------------------------------------

# --------------------------------------------------------------------------
# Archivos de datos (database.csv, abreviaturas.csv)
# --------------------------------------------------------------------------

def _clave_nombre(texto):
    """Compara nombres sin importar tildes, mayúsculas, espacios ni guiones."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9]+", "", texto)


def revisar_filas_csv(nombre, filas, columnas, col_smiles, avisar_sin_smiles=True):
    """Revisa las filas de un CSV ya leído. Devuelve un Reporte."""
    rep = Reporte(nombre)
    if not filas:
        rep.error("El archivo está vacío.")
        return rep
    encabezado = [c.strip().lower() for c in filas[0]]
    if tuple(encabezado) != tuple(columnas):
        rep.error("La primera línea debería ser: %s." % ",".join(columnas))
    vistos = {}
    moleculas = {}      # SMILES canónico -> (línea, nombre)
    sin_smiles = []
    for linea, fila in enumerate(filas[1:], 2):
        if not any(c.strip() for c in fila):
            continue   # línea vacía
        if len(fila) != len(columnas):
            rep.error("Línea %d: tiene %d columnas en lugar de %d (¿una coma o comilla de más?)."
                      % (linea, len(fila), len(columnas)))
            continue
        nombre_fila = fila[0].strip()
        clave = _clave_nombre(nombre_fila)
        if clave in vistos:
            rep.aviso("Línea %d: '%s' está repetido (también en la línea %d)."
                      % (linea, nombre_fila, vistos[clave]))
        else:
            vistos[clave] = linea
        smiles = fila[col_smiles].strip()
        if not smiles:
            sin_smiles.append(nombre_fila)
        elif Chem is not None:
            mol = Chem.MolFromSmiles(smiles)
            if mol is None:
                rep.error("Línea %d: el SMILES de '%s' no es válido (%s)." % (linea, nombre_fila, smiles))
            else:
                canon = Chem.MolToSmiles(mol)
                if canon in moleculas:
                    otra_linea, otro_nombre = moleculas[canon]
                    rep.aviso("Líneas %d y %d son la misma molécula ('%s' y '%s'); conviene "
                              "dejar una sola fila y el otro nombre como sinónimo."
                              % (otra_linea, linea, otro_nombre, nombre_fila))
                else:
                    moleculas[canon] = (linea, nombre_fila)
    if sin_smiles and avisar_sin_smiles:
        muestra = ", ".join(sin_smiles[:MAX_ARCHIVOS_LISTADOS])
        if len(sin_smiles) > MAX_ARCHIVOS_LISTADOS:
            muestra += " y %d más" % (len(sin_smiles) - MAX_ARCHIVOS_LISTADOS)
        rep.aviso("Sin SMILES (no se podrán dibujar): %s." % muestra)
    return rep


def revisar_archivo_csv(ruta, columnas, col_smiles, avisar_sin_smiles=True):
    nombre = os.path.basename(ruta)
    if not os.path.isfile(ruta):
        rep = Reporte(nombre)
        rep.error("No se encontró el archivo.")
        return rep
    try:
        with io.open(ruta, "r", encoding="utf-8-sig", newline="") as fh:
            filas = list(csv.reader(fh))
    except UnicodeDecodeError:
        rep = Reporte(nombre)
        rep.error("No está guardado en UTF-8.")
        return rep
    except (IOError, OSError, csv.Error) as exc:
        rep = Reporte(nombre)
        rep.error("No se pudo leer: %s" % exc)
        return rep
    return revisar_filas_csv(nombre, filas, columnas, col_smiles, avisar_sin_smiles)


def imprimir_reporte(rep):
    if not rep.errores and not rep.avisos:
        print("[OK]  %s" % rep.carpeta)
        return
    print("[%s]  %s" % ("ERROR" if rep.errores else "AVISO", rep.carpeta))
    for texto in rep.errores:
        print("        ERROR: %s" % texto)
    for texto in rep.avisos:
        print("        AVISO: %s" % texto)


def main():
    nombre_base = sys.argv[1] if len(sys.argv) > 1 else CARPETA_POR_DEFECTO
    base = os.path.abspath(nombre_base)
    if not os.path.isdir(base):
        print("No existe la carpeta '%s'." % nombre_base)
        return 2

    carpetas = sorted(n for n in os.listdir(base) if os.path.isdir(os.path.join(base, n)))
    print("=== Validador de fichas ===")
    print("Revisando: %s  (solo lectura, no se cambia nada)\n" % base)

    reportes = [revisar_carpeta(base, n) for n in carpetas]
    marcar_repetidos(reportes)
    if not carpetas:
        print("La carpeta no tiene reacciones.")

    correctas = con_errores = con_avisos = 0
    for rep in reportes:
        if rep.errores:
            con_errores += 1
        elif rep.avisos:
            con_avisos += 1
        else:
            correctas += 1
        imprimir_reporte(rep)

    print("\n--- Archivos de datos ---")
    reportes_csv = [revisar_archivo_csv(os.path.join(RAIZ, nombre), columnas, col, avisar)
                    for nombre, columnas, col, avisar in ARCHIVOS_CSV]
    for rep in reportes_csv:
        imprimir_reporte(rep)
    csv_con_errores = sum(1 for rep in reportes_csv if rep.errores)

    print("\n" + "=" * 56)
    print("%d fichas revisadas: %d correctas, %d con errores, %d solo con avisos."
          % (len(reportes), correctas, con_errores, con_avisos))
    print("Archivos de datos con errores: %d de %d." % (csv_con_errores, len(reportes_csv)))
    if Chem is None:
        print("(RDKit no está disponible: no se revisaron los SMILES.)")
    print("ERROR = hay que corregirlo.  AVISO = conviene revisarlo.")
    return 1 if con_errores or csv_con_errores else 0


if __name__ == "__main__":
    sys.exit(main())
