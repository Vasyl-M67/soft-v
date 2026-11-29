@echo off
setlocal
cd /d "%~dp0"
echo Building Windows application...
py -m pip install --upgrade pip
py -m pip install pyinstaller
py -m PyInstaller --noconfirm --clean --onefile --windowed --name "TrenuemoRozum" app.py
if errorlevel 1 (
  echo.
  echo BUILD FAILED. See the error above.
  pause
  exit /b 1
)
echo.
echo Done. EXE is in the dist folder.
pause
