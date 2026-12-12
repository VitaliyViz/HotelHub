# Implementation plan

Each stage is independently reviewable; retain a working end-to-end path and favor simple Python and straightforward TypeScript over decorative work. The file lists describe the implemented stages; Stage 10 verification is recorded in verification.md. Each stage's essential tests are run when its implementation is introduced. The user reviews and commits changes personally.

## 1. Project initialization

- **Files/modules:** `backend/app/main.py`, configuration and dependency files, `backend/tests/`, `frontend/src/App.tsx`, Vite, TypeScript and Tailwind configuration, PostgreSQL environment example.
- **Requirements:** NFR-01–04; no FR complete yet.
- **Depends on:** documented design.
- **Acceptance:** FastAPI and React start locally; configuration points to PostgreSQL without committing secrets; no business features are claimed complete.
- **Tests:** backend smoke test and frontend build.
- **Commit:** `chore: initialize backend and frontend`

## 2. Persistence and seed data

- **Files/modules:** `backend/app/infrastructure/`, model mappings, `backend/alembic/`, migration configuration, seed script and persistence tests.
- **Requirements:** persistence foundation for FR-02–16.
- **Depends on:** stage 1.
- **Acceptance:** migrations create documented schema, `btree_gist` constraints and unique loyalty award; repeatable seed creates three categories, rooms, amenities, services and a separately provisioned demo administrator without hardcoded production credentials.
- **Tests:** upgrade/downgrade on PostgreSQL, overlap under concurrent transactions, constraints and seed repeatability.
- **Commit:** `feat: add database schema and demo data`

## 3. Authentication and authorization

- **Files/modules:** domain user, application auth, API auth routes and schemas, password hashing/JWT wiring.
- **Requirements:** FR-01.
- **Depends on:** stages 1–2.
- **Acceptance:** registration creates only Customer, login issues JWT, `/auth/me` resolves trusted role, administrator routes enforce permissions.
- **Tests:** duplicate email, password verification, forged role, invalid/expired JWT and role denial.
- **Commit:** `feat: implement authentication and authorization`

## 4. Catalog

- **Files/modules:** room/category/amenity/service domain and repository modules, catalog service and API routes.
- **Requirements:** FR-02, FR-03.
- **Depends on:** stages 1–2.
- **Acceptance:** public catalog shows active rooms, descriptions and photo references, categories and active services; price, capacity, amenities and date filters work.
- **Tests:** combined filters, exclusive check-out availability, inactive entries and pagination.
- **Commit:** `feat: implement room catalog and filters`

## 5. Booking creation

- **Files/modules:** domain pricing strategies, decorators and builder, application booking facade and API booking routes, repository operations.
- **Requirements:** FR-04, FR-05, FR-06; creation notification portion of FR-10.
- **Depends on:** stages 2–4.
- **Acceptance:** customer can preview and create a Pending booking with optional services; server calculates and stores immutable UAH snapshots, locks room and persists notifications atomically.
- **Tests:** pricing boundaries, decorator quantities and rounding, invalid dates, active checks, concurrent overlaps and subscriber rollback.
- **Commit:** `feat: implement booking creation and pricing`

## 6. Booking lifecycle and customer account

- **Files/modules:** state classes, lifecycle service, observer publisher/subscribers, booking/account/notification repositories and API modules.
- **Requirements:** FR-07, FR-08, FR-09, FR-10, FR-12.
- **Depends on:** stages 3 and 5.
- **Acceptance:** profile and history, cancellation, extension, administrator transitions, notifications and exactly-once completion points work with room-first locking and rollback.
- **Tests:** authorization/ownership, date and state guards, inactive room, active occupancy, concurrent extension/check-in/deactivation, unique award and subscriber failure rollback.
- **Commit:** `feat: implement booking lifecycle and loyalty`

## 7. Administration and reports

- **Files/modules:** admin services/routes, report repository and four Template Method generators.
- **Requirements:** FR-11–16.
- **Depends on:** stages 2–6.
- **Acceptance:** admins manage catalog/booking records, cannot deactivate rooms with active bookings, and view four reports using documented historical formulas.
- **Tests:** role checks, deactivation race, report fixtures for completed stays, inactive history, zero capacity, monthly revenue, popularity and returning customers.
- **Commit:** `feat: add administration and reports`

## 8. Customer frontend

- **Files/modules:** `frontend/src/api/`, shared components, auth, catalog, booking and account pages.
- **Requirements:** FR-01–10.
- **Depends on:** stages 3–6.
- **Acceptance:** register, log in, filter rooms, preview/book, cancel/extend and view profile, history, points and notifications; show API errors and server totals.
- **Tests:** frontend build and manual end-to-end customer journey, including invalid dates and overlap conflict.
- **Commit:** `feat: add customer pages`

## 9. Administrative frontend

- **Files/modules:** admin pages, forms, booking actions and reports in `frontend/src/`.
- **Requirements:** FR-11–16.
- **Depends on:** stages 7–8.
- **Acceptance:** administrators manage hotel data, perform booking transitions and view reports; authorization errors are surfaced.
- **Tests:** frontend build and manual admin journey, deactivation and occupied-room check-in conflicts.
- **Commit:** `feat: add administrative dashboard`

## 10. Integration and documentation

- **Files/modules:** backend integration tests, frontend fixes, README and documentation updates.
- **Requirements:** FR-01–16 and NFR-01–08.
- **Depends on:** stages 1–9.
- **Acceptance:** reproducible setup, complete customer/admin journey, no known blocking issues; documentation matches implemented behavior and diagrams are regenerated when tools are available.
- **Tests:** Pytest against PostgreSQL, migration/seed replay, frontend build and end-to-end smoke journey, including concurrent booking and atomic loyalty rollback.
- **Commit:** `test: validate end-to-end workflows`

## Functional requirement traceability

| Requirement | API modules | Stages | Essential test |
| --- | --- | --- | --- |
| FR-01 | auth | 3, 8, 10 | registration forces Customer; JWT login |
| FR-02 | rooms, room-categories | 4, 8, 10 | categories, descriptions and photographs |
| FR-03 | rooms | 4, 8, 10 | combined price/capacity/amenity/date filters |
| FR-04 | bookings | 5, 8, 10 | valid creation and concurrent overlap |
| FR-05 | services, bookings | 4, 5, 8, 10 | service selection and quantities |
| FR-06 | bookings | 5, 8, 10 | strategy priority, rounding and authoritative total |
| FR-07 | profile, bookings | 6, 8, 10 | own profile and booking history |
| FR-08 | bookings | 6, 8, 10 | ownership, state, extension dates and availability |
| FR-09 | loyalty, admin bookings | 6, 8, 10 | exactly one award on completion and rollback |
| FR-10 | notifications, bookings | 5, 6, 8, 10 | event notifications and read status |
| FR-11 | admin rooms, room-categories, services, bookings | 7, 9, 10 | admin permissions and room deactivation guard |
| FR-12 | admin bookings | 6, 7, 9, 10 | transitions, guards and occupied-room race |
| FR-13 | admin reports/occupancy | 7, 9, 10 | historical completed room-nights |
| FR-14 | admin reports/monthly-revenue | 7, 9, 10 | completed totals by local completion month |
| FR-15 | admin reports/category-popularity | 7, 9, 10 | completed bookings by saved category |
| FR-16 | admin reports/returning-customers | 7, 9, 10 | two completions as of interval end |

## Defense checklist: seven GoF patterns

- [ ] **Strategy:** three interchangeable pricing algorithms, priority and saved policy demonstrated.
- [ ] **Decorator:** room component and optional meals, transfer and SPA decorators with quantities demonstrated.
- [ ] **State:** five state classes implement valid and invalid lifecycle behavior.
- [ ] **Observer:** synchronous subscribers share a transaction; rollback and one loyalty award demonstrated.
- [ ] **Builder:** required booking inputs, optional services and snapshot validation demonstrated.
- [ ] **Facade:** booking workflow coordinates availability, pricing, construction, persistence and events.
- [ ] **Template Method:** shared report workflow and four specialized calculations demonstrated.
