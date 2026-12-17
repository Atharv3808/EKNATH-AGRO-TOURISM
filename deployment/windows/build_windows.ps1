<#
.SYNOPSIS
    Automated Windows Release Build Script for Eknath Agro Tourism.
.DESCRIPTION
    1. Validates project structure, Python, Node/npm, and Inno Setup.
    2. Builds React production bundle (VITE_API_BASE_URL=/api/v1).
    3. Creates isolated Python build venv and installs pinned dependencies.
    4. Packages Django+Waitress backend (--onedir) and Windows launcher (.exe).
    5. Compiles Inno Setup installer -> dist\Eknath Agro Tourism Setup.exe.
#>

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$repoRoot = (Resolve-Path (Join-Path $scriptDir "..\..")).Path
Set-Location $repoRoot

function Fail-Build {
    param([string]$Message)
    Write-Error "BUILD FAILED: $Message"
    exit 1
}

function Assert-Command {
    param([string]$Name)
    if (-not (Get-Command $Name -ErrorAction SilentlyContinue)) {
        Fail-Build "Required tool '$Name' not found on PATH."
    }
}

Write-Host "=== Eknath Agro Tourism Windows Build ==="
Assert-Command "python"
Assert-Command "node"
Assert-Command "npm"

$backendDir = Join-Path $repoRoot "backend"
$frontendDir = Join-Path $repoRoot "frontend"
$distDir = Join-Path $repoRoot "dist"
$appStageDir = Join-Path $distDir "Eknath Agro Tourism"
$venvDir = Join-Path $scriptDir ".build-venv"

if (-not (Test-Path (Join-Path $backendDir "server.py"))) { Fail-Build "Missing backend\server.py" }
if (-not (Test-Path (Join-Path $frontendDir "package.json"))) { Fail-Build "Missing frontend\package.json" }

# 1. Build React Frontend
Write-Host "[1/5] Building React frontend..."
Push-Location $frontendDir
try {
    $env:VITE_API_BASE_URL = "/api/v1"
    & npm ci
    if ($LASTEXITCODE -ne 0) { Fail-Build "npm ci failed." }
    & npm run build
    if ($LASTEXITCODE -ne 0) { Fail-Build "Frontend build failed." }
} finally {
    Pop-Location
}

# 2. Prepare isolated Python build environment
Write-Host "[2/5] Preparing Python build virtual environment..."
if (-not (Test-Path $venvDir)) {
    & python -m venv $venvDir
    if ($LASTEXITCODE -ne 0) { Fail-Build "Failed to create build venv." }
}
$venvPy = Join-Path $venvDir "Scripts\python.exe"
& $venvPy -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail-Build "pip upgrade failed." }
& $venvPy -m pip install -r (Join-Path $backendDir "requirements.txt") pyinstaller
if ($LASTEXITCODE -ne 0) { Fail-Build "Failed to install backend requirements + PyInstaller." }

# 3. Package Django + Waitress backend
Write-Host "[3/5] Packaging Django backend (eknath_backend.spec)..."
if (Test-Path $appStageDir) { Remove-Item -Recurse -Force $appStageDir }
New-Item -ItemType Directory -Force -Path $appStageDir | Out-Null

& $venvPy -m PyInstaller --noconfirm --clean --distpath $appStageDir (Join-Path $scriptDir "eknath_backend.spec")
if ($LASTEXITCODE -ne 0) { Fail-Build "Backend PyInstaller packaging failed." }

# 4. Package Windows Launcher
Write-Host "[4/5] Packaging Windows Launcher (launcher.spec)..."
& $venvPy -m PyInstaller --noconfirm --clean --distpath $appStageDir (Join-Path $scriptDir "launcher.spec")
if ($LASTEXITCODE -ne 0) { Fail-Build "Launcher PyInstaller packaging failed." }

$launcherExe = Join-Path $appStageDir "Eknath Agro Tourism.exe"
$backendExe = Join-Path $appStageDir "eknath_backend\eknath_backend.exe"
if (-not (Test-Path $launcherExe) -or -not (Test-Path $backendExe)) {
    Fail-Build "Packaged executables missing in $appStageDir."
}

# 5. Build Inno Setup Installer
Write-Host "[5/5] Building Windows Installer (Inno Setup)..."
$iscc = Get-Command iscc -ErrorAction SilentlyContinue
if (-not $iscc) {
    $isccPath = "C:\Program Files (x86)\Inno Setup 6\ISCC.exe"
    if (Test-Path $isccPath) { $iscc = $isccPath }
} else {
    $iscc = $iscc.Source
}

if (-not $iscc) {
    Write-Warning "Inno Setup (ISCC.exe) not found. Unpacked app is ready at: $appStageDir"
    exit 0
}

& $iscc (Join-Path $scriptDir "installer.iss")
if ($LASTEXITCODE -ne 0) { Fail-Build "Inno Setup compiler failed." }

$setupExe = Join-Path $distDir "Eknath Agro Tourism Setup.exe"
if (-not (Test-Path $setupExe)) { Fail-Build "Expected installer not found at $setupExe." }

Write-Host "=== BUILD SUCCEEDED ==="
Write-Host "Unpacked app : $appStageDir"
Write-Host "Installer    : $setupExe"
