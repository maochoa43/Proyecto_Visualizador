#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
database_reactivos.py

Busca reactivos/productos en database.csv y, si faltan, obtiene el SMILES
con PubChem (solo si el usuario lo autoriza). Sirve de apoyo a nueva_reaccion.py.
NO borra filas. Agrega filas nuevas, y a una fila existente solo puede
sumarle sinónimos (agregar_sinonimo, con copia .bak antes).
Nunca agrega una fila cuya molécula (SMILES) ya existe con otro nombre.
"""

import csv
import io
import json
import os
import re
import shutil
import time
import unicodedata
from urllib.parse import quote
from urllib.request import Request, urlopen

try:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
except ImportError:      # sin RDKit no se pueden comparar moléculas por SMILES
    Chem = None

BASE = os.path.dirname(os.path.abspath(__file__))
CSV = os.path.join(BASE, "database.csv")
MAPA_ENGL = [
    ("pirazol", "pyrazole"), ("imidazol", "imidazole"),
    ("benzimidazol", "benzimidazole"),
    ("indol", "indole"), ("hidrazina", "hydrazine"),
    ("vainill", "vanill"), ("cinam", "cinnam"),
    ("aldehido", "aldehyde"), ("anilina", "aniline"),
    ("toluidina", "toluidine"), ("sulfonilo", "sulfonyl"),
    ("cloro", "chloro"), ("bromo", "bromo"), ("iodo", "iodo"),
    ("fluoro", "fluoro"), ("metil", "methyl"), ("etil", "ethyl"),
    ("fenil", "phenyl"), ("ciano", "cyano"), ("acido", "acid"),
    ("hidroxi", "hydroxy"), ("metoxi", "methoxy"), ("tiourea", "thiourea"),
]

# --- Filtro de sinónimos (integrado desde paso0_sinonimos.py) ---
ID_PAT = re.compile(
    r"(?i)\b(schebl|chembl|dtxsid|dtxcid|nsc|mfcd|zinc|akos|en300|inchi|"
    r"cas|unii|refchem|einecs|fema|ai3|hsdb|tox21|ncgc|mls|smssf|z\d{4,})"
)
ID_PAT_2 = re.compile(r"^[A-Z]{1,5}[- ]?\d{2,}")
CAS_PAT = re.compile(r"^\d{2,}-\d{2}-\d$")

PALABRAS_PROHIBIDAS = [
    "solution", "impurity", "standard", "analytical", "reagent", "natural",
    "certified", "reference", "for synthesis", "tracecert", "in methanol",
    "laboratory", "chemical", "kit", "mixture", "inverted exclamation",
    "microg", "in water", "in acetonitrile", "in thf", "liquid or solid",
    "crs", " ffc", "nat ex", "vetec", "reagent grade", "1m in", " >= ",
]
PALABRAS_QUIMICAS = [
    "acid", "aldehyde", "alcohol", "amine", "aniline", "benzene", "benzyl",
    "bromide", "bromo", "butyl", "carbaldehyde", "chloride", "chloro",
    "cyan", "cyclo", "ether", "ethanone", "fluoride", "fluoro", "formyl",
    "furan", "hydrazine", "hydroxy", "iodide", "iodo", "ketone", "methyl",
    "methoxy", "nitrile", "phenol", "phenyl", "pyrrole", "sulfone",
    "sulfonyl", "thiourea", "toluidine", "trifluoro", "acetyl",
]
MAPA_NOMBRES = [
    ("hidrazina", "hydrazine"), ("vainill", "vanill"), ("cinam", "cinnam"),
    ("aldehido", "aldehyde"), ("anilina", "aniline"), ("toluidina", "toluidine"),
    ("sulfonilo", "sulfonyl"), ("cloro", "chloro"), ("bromo", "bromo"),
    ("iodo", "iodo"), ("fluoro", "fluoro"), ("metil", "methyl"),
    ("etil", "ethyl"), ("fenil", "phenyl"), ("ciano", "cyano"),
    ("nitro", "nitro"), ("acido", "acid"), ("hidroxi", "hydroxy"),
    ("metoxi", "methoxy"), ("terbutil", "tert-butyl"),
    ("tiourea", "thiourea"), ("acetofenona", "acetophenone"),
    ("furfural", "furfural"), ("pirrol", "pyrrole"),
]


def sin_tildes(texto):
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in texto if not unicodedata.combining(c))


def _texto_ingles(nombre):
    texto = sin_tildes(nombre.lower()).replace("_", " ").replace("-", " ")
    for es, en in MAPA_NOMBRES:
        texto = texto.replace(es, en)
    return re.sub(r"\s+", " ", texto).strip()


def raiz_ingles(nombre):
    tokens = re.findall(r"[a-z]{4,}", _texto_ingles(nombre))
    return tokens[0][:5] if tokens else ""


def puntuar_sinonimo(candidato, nombre):
    """Descarta marcas comerciales y prioriza nombres químicos."""
    s = candidato.lower()
    puntos = 0
    if any(palabra in s for palabra in PALABRAS_QUIMICAS):
        puntos += 3
    raiz = raiz_ingles(nombre)
    if raiz and raiz in s.replace("-", " ").replace(",", " "):
        puntos += 3
    if re.search(r"\s\d{2,}$", s):          # "Oxytreat 35"
        return -10
    palabras = re.findall(r"[a-z]{3,}", s)
    if len(palabras) == 1 and puntos == 0 and len(palabras[0]) < 12:  # "Levoxine"
        return -10
    return puntos


def sinonimo_util(candidato):
    s = candidato.strip()
    if len(s) < 4 or len(s) > 60:
        return False
    if not re.search(r"[A-Za-z]{3,}", s) or not re.search(r"[a-z]", s):
        return False
    if CAS_PAT.match(s) or ID_PAT_2.match(s) or ID_PAT.search(s):
        return False
    if any(m in s.lower() for m in PALABRAS_PROHIBIDAS):
        return False
    if any(ch in s for ch in "=[]#%;"):
        return False
    if re.match(r"^\d", s) and not re.search(r"[A-Za-z]{3,}", s[:12]):
        return False
    return True


def pedir_sinonimos(smiles, nombre=None):
    """Sinónimos de PubChem por SMILES (o por nombre si la ruta falla)."""
    url = ("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/smiles/"
           + quote(smiles, safe="") + "/synonyms/JSON")
    if "/" in smiles and nombre:
        url = ("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
               + quote(_texto_ingles(nombre), safe="") + "/synonyms/JSON")
    ultimo_error = None
    for intento in (1, 2):
        try:
            peticion = Request(url, headers={"User-Agent": "visualizador-local/1.0"})
            with urlopen(peticion, timeout=25) as respuesta:
                datos = json.loads(respuesta.read().decode("utf-8"))
            info = datos["InformationList"]["Information"]
            if not info:
                return []
            return info[0].get("Synonym", [])
        except Exception as exc:
            ultimo_error = exc
            if intento == 1:
                time.sleep(1.0)
    raise ultimo_error


def normalizar(texto):
    """Clave de comparación: sin tildes, minúsculas, guiones/espacios unificados."""
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    # Unifica "4bromo..." con "4-bromo..." y "cf3" con "cf 3".
    texto = re.sub(r"(\d)([a-z])", r"\1 \2", texto)
    texto = re.sub(r"([a-z])(\d)", r"\1 \2", texto)
    return " ".join(texto.split())


def nombre_ingles(nombre):
    texto = normalizar(nombre)
    for es, en in MAPA_ENGL:
        texto = texto.replace(es, en)
    return texto.strip()


def leer_filas():
    with io.open(CSV, "r", encoding="utf-8") as fh:
        return [fila for fila in csv.reader(fh)]


def _compacto(texto):
    """'2-bromo anilina' y '2bromoanilina' -> '2bromoanilina'."""
    return normalizar(texto).replace(" ", "")


def _sinonimos_de(fila):
    return [s.strip() for s in (fila[2] if len(fila) > 2 else "").split(";") if s.strip()]


def _como_dato(fila):
    return {"nombre": fila[0], "smiles": fila[1].strip(), "sinonimos": _sinonimos_de(fila)}


def canonico(smiles):
    """SMILES canónico (misma molécula -> mismo texto), o None si no se puede."""
    if Chem is None or not smiles or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles.strip())
    return Chem.MolToSmiles(mol) if mol is not None else None


def buscar(nombre):
    """Devuelve {'nombre','smiles','sinonimos'} o None.

    Compara el nombre y los sinónimos sin importar mayúsculas, tildes,
    espacios ni guiones."""
    clave = _compacto(nombre)
    if not clave:
        return None
    for fila in leer_filas()[1:]:
        if len(fila) < 2:
            continue
        if any(_compacto(c) == clave for c in [fila[0]] + _sinonimos_de(fila)):
            return _como_dato(fila)
    return None


def buscar_por_smiles(smiles):
    """Fila con la misma molécula (aunque el SMILES esté escrito distinto), o None."""
    objetivo = canonico(smiles)
    if objetivo is None:
        return None
    for fila in leer_filas()[1:]:
        if len(fila) >= 2 and canonico(fila[1]) == objetivo:
            return _como_dato(fila)
    return None


def _fin_de_linea(crudo):
    return "\r\n" if "\r\n" in crudo else "\n"


def agregar(nombre, smiles, sinonimos=None):
    """Agrega una fila nueva. Nunca modifica las existentes.

    No agrega si el nombre ya existe o si la molécula ya está con otro nombre
    (en ese caso hay que usar agregar_sinonimo)."""
    nombre = nombre.strip()
    if not nombre or buscar(nombre):
        return False
    if smiles and smiles.strip() and buscar_por_smiles(smiles):
        return False
    sinonimos = sinonimos or []
    fila = [nombre, smiles.strip(), ";".join(s for s in sinonimos if s and s.strip())]
    with io.open(CSV, "r", encoding="utf-8", newline="") as fh:
        crudo = fh.read()
    fin = _fin_de_linea(crudo)
    salida = io.StringIO()
    csv.writer(salida, lineterminator=fin).writerow(fila)
    with io.open(CSV, "a", encoding="utf-8", newline="") as fh:
        if crudo and not crudo.endswith(("\n", "\r")):
            fh.write(fin)              # que la fila nueva no quede pegada a la última
        fh.write(salida.getvalue())
    return True


def con_sinonimo(filas, nombre_fila, sinonimo):
    """Devuelve (filas_nuevas, cambio) con 'sinonimo' sumado a la fila 'nombre_fila'.

    No modifica la lista recibida. No duplica: si el sinónimo ya está (o es el
    nombre de la fila), devuelve cambio=False. Nunca quita nada."""
    clave_fila = _compacto(nombre_fila)
    clave_sin = _compacto(sinonimo)
    nuevas = [list(f) for f in filas]
    for fila in nuevas[1:]:
        if len(fila) >= 2 and _compacto(fila[0]) == clave_fila:
            actuales = _sinonimos_de(fila)
            if not clave_sin or clave_sin in {_compacto(s) for s in [fila[0]] + actuales}:
                return nuevas, False
            while len(fila) < 3:
                fila.append("")
            fila[2] = ";".join(actuales + [sinonimo.strip()])
            return nuevas, True
    return nuevas, False


def _respaldar_csv():
    destino = CSV + ".bak"
    n = 2
    while os.path.exists(destino):
        destino = "%s.bak%d" % (CSV, n)
        n += 1
    shutil.copy2(CSV, destino)
    return destino


def agregar_sinonimo(nombre_fila, sinonimo):
    """Suma un sinónimo a una fila existente de database.csv.

    Antes guarda una copia (database.csv.bak, .bak2...). Escribe en un archivo
    temporal y lo reemplaza de una vez, así nunca queda a medio escribir.
    Devuelve True si se agregó."""
    with io.open(CSV, "r", encoding="utf-8", newline="") as fh:
        crudo = fh.read()
    filas = list(csv.reader(io.StringIO(crudo)))
    nuevas, cambio = con_sinonimo(filas, nombre_fila, sinonimo)
    if not cambio:
        return False
    _respaldar_csv()
    salida = io.StringIO()
    csv.writer(salida, lineterminator=_fin_de_linea(crudo)).writerows(nuevas)
    temporal = CSV + ".tmp"
    with io.open(temporal, "w", encoding="utf-8", newline="") as fh:
        fh.write(salida.getvalue())
    os.replace(temporal, CSV)
    return True


def _pedir_pubchem(url):
    peticion = Request(url, headers={"User-Agent": "visualizador-local/1.0"})
    with urlopen(peticion, timeout=20) as respuesta:
        return json.loads(respuesta.read().decode("utf-8"))


def smiles_desde_pubchem(nombre):
    """Devuelve (smiles, sinonimos). Puede devolver ('', [])."""
    nombres = [nombre]
    ingles = nombre_ingles(nombre)
    if ingles and ingles != normalizar(nombre):
        nombres.append(ingles)
    for intento in nombres:
        try:
            url = ("https://pubchem.ncbi.nlm.nih.gov/rest/pug/compound/name/"
                   + quote(intento, safe="")
                   + "/property/CanonicalSMILES,IsomericSMILES/JSON")
            datos = _pedir_pubchem(url)
            props = datos["PropertyTable"]["Properties"][0]
            smiles = props.get("SMILES") or props.get("ConnectivitySMILES") or ""
            if smiles:
                return smiles, sinonimos_desde_pubchem(smiles, nombre)
        except Exception:
            continue
    return "", []


def sinonimos_desde_pubchem(smiles, nombre):
    try:
        crudos = pedir_sinonimos(smiles, nombre)
        utiles = [s for s in crudos
                  if sinonimo_util(s) and puntuar_sinonimo(s, nombre) >= 0]
        utiles.sort(key=lambda s: (-puntuar_sinonimo(s, nombre), crudos.index(s)))
        vistos = set()
        salida = []
        for s in utiles:
            clave = sin_tildes(s).lower()
            if clave not in vistos:
                vistos.add(clave)
                salida.append(s)
            if len(salida) >= 8:
                break
        return salida
    except Exception:
        return []


def preguntar_en_consola(nombre):
    """Pide permiso en la terminal antes de consultar PubChem (internet)."""
    while True:
        try:
            respuesta = input("  '%s' no está en database.csv. ¿Buscarlo en PubChem "
                              "(internet; se envía solo el nombre)? (s/n): " % nombre)
        except EOFError:
            return False
        respuesta = respuesta.strip().lower()
        if respuesta in ("s", "si", "sí"):
            return True
        if respuesta in ("n", "no"):
            return False
        print("  Respondé s (sí) o n (no).")


def buscar_o_obtener(nombre, consultar_internet=None):
    """Busca en el CSV; si no está, puede obtener SMILES y sinónimos desde PubChem.

    consultar_internet: función que recibe el nombre y devuelve True si el
    usuario autoriza la consulta (p. ej. preguntar_en_consola). Si es None,
    NUNCA se consulta internet.
    """
    encontrado = buscar(nombre)
    if encontrado:
        return {
            "nombre": nombre, "smiles": encontrado["smiles"],
            "sinonimos": encontrado["sinonimos"], "origen": "database.csv",
        }

    if consultar_internet is None or not consultar_internet(nombre):
        return {"nombre": nombre, "smiles": "", "sinonimos": [], "origen": "sin consultar"}

    smiles, sinonimos = smiles_desde_pubchem(nombre)
    return {
        "nombre": nombre, "smiles": smiles, "sinonimos": sinonimos,
        "origen": "PubChem" if smiles else "sin SMILES",
    }
