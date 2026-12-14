from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Literal
from uuid import UUID
from models import RankingChoice, RankingSession
from ranking import next_step
from schemas import CreateRankingRequest, Choice


async def get_ranking_choices(
    db_session: AsyncSession, session_id: UUID
) -> list[RankingChoice]:
    statement = select(RankingChoice).where(RankingChoice.session_id == session_id)

    result = await db_session.execute(statement)
    return list(result.scalars().all())


def build_choice_log(ranking_choices: list[RankingChoice]) -> dict[frozenset[str], str]:
    return {
        frozenset((choice.album_a, choice.album_b)): choice.winner
        for choice in ranking_choices
    }


async def create_ranking_session(
    artist_id: str, album_ids: list[str], db_session: AsyncSession
) -> RankingSession:
    ranking_session = RankingSession(artist_id=artist_id, album_ids=album_ids)

    db_session.add(ranking_session)
    await db_session.commit()

    return ranking_session


async def insert_ranking_choice(
    db_session: AsyncSession, session_id: UUID, album_a: str, album_b: str, winner: str
) -> RankingChoice:
    ranking_choice = RankingChoice(
        session_id=session_id,
        album_a=album_a,
        album_b=album_b,
        winner=winner,
    )

    db_session.add(ranking_choice)
    await db_session.commit()

    return ranking_choice
