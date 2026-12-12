# HotelHub PostgreSQL schema design

This is a proposed logical schema, not an executed migration. It supports one hotel and follows [architecture](architecture.md) and [requirements](requirements.md). PostgreSQL dates are calendar dates; `timestamptz` values are instants interpreted for hotel rules and reports in `Europe/Kyiv`. Monetary columns are UAH `numeric(12,2)`; the application uses `Decimal` and `ROUND_HALF_UP` before persistence. UUIDs are supplied by the application. Every column is `NOT NULL` unless marked nullable. Primary keys (PK) and foreign keys (FK) use the types shown below.

## Tables and columns

| Table | Columns and types | Keys, constraints and purpose |
| --- | --- | --- |
| `users` | `id uuid`, `name varchar(200)`, `email varchar(320)`, `password_hash text`, `role varchar(20)`, `created_at timestamptz` | PK `id`; unique index on `lower(email)`; role is `Customer` or `Administrator`; guest is not stored. Store a password hash, never a password. |
| `room_categories` | `id uuid`, `name varchar(40)`, `description text`, `base_nightly_rate numeric(12,2)` | PK `id`; unique `name`; initial categories Economy, Standard and Suite; rate >= 0. |
| `rooms` | `id uuid`, `category_id uuid`, `number varchar(30)`, `capacity integer`, `description text`, `photo_references jsonb`, `is_active boolean`, `created_at timestamptz` | PK `id`; FK `category_id` to `room_categories`; unique `number`; capacity > 0; JSON must be an array of photo reference strings, verified by application validation. |
| `amenities` | `id uuid`, `name varchar(100)` | PK `id`; unique `name`. |
| `room_amenities` | `room_id uuid`, `amenity_id uuid` | Composite PK `(room_id, amenity_id)`; FKs to `rooms` and `amenities`. Index `amenity_id` for reverse filtering. |
| `room_activity_periods` | `id uuid`, `room_id uuid`, `start_date date`, `end_date date` nullable | PK `id`; FK `room_id` to `rooms`; end is exclusive; `end_date IS NULL OR end_date > start_date`; exclusion constraint below prevents overlaps, including open-ended periods. |
| `additional_services` | `id uuid`, `type varchar(20)`, `description text`, `unit_price numeric(12,2)`, `is_active boolean` | PK `id`; type is `meals`, `transfer` or `spa`; unit price >= 0. Different catalog entries may have the same type. |
| `bookings` | `id uuid`, `customer_id uuid`, `room_id uuid`, `category_id uuid`, `check_in date`, `check_out date`, `status varchar(20)`, `pricing_strategy varchar(20)`, `pricing_parameters jsonb`, `base_rate_snapshot numeric(12,2)`, `room_subtotal numeric(12,2)`, `total numeric(12,2)`, `created_at timestamptz`, `updated_at timestamptz`, `confirmed_at timestamptz` nullable, `checked_in_at timestamptz` nullable, `completed_at timestamptz` nullable, `cancelled_at timestamptz` nullable | PK `id`; FKs to `users`, `rooms` and `room_categories`. Category is captured at creation for historical popularity reporting. Unique `(id, customer_id)` supports the composite loyalty FK. `check_out > check_in`; strategy is `standard`, `seasonal` or `long_stay`; parameters is a JSON object; monetary values >= 0; status and timestamp checks below. Availability exclusion below. |
| `booking_nightly_rates` | `booking_id uuid`, `night_date date`, `rate numeric(12,2)` | Composite PK `(booking_id, night_date)`; FK `booking_id` to `bookings`; rate >= 0. One saved rate per booked night. |
| `booking_service_items` | `id uuid`, `booking_id uuid`, `service_id uuid`, `service_type_snapshot varchar(20)`, `service_description_snapshot text`, `quantity integer`, `unit_price_snapshot numeric(12,2)`, `line_total numeric(12,2)` | PK `id`; FKs to `bookings` and `additional_services`; quantity > 0; values >= 0; `line_total = quantity * unit_price_snapshot`; snapshot type is `meals`, `transfer` or `spa`. |
| `loyalty_transactions` | `id uuid`, `booking_id uuid`, `customer_id uuid`, `points integer`, `created_at timestamptz` | PK `id`; unique `booking_id`; composite FK `(booking_id, customer_id)` to `bookings(id, customer_id)` ensures the award belongs to the booking's customer; points >= 0. |
| `notifications` | `id uuid`, `recipient_id uuid`, `event_id uuid`, `message text`, `created_at timestamptz`, `read_at timestamptz` nullable | PK `id`; FK `recipient_id` to `users`; unique `(event_id, recipient_id)`; nullable `read_at` means unread. Events are transient, so `event_id` is a correlation ID, not an FK. |

Foreign keys use `ON DELETE RESTRICT` by default, preserving booking, pricing, room activity and loyalty history. Catalog records referenced by history are deactivated rather than deleted. Join table entries can be removed explicitly when editing amenities. `rooms.is_active` and the activity history are updated in the same transaction; a room may have zero or more periods. Database types and constraints shown are design requirements; Alembic will create them later.

Room deletion locks the room first and rejects any booking reference, regardless of status. It also rejects any activity period starting before the current Europe/Kyiv date, since such a valid period contributes at least one elapsed room night. When neither condition applies, amenity links and activity periods without elapsed nights (including same-day activity) are removed with the room in one transaction. Foreign keys remain restrictive, and any failure rolls back the cleanup. This preserves historical occupancy denominators.

## PostgreSQL constraints

Install `btree_gist` via an Alembic migration where the database role is permitted to create the extension. The active booking constraint is an authoritative guard against concurrent overlapping inserts and extensions:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

ALTER TABLE bookings
  ADD CONSTRAINT bookings_valid_dates CHECK (check_out > check_in),
  ADD CONSTRAINT bookings_status_check CHECK
    (status IN ('Pending', 'Confirmed', 'CheckedIn', 'Completed', 'Cancelled')),
  ADD CONSTRAINT bookings_active_room_dates_excl EXCLUDE USING gist
    (room_id WITH =, daterange(check_in, check_out, '[)') WITH &&)
    WHERE (status IN ('Pending', 'Confirmed', 'CheckedIn'));

ALTER TABLE room_activity_periods
  ADD CONSTRAINT room_activity_valid_dates CHECK
    (end_date IS NULL OR end_date > start_date),
  ADD CONSTRAINT room_activity_no_overlap EXCLUDE USING gist
    (room_id WITH =, daterange(start_date, end_date, '[)') WITH &&);
```

`daterange` with a null upper bound is unbounded. The constraint prevents overlapping activity periods; the application locks the room row when changing activity, coalesces same-day changes and keeps the open period and `is_active` consistent. Adjacent periods are allowed. For bookings, intervals meet without overlap when one check-out equals the next check-in. The application handles PostgreSQL exclusion violation SQLSTATE `23P01` as an unavailable room and rolls back the transaction; a preliminary availability query alone cannot guarantee this under concurrency. Completed bookings remain in historical occupancy reports but are excluded from the availability constraint.

Checks on `bookings` additionally require: Pending has no transition timestamps; Confirmed has `confirmed_at` and no check-in, completion or cancellation timestamp; CheckedIn has `confirmed_at` and `checked_in_at` but no completion or cancellation timestamp; Completed has `confirmed_at`, `checked_in_at` and `completed_at` but no cancellation timestamp; Cancelled has `cancelled_at`, no check-in or completion timestamp, and may have `confirmed_at` if cancelled after confirmation. Require `updated_at >= created_at`, and when both exist `completed_at >= checked_in_at`. Other transition order, actor ownership, current hotel-local date, and terminal-state rules are validated in the domain/application layer under a row lock; time-dependent checks must not be implemented as a PostgreSQL `CHECK` using the current clock.

## Price history and transactions

At creation, store the room's current category ID, base rate, chosen strategy and its parameters, each dated night rate, each selected service's type, description, quantity, unit price and line total, the room subtotal and booking total. The application checks one night row for every date in `[check_in, check_out)`, the subtotal is the sum of those rows, and the total is the subtotal plus item line totals. Cross-row sums and date coverage cannot be enforced by simple `CHECK` constraints; application transaction logic must validate them before commit. Completed totals and snapshots are immutable. During extension, lock the booking, preserve existing nightly rates and service items, append rates for new dates using the original saved strategy/base rate/parameters and update subtotal, total and dates atomically. Catalog price changes never rewrite booking snapshots.

For creation, extension and lifecycle operations, application services own one database transaction. The facade publishes creation/extension events and the lifecycle service publishes transition events synchronously before commit. Subscribers use the same session; any failure rolls back booking, snapshot, notification and loyalty changes together. The completion handler checks the transition under `SELECT ... FOR UPDATE`, inserts `floor(total * 0.05)` points, and commits the completion and award together. The unique booking FK prevents a second award; it provides at-most-one, while the transaction and mandatory completion subscriber ensure one award for every successfully committed completion. No subscriber commits independently and no outbox or worker is used.

Current local date guards, active room/service selection, authorization, extension rules and lifecycle state-specific guards are evaluated by the application. Lock room and selected service rows while checking active status for creation, so concurrent deactivation cannot race the selection. Lock the booking row for extension and lifecycle operations; use the exclusion constraint for room conflicts. Transactionally update `updated_at` and transition timestamps with the booking changes. Report formulas and day-granularity activity semantics are specified in [architecture](architecture.md).

## Indexes

The shared `READ COMMITTED` locking protocol in [architecture](architecture.md) applies to every booking and room-activity writer: lock room first, then re-read and lock the booking; lock selected services in stable order after the room. A booking's room and customer references cannot be changed after creation; all database writers must honor this invariant. Check-in rejects another CheckedIn booking for that room. Deactivation rejects any Pending, Confirmed or CheckedIn booking. Extension rejects inactive rooms. Re-check these conditions after locking and hold locks until commit or rollback. Public registration creates only Customer accounts; administrators are provisioned separately.

Primary keys, unique constraints, the case-insensitive email index and exclusion constraints create their own indexes. Add B-tree indexes on `rooms(category_id, is_active)`, `room_amenities(amenity_id)`, `room_activity_periods(room_id, start_date)`, `bookings(customer_id, created_at DESC)`, `bookings(category_id, completed_at)` with `WHERE status = 'Completed'`, `bookings(completed_at)` with the same predicate, `booking_service_items(booking_id)`, `booking_service_items(service_id)` and `notifications(recipient_id, created_at DESC)`. The nightly-rate composite PK supports lookup by booking. The GiST exclusions support overlap checks. The unique loyalty booking index supports duplicate prevention; add `loyalty_transactions(customer_id, created_at)` for account history. Reassess index choices with real queries before implementation.
