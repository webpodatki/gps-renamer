# Budowanie GPS Renamer v9.3.6 dla Windows

## Wymagane pliki i narzędzia

- Windows 64-bit i Python 3 z launcherem `py`.
- Zależności aplikacji z `releases/v9.3.6/requirements_GPS_Renamer_v9_3_6.txt` (Pillow i openpyxl).
- PyInstaller 6.22.3.
- Źródło `releases/v9.3.6/GPS_Renamer_v9_3_6.py`.
- Ikona `assets/GPS_Renamer_F2_black.ico`.

Zainstaluj zależności i PyInstaller:

```powershell
py -3 -m pip install -r releases/v9.3.6/requirements_GPS_Renamer_v9_3_6.txt
py -3 -m pip install PyInstaller==6.22.3
```

## Budowanie

Uruchom skrypt z dowolnego katalogu; ścieżki źródła, ikony i wyników są wyznaczane względem położenia skryptu, a nie bieżącego katalogu:

```powershell
powershell -NoProfile -File "C:\ścieżka\do\gps-renamer\scripts\build_v9_3_6.ps1"
```

Skrypt uruchamia PyInstaller z następującymi argumentami (ścieżki przekazywane w wykonaniu są bezwzględne):

```powershell
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$sourcePath = Join-Path $repositoryRoot 'releases\v9.3.6\GPS_Renamer_v9_3_6.py'
$iconPath = Join-Path $repositoryRoot 'assets\GPS_Renamer_F2_black.ico'
$distPath = Join-Path $repositoryRoot 'dist'
$workPath = Join-Path $repositoryRoot 'build\pyinstaller-v9.3.6'
$specPath = Join-Path $repositoryRoot 'build\spec-v9.3.6'

py -3 -m PyInstaller --clean --noconfirm --onefile --windowed `
  --name GPS_Renamer_v9.3.6 `
  --icon $iconPath `
  --distpath $distPath `
  --workpath $workPath `
  --specpath $specPath `
  $sourcePath
```

`$repositoryRoot` jest wyznaczany przez skrypt na podstawie `$PSScriptRoot`. Ikona okna Tkinter jest osadzonym w źródle PNG; ikona EXE pochodzi z odpowiadającego mu pliku ICO.

Wynik: `dist/GPS_Renamer_v9.3.6.exe`. EXE jest jednoplikowe i budowane bez konsoli. Katalog `build/` zawiera tymczasowe pliki PyInstallera.

## Zakres weryfikacji

Workflow `.github/workflows/tests.yml` instaluje zależności projektu i uruchamia składnię/testy wersji v8.2.4 z katalogu głównego. Nie testuje źródła v9.3.6, ikony ani budowania EXE. Ta zmiana nie dodaje konfiguracji wdrożeniowej ani nie publikuje binariów.
