# HotelHub

HotelHub is a university coursework project for managing a single hotel and its room bookings. It is being developed for the Software Documentation and Design Patterns course at Lviv Polytechnic National University (variant 3).

The system supports guests browsing rooms, customers managing bookings, and administrators managing hotel operations and reports. See [requirements](docs/requirements.md) for the scope, business rules and planned design patterns.

## Technology stack

- Backend: Python, FastAPI, SQLAlchemy, Alembic and PostgreSQL.
- Frontend: React, TypeScript, Vite and Tailwind CSS.
- Authentication: JWT; communication: REST API; architecture: layered monolith.
- Testing: Pytest; diagrams: PlantUML; version control: Git and GitHub.

## Current stage

The customer and administrator interfaces, REST API and all four reports are implemented. See [verification](docs/verification.md) for requirement coverage and current verification limits.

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

## Implementation plan

See the staged implementation and acceptance criteria. See the [reviewable stages and traceability](docs/implementation-plan.md) for acceptance criteria and tests.

## Local setup (Windows PowerShell)

Install Python 3.12, Node.js 22.12 or later, npm and PostgreSQL. PostgreSQL is not required for the health check. Run the following commands from the repository root in PowerShell:

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

The API runs at `http://localhost:8000`, with the health endpoint at `http://localhost:8000/api/v1/health` and Swagger UI at `http://localhost:8000/docs`. The health endpoint indicates API availability; it does not check a database connection. Backend settings are read from `backend/.env` or environment variables. Do not commit `.env` files or credentials.

Open a second PowerShell terminal in the repository root:

```powershell
cd frontend
npm.cmd ci
Copy-Item .env.example .env
npm.cmd run dev
```

Open `http://localhost:5173`. The customer frontend uses the configured `VITE_API_BASE_URL` for authentication and the public catalog. The default CORS origin is `http://localhost:5173`; if using a different frontend origin, set `FRONTEND_ORIGIN` in `backend/.env` and restart the API. `.env` files are local and ignored by Git. Google Fonts are used for the design fonts, with system fallbacks when unavailable.

The seed's `/images/rooms/economy.jpg`, `standard.jpg` and `suite.jpg` references are placeholders, so those paths map to the corresponding Figma Make prototype's Unsplash room images. These illustrative category images are not photographs of specific rooms. Other absolute or relative photo references resolve against the backend URL. The images and Google Fonts require network access. Customers can preview and submit booking requests, manage eligible bookings, view loyalty and notifications, and edit their profile. Sign in as a separately provisioned administrator to use the administrator interface at `/admin`.

## PostgreSQL, migrations and seed

Create dedicated `hotelhub_dev` and `hotelhub_test` databases using a PostgreSQL account with database creation privileges. For example, from PowerShell, replace `YOUR_USER` with your local PostgreSQL user and let PostgreSQL prompt for its password:

```powershell
createdb -h localhost -U YOUR_USER hotelhub_dev
createdb -h localhost -U YOUR_USER hotelhub_test
```

If `createdb` is not on `PATH`, invoke it from PostgreSQL's `bin` directory. Set `DATABASE_URL`, `TEST_DATABASE_URL` and `DEMO_ADMIN_PASSWORD` in the ignored `backend/.env`, following `backend/.env.example`. Use `postgresql+psycopg://` URLs pointing to the respective databases; URL-encode special characters in credentials. The migration account must be allowed to install PostgreSQL's `btree_gist` extension. Choose a local demo administrator password; never put a real password in this repository. The seed stores an scrypt password hash and does not overwrite an existing administrator or other catalog records.

From `backend`, apply the migration and seed the **development** database:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
.\.venv\Scripts\python.exe -m app.infrastructure.seed
.\.venv\Scripts\python.exe -m alembic check
```

Seed data includes three room categories, nine rooms, amenities, services and `admin@hotelhub.local`. Photo references are demonstration paths; image assets are not included. Running the seed again does not duplicate or overwrite seeded records. The initial migration leaves `btree_gist` installed on downgrade because the extension may be shared.

Migration and seed commands are restricted to databases named `hotelhub_dev` and `hotelhub_test`. The PostgreSQL integration tests use only **`hotelhub_test`**. They run Alembic upgrade, downgrade and re-upgrade and may add test records there. Never point the test URL at a database containing unrelated data. If `TEST_DATABASE_URL` is absent, database integration tests are skipped. For the full seed test, also set `DEMO_ADMIN_PASSWORD` locally. No test needs to modify the development database.

## Authentication setup and verification

Set `JWT_SECRET` in the ignored `backend/.env` to a cryptographically random value of at least 32 bytes. `JWT_EXPIRE_MINUTES` defaults to 60 and must be positive. To append a new random secret without displaying it, run this from `backend` only if `JWT_SECRET` is not already set:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; from pathlib import Path; p=Path('.env'); p.open('a', encoding='utf-8').write('\nJWT_SECRET=' + secrets.token_urlsafe(48) + '\n')"
```

Restart the backend after changing settings. In Swagger at `http://localhost:8000/docs`, use `POST /api/v1/auth/register` to create a Customer or `POST /api/v1/auth/login` with an existing account. Use the **Authorize** button with the returned Bearer token, then call `GET /api/v1/auth/me`. Public registration cannot create an Administrator; the seeded administrator can sign in with the locally configured demo password. Do not paste real credentials or tokens into committed files. Existing scrypt hashes are supported without reseeding.

Authentication integration tests run only against `hotelhub_test`; the full test suite also runs the documented downgrade/upgrade cycle there. Set `TEST_DATABASE_URL`, `JWT_SECRET` and `DEMO_ADMIN_PASSWORD` in the local `.env` before running it. A missing test URL skips the PostgreSQL tests.

## Public room catalog

The public catalog exposes active rooms and services without authentication. Room filters combine minimum/maximum category base price, minimum capacity, repeated amenity IDs and paired check-in/check-out dates. Availability uses half-open date ranges and does not reserve a room. List responses include `items`, `page`, `page_size` and `total`; monetary amounts are decimal strings. See the [API contract](docs/api.md) for the full response and validation rules.

With the backend running, examples in PowerShell are:

```powershell
Invoke-RestMethod 'http://localhost:8000/api/v1/rooms?page=1&page_size=10'
Invoke-RestMethod 'http://localhost:8000/api/v1/rooms?min_price=2000&capacity=2&check_in=2035-01-10&check_out=2035-01-12'
Invoke-RestMethod 'http://localhost:8000/api/v1/room-categories'
Invoke-RestMethod 'http://localhost:8000/api/v1/amenities'
Invoke-RestMethod 'http://localhost:8000/api/v1/services'
```

Use a room ID from the list with `/api/v1/rooms/{id}`. To require several amenities, supply `amenity_id` once for each UUID; every supplied amenity must match.

## Booking preview and creation

Authenticated Customers can call `POST /api/v1/bookings/preview` and `POST /api/v1/bookings`. A preview does not reserve a room or guarantee a price. Creation recalculates pricing from current catalog data, records a Pending booking and its immutable price snapshots, and creates an in-app notification in the same transaction. The database prevents overlapping active bookings. The server rejects client-supplied totals, status and customer IDs.

Exactly one pricing strategy is selected: stays of at least seven nights receive 10% off each night; otherwise, stays containing June–August nights use a 20% surcharge on those nights; otherwise the base rate applies. Rates and service charges use Decimal and ROUND_HALF_UP to two decimal places. Meals, transfer and SPA use explicit quantities. The implementation uses Strategy for nightly rates, Decorator for optional services, Builder for validated booking construction, Facade for the workflow and a synchronous Observer foundation for creation notifications.

For example, after signing in as a Customer, obtain a room UUID from `/api/v1/rooms` and use a local token without committing it:

```powershell
$headers = @{ Authorization = 'Bearer YOUR_LOCAL_TOKEN' }
$body = @{ room_id = 'YOUR_ROOM_UUID'; check_in = '2035-01-10'; check_out = '2035-01-12'; services = @() } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Method Post -Uri 'http://localhost:8000/api/v1/bookings/preview' -Headers $headers -ContentType 'application/json' -Body $body
Invoke-RestMethod -Method Post -Uri 'http://localhost:8000/api/v1/bookings' -Headers $headers -ContentType 'application/json' -Body $body
```

Use future dates and an available room. A service selection can be added as `{service_id, quantity}`; service IDs come from `/api/v1/services`. For automated verification, the booking tests run only against `hotelhub_test`.

## Booking lifecycle and customer account

Customers can view and update their profile, view their booking history, cancel eligible bookings, extend available stays, inspect loyalty points and mark notifications as read. Administrators can confirm bookings and record check-in and check-out. The endpoints and their authorization rules are described in the [API contract](docs/api.md). Use Swagger's Bearer authorization to exercise them locally; the customer and administrator must use their own roles.

`Booking` delegates transitions to `PendingState`, `ConfirmedState`, `CheckedInState`, `CompletedState` and `CancelledState`. The synchronous `BookingEventPublisher`, `NotificationSubscriber` and `LoyaltySubscriber` persist lifecycle notifications and completion points within the booking transaction. Extensions retain prior price snapshots and the saved strategy. Run the full Pytest command below against the dedicated test database to verify these operations.

## Administration and reports

Administrators can manage rooms, categories and additional services, inspect bookings, and request occupancy, monthly revenue, category popularity and returning customer reports. Administrative endpoints require an Administrator bearer token; dates use the exclusive interval `[start, end)` in Europe/Kyiv. See the [API contract](docs/api.md) for fields, filters and responses. Activity changes are recorded as historical room periods; catalog edits do not rewrite booking snapshots.

Reports use the Template Method generators and a separate read-only PostgreSQL `REPEATABLE READ` snapshot. Percentages use two decimal places and `ROUND_HALF_UP`; revenue uses two decimal places. Monthly results sort by month, category results by name and ID, and customer results by name and ID. The current implementation loads historical report rows and materializes room-night pairs in memory, so large histories or date ranges may require substantial memory and time. See [architecture](docs/architecture.md) for the formulas. The dashboard loads all booking pages for recent bookings and scheduled arrivals and departures, which is unsuitable for large inventories.

To verify the project:

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -q
cd ..\frontend
npm.cmd run build
```

## Known limitations

- There is no payment processing or payment gateway.
- Notifications are in-app only; event publication is synchronous and a subscriber failure rolls back the transaction. There is no event queue or automatic retry.
- Prototype room images and Google Fonts require external access; missing images fall back to an icon. Seed images are illustrative, not actual room photographs.
- Dashboard booking aggregation and historical report calculations load data into memory and do not scale well to large datasets or long reporting intervals.
- Browser verification is a separate manual step; see [verification](docs/verification.md).
