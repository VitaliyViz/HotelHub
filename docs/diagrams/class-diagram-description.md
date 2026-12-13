# Class diagram description

The [overall class diagram](class-diagram.puml) is a compact report view of the essential entities, services and all seven patterns. The [full technical class diagram](class-diagram-full.puml) adds fields, operations and dependencies. The following standalone diagrams expand individual patterns using the same HotelHub participants:

- [Strategy](patterns/strategy.puml)
- [Decorator](patterns/decorator.puml)
- [State](patterns/state.puml)
- [Observer](patterns/observer.puml)
- [Builder](patterns/builder.puml)
- [Facade](patterns/facade.puml)
- [Template Method](patterns/template-method.puml)

The [overview SVG](exports/class-diagram.svg) and [full SVG](exports/class-diagram-full.svg) place pricing on the left, booking construction and state changes in the center, and event handling on the right. The reports package shows the independent reporting workflow. The [component diagram](component-diagram.puml) summarizes layer dependencies.

The colors identify the seven GoF patterns. The layer labels distinguish application services, domain objects and infrastructure. `ORM` marks SQLAlchemy models in `app.infrastructure.models`. Associations across the domain and ORM represent business references held as IDs. The diagrams show selected members and omit Python's `self` argument. A trailing `?` marks a nullable value.

## Entity relationships

A room belongs to one category and has historical activity periods. The many-to-many association with amenities uses `RoomAmenity`. Room and service activity flags control new selections. Each booking references one customer, one room and the category recorded at creation. Changing a room's category leaves earlier bookings unchanged. Each booking can have at most one loyalty transaction for its customer. Notifications belong to their recipient.

The central `app.domain.booking.Booking` is an immutable dataclass. It owns `NightlyRate` and `ServiceSnapshot` values. Service decorators use the same snapshots as the builder. Each snapshot retains the service type, description, quantity, unit price and line total. In the full diagram, the Snapshots package shows the separate ORM `Booking` class with its `BookingNightlyRate` and `BookingServiceItem` rows. `BookingRepository` saves and reconstructs the domain object.

## Pattern interactions

`BookingFacade` and `BookingLifecycleService` access the repository through `BookingUnitOfWork.bookings`. The facade checks availability and selects long-stay, seasonal or standard pricing in that order. It passes nightly rates to `RoomPricingComponent`, adds optional service decorators and directs the builder to create a Pending booking.

`Booking.state` selects behavior from the persisted status. For an extension, the facade locks the room and booking, calls `Booking.validate_extension()` and checks availability excluding the booking itself. It prices new nights with the saved strategy and parameters. The lifecycle service uses the same lock order for transitions. Both services publish events synchronously before commit. Subscribers share the transaction. The loyalty subscriber records the unique award and publishes `loyalty_awarded` for the notification subscriber.

The reports router selects a generator. `AbstractReportGenerator.generate(period)` validates the interval, calls `load_data(period, kind)`, invokes the public abstract `calculate(data, period)` hook and formats the result. The domain `ReportRepository` protocol is satisfied structurally by the infrastructure class of the same name. It reads a separate read-only `REPEATABLE READ` snapshot after authorization.

Solid lines with hollow triangles show class inheritance. The dashed triangle in the Template Method diagram shows protocol realization. Filled diamonds indicate composition, hollow diamonds indicate aggregation and dashed arrows indicate dependencies.

## Cross-cutting rules

Booking intervals exclude the check-out date; PostgreSQL prevents overlapping active bookings even under concurrent requests. Prices are in UAH using Decimal, ROUND_HALF_UP and two decimal places, with immutable historical snapshots. The terminal booking states cannot transition or extend. Completion and its one loyalty award commit atomically, or neither persists. See [architecture](../architecture.md) and [patterns](../patterns.md) for transaction details, quantities and report assumptions.
