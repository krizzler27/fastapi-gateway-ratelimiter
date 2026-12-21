from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import MetaData, create_engine, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from api_gateway.config import config

SCHEMA = "gateway"  # use "app" in the app server


class Base(DeclarativeBase):
    metadata = MetaData(schema=SCHEMA)


class Database:
    def __init__(self, database_url: str | None = None) -> None:
        self.engine = create_engine(
            database_url or config.DATABASE_URL,
            pool_size=5,
            max_overflow=5,
            pool_pre_ping=True,
            pool_recycle=1800,
            connect_args={
                "connect_timeout": 5,
                "options": "-c lock_timeout=15000 -c statement_timeout=30000",
            },
        )
        self._sessions = sessionmaker(bind=self.engine, expire_on_commit=False)

    def create_tables(self) -> None:
        with self.engine.begin() as conn:
            conn.execute(text("SELECT pg_advisory_xact_lock(727001)"))
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
            Base.metadata.create_all(bind=conn)

    @contextmanager
    def session(self) -> Iterator[Session]:
        """Commits on success, rolls back on error."""
        with self._sessions() as session, session.begin():
            yield session

    def dispose(self) -> None:
        self.engine.dispose()
