<#
.SYNOPSIS
    Builds the standalone single-file Windows executable for Mirage Object Match.
.DESCRIPTION
    Creates an isolated build venv, downloads FFmpeg essentials (with license),
    installs dependencies from requirements.txt + PyInstaller, and packages
    dist\Mirage Object Match.exe.
#>

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

# Ensure TLS 1.2+ and disable slow Invoke-WebRequest progress bar in Windows PowerShell
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
$ProgressPreference = "SilentlyContinue"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

function Fail-Build {
    param([string]$Message)
    Write-Error "BUILD FAILED: $Message"
    exit 1
}

# 1. Verify required project files
if (-not (Test-Path (Join-Path $projectRoot "app.py"))) {
    Fail-Build "app.py not found in $projectRoot. Run this script from the Mirage Object Match root."
}
if (-not (Test-Path (Join-Path $projectRoot "requirements.txt"))) {
    Fail-Build "requirements.txt not found in $projectRoot."
}

$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Fail-Build "Python is not installed or not available on PATH."
}

# 2. Prepare temporary download & FFmpeg bundle directories
$downloadRoot = Join-Path $env:TEMP "mirage-object-match-build"
$archivePath = Join-Path $downloadRoot "ffmpeg.zip"
$extractPath = Join-Path $downloadRoot "ffmpeg"
$bundleFfmpeg = Join-Path $projectRoot "build-assets\ffmpeg"
$bundleBin = Join-Path $bundleFfmpeg "bin"
$venvPath = Join-Path $projectRoot ".build-venv"

New-Item -ItemType Directory -Force -Path $downloadRoot | Out-Null
if (Test-Path $extractPath) { Remove-Item -Recurse -Force $extractPath }
if (Test-Path $bundleFfmpeg) { Remove-Item -Recurse -Force $bundleFfmpeg }
New-Item -ItemType Directory -Force -Path $extractPath, $bundleBin | Out-Null

# 3. Download and extract FFmpeg essentials
$ffmpegUrl = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"
Write-Host "Downloading FFmpeg essentials build..."
try {
    Invoke-WebRequest -Uri $ffmpegUrl -OutFile $archivePath -UseBasicParsing
} catch {
    Fail-Build "Failed to download FFmpeg from $ffmpegUrl. Error: $($_.Exception.Message)"
}

if (-not (Test-Path $archivePath) -or (Get-Item $archivePath).Length -lt 1MB) {
    Fail-Build "Downloaded FFmpeg archive is missing or corrupted."
}

Write-Host "Extracting FFmpeg..."
Expand-Archive -Path $archivePath -DestinationPath $extractPath -Force

$ffmpegRoot = Get-ChildItem -Path $extractPath -Directory | Select-Object -First 1
if (-not $ffmpegRoot) {
    Fail-Build "Could not locate extracted FFmpeg root directory in $extractPath."
}

$ffmpegExe = Join-Path $ffmpegRoot.FullName "bin\ffmpeg.exe"
$ffprobeExe = Join-Path $ffmpegRoot.FullName "bin\ffprobe.exe"
if (-not (Test-Path $ffmpegExe) -or -not (Test-Path $ffprobeExe)) {
    Fail-Build "ffmpeg.exe or ffprobe.exe missing inside $($ffmpegRoot.FullName)\bin."
}

Copy-Item $ffmpegExe (Join-Path $bundleBin "ffmpeg.exe") -Force
Copy-Item $ffprobeExe (Join-Path $bundleBin "ffprobe.exe") -Force

foreach ($licName in @("LICENSE.txt", "LICENSE")) {
    $licPath = Join-Path $ffmpegRoot.FullName $licName
    if (Test-Path $licPath) {
        Copy-Item $licPath (Join-Path $bundleFfmpeg "LICENSE.txt") -Force
        break
    }
}

# 4. Create/use isolated build virtual environment
if (-not (Test-Path $venvPath)) {
    Write-Host "Creating isolated build virtual environment..."
    & python -m venv $venvPath
    if ($LASTEXITCODE -ne 0) { Fail-Build "Failed to create virtual environment." }
}

$venvPython = Join-Path $venvPath "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    Fail-Build "Virtual environment Python not found at $venvPython."
}

Write-Host "Installing dependencies from requirements.txt and PyInstaller..."
& $venvPython -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { Fail-Build "Failed to upgrade pip." }

& $venvPython -m pip install -r (Join-Path $projectRoot "requirements.txt") pyinstaller
if ($LASTEXITCODE -ne 0) { Fail-Build "Failed to install Python dependencies." }

# 5. Assemble PyInstaller arguments
$pyInstallerArgs = @(
    "-m", "PyInstaller",
    "--noconfirm",
    "--clean",
    "--onefile",
    "--windowed",
    "--name", "Mirage Object Match",
    "--add-data", "build-assets\ffmpeg;ffmpeg",
    "--collect-all", "cactus",
    "--collect-all", "insightface",
    "--collect-all", "onnxruntime",
    "--collect-all", "cv2",
    "--collect-all", "PIL",
    "--collect-all", "flask",
    "--collect-all", "werkzeug"
)

if (Test-Path (Join-Path $projectRoot "static")) {
    $pyInstallerArgs += @("--add-data", "static;static")
}
if (Test-Path (Join-Path $projectRoot "templates")) {
    $pyInstallerArgs += @("--add-data", "templates;templates")
}

$pyInstallerArgs += "app.py"

Write-Host "Building single-file Windows executable..."
& $venvPython @pyInstallerArgs
if ($LASTEXITCODE -ne 0) {
    Fail-Build "PyInstaller build failed with exit code $LASTEXITCODE."
}

$outputExe = Join-Path $projectRoot "dist\Mirage Object Match.exe"
if (-not (Test-Path $outputExe)) {
    Fail-Build "Expected output executable not found at $outputExe."
}

Write-Host "SUCCESS: Created $outputExe"
