from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.booking_schemas import BookingInput, BookingResponse, QuoteResponse
from app.api.dependencies import get_session, require_customer
from app.application.booking import BookingError, BookingFacade
from app.domain.events import BookingEventPublisher
from app.infrastructure.booking_repository import BookingUnitOfWork, NotificationSubscriber
from app.infrastructure.models import User

router = APIRouter(prefix="/bookings", tags=["bookings"])


def get_publisher(session: Session = Depends(get_session)):
    publisher = BookingEventPublisher()
    publisher.subscribe(NotificationSubscriber(session))
    return publisher


def response_data(booking):
    return {"id": booking.id, "customer_id": booking.customer_id, "room_id": booking.room_id,
            "category_id": booking.category_id, "check_in": booking.check_in, "check_out": booking.check_out,
            "status": booking.status, "pricing_strategy": booking.pricing_strategy,
            "nightly_rates": [{"date": night.date, "rate": night.rate} for night in booking.nightly_rates],
            "services": [{"service_id": item.service_id, "type": item.type, "description": item.description,
                          "quantity": item.quantity, "unit_price": item.unit_price, "line_total": item.line_total} for item in booking.services],
            "room_subtotal": booking.room_subtotal, "total": booking.total, "created_at": booking.created_at,
            "updated_at": booking.created_at}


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
