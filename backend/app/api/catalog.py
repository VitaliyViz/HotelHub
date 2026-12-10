from datetime import date
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.api.catalog_schemas import AmenityPage, CatalogFilters, CategoryPage, RoomPage, RoomResponse, ServicePage
from app.api.dependencies import get_session
from app.application.catalog import CatalogService
from app.infrastructure.catalog_repository import CatalogRepository

router = APIRouter(tags=["catalog"])
PageNumber = Annotated[int, Query(ge=1)]
PageSize = Annotated[int, Query(ge=1, le=100)]


def reject_unknown(request: Request, allowed: set[str]) -> None:
    if set(request.query_params.keys()) - allowed:
        raise HTTPException(status_code=400, detail={"code": "unsupported_parameter", "message": "Unsupported query parameter"})


def page_result(items, total, page, page_size):
    return {"items": items, "page": page, "page_size": page_size, "total": total}


@router.get("/rooms", response_model=RoomPage)
def list_rooms(
    request: Request,
    page: PageNumber = 1,
    page_size: PageSize = 20,
    min_price: Annotated[Decimal | None, Query(ge=0, allow_inf_nan=False)] = None,
    max_price: Annotated[Decimal | None, Query(ge=0, allow_inf_nan=False)] = None,
    capacity: Annotated[int | None, Query(ge=1)] = None,
    amenity_id: Annotated[list[UUID] | None, Query()] = None,
    check_in: date | None = None,
    check_out: date | None = None,
    session: Session = Depends(get_session),
):
    reject_unknown(request, {"page", "page_size", "min_price", "max_price", "capacity", "amenity_id", "check_in", "check_out"})
    if (min_price is not None and max_price is not None and min_price > max_price) or ((check_in is None) != (check_out is None)) or (check_in is not None and check_out is not None and check_out <= check_in):
        raise HTTPException(status_code=422, detail={"code": "validation_error", "message": "Invalid filter range or unpaired dates"})
    filters = CatalogFilters(min_price=min_price, max_price=max_price, capacity=capacity, amenity_ids=amenity_id or [], check_in=check_in, check_out=check_out)
    items, total = CatalogService(CatalogRepository(session)).rooms(filters, page, page_size)
    return page_result(items, total, page, page_size)


@router.get("/rooms/{room_id}", response_model=RoomResponse)
def room_details(room_id: UUID, request: Request, session: Session = Depends(get_session)):
    reject_unknown(request, set())
    room = CatalogService(CatalogRepository(session)).room(room_id)
    if room is None:
        raise HTTPException(status_code=404, detail={"code": "not_found", "message": "Room not found"})
    return room


@router.get("/room-categories", response_model=CategoryPage)
def categories(request: Request, page: PageNumber = 1, page_size: PageSize = 20, session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size"})
    items, total = CatalogService(CatalogRepository(session)).categories(page, page_size)
    return page_result(items, total, page, page_size)


@router.get("/amenities", response_model=AmenityPage)
def amenities(request: Request, page: PageNumber = 1, page_size: PageSize = 20, session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size"})
    items, total = CatalogService(CatalogRepository(session)).amenities(page, page_size)
    return page_result(items, total, page, page_size)


@router.get("/services", response_model=ServicePage)
def services(request: Request, page: PageNumber = 1, page_size: PageSize = 20, session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size"})
    items, total = CatalogService(CatalogRepository(session)).services(page, page_size)
    return page_result(items, total, page, page_size)
