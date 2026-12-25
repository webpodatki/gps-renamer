param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [string]$Python = 'python',
    [string]$OutputDirectory = '',
    # 15.0: wspólny katalog projektu (np. ...\GPS Renamer). Gdy podany — wynik trafia do "Wersje wydane\V<wersja>".
    [string]$ReleaseRoot = ''
)
$ErrorActionPreference = 'Stop'
$inputs = (Resolve-Path -LiteralPath $InputDirectory).Path
$Python = (Get-Command $Python -CommandType Application).Source
$seed = (Resolve-Path -LiteralPath (Join-Path $inputs 'prg-wm.sqlite')).Path
$countries = Join-Path $PSScriptRoot "countries.json.gz"
$boundaries = (Resolve-Path -LiteralPath (Join-Path $inputs 'prg-boundaries.json.gz')).Path
$helpFile = Join-Path $PSScriptRoot 'docs\POMOC.md'
$featuresFile = Join-Path $PSScriptRoot 'docs\FUNKCJE.md'
$tar = Join-Path $env:WINDIR 'System32\tar.exe'  # nie tar z Git Bash
$plannerHelp = Join-Path $PSScriptRoot 'docs\POMOC_PLANOWANIE.md'
$webFolder = Join-Path $PSScriptRoot 'web'  # 18.1: Leaflet (mapy bez pobierania biblioteki z internetu)
$notices = (Resolve-Path -LiteralPath (Join-Path $inputs 'Licencje')).Path
$icon = Join-Path $inputs 'v10-icon.ico'
$iconArgs = @()
$compilerIcon = @()
if (Test-Path -LiteralPath $icon -PathType Leaf) {
    $iconArgs = @('--icon', $icon)
    $compilerIcon = @("/win32icon:$icon")
}
$csc = Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
if (!(Test-Path -LiteralPath $csc -PathType Leaf)) { throw "Missing .NET Framework x64 compiler: $csc" }
& $Python -c "import struct, sys; sys.exit(struct.calcsize('P') != 8)"
if ($LASTEXITCODE) { throw 'Use 64-bit Python.' }
# 16.1: domyślny folder ustawiany tutaj (Windows PowerShell 5.1 nie zna $PSScriptRoot w param()).
if (!$OutputDirectory) { $OutputDirectory = Join-Path $PSScriptRoot 'dist' }
if ($ReleaseRoot) { $OutputDirectory = Join-Path $ReleaseRoot ("Wersje wydane\V" + '19.01') }
$output = (New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
$scratch = (New-Item -ItemType Directory -Force -Path (Join-Path $output '.build')).FullName
# 12.1: nazwa programu bez numeru wersji (jeden folder instalacji); numer wersji tylko w nazwie instalatora.
$version = '19.01'
$name = 'GPS_Renamer'
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --name $name --collect-all tzdata `
    --specpath $scratch --workpath $scratch --distpath $output @iconArgs `
    --add-data "$($seed):." --add-data "$($boundaries):." --add-data "$($countries):." --add-data "$($helpFile):docs" --add-data "$($featuresFile):docs" --add-data "$($plannerHelp):docs" --add-data "$($webFolder):web" `
    (Join-Path $PSScriptRoot 'GPS_Renamer.py')
if ($LASTEXITCODE) { throw 'PyInstaller failed.' }

$app = Join-Path $output $name
Copy-Item -LiteralPath $notices -Destination (Join-Path $app 'Licencje') -Recurse
$payload = Join-Path $scratch 'installer-payload.zip'
Push-Location $app
try {
    & $tar -a -cf $payload (Get-ChildItem -Force | ForEach-Object Name)
    if ($LASTEXITCODE) { throw 'Unable to create installer payload.' }
} finally {
    Pop-Location
}

$uninstall = Join-Path $scratch 'Odinstaluj.exe'
& $csc /nologo /target:winexe /optimize+ /platform:x64 /r:System.Windows.Forms.dll `
    @compilerIcon "/out:$uninstall" (Join-Path $PSScriptRoot 'installer\Uninstall.cs')
if ($LASTEXITCODE) { throw 'Uninstaller compilation failed.' }

$setup = Join-Path $output "$($name)_$($version)_Setup.exe"
& $csc /nologo /target:winexe /optimize+ /platform:x64 /r:System.Windows.Forms.dll `
    /r:System.Drawing.dll /r:System.IO.Compression.dll @compilerIcon `
    "/resource:$payload,GPSRenamer.Windows.zip" "/resource:$uninstall,GPSRenamer.Uninstall.exe" `
    "/out:$setup" (Join-Path $PSScriptRoot 'installer\Setup.cs')
if ($LASTEXITCODE) { throw 'Installer compilation failed.' }
# 15.0: moduł bez okien (gps_renamer_core) dla innych programów, np. wtyczek QGIS.
& $Python (Join-Path $PSScriptRoot 'make_module.py') $output
if ($LASTEXITCODE) { throw 'Module package failed.' }
# 16.1: wersja przenośna (folder programu w ZIP-ie) i sumy kontrolne plików do wydania (bez modułu).
$portable = Join-Path $output "$($name)_$($version)_Windows_x64_portable.zip"
if (Test-Path -LiteralPath $portable) { Remove-Item -LiteralPath $portable }
& $tar -a -cf $portable -C $output $name
if ($LASTEXITCODE) { throw 'Portable package failed.' }
$sums = foreach ($file in @($setup, $portable)) {
    "$((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash.ToLower())  $(Split-Path -Leaf $file)"
}
[IO.File]::WriteAllLines((Join-Path $output 'SHA256SUMS.txt'), [string[]]$sums)
Remove-Item -LiteralPath $scratch -Recurse -Force
Remove-Item -LiteralPath (Join-Path $output $name) -Recurse -Force  # folder programu jest już w ZIP-ie
$sums
