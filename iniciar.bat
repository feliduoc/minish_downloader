@echo off
cd /d "%~dp0"
set PY=
py -3 --version >nul 2>nul && set PY=py -3
if not defined PY python --version >nul 2>nul && set PY=python
if not defined PY (
  echo No se encontro Python 3.10 o superior.
  echo Instalalo con:  winget install Python.Python.3.12
  echo o desde https://www.python.org/downloads/  ^(marca "Add Python to PATH"^)
  pause
  exit /b 1
)
%PY% descargador_web.py
pause