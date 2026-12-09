# HotelHub

HotelHub is a university coursework project for managing a single hotel and its room bookings. It is being developed for the Software Documentation and Design Patterns course at Lviv Polytechnic National University (variant 3).

The planned system supports guests browsing rooms, customers managing bookings, and administrators managing hotel operations and reports. See [requirements](docs/requirements.md) for the scope, business rules and planned design patterns.

## Planned technology

- Backend: Python, FastAPI, SQLAlchemy, Alembic and PostgreSQL.
- Frontend: React, TypeScript, Vite and Tailwind CSS.
- Authentication: JWT; communication: REST API; architecture: layered monolith.
- Testing: Pytest; diagrams: PlantUML; version control: Git and GitHub.

## Current stage

Requirements, use cases, architecture, database design, API contract and the seven GoF patterns are documented. The UI/UX design milestone is complete, with all 31 design frames created and their presence verified. The backend, production frontend and database have not yet been initialized.

- [Requirements](docs/requirements.md)
- [Architecture and domain model](docs/architecture.md)
- [Design patterns](docs/patterns.md)
- [Database design](docs/database.md)
- [REST API contract](docs/api.md)
- [Implementation plan](docs/implementation-plan.md)
- [Design system](docs/design/design-system.md)
- [UI specification and frame traceability](docs/design/ui-specification.md)

The [Figma Design](https://www.figma.com/design/lYgTbkH7bAl2RAmJgGETeu/HotelHub---UI-UX-Design) is the design reference. The [Figma Make](https://www.figma.com/make/WfXonZJRYKgkUtyxnOVAjo/Hotel-Booking-Website--Copy-) is an interactive mock frontend prototype; it is not the production application. Existing requirements, architecture, business rules and the API contract remain authoritative.

## Diagrams

- [Use cases](docs/diagrams/use-case.puml) and [booking detail](docs/diagrams/booking-use-case.puml) ([description](docs/diagrams/use-case-description.md)).
- [Class overview](docs/diagrams/class-diagram.puml), [full class model](docs/diagrams/class-diagram-full.puml), [pattern diagrams](docs/diagrams/class-diagram-description.md) and [components](docs/diagrams/component-diagram.puml).
- [Database ER](docs/diagrams/er-diagram.puml), [booking sequence](docs/diagrams/booking-sequence.puml) and [booking state](docs/diagrams/booking-state.puml) ([description](docs/diagrams/database-and-behavior-description.md)).

All 15 PlantUML diagrams were rendered locally to [diagram exports](docs/diagrams/exports/) and checked for valid SVG/XML and typical rendering errors. Their visual layout was not independently inspected; regenerate exports when their source diagrams change.

To render diagrams with a local `plantuml` executable, run `python scripts/render_diagrams.py`; alternatively use `python scripts/render_diagrams.py --jar path/to/plantuml.jar` with Java. Output goes to `docs/diagrams/exports/`. The script detects duplicate basenames, rejects invalid SVG responses and preserves previous exports on failure. Sources with external includes are rejected. To explicitly permit sending each diagram source to the official PlantUML server when no local renderer exists, use `python scripts/render_diagrams.py --server`. This opt-in sends diagram source text to the server; do not run it if that disclosure is inappropriate.

## Planned implementation

Initialize the project, create persistence and seed data, implement authentication and the catalog, then booking creation and lifecycle. Follow with administration and reports, customer and administrator pages, integration tests and final documentation. See the [reviewable stages and traceability](docs/implementation-plan.md) for acceptance criteria and tests.
