# Contexto del Proyecto_Visualizador

## Objetivo
Registrar y consultar reacciones de síntesis orgánica en una sola PC con Windows.
Los datos son archivos: una carpeta por reacción en `Reacciones/` con su `ficha.yaml`.
No hay base de datos. Uso personal.

## Estado
Todas las etapas de AGENTS.md están hechas (0 a 5). Ideas pendientes en AGENTS.md,
sección "Proyecciones a futuro" (portabilidad, formulario web, masas reales).

## Piezas
- Carga: `nueva.bat` → `nueva_reaccion.py` (preguntas por pasos, `<` para volver,
  validación de fecha y rendimiento, reactivos nuevos a `database.csv` recién al guardar).
  Siempre guarda en `Reacciones/`.
- Dibujo: `dibujar_reaccion.py` + `build_reaction_scheme.py` (RDKit e Indigo) con el
  catálogo `plantillas.py` (1: reactivos como texto, condiciones repartidas; 2: 2.º
  reactivo dibujado sobre la flecha). Abreviaturas en `abreviaturas.csv`.
- Cálculos: `calculos.py` (limitante = menor mmol/eq; empate → menos equivalentes).
- Validador: `validar_fichas.py` (fichas, nombres, CSV, moléculas repetidas).
- Servidor: `servidor.py` en 127.0.0.1:8000 con `web/` (lista, detalle, subida,
  abrir carpeta/programas, Takeout). Acciones protegidas con clave de sesión.
- Configuración: `config.py`. Reglas compartidas: `reglas.py`. Subidas: `subidas.py`.

## Entorno
Python 3.10 con `rdkit`, `pyyaml` y `epam.indigo` (instalación global en esta PC; ver
"Proyecciones a futuro" para pasarlo a un entorno `.venv` del proyecto).
Repositorio privado: https://github.com/maochoa43/Proyecto_Visualizador
