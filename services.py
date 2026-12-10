from sqlalchemy.ext.asyncio import AsyncSession
from models import RankingSession
from typing import Literal
from uuid import UUID
from repositories import get_ranking_choices, build_choice_log
from ranking import next_step


async def get_ranking_progress(
    db_session: AsyncSession, session_id: UUID
) -> tuple[Literal["compare"], str, str] | tuple[Literal["done"], list[str]]:
    ranking_session = await db_session.get(RankingSession, session_id)
    if ranking_session is None:
        raise ValueError("Ranking session not found")

    ranking_choices = await get_ranking_choices(db_session, session_id)
    choice_log = build_choice_log(ranking_choices)
    return next_step(ranking_session.album_ids, choice_log)
