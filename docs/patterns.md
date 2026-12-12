# Implemented GoF patterns

The backend implements these seven patterns. Interfaces are Python protocols or abstract classes as appropriate. Monetary calculations use `Decimal` and booking snapshots described in [architecture](architecture.md).

## 1. Strategy — pricing algorithms

**Problem and fit:** Different room rate rules must be selected without conditional logic throughout booking workflows. Strategy makes each algorithm interchangeable.

**Participants:** `PricingStrategy` defines `calculate_nights(context)`, returning dated nightly rates. `StandardPricingStrategy` uses the base rate. `SeasonalPricingStrategy` adds 20% only to June, July and August nights. `LongStayPricingStrategy` discounts every night by 10% for stays of at least seven nights. The facade selects exactly one at creation: long-stay first, otherwise seasonal if any night falls in those months, otherwise standard. Strategies do not stack. The context contains dates, base rate and immutable strategy parameters.

**Interactions:** `BookingFacade` chooses a strategy and passes its result to `RoomPricingComponent`; decorators add service charges. The chosen strategy, base rate, parameters and rates are snapshotted; extensions preserve old rates and calculate only new nights with the same saved strategy and parameters. The strategy is not reselected even when an extension crosses seven nights or enters summer.

**Benefits and trade-offs:** New algorithms do not change booking orchestration, but require testing; retaining the selected policy favors stable historical pricing over automatic repricing on extension.

## 2. Decorator — additional services

**Problem and fit:** Optional services can be combined without a subclass for every combination. Decorators add costs through a common interface.

**Participants:** `PricingComponent.total()` is implemented by `RoomPricingComponent`, which sums strategy-produced nightly rates. Abstract `ServiceDecorator` wraps another component and adds its own snapshotted service item charge. `MealsDecorator`, `TransferDecorator` and `SpaDecorator` are concrete decorators. Each selection is a positive integer quantity multiplied by the selected service's snapshotted unit price; meals are charged per meal, transfer per trip, and SPA per session. Quantities are explicit, not per guest or automatically per night. These are initial charging assumptions.

**Interactions:** The facade creates a decorator chain over the base component; the builder records the same items and final total on the booking. Extensions reprice added room nights and retain service quantities and snapshot prices.

**Benefits and trade-offs:** Services combine independently, but a chain adds indirection. A service is charged once per selected quantity, regardless of decorator order; money is rounded consistently as specified in architecture.

## 3. State — booking lifecycle

**Problem and fit:** Each status allows different actions. State moves transition behavior out of a growing set of status checks.

**Participants:** `Booking` is the context, storing a status and delegating operations to `BookingState`. `PendingState` permits confirmation or eligible cancellation; `ConfirmedState` permits check-in on or after the scheduled check-in date and before the check-out date, or eligible cancellation; `CheckedInState` permits check-out at or after the recorded check-in instant, including early check-out. Dates use Europe/Kyiv. `CompletedState` and `CancelledState` reject lifecycle changes. Pending, Confirmed and CheckedIn permit extension after date and availability validation; terminal states reject it. The customer may cancel only their own Pending or Confirmed booking before check-in. Invalid operations raise a domain error. The state returns the updated booking; state instances are reconstructed from the persisted status and do not persist framework objects. After a successful state operation, BookingLifecycleService constructs and publishes the corresponding event.

**Interactions:** The application checks actor authorization and availability, then invokes state behavior under a transaction; check-out produces a completion event for Observer. The builder creates a Pending booking.

**Benefits and trade-offs:** Transition rules are explicit and testable, at the cost of five small classes. State checks never replace server-side authorization or the database availability constraint. Check-in also requires that no other booking for the room is CheckedIn; extension requires an active room. The shared room-first locking protocol is described in architecture.

## 4. Observer — notifications and loyalty

**Problem and fit:** Completion and other booking events have independent reactions. Observer lets each subscriber react without coupling state transitions to notification and loyalty rules.

**Participants:** `BookingEventPublisher` supports `subscribe`, `unsubscribe` and synchronous in-process `publish` to `BookingEventSubscriber` implementations. `NotificationSubscriber` creates in-app notifications for relevant booking events and loyalty awards. `LoyaltySubscriber` handles completion by recording `floor(completed total × 0.05)` whole points in a `LoyaltyTransaction` and publishes a loyalty-awarded event in the same transaction for notification.

**Interactions:** The facade constructs and publishes creation and extension events. After a successful state operation, BookingLifecycleService constructs and publishes its transition event synchronously before commit in the operation's transaction. Subscribers use the same database session and transaction, never commit independently, and propagate errors. The booking change, loyalty award and notifications commit together or all roll back. A unique loyalty booking ID, row locking and state validation prevent duplicate awards. See the transaction protocol in architecture.

**Benefits and trade-offs:** Subscribers are independent and completion and its effects are atomic. Subscriber failure causes the whole operation to fail; there is no background retry or durable event queue.

## 5. Builder — booking construction

**Problem and fit:** Booking creation combines required room, customer and valid dates with zero or more optional services and a calculated snapshot. A direct constructor would require callers to assemble and validate all of these in the right order.

**Participants:** `BookingBuilder` takes customer, room and stay, adds optional service snapshots, accepts the calculated pricing snapshot and `build()` validates required fields, valid dates, service quantities and consistent total before returning a Pending `Booking`. The facade is the director; there is no separate director class.

**Interactions:** The facade checks availability, runs Strategy and Decorator, then populates the builder. The builder never commits or makes an availability guarantee; the database enforces that at persistence.

**Benefits and trade-offs:** Construction invariants are centralized and optional input is readable, at the cost of an extra object. It is justified by multiple optional services and price snapshots, not for simple entity creation.

## 6. Facade — booking workflow

**Problem and fit:** API clients should invoke one booking operation instead of coordinating multiple domain and persistence steps.

**Participants:** `BookingFacade` is the facade and application entry point. It coordinates a `BookingRepository`, selected strategy, pricing component chain and `BookingBuilder`; transaction management is supplied by the application/infrastructure boundary.

**Interactions:** On creation it validates inputs, checks availability, calculates snapshots, builds, persists and publishes a creation event within one transaction; a database conflict is returned as unavailable. Extension retrieves the booking with a row lock, checks ownership, state, dates and availability excluding the current booking, appends priced nights, recalculates the total, persists and publishes an extension event in the same transaction. A lifecycle service locks bookings for State transitions and invokes the same synchronous Observer publisher.

**Benefits and trade-offs:** The API stays simple and workflow sequencing is explicit; the facade must remain an orchestrator rather than absorb domain rules.

## 7. Template Method — reports

**Problem and fit:** Reports share a workflow while each calculates a different result. A template method defines the fixed sequence and delegates variation.

**Participants:** `AbstractReportGenerator.generate(period)` validates the period, loads data through `ReportRepository`, calls abstract `calculate(data, period)`, and formats the result. `OccupancyReportGenerator`, `MonthlyRevenueReportGenerator`, `CategoryPopularityReportGenerator` and `ReturningCustomersReportGenerator` implement the calculation hook. Revenue filters completed bookings and groups totals by completion month.

**Interactions:** The authorized reports router selects a generator. `generate` validates the period, calls the repository's `load_data(period, kind)`, invokes `calculate` and formats the response. The infrastructure repository opens a separate read-only `REPEATABLE READ` transaction after authorization, so multiple report queries see one PostgreSQL snapshot. Report data uses saved booking totals, actual lifecycle timestamps and room activity history, not current room or service prices. No report changes booking state.

**Benefits and trade-offs:** Shared validation and formatting stay consistent, but inheritance makes the workflow less flexible; only meaningful variation belongs in hooks.
