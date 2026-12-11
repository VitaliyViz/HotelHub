from uuid import uuid4

from sqlalchemy import select

from app.infrastructure.models import Booking, Room, RoomActivityPeriod


class RoomActivityConflict(Exception):
    pass


def set_room_activity(session, room_id, active, today):
    """Update activity under the room lock; the caller owns the transaction."""
    room = session.scalar(select(Room).where(Room.id == room_id).with_for_update().execution_options(populate_existing=True))
    if room is None:
        return None
    if room.is_active == active:
        return room
    if not active:
        booking = session.scalar(select(Booking.id).where(
            Booking.room_id == room_id,
            Booking.status.in_(("Pending", "Confirmed", "CheckedIn")),
        ).limit(1))
        if booking is not None:
            raise RoomActivityConflict("Room has active bookings")
        period = session.scalar(select(RoomActivityPeriod).where(
            RoomActivityPeriod.room_id == room_id, RoomActivityPeriod.end_date.is_(None)
        ))
        if period is None or period.start_date > today:
            raise RoomActivityConflict("Invalid room activity history")
        if period.start_date == today:
            session.delete(period)
        else:
            period.end_date = today
    else:
        period = session.scalar(select(RoomActivityPeriod).where(
            RoomActivityPeriod.room_id == room_id, RoomActivityPeriod.end_date == today
        ))
        if period is not None:
            period.end_date = None
        else:
            session.add(RoomActivityPeriod(id=uuid4(), room_id=room_id, start_date=today, end_date=None))
    room.is_active = active
    session.flush()
    return room
