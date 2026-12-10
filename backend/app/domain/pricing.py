from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP
from types import MappingProxyType
from typing import Mapping
from uuid import UUID

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class PricingContext:
    check_in: date
    check_out: date
    base_rate: Decimal
    parameters: Mapping[str, str]

    def __post_init__(self):
        object.__setattr__(self, "parameters", MappingProxyType(dict(self.parameters)))
        if self.check_out <= self.check_in or not self.base_rate.is_finite() or self.base_rate < 0:
            raise ValueError("Invalid pricing context")


@dataclass(frozen=True)
class NightlyRate:
    date: date
    rate: Decimal


class PricingStrategy(ABC):
    name: str

    @abstractmethod
    def calculate_nights(self, context: PricingContext) -> tuple[NightlyRate, ...]:
        pass

    def _calculate(self, context, multiplier):
        nights = []
        day = context.check_in
        while day < context.check_out:
            nights.append(NightlyRate(day, money(context.base_rate * multiplier(context, day))))
            day += timedelta(days=1)
        return tuple(nights)


class StandardPricingStrategy(PricingStrategy):
    name = "standard"

    def calculate_nights(self, context):
        return self._calculate(context, lambda ctx, day: Decimal("1"))


class SeasonalPricingStrategy(PricingStrategy):
    name = "seasonal"

    def calculate_nights(self, context):
        return self._calculate(context, lambda ctx, day: Decimal(ctx.parameters["summer_multiplier"]) if day.month in (6, 7, 8) else Decimal("1"))


class LongStayPricingStrategy(PricingStrategy):
    name = "long_stay"

    def calculate_nights(self, context):
        return self._calculate(context, lambda ctx, day: Decimal(ctx.parameters["multiplier"]))


def select_pricing_strategy(check_in: date, check_out: date):
    if check_out <= check_in:
        raise ValueError("Check-out must be later than check-in")
    if (check_out - check_in).days >= 7:
        return LongStayPricingStrategy(), {"multiplier": "0.90", "minimum_nights": "7"}
    day = check_in
    while day < check_out:
        if day.month in (6, 7, 8):
            return SeasonalPricingStrategy(), {"summer_multiplier": "1.20"}
        day += timedelta(days=1)
    return StandardPricingStrategy(), {}


@dataclass(frozen=True)
class ServiceSnapshot:
    service_id: UUID
    type: str
    description: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal


class PricingComponent(ABC):
    @abstractmethod
    def total(self) -> Decimal:
        pass


class RoomPricingComponent(PricingComponent):
    def __init__(self, nightly_rates: tuple[NightlyRate, ...]):
        self.nightly_rates = nightly_rates

    def total(self):
        return sum((night.rate for night in self.nightly_rates), Decimal("0.00"))


class ServiceDecorator(PricingComponent, ABC):
    @property
    @abstractmethod
    def service_type(self) -> str:
        pass

    def __init__(self, component: PricingComponent, item: ServiceSnapshot):
        if item.type != self.service_type:
            raise ValueError("Service type does not match decorator")
        self.component = component
        self.item = item

    def total(self):
        return self.component.total() + self.item.line_total


class MealsDecorator(ServiceDecorator):
    service_type = "meals"


class TransferDecorator(ServiceDecorator):
    service_type = "transfer"


class SpaDecorator(ServiceDecorator):
    service_type = "spa"
