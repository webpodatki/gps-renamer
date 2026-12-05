@echo off
setlocal
cd /d "%~dp0"
py -3 -m pip install -r BUILD_REQUIREMENTS.txt
if errorlevel 1 exit /b 1
py -3 -m PyInstaller --clean --noconfirm GPS_Renamer_v8_2_4.spec
if errorlevel 1 exit /b 1
endlocal
