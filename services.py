from sqlalchemy.ext.asyncio import AsyncSession
from models import RankingSession, RankingChoice
from typing import Literal
from uuid import UUID
from repositories import get_ranking_choices, build_choice_log, insert_ranking_choice
from ranking import next_step
from schemas import Choice


class RankingSessionNotFoundError(Exception):
    pass


class InvalidWinnerError(Exception):
    pass


class DuplicateComparisonError(Exception):
    pass


class RankingCompletedError(Exception):
    pass


class UnexpectedComparisonError(Exception):
    pass


async def get_ranking_progress(
    db_session: AsyncSession, session_id: UUID
) -> tuple[Literal["compare"], str, str] | tuple[Literal["done"], list[str]]:
    ranking_session = await db_session.get(RankingSession, session_id)
    if ranking_session is None:
        raise RankingSessionNotFoundError("ranking session not found")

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


async def record_ranking_choice(
    db_session: AsyncSession,
    session_id: UUID,
    album_a: str,
    album_b: str,
    winner: str,
) -> RankingChoice:

    ranking_session = await db_session.get(RankingSession, session_id)

    if ranking_session is None:
        raise RankingSessionNotFoundError("ranking session not found")

    if winner not in (album_a, album_b):
        raise InvalidWinnerError("winner must be one of the compared albums")

    ranking_choices = await get_ranking_choices(db_session, session_id)
    choice_log = build_choice_log(ranking_choices)
    if frozenset((album_a, album_b)) in choice_log:
        raise DuplicateComparisonError("duplicate album comparison")

    progress = next_step(ranking_session.album_ids, choice_log)
    if progress[0] == "done":
        raise RankingCompletedError(
            "unnecessary album comparison for completed ranking"
        )

    if {progress[1], progress[2]} != {album_a, album_b}:
        raise UnexpectedComparisonError("unexpected next album comparison")

    return await insert_ranking_choice(db_session, session_id, album_a, album_b, winner)
