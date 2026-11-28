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
preguntar. Ctrl+C cancela sin crear absolutamente nada (tampoco se agregan
reactivos a database.csv: eso ocurre recién al confirmar el guardado).

En cualquier pregunta, escribir  <  o  atras  vuelve a la pregunta anterior.

Requiere Python 3.
"""

import datetime
import io
import os
import re
import shutil
import sys
import unicodedata

import config
import database_reactivos as db
import plantillas
import reglas
# Números romanos: definidos en reglas.py (compartidos con el validador).
from reglas import es_romano_valido, int_a_roman, roman_a_int  # noqa: F401

# Acentos correctos en la consola de Windows.
for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


# Escribir cualquiera de estas palabras en una pregunta vuelve a la anterior.
PALABRAS_VOLVER = ("<", "atras", "atrás")


class Volver(Exception):
    """El usuario pidió volver a la pregunta anterior."""


def leer(mensaje=""):
    valor = input(mensaje)
    if valor.strip().lower() in PALABRAS_VOLVER:
        raise Volver()
    return valor


def fullmatch(pattern, texto):
    """Se mantiene por compatibilidad con otros módulos; usa re.fullmatch."""
    return re.fullmatch(pattern, texto)


ESTADOS = list(config.ESTADOS)
ESTADO_POR_DEFECTO = config.ESTADO_POR_DEFECTO

# Palabras que se descartan al convertir la descripción en nombre seguro:
# "Bromación de acetofenona" -> "bromacion-acetofenona".
STOPWORDS = {
    "de", "del", "la", "el", "los", "las", "un", "una", "unos", "unas",
    "y", "o", "u", "en", "a", "al", "para", "con", "por", "sin",
    "sobre", "como", "mas",
}

# --------------------------------------------------------------------------
# Utilidades
# --------------------------------------------------------------------------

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
    texto = str(valor)
    texto = texto.replace("\\", "\\\\").replace('"', '\\"')
    texto = texto.replace("\r", "\\r").replace("\n", "\\n").replace("\t", "\\t")
    return '"' + texto + '"'


def ynum(valor):
    if valor is None:
        return "null"
    return repr(float(valor))


def fmt_num(valor):
    return "-" if valor is None else format(valor, "g")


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

    pat_carpeta = re.compile("^" + config.PATRON_CODIGO + r"(?:_|$)")
    pat_yaml = re.compile(r"^codigo:\s*[\"']?" + config.PATRON_CODIGO, re.M)

    for nombre in nombres:
        ruta = os.path.join(base, nombre)
        if not os.path.isdir(ruta):
            continue
        m = pat_carpeta.match(nombre)
        if m:
            encontrados.add(config.formato_codigo(m.group(1), int(m.group(2))))
        ficha = os.path.join(ruta, "ficha.yaml")
        if os.path.isfile(ficha):
            try:
                with io.open(ficha, "r", encoding="utf-8") as fh:
                    texto = fh.read()
                for cm in pat_yaml.finditer(texto):
                    encontrados.add(config.formato_codigo(cm.group(1), int(cm.group(2))))
            except (IOError, OSError, UnicodeDecodeError):
                pass
    return encontrados


def siguiente_numero(codigos, romano):
    nums = []
    for codigo in codigos:
        m = re.fullmatch(config.PATRON_CODIGO, codigo)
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


def resolver_nombre(nombre, pendientes=None):
    """Busca el nombre en database.csv; si no está, obtiene sus datos.

    pendientes: diccionario donde se anotan los nombres nuevos para agregarlos
    a database.csv recién al guardar la ficha (ver escribir_pendientes). Si es
    None, se agregan en el momento (comportamiento anterior).
    """
    if pendientes is not None:
        clave = db.normalizar(nombre)
        for anotado, dato in pendientes.items():
            if db.normalizar(anotado) == clave:
                print("  Ya cargado en esta ficha: %s" % (dato["smiles"] or "(sin SMILES)"))
                return dict(dato)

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
    dato["smiles"] = smiles

    # ¿Es una molécula que ya está en database.csv con otro nombre?
    existente = db.buscar_por_smiles(smiles) if smiles else None
    if existente:
        print("  Es la misma molécula que '%s' (ya está en database.csv)." % existente["nombre"])
        if _confirmar_o_repetir("  ¿Agregar '%s' como sinónimo de '%s'?"
                                % (nombre, existente["nombre"])):
            if pendientes is not None:
                pendientes[nombre] = dict(existente, sinonimo_de=existente["nombre"])
                print("  Se agregará como sinónimo al guardar la ficha.")
            else:
                _agregar_sinonimo(existente["nombre"], nombre)
        existente["origen"] = "database.csv"
        return existente

    if pendientes is not None:
        pendientes[nombre] = dict(dato)
        print("  Se agregará a database.csv al guardar la ficha.")
    else:
        _agregar_a_csv(nombre, smiles, dato["sinonimos"])
    return dato


def _agregar_a_csv(nombre, smiles, sinonimos):
    try:
        if db.agregar(nombre, smiles, sinonimos):
            print("  Agregado a database.csv: %s" % nombre)
        else:
            print("  Aviso: no se pudo agregar %s al CSV" % nombre)
    except (IOError, OSError) as exc:
        print("  Aviso: no se pudo escribir database.csv: %s" % exc)


def _agregar_sinonimo(nombre_fila, sinonimo):
    try:
        if db.agregar_sinonimo(nombre_fila, sinonimo):
            print("  Agregado '%s' como sinónimo de '%s' en database.csv." % (sinonimo, nombre_fila))
    except (IOError, OSError) as exc:
        print("  Aviso: no se pudo escribir database.csv: %s" % exc)


def escribir_pendientes(d):
    """Agrega a database.csv los nombres nuevos que siguen usándose en la ficha
    (como fila nueva o como sinónimo de una molécula que ya estaba).

    Si el usuario volvió atrás y cambió un nombre, el viejo ya no se agrega."""
    usados = {db.normalizar(d["producto"])}
    usados |= {db.normalizar(r["nombre"]) for r in d["reactivos"]}
    for nombre, dato in d["pendientes_csv"].items():
        if db.normalizar(nombre) not in usados:
            continue
        if dato.get("sinonimo_de"):
            _agregar_sinonimo(dato["sinonimo_de"], nombre)
        else:
            _agregar_a_csv(nombre, dato["smiles"], dato["sinonimos"])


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


def pedir_cuaderno():
    """Cuaderno en números romanos."""
    while True:
        romano = leer("Cuaderno (números romanos, ej. I, II, III): ").strip().upper()
        if not romano:
            print("  Tenés que indicar el cuaderno.")
            continue
        if not es_romano_valido(romano):
            print("  Romano no válido. Ejemplos: I, II, III, IV, V, VI...")
            continue
        return romano


def pedir_codigo(existentes, romano=None):
    """Código de la reacción; sugiere el siguiente número libre del cuaderno."""
    if romano is None:
        romano = pedir_cuaderno()
    sugerencia = config.formato_codigo(romano, siguiente_numero(existentes, romano))
    print("  Sugerencia: %s (siguiente número libre en el cuaderno %s)" % (sugerencia, romano))

    # 2) Código (acepta la sugerencia, solo el número, o el código completo)
    while True:
        entrada = leer("Código [%s]: " % sugerencia).strip().upper()
        if not entrada:
            codigo = sugerencia
        elif fullmatch(r"\d+", entrada):
            codigo = config.formato_codigo(romano, int(entrada))
        else:
            codigo = entrada.replace(" ", "")

        m = re.fullmatch(config.PATRON_CODIGO, codigo)
        if not m:
            print("  Formato incorrecto. Debe ser como %s (dos dígitos)." % config.EJEMPLO_CODIGO)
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


def pedir_reactivos(pendientes=None, previos=None):
    """Carga reactivos. Con < : en mmol vuelve a equivalentes, en equivalentes
    vuelve al nombre, y en el nombre quita el último reactivo cargado (si no hay
    ninguno, vuelve a la pregunta anterior).

    previos: reactivos ya cargados (cuando se vuelve a esta pregunta desde una
    posterior); se conservan y se puede seguir agregando o quitando.
    """
    reactivos = list(previos or [])
    print("Reactivos (línea vacía para terminar; < quita el último):")
    for i, r in enumerate(reactivos, 1):
        print("  %d. %s (eq: %s, mmol: %s)" % (i, r["nombre"], fmt_num(r["equivalentes"]),
                                              fmt_num(r["mmol"])))
    while True:
        i = len(reactivos) + 1
        try:
            nombre = leer("  Reactivo %d - nombre: " % i).strip()
        except Volver:
            if not reactivos:
                raise                     # vuelve a la pregunta anterior
            quitado = reactivos.pop()
            print("  Se quitó el reactivo %d (%s)." % (i - 1, quitado["nombre"]))
            continue
        if not nombre:
            return reactivos
        try:
            resolver_nombre(nombre, pendientes)
        except Volver:
            continue                      # < en el SMILES: vuelve a pedir el nombre
        cantidades = _pedir_cantidades()
        if cantidades is None:
            continue                      # < en equivalentes: vuelve a pedir el nombre
        equivalente, mmol = cantidades
        reactivos.append({"nombre": nombre, "equivalentes": equivalente, "mmol": mmol})


def _pedir_cantidades():
    """(equivalentes, mmol); None si el usuario volvió al nombre."""
    while True:
        try:
            equivalente = pedir_decimal("    Equivalentes (Enter para saltear): ")
        except Volver:
            return None
        try:
            mmol = pedir_decimal("    mmol (Enter para saltear): ")
        except Volver:
            continue                      # vuelve a equivalentes
        return equivalente, mmol


def pedir_atmosfera():
    opciones = {a.upper(): a for a in config.ATMOSFERAS}
    opciones.setdefault("AIR", "aire")
    lista = "/".join(config.ATMOSFERAS)
    while True:
        valor = leer("Atmósfera [%s] (Enter = %s): " % (lista, config.ATMOSFERA_POR_DEFECTO)).strip()
        if not valor:
            return config.ATMOSFERA_POR_DEFECTO
        if valor.upper() in opciones:
            return opciones[valor.upper()]
        print("  Opciones válidas: %s." % ", ".join(config.ATMOSFERAS))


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


def preguntar_si_no(mensaje):
    while True:
        respuesta = leer(mensaje + " (s/n): ").strip().lower()
        if respuesta in ("s", "si", "sí"):
            return True
        if respuesta in ("n", "no"):
            return False
        print("  Respondé s (sí) o n (no).")


def pedir_fecha():
    """Fecha AAAA-MM-DD real (Enter = hoy); pide confirmar si es futura."""
    hoy = datetime.date.today()
    while True:
        texto = leer("Fecha [%s]: " % hoy.isoformat()).strip() or hoy.isoformat()
        fecha = reglas.fecha_valida(texto)
        if fecha is None:
            print("  Fecha no válida. Usá el formato AAAA-MM-DD (ej. %s)." % hoy.isoformat())
            continue
        if fecha > hoy and not _confirmar_o_repetir("  La fecha %s está en el futuro. ¿Es correcta?"
                                                    % fecha.isoformat()):
            continue
        return fecha.isoformat()


def _confirmar_o_repetir(mensaje):
    """Sí/no dentro de una pregunta: < cuenta como 'no' (vuelve a pedir el mismo dato)."""
    try:
        return preguntar_si_no(mensaje)
    except Volver:
        return False


def pedir_rendimiento():
    """Texto libre (ej. 85 %, trazas); si es un número fuera de 0-100 % pide confirmar."""
    while True:
        texto = leer("Rendimiento (Enter para saltear): ").strip()
        if reglas.rendimiento_en_rango(texto):
            return texto
        if _confirmar_o_repetir("  El rendimiento %s está fuera de 0-100 %%. ¿Es correcto?" % texto):
            return texto


def confirmar():
    while True:
        respuesta = leer("\xbfGuardar? (s/n, < para volver y corregir): ").strip().lower()
        if respuesta in ("s", "si", "sí"):
            return True
        if respuesta in ("n", "no"):
            return False
        print("  Respondé s (sí) o n (no).")


def pedir_plantilla(argumento=None):
    """Plantilla de dibujo: la del argumento (si es válida) o se pregunta."""
    if argumento is not None:
        if plantillas.es_valida(argumento):
            return plantillas.obtener(argumento).numero
        print("  La plantilla '%s' no existe." % argumento)
    print("Plantillas de dibujo:")
    for numero in plantillas.numeros_disponibles():
        p = plantillas.PLANTILLAS[numero]
        print("  %d) %s: %s" % (numero, p.nombre, p.descripcion))
    disponibles = "/".join(str(n) for n in plantillas.numeros_disponibles())
    while True:
        valor = leer("Plantilla [%s] (Enter = %d): " % (disponibles, plantillas.POR_DEFECTO)).strip()
        if not valor:
            return plantillas.POR_DEFECTO
        if plantillas.es_valida(valor):
            return plantillas.obtener(valor).numero
        print("  Elegí un número de la lista.")


def pedir_carpeta_datos(raiz):
    """Elige Reacciones_prueba/ (desarrollo) o Reacciones/ (datos reales)."""
    while True:
        respuesta = leer("\xbfUsar carpeta de pruebas %s? (s/n, Enter = s): "
                         % config.CARPETA_PRUEBAS).strip().lower()
        if not respuesta or respuesta in ("s", "si", "sí"):
            nombre = config.CARPETA_PRUEBAS
        elif respuesta in ("n", "no"):
            nombre = config.CARPETA_REAL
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
    print("Plantilla:    %s" % d["plantilla"])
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
        "plantilla: %d" % d["plantilla"],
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
        for subcarpeta in config.SUBCARPETAS:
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


def dibujar_esquema(ruta_ficha, plantilla):
    """Genera el esquema 2D; si falla, avisa pero conserva la ficha."""
    try:
        import dibujar_reaccion
        dibujar_reaccion.dibujar(ruta_ficha, plantilla=plantilla,
                                 consultar_internet=db.preguntar_en_consola)
    except Exception as exc:
        print("\nAviso: no se pudo generar el esquema: %s" % exc)
        print("La ficha quedó guardada; podés regenerar el esquema con dibujar_reaccion.py")


# --------------------------------------------------------------------------
# Pasos: una pregunta por paso. Cada paso guarda su respuesta en el
# diccionario d. Con < (o atras) se vuelve al paso anterior.
# --------------------------------------------------------------------------

def paso_plantilla(d):
    d["plantilla"] = pedir_plantilla()


def paso_carpeta(d):
    base = pedir_carpeta_datos(d["raiz"])
    d["base"] = base
    d["carpeta_datos"] = os.path.basename(base)
    d["existentes"] = codigos_existentes(base)
    print("  Guardando en: %s (la carpeta se crea recién al confirmar)" % base)


def paso_cuaderno(d):
    d["romano"] = pedir_cuaderno()


def paso_codigo(d):
    d["codigo"] = pedir_codigo(d["existentes"], d["romano"])


def paso_descripcion(d):
    d["descripcion"], d["nombre_carpeta"] = pedir_descripcion(d["base"], d["codigo"])


def paso_nombre(d):
    d["nombre"] = pedir_texto_requerido("Nombre de la reacción: ")


def paso_fecha(d):
    d["fecha"] = pedir_fecha()


def paso_producto(d):
    while True:
        producto = pedir_texto_requerido("Nombre del producto esperado: ")
        try:
            d["producto_dato"] = resolver_nombre(producto, d["pendientes_csv"])
        except Volver:
            continue        # < en el SMILES del producto: vuelve a pedir el nombre
        d["producto"] = producto
        return


def paso_sinonimos(d):
    crudos = leer("Sinónimos (separados por coma, Enter para saltear): ").strip()
    sinonimos = [s.strip() for s in crudos.split(",") if s.strip()]
    d["sinonimos"] = sinonimos or d["producto_dato"]["sinonimos"]


def paso_smiles(d):
    d["smiles"] = (leer("SMILES (opcional, Enter para saltear): ").strip()
                   or d["producto_dato"]["smiles"])


def paso_reactivos(d):
    d["reactivos"] = pedir_reactivos(d["pendientes_csv"], d.get("reactivos"))


def paso_solvente(d):
    d["solvente"] = leer("Solvente (Enter para saltear): ").strip()


def paso_atmosfera(d):
    d["atmosfera"] = pedir_atmosfera()


def paso_temperatura(d):
    d["temperatura"] = leer("Temperatura (Enter para saltear): ").strip()


def paso_tiempo(d):
    d["tiempo"] = leer("Tiempo (Enter para saltear): ").strip()


def paso_rendimiento(d):
    d["rendimiento"] = pedir_rendimiento()


def paso_estado(d):
    d["estado"] = pedir_estado()


def paso_comentario(d):
    d["otro_comentario"] = leer("Otro / comentario (Enter para saltear): ").strip()


def paso_confirmar(d):
    mostrar_resumen(d)
    d["guardar"] = confirmar()


PASOS = [
    ("Plantilla de dibujo", paso_plantilla),
    ("Carpeta de datos", paso_carpeta),
    ("Cuaderno", paso_cuaderno),
    ("Código", paso_codigo),
    ("Descripción", paso_descripcion),
    ("Nombre de la reacción", paso_nombre),
    ("Fecha", paso_fecha),
    ("Producto esperado", paso_producto),
    ("Sinónimos", paso_sinonimos),
    ("SMILES del producto", paso_smiles),
    ("Reactivos", paso_reactivos),
    ("Solvente", paso_solvente),
    ("Atmósfera", paso_atmosfera),
    ("Temperatura", paso_temperatura),
    ("Tiempo", paso_tiempo),
    ("Rendimiento", paso_rendimiento),
    ("Estado", paso_estado),
    ("Comentario", paso_comentario),
    ("Resumen y guardado", paso_confirmar),
]


def ejecutar_pasos(pasos, d):
    """Recorre los pasos en orden; ante < retrocede uno."""
    i = 0
    while i < len(pasos):
        try:
            pasos[i][1](d)
            i += 1
        except Volver:
            if i == 0:
                print("  Esta es la primera pregunta; no hay una anterior.")
            else:
                i -= 1
                print("  <- Volviendo a: %s" % pasos[i][0])
    return d


# --------------------------------------------------------------------------
# Programa principal
# --------------------------------------------------------------------------

def main():
    print("=== Nueva ficha de reaccion ===")
    print("Ctrl+C en cualquier momento cancela sin crear nada.")
    print("Para volver a la pregunta anterior escribí  <  o  atras.\n")

    d = {"raiz": os.getcwd(), "pendientes_csv": {}}
    pasos = list(PASOS)
    argumento = sys.argv[1] if len(sys.argv) > 1 else None
    if argumento is not None and plantillas.es_valida(argumento):
        d["plantilla"] = plantillas.obtener(argumento).numero
        pasos = pasos[1:]           # la plantilla vino como argumento: no se pregunta
    elif argumento is not None:
        print("  La plantilla '%s' no existe." % argumento)

    ejecutar_pasos(pasos, d)
    if not d["guardar"]:
        print("\nNo se guardó nada.")
        return

    ruta = guardar(d, d["base"])
    escribir_pendientes(d)          # recién ahora se tocan database.csv
    print("\nListo. Ficha creada en:")
    print("  %s" % os.path.join(ruta, "ficha.yaml"))
    for subcarpeta in config.SUBCARPETAS:
        print("  %s" % os.path.join(ruta, subcarpeta))
    print("")
    dibujar_esquema(os.path.join(ruta, "ficha.yaml"), d["plantilla"])


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("\nCancelado. No se creó nada.")
