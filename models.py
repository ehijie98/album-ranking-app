from uuid import UUID, uuid4

from sqlalchemy import Uuid, String
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class RankingSession(Base):
    __tablename__ = "ranking_sessions"

    id: Mapped[UUID] = mapped_column(
        Uuid,
        primary_key=True,
        default=uuid4,
    )

    artist_id: Mapped[str] = mapped_column(String, nullable=False)

    album_ids: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)
