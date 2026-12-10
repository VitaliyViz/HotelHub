from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.domain.events import BookingEventSubscriber
from app.infrastructure.models import AdditionalService, Booking, BookingNightlyRate, BookingServiceItem, Notification, Room, RoomCategory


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

    def available(self, room_id, check_in, check_out):
        query = select(Booking.id).where(Booking.room_id == room_id, Booking.status.in_(("Pending", "Confirmed", "CheckedIn")), Booking.check_in < check_out, Booking.check_out > check_in).limit(1)
        return self.session.scalar(query) is None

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
        if event.type == "booking_created":
            self.session.add(Notification(id=uuid4(), recipient_id=event.customer_id, event_id=event.id,
                                          message="Your booking has been created and is pending confirmation.", created_at=event.occurred_at, read_at=None))
            self.session.flush()
