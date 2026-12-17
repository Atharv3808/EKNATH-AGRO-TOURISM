<#
.SYNOPSIS
    Idempotent PostgreSQL 15/16/17 setup & database initialization for Eknath Agro Tourism.
.DESCRIPTION
    1. Detects installed PostgreSQL binaries and Windows service.
    2. Ensures the service is running.
    3. Creates restricted app user (eknath_user) and database (eknath_agro) idempotently.
    4. Writes %PROGRAMDATA%\EknathAgroTourism\config\.env (without logging secrets).
    5. Runs Django migrations.
#>

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

$dataRoot = if ($env:EKNATH_DATA_DIR) { $env:EKNATH_DATA_DIR } else { Join-Path $env:ProgramData "EknathAgroTourism" }
$configDir = Join-Path $dataRoot "config"
$envFile = Join-Path $configDir ".env"

foreach ($sub in @("config", "logs", "media", "media\logos", "media\services", "media\invoices", "backups", "temp")) {
    New-Item -ItemType Directory -Force -Path (Join-Path $dataRoot $sub) | Out-Null
}

# 1. Detect PostgreSQL installation
$psqlExe = $null
$pgCmd = Get-Command psql -ErrorAction SilentlyContinue
if ($pgCmd) {
    $psqlExe = $pgCmd.Source
} else {
    $pgDirs = Get-ChildItem "C:\Program Files\PostgreSQL" -Directory -ErrorAction SilentlyContinue | Sort-Object Name -Descending
    foreach ($d in $pgDirs) {
        $cand = Join-Path $d.FullName "bin\psql.exe"
        if (Test-Path $cand) {
            $psqlExe = $cand
            break
        }
    }
}

if (-not $psqlExe) {
    Write-Warning "PostgreSQL 15/16/17 was not detected on this Windows computer."
    Write-Host "Please install PostgreSQL 16 (64-bit) from the official EnterpriseDB Windows installer:"
    Write-Host "  https://www.enterprisedb.com/downloads/postgres-postgresql-downloads"
    Write-Host "Keep default port 5432 and localhost binding, then re-run this setup."
    exit 2
}

Write-Host "Detected PostgreSQL: $psqlExe"

# 2. Check and start PostgreSQL Windows service
$pgService = Get-Service -Name "postgresql*" -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $pgService) {
    Write-Warning "No PostgreSQL Windows service found. Ensure PostgreSQL was installed as a Windows service."
    exit 3
}

if ($pgService.Status -ne "Running") {
    Write-Host "Starting PostgreSQL service ($($pgService.Name))..."
    Start-Service -Name $pgService.Name
    $pgService.WaitForStatus("Running", [TimeSpan]::FromSeconds(20))
}

# 3. Generate or reuse app credentials in config\.env
if (-not (Test-Path $envFile)) {
    Add-Type -AssemblyName System.Web
    $appDbPass = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 24 | ForEach-Object { [char]$_ })
    $secretKey = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })

    @(
        "DJANGO_SECRET_KEY=$secretKey"
        "DJANGO_DEBUG=False"
        "DJANGO_USE_HTTPS=False"
        "DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost"
        "DJANGO_CORS_ALLOWED_ORIGINS=http://127.0.0.1:8765,http://localhost:8765"
        "DJANGO_CSRF_TRUSTED_ORIGINS=http://127.0.0.1:8765,http://localhost:8765"
        "POSTGRES_DB=eknath_agro"
        "POSTGRES_USER=eknath_user"
        "POSTGRES_PASSWORD=$appDbPass"
        "POSTGRES_HOST=127.0.0.1"
        "POSTGRES_PORT=5432"
        "REDIS_ENABLED=false"
        "SERVE_LOCAL_MEDIA=true"
        "SERVE_FRONTEND_SPA=true"
        "EKNATH_DATA_DIR=$dataRoot"
        "TIME_ZONE=Asia/Kolkata"
    ) | Set-Content -Path $envFile -Encoding UTF8
    Write-Host "Created application configuration at $envFile"
} else {
    Write-Host "Existing configuration preserved at $envFile"
    $envLines = Get-Content $envFile
    $appDbPass = ($envLines | Where-Object { $_ -match "^POSTGRES_PASSWORD=" } | Select-Object -First 1) -replace "^POSTGRES_PASSWORD=", ""
}

# 4. Initialize PostgreSQL user & database idempotently (requires superuser password once)
$pgSuperPass = Read-Host "Enter PostgreSQL 'postgres' superuser password (used only to verify/create eknath_agro DB)" -AsSecureString
$bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($pgSuperPass)
try {
    $env:PGPASSWORD = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)

    $roleExists = & $psqlExe -h 127.0.0.1 -p 5432 -U postgres -tAc "SELECT 1 FROM pg_roles WHERE rolname='eknath_user';"
    if ($roleExists.Trim() -ne "1") {
        & $psqlExe -h 127.0.0.1 -p 5432 -U postgres -c "CREATE USER eknath_user WITH PASSWORD '$appDbPass' NOSUPERUSER NOCREATEDB NOCREATEROLE;"
        if ($LASTEXITCODE -ne 0) { throw "Failed to create eknath_user role." }
    }

    $dbExists = & $psqlExe -h 127.0.0.1 -p 5432 -U postgres -tAc "SELECT 1 FROM pg_database WHERE datname='eknath_agro';"
    if ($dbExists.Trim() -ne "1") {
        & $psqlExe -h 127.0.0.1 -p 5432 -U postgres -c "CREATE DATABASE eknath_agro OWNER eknath_user;"
        if ($LASTEXITCODE -ne 0) { throw "Failed to create eknath_agro database." }
    }

    & $psqlExe -h 127.0.0.1 -p 5432 -U postgres -d eknath_agro -c "GRANT ALL PRIVILEGES ON SCHEMA public TO eknath_user;" | Out-Null
} finally {
    $env:PGPASSWORD = ""
    [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
}

# 5. Run Django migrations using packaged backend or manage.py
$appDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$backendExe = Join-Path $appDir "eknath_backend\eknath_backend.exe"
if (Test-Path $backendExe) {
    $env:EKNATH_DATA_DIR = $dataRoot
    & $backendExe manage migrate --noinput
    if ($LASTEXITCODE -ne 0) { throw "Django migrations failed." }
} else {
    Write-Host "Packaged backend not found next to script; skipping automatic migrate."
}

Write-Host "PostgreSQL setup and migrations completed successfully."
