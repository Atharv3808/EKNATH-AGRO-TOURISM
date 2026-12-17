# Windows Packaging Build Report

## 1. Files Created & Modified
- **Created**:
  - `deployment/windows/DEPLOYMENT_AUDIT.md` — Repository & Windows compatibility audit
  - `deployment/windows/eknath_backend.spec` — PyInstaller `--onedir` spec for Django + Waitress + React `dist/` + migrations
  - `deployment/windows/launcher.py` & `deployment/windows/launcher.spec` — Windows launcher (`Eknath Agro Tourism.exe`)
  - `deployment/windows/setup_postgres.ps1` — Idempotent PostgreSQL setup, restricted user/DB creation, `.env` generation, and migrations
  - `deployment/windows/backup_restore.py` — Timestamped PostgreSQL (`pg_dump`/`pg_restore`) + `media/` + `config/` backup & restore CLI
  - `deployment/windows/installer.iss` — Inno Setup 6 installer script (`Eknath Agro Tourism Setup.exe`)
  - `deployment/windows/build_windows.ps1` — End-to-end Windows build automation script
  - `deployment/windows/README.md` — Installation, operations, backup/restore, and troubleshooting guide
  - `backend/config/runtime_paths.py` — Centralized `sys._MEIPASS`, `%PROGRAMDATA%\EknathAgroTourism\`, and `frontend/dist` path resolver
  - `backend/server.py` — Production Waitress WSGI entrypoint (`127.0.0.1:8765`) + `manage` subcommand
- **Modified**:
  - `backend/config/settings.py` — `DATA_DIR` media/log paths, `REDIS_ENABLED` toggle (`LocMemCache` fallback), `DJANGO_USE_HTTPS` cookie gate, `CSRF_TRUSTED_ORIGINS`, PostgreSQL `connect_timeout=5`, rotating file logging
  - `backend/config/urls.py` — `/api/health/` alias, `SERVE_LOCAL_MEDIA`, and `SERVE_FRONTEND_SPA` catch-all
  - `backend/apps/core/views.py` — `HealthCheckView` skips Redis check when `REDIS_ENABLED=false`
  - `backend/apps/billing/pdf.py` — Added `C:\Windows\Fonts\Nirmala.ttc` for Windows Devanagari/Marathi PDF rendering
  - `backend/requirements.txt` — Added `waitress>=3.0,<3.1`

## 2. Build Command (on Windows 10/11)
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\deployment\windows\build_windows.ps1
```

## 3. Verification Status
- **Verified on macOS**:
  - React production build (`cd frontend && VITE_API_BASE_URL=/api/v1 npm run build`) — **Succeeded**.
  - Django core & billing tests (`cd backend && USE_SQLITE=true ./.venv/bin/pytest apps/core/tests.py apps/billing/tests.py`) — **9 passed**.
- **Pending Manual Verification on Clean Windows 10/11 64-bit Machine**:
  - Note: PyInstaller & Inno Setup Windows binaries cannot be compiled or executed on macOS.
  - Run all 25 acceptance checks on a clean Windows 10/11 64-bit VM/PC:
    1. Fresh installation via `Eknath Agro Tourism Setup.exe`
    2. PostgreSQL detection & guided setup (`setup_postgres.ps1`)
    3. Restricted `eknath_user` & `eknath_agro` DB creation
    4. Django migrations (`eknath_backend.exe manage migrate`)
    5. Launcher startup (`Eknath Agro Tourism.exe`) & `/api/health/` readiness
    6. React SPA loading & client-side route refresh
    7. Login, Dashboard, Bookings, Customers, Service Photos, Booking-to-Billing, GST calculations, Payments
    8. Marathi + English A4 PDF rendering (`Nirmala.ttc` / bundled font) & historical invoice snapshot preservation
    9. App restart, Windows reboot persistence, `backup_restore.py` backup & restore, upgrade, and uninstall (data preserved).
