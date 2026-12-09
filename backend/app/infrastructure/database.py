from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings


def create_session_factory(database_url: str = "") -> sessionmaker:
    url = database_url or settings.database_url
    if not url:
        raise ValueError("DATABASE_URL is required")
    if not url.startswith("postgresql+psycopg://"):
        raise ValueError("DATABASE_URL must use PostgreSQL with psycopg")
    engine = create_engine(url, isolation_level="READ COMMITTED", pool_pre_ping=True)
    return sessionmaker(bind=engine, expire_on_commit=False)
