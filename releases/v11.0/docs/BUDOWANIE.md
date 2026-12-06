# Budowanie GPS Renamer 11.0 na Windows x64

Potrzebne są CPython 3.14 x64 (w oryginalnym procesie 3.14.0), PowerShell, `tar.exe` i kompilator C# z .NET Framework 4.x w `%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`. Skrypt buduje aplikację PyInstaller w trybie `onedir` i kompiluje instalator z osadzonym ZIP-em aplikacji oraz osobnym deinstalatorem.

Z katalogu wersji:

```powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-build.txt
.\build.ps1 -InputDirectory .\build-inputs -Python .\.venv\Scripts\python.exe
```

Wyniki znajdziesz w `dist\GPS_Renamer_11.0\` i `dist\GPS_Renamer_11.0_Setup.exe`. Do uruchomienia aplikacji przenośnej potrzebny jest cały katalog, łącznie z `_internal`. Skrypt wypisuje SHA-256 nowego instalatora. Zmienione ścieżki kompilacji, metadane PE i zawartość ZIP mogą dać inną sumę niż w historycznym EXE.

Opcja `-SystemMicrosoftRuntime` buduje instalator korzystający z zainstalowanych bibliotek Microsoft Visual C++ x64. Jeśli ich brakuje, pobierz aktualny bezpłatny pakiet x64 od Microsoftu. W tym trybie do dystrybucji służy instalator, który przygotowuje zależność PROJ podczas instalacji. [Pakiet Microsoft Visual C++ Redistributable](https://learn.microsoft.com/en-us/cpp/windows/latest-supported-vc-redist)

## Dane wejściowe

| Plik lub katalog | Przeznaczenie |
| --- | --- |
| `prg-boundaries.json.gz` | Granice 16 województw, zawarte w oryginalnym archiwum kodu. |
| `prg-wm.sqlite` | Opcjonalna startowa baza punktów adresowych woj. warmińsko-mazurskiego, zawarta w historycznym instalatorze. Bez niej program korzysta z pobieranych regionalnych baz PRG. Dla nowego zrzutu użyj `prg_regions.import_package(archive, target)` na paczce GUGiK dla kodu 28 i wpisz metadane faktycznie użytych danych. |
| `Licencje\` | Informacje o pochodzeniu danych oraz teksty licencji i wymagane informacje dla dystrybuowanych bibliotek. Wersja historyczna zawiera podstawowe pliki Qt i pyproj. Uzupełnij materiały zgodnie z [wykazem](ZRODLA_I_ZALEZNOSCI.md) przed redystrybucją. |
| `v10-icon.ico` | Opcjonalna ikona z wcześniejszych materiałów kompilacji. Przy jej braku narzędzia stosują ikony domyślne. |

Posiadacz oryginalnego instalatora może odczytać z niego istniejące zasoby bez uruchamiania kreatora. Poniższe polecenia wczytują lokalną kopię zweryfikowanego EXE jako zestaw .NET, nie wywołując jego punktu wejścia.

```powershell
$setup = (Resolve-Path .\GPS_Renamer_10.0.17_Setup.exe).Path
$zip = Join-Path (Get-Location) 'installer-payload.zip'
$assembly = [Reflection.Assembly]::Load([IO.File]::ReadAllBytes($setup))
$resource = $assembly.GetManifestResourceStream('GPSRenamer.Windows.zip')
$out = [IO.File]::Create($zip)
try { $resource.CopyTo($out) } finally { $out.Dispose(); $resource.Dispose() }
New-Item -ItemType Directory -Force .\build-inputs | Out-Null
tar.exe -xf $zip -C .\build-inputs ./Licencje
tar.exe -xf $zip -C .\build-inputs --strip-components 2 ./_internal/prg-wm.sqlite ./_internal/prg-boundaries.json.gz
```

Zweryfikowane SHA-256 wejść PRG:

- `prg-wm.sqlite` — `97918156a86b9fa8685853b170f3661db5a25d5586dda71f269b16f183240fe5`
- `prg-boundaries.json.gz` — `1e0607c9cb60cbfb1acc81890a839ea316dc061ca04ccd7302556a26e317ba07`

Aby uruchomić kod bez PyInstallera, zainstaluj `requirements.txt`, skopiuj oba pliki PRG obok `GPS_Renamer_v11_0.py` i uruchom `.\.venv\Scripts\python.exe GPS_Renamer_v11_0.py`. Bez danych PRG interfejs uruchomi się, ale analiza lokalnych adresów będzie ograniczona.
