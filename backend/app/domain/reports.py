from abc import ABC, abstractmethod
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import Protocol
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")


@dataclass(frozen=True)
class ReportPeriod:
    start: date
    end: date


class ReportRepository(Protocol):
    def load_data(self, period: ReportPeriod, kind: str): ...


class AbstractReportGenerator(ABC):
    kind: str

    def __init__(self, repository: ReportRepository):
        self.repository = repository

    def generate(self, period: ReportPeriod):
        if period.end <= period.start:
            raise ValueError("End must be later than start")
        data = self.repository.load_data(period, self.kind)
        result = self.calculate(data, period)
        return {"start": period.start.isoformat(), "end": period.end.isoformat(), **result}

    @abstractmethod
    def calculate(self, data, period): ...


def local_date(value):
    return value.astimezone(KYIV).date()


def dates(start, end):
    while start < end:
        yield start
        start += timedelta(days=1)


class OccupancyReportGenerator(AbstractReportGenerator):
    kind = "occupancy"

    def calculate(self, data, period):
        today = datetime.now(KYIV).date()
        end = min(period.end, today)
        occupied = set()
        for row in data["bookings"]:
            finish = local_date(row.completed_at) if row.status == "Completed" else today
            for day in dates(max(period.start, local_date(row.checked_in_at)), min(end, finish)):
                occupied.add((row.room_id, day))
        available = set(occupied)
        for row in data["activity"]:
            for day in dates(max(period.start, row.start_date), min(end, row.end_date or end)):
                available.add((row.room_id, day))
        percent = None if not available else f'{(Decimal(100) * len(occupied) / len(available)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP):.2f}'
        return {"occupied_room_nights": len(occupied), "available_room_nights": len(available), "occupancy_percent": percent}


class MonthlyRevenueReportGenerator(AbstractReportGenerator):
    kind = "completed"

    def calculate(self, data, period):
        amounts = defaultdict(Decimal)
        for row in data["bookings"]:
            day = local_date(row.completed_at)
            if period.start <= day < period.end:
                amounts[day.strftime("%Y-%m")] += row.total
        return {"currency": "UAH", "months": [{"month": month, "revenue": f"{amounts[month]:.2f}"} for month in sorted(amounts)]}


class CategoryPopularityReportGenerator(AbstractReportGenerator):
    kind = "completed"

    def calculate(self, data, period):
        counts = defaultdict(int)
        for row in data["bookings"]:
            if period.start <= local_date(row.completed_at) < period.end:
                counts[(row.category_id, row.category_name)] += 1
        items = [{"category_id": str(key[0]), "category_name": key[1], "completed_bookings": value} for key, value in counts.items()]
        return {"items": sorted(items, key=lambda item: (item["category_name"], item["category_id"]))}


class ReturningCustomersReportGenerator(AbstractReportGenerator):
    kind = "completed"

    def calculate(self, data, period):
        counts = defaultdict(int)
        in_period = set()
        names = {}
        for row in data["bookings"]:
            day = local_date(row.completed_at)
            if day < period.end:
                counts[row.customer_id] += 1
                names[row.customer_id] = row.customer_name
                if day >= period.start:
                    in_period.add(row.customer_id)
        customers = [{"customer_id": str(key), "name": names[key], "completed_bookings": counts[key]} for key in in_period if counts[key] >= 2]
        customers.sort(key=lambda item: (item["name"], item["customer_id"]))
        return {"count": len(customers), "customers": customers}
