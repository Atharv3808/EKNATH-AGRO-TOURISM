# Eknath Agro Tourism – Development Progress & Architecture

**Business:** Eknath Agro Tourism (Shelke Udyog Samuh)  
**GSTIN:** `27ADGFS3125H1Z4` | **State:** Maharashtra (`27`) | **Financial Year:** April–March  

---

## Architecture Updates (Approved + Additional Requirements)

In addition to the initial modular monolith architecture, the following requirements are incorporated into the system design:

1. **Inventory & Occupancy Management:** `Resource` and `ResourceUnit` models track cottages, tents, halls, and lawns with capacity, occupancy status, maintenance blocks, and date-range availability queries.
2. **Complete Booking Ledger:** Bookings maintain a full financial ledger tracking quoted value, advance payments, partial payments, final settlements, and refunds.
3. **Entity Separation:** `Booking`, `Invoice`, and `Payment` are strictly separate entities linked via foreign keys and `PaymentAllocation`, avoiding tight coupling.
4. **Multiple Invoices per Booking:** `Invoice.booking` is a nullable `ForeignKey` (1-to-many), allowing split billing, extra service invoices, or phased invoicing against a single booking.
5. **Automated Backups & Tested Restore:** Celery Beat schedules daily `pg_dump` backups with configurable retention policies (`BackupSettings` / `BackupRecord`), paired with verified shell restore scripts in `scripts/`.
6. **Reception-Friendly Keyboard-Accessible Billing:** The Billing UI will support keyboard navigation (`Tab`, `Enter`, `Ctrl+S`, `F2`/`/` quick-search) for fast front-desk operation.
7. **GST Compliance & Approval Workflow:** `GSTRuleVersion` enforces a `DRAFT -> PENDING_APPROVAL -> APPROVED` lifecycle with dual-check/admin sign-off and production guards so unverified tax rules cannot be activated automatically.
8. **Database Constraints & Financial Tests:** PostgreSQL `CheckConstraint` and `UniqueConstraint` rules enforce non-negative amounts, unique FY invoice numbers, unique payment transaction IDs, and atomic `SELECT FOR UPDATE` sequences, backed by automated `pytest` suites.

---

## Phase Tracker

- [x] **Phase 1: Project Foundation**
  - [x] Updated architecture & `DEVELOPMENT_PROGRESS.md`
  - [x] Monorepo structure (`backend/`, `frontend/`, `scripts/`)
  - [x] Django + DRF + PostgreSQL + Redis + Celery setup
  - [x] React + TypeScript + Vite + Tailwind CSS setup
  - [x] Docker Compose & environment configuration (`.env`, `.env.example`, `docker-compose.yml`)
  - [x] Backend & Frontend health checks implemented and unit-tested
  - [x] Phase 1 automated tests passing (`pytest`: 3/3 passed; `vitest`: 1/1 passed; `tsc && vite build` passed)
  - [ ] *Pending host action:* Start Docker Desktop daemon and run `docker compose up --build -d` to verify live PostgreSQL/Redis containers end-to-end.
- [x] **Phase 2: Backend Foundation**
  - [x] Custom `User` model, `Role` & `Permission` RBAC (`SUPER_ADMIN`, `ADMIN`, `MANAGER`, `ACCOUNTANT`, `STAFF`), JWT login/refresh/logout & `/auth/me/`
  - [x] `BusinessProfile` & `BusinessSettings` with GSTIN/state-code validation
  - [x] `FinancialYear` (April–March) with atomic activation and single-active DB constraint
  - [x] Immutable `AuditLog` restricted to Super Admin, Administrator, and Accountant
  - [x] `Customer` & `Vendor` CRUD APIs with GSTIN/mobile/PIN validation, search, filtering, soft-delete
  - [x] `ServiceCategory`, `Service` (seasonal/weekend/event pricing), and `Resource` (Cottage, Tent, Hall, Lawn) APIs
  - [x] Migrations applied, `seed_defaults` management command verified, OpenAPI schema validated (`0` errors), `pytest` 9/9 passed
- [x] **Phase 3: Booking and Operations**
  - [x] `Booking`, `BookingItem`, `BookingLedgerEntry`, `BookingHistory`, and `ResourceBlock` models with DB constraints & indexes
  - [x] Transactional availability & conflict-prevention engine (`select_for_update` + overlap checks across bookings & maintenance blocks)
  - [x] Full booking lifecycle (`ENQUIRY`, `TENTATIVE`, `CONFIRMED`, `CHECKED_IN`, `CHECKED_OUT`, `CANCELLED`, `NO_SHOW`) + resource occupancy updates
  - [x] Booking-level financial ledger (advance, partial, final, refund, adjustment) with duplicate transaction-reference prevention, separate from GST invoices
  - [x] Booking dashboard, daily/weekly/monthly calendar, resource availability, and maintenance APIs
  - [x] React + TypeScript UI for Login, Booking Dashboard, Create/Edit Booking, Booking Details & Check-in/Check-out, Payment Ledger, Calendar, and Resource Availability
  - [x] Backend `pytest` 12/12 passed, OpenAPI schema 0 errors, frontend `tsc && vite build` passed, `vitest` 2/2 passed
- [x] **Phase 4: GST and Billing Engine**
  - [x] `GSTConfiguration` & `GSTRuleVersion` with `DRAFT -> PENDING_APPROVAL -> APPROVED -> RETIRED` compliance approval workflow
  - [x] Independent `apps.gst.engine` supporting intra-state CGST+SGST, inter-state IGST, IGST Sec 12 Place-of-Supply rules, tax-inclusive/exclusive pricing, rounding, and unit-rate thresholds
  - [x] `Invoice`, `InvoiceItem`, `InvoiceTaxSnapshot` with atomic FY sequential numbering (`SELECT FOR UPDATE`), Indian currency-in-words, Credit/Debit Notes, duplication, and multiple invoices per booking
  - [x] ReportLab A4 Tax Invoice / Credit Note / Debit Note PDF generator + Celery task
  - [x] Backend `pytest` 17/17 passed, `manage.py check` 0 issues, OpenAPI schema 0 errors
- [x] **Phase 5: Financial Management**
  - [x] `Payment` & `PaymentAllocation` with atomic multi-invoice allocation, duplicate `(payment_method, transaction_id)` guard, refund RBAC, daily collections, and A5 Receipt PDF
  - [x] `Expense`, `ExpenseAttachment` (validated upload), and `VendorPayment` with explicit `is_itc_eligible` tracking and Admin-only deletion
  - [x] Customer Ledger (`/api/v1/customers/{id}/ledger/`) and Vendor Ledger (`/api/v1/vendors/{id}/ledger/`)
  - [x] Backend `pytest` 19/19 passed, `manage.py check` 0 issues, OpenAPI schema 0 errors
- [x] **Phase 6: Frontend**
  - [x] 10-item sidebar navigation (Dashboard, Billing & Invoices, Bookings, Customers, Services, Payments, Expenses, Vendors, Reports, Settings)
  - [x] Live database-backed `DashboardSummaryView` (`/api/v1/dashboard/summary/`) with Recharts revenue & expense charts and date filters
  - [x] Reception-friendly, keyboard-accessible Billing Workspace (`F2` service search, `Ctrl+S` draft, `Ctrl+Enter` issue, live GST preview, A4 PDF/Print)
  - [x] Customers, Services, Payments, Expenses (with ITC flag), Vendors, and Settings/Health pages connected to live APIs
  - [x] Frontend `tsc && vite build` passed, `vitest` 3/3 passed, backend `pytest` 19/19 passed
- [x] **Phase 7: Reports and Analytics**
  - [x] Financial Report (`/api/v1/reports/financial/`) separating cash collections, invoiced revenue, and estimated operating surplus
  - [x] GST Report (`/api/v1/reports/gst/`) with CGST/SGST/IGST totals, HSN/SAC summary, rate-wise sales, and eligible ITC vs recorded input GST
  - [x] Operational Report (`/api/v1/reports/operational/`) with booking stats, resource occupancy, service-wise revenue, customer & vendor summaries
  - [x] CSV, Excel (`.xlsx` via `openpyxl`), and PDF (`reportlab`) export endpoint (`/api/v1/reports/export/`) + frontend Reports UI
  - [x] Backend `pytest` 20/20 passed, frontend `tsc && vite build` passed, `vitest` 3/3 passed
- [x] **Phase 8: Quality Assurance**
  - [x] DRF rate limiting (`AnonRateThrottle`, `UserRateThrottle`, `LoginRateThrottle`) and production HTTPS security headers
  - [x] End-to-end QA test (`apps/core/test_e2e.py`) covering Booking → Check-in → Invoice → Issue → Payment → Check-out → PDF → GST Report → Backup retention
  - [x] Full backend `pytest` 21/21 passed, `manage.py check` 0 issues, OpenAPI schema 0 errors, frontend `tsc && vite build` passed, `vitest` 3/3 passed
- [x] **Phase 9: Deployment**
  - [x] Production Docker Compose (`docker-compose.prod.yml`), Gunicorn backend, `frontend/Dockerfile.prod`, and `docker/nginx.prod.conf`
  - [x] Automated PostgreSQL backup & retention (`scripts/backup_db.sh` + Celery `scheduled_daily_backup`) and tested restore script (`scripts/restore_db.sh`)
  - [x] Updated `README.md` with production deployment, HTTPS reverse proxy, and backup/restore instructions
