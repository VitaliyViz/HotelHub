# HotelHub UI specification

The completed UI/UX design comprises the 31 frames listed below. [Figma Design](https://www.figma.com/design/lYgTbkH7bAl2RAmJgGETeu/HotelHub---UI-UX-Design) is the design reference and [Figma Make](https://www.figma.com/make/WfXonZJRYKgkUtyxnOVAjo/Hotel-Booking-Website--Copy-) is an interactive mock frontend prototype. Frame descriptions below define the intended role and implementation guidance; they do not claim that the prototype implements production authentication, persistence or booking logic.

The [design system](design-system.md) defines the common visual language. The [functional requirements](../requirements.md), [architecture](../architecture.md) and [API contract](../api.md) take precedence over the prototype or these descriptions if they differ. The future production frontend will use the documented REST API and server-side authorization.

## Public website — 5 frames

| # | Frame | Purpose and main interactions |
| --- | --- | --- |
| 1 | Home | Introduce the hotel and direct visitors to explore rooms or begin a booking journey. |
| 2 | Room Catalog | Browse Economy, Standard and Suite rooms; filter by price, capacity, amenities and availability; open a room. |
| 3 | Room Details | Show room photographs, description, category, amenities and price context; proceed to booking. |
| 4 | Booking | Select check-in and check-out dates and optional meals, transfer and SPA quantities; show an API price preview and submit the booking. |
| 5 | Booking Success | Confirm successful booking creation and offer a route to the customer's bookings. The booking starts Pending, not automatically confirmed. |

## Authentication — 2 frames

| # | Frame | Purpose and main interactions |
| --- | --- | --- |
| 6 | Sign In | Submit email and password; show validation or authentication errors and continue to the relevant role's area. |
| 7 | Sign Up | Register a Customer with name, email and password; show field and duplicate-email errors. Administrator accounts are provisioned separately. |

## Customer account — 5 frames

| # | Frame | Purpose and main interactions |
| --- | --- | --- |
| 8 | Overview | Provide an account landing view and links to bookings, profile, loyalty rewards and notifications. |
| 9 | My Bookings | Show the customer's bookings, statuses and history; open details and available cancellation or extension actions. |
| 10 | Profile | Display and update the customer's name and email with validation feedback. |
| 11 | Loyalty Rewards | Display the customer's points balance and loyalty transaction history. |
| 12 | Notifications | Show in-app notifications and allow the customer to mark their own notifications as read. |

## Administration — 9 frames

| # | Frame | Purpose and main interactions |
| --- | --- | --- |
| 13 | Dashboard | Provide an administrator landing view and navigation to hotel operations and reports. |
| 14 | Bookings | List and inspect bookings; provide confirmation, check-in and check-out actions where allowed. |
| 15 | Rooms | List and manage rooms, including their active status; open add, edit and delete forms. |
| 16 | Categories | List and manage room categories; open add and edit forms. |
| 17 | Services | List and manage additional services and active status; open add and edit forms. |
| 18 | Occupancy Report | Show occupancy for a selected period, including occupied and available room-nights. |
| 19 | Monthly Revenue Report | Show completed-booking revenue by local completion month for a selected interval. |
| 20 | Category Popularity Report | Show completed-booking counts by room category for a selected interval. |
| 21 | Returning Customers Report | Show the returning-customer count and supporting customer data for a selected interval. |

## Dialogs and forms — 10 frames

| # | Frame | Purpose and main interactions |
| --- | --- | --- |
| 22 | Extend Booking | Request a later check-out; show validation, availability or inactive-room errors and updated server-calculated pricing. |
| 23 | Cancel Booking | Confirm cancellation of an eligible booking and clearly present any server rejection. |
| 24 | Booking Details | Present booking dates, room, services, status and saved price details; expose actions appropriate to the role and status. |
| 25 | Add Room | Enter room number, category, capacity, description, photo references, amenities and active status. |
| 26 | Edit Room | Update room details and active status; show conflicts when deactivation is prohibited. |
| 27 | Delete Room | Confirm the deletion request and show a conflict if historical references prevent deletion. |
| 28 | Add Category | Enter category name, description and base nightly rate. |
| 29 | Edit Category | Update category details and base nightly rate; historical booking snapshots remain unchanged. |
| 30 | Add Service | Enter service type, description, unit price and active status. |
| 31 | Edit Service | Update service details and active status; historical booking service snapshots remain unchanged. |

## Navigation flows

- **Guest to booking:** Home → Room Catalog → Room Details → Booking. A guest signs in or signs up before customer-only preview and booking operations; after successful creation, Booking Success links to My Bookings.
- **Customer account:** Overview links to My Bookings, Profile, Loyalty Rewards and Notifications. My Bookings opens Booking Details and, when eligible, Extend Booking or Cancel Booking. Dialog success returns to refreshed booking data.
- **Administration:** Dashboard links to Bookings, Rooms, Categories, Services and the four reports. Management lists open their corresponding forms; Bookings opens details and permitted lifecycle actions.
- **Authentication:** Sign In and Sign Up link to each other and return the user to the relevant flow after successful authentication. Public registration creates only a Customer.

## Components and behavior

Apply the design system's navigation, buttons, labeled inputs, room and summary cards, tables, status labels, charts and dialogs across frames. Dates, money, quantities and errors follow the API contract. A preview is informational: it does not reserve a room or guarantee a price. The server calculates the final UAH total; the frontend must not submit a trusted total.

Cancellation is available only for the customer's own Pending or Confirmed booking before the documented check-in deadline. Extensions require an active room, valid dates and availability. Administrative check-in, check-out, room deactivation and deletion are subject to the documented guards; the server remains authoritative even when an action is hidden or disabled in the UI. Completed and Cancelled are terminal. Loyalty points are awarded once after completion, not when booking is created. There is no real payment gateway or external email/SMS integration.

Use server responses to refresh views after actions and present loading, empty, validation, conflict and failure states. Reports should show their selected period, units and an accessible tabular equivalent; their formulas are defined in the architecture, not inferred from the mock frontend.

## Functional requirement traceability

| Requirement | Frames | UI coverage |
| --- | --- | --- |
| FR-01 | Sign In; Sign Up | Authentication and customer registration. |
| FR-02 | Room Catalog; Room Details | Categories, photographs and descriptions. |
| FR-03 | Room Catalog | Price, capacity, amenity and availability filters. |
| FR-04 | Booking; Booking Success | Date selection, submission and Pending booking result. |
| FR-05 | Booking | Optional meals, transfer and SPA quantities. |
| FR-06 | Booking; Booking Details; Extend Booking | Server-calculated preview and saved or updated booking prices. |
| FR-07 | Overview; My Bookings; Profile; Booking Details | Profile and booking history. |
| FR-08 | My Bookings; Booking Details; Extend Booking; Cancel Booking | Eligible cancellation and availability-checked extension. |
| FR-09 | Loyalty Rewards | Points balance and transaction history. |
| FR-10 | Notifications | In-app notifications and read state. |
| FR-11 | Bookings; Rooms; Categories; Services; Add Room; Edit Room; Delete Room; Add Category; Edit Category; Add Service; Edit Service | Administration of bookings, rooms, categories and services. |
| FR-12 | Bookings; Booking Details | Administrator confirmation, check-in and check-out. |
| FR-13 | Occupancy Report | Occupied and available room-nights. |
| FR-14 | Monthly Revenue Report | Completed-booking revenue by month. |
| FR-15 | Category Popularity Report | Completed-booking counts by category. |
| FR-16 | Returning Customers Report | Returning-customer report. |
