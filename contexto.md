# Contexto del Proyecto_Visualizador

## Objetivo
Registrar y consultar reacciones de síntesis orgánica en una sola PC con Windows.
Los datos son archivos: una ficha YAML por reacción. No hay base de datos.

## Cómo se usa
1. Abrir una terminal en la carpeta del proyecto.
2. Escribir `nueva.bat`.
3. Elegir plantilla de dibujo: 1 o 2 (Enter = 2).
4. Responder las preguntas: carpeta de pruebas, cuaderno en números romanos,
   código, descripción, nombre de la reacción, fecha, producto, reactivos,
   solvente, atmósfera, temperatura, tiempo, rendimiento, estado y comentario.
5. Al confirmar se crea la carpeta de la reacción con `ficha.yaml`, `esquema.png`,
   `esquema_skill.cdxml` y `esquema.html`.

## Archivos principales
- `nueva.bat`: atajo que elige la plantilla y llama al generador con Python 3.10.
- `nueva_reaccion.py`: calcula el código libre, guarda la ficha y llama al dibujador.
- `database.csv`: `nombre,smiles,sinonimos`. Crece sola con PubChem al cargar reactivos nuevos.
- `database_reactivos.py`: búsqueda y alta en el CSV.
- `dibujar_reaccion.py`: dibuja la reacción y escribe el HTML.
- `build_reaction_scheme.py`: plantillas 1 y 2 en CDXML con RDKit e Indigo.
- `check_scheme.py`: valida el CDXML generado.
- `AGENTS.md`: etapas previstas del proyecto.

## Plantillas de dibujo
- Plantilla 1: reactivo como texto sobre la flecha; solvente y atmósfera arriba;
  temperatura y tiempo abajo.
- Plantilla 2: reactivo dibujado sobre la flecha; los cuatro parámetros abajo,
  separados por comas.

## HTML de la reacción
Los comentarios usan `font-size: 2em`. Muestra cada reactivo con equivalentes y mmol,
el reactivo limitante (menor relación `mmol/equivalentes`) y los mmol de producto:
escala del limitante × rendimiento, con estequiometría 1:1. El estado aparece
como texto aparte.

## Entorno y respaldo
Python 3.10 en `C:\Users\ochoa\AppData\Local\Programs\Python\Python310`, con `rdkit`,
`pyyaml` y `epam.indigo`. Repositorio privado:
https://github.com/maochoa43/Proyecto_Visualizador

## Etapas pendientes del AGENTS.md
Validador de fichas y nombres, servidor local con buscador, vista de detalle con
espectros RMN y CG-MS, botones de apertura y respaldo de datos reales.
