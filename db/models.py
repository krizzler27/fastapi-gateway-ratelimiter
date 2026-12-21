from db.db_engine import Base
from sqlalchemy.orm import mapped_column, Mapped
from sqlalchemy import DateTime
from datetime import datetime


class Analytics(Base):

    __tablename__ = "analytics"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    client_ip: Mapped[str] = mapped_column(nullable=False)
    path: Mapped[str] = mapped_column(nullable=False)
    method: Mapped[str] = mapped_column(nullable=False)
    status_code: Mapped[int] = mapped_column(nullable=False)
    event: Mapped[str] = mapped_column(nullable=False)
    latency_ms: Mapped[float] = mapped_column(nullable=False)
    created_at: Mapped[datetime] = mapped_column(default=datetime.now)
