from sqlalchemy import select
from models import RankingChoice


async def get_ranking_choices(db_session, session_id):
    statement = select(RankingChoice).where(RankingChoice.session_id == session_id)

    result = await db_session.execute(statement)
    return list(result.scalars().all())


def build_choice_log(ranking_choices):
    return {frozenset((choice.album_a, choice.album_b)): choice.winner for choice in ranking_choices}
