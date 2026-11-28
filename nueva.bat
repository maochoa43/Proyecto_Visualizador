@echo off
chcp 65001 >nul
set PYTHONUTF8=1
set "PLANTILLA="
set /p "PLANTILLA=Plantilla 1 (esquema1) o 2 (esquema2)? [2]: "
if "%PLANTILLA%"=="" set "PLANTILLA=2"
"C:\Users\ochoa\AppData\Local\Programs\Python\Python310\python.exe" "%~dp0nueva_reaccion.py" %PLANTILLA%
