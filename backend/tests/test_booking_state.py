from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import MappingProxyType
from uuid import uuid4
from zoneinfo import ZoneInfo

import pytest

from app.domain.booking import Booking, InvalidBookingState


def make_booking():
    now = datetime(2035, 1, 1, tzinfo=timezone.utc)
    return Booking(uuid4(), uuid4(), uuid4(), uuid4(), date(2035, 1, 2), date(2035, 1, 4),
                   "standard", MappingProxyType({}), Decimal("100.00"), (), (), Decimal("100.00"), Decimal("100.00"), now)


def test_state_transitions_and_terminal_restrictions():
    booking = make_booking()
    now = datetime(2035, 1, 2, 12, tzinfo=timezone.utc)
    confirmed = booking.confirm(now)
    checked_in = confirmed.check_in_guest(now)
    completed = checked_in.check_out_guest(now)
    assert (confirmed.status, checked_in.status, completed.status) == ("Confirmed", "CheckedIn", "Completed")
    assert completed.total == booking.total and completed.completed_at == now
    with pytest.raises(InvalidBookingState):
        completed.validate_extension()
    with pytest.raises(InvalidBookingState):
        completed.cancel(now)
    with pytest.raises(InvalidBookingState):
        booking.check_out_guest(now)
    cancelled = booking.cancel(datetime(2035, 1, 1, tzinfo=timezone.utc))
    assert cancelled.status == "Cancelled"
    with pytest.raises(InvalidBookingState):
        cancelled.confirm(now)


def test_cancellation_and_check_in_boundaries():
    booking = make_booking()
    deadline = datetime(2035, 1, 2, 14, tzinfo=ZoneInfo("Europe/Kyiv"))
    assert booking.cancel(deadline - timedelta(microseconds=1)).status == "Cancelled"
    with pytest.raises(InvalidBookingState):
        booking.cancel(deadline)
    confirmed = booking.confirm(deadline)
    with pytest.raises(InvalidBookingState):
        confirmed.check_in_guest(datetime(2035, 1, 4, tzinfo=ZoneInfo("Europe/Kyiv")))
    checked_in = confirmed.check_in_guest(deadline)
    with pytest.raises(InvalidBookingState):
        checked_in.check_out_guest(deadline - timedelta(seconds=1))
    assert replace(checked_in, status="Confirmed").total == booking.total


@pytest.mark.parametrize("status,operation", [
    ("Pending", "check_in_guest"), ("Pending", "check_out_guest"),
    ("Confirmed", "confirm"), ("Confirmed", "check_out_guest"),
    ("CheckedIn", "confirm"), ("CheckedIn", "cancel"), ("CheckedIn", "check_in_guest"),
    ("Completed", "confirm"), ("Completed", "cancel"), ("Completed", "check_in_guest"), ("Completed", "check_out_guest"),
    ("Cancelled", "confirm"), ("Cancelled", "cancel"), ("Cancelled", "check_in_guest"), ("Cancelled", "check_out_guest"),
])
def test_invalid_state_operations(status, operation):
    booking = replace(make_booking(), status=status)
    with pytest.raises(InvalidBookingState):
        getattr(booking, operation)(datetime(2035, 1, 2, 12, tzinfo=timezone.utc))


def test_check_in_first_day_and_before_stay():
    booking = make_booking().confirm(datetime(2035, 1, 1, tzinfo=timezone.utc))
    with pytest.raises(InvalidBookingState):
        booking.check_in_guest(datetime(2035, 1, 1, 23, 59, tzinfo=ZoneInfo("Europe/Kyiv")))
    assert booking.check_in_guest(datetime(2035, 1, 2, 0, 0, tzinfo=ZoneInfo("Europe/Kyiv"))).status == "CheckedIn"
