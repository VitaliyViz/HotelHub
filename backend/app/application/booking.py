from datetime import datetime, timezone
from dataclasses import replace
from decimal import Decimal
from uuid import uuid4
from zoneinfo import ZoneInfo

from app.domain.booking import BookingBuilder, InvalidBookingState, MAX_MONEY
from app.domain.events import BookingEvent
from app.domain.pricing import (MealsDecorator, PricingContext, RoomPricingComponent, ServiceSnapshot,
                                SpaDecorator, TransferDecorator, StandardPricingStrategy, SeasonalPricingStrategy,
                                LongStayPricingStrategy, money, select_pricing_strategy)


class BookingError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


class BookingFacade:
    def __init__(self, unit_of_work, publisher):
        self.uow = unit_of_work
        self.publisher = publisher

    def preview(self, customer_id, request):
        return self._build(customer_id, request, lock=False)

    def create(self, customer_id, request):
        try:
            booking = self._build(customer_id, request, lock=True)
            self.uow.bookings.save(booking)
            self.publisher.publish(BookingEvent(uuid4(), booking.id, booking.customer_id, booking.created_at))
            self.uow.commit()
            return booking
        except Exception as exc:
            self.uow.rollback()
            if self.uow.is_overlap(exc):
                raise BookingError(409, "room_unavailable", "Room is unavailable") from None
            raise

    def extend(self, customer_id, booking_id, check_out):
        try:
            room, row = self.uow.bookings.lock_booking(booking_id)
            if row is None:
                raise BookingError(404, "not_found", "Booking not found")
            if row.customer_id != customer_id:
                raise BookingError(403, "forbidden", "Booking belongs to another customer")
            booking = self.uow.bookings.domain(row)
            try:
                booking.validate_extension()
            except InvalidBookingState as exc:
                raise BookingError(409, "invalid_state", str(exc)) from None
            today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
            if check_out <= booking.check_out or check_out <= today:
                raise BookingError(422, "validation_error", "Invalid extension date")
            if not room.is_active or not self.uow.bookings.available(room.id, booking.check_out, check_out, booking.id):
                raise BookingError(409, "room_unavailable", "Room is unavailable")
            strategy = {"standard": StandardPricingStrategy, "seasonal": SeasonalPricingStrategy, "long_stay": LongStayPricingStrategy}[booking.pricing_strategy]()
            nights = strategy.calculate_nights(PricingContext(booking.check_out, check_out, booking.base_rate, booking.pricing_parameters))
            added = sum((n.rate for n in nights), Decimal("0.00"))
            if booking.total + added > MAX_MONEY:
                raise BookingError(422, "validation_error", "Booking total exceeds supported range")
            now = datetime.now(timezone.utc)
            updated = replace(booking, check_out=check_out, nightly_rates=booking.nightly_rates + nights,
                              room_subtotal=booking.room_subtotal + added, total=booking.total + added, updated_at=now)
            self.uow.bookings.append_nights(booking.id, nights)
            self.uow.bookings.update_booking(row, updated)
            self.publisher.publish(BookingEvent(uuid4(), updated.id, updated.customer_id, now, "booking_extended", updated.total))
            self.uow.commit()
            return updated
        except Exception as exc:
            self.uow.rollback()
            if self.uow.is_overlap(exc):
                raise BookingError(409, "room_unavailable", "Room is unavailable") from None
            raise

    def _build(self, customer_id, request, lock):
        today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
        if request.check_in < today or request.check_out <= request.check_in:
            raise BookingError(422, "validation_error", "Invalid booking dates")
        ids = [item.service_id for item in request.services]
        if len(ids) != len(set(ids)):
            raise BookingError(422, "validation_error", "Duplicate services are not allowed")
        room_data = self.uow.bookings.room(request.room_id, lock=lock)
        if room_data is None:
            raise BookingError(404, "not_found", "Room not found")
        room, category = room_data
        if not room.is_active:
            raise BookingError(409, "room_unavailable", "Room is unavailable")
        if not self.uow.bookings.available(room.id, request.check_in, request.check_out):
            raise BookingError(409, "room_unavailable", "Room is unavailable")
        services = self.uow.bookings.services(ids, lock=lock)
        if len(services) != len(ids):
            raise BookingError(404, "not_found", "Service not found")
        if any(not service.is_active for service in services):
            raise BookingError(422, "validation_error", "Service is inactive")
        strategy, parameters = select_pricing_strategy(request.check_in, request.check_out)
        context = PricingContext(request.check_in, request.check_out, category.base_nightly_rate, parameters)
        nights = strategy.calculate_nights(context)
        component = RoomPricingComponent(nights)
        subtotal = component.total()
        quantities = {item.service_id: item.quantity for item in request.services}
        decorators = {"meals": MealsDecorator, "transfer": TransferDecorator, "spa": SpaDecorator}
        snapshots = []
        for service in services:
            quantity = quantities[service.id]
            item = ServiceSnapshot(service.id, service.type, service.description, quantity, service.unit_price, money(service.unit_price * Decimal(quantity)))
            snapshots.append(item)
            component = decorators[service.type](component, item)
        total = component.total()
        builder = (BookingBuilder().for_customer(customer_id).for_room(room.id, category.id)
                   .with_dates(request.check_in, request.check_out)
                   .with_pricing(strategy.name, parameters, category.base_nightly_rate, nights, subtotal, total)
                   .with_created_at(datetime.now(timezone.utc)))
        for item in snapshots:
            builder.add_service(item)
        try:
            return builder.build(uuid4())
        except ValueError as exc:
            raise BookingError(422, "validation_error", str(exc)) from None


class BookingLifecycleService:
    def __init__(self, unit_of_work, publisher):
        self.uow, self.publisher = unit_of_work, publisher

    def transition(self, booking_id, action, customer_id=None):
        try:
            room, row = self.uow.bookings.lock_booking(booking_id)
            if row is None:
                raise BookingError(404, "not_found", "Booking not found")
            if customer_id is not None and row.customer_id != customer_id:
                raise BookingError(403, "forbidden", "Booking belongs to another customer")
            booking = self.uow.bookings.domain(row)
            if action == "check_in_guest" and self.uow.bookings.other_checked_in(room.id, row.id):
                raise BookingError(409, "room_unavailable", "Room is occupied")
            now = datetime.now(timezone.utc)
            try:
                updated = getattr(booking, action)(now)
            except InvalidBookingState as exc:
                raise BookingError(409, "invalid_state", str(exc)) from None
            self.uow.bookings.update_booking(row, updated)
            event_type = {"confirm": "booking_confirmed", "cancel": "booking_cancelled", "check_in_guest": "booking_checked_in", "check_out_guest": "booking_completed"}[action]
            self.publisher.publish(BookingEvent(uuid4(), updated.id, updated.customer_id, now, event_type, updated.total))
            self.uow.commit()
            return updated
        except Exception:
            self.uow.rollback()
            raise
