$ErrorActionPreference = 'Stop'

$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$sourcePath = Join-Path $repositoryRoot 'releases\v9.3.7\GPS_Renamer_v9_3_7.py'
$iconPath = Join-Path $repositoryRoot 'assets\GPS_Renamer_F2_black.ico'
$distPath = Join-Path $repositoryRoot 'dist'
$workPath = Join-Path $repositoryRoot 'build\pyinstaller-v9.3.7'
$specPath = Join-Path $repositoryRoot 'build\spec-v9.3.7'

foreach ($requiredPath in @($sourcePath, $iconPath)) {
    if (-not (Test-Path -LiteralPath $requiredPath -PathType Leaf)) {
        throw "Required build file not found: $requiredPath"
    }
}

New-Item -ItemType Directory -Force -Path $distPath, $workPath, $specPath | Out-Null

Push-Location $repositoryRoot
try {
    & python -m PyInstaller `
        --clean `
        --noconfirm `
        --onefile `
        --windowed `
        --name GPS_Renamer_v9.3.7 `
        --icon $iconPath `
        --distpath $distPath `
        --workpath $workPath `
        --specpath $specPath `
        $sourcePath

    if ($LASTEXITCODE -ne 0) {
        throw "PyInstaller failed with exit code $LASTEXITCODE"
    }
}
finally {
    Pop-Location
}

$outputPath = Join-Path $distPath 'GPS_Renamer_v9.3.7.exe'
if (-not (Test-Path -LiteralPath $outputPath -PathType Leaf)) {
    throw "PyInstaller completed without creating the expected output: $outputPath"
}

$hash = (Get-FileHash -LiteralPath $outputPath -Algorithm SHA256).Hash.ToLowerInvariant()
$hashPath = Join-Path $distPath 'GPS_Renamer_v9.3.7.exe.sha256'
"$hash  GPS_Renamer_v9.3.7.exe" | Set-Content -LiteralPath $hashPath -Encoding ascii

Write-Host "Created $outputPath"
Write-Host "SHA256: $hash"
