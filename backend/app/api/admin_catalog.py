from decimal import Decimal, InvalidOperation
from datetime import datetime, timezone
from typing import Annotated, Literal
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator, model_validator
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.catalog import reject_unknown
from app.api.catalog_schemas import CategoryPage, CategoryResponse, RoomPage, RoomResponse, ServicePage, ServiceResponse
from app.api.dependencies import get_session, require_administrator
from app.application.room_activity import RoomActivityConflict, set_room_activity
from app.infrastructure.catalog_repository import CatalogRepository
from app.infrastructure.models import AdditionalService, Amenity, Booking, Room, RoomActivityPeriod, RoomAmenity, RoomCategory

router = APIRouter(prefix="/admin", tags=["administration"], dependencies=[Depends(require_administrator)])


def money(value):
    if not isinstance(value, str):
        raise ValueError("Amount must be a decimal string")
    try:
        result = Decimal(value)
    except InvalidOperation:
        raise ValueError("Invalid amount") from None
    if not result.is_finite() or result < 0 or result >= Decimal("10000000000") or result.as_tuple().exponent < -2:
        raise ValueError("Invalid amount")
    return result


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CategoryInput(Input):
    name: str = Field(min_length=1, max_length=40, pattern=r"\S")
    description: str = Field(min_length=1, pattern=r"\S")
    base_nightly_rate: Decimal
    _money = field_validator("base_nightly_rate", mode="before")(money)


class ServiceInput(Input):
    type: Literal["meals", "transfer", "spa"]
    description: str = Field(min_length=1, pattern=r"\S")
    unit_price: Decimal
    is_active: bool = Field(strict=True)
    _money = field_validator("unit_price", mode="before")(money)


class Patch(Input):
    @model_validator(mode="after")
    def validate_patch(self):
        if not self.model_fields_set or any(getattr(self, name) is None for name in self.model_fields_set):
            raise ValueError("At least one non-null field is required")
        return self


class CategoryPatch(Patch):
    name: str | None = Field(default=None, min_length=1, max_length=40, pattern=r"\S")
    description: str | None = Field(default=None, min_length=1, pattern=r"\S")
    base_nightly_rate: Decimal | None = None
    _money = field_validator("base_nightly_rate", mode="before")(money)


class ServicePatch(Patch):
    type: Literal["meals", "transfer", "spa"] | None = None
    description: str | None = Field(default=None, min_length=1, pattern=r"\S")
    unit_price: Decimal | None = None
    is_active: bool | None = Field(default=None, strict=True)
    _money = field_validator("unit_price", mode="before")(money)


Nonempty = Annotated[str, StringConstraints(min_length=1, pattern=r"\S")]
RoomNumber = Annotated[str, StringConstraints(min_length=1, max_length=30, pattern=r"\S")]


class RoomInput(Input):
    number: RoomNumber
    category_id: UUID
    capacity: int = Field(strict=True, gt=0, le=2147483647)
    description: Nonempty
    photo_references: list[Nonempty]
    amenity_ids: list[UUID]
    is_active: bool = Field(strict=True)

    @field_validator("amenity_ids")
    @classmethod
    def unique_amenities(cls, value):
        if value is not None and len(value) != len(set(value)):
            raise ValueError("Duplicate amenity IDs")
        return value


class RoomPatch(Patch):
    number: RoomNumber | None = None
    category_id: UUID | None = None
    capacity: int | None = Field(default=None, strict=True, gt=0, le=2147483647)
    description: Nonempty | None = None
    photo_references: list[Nonempty] | None = None
    amenity_ids: list[UUID] | None = None
    is_active: bool | None = Field(default=None, strict=True)

    _unique_amenities = field_validator("amenity_ids")(RoomInput.unique_amenities.__func__)


def room_data(session, room):
    category = session.get(RoomCategory, room.category_id)
    return CatalogRepository(session)._room_items([(room, category)])[0]


def validate_room_references(session, values):
    if "category_id" in values and session.get(RoomCategory, values["category_id"]) is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Category not found"})
    if "amenity_ids" in values:
        ids = values["amenity_ids"]
        found = set(session.scalars(select(Amenity.id).where(Amenity.id.in_(ids))).all())
        if found != set(ids):
            raise HTTPException(404, detail={"code": "not_found", "message": "Amenity not found"})


def replace_amenities(session, room_id, ids):
    session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == room_id))
    session.add_all(RoomAmenity(room_id=room_id, amenity_id=amenity_id) for amenity_id in ids)


def kyiv_today():
    return datetime.now(ZoneInfo("Europe/Kyiv")).date()


@router.get("/rooms", response_model=RoomPage)
def rooms(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), is_active: bool | None = None, session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size", "is_active"})
    query = select(Room, RoomCategory).join(RoomCategory, Room.category_id == RoomCategory.id)
    if is_active is not None:
        query = query.where(Room.is_active.is_(is_active))
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    rows = session.execute(query.order_by(Room.number, Room.id).offset(offset).limit(page_size)).all() if offset < total else []
    return {"items": CatalogRepository(session)._room_items(rows), "page": page, "page_size": page_size, "total": total}


@router.post("/rooms", response_model=RoomResponse, status_code=201)
def create_room(body: RoomInput, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    values = body.model_dump()
    validate_room_references(session, values)
    amenities = values.pop("amenity_ids")
    room = Room(id=uuid4(), created_at=datetime.now(timezone.utc), **values)
    session.add(room)
    try:
        session.flush()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig, "sqlstate", None) in {"23001", "23503", "23505"}:
            raise HTTPException(409, detail={"code": "conflict", "message": "Resource conflicts with existing records"}) from None
        raise
    replace_amenities(session, room.id, amenities)
    if room.is_active:
        session.add(RoomActivityPeriod(id=uuid4(), room_id=room.id, start_date=room.created_at.astimezone(ZoneInfo("Europe/Kyiv")).date(), end_date=None))
    commit(session)
    return room_data(session, room)


@router.get("/rooms/{item_id}", response_model=RoomResponse)
def room_details(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    return room_data(session, get_row(session, Room, item_id))


@router.patch("/rooms/{item_id}", response_model=RoomResponse)
def update_room(item_id: UUID, body: RoomPatch, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    room = get_row(session, Room, item_id, True)
    values = body.model_dump(exclude_unset=True)
    validate_room_references(session, values)
    try:
        if "is_active" in values:
            room = set_room_activity(session, item_id, values.pop("is_active"), kyiv_today())
        if "amenity_ids" in values:
            replace_amenities(session, item_id, values.pop("amenity_ids"))
        for key, value in values.items():
            setattr(room, key, value)
        commit(session)
    except RoomActivityConflict as exc:
        session.rollback()
        raise HTTPException(409, detail={"code": "conflict", "message": str(exc)}) from None
    return room_data(session, room)


@router.delete("/rooms/{item_id}", status_code=204)
def delete_room(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    room = get_row(session, Room, item_id, True)
    try:
        if session.scalar(select(Booking.id).where(Booking.room_id == item_id).limit(1)) is not None:
            raise HTTPException(409, detail={"code": "conflict", "message": "Room is referenced by a booking"})
        if session.scalar(select(RoomActivityPeriod.id).where(
            RoomActivityPeriod.room_id == item_id, RoomActivityPeriod.start_date < kyiv_today()
        ).limit(1)) is not None:
            raise HTTPException(409, detail={"code": "conflict", "message": "Room has historical activity used by occupancy reports"})
        session.execute(delete(RoomAmenity).where(RoomAmenity.room_id == item_id))
        session.execute(delete(RoomActivityPeriod).where(RoomActivityPeriod.room_id == item_id))
        session.delete(room)
        commit(session)
    except Exception:
        session.rollback()
        raise
    return Response(status_code=204)


def get_row(session, model, item_id, lock=False):
    query = select(model).where(model.id == item_id)
    if lock:
        query = query.with_for_update().execution_options(populate_existing=True)
    row = session.scalar(query)
    if row is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Resource not found"})
    return row


def commit(session):
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig, "sqlstate", None) in {"23001", "23503", "23505"}:
            raise HTTPException(409, detail={"code": "conflict", "message": "Resource conflicts with existing records"}) from None
        raise


def listing(session, model, page, page_size, active=None):
    query = select(model)
    if active is not None:
        query = query.where(model.is_active.is_(active))
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    order = model.name if model is RoomCategory else model.description
    offset = (page - 1) * page_size
    items = session.scalars(query.order_by(order, model.id).offset(offset).limit(page_size)).all() if offset < total else []
    return {"items": items, "total": total, "page": page, "page_size": page_size}


@router.get("/room-categories", response_model=CategoryPage)
def categories(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size"})
    return listing(session, RoomCategory, page, page_size)


@router.post("/room-categories", response_model=CategoryResponse, status_code=201)
def create_category(body: CategoryInput, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    row = RoomCategory(id=uuid4(), **body.model_dump())
    session.add(row)
    commit(session)
    return row


@router.get("/room-categories/{item_id}", response_model=CategoryResponse)
def category(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    return get_row(session, RoomCategory, item_id)


@router.patch("/room-categories/{item_id}", response_model=CategoryResponse)
def update_category(item_id: UUID, body: CategoryPatch, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    row = get_row(session, RoomCategory, item_id, True)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    commit(session)
    return row


@router.delete("/room-categories/{item_id}", status_code=204)
def delete_category(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    session.delete(get_row(session, RoomCategory, item_id, True))
    commit(session)
    return Response(status_code=204)


@router.get("/services", response_model=ServicePage)
def services(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), is_active: bool | None = None, session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size", "is_active"})
    return listing(session, AdditionalService, page, page_size, is_active)


@router.post("/services", response_model=ServiceResponse, status_code=201)
def create_service(body: ServiceInput, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    row = AdditionalService(id=uuid4(), **body.model_dump())
    session.add(row)
    commit(session)
    return row


@router.get("/services/{item_id}", response_model=ServiceResponse)
def service(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    return get_row(session, AdditionalService, item_id)


@router.patch("/services/{item_id}", response_model=ServiceResponse)
def update_service(item_id: UUID, body: ServicePatch, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    row = get_row(session, AdditionalService, item_id, True)
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(row, key, value)
    commit(session)
    return row


@router.delete("/services/{item_id}", status_code=204)
def delete_service(item_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    session.delete(get_row(session, AdditionalService, item_id, True))
    commit(session)
    return Response(status_code=204)
