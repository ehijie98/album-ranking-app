import pytest
import musicbrainz
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from ranking import next_step
from main import app
from models import RankingSession, RankingChoice
from uuid import UUID, uuid4


def make_client():
    transport = ASGITransport(app=app)

    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_health_endpoint_returns_success():
    async with make_client() as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.asyncio
async def test_artist_search_returns_matching_artists(monkeypatch):

    async def fake_search_artists(name: str, client: AsyncClient) -> list[dict]:
        assert name == "Radiohead"
        return [{"id": "artist-1", "name": "Radiohead", "disambiguation": ""}]

    monkeypatch.setattr(musicbrainz, "search_artists", fake_search_artists)

    async with make_client() as client:
        response = await client.get("/artists/search", params={"name": "Radiohead"})

    assert response.status_code == 200
    assert response.json() == [
        {"id": "artist-1", "name": "Radiohead", "disambiguation": ""}
    ]


@pytest.mark.asyncio
async def test_artist_album_search_returns_valid_albums(monkeypatch):

    async def fake_get_artist_albums(artist_id: str, client: AsyncClient) -> list[dict]:
        assert artist_id == "artist-1"
        return [
            {"id": "album-1", "title": "Pablo Honey", "release_date": "1993-02-22"},
            {"id": "album-2", "title": "The Bends", "release_date": "1995-03-13"},
            {"id": "album-3", "title": "Ok Computer", "release_date": "1997-05-28"},
        ]

    monkeypatch.setattr(musicbrainz, "get_artist_albums", fake_get_artist_albums)

    async with make_client() as client:
        response = await client.get("/artists/artist-1/albums")

    assert response.status_code == 200
    assert response.json() == [
        {"id": "album-1", "title": "Pablo Honey", "release_date": "1993-02-22"},
        {"id": "album-2", "title": "The Bends", "release_date": "1995-03-13"},
        {"id": "album-3", "title": "Ok Computer", "release_date": "1997-05-28"},
    ]


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_requests_first_comparison():

    payload = {"album_ids": ["album-1", "album-2"], "choices": []}

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 200
    assert response.json() == {
        "status": "compare",
        "album_a": "album-2",
        "album_b": "album-1",
    }


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_returns_completed_two_album_ranking():

    payload = {
        "album_ids": ["album-1", "album-2"],
        "choices": [{"album_a": "album-1", "album_b": "album-2", "winner": "album-2"}],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 200
    assert response.json() == {"status": "done", "ranking": ["album-2", "album-1"]}


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_returns_completed_three_album_ranking():

    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-1"},
            {"album_a": "album-1", "album_b": "album-3", "winner": "album-1"},
            {"album_a": "album-2", "album_b": "album-3", "winner": "album-3"},
        ],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 200
    assert response.json() == {
        "status": "done",
        "ranking": ["album-1", "album-3", "album-2"],
    }


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_choice_with_missing_winner():
    payload = {
        "album_ids": ["album-1", "album-2"],
        "choices": [{"album_a": "album-1", "album_b": "album-2"}],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_choice_with_missing_album_b():
    payload = {
        "album_ids": ["album-1", "album-2"],
        "choices": [{"album_a": "album-1", "winner": "album-1"}],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == ["body", "choices", 0, "album_b"]


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_winner_not_in_compared_pair():
    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [{"album_a": "album-1", "album_b": "album-2", "winner": "album-3"}],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "winner must be one of the compared albums"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_duplicate_album_ids():
    payload = {
        "album_ids": ["album-1", "album-2", "album-2"],
        "choices": [],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "album_ids must be unique"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_empty_album_ids():
    payload = {
        "album_ids": [],
        "choices": [],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "album_ids must not be empty"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_invalid_winner_in_unused_comparison():
    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [{"album_a": "album-1", "album_b": "album-3", "winner": "album-2"}],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "winner must be one of the compared albums"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_duplicate_recorded_comparison_with_same_winner():
    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"},
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"},
        ],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "duplicate recorded comparisons"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_reversed_duplicate_recorded_comparison_with_same_winner():
    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"},
            {"album_a": "album-2", "album_b": "album-1", "winner": "album-2"},
        ],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "duplicate recorded comparisons"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_rejects_duplicate_recorded_comparison_with_different_winner():
    payload = {
        "album_ids": ["album-1", "album-2", "album-3"],
        "choices": [
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"},
            {"album_a": "album-1", "album_b": "album-2", "winner": "album-1"},
        ],
    }

    async with make_client() as client:
        response = await client.post("/ranking/next", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "duplicate recorded comparisons"


@pytest.mark.asyncio
async def test_stateless_ranking_endpoint_declares_response_models():
    async with make_client() as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    ranking_response = schema["paths"]["/ranking/next"]["post"]["responses"]["200"]

    response_schema = ranking_response["content"]["application/json"]["schema"]

    assert response_schema["anyOf"] == [
        {"$ref": "#/components/schemas/ComparisonResponse"},
        {"$ref": "#/components/schemas/RankingCompleteResponse"},
    ]


@pytest.mark.asyncio
async def test_artist_search_declares_response_model():
    async with make_client() as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    response_schema = schema["paths"]["/artists/search"]["get"]["responses"]["200"][
        "content"
    ]["application/json"]["schema"]

    assert response_schema["type"] == "array"
    assert response_schema["items"]["$ref"] == ("#/components/schemas/ArtistResponse")


@pytest.mark.asyncio
async def test_album_search_declares_response_model():
    async with make_client() as client:
        response = await client.get("/openapi.json")

    assert response.status_code == 200

    schema = response.json()

    response_schema = schema["paths"]["/artists/{artist_id}/albums"]["get"][
        "responses"
    ]["200"]["content"]["application/json"]["schema"]

    assert response_schema["type"] == "array"
    assert response_schema["items"]["$ref"] == ("#/components/schemas/AlbumResponse")


@pytest.mark.asyncio
async def test_create_ranking_session_with_api(override_db, db_session):
    payload = {"artist_id": "artist-1", "album_ids": ["album-1", "album-2", "album-3"]}

    async with make_client() as client:
        response = await client.post("/rankings", json=payload)

    assert response.status_code == 201

    data = response.json()
    session_id = UUID(data["id"])

    assert data["artist_id"] == payload["artist_id"]
    assert data["album_ids"] == payload["album_ids"]

    db_session.expunge_all()

    saved_session = await db_session.get(RankingSession, session_id)

    assert saved_session is not None
    assert saved_session.artist_id == payload["artist_id"]
    assert saved_session.album_ids == payload["album_ids"]


@pytest.mark.asyncio
async def test_create_ranking_rejects_duplicate_album_ids(override_db, db_session):
    payload = {"artist_id": "artist-1", "album_ids": ["album-1", "album-2", "album-2"]}

    async with make_client() as client:
        response = await client.post("/rankings", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "album_ids must be unique"

    result = await db_session.execute(select(RankingSession))
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_create_ranking_rejects_empty_album_ids(override_db, db_session):
    payload = {"artist_id": "artist-1", "album_ids": []}

    async with make_client() as client:
        response = await client.post("/rankings", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "album_ids must not be empty"

    result = await db_session.execute(select(RankingSession))
    assert result.scalars().all() == []


@pytest.mark.asyncio
@pytest.mark.parametrize("artist_id", ["", "   "])
async def test_create_ranking_rejects_empty_artist_id(
    override_db, db_session, artist_id
):
    payload = {"artist_id": artist_id, "album_ids": ["album-1", "album-2", "album-3"]}

    async with make_client() as client:
        response = await client.post("/rankings", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "artist_id must not be empty"

    result = await db_session.execute(select(RankingSession))
    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_get_ranking_progress_with_api(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    async with make_client() as client:
        response = await client.get(f"/rankings/{session_id}/next")

    assert response.status_code == 200
    assert response.json() == {
        "status": "compare",
        "album_a": "album-2",
        "album_b": "album-1",
    }


@pytest.mark.asyncio
async def test_get_ranking_progress_with_api(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.flush()

    ranking_choice_one = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-2",
        album_b="album-1",
        winner="album-2",
    )

    ranking_choice_two = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-3",
        album_b="album-1",
        winner="album-1",
    )

    db_session.add_all([ranking_choice_one, ranking_choice_two])
    await db_session.commit()

    session_id = ranking_session.id

    async with make_client() as client:
        response = await client.get(f"/rankings/{session_id}/next")

    assert response.status_code == 200
    assert response.json() == {
        "status": "done",
        "ranking": ["album-2", "album-1", "album-3"],
    }


@pytest.mark.asyncio
async def test_get_ranking_progress_handles_nonexistent_session(override_db):
    nonexistent_session_id = uuid4()

    async with make_client() as client:
        response = await client.get(f"/rankings/{nonexistent_session_id}/next")

    assert response.status_code == 404
    assert response.json()["detail"] == "ranking session not found"


@pytest.mark.asyncio
async def test_get_ranking_progress_handles_invalid_session(override_db):
    async with make_client() as client:
        response = await client.get(f"/rankings/invalid_session_id/next")

    assert response.status_code == 422


@pytest.mark.asyncio
async def test_save_comparison_to_session(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    payload = {"album_a": "album-2", "album_b": "album-1", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 201
    assert response.json() == payload

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    saved_choices = result.scalars().all()
    assert len(saved_choices) == 1
    saved_choice = saved_choices[0]

    assert saved_choice.album_a == payload["album_a"]
    assert saved_choice.album_b == payload["album_b"]
    assert saved_choice.winner == payload["winner"]
    assert saved_choice.session_id == session_id


@pytest.mark.asyncio
async def test_post_choices_handles_nonexistent_session(override_db, db_session):
    nonexistent_session_id = uuid4()

    payload = {"album_a": "album-2", "album_b": "album-1", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(
            f"/rankings/{nonexistent_session_id}/choices", json=payload
        )

    assert response.status_code == 404
    assert response.json()["detail"] == "ranking session not found"

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == nonexistent_session_id)
    )

    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_post_choices_handles_invalid_winner(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    payload = {"album_a": "album-2", "album_b": "album-1", "winner": "album-3"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 422
    assert response.json()["detail"] == "winner must be one of the compared albums"

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_post_choices_handles_unexpected_comparison(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    payload = {"album_a": "album-3", "album_b": "album-1", "winner": "album-3"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "unexpected next album comparison"

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    assert result.scalars().all() == []


@pytest.mark.asyncio
async def test_post_choices_handles_extra_comparison_for_completed_ranking(
    override_db, db_session
):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.flush()

    ranking_choice_one = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-2",
        album_b="album-1",
        winner="album-2",
    )

    ranking_choice_two = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-3",
        album_b="album-1",
        winner="album-1",
    )

    db_session.add_all([ranking_choice_one, ranking_choice_two])
    await db_session.commit()

    session_id = ranking_session.id
    payload = {"album_a": "album-3", "album_b": "album-2", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 409
    assert (
        response.json()["detail"]
        == "unnecessary album comparison for completed ranking"
    )

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    saved_choices = result.scalars().all()

    assert len(saved_choices) == 2
    assert {choice.id for choice in saved_choices} == {
        ranking_choice_one.id,
        ranking_choice_two.id,
    }


@pytest.mark.asyncio
async def test_post_choices_handles_duplicate_comparison(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.flush()

    ranking_choice = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-2",
        album_b="album-1",
        winner="album-2",
    )

    db_session.add(ranking_choice)
    await db_session.commit()

    session_id = ranking_session.id
    payload = {"album_a": "album-2", "album_b": "album-1", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "duplicate album comparison"

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    saved_choices = result.scalars().all()

    assert len(saved_choices) == 1
    assert saved_choices[0].id == ranking_choice.id


@pytest.mark.asyncio
async def test_post_choices_handles_reversed_order_comparisons(override_db, db_session):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.commit()

    session_id = ranking_session.id

    payload = {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 201
    assert response.json() == payload

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    saved_choices = result.scalars().all()
    assert len(saved_choices) == 1
    saved_choice = saved_choices[0]

    assert saved_choice.album_a == payload["album_a"]
    assert saved_choice.album_b == payload["album_b"]
    assert saved_choice.winner == payload["winner"]
    assert saved_choice.session_id == session_id


@pytest.mark.asyncio
async def test_post_choices_handles_reversed_duplicate_comparison(
    override_db, db_session
):
    ranking_session = RankingSession(
        artist_id="artist-1", album_ids=["album-1", "album-2", "album-3"]
    )

    db_session.add(ranking_session)
    await db_session.flush()

    ranking_choice = RankingChoice(
        session_id=ranking_session.id,
        album_a="album-2",
        album_b="album-1",
        winner="album-2",
    )

    db_session.add(ranking_choice)
    await db_session.commit()

    session_id = ranking_session.id
    payload = {"album_a": "album-1", "album_b": "album-2", "winner": "album-2"}

    async with make_client() as client:
        response = await client.post(f"/rankings/{session_id}/choices", json=payload)

    assert response.status_code == 409
    assert response.json()["detail"] == "duplicate album comparison"

    result = await db_session.execute(
        select(RankingChoice).where(RankingChoice.session_id == session_id)
    )

    saved_choices = result.scalars().all()

    assert len(saved_choices) == 1
    assert saved_choices[0].id == ranking_choice.id


@pytest.mark.asyncio
async def test_cors_allows_react_frontend_preflight():
    async with make_client() as client:
        response = await client.options(
            "/rankings",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
    assert "POST" in response.headers["access-control-allow-methods"]
    assert "content-type" in response.headers["access-control-allow-headers"].lower()


@pytest.mark.asyncio
async def test_cors_rejects_disallowed_origin():
    async with make_client() as client:
        response = await client.options(
            "/rankings",
            headers={
                "Origin": "http://localhost:3000",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.status_code == 400
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.asyncio
async def test_get_request_receives_correct_headers():
    async with make_client() as client:
        response = await client.get(
            "/health",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "content-type",
            },
        )

    assert response.json() == {"status": "ok"}
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"
