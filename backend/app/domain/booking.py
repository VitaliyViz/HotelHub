from dataclasses import dataclass, replace
from abc import ABC, abstractmethod
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Mapping
from types import MappingProxyType
from uuid import UUID
from zoneinfo import ZoneInfo

from app.domain.pricing import NightlyRate, ServiceSnapshot, money

MAX_MONEY = Decimal("9999999999.99")


@dataclass(frozen=True)
class Booking:
    id: UUID
    customer_id: UUID
    room_id: UUID
    category_id: UUID
    check_in: date
    check_out: date
    pricing_strategy: str
    pricing_parameters: Mapping[str, str]
    base_rate: Decimal
    nightly_rates: tuple[NightlyRate, ...]
    services: tuple[ServiceSnapshot, ...]
    room_subtotal: Decimal
    total: Decimal
    created_at: datetime
    status: str = "Pending"
    updated_at: datetime | None = None
    confirmed_at: datetime | None = None
    checked_in_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None

    @property
    def state(self):
        return STATES[self.status]()

    def confirm(self, now):
        return self.state.confirm(self, now)

    def cancel(self, now):
        return self.state.cancel(self, now)

    def check_in_guest(self, now):
        return self.state.check_in(self, now)

    def check_out_guest(self, now):
        return self.state.check_out(self, now)

    def validate_extension(self):
        self.state.validate_extension()


class InvalidBookingState(ValueError):
    pass


class BookingState(ABC):
    @property
    @abstractmethod
    def name(self) -> str:
        pass

    def confirm(self, booking, now):
        raise InvalidBookingState("Cannot confirm booking in this state")

    def cancel(self, booking, now):
        raise InvalidBookingState("Cannot cancel booking in this state")

    def check_in(self, booking, now):
        raise InvalidBookingState("Cannot check in booking in this state")

    def check_out(self, booking, now):
        raise InvalidBookingState("Cannot check out booking in this state")

    def validate_extension(self):
        raise InvalidBookingState("Cannot extend booking in this state")


class PendingState(BookingState):
    name = "Pending"
    def confirm(self, booking, now):
        return replace(booking, status="Confirmed", confirmed_at=now, updated_at=now)

    def cancel(self, booking, now):
        return _cancel(booking, now)

    def validate_extension(self):
        return None


class ConfirmedState(BookingState):
    name = "Confirmed"
    def cancel(self, booking, now):
        return _cancel(booking, now)

    def check_in(self, booking, now):
        local_date = now.astimezone(ZoneInfo("Europe/Kyiv")).date()
        if not booking.check_in <= local_date < booking.check_out:
            raise InvalidBookingState("Check-in date is outside the stay")
        return replace(booking, status="CheckedIn", checked_in_at=now, updated_at=now)

    def validate_extension(self):
        return None


class CheckedInState(BookingState):
    name = "CheckedIn"
    def check_out(self, booking, now):
        if booking.checked_in_at is None or now < booking.checked_in_at:
            raise InvalidBookingState("Check-out cannot precede check-in")
        return replace(booking, status="Completed", completed_at=now, updated_at=now)

    def validate_extension(self):
        return None


class CompletedState(BookingState):
    name = "Completed"


class CancelledState(BookingState):
    name = "Cancelled"


def _cancel(booking, now):
    deadline = datetime.combine(booking.check_in, time(14), ZoneInfo("Europe/Kyiv"))
    if booking.checked_in_at is not None or now >= deadline:
        raise InvalidBookingState("Cancellation deadline has passed")
    return replace(booking, status="Cancelled", cancelled_at=now, updated_at=now)


STATES = {"Pending": PendingState, "Confirmed": ConfirmedState, "CheckedIn": CheckedInState,
          "Completed": CompletedState, "Cancelled": CancelledState}


class BookingBuilder:
    def __init__(self):
        self.customer = self.room = self.category = self.dates = self.pricing = self.created = None
        self.services = []

    def for_customer(self, customer_id):
        self.customer = customer_id
        return self

    def for_room(self, room_id, category_id):
        self.room, self.category = room_id, category_id
        return self

    def with_dates(self, check_in, check_out):
        self.dates = (check_in, check_out)
        return self

    def with_pricing(self, strategy, parameters, base_rate, rates, subtotal, total):
        self.pricing = (strategy, dict(parameters), base_rate, tuple(rates), subtotal, total)
        return self

    def add_service(self, item):
        self.services.append(item)
        return self

    def with_created_at(self, value):
        self.created = value
        return self

    def build(self, booking_id):
        if any(value is None for value in (booking_id, self.customer, self.room, self.category, self.dates, self.pricing, self.created)):
            raise ValueError("Missing required booking fields")
        check_in, check_out = self.dates
        if check_out <= check_in or self.created.utcoffset() is None:
            raise ValueError("Invalid dates or timestamp")
        strategy, parameters, base_rate, rates, subtotal, total = self.pricing
        expected_dates = [check_in + timedelta(days=i) for i in range((check_out - check_in).days)]
        if [item.date for item in rates] != expected_dates or any(not n.rate.is_finite() or n.rate < 0 or n.rate != money(n.rate) for n in rates):
            raise ValueError("Nightly rates must cover the stay")
        if strategy not in ("standard", "seasonal", "long_stay") or not base_rate.is_finite() or base_rate < 0 or base_rate != money(base_rate):
            raise ValueError("Invalid pricing snapshot")
        if len({item.service_id for item in self.services}) != len(self.services):
            raise ValueError("Duplicate services")
        for item in self.services:
            if type(item.quantity) is not int or item.quantity <= 0 or item.type not in ("meals", "transfer", "spa") or not item.unit_price.is_finite() or item.unit_price < 0 or item.unit_price != money(item.unit_price) or item.line_total != money(item.unit_price * item.quantity):
                raise ValueError("Invalid service snapshot")
        expected_subtotal = sum((night.rate for night in rates), Decimal("0.00"))
        expected_total = expected_subtotal + sum((item.line_total for item in self.services), Decimal("0.00"))
        if subtotal != expected_subtotal or total != expected_total or total > MAX_MONEY:
            raise ValueError("Inconsistent booking totals")
        return Booking(booking_id, self.customer, self.room, self.category, check_in, check_out, strategy, MappingProxyType(parameters), base_rate, rates, tuple(self.services), subtotal, total, self.created)
