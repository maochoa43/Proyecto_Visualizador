#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nueva_reaccion.py

Generador interactivo de fichas de reacción.

Uso (terminal de Windows):
    python nueva_reaccion.py

Crea, al confirmar, una carpeta <CODIGO>_<descripcion>/ con las
subcarpetas RMN/, CGMS/ y otros/, y dentro un ficha.yaml en UTF-8.
Nunca sobrescribe nada: si el código ya existe, lo avisa y vuelve a
preguntar. Ctrl+C cancela sin crear absolutamente nada.

Compatible con Python 2.7 y Python 3.x.
"""

from __future__ import print_function, unicode_literals

import datetime
import io
import os
import re
import shutil
import sys
import unicodedata

import database_reactivos as db

# ---------------------------------------------------------------------------
# Compatibilidad de consola / entrada (Python 2 y 3) y UTF-8 en Windows
# ---------------------------------------------------------------------------

PY3 = sys.version_info[0] >= 3
if PY3:
    TEXTO = str
    for _stream in (sys.stdout, sys.stderr):
        try:
            _stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
else:
    TEXTO = unicode  # noqa: F821
    import codecs
    input = raw_input  # noqa: F821
    # En Python 2, imprimir unicode con acentos puede fallar si la consola
    # no es UTF-8: envolvemos la salida en un writer UTF-8.
    sys.stdout = codecs.getwriter("utf-8")(sys.stdout)
    sys.stderr = codecs.getwriter("utf-8")(sys.stderr)


def leer(mensaje=""):
    """Lee una línea y la devuelve como texto unicode."""
    valor = input(mensaje)
    if not PY3 and isinstance(valor, str):  # en Py2, raw_input da bytes
        # Windows Terminal suele usar UTF-8; cmd.exe en español, cp850.
        for codificacion in ("utf-8", "cp850", "mbcs", "latin-1"):
            try:
                return valor.decode(codificacion)
            except (UnicodeDecodeError, LookupError):
                continue
        return valor.decode("utf-8", "replace")
    return valor


def fullmatch(pattern, texto):
    """Equivalente a re.fullmatch, disponible también en Python 2.7."""
    return re.match(pattern + r"\Z", texto)


def a_texto(valor):
    if not PY3 and isinstance(valor, str):
        return valor.decode("utf-8", "replace")
    return TEXTO(valor)


ESTADOS = [
    "planificada",
    "en curso",
    "completada",
    "fallida",
]
ESTADO_POR_DEFECTO = "en curso"

# Palabras que se descartan al convertir la descripción en nombre seguro:
# "Bromación de acetofenona" -> "bromacion-acetofenona".
STOPWORDS = {
    "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas",
    "y", "o", "u", "en", "a", "al", "para", "con", "por", "sin",
    "sobre", "como", "mas",
}

VALORES_ROMANOS = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100, "D": 500, "M": 1000}


# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------

def roman_a_int(romano):
    """Convierte un romano canónico a entero, o devuelve None si no es válido."""
    romano = romano.upper()
    if not fullmatch(r"[IVXLCDM]+", romano):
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


def es_romano_valido(texto):
    return roman_a_int(texto) is not None


def slugify(texto):
    """Nombre seguro en minúsculas, sin acentos ni artículos, con guiones."""
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    palabras = re.findall(r"[a-z0-9]+", texto.lower())
    palabras = [p for p in palabras if p not in STOPWORDS]
    return "-".join(palabras)


def parse_decimal(texto):
    """Acepta 1,5 / 1.5 / 1.000,50 y devuelve float."""
    t = texto.strip().replace(" ", "")
    if "," in t and "." in t:
        t = t.replace(".", "").replace(",", ".")
    else:
        t = t.replace(",", ".")
    return float(t)


def yq(valor):
    """Cita un valor como string YAML válido (UTF-8, escapando comillas)."""
    if valor is None:
        return "''"
    texto = a_texto(valor)
    texto = texto.replace("\\", "\\\\").replace('"', '\\"')
    texto = texto.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    return '"' + texto + '"'


def ynum(valor):
    if valor is None:
        return "null"
    return TEXTO(repr(float(valor)))


def fmt_num(valor):
    return "-" if valor is None else TEXTO(format(valor, "g"))


# --------------------------------------------------------------------------
# Lectura de lo que ya existe
# --------------------------------------------------------------------------

def codigos_existentes(base):
    """Códigos ya usados: se leen de los nombres de carpeta y de los ficha.yaml."""
    encontrados = set()
    try:
        nombres = os.listdir(base)
    except OSError:
        return encontrados

    pat_carpeta = re.compile(r"^MAO-([IVXLCDM]+)-(\d{2})(?:_|$)")
    pat_yaml = re.compile(r'^codigo:\s*["\']?(MAO-[IVXLCDM]+-\d{2})', re.M)

    for nombre in nombres:
        nombre = a_texto(nombre)
        ruta = os.path.join(base, nombre)
        if not os.path.isdir(ruta):
            continue
        m = pat_carpeta.match(nombre)
        if m:
            encontrados.add("MAO-%s-%s" % (m.group(1), m.group(2)))
        ficha = os.path.join(ruta, "ficha.yaml")
        if os.path.isfile(ficha):
            try:
                with io.open(ficha, "r", encoding="utf-8") as fh:
                    texto = fh.read()
                for cm in pat_yaml.finditer(texto):
                    encontrados.add(cm.group(1))
            except (IOError, OSError, UnicodeDecodeError):
                pass
    return encontrados


def siguiente_numero(codigos, romano):
    nums = []
    for codigo in codigos:
        m = fullmatch(r"MAO-([IVXLCDM]+)-(\d{2})", codigo)
        if m and m.group(1) == romano:
            nums.append(int(m.group(2)))
    return max(nums) + 1 if nums else 1


# --------------------------------------------------------------------------
# Preguntas
# --------------------------------------------------------------------------

def pedir_texto_requerido(mensaje):
    while True:
        valor = leer(mensaje).strip()
        if valor:
            return valor
        print("  Este dato no puede estar vacío.")


def resolver_nombre(nombre):
    """Asegura que el nombre esté en database.csv; devuelve sus datos."""
    dato = db.buscar_o_obtener(nombre, consultar_internet=db.preguntar_en_consola)
    if dato["origen"] == "database.csv":
        print("  En database.csv: %s" % (dato["smiles"] or "(sin SMILES)"))
        return dato

    if dato["origen"] == "PubChem":
        print("  Encontrado en PubChem: %s" % dato["smiles"])
    elif dato["origen"] == "sin consultar":
        print("  No se consultó internet.")
    else:
        print("  PubChem no lo encontró.")
    smiles = dato["smiles"]
    if not smiles:
        smiles = leer("  SMILES para '%s' (Enter para saltear): " % nombre).strip()
    try:
        if db.agregar(nombre, smiles, dato["sinonimos"]):
            print("  Agregado a database.csv: %s" % nombre)
        else:
            print("  Aviso: no se pudo agregar %s al CSV" % nombre)
    except (IOError, OSError) as exc:
        print("  Aviso: no se pudo escribir database.csv: %s" % exc)
    dato["smiles"] = smiles
    return dato


def pedir_decimal(mensaje):
    """Pide un número; Enter -> None; números con coma o punto."""
    while True:
        valor = leer(mensaje).strip()
        if not valor:
            return None
        try:
            return parse_decimal(valor)
        except ValueError:
            print("  Número no válido. Ejemplos: 1,5 / 1.5 / 0,25")


def pedir_codigo(existentes):
    # 1) Cuaderno en romanos
    while True:
        romano = leer("Cuaderno (números romanos, ej. I, II, III): ").strip().upper()
        if not romano:
            print("  Tenés que indicar el cuaderno.")
            continue
        if not es_romano_valido(romano):
            print("  Romano no válido. Ejemplos: I, II, III, IV, V, VI...")
            continue
        break

    sugerencia = "MAO-%s-%02d" % (romano, siguiente_numero(existentes, romano))
    print("  Sugerencia: %s (siguiente número libre en el cuaderno %s)" % (sugerencia, romano))

    # 2) Código (acepta la sugerencia, solo el número, o el código completo)
    while True:
        entrada = leer("Código [%s]: " % sugerencia).strip().upper()
        if not entrada:
            codigo = sugerencia
        elif fullmatch(r"\d+", entrada):
            codigo = "MAO-%s-%02d" % (romano, int(entrada))
        else:
            codigo = entrada.replace(" ", "")

        m = fullmatch(r"MAO-([IVXLCDM]+)-(\d{2})", codigo)
        if not m:
            print("  Formato incorrecto. Debe ser como MAO-I-01 (dos dígitos).")
            continue
        if not es_romano_valido(m.group(1)):
            print("  El número romano no es válido (ej. I, II, III, IV...).")
            continue
        if codigo in existentes:
            print("  El código %s ya existe. Elegí otro." % codigo)
            continue
        return codigo


def pedir_descripcion(base, codigo):
    while True:
        desc = leer("Descripción corta para la carpeta (ej. Bromación de acetofenona): ").strip()
        if not desc:
            print("  La descripción no puede estar vacía.")
            continue
        slug = slugify(desc)
        if not slug:
            print("  No se pudo generar un nombre válido. Probá con otras palabras.")
            continue
        nombre_carpeta = "%s_%s" % (codigo, slug)
        if os.path.exists(os.path.join(base, nombre_carpeta)):
            print("  Ya existe la carpeta %s. Probá con otra descripción." % nombre_carpeta)
            continue
        return desc, nombre_carpeta


def pedir_reactivos():
    reactivos = []
    print("Reactivos (línea vacía para terminar):")
    i = 1
    while True:
        nombre = leer("  Reactivo %d - nombre: " % i).strip()
        if not nombre:
            break
        resolver_nombre(nombre)
        equivalente = pedir_decimal("    Equivalentes (Enter para saltear): ")
        mmol = pedir_decimal("    mmol (Enter para saltear): ")
        reactivos.append({"nombre": nombre, "equivalentes": equivalente, "mmol": mmol})
        i += 1
    return reactivos


def pedir_atmosfera():
    opciones = {"AIRE": "aire", "AIR": "aire", "N2": "N2", "AR": "Ar"}
    while True:
        valor = leer("Atmósfera [aire/N2/Ar] (Enter = aire): ").strip()
        if not valor:
            return "aire"
        if valor.upper() in opciones:
            return opciones[valor.upper()]
        print("  Opciones válidas: aire, N2, Ar.")


def pedir_estado():
    print("Estados disponibles:")
    for i, estado in enumerate(ESTADOS, 1):
        print("  %d) %s" % (i, estado))
    while True:
        valor = leer("Estado [1-%d] (Enter = %s): " % (len(ESTADOS), ESTADO_POR_DEFECTO)).strip()
        if not valor:
            return ESTADO_POR_DEFECTO
        if valor.isdigit() and 1 <= int(valor) <= len(ESTADOS):
            return ESTADOS[int(valor) - 1]
        for estado in ESTADOS:
            if valor.lower() == estado.lower():
                return estado
        print("  Elegí un número de la lista o escribí el nombre del estado.")


def confirmar():
    while True:
        respuesta = leer("\xbfGuardar? (s/n): ").strip().lower()
        if respuesta in ("s", "si", "sí"):
            return True
        if respuesta in ("n", "no"):
            return False
        print("  Respondé s (sí) o n (no).")


def pedir_carpeta_datos(raiz):
    """Elige Reacciones_prueba/ (desarrollo) o Reacciones/ (datos reales)."""
    while True:
        respuesta = leer("\xbfUsar carpeta de pruebas Reacciones_prueba? (s/n, Enter = s): ").strip().lower()
        if not respuesta or respuesta in ("s", "si", "sí"):
            nombre = "Reacciones_prueba"
        elif respuesta in ("n", "no"):
            nombre = "Reacciones"
        else:
            print("  Respondé s (sí) o n (no).")
            continue
        return os.path.join(raiz, nombre)


# --------------------------------------------------------------------------
# Resumen, YAML y guardado
# --------------------------------------------------------------------------

def mostrar_resumen(d):
    print()
    print("=" * 56)
    print("RESUMEN")
    print("=" * 56)
    print("Código:       %s" % d["codigo"])
    print("Carpeta:      %s/%s/" % (d["carpeta_datos"], d["nombre_carpeta"]))
    print("Reacción:     %s" % d["nombre"])
    print("Fecha:        %s" % d["fecha"])
    print("Producto:     %s" % d["producto"])
    print("  Sinónimos:  %s" % (", ".join(d["sinonimos"]) if d["sinonimos"] else "-"))
    print("  SMILES:     %s" % (d["smiles"] or "-"))
    if d["reactivos"]:
        print("Reactivos:")
        for i, r in enumerate(d["reactivos"], 1):
            print("  %d. %-24s eq: %-6s mmol: %s" % (
                i, r["nombre"], fmt_num(r["equivalentes"]), fmt_num(r["mmol"])))
    else:
        print("Reactivos:    -")
    print("Solvente:     %s" % (d["solvente"] or "-"))
    print("Atmósfera:    %s" % d["atmosfera"])
    print("Temperatura:  %s" % (d["temperatura"] or "-"))
    print("Tiempo:       %s" % (d["tiempo"] or "-"))
    print("Rendimiento:  %s" % (d["rendimiento"] or "-"))
    print("Estado:       %s" % d["estado"])
    print("Otro/coment.: %s" % (d["otro_comentario"] or "-"))
    print("=" * 56)


def construir_yaml(d):
    lineas = [
        "codigo: " + yq(d["codigo"]),
        "nombre: " + yq(d["nombre"]),
        "fecha: " + yq(d["fecha"]),
        "descripcion: " + yq(d["descripcion"]),
        "carpeta: " + yq(d["nombre_carpeta"]),
        "producto_esperado:",
        "  nombre: " + yq(d["producto"]),
    ]
    if d["sinonimos"]:
        lineas.append("  sinonimos:")
        for sinonimo in d["sinonimos"]:
            lineas.append("    - " + yq(sinonimo))
    else:
        lineas.append("  sinonimos: []")
    lineas.append("  smiles: " + yq(d["smiles"]))

    if d["reactivos"]:
        lineas.append("reactivos:")
        for r in d["reactivos"]:
            lineas.append("  - nombre: " + yq(r["nombre"]))
            lineas.append("    equivalentes: " + ynum(r["equivalentes"]))
            lineas.append("    mmol: " + ynum(r["mmol"]))
    else:
        lineas.append("reactivos: []")

    lineas += [
        "solvente: " + yq(d["solvente"]),
        "atmosfera: " + yq(d["atmosfera"]),
        "temperatura: " + yq(d["temperatura"]),
        "tiempo: " + yq(d["tiempo"]),
        "rendimiento: " + yq(d["rendimiento"]),
        "estado: " + yq(d["estado"]),
        "otro_comentario: " + yq(d["otro_comentario"]),
    ]
    return "\n".join(lineas) + "\n"


def guardar(d, base):
    ruta = os.path.join(base, d["nombre_carpeta"])
    ruta_ficha = os.path.join(ruta, "ficha.yaml")
    creado = False
    creado_base = False

    def limpiar():
        # Solo borramos lo que nosotros acabamos de crear.
        if creado:
            shutil.rmtree(ruta, ignore_errors=True)
        if creado_base:
            try:
                os.rmdir(base)     # solo si quedó vacía
            except OSError:
                pass

    try:
        if not os.path.isdir(base):
            os.makedirs(base)      # se crea recién al confirmar el guardado
            creado_base = True
        os.makedirs(ruta)          # exist_ok=False: nunca sobrescribe
        creado = True
        for subcarpeta in ("RMN", "CGMS", "otros"):
            os.mkdir(os.path.join(ruta, subcarpeta))
        # O_EXCL: falla si alguien creó el archivo mientras tanto.
        fd = os.open(ruta_ficha, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
        with io.open(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(construir_yaml(d))
    except (KeyboardInterrupt, EOFError):
        limpiar()
        print("\nCancelado. No se creó nada.")
        raise SystemExit(1)
    except (IOError, OSError) as exc:
        limpiar()
        print("No se pudo guardar: %s" % exc)
        raise SystemExit(1)
    return ruta


def dibujar_esquema(ruta_ficha, plantilla=2):
    """Genera el esquema 2D; si falla, avisa pero conserva la ficha."""
    try:
        import dibujar_reaccion
        dibujar_reaccion.dibujar(ruta_ficha, plantilla=plantilla,
                                 consultar_internet=db.preguntar_en_consola)
    except Exception as exc:
        print("\nAviso: no se pudo generar el esquema: %s" % exc)
        print("La ficha quedó guardada; podés regenerar el esquema con dibujar_reaccion.py")


# --------------------------------------------------------------------------
# Programa principal
# --------------------------------------------------------------------------

def main():
    plantilla = 2
    if len(sys.argv) > 1 and sys.argv[1] in ("1", "2"):
        plantilla = int(sys.argv[1])
    raiz = os.getcwd()
    print("=== Nueva ficha de reaccion ===")
    print("Ctrl+C en cualquier momento cancela sin crear nada.\n")

    base = pedir_carpeta_datos(raiz)
    print("Guardando en: %s" % a_texto(base))
    print("(la carpeta se crea recién cuando confirmes el guardado)\n")

    existentes = codigos_existentes(base)
    codigo = pedir_codigo(existentes)
    descripcion, nombre_carpeta = pedir_descripcion(base, codigo)

    nombre = pedir_texto_requerido("Nombre de la reacción: ")
    fecha_default = TEXTO(datetime.date.today().isoformat())
    fecha = leer("Fecha [%s]: " % fecha_default).strip() or fecha_default

    producto = pedir_texto_requerido("Nombre del producto esperado: ")
    producto_dato = resolver_nombre(producto)
    sinonimos_crudos = leer("Sinónimos (separados por coma, Enter para saltear): ").strip()
    sinonimos = [s.strip() for s in sinonimos_crudos.split(",") if s.strip()]
    if not sinonimos:
        sinonimos = producto_dato["sinonimos"]
    smiles = (leer("SMILES (opcional, Enter para saltear): ").strip()
              or producto_dato["smiles"])

    reactivos = pedir_reactivos()

    solvente = leer("Solvente (Enter para saltear): ").strip()
    atmosfera = pedir_atmosfera()
    temperatura = leer("Temperatura (Enter para saltear): ").strip()
    tiempo = leer("Tiempo (Enter para saltear): ").strip()
    rendimiento = leer("Rendimiento (Enter para saltear): ").strip()
    estado = pedir_estado()
    otro_comentario = leer("Otro / comentario (Enter para saltear): ").strip()

    datos = {
        "codigo": codigo,
        "carpeta_datos": os.path.basename(base),
        "descripcion": descripcion,
        "nombre_carpeta": nombre_carpeta,
        "nombre": nombre,
        "fecha": fecha,
        "producto": producto,
        "sinonimos": sinonimos,
        "smiles": smiles,
        "reactivos": reactivos,
        "solvente": solvente,
        "atmosfera": atmosfera,
        "temperatura": temperatura,
        "tiempo": tiempo,
        "rendimiento": rendimiento,
        "estado": estado,
        "otro_comentario": otro_comentario,
    }

    mostrar_resumen(datos)
    if not confirmar():
        print("\nNo se guardó nada.")
        return

    ruta = guardar(datos, base)
    print("\nListo. Ficha creada en:")
    print("  %s" % os.path.join(ruta, "ficha.yaml"))
    print("  %s" % os.path.join(ruta, "RMN"))
    print("  %s" % os.path.join(ruta, "CGMS"))
    print("  %s" % os.path.join(ruta, "otros"))
    print("")
    dibujar_esquema(os.path.join(ruta, "ficha.yaml"), plantilla)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado. No se creó nada.")
