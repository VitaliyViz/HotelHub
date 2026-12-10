from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from uuid import UUID


@dataclass(frozen=True)
class BookingEvent:
    id: UUID
    booking_id: UUID
    customer_id: UUID
    occurred_at: datetime
    type: str = "booking_created"
    total: Decimal = Decimal("0.00")


class BookingEventSubscriber(ABC):
    @abstractmethod
    def handle(self, event: BookingEvent) -> None:
        pass


class BookingEventPublisher:
    def __init__(self):
        self._subscribers = []

    def subscribe(self, subscriber: BookingEventSubscriber):
        if subscriber not in self._subscribers:
            self._subscribers.append(subscriber)

    def unsubscribe(self, subscriber: BookingEventSubscriber):
        self._subscribers.remove(subscriber)

    def publish(self, event: BookingEvent):
        for subscriber in tuple(self._subscribers):
            subscriber.handle(event)
