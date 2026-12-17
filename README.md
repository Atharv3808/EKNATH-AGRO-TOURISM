# Eknath Agro Tourism – GST Billing & Operations Management System

Production-grade GST billing, booking, inventory, payment, expense, and analytics platform for **Eknath Agro Tourism (Shelke Udyog Samuh)**.

## Tech Stack

- **Backend:** Python 3.12, Django, Django REST Framework, SimpleJWT, PostgreSQL 16, Redis, Celery, ReportLab
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, React Router, React Hook Form, Zod, Recharts
- **Infrastructure:** Docker, Docker Compose

## Directory Structure

```text
.
├── backend/                # Django modular monolith
│   ├── config/             # Django settings, URLs, WSGI/ASGI, Celery
│   ├── apps/
│   │   ├── accounts/       # Custom User, RBAC roles/permissions, JWT auth
│   │   ├── core/           # Health checks, BusinessProfile, FinancialYear, AuditLog
│   │   ├── customers/      # Customer directory & GSTIN/contact validation
│   │   ├── vendors/        # Vendor directory & validation
│   │   ├── catalog/        # Service categories, services, cottages/tents/halls/lawns
│   │   └── bookings/       # Bookings, availability engine, check-in/out, ledger, calendar
│   ├── requirements.txt
│   ├── pytest.ini
│   └── Dockerfile
├── frontend/               # React + TypeScript + Vite SPA
│   ├── src/
│   ├── package.json
│   └── Dockerfile
├── scripts/                # Backup & restore scripts (expanded in Phase 9)
├── docker-compose.yml
├── .env.example
├── DEVELOPMENT_PROGRESS.md
└── README.md
```

## Quick Start (Docker Compose)

1. Copy the environment file:
   ```bash
   cp .env.example .env
   ```
2. Start all services:
   ```bash
   docker compose up --build -d
   ```
3. Verify health:
   - **Frontend:** http://localhost:5173
   - **Backend Health API:** http://localhost:8000/api/v1/health/

## Local Development (Without Docker)

### Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 0.0.0.0:8000
```

### Frontend
```bash
cd frontend
npm install
npm run dev
```

## Running Tests

### Backend
```bash
cd backend
pytest
```

### Frontend
```bash
cd frontend
npm run build
npm test
```

## Production Deployment & Backups

### Production Docker Compose (Gunicorn + Nginx)
1. Configure `.env` with `DJANGO_DEBUG=False`, a strong `DJANGO_SECRET_KEY`, production `DJANGO_ALLOWED_HOSTS`, and PostgreSQL credentials.
2. Build and start the production stack:
   ```bash
   docker compose -f docker-compose.prod.yml up --build -d
   ```
3. Place TLS termination (e.g., Certbot / Caddy / Cloudflare Tunnel) in front of port `80` or mount certificates into `docker/nginx.prod.conf` on port `443` with `X-Forwarded-Proto: https`.

### Database Backup & Restore
- **Manual / Cron Backup:**
  ```bash
  ./scripts/backup_db.sh
  ```
- **Automated Daily Backup:** Celery Beat runs `apps.core.tasks.scheduled_daily_backup` daily at `02:00` (`Asia/Kolkata`) using `BusinessSettings.backup_retention_days` (default: 30 days).
- **Restore from Backup:**
  ```bash
  ./scripts/restore_db.sh backups/eknath_agro_YYYYMMDD_HHMMSS.sql.gz
  ```
