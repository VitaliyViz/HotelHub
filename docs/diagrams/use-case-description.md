# HotelHub use case description

The [system overview](use-case.puml) presents the actors and their main interactions. The [booking detail diagram](booking-use-case.puml) shows the included and optional booking behavior and the loyalty award at check-out. Together they cover the functional requirements below.

## Actors

- **Guest:** browses and filters the catalog, registers and authenticates.
- **Customer:** authenticates, browses rooms, manages their own bookings and profile, and views booking history, loyalty points and notifications.
- **Administrator:** authenticates, manages hotel data and bookings, records booking operations and views reports.

Actors are shown separately: authentication or browsing alone does not imply that an administrator is a customer or that an authenticated user is a guest.

## Main use cases and relationships

- **Authentication and catalog:** guests register as Customers; administrators are provisioned separately. All three roles can authenticate. Guests and customers browse rooms, including categories, photographs and descriptions, and filter by price, capacity, amenities and availability.
- **Create booking:** includes date validation, room availability checking and price calculation. Selecting meals, transfer or SPA optionally extends booking creation; selected services contribute to the price.
- **Cancel booking:** a customer cancels their own qualifying booking before check-in.
- **Extend booking:** includes date validation, an availability check and price recalculation for the revised stay and selected services.
- **Customer account:** customers manage their profile and view booking history, loyalty points and in-app notifications. The system provides notifications about relevant booking events and points.
- **Administration:** administrators manage rooms, categories, bookings and services, confirm bookings and record check-in and check-out. Room deactivation requires no Pending, Confirmed or CheckedIn bookings; check-in requires that no other booking for the room is CheckedIn. Recording check-out completes the booking and includes awarding loyalty points once; the award is 5% of the completed booking cost, rounded down.
- **Reports:** administrators view separate occupancy, monthly revenue, room category popularity and returning customer reports. Revenue uses completed bookings.

## Preconditions and postconditions

### Create booking

- **Preconditions:** The customer is authenticated; an active room and check-in and check-out dates are supplied; check-in is not before the current Europe/Kyiv date; check-out is later than check-in; the room is available for the selected period. Selected services are active.
- **Success:** A booking is created for the customer with the dates, any selected services and the calculated cost. Its initial status is Pending.
- **Failure:** If validation or availability checking fails, no booking is created.

### Cancel booking

- **Preconditions:** The customer is authenticated, owns the booking, its status is Pending or Confirmed, check-in has not occurred, and cancellation is requested before 14:00 on the check-in date in Europe/Kyiv.
- **Success:** The booking becomes Cancelled, a terminal status.
- **Failure:** If any precondition fails, the booking remains unchanged.

### Extend booking

- **Preconditions:** The customer is authenticated and owns the booking; the room is active; the requested check-out is later than both the current check-out and the current Europe/Kyiv date; an availability check confirms that the room is free for the extended period. Completed and Cancelled bookings cannot be extended because they are terminal.
- **Success:** The check-out date and calculated booking cost are updated; previous prices are preserved and added nights use the saved pricing strategy and parameters.
- **Failure:** If the extension is invalid or the room is unavailable, the booking remains unchanged.

## Functional requirement traceability

| Requirement | Use cases |
| --- | --- |
| FR-01 | Register; Authenticate |
| FR-02 | Browse room catalog |
| FR-03 | Filter rooms |
| FR-04 | Create booking; Validate dates; Check room availability |
| FR-05 | Select additional services |
| FR-06 | Calculate price; Create booking; Extend booking |
| FR-07 | Manage profile; View booking history |
| FR-08 | Cancel booking; Extend booking; Validate dates; Check room availability |
| FR-09 | Award loyalty points; View loyalty points |
| FR-10 | View notifications; system-generated booking and loyalty notifications |
| FR-11 | Manage rooms; Manage room categories; Manage bookings; Manage services |
| FR-12 | Confirm booking; Record check-in; Record check-out |
| FR-13 | View occupancy report |
| FR-14 | View monthly revenue report |
| FR-15 | View room category popularity report |
| FR-16 | View returning customer report |
