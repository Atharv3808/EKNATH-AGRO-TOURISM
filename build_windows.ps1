$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$downloadRoot = Join-Path $env:TEMP "mirage-object-match-build"
$archivePath = Join-Path $downloadRoot "ffmpeg.zip"
$extractPath = Join-Path $downloadRoot "ffmpeg"
$bundleFfmpeg = Join-Path $projectRoot "build-assets\ffmpeg"

New-Item -ItemType Directory -Force -Path $downloadRoot | Out-Null
Remove-Item -Recurse -Force -ErrorAction SilentlyContinue $extractPath, $bundleFfmpeg
New-Item -ItemType Directory -Force -Path $extractPath, (Join-Path $bundleFfmpeg "bin") | Out-Null

Write-Host "Downloading the FFmpeg essentials build..."
Invoke-WebRequest "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip" -OutFile $archivePath
Expand-Archive -Path $archivePath -DestinationPath $extractPath -Force
$ffmpegRoot = Get-ChildItem $extractPath -Directory | Select-Object -First 1
Copy-Item (Join-Path $ffmpegRoot.FullName "bin\ffmpeg.exe") (Join-Path $bundleFfmpeg "bin\ffmpeg.exe")
Copy-Item (Join-Path $ffmpegRoot.FullName "bin\ffprobe.exe") (Join-Path $bundleFfmpeg "bin\ffprobe.exe")

$license = Join-Path $ffmpegRoot.FullName "LICENSE.txt"
if (Test-Path $license) {
    Copy-Item $license (Join-Path $bundleFfmpeg "LICENSE.txt")
}

Write-Host "Installing build dependencies..."
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

Write-Host "Building the single-file Windows executable..."
python -m PyInstaller `
    --noconfirm `
    --clean `
    --onefile `
    --windowed `
    --name "Mirage Object Match" `
    --add-data "static;static" `
    --add-data "build-assets\ffmpeg;ffmpeg" `
    --collect-all cactus `
    --collect-all insightface `
    --collect-all onnxruntime `
    --collect-all cv2 `
    --collect-all PIL `
    --collect-all flask `
    --collect-all werkzeug `
    app.py

Write-Host "Created: $projectRoot\dist\Mirage Object Match.exe"
