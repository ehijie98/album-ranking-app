import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from main import app
from models import RankingSession, RankingChoice
from uuid import UUID


def make_client():
    transport = ASGITransport(app=app)

    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_ranking_completes_from_session_creation_to_completion(
    override_db, db_session
):
    payload = {"artist_id": "artist-1", "album_ids": ["album-1", "album-2", "album-3"]}

    async with make_client() as client:
        response = await client.post("/rankings", json=payload)

        new_ranking = response.json()

        session_id = UUID(new_ranking["id"])

        assert response.status_code == 201
        assert new_ranking["artist_id"] == payload["artist_id"]
        assert new_ranking["album_ids"] == payload["album_ids"]

        db_session.expunge_all()

        saved_session = await db_session.get(RankingSession, session_id)

        assert saved_session is not None
        assert saved_session.id == session_id
        assert saved_session.artist_id == payload["artist_id"]
        assert saved_session.album_ids == payload["album_ids"]

        status = await client.get(f"/rankings/{session_id}/next")
        current_status = status.json()

        assert status.status_code == 200
        assert current_status["status"] == "compare"
        assert current_status["album_a"] == "album-2"
        assert current_status["album_b"] == "album-1"

        payload = {"album_a": "album-2", "album_b": "album-1", "winner": "album-2"}

        first_comparison = await client.post(
            f"/rankings/{session_id}/choices", json=payload
        )

        assert first_comparison.status_code == 201
        assert first_comparison.json() == payload

        db_session.expunge_all()

        first_comparison_result = await db_session.execute(
            select(RankingChoice).where(RankingChoice.session_id == session_id)
        )

        saved_choices = first_comparison_result.scalars().all()
        assert len(saved_choices) == 1
        first_saved_choice = saved_choices[0]
        first_choice_id = first_saved_choice.id

        assert first_saved_choice.album_a == payload["album_a"]
        assert first_saved_choice.album_b == payload["album_b"]
        assert first_saved_choice.winner == payload["winner"]
        assert first_saved_choice.session_id == session_id

        status = await client.get(f"/rankings/{session_id}/next")
        current_status = status.json()

        assert status.status_code == 200
        assert current_status["status"] == "compare"
        assert current_status["album_a"] == "album-3"
        assert current_status["album_b"] == "album-1"

        payload = {"album_a": "album-3", "album_b": "album-1", "winner": "album-1"}

        second_comparison = await client.post(
            f"/rankings/{session_id}/choices", json=payload
        )

        assert second_comparison.status_code == 201
        assert second_comparison.json() == payload

        db_session.expunge_all()

        second_comparison_result = await db_session.execute(
            select(RankingChoice).where(RankingChoice.session_id == session_id)
        )

        saved_choices = second_comparison_result.scalars().all()

        assert len(saved_choices) == 2

        assert first_choice_id in {choice.id for choice in saved_choices}

        second_saved_choice = next(
            choice
            for choice in saved_choices
            if choice.album_a == payload["album_a"]
            and choice.album_b == payload["album_b"]
        )

        assert second_saved_choice.winner == payload["winner"]
        assert second_saved_choice.session_id == session_id

        db_session.expunge_all()

        status = await client.get(f"/rankings/{session_id}/next")
        current_status = status.json()

        assert status.status_code == 200
        assert current_status["status"] == "done"
        assert current_status["ranking"] == ["album-2", "album-1", "album-3"]
