# Proyecto_Visualizador

Herramienta local para registrar y consultar las reacciones de una campaña de
síntesis orgánica. Funciona en una sola PC con Windows.

Los datos son archivos, no una base de datos: cada reacción tiene una carpeta
con su código (por ejemplo `MAO-I-01_bromacion-acetofenona/`) y dentro un
archivo `ficha.yaml`.

## Cómo crear una reacción nueva

1. Abrí una terminal en esta carpeta.
2. Escribí:

   ```
   python nueva_reaccion.py
   ```

3. Primero pregunta `¿Usar carpeta de pruebas Reacciones_prueba? (s/n)`.
   Enter (o `s`) guarda en `Reacciones_prueba/`; `n` guarda en `Reacciones/`
   (datos reales). Durante el desarrollo conviene usar la carpeta de pruebas.
4. Después pregunta los datos uno por uno: código (te sugiere el siguiente
   número libre del cuaderno), descripción para la carpeta, nombre de la
   reacción, fecha, producto esperado, reactivos, solvente, atmósfera,
   temperatura, tiempo, rendimiento, estado y comentarios.
5. Al final muestra un resumen y pregunta `¿Guardar? (s/n)`. Si respondés `s`,
   crea la carpeta elegida (si todavía no existe) y dentro la carpeta de la
   reacción, con `RMN/`, `CGMS/` y `otros/`, y el archivo `ficha.yaml` en UTF-8.

Si apretás Ctrl+C en cualquier momento, no se crea nada. El programa nunca
sobrescribe una reacción existente.

## Archivos del proyecto

- `nueva_reaccion.py`: crea las fichas nuevas (etapa 0).
- `AGENTS.md`: reglas del proyecto y etapas previstas.
- `Reacciones/`: carpetas de las reacciones reales. No se suben a GitHub; se
  respaldan aparte.
- `Reacciones_prueba/`: igual, pero para probar durante el desarrollo.

## Etapas previstas

0. Crear fichas desde la terminal (hecho).
1. Validador de fichas y nombres de archivo.
2. Servidor local con buscador por nombre, producto y sinónimos.
3. Vista de detalle con espectros RMN y CG-MS.
4. Botones para abrir MestReNova, GCMSsolution y la carpeta de la reacción.
5. Paso a datos reales y respaldo periódico.

## Cómo guardar cambios en GitHub

Después de modificar algo, en la terminal de esta carpeta:

```
git add .
git commit -m "texto corto que describe el cambio"
git push
```

Repositorio privado: https://github.com/maochoa43/Proyecto_Visualizador
