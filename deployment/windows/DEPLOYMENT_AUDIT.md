# Eknath Agro Tourism – Windows Desktop Deployment Audit

## 1. Existing Repository Architecture

### Backend (`backend/`)
- **Framework**: Django 5.1.x + Django REST Framework 3.15.x + `djangorestframework-simplejwt` + `django-filter` + `django-cors-headers` + `drf-spectacular` + `celery` / `django-celery-beat`.
- **Entry & Config**: `backend/config/settings.py`, `backend/config/urls.py`, `backend/config/wsgi.py`.
- **Django Apps**: `apps.accounts`, `apps.core`, `apps.customers`, `apps.vendors`, `apps.catalog`, `apps.bookings`, `apps.gst`, `apps.billing`, `apps.payments`, `apps.expenses`, `apps.reports`.
- **Database**: PostgreSQL via `psycopg[binary]>=3.2,<3.3` (with `USE_SQLITE` dev fallback).
- **PDF & Excel**: `reportlab>=4.2,<4.3`, `Pillow>=10.4,<11.2`, `openpyxl>=3.1,<3.2`.
- **Health Endpoint**: `/api/v1/health/` (`HealthCheckView` in `apps/core/views.py`).

### Frontend (`frontend/`)
- **Framework**: React 18.3 + TypeScript + Vite 5.4 + Tailwind CSS 3.4 + React Router v6 + TanStack React Query v5 + Recharts + Lucide React.
- **API Client**: Centralized in `frontend/src/lib/api.ts` using `import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1"`.
- **Routing**: Client-side `BrowserRouter` routes (`/`, `/login`, `/invoices`, `/invoices/new`, `/invoices/:id`, `/bookings`, `/bookings/new`, `/bookings/:id`, `/bookings/calendar`, `/bookings/availability`, `/customers`, `/services`, `/payments`, `/expenses`, `/vendors`, `/reports`, `/settings`).

### Existing Deployment & Scripts
- Docker-based setup (`docker-compose.yml`, `docker-compose.prod.yml`, `docker/nginx.prod.conf`).
- Bash backup/restore scripts (`scripts/backup_db.sh`, `scripts/restore_db.sh`).

---

## 2. Windows Compatibility Risks & Required Changes

| Area | Current Behavior | Windows Desktop Risk | Required Change |
|---|---|---|---|
| **Redis / Celery** | `CACHES` uses `RedisCache` and `HealthCheckView` fails (`503`) if Redis is down. | Native Redis is not supported on Windows without Docker/WSL. | Add `REDIS_ENABLED` toggle (default `false` in Windows desktop mode) using `LocMemCache` and skipping Redis check in health endpoint while keeping PostgreSQL mandatory. |
| **CSRF / Session Cookies** | `if not DEBUG:` sets `SESSION_COOKIE_SECURE = True` & `CSRF_COOKIE_SECURE = True`. | Localhost HTTP (`http://127.0.0.1:<port>`) with `DEBUG=False` rejects secure-only cookies. | Gate `*_COOKIE_SECURE` behind `DJANGO_USE_HTTPS=true` (default `False` for localhost). |
| **Static & Media Serving** | `urls.py` serves `MEDIA_URL` only when `DEBUG=True`; no SPA serving. | In `DEBUG=False` under Waitress, `/media/` uploads and React `dist/` routes return 404. | Serve React `dist/` (with SPA fallback) and `MEDIA_ROOT` (`%PROGRAMDATA%\EknathAgroTourism\media`) via Django/WhiteNoise or Waitress. |
| **Marathi Unicode Fonts** | `pdf.py` checks macOS `Devanagari Sangam MN.ttc` and Linux `/usr/share/fonts/...`. | Neither path exists on Windows 10/11; ReportLab falls back to `Helvetica` (broken Devanagari). | Add Windows `C:\Windows\Fonts\Nirmala.ttc` / bundled font detection in `sys._MEIPASS` + `pdf.py`. |
| **Paths & Storage** | `BASE_DIR` and `load_dotenv(BASE_DIR.parent / ".env")` assume source tree. | Packaged EXE extracts to `sys._MEIPASS` and installs into read-only `Program Files`. | Centralize config, logs, media, and backups in `%PROGRAMDATA%\EknathAgroTourism\` (`EKNATH_DATA_DIR`). |
| **Backup Scripts** | `scripts/backup_db.sh` & `restore_db.sh` require bash/`gzip`/`find`. | Fails natively on Windows. | Create Python/PowerShell backup & restore utility using `pg_dump.exe` / `pg_restore.exe` + ZIP archive (DB + `media/` + `config/`). |
| **WSGI Server** | Dev uses `manage.py runserver`. | `runserver` is not production-safe. | Package with **Waitress** (`waitress.serve`) inside PyInstaller `--onedir`. |

---

## 3. Proposed Windows Packaging Architecture

1. **Packaging Tooling**: **PyInstaller (`--onedir`)** + **Waitress** WSGI server, wrapped into a single installer (`Eknath Agro Tourism Setup.exe`) using **Inno Setup**. (`--onedir` avoids slow `--onefile` temp extraction on every launch and keeps startup under 2 seconds.)
2. **Single-Origin Serving**: Vite builds `frontend/dist` with `VITE_API_BASE_URL=/api/v1`. Django serves both `/api/v1/...` (plus `/api/health/`) and the React SPA + `/media/...` on `http://127.0.0.1:8765`, eliminating CORS and multi-server coordination issues.
3. **PostgreSQL Service**: Dedicated local PostgreSQL database (`eknath_agro`) and restricted non-superuser role (`eknath_user`), bound to `127.0.0.1:5432`. Guided setup utility checks service status, initializes DB/user idempotently, and runs migrations.
4. **Persistent Data Directory**: `%PROGRAMDATA%\EknathAgroTourism\` (`config/`, `logs/`, `media/`, `backups/`, `temp/`) — preserved across upgrades and normal uninstallation.
5. **Windows Launcher (`Eknath Agro Tourism.exe`)**: Single-instance mutex check, verifies/starts PostgreSQL, runs migrations if needed, starts Waitress backend, polls `/api/health/`, opens `http://127.0.0.1:8765` in the default browser, and shuts down cleanly.
