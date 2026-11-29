# Proyecto_Visualizador

Herramienta local para registrar y consultar las reacciones de una campaña de
síntesis orgánica. Funciona en una sola PC con Windows.

Los datos son archivos, no una base de datos: cada reacción tiene una carpeta dentro
de `Reacciones/` con su código (por ejemplo `MAO-I-01_bromacion-acetofenona/`), su
`ficha.yaml`, el esquema dibujado y las subcarpetas `RMN/`, `CGMS/` y `otros/`.

## Uso diario

| Para… | Hacé doble clic en… |
|---|---|
| Ver las reacciones (lista, buscador, detalle, espectros) | `servidor.bat` (abre el navegador) |
| Cargar una reacción nueva | `nueva.bat`, o el botón **+ Añadir entrada** de la lista |
| Revisar que las fichas estén bien | `validar.bat` |

En `accesos_directos/` hay accesos con ícono para arrastrar al Escritorio.

### Cargar una reacción (nueva.bat)
Pregunta la plantilla de dibujo y después los datos uno por uno: cuaderno (números
romanos), código (sugiere el siguiente libre), descripción, nombre, fecha, producto,
sinónimos, SMILES, reactivos (equivalentes y mmol), solvente, atmósfera (aire, N2, Ar,
CO2, O2), temperatura, tiempo, rendimiento, estado y comentario.
- Escribir `<` o `atras` vuelve a la pregunta anterior.
- Si un reactivo no está en `database.csv`, pregunta antes de buscarlo en PubChem
  (internet). Si ya existe con otro nombre, ofrece sumarlo como sinónimo.
- Al final muestra un resumen y pregunta `¿Guardar?`. Nunca sobrescribe; Ctrl+C cancela
  sin crear nada.

### En la página (servidor.bat)
- **Lista**: buscador (código, nombre, producto, sinónimos), filtro por estado, aviso de
  espectros "no procesados", **+ Añadir entrada** y **Takeout (.zip)** para respaldar
  las reacciones marcadas (opcionalmente con la base de reactivos).
- **Detalle de cada reacción**: esquema, tablas de reactivos (con limitante) y
  condiciones, espectros por sección (RMN; CG-MS en dos columnas: cromatograma y
  espectro de masas), subir archivos (.mnova, .qgd, .pdf, .png), abrir la carpeta en el
  Explorador y abrir los .mnova/.qgd en MestReNova/GCMSsolution.
- Si se cambia el código del servidor (`.py`), hay que cerrar y volver a abrir
  `servidor.bat`; si solo cambia la página, alcanza con F5.

## Archivos principales

- `config.py`: iniciales del código, carpeta de datos, secciones de espectros,
  extensiones permitidas, atmósferas y estados.
- `nueva_reaccion.py`, `nueva.bat`: carga de reacciones en la terminal.
- `servidor.py`, `servidor.bat`, `web/`: servidor local (solo 127.0.0.1) y la página.
- `validar_fichas.py`, `validar.bat`: validador de fichas, `database.csv` y `abreviaturas.csv`.
- `dibujar_reaccion.py`, `build_reaction_scheme.py`, `plantillas.py`: dibujo del esquema.
- `database.csv` (reactivos y SMILES), `abreviaturas.csv` (KOtBu, MeOH, …).
- `pruebas/`: pruebas automáticas (`python -m unittest discover -s pruebas`).
- `AGENTS.md`: reglas del proyecto, etapas e ideas a futuro.

## Respaldo
`Reacciones/` no se sube a GitHub. Para respaldar, usar **Takeout (.zip)** en la lista y
guardar el .zip en un disco externo o una carpeta en la nube.

## Guardar cambios del código en GitHub
En la terminal de esta carpeta, agregando solo los archivos que cambiaron:

```
git add archivo1 archivo2
git commit -m "texto corto que describe el cambio"
git push
```

Repositorio privado: https://github.com/maochoa43/Proyecto_Visualizador
