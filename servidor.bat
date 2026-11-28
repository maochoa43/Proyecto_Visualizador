@echo off
chcp 65001 >nul
set PYTHONUTF8=1
rem Abre el visualizador en el navegador. Para detenerlo, cerrar esta ventana o Ctrl+C.
"C:\Users\ochoa\AppData\Local\Programs\Python\Python310\python.exe" "%~dp0servidor.py" --abrir %*
pause
