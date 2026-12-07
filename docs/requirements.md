# HotelHub requirements

## Scope and roles

HotelHub manages rooms and bookings for one hotel.

- **Guest:** browses the room catalog and can register or authenticate.
- **Customer:** an authenticated user who manages their profile and bookings.
- **Administrator:** an authenticated user authorized to manage hotel operations and reports.

## Functional requirements

- **FR-01:** The system shall allow guests to register and users to authenticate.
- **FR-02:** The system shall display a room catalog with Economy, Standard and Suite categories, room photographs and descriptions.
- **FR-03:** The system shall allow filtering rooms by price, capacity, amenities and availability.
- **FR-04:** The system shall allow customers to book an available room for specified check-in and check-out dates.
- **FR-05:** The system shall allow customers to select meals, transfer and SPA as additional booking services.
- **FR-06:** The system shall automatically calculate the booking cost using the stay duration, pricing strategy and selected services.
- **FR-07:** The system shall allow customers to view and update their profile and view their booking history.
- **FR-08:** The system shall allow customers to cancel their own Pending or Confirmed bookings before check-in and extend bookings after an availability check.
- **FR-09:** The system shall award and display customer loyalty points for completed bookings.
- **FR-10:** The system shall provide in-app notifications to customers about relevant booking events and loyalty points.
- **FR-11:** The system shall allow administrators to manage rooms, room categories, bookings and services.
- **FR-12:** The system shall allow administrators to confirm bookings and record check-in and check-out.
- **FR-13:** The system shall provide administrators with room occupancy reports.
- **FR-14:** The system shall provide administrators with monthly revenue reports based on completed bookings.
- **FR-15:** The system shall provide administrators with room category popularity reports.
- **FR-16:** The system shall provide administrators with returning customer reports.

## Business rules

- **BR-01:** Bookings for the same room must not overlap. A check-out and another check-in on the same date are permitted.
- **BR-02:** Check-out must be later than check-in.
- **BR-03:** Booking cost is calculated from the stay duration, applicable pricing strategy and selected services.
- **BR-04:** After a booking reaches Completed, it awards loyalty points equal to 5% of its cost, rounded down to whole points, only once per booking.
- **BR-05:** A booking can be extended only after an availability check confirms that the room remains available for the extended period.
- **BR-06:** Customers may cancel their own Pending or Confirmed bookings before check-in.
- **BR-07:** Administrative operations are restricted to administrators.
- **BR-08:** Revenue is calculated from completed bookings.
- **BR-09:** Booking statuses are Pending, Confirmed, CheckedIn, Completed and Cancelled. Completed and Cancelled are terminal states.

## Non-functional requirements

- **NFR-01:** The system shall use a layered monolith architecture and expose a REST API.
- **NFR-02:** The backend shall use Python and FastAPI, with PostgreSQL, SQLAlchemy and Alembic for persistence and migrations.
- **NFR-03:** The frontend shall use React, TypeScript, Vite and Tailwind CSS.
- **NFR-04:** Authentication shall use JWT, and the system shall enforce role-based authorization on protected operations.
- **NFR-05:** The system shall validate booking dates and enforce room availability when creating or extending a booking.
- **NFR-06:** The implementation shall be understandable and maintainable, following SOLID and OOP principles without unnecessary abstractions.
- **NFR-07:** Backend behavior shall be testable using Pytest.
- **NFR-08:** Code, documentation and the user interface shall use English.

## Planned GoF design patterns

1. **Strategy:** pricing algorithms.
2. **Decorator:** additional booking services.
3. **State:** booking lifecycle.
4. **Observer:** notifications and loyalty points.
5. **Builder:** booking construction.
6. **Facade:** booking workflow coordination.
7. **Template Method:** administrative reports.

## Limitations

- One hotel only.
- No real payment gateway.
- No external SMS or email integrations.
- No microservices.
