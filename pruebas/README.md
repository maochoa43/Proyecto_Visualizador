# Pruebas automáticas

Revisan solas que el código siga funcionando después de cada cambio.
No crean, modifican ni borran archivos, y no usan internet.

Para correrlas, en una terminal en la carpeta del proyecto:

```
python -m unittest discover -s pruebas -v
```

Al final tiene que decir `OK`. Si dice `FAILED`, alguna parte dejó de funcionar.
Las pruebas del validador y del servidor usan la carpeta `pruebas_validador/`; si no
existe, se saltean (aparecen como `skipped`).
