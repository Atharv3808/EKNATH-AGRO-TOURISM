# Eknath Agro Tourism – Windows Desktop Installation & Operations Guide

## System Requirements
- **OS**: Windows 10 (64-bit) or Windows 11 (64-bit)
- **RAM**: 4 GB minimum (8 GB recommended)
- **Disk**: 2 GB free space + space for backups and uploaded photos
- **Database**: PostgreSQL 15, 16, or 17 (64-bit) installed as a Windows service on `127.0.0.1:5432`
- **No Python, Node.js, or VS Code required** on the customer computer.

## Installation
1. Install **PostgreSQL 16 (64-bit)** from the official EnterpriseDB installer (`https://www.enterprisedb.com/downloads/postgres-postgresql-downloads`) if not already installed. Keep port `5432` and note the `postgres` superuser password.
2. Run **`Eknath Agro Tourism Setup.exe`**.
3. Keep **"Run PostgreSQL database initialization wizard after install"** checked so `setup_postgres.ps1` creates the restricted `eknath_user` role, `eknath_agro` database, `config\.env`, and runs Django migrations.

## Starting & Stopping the Application
- **Start**: Double-click the **Eknath Agro Tourism** desktop shortcut (or Start Menu entry). The launcher checks PostgreSQL, starts the local Waitress server (`http://127.0.0.1:8765`), waits for `/api/health/`, and opens the default browser.
- **Stop**: Close the application or terminate `Eknath Agro Tourism.exe`. PostgreSQL continues running safely as a Windows service.

## Persistent Data Directory
All business configuration, logs, uploaded logos/service photos, and backups live outside `Program Files`:
- `%PROGRAMDATA%\EknathAgroTourism\config\.env`
- `%PROGRAMDATA%\EknathAgroTourism\logs\launcher.log` and `backend.log`
- `%PROGRAMDATA%\EknathAgroTourism\media\`
- `%PROGRAMDATA%\EknathAgroTourism\backups\`

## Backup & Restore
- **Create Backup**:
  ```powershell
  python "C:\Program Files\Eknath Agro Tourism\backup_restore.py" backup
  ```
  Creates a timestamped, verified ZIP (`eknath_backup_YYYYMMDD_HHMMSS.zip`) containing the PostgreSQL custom dump, `media/`, and `config\.env`.
- **Restore Backup** (requires explicit `--confirm`):
  ```powershell
  python "C:\Program Files\Eknath Agro Tourism\backup_restore.py" restore --file "C:\ProgramData\EknathAgroTourism\backups\eknath_backup_20261217_120000.zip" --confirm
  ```

## Upgrades & Uninstallation
- **Upgrade**: Run the new `Eknath Agro Tourism Setup.exe` over the existing installation. `%PROGRAMDATA%\EknathAgroTourism\` and the PostgreSQL database are preserved.
- **Uninstall**: Use Windows *Add or Remove Programs*. Uninstalling removes program binaries only and **never deletes** `%PROGRAMDATA%\EknathAgroTourism\` or PostgreSQL data.

## Troubleshooting
- **"PostgreSQL Not Running"**: Open `services.msc` and start `postgresql-x64-*`, then relaunch.
- **"Port Already In Use"**: Change `EKNATH_PORT` in `%PROGRAMDATA%\EknathAgroTourism\config\.env`.
- **Check Logs**: Inspect `%PROGRAMDATA%\EknathAgroTourism\logs\launcher.log` and `backend.log`.
