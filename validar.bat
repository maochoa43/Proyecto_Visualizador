@echo off
chcp 65001 >nul
set PYTHONUTF8=1
"C:\Users\ochoa\AppData\Local\Programs\Python\Python310\python.exe" "%~dp0validar_fichas.py" %*
pause
