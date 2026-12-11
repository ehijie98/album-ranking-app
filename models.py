from uuid import UUID, uuid4

from sqlalchemy import Uuid, String, ForeignKey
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

    artist_id: Mapped[str] = mapped_column(nullable=False)

    album_ids: Mapped[list[str]] = mapped_column(ARRAY(String), nullable=False)


class RankingChoice(Base):
    __tablename__ = "ranking_choices"

    id: Mapped[int] = mapped_column(primary_key=True)

    session_id: Mapped[UUID] = mapped_column(
        ForeignKey("ranking_sessions.id"), nullable=False
    )

    album_a: Mapped[str] = mapped_column(nullable=False)

    album_b: Mapped[str] = mapped_column(nullable=False)

    winner: Mapped[str] = mapped_column(nullable=False)
