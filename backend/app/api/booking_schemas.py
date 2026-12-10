from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class ServiceSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    service_id: UUID
    quantity: int = Field(strict=True, gt=0, le=2147483647)


class BookingInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    room_id: UUID
    check_in: date
    check_out: date
    services: list[ServiceSelection] = Field(default_factory=list)


class NightResponse(BaseModel):
    date: date
    rate: Decimal

    @field_serializer("rate")
    def serialize_rate(self, value):
        return f"{value:.2f}"


class ServiceSnapshotResponse(BaseModel):
    service_id: UUID
    type: str
    description: str
    quantity: int
    unit_price: Decimal
    line_total: Decimal

    @field_serializer("unit_price", "line_total")
    def serialize_money(self, value):
        return f"{value:.2f}"


class QuoteResponse(BaseModel):
    room_id: UUID
    check_in: date
    check_out: date
    pricing_strategy: str
    nightly_rates: list[NightResponse]
    services: list[ServiceSnapshotResponse]
    room_subtotal: Decimal
    total: Decimal
    currency: str = "UAH"

    @field_serializer("room_subtotal", "total")
    def serialize_money(self, value):
        return f"{value:.2f}"


class BookingResponse(QuoteResponse):
    id: UUID
    customer_id: UUID
    category_id: UUID
    status: str
    created_at: datetime
    updated_at: datetime
    confirmed_at: datetime | None = None
    checked_in_at: datetime | None = None
    completed_at: datetime | None = None
    cancelled_at: datetime | None = None
