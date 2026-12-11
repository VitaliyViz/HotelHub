from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import delete, event, select

from app.domain.reports import (AbstractReportGenerator, CategoryPopularityReportGenerator,
    MonthlyRevenueReportGenerator, OccupancyReportGenerator, ReportPeriod, ReturningCustomersReportGenerator)
from app.infrastructure.models import Booking, RoomActivityPeriod
from app.infrastructure.report_repository import ReportRepository
from test_booking_api import authorization, booking_env


def row(**kwargs):
    return SimpleNamespace(**kwargs)


@pytest.mark.parametrize("generator", [OccupancyReportGenerator, MonthlyRevenueReportGenerator, CategoryPopularityReportGenerator, ReturningCustomersReportGenerator])
def test_shared_template(generator, monkeypatch):
    calls = []
    class Repo:
        def load_data(self, period, kind):
            calls.append(("load", kind))
            return {"bookings": [], "activity": []}
    original = generator.calculate
    def calculate(self, data, period):
        calls.append(("calculate", self.kind))
        return original(self, data, period)
    monkeypatch.setattr(generator, "calculate", calculate)
    instance = generator(Repo())
    assert generator.generate is AbstractReportGenerator.generate
    with pytest.raises(ValueError):
        instance.generate(ReportPeriod(date(2000, 1, 1), date(2000, 1, 1)))
    assert calls == []
    result = instance.generate(ReportPeriod(date(2000, 1, 1), date(2000, 2, 1)))
    assert result["start"] == "2000-01-01" and [call[0] for call in calls] == ["load", "calculate"]


def test_report_calculations():
    period = ReportPeriod(date(2000, 1, 1), date(2000, 2, 1))
    room, category, customer = uuid4(), uuid4(), uuid4()
    def instant(day, hour=0):
        return datetime(2000, 1, day, hour, tzinfo=timezone.utc)
    bookings = [row(room_id=room, status="Completed", checked_in_at=instant(2), completed_at=instant(4)),
                row(room_id=room, status="Completed", checked_in_at=instant(2), completed_at=instant(3)),
                row(room_id=room, status="Completed", checked_in_at=instant(5), completed_at=instant(5))]
    data = {"bookings": bookings, "activity": [row(room_id=room, start_date=date(2000, 1, 3), end_date=date(2000, 1, 5))]}
    result = OccupancyReportGenerator(None).calculate(data, period)
    assert result == {"occupied_room_nights": 2, "available_room_nights": 3, "occupancy_percent": "66.67"}
    assert OccupancyReportGenerator(None).calculate({"bookings": [], "activity": []}, period)["occupancy_percent"] is None
    completed = [row(customer_id=customer, customer_name="Name", category_id=category, category_name="Old", completed_at=instant(2), total=Decimal("123.45")),
                 row(customer_id=customer, customer_name="Name", category_id=category, category_name="Old", completed_at=instant(3), total=Decimal("7.00")),
                 row(customer_id=customer, customer_name="Name", category_id=category, category_name="Old", completed_at=datetime(2000, 2, 1, tzinfo=timezone.utc), total=Decimal("9.00"))]
    data = {"bookings": completed}
    assert MonthlyRevenueReportGenerator(None).calculate(data, period)["months"] == [{"month": "2000-01", "revenue": "130.45"}]
    assert CategoryPopularityReportGenerator(None).calculate(data, period)["items"][0]["completed_bookings"] == 2
    assert ReturningCustomersReportGenerator(None).calculate(data, period)["customers"][0]["completed_bookings"] == 2


@pytest.mark.parametrize("path", ["occupancy", "monthly-revenue", "category-popularity", "returning-customers"])
def test_report_http_access_and_periods(booking_env, path):
    client, _, ids, _ = booking_env
    url = "/api/v1/admin/reports/" + path
    admin = authorization(ids["admin"])
    params = {"start": "1900-01-01", "end": "1900-02-01"}
    assert client.get(url, params=params).status_code == 401
    assert client.get(url, params=params, headers=authorization(ids["user"])).status_code == 403
    assert client.get(url, headers=admin).status_code == 422
    assert client.get(url, params={"start": "1900-01-01", "end": "1900-01-01"}, headers=admin).status_code == 422
    assert client.get(url, params={**params, "other": "x"}, headers=admin).status_code == 400
    result = client.get(url, params=params, headers=admin)
    assert result.status_code == 200
    assert result.json()["start"] == params["start"]


def test_report_snapshot_is_consistent(booking_env):
    _, factory, ids, _ = booking_env
    engine = factory.kw["bind"]
    period = ReportPeriod(date(1900, 1, 1), date(1900, 1, 5))
    marker = uuid4()
    fired = []
    def after_query(conn, cursor, statement, parameters, context, executemany):
        if not fired and "FROM bookings" in statement:
            fired.append(True)
            with factory.begin() as session:
                session.add(RoomActivityPeriod(id=marker, room_id=ids["inactive_room"], start_date=period.start, end_date=period.end))
    event.listen(engine, "after_cursor_execute", after_query)
    try:
        data = ReportRepository(engine).load_data(period, "occupancy")
        assert fired and all(item.room_id != ids["inactive_room"] for item in data["activity"])
        assert any(item.room_id == ids["inactive_room"] for item in ReportRepository(engine).load_data(period, "occupancy")["activity"])
    finally:
        event.remove(engine, "after_cursor_execute", after_query)
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.id == marker))


def test_reports_historical_data_and_kyiv_boundary(booking_env):
    client, factory, ids, _ = booking_env
    marker = uuid4()
    # This UTC timestamp falls on January 4 in Kyiv.
    checkin = datetime(2001, 1, 2, 12, tzinfo=timezone.utc)
    completion = datetime(2001, 1, 3, 23, 30, tzinfo=timezone.utc)
    with factory.begin() as session:
        session.add(RoomActivityPeriod(id=marker, room_id=ids["inactive_room"], start_date=date(2001, 1, 3), end_date=date(2001, 1, 5)))
        for end in (completion, datetime(2000, 12, 30, 12, tzinfo=timezone.utc), datetime(2001, 2, 1, 12, tzinfo=timezone.utc)):
            start = checkin if end == completion else end - timedelta(days=1)
            session.add(Booking(id=uuid4(), customer_id=ids["user"], room_id=ids["inactive_room"], category_id=ids["category"],
                check_in=date(2001, 5, 1), check_out=date(2001, 5, 2), status="Completed", pricing_strategy="standard", pricing_parameters={},
                base_rate_snapshot=Decimal("100.00"), room_subtotal=Decimal("100.00"), total=Decimal("150.00"),
                created_at=start, updated_at=end, confirmed_at=start, checked_in_at=start, completed_at=end, cancelled_at=None))
    try:
        admin = authorization(ids["admin"])
        params = {"start": "2001-01-01", "end": "2001-02-01"}
        def report(name):
            response = client.get("/api/v1/admin/reports/" + name, params=params, headers=admin)
            assert response.status_code == 200
            return response.json()
        occupancy = report("occupancy")
        assert occupancy["occupied_room_nights"] == 3 and occupancy["available_room_nights"] == 4
        assert report("monthly-revenue")["months"] == [{"month": "2001-01", "revenue": "150.00"}]
        assert report("category-popularity")["items"][0]["category_id"] == str(ids["category"])
        customers = report("returning-customers")["customers"]
        assert customers[0]["customer_id"] == str(ids["user"]) and customers[0]["completed_bookings"] == 2
    finally:
        with factory.begin() as session:
            session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.id == marker))
