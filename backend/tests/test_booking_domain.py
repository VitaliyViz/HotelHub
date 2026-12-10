from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.domain.booking import BookingBuilder
from app.domain.events import BookingEvent, BookingEventPublisher, BookingEventSubscriber
from app.domain.pricing import (LongStayPricingStrategy, MealsDecorator, NightlyRate, PricingContext, RoomPricingComponent,
                                SeasonalPricingStrategy, ServiceSnapshot, SpaDecorator, StandardPricingStrategy,
                                TransferDecorator, money, select_pricing_strategy)


def test_strategy_boundaries_and_rounding():
    base = Decimal("100.05")
    start, end = date(2035, 5, 31), date(2035, 6, 2)
    strategy, params = select_pricing_strategy(start, end)
    assert isinstance(strategy, SeasonalPricingStrategy)
    rates = strategy.calculate_nights(PricingContext(start, end, base, params))
    assert [n.rate for n in rates] == [Decimal("100.05"), Decimal("120.06")]
    one_day = PricingContext(date(2035, 6, 1), date(2035, 6, 2), Decimal("1.03"), {"summer_multiplier": "1.5"})
    assert SeasonalPricingStrategy().calculate_nights(one_day)[0].rate == Decimal("1.55")
    start, end = date(2035, 6, 1), date(2035, 6, 8)
    strategy, params = select_pricing_strategy(start, end)
    assert isinstance(strategy, LongStayPricingStrategy)
    assert all(n.rate == Decimal("90.05") for n in strategy.calculate_nights(PricingContext(start, end, base, params)))
    assert isinstance(select_pricing_strategy(date(2035, 1, 1), date(2035, 1, 7))[0], StandardPricingStrategy)
    assert isinstance(select_pricing_strategy(date(2035, 1, 1), date(2035, 1, 8))[0], LongStayPricingStrategy)


def test_service_decorator_chain():
    component = RoomPricingComponent((NightlyRate(date(2035, 1, 1), Decimal("100.00")),))
    for cls, kind, qty, price in ((MealsDecorator, "meals", 2, "10.25"), (TransferDecorator, "transfer", 1, "15.00"), (SpaDecorator, "spa", 3, "5.50")):
        item = ServiceSnapshot(uuid4(), kind, "Test", qty, Decimal(price), money(Decimal(price) * qty))
        old = component.total()
        component = cls(component, item)
        assert component.total() == old + item.line_total
    assert component.total() == Decimal("152.00")
    assert money(Decimal("1.005")) == Decimal("1.01")
    with pytest.raises(ValueError):
        MealsDecorator(component, ServiceSnapshot(uuid4(), "spa", "Test", 1, Decimal("1.00"), Decimal("1.00")))


def make_builder():
    start = date(2035, 1, 1)
    return (BookingBuilder().for_customer(uuid4()).for_room(uuid4(), uuid4())
            .with_dates(start, start + timedelta(days=1))
            .with_pricing("standard", {}, Decimal("10.00"), (NightlyRate(start, Decimal("10.00")),), Decimal("10.00"), Decimal("10.00"))
            .with_created_at(datetime.now(timezone.utc)))


def test_builder_validates_invariants():
    with pytest.raises(ValueError):
        BookingBuilder().build(uuid4())
    assert make_builder().build(uuid4()).status == "Pending"
    builder = make_builder().with_pricing("standard", {}, Decimal("10.00"), (), Decimal("10.00"), Decimal("10.00"))
    with pytest.raises(ValueError):
        builder.build(uuid4())
    builder = make_builder().with_pricing("standard", {}, Decimal("10.00"), (NightlyRate(date(2035, 1, 1), Decimal("10.00")),), Decimal("10.00"), Decimal("11.00"))
    with pytest.raises(ValueError):
        builder.build(uuid4())
    builder = make_builder().add_service(ServiceSnapshot(uuid4(), "spa", "Test", 0, Decimal("1.00"), Decimal("0.00")))
    with pytest.raises(ValueError):
        builder.build(uuid4())


def test_observer_subscribe_and_unsubscribe():
    received = []

    class Subscriber(BookingEventSubscriber):
        def handle(self, event):
            received.append(event)

    subscriber = Subscriber()
    publisher = BookingEventPublisher()
    event = BookingEvent(uuid4(), uuid4(), uuid4(), datetime.now(timezone.utc))
    publisher.subscribe(subscriber)
    publisher.publish(event)
    publisher.unsubscribe(subscriber)
    publisher.publish(event)
    assert received == [event]
