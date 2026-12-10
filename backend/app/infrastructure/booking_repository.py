from uuid import uuid4
from decimal import Decimal, ROUND_FLOOR

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.domain.events import BookingEvent, BookingEventSubscriber
from app.domain.booking import Booking as DomainBooking
from app.domain.pricing import NightlyRate, ServiceSnapshot
from app.infrastructure.models import AdditionalService, Booking, BookingNightlyRate, BookingServiceItem, LoyaltyTransaction, Notification, Room, RoomCategory


class BookingRepository:
    def __init__(self, session):
        self.session = session

    def room(self, room_id, lock=False):
        query = select(Room).where(Room.id == room_id)
        if lock:
            query = query.with_for_update()
        room = self.session.scalar(query.execution_options(populate_existing=True))
        if room is None:
            return None
        category = self.session.get(RoomCategory, room.category_id, populate_existing=True)
        return room, category

    def services(self, ids, lock=False):
        if not ids:
            return []
        query = select(AdditionalService).where(AdditionalService.id.in_(ids)).order_by(AdditionalService.id)
        if lock:
            query = query.with_for_update()
        return self.session.scalars(query.execution_options(populate_existing=True)).all()

    def available(self, room_id, check_in, check_out, exclude_booking_id=None):
        query = select(Booking.id).where(Booking.room_id == room_id, Booking.status.in_(("Pending", "Confirmed", "CheckedIn")), Booking.check_in < check_out, Booking.check_out > check_in).limit(1)
        if exclude_booking_id is not None:
            query = query.where(Booking.id != exclude_booking_id)
        return self.session.scalar(query) is None

    def lock_booking(self, booking_id):
        room_id = self.session.scalar(select(Booking.room_id).where(Booking.id == booking_id))
        if room_id is None:
            return None, None
        room = self.session.scalar(select(Room).where(Room.id == room_id).with_for_update().execution_options(populate_existing=True))
        row = self.session.scalar(select(Booking).where(Booking.id == booking_id).with_for_update().execution_options(populate_existing=True))
        return room, row

    def domain(self, row):
        nights = self.session.scalars(select(BookingNightlyRate).where(BookingNightlyRate.booking_id == row.id).order_by(BookingNightlyRate.night_date)).all()
        items = self.session.scalars(select(BookingServiceItem).where(BookingServiceItem.booking_id == row.id).order_by(BookingServiceItem.service_id)).all()
        return DomainBooking(row.id, row.customer_id, row.room_id, row.category_id, row.check_in, row.check_out,
                             row.pricing_strategy, row.pricing_parameters, row.base_rate_snapshot,
                             tuple(NightlyRate(n.night_date, n.rate) for n in nights),
                             tuple(ServiceSnapshot(i.service_id, i.service_type_snapshot, i.service_description_snapshot, i.quantity, i.unit_price_snapshot, i.line_total) for i in items),
                             row.room_subtotal, row.total, row.created_at, row.status, row.updated_at,
                             row.confirmed_at, row.checked_in_at, row.completed_at, row.cancelled_at)

    def update_booking(self, row, booking):
        for field in ("status", "updated_at", "confirmed_at", "checked_in_at", "completed_at", "cancelled_at", "check_out", "room_subtotal", "total"):
            setattr(row, field, getattr(booking, field))
        self.session.flush()

    def append_nights(self, booking_id, nights):
        self.session.add_all([BookingNightlyRate(booking_id=booking_id, night_date=n.date, rate=n.rate) for n in nights])

    def other_checked_in(self, room_id, booking_id):
        return self.session.scalar(select(Booking.id).where(Booking.room_id == room_id, Booking.id != booking_id, Booking.status == "CheckedIn").limit(1)) is not None

    def save(self, booking):
        self.session.add(Booking(id=booking.id, customer_id=booking.customer_id, room_id=booking.room_id, category_id=booking.category_id,
                                 check_in=booking.check_in, check_out=booking.check_out, status=booking.status,
                                 pricing_strategy=booking.pricing_strategy, pricing_parameters=dict(booking.pricing_parameters),
                                 base_rate_snapshot=booking.base_rate, room_subtotal=booking.room_subtotal, total=booking.total,
                                 created_at=booking.created_at, updated_at=booking.created_at))
        self.session.flush()
        self.session.add_all([BookingNightlyRate(booking_id=booking.id, night_date=night.date, rate=night.rate) for night in booking.nightly_rates])
        self.session.add_all([BookingServiceItem(id=uuid4(), booking_id=booking.id, service_id=item.service_id,
                                                service_type_snapshot=item.type, service_description_snapshot=item.description,
                                                quantity=item.quantity, unit_price_snapshot=item.unit_price, line_total=item.line_total) for item in booking.services])
        self.session.flush()


class BookingUnitOfWork:
    def __init__(self, session):
        self.session = session
        self.bookings = BookingRepository(session)

    def commit(self):
        self.session.commit()

    def rollback(self):
        self.session.rollback()

    @staticmethod
    def is_overlap(error):
        return (isinstance(error, IntegrityError) and getattr(error.orig, "sqlstate", None) == "23P01"
                and getattr(error.orig.diag, "constraint_name", None) == "bookings_active_room_dates_excl")


class NotificationSubscriber(BookingEventSubscriber):
    def __init__(self, session):
        self.session = session

    def handle(self, event):
        messages = {"booking_created": "Your booking has been created and is pending confirmation.",
                    "booking_confirmed": "Your booking has been confirmed.", "booking_cancelled": "Your booking has been cancelled.",
                    "booking_checked_in": "Your check-in has been recorded.", "booking_completed": "Your booking has been completed.",
                    "booking_extended": "Your booking has been extended.", "loyalty_awarded": "Your loyalty points have been awarded."}
        if event.type in messages:
            self.session.add(Notification(id=uuid4(), recipient_id=event.customer_id, event_id=event.id,
                                          message=messages[event.type], created_at=event.occurred_at, read_at=None))
            self.session.flush()


class LoyaltySubscriber(BookingEventSubscriber):
    def __init__(self, session, publisher):
        self.session, self.publisher = session, publisher

    def handle(self, event):
        if event.type == "booking_completed":
            points = int((event.total * Decimal("0.05")).to_integral_value(rounding=ROUND_FLOOR))
            self.session.add(LoyaltyTransaction(id=uuid4(), booking_id=event.booking_id, customer_id=event.customer_id, points=points, created_at=event.occurred_at))
            self.session.flush()
            self.publisher.publish(BookingEvent(uuid4(), event.booking_id, event.customer_id, event.occurred_at, "loyalty_awarded", event.total))
