from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.catalog import reject_unknown
from app.api.dependencies import get_session, require_customer
from app.api.schemas import UserResponse
from app.infrastructure.models import LoyaltyTransaction, Notification, User

router = APIRouter(tags=["customer account"])


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = Field(default=None, max_length=320)

    @field_validator("name", mode="before")
    @classmethod
    def strip_name(cls, value):
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def nonempty(self):
        if not self.model_fields_set or any(getattr(self, key) is None for key in self.model_fields_set):
            raise ValueError("At least one non-null field is required")
        return self


@router.get("/profile", response_model=UserResponse)
def profile(user: User = Depends(require_customer)):
    return user


@router.patch("/profile", response_model=UserResponse)
def update_profile(body: ProfileUpdate, user: User = Depends(require_customer), session: Session = Depends(get_session)):
    if body.name is not None:
        user.name = body.name
    if body.email is not None:
        user.email = str(body.email).strip().lower()
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        if getattr(exc.orig, "sqlstate", None) == "23505" and getattr(exc.orig.diag, "constraint_name", None) == "users_email_lower_uq":
            raise HTTPException(409, detail={"code": "duplicate_email", "message": "Email is already registered"}) from None
        raise
    session.refresh(user)
    return user


def paginate(session, query, model, page, page_size):
    total = session.scalar(select(func.count()).select_from(query.subquery()))
    offset = (page - 1) * page_size
    items = session.scalars(query.order_by(model.created_at.desc(), model.id).offset(offset).limit(page_size)).all() if offset < total else []
    return items, total


@router.get("/loyalty")
def loyalty(user: User = Depends(require_customer), session: Session = Depends(get_session)):
    return {"balance": session.scalar(select(func.coalesce(func.sum(LoyaltyTransaction.points), 0)).where(LoyaltyTransaction.customer_id == user.id))}


@router.get("/loyalty/transactions")
def transactions(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), user: User = Depends(require_customer), session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size"})
    items, total = paginate(session, select(LoyaltyTransaction).where(LoyaltyTransaction.customer_id == user.id), LoyaltyTransaction, page, page_size)
    return {"items": [{"id": x.id, "booking_id": x.booking_id, "points": x.points, "created_at": x.created_at} for x in items], "page": page, "page_size": page_size, "total": total}


def notification_data(item):
    return {"id": item.id, "event_id": item.event_id, "message": item.message, "created_at": item.created_at, "read_at": item.read_at}


@router.get("/notifications")
def notifications(request: Request, page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100), unread: bool | None = None, user: User = Depends(require_customer), session: Session = Depends(get_session)):
    reject_unknown(request, {"page", "page_size", "unread"})
    query = select(Notification).where(Notification.recipient_id == user.id)
    if unread is not None:
        query = query.where(Notification.read_at.is_(None) if unread else Notification.read_at.is_not(None))
    items, total = paginate(session, query, Notification, page, page_size)
    return {"items": [notification_data(item) for item in items], "page": page, "page_size": page_size, "total": total}


@router.patch("/notifications/{notification_id}/read")
def read_notification(notification_id: UUID, user: User = Depends(require_customer), session: Session = Depends(get_session)):
    item = session.get(Notification, notification_id)
    if item is None:
        raise HTTPException(404, detail={"code": "not_found", "message": "Notification not found"})
    if item.recipient_id != user.id:
        raise HTTPException(403, detail={"code": "forbidden", "message": "Notification belongs to another customer"})
    if item.read_at is None:
        item.read_at = datetime.now(timezone.utc)
        session.commit()
        session.refresh(item)
    return notification_data(item)
