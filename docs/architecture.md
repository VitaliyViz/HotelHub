# HotelHub architecture

## Layers and dependencies

HotelHub is one deployable backend (a layered monolith) and one React frontend. It serves one hotel. Dependencies point inward; the domain imports neither FastAPI nor SQLAlchemy. Runtime calls can cross outward through interfaces implemented by infrastructure.

| Layer | Responsibilities | Dependencies |
| --- | --- | --- |
| Frontend | React, TypeScript, Vite and Tailwind CSS; catalog, booking, account and administration screens; calls the REST API. | HTTP API |
| API | FastAPI routers, request and response validation, JWT authentication, role and ownership checks, error mapping. | Application contracts |
| Application | Use cases, booking facade, report coordination, transactions and repository interfaces. | Domain |
| Domain | Entities, date and pricing rules, state transitions and domain events; pattern participants where business logic belongs. | Python standard library only |
| Infrastructure | SQLAlchemy mappings and repository implementations, transaction management and PostgreSQL access. Alembic manages schema changes. | Application interfaces and domain |

The composition root wires concrete repositories and subscribers into application services. Dependency injection and repositories support this architecture; they are not counted as GoF patterns. The API never exposes persistence models directly.

## Proposed directory structure

```text
backend/
  app/
    api/             # routers, schemas, authentication and authorization
    application/     # use cases, facade, repository interfaces, reports
    domain/          # entities, rules, pricing, states and events
    infrastructure/  # SQLAlchemy mappings, repositories, transactions
    main.py          # application and dependency wiring
  alembic/           # database migrations
  tests/             # Pytest tests
frontend/
  src/
    api/             # REST client
    components/
    pages/
    App.tsx
docs/diagrams/
```

The backend implements this layered structure; report calculations and their repository protocol are in `domain/reports.py`, and the PostgreSQL implementation is in `infrastructure/report_repository.py`.

## API and access

Proposed REST modules are `auth`, `rooms` (catalog, categories and amenities), `bookings` (creation, history, cancellation and extension), `profile`, `notifications`, and `admin` (rooms, categories, services, booking operations and reports). Public catalog reads and registration/login are available to guests. JWT identifies an authenticated user; the server validates it and derives the current role from trusted data. Customer booking and profile operations check ownership. Every administrative operation checks the administrator role on the server; the UI is not an authorization boundary. Passwords are stored as secure password hashes, never as plaintext. No external email, SMS or payment gateway is involved.

## Domain model

All identifiers are stable IDs. Money is in UAH, uses `Decimal` in Python and fixed-scale `NUMERIC` in PostgreSQL. Round each calculated nightly rate and each service line to two decimal places using `ROUND_HALF_UP`; sum these rounded amounts for the room subtotal and booking total. Never use binary floating point for money. The minimum stay is one night; standard check-in is 14:00 and check-out is 12:00 in `Europe/Kyiv`.

| Type | Important attributes and responsibilities | Relationships |
| --- | --- | --- |
| User | id, name, email, password hash, role; represents a registered customer or administrator. | A customer owns bookings, loyalty transactions and notifications. A guest is an unauthenticated actor, not a stored user. |
| RoomCategory | id, name (Economy, Standard or Suite), description, base nightly rate; groups rooms and supplies their current base rate. | One category has many rooms. |
| Room | id, number, category, capacity, description, photo references, amenities, is_active, created_at; represents a bookable room. | One category; many amenities, bookings and activity periods. |
| RoomActivityPeriod | room, start_date, exclusive end_date (nullable while active); records room active dates for historical reporting. | Belongs to one room; periods cannot overlap. |
| Amenity | id, name; a catalog attribute used in filtering. | Many-to-many with rooms. |
| Booking | id, customer, room, check-in, exclusive check-out, status, price snapshots, total, created_at, confirmed_at, checked_in_at, completed_at, cancelled_at and updated_at; validates dates and delegates transitions to its state. Lifecycle timestamps are timezone-aware instants; transition timestamps are nullable until the corresponding transition. | One customer and room; owns service items; at most one loyalty award. |
| AdditionalService | id, type (meals, transfer, SPA), description, current unit price, is_active; available for selection and administration. | Referenced by booking service items. |
| BookingServiceItem | service reference, type and name snapshot, positive quantity, unit price snapshot, line total; preserves the selected charge. | Owned by exactly one booking; references one service. |
| LoyaltyTransaction | id, booking, customer, integer points and creation time; records the completion award. | Exactly one customer and booking; at most one award per booking. |
| Notification | id, recipient, event ID, message, created time, read time; records an in-app notification. | Belongs to one user. |
| BookingEvent | event ID, booking ID, event type and immutable event data; carries a lifecycle change to in-process subscribers. | Transient and published inside the lifecycle transaction. |

At creation, choose exactly one pricing strategy in priority order: long-stay for at least seven nights (10% off every night), otherwise seasonal if any night falls in June, July or August (20% surcharge only on those nights), otherwise standard (base nightly rate). Store the chosen strategy, base rate and parameters, immutable per-night rate snapshots, room subtotal, service item snapshots and total. A later catalog price change cannot alter existing charges or reports. On extension, retain the original strategy even if the longer stay would qualify for a different one; use the saved base rate and parameters for added nights, preserving existing night rates and service item prices. A seasonal booking applies its surcharge to new summer nights only. Service quantities are explicit and do not automatically increase on extension; the customer can select quantities during creation. A completed booking's total is immutable. Historical records must retain their room, category and service references; administrative removal must not erase referenced history (for example, by rejecting deletion).

## Availability and transactions

Public registration always creates a Customer; administrators are provisioned separately. All operations that create, extend, transition or cancel a booking, or change room activity, lock the room first with `SELECT FOR UPDATE`, then lock the relevant booking, and selected service rows in stable ID order. For an existing booking, read its immutable room ID, lock the room, then lock and re-read the booking. Under PostgreSQL `READ COMMITTED`, run checks as new statements after acquiring the room lock. Reject deactivation if Pending, Confirmed or CheckedIn bookings exist, reject extensions for inactive rooms, and reject check-in if another booking for the room is CheckedIn. Hold locks through commit or rollback. This shared protocol serializes checks with booking and activity changes; the exclusion constraint remains the overlap safeguard.

The stay interval is `[check_in, check_out)`, with check-out strictly later. A new check-in date cannot precede the current Europe/Kyiv date; only active rooms and services can be selected for new bookings. Extension requires a new check-out later than the existing check-out and the current local date. Pending, Confirmed and CheckedIn bookings reserve their room; Completed and Cancelled do not. PostgreSQL enforces non-overlap for active bookings using an exclusion constraint on room ID and `daterange(check_in, check_out, '[)')`, restricted to active statuses (with `btree_gist` for room ID). A check constraint validates the dates. The availability query improves feedback but is not the concurrency safeguard; the exclusion constraint also protects simultaneous inserts, extensions and status changes. For extension the query excludes the current booking ID, while the constraint remains authoritative. Translate a constraint conflict into an availability error. Availability filters use the same interval and status rules.

One application transaction covers an authorized create, extension or lifecycle change, booking and price snapshots, and any subscriber writes. `BookingRepository.lock_booking` retrieves the room ID, locks the room, then locks and re-reads the booking with `SELECT ... FOR UPDATE`. The facade uses this for extensions; the lifecycle service uses it for transitions. A State operation returns an updated booking. After it succeeds, `BookingLifecycleService` constructs and synchronously publishes its transition event before commit. The facade constructs and publishes creation and extension events in the same manner. Subscribers use the same database session and transaction, never commit independently and propagate failures; the application rolls back the entire operation on failure. Check-out sets Completed, records `completed_at` and its loyalty subscriber inserts exactly one award; a unique constraint on `LoyaltyTransaction.booking_id`, row locking and state validation prevent duplicate awards, including concurrent check-outs. Notifications and the award commit atomically with completion; a failed operation persists none of them. There is no outbox, background worker or automatic retry infrastructure.

## Lifecycle and report definitions

An administrator can check in a Confirmed booking on or after its check-in date and strictly before its check-out date, using the current Europe/Kyiv date; record `checked_in_at`. An administrator can check out only a CheckedIn booking at an instant not earlier than `checked_in_at`; early check-out is permitted, and the transition records the same instant as `completed_at`. Standard times are informational and do not impose an additional transition guard. Record `confirmed_at` and `cancelled_at` when those transitions occur, plus `created_at` and `updated_at` on creation and changes. Cancellation remains subject to BR-06.

Reports use a consistent database snapshot and a requested local-date interval `[start, end)`. For historical occupancy, only elapsed nights before today's Europe/Kyiv date are included. An occupied night is a room/date in the intersection of the report interval with `[local_date(checked_in_at), local_date(completed_at))` for Completed bookings, or `[local_date(checked_in_at), today)` for CheckedIn bookings. Same-day check-out contributes zero nights. Pending, Confirmed and Cancelled bookings contribute none. Completed stays therefore count in historical occupancy even though they do not block future availability. Distinct room/date pairs count once.

Available room-nights are distinct room/date pairs in the elapsed report interval for which a `RoomActivityPeriod` includes that date, union the occupied room/date pairs so historical occupied nights remain in the denominator. Occupancy is `100 × occupied room-nights / available room-nights`; return no percentage when the denominator is zero. Room activation and deactivation maintain non-overlapping day-granularity activity periods transactionally; changes take effect on the current hotel-local date. If activity changes more than once on a date, the final state for that date determines its activity history. The initial active period starts on the room's creation date. Inactive rooms remain visible in historical reports; a period has an exclusive end. This denominator measures hotel room-night capacity, not currently unbooked room-nights.

Monthly revenue is the sum of immutable totals of Completed bookings grouped by the Europe/Kyiv calendar month of `completed_at`, including selected services, regardless of stay dates. Category popularity counts completed bookings by category whose `completed_at` falls in the report interval. A returning customer has at least two completed bookings in their entire history as of the report's exclusive end; count each such customer once if at least one completion falls within the report interval. No payment processing is implied.

The reports router authorizes the administrator before a separate connection begins a read-only `REPEATABLE READ` transaction. All data needed by a report is loaded from that snapshot; calculation does not write to the database. Occupancy percentages use two decimal places with `ROUND_HALF_UP`; money uses two decimal places. Months sort chronologically, categories by name then ID, and customers by name then ID. The current repository loads historical rows into memory, and occupancy materializes room/date pairs; large datasets or long intervals can consume substantial time and memory.

## Design principles and assumptions

Services and entities have focused responsibilities (single responsibility); pricing, notifications and reports can vary through small interfaces (open/closed and dependency inversion). Implementations must honor their contracts (substitution), and interfaces expose only needed operations (interface segregation). Presentation, business rules and persistence are separated. Cancellation is allowed before 14:00 on the check-in date in Europe/Kyiv and only if check-in has not already occurred. Reporting definitions remain preliminary. No additional cancellation restrictions are assumed.
