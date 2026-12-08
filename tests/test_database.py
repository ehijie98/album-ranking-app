import pytest
from models import RankingSession


@pytest.mark.asyncio
async def test_create_and_retrieve_ranking_session(db_session):
    artist_id = "artist-1"
    album_ids = ["album-1", "album-2", "album-3"]

    ranking_session = RankingSession(
        artist_id=artist_id,
        album_ids=album_ids,
    )

    db_session.add(ranking_session)
    await db_session.commit()
    session_id = ranking_session.album_id
    db_session.expunge_all()
    retrieved_session = await db_session.get(RankingSession, session_id)

    assert retrieved_session is not None
    assert retrieved_session.artist_id == artist_id
    assert retrieved_session.album_ids == album_ids
