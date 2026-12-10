# Class diagram description

The [overall class diagram](class-diagram.puml) is a compact report view of the essential entities, services and all seven patterns. The [full technical class diagram](class-diagram-full.puml) adds fields, operations and dependencies. The following standalone diagrams expand individual patterns using the same HotelHub participants:

- [Strategy](patterns/strategy.puml)
- [Decorator](patterns/decorator.puml)
- [State](patterns/state.puml)
- [Observer](patterns/observer.puml)
- [Builder](patterns/builder.puml)
- [Facade](patterns/facade.puml)
- [Template Method](patterns/template-method.puml)

These are complementary views of one preliminary conceptual model; types such as `UUID`, `NightRates`, `ReportData` and snapshots are descriptive and do not imply additional classes. Fields shown are representative, not a complete database schema. The [component diagram](component-diagram.puml) shows layer dependencies, not deployment nodes.

Existing [SVG exports](exports/) may be stale; compare them with the PlantUML sources before use.

## Entity relationships

A room belongs to one category, has historical activity periods and can have many amenities; an amenity can describe many rooms. Room and service activity flags control new selections. A user may own many bookings; each booking has one customer and one room and stores lifecycle timestamps. Booking composes its service items, each of which references one catalog service while retaining its own price and name snapshot. A booking has at most one loyalty transaction, which also belongs to its customer. Notifications belong to their recipient. Photo references and per-night price snapshots are attributes rather than separate entities in this preliminary model.

The `BookingState` association represents the currently selected behavior, reconstructed from persisted status; concrete states implement state-specific operations. After a successful state operation, the lifecycle service constructs and publishes its immutable transition event synchronously inside the application transaction. The facade constructs and publishes creation and extension events. The loyalty subscriber writes the unique award; the notification subscriber handles booking and loyalty events. Subscribers share the transaction and never commit independently.

## Pattern interactions

The facade checks availability through the repository interface, selects the strategy by long-stay, seasonal, then standard priority, and passes calculated nightly rates to the room pricing component before adding optional service decorators. The builder validates and produces a Pending booking with snapshots. On extension, the facade retrieves and locks the booking, excludes it from the availability query and uses its saved strategy and parameters for added nights without changing earlier snapshots. The lifecycle service also retrieves and locks the booking before transitions. Events are delivered synchronously before commit; the booking change and subscriber effects succeed or roll back together. A unique booking reference prevents duplicate loyalty awards. Report generators share a template and obtain persisted report data through a repository interface. Authentication, catalog, account and administration services represent the other system operations. Infrastructure implements repository interfaces and does not become a domain dependency.

In the class diagram, hollow triangles show inheritance or interface realization; a filled diamond shows booking ownership of service items; hollow diamonds show a decorator's wrapped component and publisher subscriptions; dashed arrows show dependencies. Multiplicities are shown where relevant. Pattern colors identify participants; uncolored entities and interfaces support the patterns without being additional GoF patterns.

## Cross-cutting rules

Booking intervals exclude the check-out date; PostgreSQL prevents overlapping active bookings even under concurrent requests. Prices are in UAH using Decimal, ROUND_HALF_UP and two decimal places, with immutable historical snapshots. The terminal booking states cannot transition or extend. Completion and its one loyalty award commit atomically, or neither persists. See [architecture](../architecture.md) and [patterns](../patterns.md) for transaction details, quantities and report assumptions.
