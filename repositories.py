from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Literal
from uuid import UUID
from models import RankingChoice, RankingSession
from ranking import next_step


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


async def get_ranking_progress(
    db_session: AsyncSession, session_id: UUID
) -> tuple[Literal["compare"], str, str] | tuple[Literal["done"], list[str]]:
    ranking_session = await db_session.get(RankingSession, session_id)
    if ranking_session is None: 
        raise ValueError("Ranking session not found")
        
    ranking_choices = await get_ranking_choices(db_session, session_id)
    choice_log = build_choice_log(ranking_choices)
    album_ids = ranking_session.album_ids
    return next_step(album_ids, choice_log)
    
