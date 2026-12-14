import pytest
from uuid import uuid4
from sqlalchemy import select
from models import RankingSession, RankingChoice
from repositories import get_ranking_choices, build_choice_log
from services import get_ranking_progress, RankingSessionNotFoundError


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
    session_id = ranking_session.id
    db_session.expunge_all()
    retrieved_session = await db_session.get(RankingSession, session_id)

    assert retrieved_session is not None
    assert retrieved_session.artist_id == artist_id
    assert retrieved_session.album_ids == album_ids


@pytest.mark.asyncio
async def test_committed_data_is_rolled_back(
    isolated_session_context,
    database_engine,
):
    session_id = uuid4()

    # Create and commit a record inside the isolated transaction
    async with isolated_session_context() as session:
        ranking_session = RankingSession(
            id=session_id,
            artist_id="artist-test",
            album_ids=["album-1", "album-2"],
        )

        session.add(ranking_session)
        await session.commit()

        session.expunge_all()

        retrieved = await session.get(RankingSession, session_id)
        assert retrieved is not None

    # The context manager has now rolled back the outer transaction

    async with database_engine.connect() as connection:
        result = await connection.execute(
            select(RankingSession.id).where(RankingSession.id == session_id)
        )

        assert result.scalar_one_or_none() is None


@pytest.mark.asyncio
async def test_save_and_retreive_ranking_choice(db_session):
    artist_id = "artist-1"
    album_ids = ["album-1", "album-2", "album-3"]

    ranking_session = RankingSession(
        artist_id=artist_id,
        album_ids=album_ids,
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    ranking_choice = RankingChoice(
        session_id=session_id, album_a="album-1", album_b="album-2", winner="album-1"
    )

    db_session.add(ranking_choice)
    await db_session.commit()
    ranking_choice_id = ranking_choice.id

    db_session.expunge_all()

    retrieved_choice = await db_session.get(RankingChoice, ranking_choice_id)
    assert retrieved_choice is not None
    assert retrieved_choice.session_id == session_id
    assert retrieved_choice.album_a == "album-1"
    assert retrieved_choice.album_b == "album-2"
    assert retrieved_choice.winner == "album-1"


@pytest.mark.asyncio
async def test_retrieve_all_choices_for_ranking_session(db_session):
    artist_id = "artist-1"
    album_ids = ["album-1", "album-2", "album-3"]

    first_ranking_session = RankingSession(
        artist_id=artist_id,
        album_ids=album_ids,
    )

    second_ranking_session = RankingSession(
        artist_id=artist_id,
        album_ids=album_ids,
    )

    second_session_id = second_ranking_session.id

    db_session.add_all([first_ranking_session, second_ranking_session])
    await db_session.commit()

    first_session_id = first_ranking_session.id
    second_session_id = second_ranking_session.id

    db_session.expunge_all()

    first_ranking_choice = RankingChoice(
        session_id=first_session_id,
        album_a="album-1",
        album_b="album-2",
        winner="album-1",
    )

    second_ranking_choice = RankingChoice(
        session_id=first_session_id,
        album_a="album-1",
        album_b="album-3",
        winner="album-1",
    )

    third_ranking_choice = RankingChoice(
        session_id=second_session_id,
        album_a="album-1",
        album_b="album-2",
        winner="album-1",
    )

    db_session.add_all(
        [first_ranking_choice, second_ranking_choice, third_ranking_choice]
    )

    await db_session.commit()

    retrieved_choices = await get_ranking_choices(db_session, first_session_id)
    assert len(retrieved_choices) == 2
    assert {choice.id for choice in retrieved_choices} == {
        first_ranking_choice.id,
        second_ranking_choice.id,
    }
    assert all(choice.session_id == first_session_id for choice in retrieved_choices)


def test_build_choice_log_converts_stored_choices():
    session_id = uuid4()

    ranking_choices = [
        RankingChoice(
            session_id=session_id,
            album_a="album-1",
            album_b="album-2",
            winner="album-1",
        ),
        RankingChoice(
            session_id=session_id,
            album_a="album-1",
            album_b="album-3",
            winner="album-1",
        ),
    ]

    result = build_choice_log(ranking_choices)

    assert result == {
        frozenset(("album-1", "album-2")): "album-1",
        frozenset(("album-1", "album-3")): "album-1",
    }


@pytest.mark.asyncio
async def test_resumes_ranking_from_saved_choices(db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    saved_choice = RankingChoice(
        session_id=session_id,
        album_a="album-2",
        album_b="album-1",
        winner="album-1",
    )

    db_session.add(saved_choice)
    await db_session.commit()

    db_session.expunge_all()

    result = await get_ranking_progress(
        db_session,
        session_id,
    )

    assert result == ("compare", "album-3", "album-2")


@pytest.mark.asyncio
async def test_ranking_completes_after_all_necessary_comparisons(db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    ranking_choice_one = RankingChoice(
        session_id=session_id,
        album_a="album-2",
        album_b="album-1",
        winner="album-2",
    )

    ranking_choice_two = RankingChoice(
        session_id=session_id,
        album_a="album-3",
        album_b="album-1",
        winner="album-1",
    )

    db_session.add_all([ranking_choice_one, ranking_choice_two])
    await db_session.commit()
    db_session.expunge_all()

    result = await get_ranking_progress(db_session, session_id)

    assert result == ("done", ["album-2", "album-1", "album-3"])


@pytest.mark.asyncio
async def test_get_ranking_progress_rejects_nonexistent_session(db_session):
    nonexistent_session_id = uuid4()

    with pytest.raises(RankingSessionNotFoundError, match="ranking session not found"):
        await get_ranking_progress(db_session, nonexistent_session_id)
