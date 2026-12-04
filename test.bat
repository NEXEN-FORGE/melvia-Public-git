@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run setup.bat first.
  pause
  exit /b 1
)
set "DJANGO_DEBUG=False"
echo === Django system check ===
.venv\Scripts\python.exe manage.py check || goto :fail
echo.
echo === Automated tests ===
.venv\Scripts\python.exe manage.py test --verbosity 2 || goto :fail
echo.
echo ALL TESTS PASSED
pause
exit /b 0
:fail
echo.
echo FAILED - copy the error text above and send it to get it fixed.
pause
exit /b 1
