# HotelHub

HotelHub is a university coursework project for managing a single hotel and its room bookings. It is being developed for the Software Documentation and Design Patterns course at Lviv Polytechnic National University (variant 3).

The planned system supports guests browsing rooms, customers managing bookings, and administrators managing hotel operations and reports. See [requirements](docs/requirements.md) for the scope, business rules and planned design patterns.

## Planned technology

- Backend: Python, FastAPI, SQLAlchemy, Alembic and PostgreSQL.
- Frontend: React, TypeScript, Vite and Tailwind CSS.
- Authentication: JWT; communication: REST API; architecture: layered monolith.
- Testing: Pytest; diagrams: PlantUML; version control: Git and GitHub.

## Current stage

Requirements, use cases, architecture, database design, API contract and the seven GoF patterns are documented. The UI/UX design milestone is complete, with all 31 design frames created and their presence verified. Stage 1 initializes the backend and frontend with a health check and a minimal startup page. Database models, migrations and business features are planned for later stages.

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

## Local setup (Windows PowerShell)

Install Python 3.12, Node.js 22.12 or later and npm. PostgreSQL is needed for later database work; it is not required for the Stage 1 health check. Run the following commands from the repository root in PowerShell:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000`, with the health endpoint at `http://localhost:8000/api/v1/health` and Swagger UI at `http://localhost:8000/docs`. The health endpoint indicates API availability; it does not check a database connection. Backend settings are read from `backend/.env` or environment variables. The example leaves `DATABASE_URL` unset; when database work begins, set it locally to a `postgresql+psycopg://` URL using your own credentials. Do not commit `.env` files or credentials.

Open a second PowerShell terminal in the repository root:

```powershell
cd frontend
npm.cmd ci
Copy-Item .env.example .env
npm.cmd run dev
```

Open `http://localhost:5173`. The startup page calls the configured `VITE_API_BASE_URL` health endpoint and shows whether the backend responded. The default CORS origin is `http://localhost:5173`; if using a different frontend origin, set `FRONTEND_ORIGIN` in `backend/.env` and restart the API. `.env` files are local and ignored by Git. Google Fonts are used for the design fonts, with system fallbacks when unavailable.

To verify the project:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm.cmd run build
```
