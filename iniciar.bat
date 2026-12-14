@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Primera vez: instalando, espera un momento...
  where py >nul 2>nul && (py -3 -m venv .venv) || (python -m venv .venv)
  if not exist ".venv\Scripts\python.exe" (
    echo No encuentro Python. Instalalo desde https://www.python.org/downloads/
    echo marcando "Add python.exe to PATH" y vuelve a abrir este archivo.
    pause
    exit /b 1
  )
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
)
".venv\Scripts\python.exe" app.py
