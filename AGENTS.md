\# Proyecto: Visualizador de reacciones de síntesis orgánica



\## Objetivo

Herramienta local (Windows, una sola PC, un solo usuario) para registrar y consultar

las reacciones de mi campaña de síntesis. Permite buscar cada reacción por nombre o

producto esperado y ver sus condiciones y espectros (RMN y CG-MS).

Soy químico y NO sé programar: explicame todo en castellano simple.



\## Stack decidido

\- Python + mini servidor local (solo 127.0.0.1:8000) + página HTML/JS.

\- Sin base de datos: los datos son archivos (una ficha YAML por reacción).

\- Fuera de alcance por ahora: integración con Google Drive y uso de skills.



\## Estructura de datos

Reacciones/

&#x20; MAO-I-01\_bromacion-acetofenona/

&#x20;   ficha.yaml

&#x20;   RMN/   carpetas Bruker crudas, .mnova y .pdf exportados

&#x20;   CGMS/  .qgd (Shimadzu) + .pdf exportado desde GCMSsolution

&#x20;   otros/

Proyecto\_visualizador/   ← el código, FUERA de Reacciones/



\- Código de reacción: INICIALES-CUADERNO(romano)-NÚMERO(2 dígitos). Ej.: MAO-I-01.

\- Campos de la ficha: codigo, nombre, fecha, producto\_esperado (nombre, sinonimos,

&#x20; smiles opcional), reactivos (nombre, equivalentes, mmol), solvente, atmosfera

&#x20; (aire/N2/Ar/CO2/O2), temperatura, tiempo, rendimiento, estado

&#x20; (planificada/en curso/completada/fallida), otro\_comentario.

\- Nombres de carpetas y archivos: solo letras sin tilde, números, - y \_.

&#x20; Las fichas se guardan en UTF-8.



\## Etapas (una por vez, con verificación antes de avanzar)

0\. nueva\_reaccion.py: se ejecuta en la terminal, pregunta los parámetros, sugiere el

&#x20;  siguiente código libre del cuaderno, muestra un resumen, pide confirmación y crea

&#x20;  la carpeta (con RMN/, CGMS/ y otros/) y la ficha.yaml. Nunca sobrescribe.

1\. Validador: revisa las fichas y los nombres de archivo, y avisa en castellano.

2\. Servidor + lista con buscador (por nombre, producto y sinónimos). HECHO.
   2b. Subir archivos (.mnova, .qgd, .pdf, .png) desde la página de detalle. HECHO.

3\. Vista de detalle: ficha completa + PDF/PNG de RMN y CG-MS. HECHO.

4\. Botones "Abrir en MestReNova", "Abrir en GCMSsolution" y "Abrir carpeta",

&#x20;  más accesos directos en el escritorio. ("Abrir carpeta", "Abrir en MestReNova" y
   "Abrir en GCMSsolution": HECHO, desde la página de detalle. Botón "Añadir entrada" en
   la lista, que abre nueva.bat: HECHO. Pendiente: accesos directos en el escritorio.)

5\. Paso a datos reales + respaldo periódico.



\## Reglas de trabajo

\- NUNCA modificar ni borrar nada dentro de Reacciones/. Solo nueva\_reaccion.py crea

&#x20; carpetas nuevas.

&#x20; Excepción (aprobada): el servidor puede AGREGAR archivos nuevos (.mnova, .qgd, .pdf,
  .png) en las subcarpetas de espectros (RMN/, CGMS/, otros/...) de reacciones que ya
  existen. Nunca sobrescribe, nunca borra y nunca toca ficha.yaml.

\- Durante el desarrollo, usar Reacciones\_prueba/.

\- Proponer primero en modo Plan; hacer cambios chicos; explicar qué cambió y cómo
  verificarlo.

\- Guardar una foto con Git al cerrar cada etapa.

