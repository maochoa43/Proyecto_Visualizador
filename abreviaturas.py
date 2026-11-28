#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
abreviaturas.py

Convierte nombres de reactivos en su abreviatura habitual para los esquemas:
"terbutoxido de potasio" -> "KOtBu", "metanol" -> "MeOH".

La lista está en abreviaturas.csv (abreviatura, nombres separados por ";", SMILES).
Se puede editar con Excel o el Bloc de notas para agregar más.

Solo usa datos locales (abreviaturas.csv y database.csv): no consulta internet.
"""

from __future__ import print_function, unicode_literals

import csv
import io
import os

import database_reactivos as db

RUTA_CSV = os.path.join(os.path.dirname(os.path.abspath(__file__)), "abreviaturas.csv")

try:
    from rdkit import Chem, RDLogger
    RDLogger.DisableLog("rdApp.*")
except ImportError:
    Chem = None

_tablas = None


def _canonico(smiles):
    """SMILES canónico (para comparar moléculas escritas distinto), o None."""
    if Chem is None or not smiles or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles.strip())
    return Chem.MolToSmiles(mol) if mol is not None else None


def _cargar():
    """Lee abreviaturas.csv una sola vez: (por_nombre, por_smiles)."""
    global _tablas
    if _tablas is not None:
        return _tablas
    por_nombre, por_smiles = {}, {}
    try:
        with io.open(RUTA_CSV, "r", encoding="utf-8") as fh:
            for fila in csv.DictReader(fh):
                abrev = (fila.get("abreviatura") or "").strip()
                if not abrev:
                    continue
                nombres = [abrev] + (fila.get("nombres") or "").split(";")
                for nombre in nombres:
                    clave = db.normalizar(nombre)
                    if clave:
                        por_nombre.setdefault(clave, abrev)
                canon = _canonico(fila.get("smiles") or "")
                if canon:
                    por_smiles.setdefault(canon, abrev)
    except (IOError, OSError):
        pass  # sin archivo: simplemente no se abrevia nada
    _tablas = (por_nombre, por_smiles)
    return _tablas


def abreviar(nombre):
    """Devuelve la abreviatura del reactivo, o el mismo nombre si no se conoce."""
    if not nombre or not nombre.strip():
        return nombre
    por_nombre, por_smiles = _cargar()

    # 1) El nombre tal como está en la ficha.
    clave = db.normalizar(nombre)
    if clave in por_nombre:
        return por_nombre[clave]

    # 2) Sinónimos y SMILES guardados en database.csv (solo búsqueda local).
    dato = db.buscar(nombre)
    if dato:
        for candidato in [dato["nombre"]] + dato["sinonimos"]:
            clave = db.normalizar(candidato)
            if clave in por_nombre:
                return por_nombre[clave]
        canon = _canonico(dato["smiles"])
        if canon and canon in por_smiles:
            return por_smiles[canon]

    return nombre
