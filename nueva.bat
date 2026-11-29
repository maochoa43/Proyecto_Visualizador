@echo off
chcp 65001 >nul
set PYTHONUTF8=1
rem Trabajar siempre en la carpeta del proyecto (también si se abre desde la página).
cd /d "%~dp0"
rem La plantilla de dibujo la pregunta nueva_reaccion.py (o se pasa como argumento: nueva.bat 1).
"C:\Users\ochoa\AppData\Local\Programs\Python\Python310\python.exe" "%~dp0nueva_reaccion.py" %*
pause
