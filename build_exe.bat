@echo off
setlocal
cd /d "%~dp0"

set "PYTHON=%LocalAppData%\Python\pythoncore-3.15-64\python.exe"
set "PYFLAGS="
if not exist "%PYTHON%" (
  set "PYTHON=py"
  set "PYFLAGS=-3.15"
)

"%PYTHON%" %PYFLAGS% --version
if errorlevel 1 (
  echo Python 3.15 was not found. Install Python 3.15, then run this file again.
  pause
  exit /b 1
)

"%PYTHON%" %PYFLAGS% -m pip install -r requirements.txt
if errorlevel 1 goto failed
"%PYTHON%" %PYFLAGS% -m PyInstaller --noconfirm --clean --onefile --windowed --name R6_Aim_Trainer r6_aim_trainer.py
if errorlevel 1 goto failed

echo.
echo Build complete. Find dist\R6_Aim_Trainer.exe
if not defined CI pause
exit /b 0

:failed
echo.
echo Build failed. Read the error above, check your internet connection, and try again.
if not defined CI pause
exit /b 1
