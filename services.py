from sqlalchemy.ext.asyncio import AsyncSession
from models import RankingSession
from typing import Literal
from uuid import UUID
from repositories import get_ranking_choices, build_choice_log
from ranking import next_step
from schemas import Choice


async def get_ranking_progress(
    db_session: AsyncSession, session_id: UUID
) -> tuple[Literal["compare"], str, str] | tuple[Literal["done"], list[str]]:
    ranking_session = await db_session.get(RankingSession, session_id)
    if ranking_session is None:
        raise ValueError("ranking session not found")

    ranking_choices = await get_ranking_choices(db_session, session_id)
    choice_log = build_choice_log(ranking_choices)
    return next_step(ranking_session.album_ids, choice_log)


async def request_validation(
    db_session: AsyncSession, session_id: UUID, request: Choice
):
    if request.winner not in (request.album_a, request.album_b):
        raise HTTPException(
            status_code=422,
            detail="winner must be one of the compared albums",
        )

    ranking_choices = await get_ranking_choices(db_session, session_id)
    choice_log = build_choice_log(ranking_choices)
    if frozenset((request.album_a, request.album_b)) in choice_log:
        raise HTTPException(status_code=409, detail="duplicate album comparison")

    progress = await get_ranking_progress(db_session, session_id)
    if progress[0] == "done":
        raise HTTPException(
            status_code=409, detail="unnecessary album comparison for completed ranking"
        )

    if {progress[1], progress[2]} != {request.album_a, request.album_b}:
        raise HTTPException(status_code=409, detail="unexpected next album comparison")
