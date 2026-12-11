from sqlalchemy import select, text

from app.infrastructure.models import Booking, RoomActivityPeriod, RoomCategory, User


class ReportRepository:
    def __init__(self, engine):
        self.engine = engine

    def load_data(self, period, kind):
        # Authentication has already queried its session. A separate connection
        # starts the report transaction before any report query is executed.
        with self.engine.connect().execution_options(isolation_level="REPEATABLE READ") as connection:
            with connection.begin():
                connection.execute(text("SET TRANSACTION READ ONLY"))
                if kind == "occupancy":
                    bookings = connection.execute(select(Booking.room_id, Booking.status, Booking.checked_in_at, Booking.completed_at).where(Booking.status.in_(("Completed", "CheckedIn")))).all()
                    activity = connection.execute(select(RoomActivityPeriod.room_id, RoomActivityPeriod.start_date, RoomActivityPeriod.end_date)).all()
                    return {"bookings": bookings, "activity": activity}
                bookings = connection.execute(select(Booking.customer_id, User.name.label("customer_name"), Booking.category_id, RoomCategory.name.label("category_name"), Booking.completed_at, Booking.total).join(User, Booking.customer_id == User.id).join(RoomCategory, Booking.category_id == RoomCategory.id).where(Booking.status == "Completed")).all()
                return {"bookings": bookings}
