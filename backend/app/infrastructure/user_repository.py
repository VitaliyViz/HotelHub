from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.infrastructure.models import User


class DuplicateEmail(Exception):
    pass


class UserRepository:
    def __init__(self, session: Session):
        self.session = session

    def by_email(self, email: str) -> User | None:
        return self.session.scalar(select(User).where(func.lower(User.email) == email.lower()))

    def by_id(self, user_id: UUID) -> User | None:
        return self.session.get(User, user_id)

    def create_customer(self, name: str, email: str, password_hash: str) -> User:
        user = User(id=uuid4(), name=name, email=email, password_hash=password_hash, role="Customer", created_at=datetime.now(timezone.utc))
        self.session.add(user)
        try:
            self.session.commit()
        except IntegrityError as exc:
            self.session.rollback()
            if getattr(exc.orig, "sqlstate", None) == "23505" and getattr(exc.orig.diag, "constraint_name", None) == "users_email_lower_uq":
                raise DuplicateEmail from exc
            raise
        self.session.refresh(user)
        return user
