# Requirements verification

The Stage 10 backend run passed 111 tests against PostgreSQL `hotelhub_test`. The API journey uses FastAPI TestClient. The separate `verify_stage7_http.py` script exercises administrator catalog CRUD and reports over TCP. Full browser automation was not performed.

## Manual verification reported by the project owner

- Completed the booking lifecycle from creation through confirmation, check-in and check-out. Also verified booking cancellation.
- Verified direct URL navigation, role-based access restrictions and the mobile layout.
- Previously verified the administrator dashboard, all four reports, room deletion and room thumbnails.
- Performed an initial visual inspection of the UML diagrams. The class diagram layout still requires visual refinement.

All endpoint paths below are relative to `/api/v1`. Backend paths are relative to `backend/`; frontend paths are relative to `frontend/src/`.

| Requirement | Implemented functionality | Backend; frontend | Endpoints | Automated evidence and limitations |
| --- | --- | --- | --- | --- |
| FR-01 | Registration, login and role checks | `app/api/auth.py`, `app/application/auth.py`; `auth.tsx`, `pages/AuthPage.tsx` | `/auth/register`, `/auth/login`, `/auth/me` | `test_auth.py`, `test_integration_journey.py` |
| FR-02 | Room catalog, category, description and image | `app/api/catalog.py`; `pages/Catalog.tsx`, `components/RoomCard.tsx` | `/rooms`, `/rooms/{id}`, `/room-categories` | `test_catalog.py`; images and fallback require browser check |
| FR-03 | Price, capacity, amenity and date filters | `app/api/catalog.py`, `app/infrastructure/catalog_repository.py`; `pages/Catalog.tsx`, `components/SearchBar.tsx` | `/rooms`, `/amenities` | `test_catalog.py`, `test_integration_journey.py` |
| FR-04 | Preview and creation with availability | `app/application/booking.py`, `app/api/booking.py`; `pages/BookingPage.tsx` | `/bookings/preview`, `/bookings` | `test_booking_api.py`, `test_integration_journey.py`; PostgreSQL exclusion and race tests |
| FR-05 | Optional service selection and quantities | `app/domain/pricing.py`, `app/application/booking.py`; `pages/BookingPage.tsx` | `/services`, `/bookings/preview`, `/bookings` | `test_booking_domain.py`, `test_booking_api.py` |
| FR-06 | Strategy, charges and immutable snapshots | `app/domain/pricing.py`, `app/domain/booking.py`; `pages/BookingPage.tsx`, `pages/Account.tsx` | `/bookings/preview`, `/bookings`, `/bookings/{id}` | `test_booking_domain.py`, `test_booking_api.py` |
| FR-07 | Profile and booking history | `app/api/account.py`, `app/api/booking.py`; `pages/Account.tsx` | `/profile`, `/bookings`, `/bookings/{id}` | `test_lifecycle_api.py`, `test_integration_journey.py` |
| FR-08 | Cancellation and extension | `app/domain/booking.py`, `app/application/booking.py`; `pages/Account.tsx` | `/bookings/{id}/cancel`, `/bookings/{id}/extend` | `test_booking_state.py`, `test_lifecycle_api.py`, `test_integration_journey.py` |
| FR-09 | Completion award and loyalty history | `app/infrastructure/booking_repository.py`, `app/api/account.py`; `pages/Account.tsx` | `/loyalty`, `/loyalty/transactions`, `/admin/bookings/{id}/check-out` | `test_lifecycle_api.py`, `test_integration_journey.py` |
| FR-10 | In-app event notifications and read state | `app/domain/events.py`, `app/infrastructure/booking_repository.py`, `app/api/account.py`; `pages/Account.tsx` | `/notifications`, `/notifications/{id}/read` | `test_lifecycle_api.py`, `test_integration_journey.py` |
| FR-11 | Catalog CRUD and booking management | `app/api/admin_catalog.py`, `app/api/booking.py`; `pages/AdminCatalog.tsx`, `pages/AdminArea.tsx` | `/admin/rooms`, `/admin/room-categories`, `/admin/services`, `/admin/bookings` and item paths | `test_admin_catalog.py`, `test_admin_rooms.py`, `test_admin_bookings.py`; TCP `verify_stage7_http.py` |
| FR-12 | Confirmation, check-in and check-out | `app/domain/booking.py`, `app/application/booking.py`; `pages/AdminArea.tsx` | `/admin/bookings/{id}/confirm`, `/check-in`, `/check-out` | `test_booking_state.py`, `test_admin_bookings.py`, `test_lifecycle_api.py`, `test_integration_journey.py` |
| FR-13 | Historical occupancy | `app/domain/reports.py`, `app/infrastructure/report_repository.py`; `pages/AdminReports.tsx` | `/admin/reports/occupancy` | `test_reports.py`, `test_admin_rooms.py`; manual report check reported by the project owner |
| FR-14 | Completed-booking revenue | `app/domain/reports.py`, `app/infrastructure/report_repository.py`; `pages/AdminReports.tsx` | `/admin/reports/monthly-revenue` | `test_reports.py`; manual report check reported by the project owner |
| FR-15 | Category popularity | `app/domain/reports.py`, `app/infrastructure/report_repository.py`; `pages/AdminReports.tsx` | `/admin/reports/category-popularity` | `test_reports.py`; manual report check reported by the project owner |
| FR-16 | Returning customers | `app/domain/reports.py`, `app/infrastructure/report_repository.py`; `pages/AdminReports.tsx` | `/admin/reports/returning-customers` | `test_reports.py`; manual report check reported by the project owner |

## Remaining manual browser checks

- After the logout change, sign out from a customer account page and from an administrator page. In each case check that the public homepage opens signed out and replaces the page where sign-out occurred in browser history.
- Open a protected customer account link while signed out and follow its sign-in prompt. Verify the return URL after signing in. Check session expiry separately.
- On isolated test data, check profile edits, booking extensions, loyalty history, notification read state, image fallback, invalid report periods and recovery from a lost mutation response. These individual checks have no recorded manual result here.

## Design patterns and limits

The implementation participants and interactions are described in [patterns](patterns.md). The domain has no FastAPI or SQLAlchemy imports. There is no payment processing, external notification delivery, event queue or automatic event retry. Reports materialize historical data and room nights in memory; the dashboard loads all booking pages. Seeded room images and fonts use external services. See [architecture](architecture.md) for transaction and report semantics.
