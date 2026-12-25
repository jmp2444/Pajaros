@echo off
rem Abre "Quien canta: aves del mundo" con el motor de este computador. Nada sale de aqui.
rem Para cerrarlo, cierra esta ventana.
cd /d "%~dp0"
if not exist .venv-gpu\Scripts\python.exe (
  echo Falta el entorno .venv-gpu. Los pasos estan en mundo\README.md
  pause
  exit /b 1
)
start "" /b cmd /c "timeout /t 5 /nobreak >nul & start http://127.0.0.1:7890/mundo/"
.venv-gpu\Scripts\python.exe -X utf8 mundo\servidor.py
pause
