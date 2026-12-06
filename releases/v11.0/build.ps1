param(
    [Parameter(Mandatory)][string]$InputDirectory,
    [string]$Python = 'python',
    [string]$OutputDirectory = (Join-Path $PSScriptRoot 'dist'),
    [switch]$SystemMicrosoftRuntime
)
$ErrorActionPreference = 'Stop'
$inputs = (Resolve-Path -LiteralPath $InputDirectory).Path
$Python = (Get-Command $Python -CommandType Application).Source
$seed = Join-Path $inputs 'prg-wm.sqlite'
$seedArgs = @()
if (Test-Path -LiteralPath $seed -PathType Leaf) {
    $seedArgs = @('--add-data', "$($seed):.")
}
$boundaries = (Resolve-Path -LiteralPath (Join-Path $inputs 'prg-boundaries.json.gz')).Path
$helpFile = Join-Path $PSScriptRoot 'docs\POMOC.md'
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
$output = (New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
$scratch = (New-Item -ItemType Directory -Force -Path (Join-Path $output '.build')).FullName
$name = 'GPS_Renamer_11.0'
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed --noupx --name $name `
    --specpath $scratch --workpath $scratch --distpath $output @iconArgs `
    @seedArgs --add-data "$($boundaries):." --add-data "$($helpFile):docs" `
    (Join-Path $PSScriptRoot 'GPS_Renamer_v11_0.py')
if ($LASTEXITCODE) { throw 'PyInstaller failed.' }

$app = Join-Path $output $name
if ($SystemMicrosoftRuntime) {
    Get-ChildItem -LiteralPath (Join-Path $app '_internal') -File -Recurse |
        Where-Object Name -Match '^(?:api-ms-win-.*|ucrtbase|msvcp140(?:[_-].*)?|vcruntime140(?:_.*)?|opengl32sw)\.dll$' |
        Remove-Item
}
Copy-Item -LiteralPath $notices -Destination (Join-Path $app 'Licencje') -Recurse
$payload = Join-Path $scratch 'installer-payload.zip'
Push-Location $app
try {
    & tar.exe -a -cf $payload (Get-ChildItem -Force | ForEach-Object Name)
    if ($LASTEXITCODE) { throw 'Unable to create installer payload.' }
} finally {
    Pop-Location
}

$uninstall = Join-Path $scratch 'Odinstaluj.exe'
& $csc /nologo /target:winexe /optimize+ /platform:x64 /r:System.Windows.Forms.dll `
    @compilerIcon "/out:$uninstall" (Join-Path $PSScriptRoot 'installer\Uninstall.cs')
if ($LASTEXITCODE) { throw 'Uninstaller compilation failed.' }

$setup = Join-Path $output "$($name)_Setup.exe"
& $csc /nologo /target:winexe /optimize+ /platform:x64 /r:System.Windows.Forms.dll `
    /r:System.Drawing.dll /r:System.IO.Compression.dll @compilerIcon `
    "/resource:$payload,GPSRenamer.Windows.zip" "/resource:$uninstall,GPSRenamer.Uninstall.exe" `
    "/out:$setup" (Join-Path $PSScriptRoot 'installer\Setup.cs')
if ($LASTEXITCODE) { throw 'Installer compilation failed.' }
Get-FileHash -LiteralPath $setup -Algorithm SHA256
