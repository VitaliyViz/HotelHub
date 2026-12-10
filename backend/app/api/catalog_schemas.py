from datetime import date
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_serializer


class CatalogFilters(BaseModel):
    min_price: Decimal | None = None
    max_price: Decimal | None = None
    capacity: int | None = None
    amenity_ids: list[UUID] = Field(default_factory=list)
    check_in: date | None = None
    check_out: date | None = None


class CatalogModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CategoryResponse(CatalogModel):
    id: UUID
    name: str
    description: str
    base_nightly_rate: Decimal

    @field_serializer("base_nightly_rate")
    def serialize_rate(self, value: Decimal) -> str:
        return f"{value:.2f}"


class AmenityResponse(CatalogModel):
    id: UUID
    name: str


class ServiceResponse(CatalogModel):
    id: UUID
    type: str
    description: str
    unit_price: Decimal
    is_active: bool

    @field_serializer("unit_price")
    def serialize_price(self, value: Decimal) -> str:
        return f"{value:.2f}"


class RoomResponse(CatalogModel):
    id: UUID
    number: str
    category: CategoryResponse
    capacity: int
    description: str
    photo_references: list[str]
    amenities: list[AmenityResponse]
    is_active: bool


class Page(BaseModel):
    items: list
    page: int
    page_size: int
    total: int


class RoomPage(Page):
    items: list[RoomResponse]


class CategoryPage(Page):
    items: list[CategoryResponse]


class AmenityPage(Page):
    items: list[AmenityResponse]


class ServicePage(Page):
    items: list[ServiceResponse]
