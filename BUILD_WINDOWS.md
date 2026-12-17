# Building Mirage Object Match for Windows (`Mirage Object Match.exe`)

## Prerequisites (Windows 10 / 11 x64)
- Python 3.10–3.12 installed and available on `PATH` (`python --version`)
- Internet access on the build machine (to download the FFmpeg essentials archive and Python packages)
- Run from the **Mirage Object Match** project root containing `app.py`, `requirements.txt`, and `static/`

## Build Command
Open **PowerShell** in the project root and run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\build_windows.ps1
```

## Build Output
- **Executable**: `dist\Mirage Object Match.exe`
- **Bundled FFmpeg**: `build-assets\ffmpeg\bin\ffmpeg.exe`, `ffprobe.exe`, and `LICENSE.txt` (packaged inside the EXE under `ffmpeg\`)
- **Build Environment**: `.build-venv\` (isolated from global Python packages)

## Testing on a Clean Windows Machine
1. Copy `dist\Mirage Object Match.exe` to a Windows PC **without** Python or FFmpeg installed.
2. Double-click `Mirage Object Match.exe` and verify the application starts without console errors.
3. Verify static assets, templates, FFmpeg/FFprobe video processing, ONNX Runtime initialization, and object matching.
4. Confirm AI models are cached in a persistent user-data directory (`%LOCALAPPDATA%\MirageObjectMatch\`) rather than re-downloading on every launch.
