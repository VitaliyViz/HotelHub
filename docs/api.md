# HotelHub REST API contract

All paths below use the `/api/v1` prefix. Guests may access public operations; protected requests use `Authorization: Bearer <JWT>`. The server validates the token, loads the current role and checks ownership and administrator permissions; hiding UI controls is not authorization. Public registration always creates a Customer, accepts no role and rejects unexpected fields. Administrators are provisioned separately. The backend calculates all prices; requests containing a total or price are rejected rather than trusted.

## Conventions

- IDs are UUID strings. Dates use `YYYY-MM-DD` and timestamps use ISO 8601 with an offset, for example `2026-08-01T12:00:00Z`. Hotel-local rules and reports use Europe/Kyiv; intervals are `[start, end)`.
- JSON monetary values are decimal strings with two digits after the decimal point, in UAH (for example `"1250.00"`). Service quantities and loyalty points are integers.
- List endpoints accept `page` (default 1) and `page_size` (default 20, maximum 100) and return `{ "items": [...], "page": 1, "page_size": 20, "total": 0 }`. Filters are optional unless stated, combine with AND, and use repeated `amenity_id` for multiple amenities (all must match).
- Errors use `{ "error": { "code": "room_unavailable", "message": "Room is unavailable", "details": [] } }`; `details` can contain `{ "field": "check_out", "message": "Invalid date" }`. Never return secrets or internal database errors.
- `200` is a successful read or update, `201` a creation, `204` a successful deletion with no body. `400` covers malformed JSON or unsupported parameters, `401` missing/invalid credentials, `403` wrong role or ownership, `404` missing resource, `409` conflicts such as duplicate email, invalid state or unavailable room, and `422` invalid field values or business validation. Requests with inaccessible owned resources return `403` after lookup. Unexpected failures return `500` with the same error envelope.
- Requests and responses use JSON, except `204`; fields below are exact contract names. Optional fields may be omitted; nullable fields are explicitly marked. List responses wrap the indicated object type in the pagination envelope. No endpoint accepts role or price overrides on public/customer actions.

## Resource shapes

- `User`: `{id, name, email, role}`. `role` is `Customer` or `Administrator`.
- `Category`: `{id, name, description, base_nightly_rate}`. `Amenity`: `{id, name}`. `Service`: `{id, type, description, unit_price, is_active}`; type is `meals`, `transfer` or `spa`.
- `Room`: `{id, number, category: Category, capacity, description, photo_references: [string], amenities: [Amenity], is_active}`. Public endpoints return active rooms only.
- `Booking`: `{id, customer_id, room_id, category_id, check_in, check_out, status, pricing_strategy, nightly_rates: [{date, rate}], services: [{service_id, type, description, quantity, unit_price, line_total}], room_subtotal, total, currency: "UAH", created_at, updated_at, confirmed_at, checked_in_at, completed_at, cancelled_at}`. Transition timestamps are nullable. Status values are Pending, Confirmed, CheckedIn, Completed and Cancelled.
- `Quote`: `{room_id, check_in, check_out, pricing_strategy, nightly_rates: [{date, rate}], services: [{service_id, type, description, quantity, unit_price, line_total}], room_subtotal, total, currency: "UAH"}`. A quote is informational, does not reserve a room or guarantee price; creation recalculates using current catalog data.
- `BookingInput`: `{room_id, check_in, check_out, services: [{service_id, quantity}]}`; `services` defaults to `[]`, each quantity is a positive integer and duplicate service IDs are rejected. Check-in cannot be before the current local date; check-out is exclusive and later than check-in. Room and services must be active. Strategy selection and rounding follow [architecture](architecture.md).
- `Notification`: `{id, event_id, message, created_at, read_at}` (`read_at` nullable). `LoyaltyTransaction`: `{id, booking_id, points, created_at}`.

## Authentication and public catalog

| Method and endpoint | Role | Request / validation | Success response | Common errors |
| --- | --- | --- | --- | --- |
| POST `/auth/register` | Guest | `{name, email, password}`; valid email, nonempty name and password; no role | 201 `User` | 400, 409 duplicate email, 422 |
| POST `/auth/login` | Guest | `{email, password}` | 200 `{access_token, token_type: "bearer"}` | 400, 401 invalid credentials, 422 |
| GET `/auth/me` | Authenticated | Bearer token | 200 `User` | 401 |
| GET `/rooms` | Public | `page`, `page_size`, `min_price`, `max_price`, `capacity` (minimum), repeated `amenity_id`, and paired `check_in`, `check_out` for availability. Prices are current category base rates. | 200 paginated `Room` | 400, 422 invalid ranges or unpaired dates |
| GET `/rooms/{id}` | Public | Active room UUID | 200 `Room` | 404, 422 |
| GET `/room-categories` | Public | pagination | 200 paginated `Category` | 400, 422 |
| GET `/amenities` | Public | pagination | 200 paginated `Amenity` | 400, 422 |
| GET `/services` | Public | pagination; active services only | 200 paginated `Service` | 400, 422 |

## Customer operations

All require a Customer JWT. All IDs for owned bookings and notifications are checked against the caller.

| Method and endpoint | Request / validation | Success response | Common errors |
| --- | --- | --- | --- |
| GET `/profile` | none | 200 `User` | 401, 403 |
| PATCH `/profile` | `{name?, email?}`; at least one field | 200 `User` | 400, 401, 403, 409 duplicate email, 422 |
| POST `/bookings/preview` | `BookingInput`; validate dates, activity and current availability | 200 `Quote` | 400, 401, 403, 404, 409 unavailable, 422 |
| POST `/bookings` | `BookingInput`; server recalculates price and reserves atomically | 201 `Booking` | 400, 401, 403, 404, 409 unavailable, 422 |
| GET `/bookings` | pagination, optional `status` | 200 paginated own `Booking` | 400, 401, 403, 422 |
| GET `/bookings/{id}` | own booking | 200 `Booking` | 401, 403, 404, 422 |
| POST `/bookings/{id}/cancel` | no body; own Pending/Confirmed booking, before 14:00 local scheduled check-in and before actual check-in | 200 updated `Booking` | 401, 403, 404, 409 state/deadline, 422 |
| POST `/bookings/{id}/extend` | `{check_out}`; later than old check-out and today, active room, valid status and availability | 200 updated `Booking` with saved earlier rates | 400, 401, 403, 404, 409 inactive room, state or overlap, 422 invalid date |
| GET `/loyalty` | none | 200 `{balance: integer}` | 401, 403 |
| GET `/loyalty/transactions` | pagination | 200 paginated `LoyaltyTransaction` | 400, 401, 403, 422 |
| GET `/notifications` | pagination, optional `unread` boolean | 200 paginated `Notification` | 400, 401, 403, 422 |
| PATCH `/notifications/{id}/read` | no body; own notification; idempotent | 200 `Notification` | 401, 403, 404, 422 |

## Administration

All require an Administrator JWT. `RoomInput` is `{number, category_id, capacity, description, photo_references: [string], amenity_ids: [uuid], is_active}`. `CategoryInput` is `{name, description, base_nightly_rate}`; `ServiceInput` is `{type, description, unit_price, is_active}`. Prices in administrative input are decimal strings; nonnegative values and valid UUIDs are required. `PATCH` accepts any nonempty subset of the corresponding input and returns the complete updated resource. Activity changes and booking transitions use the lock and transaction rules in [database](database.md).

| Method and endpoint | Request / validation | Success response | Common errors |
| --- | --- | --- | --- |
| GET `/admin/rooms` | pagination, `is_active` optional | 200 paginated `Room` | 400, 401, 403, 422 |
| POST `/admin/rooms` | `RoomInput`; positive capacity and unique number | 201 `Room` | 400, 401, 403, 404, 409, 422 |
| GET `/admin/rooms/{id}` | room UUID | 200 `Room` | 401, 403, 404, 422 |
| PATCH `/admin/rooms/{id}` | partial `RoomInput`; deactivation forbidden with Pending, Confirmed or CheckedIn bookings | 200 `Room` | 400, 401, 403, 404, 409, 422 |
| DELETE `/admin/rooms/{id}` | reject any booking reference or activity contributing to elapsed room nights; remove only non-historical activity and amenity links atomically | 204 | 401, 403, 404, 409, 422 |
| GET `/admin/room-categories` | pagination | 200 paginated `Category` | 400, 401, 403, 422 |
| POST `/admin/room-categories` | `CategoryInput` | 201 `Category` | 400, 401, 403, 409, 422 |
| GET `/admin/room-categories/{id}` | category UUID | 200 `Category` | 401, 403, 404, 422 |
| PATCH `/admin/room-categories/{id}` | partial `CategoryInput` | 200 `Category` | 400, 401, 403, 404, 409, 422 |
| DELETE `/admin/room-categories/{id}` | reject deletion if referenced | 204 | 401, 403, 404, 409, 422 |
| GET `/admin/services` | pagination, optional `is_active` | 200 paginated `Service` | 400, 401, 403, 422 |
| POST `/admin/services` | `ServiceInput` | 201 `Service` | 400, 401, 403, 422 |
| GET `/admin/services/{id}` | service UUID | 200 `Service` | 401, 403, 404, 422 |
| PATCH `/admin/services/{id}` | partial `ServiceInput` | 200 `Service` | 400, 401, 403, 404, 422 |
| DELETE `/admin/services/{id}` | reject deletion if referenced | 204 | 401, 403, 404, 409, 422 |
| GET `/admin/bookings` | pagination, optional `status`, `room_id`, `customer_id` | 200 paginated `Booking` | 400, 401, 403, 422 |
| GET `/admin/bookings/{id}` | booking UUID | 200 `Booking` | 401, 403, 404, 422 |
| POST `/admin/bookings/{id}/confirm` | no body; Pending only | 200 `Booking` | 401, 403, 404, 409 state, 422 |
| POST `/admin/bookings/{id}/check-in` | no body; Confirmed, local date in stay, no other CheckedIn booking in room | 200 `Booking` | 401, 403, 404, 409 state/occupancy, 422 |
| POST `/admin/bookings/{id}/check-out` | no body; CheckedIn, instant >= checked-in instant; completion and loyalty atomic | 200 `Booking` | 401, 403, 404, 409 state, 422 |

For all report endpoints require `start` and `end` local dates (`end > start`) and Administrator role; invalid intervals return 422, malformed parameters 400, and missing/incorrect credentials 401/403. The interval is `[start, end)` and calculations follow [architecture](architecture.md).

| GET endpoint | 200 response |
| --- | --- |
| `/admin/reports/occupancy` | `{start, end, occupied_room_nights: integer, available_room_nights: integer, occupancy_percent: string or null}`; percentage null when denominator is zero. |
| `/admin/reports/monthly-revenue` | `{start, end, currency: "UAH", months: [{month: "YYYY-MM", revenue: decimal string}]}`; completed_at in interval, grouped by local completion month. |
| `/admin/reports/category-popularity` | `{start, end, items: [{category_id, category_name, completed_bookings: integer}]}` |
| `/admin/reports/returning-customers` | `{start, end, count: integer, customers: [{customer_id, name, completed_bookings: integer}]}`; counts follow the architecture's as-of-end rule. |
