"""SQLAlchemy declarative base and shared column types."""

from sqlalchemy import BigInteger, Integer
from sqlalchemy.orm import DeclarativeBase

# PostgreSQL uses BIGINT for all surrogate/foreign identifiers (matching the
# Alembic migrations). SQLite only auto-increments an ``INTEGER PRIMARY KEY``,
# so use a SQLite variant to keep lightweight test databases working.
BigInt = BigInteger().with_variant(Integer, "sqlite")


class Base(DeclarativeBase):
    pass
