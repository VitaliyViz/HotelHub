from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Boolean, CheckConstraint, Date, DateTime, ForeignKey, ForeignKeyConstraint, Index, Integer, Numeric, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import ExcludeConstraint, JSONB, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    email: Mapped[str] = mapped_column(String(320))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("role IN ('Customer', 'Administrator')", name="users_role_check"), Index("users_email_lower_uq", func.lower(email), unique=True))


class RoomCategory(Base):
    __tablename__ = "room_categories"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(40), unique=True)
    description: Mapped[str] = mapped_column(Text)
    base_nightly_rate: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    __table_args__ = (CheckConstraint("base_nightly_rate >= 0", name="category_rate_nonnegative"),)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    category_id: Mapped[UUID] = mapped_column(ForeignKey("room_categories.id", ondelete="RESTRICT"))
    number: Mapped[str] = mapped_column(String(30), unique=True)
    capacity: Mapped[int] = mapped_column(Integer)
    description: Mapped[str] = mapped_column(Text)
    photo_references: Mapped[list[str]] = mapped_column(JSONB)
    is_active: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (CheckConstraint("capacity > 0", name="rooms_capacity_positive"), Index("ix_rooms_category_active", "category_id", "is_active"))


class Amenity(Base):
    __tablename__ = "amenities"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100), unique=True)


class RoomAmenity(Base):
    __tablename__ = "room_amenities"
    room_id: Mapped[UUID] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"), primary_key=True)
    amenity_id: Mapped[UUID] = mapped_column(ForeignKey("amenities.id", ondelete="RESTRICT"), primary_key=True)
    __table_args__ = (Index("ix_room_amenities_amenity_id", "amenity_id"),)


class RoomActivityPeriod(Base):
    __tablename__ = "room_activity_periods"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    room_id: Mapped[UUID] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    __table_args__ = (
        CheckConstraint("end_date IS NULL OR end_date > start_date", name="room_activity_valid_dates"),
        ExcludeConstraint(("room_id", "="), (text("daterange(start_date, end_date, '[)')"), "&&"), name="room_activity_no_overlap", using="gist"),
        Index("ix_room_activity_room_start", "room_id", "start_date"),
    )


class AdditionalService(Base):
    __tablename__ = "additional_services"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    type: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(Text)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    is_active: Mapped[bool] = mapped_column(Boolean)
    __table_args__ = (CheckConstraint("type IN ('meals', 'transfer', 'spa')", name="service_type_check"), CheckConstraint("unit_price >= 0", name="service_price_nonnegative"))


class Booking(Base):
    __tablename__ = "bookings"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    customer_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    room_id: Mapped[UUID] = mapped_column(ForeignKey("rooms.id", ondelete="RESTRICT"))
    category_id: Mapped[UUID] = mapped_column(ForeignKey("room_categories.id", ondelete="RESTRICT"))
    check_in: Mapped[date] = mapped_column(Date)
    check_out: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(20))
    pricing_strategy: Mapped[str] = mapped_column(String(20))
    pricing_parameters: Mapped[dict] = mapped_column(JSONB)
    base_rate_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    room_subtotal: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    checked_in_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint("id", "customer_id", name="bookings_id_customer_uq"),
        CheckConstraint("check_out > check_in", name="bookings_valid_dates"),
        CheckConstraint("status IN ('Pending', 'Confirmed', 'CheckedIn', 'Completed', 'Cancelled')", name="bookings_status_check"),
        CheckConstraint("pricing_strategy IN ('standard', 'seasonal', 'long_stay')", name="bookings_strategy_check"),
        CheckConstraint("jsonb_typeof(pricing_parameters) = 'object'", name="bookings_parameters_object"),
        CheckConstraint("base_rate_snapshot >= 0 AND room_subtotal >= 0 AND total >= 0", name="bookings_money_nonnegative"),
        CheckConstraint("updated_at >= created_at AND (completed_at IS NULL OR checked_in_at IS NULL OR completed_at >= checked_in_at)", name="bookings_timestamp_order"),
        CheckConstraint("(status = 'Pending' AND confirmed_at IS NULL AND checked_in_at IS NULL AND completed_at IS NULL AND cancelled_at IS NULL) OR (status = 'Confirmed' AND confirmed_at IS NOT NULL AND checked_in_at IS NULL AND completed_at IS NULL AND cancelled_at IS NULL) OR (status = 'CheckedIn' AND confirmed_at IS NOT NULL AND checked_in_at IS NOT NULL AND completed_at IS NULL AND cancelled_at IS NULL) OR (status = 'Completed' AND confirmed_at IS NOT NULL AND checked_in_at IS NOT NULL AND completed_at IS NOT NULL AND cancelled_at IS NULL) OR (status = 'Cancelled' AND cancelled_at IS NOT NULL AND checked_in_at IS NULL AND completed_at IS NULL)", name="bookings_status_timestamps"),
        ExcludeConstraint(("room_id", "="), (text("daterange(check_in, check_out, '[)')"), "&&"), where=text("status IN ('Pending', 'Confirmed', 'CheckedIn')"), name="bookings_active_room_dates_excl", using="gist"),
        Index("ix_bookings_customer_created", "customer_id", text("created_at DESC")),
        Index("ix_bookings_category_completed", "category_id", "completed_at", postgresql_where=text("status = 'Completed'")),
        Index("ix_bookings_completed", "completed_at", postgresql_where=text("status = 'Completed'")),
    )


class BookingNightlyRate(Base):
    __tablename__ = "booking_nightly_rates"
    booking_id: Mapped[UUID] = mapped_column(ForeignKey("bookings.id", ondelete="RESTRICT"), primary_key=True)
    night_date: Mapped[date] = mapped_column(Date, primary_key=True)
    rate: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    __table_args__ = (CheckConstraint("rate >= 0", name="nightly_rate_nonnegative"),)


class BookingServiceItem(Base):
    __tablename__ = "booking_service_items"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    booking_id: Mapped[UUID] = mapped_column(ForeignKey("bookings.id", ondelete="RESTRICT"))
    service_id: Mapped[UUID] = mapped_column(ForeignKey("additional_services.id", ondelete="RESTRICT"))
    service_type_snapshot: Mapped[str] = mapped_column(String(20))
    service_description_snapshot: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price_snapshot: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    line_total: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    __table_args__ = (
        CheckConstraint("quantity > 0", name="service_item_quantity_positive"),
        CheckConstraint("unit_price_snapshot >= 0 AND line_total >= 0 AND line_total = quantity * unit_price_snapshot", name="service_item_price_check"),
        CheckConstraint("service_type_snapshot IN ('meals', 'transfer', 'spa')", name="service_item_type_check"),
        Index("ix_booking_service_items_booking", "booking_id"), Index("ix_booking_service_items_service", "service_id"),
    )


class LoyaltyTransaction(Base):
    __tablename__ = "loyalty_transactions"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    booking_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), unique=True)
    customer_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    points: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        ForeignKeyConstraint(["booking_id", "customer_id"], ["bookings.id", "bookings.customer_id"], ondelete="RESTRICT", name="loyalty_booking_customer_fk"),
        CheckConstraint("points >= 0", name="loyalty_points_nonnegative"), Index("ix_loyalty_customer_created", "customer_id", "created_at"),
    )


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    recipient_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    event_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True))
    message: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (UniqueConstraint("event_id", "recipient_id", name="notifications_event_recipient_uq"), Index("ix_notifications_recipient_created", "recipient_id", text("created_at DESC")))
