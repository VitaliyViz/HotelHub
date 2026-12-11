from datetime import date
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.booking_schemas import BookingInput, BookingResponse, QuoteResponse
from app.api.dependencies import get_session, require_customer, require_administrator
from app.api.catalog import reject_unknown
from app.application.booking import BookingError, BookingFacade, BookingLifecycleService
from app.domain.events import BookingEventPublisher
from app.infrastructure.booking_repository import BookingUnitOfWork, LoyaltySubscriber, NotificationSubscriber
from app.infrastructure.models import Booking, User

router = APIRouter(prefix="/bookings", tags=["bookings"])


def get_publisher(session: Session = Depends(get_session)):
    publisher = BookingEventPublisher()
    publisher.subscribe(NotificationSubscriber(session))
    publisher.subscribe(LoyaltySubscriber(session, publisher))
    return publisher


def response_data(booking):
    return {"id": booking.id, "customer_id": booking.customer_id, "room_id": booking.room_id,
            "category_id": booking.category_id, "check_in": booking.check_in, "check_out": booking.check_out,
            "status": booking.status, "pricing_strategy": booking.pricing_strategy,
            "nightly_rates": [{"date": night.date, "rate": night.rate} for night in booking.nightly_rates],
            "services": [{"service_id": item.service_id, "type": item.type, "description": item.description,
                          "quantity": item.quantity, "unit_price": item.unit_price, "line_total": item.line_total} for item in booking.services],
            "room_subtotal": booking.room_subtotal, "total": booking.total, "created_at": booking.created_at,
            "updated_at": booking.updated_at or booking.created_at, "confirmed_at": booking.confirmed_at,
            "checked_in_at": booking.checked_in_at, "completed_at": booking.completed_at, "cancelled_at": booking.cancelled_at}


def execute(method, body, user, session, publisher):
    facade = BookingFacade(BookingUnitOfWork(session), publisher)
    try:
        booking = getattr(facade, method)(user.id, body)
    except BookingError as exc:
        raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message}) from None
    return response_data(booking)


@router.post("/preview", response_model=QuoteResponse)
def preview(body: BookingInput, user: User = Depends(require_customer), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    return execute("preview", body, user, session, publisher)


@router.post("", status_code=status.HTTP_201_CREATED, response_model=BookingResponse)
def create(body: BookingInput, user: User = Depends(require_customer), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    return execute("create", body, user, session, publisher)


class ExtensionInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    check_out: date


def handle_error(exc):
    raise HTTPException(status_code=exc.status, detail={"code": exc.code, "message": exc.message}) from None


@router.get("")
def history(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), status: str | None = None, user: User = Depends(require_customer), session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size", "status"})
    if status is not None and status not in {"Pending", "Confirmed", "CheckedIn", "Completed", "Cancelled"}:
        raise HTTPException(422, detail={"code": "validation_error", "message": "Invalid status"})
    query = select(Booking).where(Booking.customer_id == user.id)
    if status:
        query = query.where(Booking.status == status)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    rows = session.scalars(query.order_by(Booking.created_at.desc(), Booking.id).offset(offset).limit(page_size)).all() if offset < total else []
    repo = BookingUnitOfWork(session).bookings
    return {"items": [BookingResponse.model_validate(response_data(repo.domain(row))).model_dump(mode="json") for row in rows], "page": page, "page_size": page_size, "total": total}


@router.get("/{booking_id}", response_model=BookingResponse)
def details(booking_id: UUID, user: User = Depends(require_customer), session: Session = Depends(get_session)):
    row = session.get(Booking, booking_id)
    if row is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Booking not found"})
    if row.customer_id != user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Booking belongs to another customer"})
    return response_data(BookingUnitOfWork(session).bookings.domain(row))


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
def cancel(booking_id: UUID, user: User = Depends(require_customer), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    try:
        return response_data(BookingLifecycleService(BookingUnitOfWork(session), publisher).transition(booking_id, "cancel", user.id))
    except BookingError as exc:
        handle_error(exc)


@router.post("/{booking_id}/extend", response_model=BookingResponse)
def extend(booking_id: UUID, body: ExtensionInput, user: User = Depends(require_customer), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    try:
        return response_data(BookingFacade(BookingUnitOfWork(session), publisher).extend(user.id, booking_id, body.check_out))
    except BookingError as exc:
        handle_error(exc)


admin_router = APIRouter(prefix="/admin/bookings", tags=["administration"])


@admin_router.get("")
def admin_history(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), status: str | None = None, room_id: UUID | None = None, customer_id: UUID | None = None, user: User = Depends(require_administrator), session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size", "status", "room_id", "customer_id"})
    if status is not None and status not in {"Pending", "Confirmed", "CheckedIn", "Completed", "Cancelled"}:
        raise HTTPException(422, detail={"code": "validation_error", "message": "Invalid status"})
    query = select(Booking)
    if status is not None:
        query = query.where(Booking.status == status)
    if room_id is not None:
        query = query.where(Booking.room_id == room_id)
    if customer_id is not None:
        query = query.where(Booking.customer_id == customer_id)
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    rows = session.scalars(query.order_by(Booking.created_at.desc(), Booking.id).offset((page - 1) * page_size).limit(page_size)).all()
    repo = BookingUnitOfWork(session).bookings
    return {"items": [BookingResponse.model_validate(response_data(repo.domain(row))).model_dump(mode="json") for row in rows], "page": page, "page_size": page_size, "total": total}


@admin_router.get("/{booking_id}", response_model=BookingResponse)
def admin_details(booking_id: UUID, request: Request, user: User = Depends(require_administrator), session: Session = Depends(get_session)):
    reject_unknown(request, set())
    row = session.get(Booking, booking_id)
    if row is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Booking not found"})
    return response_data(BookingUnitOfWork(session).bookings.domain(row))


def admin_transition(booking_id, action, session, publisher):
    try:
        return response_data(BookingLifecycleService(BookingUnitOfWork(session), publisher).transition(booking_id, action))
    except BookingError as exc:
        handle_error(exc)


@admin_router.post("/{booking_id}/confirm", response_model=BookingResponse)
def confirm(booking_id: UUID, user: User = Depends(require_administrator), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    return admin_transition(booking_id, "confirm", session, publisher)


@admin_router.post("/{booking_id}/check-in", response_model=BookingResponse)
def check_in(booking_id: UUID, user: User = Depends(require_administrator), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    return admin_transition(booking_id, "check_in_guest", session, publisher)


@admin_router.post("/{booking_id}/check-out", response_model=BookingResponse)
def check_out(booking_id: UUID, user: User = Depends(require_administrator), session: Session = Depends(get_session), publisher: BookingEventPublisher = Depends(get_publisher)):
    return admin_transition(booking_id, "check_out_guest", session, publisher)
