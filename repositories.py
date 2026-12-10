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
