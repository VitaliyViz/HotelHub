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

This is a proposed structure, not an initialized application.

## API and access

Proposed REST modules are `auth`, `rooms` (catalog, categories and amenities), `bookings` (creation, history, cancellation and extension), `profile`, `notifications`, and `admin` (rooms, categories, services, booking operations and reports). Public catalog reads and registration/login are available to guests. JWT identifies an authenticated user; the server validates it and derives the current role from trusted data. Customer booking and profile operations check ownership. Every administrative operation checks the administrator role on the server; the UI is not an authorization boundary. Passwords are stored as secure password hashes, never as plaintext. No external email, SMS or payment gateway is involved.

## Domain model

All identifiers are stable IDs. Money is in UAH, uses `Decimal` in Python and fixed-scale `NUMERIC` in PostgreSQL. Round each calculated nightly rate and each service line to two decimal places using `ROUND_HALF_UP`; sum these rounded amounts for the room subtotal and booking total. Never use binary floating point for money. The minimum stay is one night; standard check-in is 14:00 and check-out is 12:00 in `Europe/Kyiv`.

| Type | Important attributes and responsibilities | Relationships |
| --- | --- | --- |
| User | id, name, email, password hash, role; represents a registered customer or administrator. | A customer owns bookings, loyalty transactions and notifications. A guest is an unauthenticated actor, not a stored user. |
| RoomCategory | id, name (Economy, Standard or Suite), description, base nightly rate; groups rooms and supplies their current base rate. | One category has many rooms. |
| Room | id, number, category, capacity, description, photo references, amenities; represents a bookable room. | One category; many amenities and bookings. |
| Amenity | id, name; a catalog attribute used in filtering. | Many-to-many with rooms. |
| Booking | id, customer, room, check-in, exclusive check-out, status, price snapshots and total; validates dates and delegates transitions to its state. | One customer and room; owns service items; at most one loyalty award. |
| AdditionalService | id, type (meals, transfer, SPA), description, current unit price; available for selection and administration. | Referenced by booking service items. |
| BookingServiceItem | service reference, type and name snapshot, positive quantity, unit price snapshot, line total; preserves the selected charge. | Owned by exactly one booking; references one service. |
| LoyaltyTransaction | id, booking, customer, integer points and creation time; records the completion award. | Exactly one customer and booking; at most one award per booking. |
| Notification | id, recipient, event ID, message, created time, read time; records an in-app notification. | Belongs to one user. |
| BookingEvent | event ID, booking ID, event type and immutable event data; carries a lifecycle change to in-process subscribers. | Transient and published inside the lifecycle transaction. |

At creation, choose exactly one pricing strategy in priority order: long-stay for at least seven nights (10% off every night), otherwise seasonal if any night falls in June, July or August (20% surcharge only on those nights), otherwise standard (base nightly rate). Store the chosen strategy, base rate and parameters, immutable per-night rate snapshots, room subtotal, service item snapshots and total. A later catalog price change cannot alter existing charges or reports. On extension, retain the original strategy even if the longer stay would qualify for a different one; use the saved base rate and parameters for added nights, preserving existing night rates and service item prices. A seasonal booking applies its surcharge to new summer nights only. Service quantities are explicit and do not automatically increase on extension; the customer can select quantities during creation. A completed booking's total is immutable. Historical records must retain their room, category and service references; administrative removal must not erase referenced history (for example, by rejecting deletion).

## Availability and transactions

The stay interval is `[check_in, check_out)`, with check-out strictly later. Pending, Confirmed and CheckedIn bookings reserve their room; Completed and Cancelled do not. PostgreSQL enforces non-overlap for active bookings using an exclusion constraint on room ID and `daterange(check_in, check_out, '[)')`, restricted to active statuses (with `btree_gist` for room ID). A check constraint validates the dates. The availability query improves feedback but is not the concurrency safeguard; the exclusion constraint also protects simultaneous inserts, extensions and status changes. For extension the query excludes the current booking ID, while the constraint remains authoritative. Translate a constraint conflict into an availability error. Availability filters use the same interval and status rules.

One application transaction covers an authorized create, extension or lifecycle change, booking and price snapshots, and any subscriber writes. The lifecycle service locks the booking row, validates the transition and synchronously publishes its in-process event before commit. Subscribers use the same database session and transaction, never commit independently and propagate failures; the application rolls back the entire operation on failure. Check-out sets Completed and its loyalty subscriber inserts exactly one award; a unique constraint on `LoyaltyTransaction.booking_id`, row locking and state validation prevent duplicate awards, including concurrent check-outs. Notifications and the award commit atomically with completion; a failed operation persists none of them. There is no outbox, background worker or automatic retry infrastructure.

Reports read consistent persisted data; monthly revenue uses completed booking totals grouped by completion month. Room occupancy is occupied room-nights divided by available room-nights for the selected interval; popularity counts completed bookings by category; returning customers have at least two completed bookings. These are preliminary reporting definitions, not extra functionality.

## Design principles and assumptions

Services and entities have focused responsibilities (single responsibility); pricing, notifications and reports can vary through small interfaces (open/closed and dependency inversion). Implementations must honor their contracts (substitution), and interfaces expose only needed operations (interface segregation). Presentation, business rules and persistence are separated. Cancellation is allowed before 14:00 on the check-in date in Europe/Kyiv and only if check-in has not already occurred. Reporting definitions remain preliminary. No additional cancellation restrictions are assumed.
