from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session

from app.infrastructure.models import AdditionalService, Amenity, Booking, Room, RoomAmenity, RoomCategory


class CatalogRepository:
    def __init__(self, session: Session):
        self.session = session

    def rooms(self, filters, page: int, page_size: int):
        conditions = [Room.is_active.is_(True)]
        if filters.min_price is not None:
            conditions.append(RoomCategory.base_nightly_rate >= filters.min_price)
        if filters.max_price is not None:
            conditions.append(RoomCategory.base_nightly_rate <= filters.max_price)
        if filters.capacity is not None:
            conditions.append(Room.capacity >= filters.capacity)
        for amenity_id in set(filters.amenity_ids):
            conditions.append(exists(select(1).where(RoomAmenity.room_id == Room.id, RoomAmenity.amenity_id == amenity_id)))
        if filters.check_in is not None:
            conditions.append(~exists(select(1).where(
                Booking.room_id == Room.id,
                Booking.status.in_(("Pending", "Confirmed", "CheckedIn")),
                Booking.check_in < filters.check_out,
                Booking.check_out > filters.check_in,
            )))
        base = select(Room, RoomCategory).join(RoomCategory, Room.category_id == RoomCategory.id).where(*conditions)
        total = self.session.scalar(select(func.count()).select_from(base.subquery()))
        offset = (page - 1) * page_size
        if offset >= total:
            return [], total
        rows = self.session.execute(base.order_by(Room.number, Room.id).offset(offset).limit(page_size)).all()
        return self._room_items(rows), total

    def room(self, room_id):
        row = self.session.execute(select(Room, RoomCategory).join(RoomCategory, Room.category_id == RoomCategory.id).where(Room.id == room_id, Room.is_active.is_(True))).first()
        return self._room_items([row])[0] if row else None

    def _room_items(self, rows):
        ids = [room.id for room, _ in rows]
        amenities = {room_id: [] for room_id in ids}
        if ids:
            query = (select(RoomAmenity.room_id, Amenity).join(Amenity, RoomAmenity.amenity_id == Amenity.id)
                     .where(RoomAmenity.room_id.in_(ids)).order_by(Amenity.name, Amenity.id))
            for room_id, amenity in self.session.execute(query):
                amenities[room_id].append(amenity)
        return [{"id": room.id, "number": room.number, "category": category, "capacity": room.capacity,
                 "description": room.description, "photo_references": room.photo_references,
                 "amenities": amenities[room.id], "is_active": room.is_active} for room, category in rows]

    def categories(self, page, page_size):
        return self._list(RoomCategory, page, page_size, RoomCategory.name, RoomCategory.id)

    def amenities(self, page, page_size):
        return self._list(Amenity, page, page_size, Amenity.name, Amenity.id)

    def services(self, page, page_size):
        return self._list(AdditionalService, page, page_size, AdditionalService.description, AdditionalService.id, active_only=True)

    def _list(self, model, page, page_size, *order, active_only=False):
        query = select(model)
        if active_only:
            query = query.where(model.is_active.is_(True))
        total = self.session.scalar(select(func.count()).select_from(query.subquery()))
        offset = (page - 1) * page_size
        if offset >= total:
            return [], total
        items = self.session.scalars(query.order_by(*order).offset(offset).limit(page_size)).all()
        return items, total
