# Billing and operations audit

## Initial findings

| Priority | Area | Cause and impact |
|---|---|---|
| Critical | Accounts | User management allows an administrator to update privileged accounts without checking the target. |
| High | Booking → billing | The workspace reconstructs invoices in the browser and submits to the generic invoice endpoint. Booking item IDs are omitted, GST and codes are cleared, and customer lookup depends on the first paginated result page. The dedicated conversion endpoint exists but is unused by this flow. |
| High | Booking → billing | The conversion endpoint forces the business state as place of supply and does not validate selected item ownership or prevent rebilling selected items. |
| High | Payments | Booking ledger and invoice payment records have separate paths; advance and later collections require careful reconciliation. |
| High | Concurrency | Invoice issuance reads status before locking the invoice. Booking and payment reference generation uses the last existing reference. |
| Medium | UI | Booking and billing dropdowns load only the first page of customers/services. Preview errors are swallowed and old totals can remain visible. Billing has no booking selector without a navigation parameter. |
| Medium | Authentication | Refresh rotation leaves old refresh tokens valid. |
| Medium | Reports | Dashboard invoice totals include tax and credit/debit notes need separate accounting review. Verify definitions against report queries. |
| Medium | Deployment | Optional Django SPA route does not capture asset paths. |
| Medium | QA | Frontend tests cover only three navigation screens. SQLite cannot verify PostgreSQL row-lock behavior. |

## Scope reviewed

Django models, serializers, views, services and migrations across accounts, core, customers, vendors, catalog, bookings, GST, billing, payments, expenses and reports; React routes, pages, API client and shared UI; deployment configuration and existing tests. Further verification is recorded below as repairs are completed. No production database has been modified.

## Repair status

- Booking conversion and preview — FIXED AND VERIFIED by API regression test for linked items, discount, totals and duplicate rejection.
- Privileged account updates/deletion — FIXED BUT NOT FULLY VERIFIED by dedicated permission tests.
- Invoice issue locking — FIXED BUT NOT FULLY VERIFIED on PostgreSQL.
- Booking discount — FIXED AND VERIFIED in conversion test. Migration 0002 adds a zero-default field.
- Booking billing selection and review UI — FIXED BUT NOT FULLY VERIFIED in a browser.
- Reference generation concurrency, refresh-token revocation, payment reconciliation, reporting definitions, SPA asset route and broader UI review — NOT FIXED.
- Full PostgreSQL, browser, Windows deployment and all requested end-to-end scenarios remain unverified.
