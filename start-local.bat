@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.bat once to prepare the demo environment.
  pause
  exit /b 1
)
set "DJANGO_DEBUG=True"
set "MELVIA_ALLOW_DEBUG=True"
set "DJANGO_SSL_REDIRECT=False"
echo Starting MELVIA DEMO locally...
.venv\Scripts\python.exe manage.py runserver 127.0.0.1:8000
