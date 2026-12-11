from datetime import datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select

from app.application.room_activity import set_room_activity
from app.infrastructure.models import RoomActivityPeriod
from test_booking_api import booking_env


def test_activity_same_day_coalescing(booking_env):
    _, factory, ids, _ = booking_env
    today = datetime.now(ZoneInfo("Europe/Kyiv")).date()
    try:
        with factory.begin() as session:
            session.add(RoomActivityPeriod(id=uuid4(), room_id=ids["room"], start_date=today - timedelta(days=1), end_date=None))
        with factory.begin() as session:
            set_room_activity(session, ids["room"], False, today)
            set_room_activity(session, ids["room"], True, today)
            set_room_activity(session, ids["room"], True, today)
        with factory() as session:
            periods = session.scalars(select(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"])).all()
            assert len(periods) == 1
            assert periods[0].start_date == today - timedelta(days=1)
            assert periods[0].end_date is None
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == ids["room"]))
