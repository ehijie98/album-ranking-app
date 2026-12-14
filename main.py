from fastapi import FastAPI, HTTPException, Depends
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from schemas import (
    Choice,
    RankingRequest,
    ComparisonResponse,
    RankingCompleteResponse,
    ArtistResponse,
    AlbumResponse,
    CreateRankingRequest,
    RankingSessionResponse,
)
from uuid import UUID
from ranking import next_step
from repositories import create_ranking_session
from services import (
    get_ranking_progress,
    record_ranking_choice,
    RankingSessionNotFoundError,
    InvalidWinnerError,
    DuplicateComparisonError,
    RankingCompletedError,
    UnexpectedComparisonError,
)

import musicbrainz

app = FastAPI()

CHOICE_ERROR_STATUS_CODES = {
    RankingSessionNotFoundError: 404,
    InvalidWinnerError: 422,
    DuplicateComparisonError: 409,
    RankingCompletedError: 409,
    UnexpectedComparisonError: 409,
}


@app.get("/health")
def return_health():
    return {"status": "ok"}


@app.get("/artists/search", response_model=list[ArtistResponse])
async def search_artists_endpoint(name: str):
    async with AsyncClient() as client:
        artists = await musicbrainz.search_artists(name, client)
    return artists


@app.get("/artists/{artist_id}/albums", response_model=list[AlbumResponse])
async def get_artist_albums_endpoint(artist_id: str):
    async with AsyncClient() as client:
        albums = await musicbrainz.get_artist_albums(artist_id, client)
    return albums


@app.post("/ranking/next", response_model=ComparisonResponse | RankingCompleteResponse)
async def post_ranking_comparison(
    request: RankingRequest,
):
    album_ids = request.album_ids
    choices = {}
    for choice in request.choices:
        pair = frozenset((choice.album_a, choice.album_b))
        if pair in choices:
            raise HTTPException(
                status_code=400, detail="duplicate recorded comparisons"
            )
        choices[pair] = choice.winner
        if choice.winner not in pair:
            raise HTTPException(
                status_code=400, detail="winner must be one of the compared albums"
            )

    try:
        result = next_step(album_ids, choices)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    if result[0] == "compare":
        status, album_a, album_b = result
        return {"status": status, "album_a": album_a, "album_b": album_b}
    status, ranking = result
    return {"status": status, "ranking": ranking}


@app.post("/rankings", status_code=201, response_model=RankingSessionResponse)
async def create_ranking(
    request: CreateRankingRequest, db_session: AsyncSession = Depends(get_db)
):
    if not request.artist_id.strip():
        raise HTTPException(status_code=422, detail="artist_id must not be empty")

    if not request.album_ids:
        raise HTTPException(status_code=422, detail="album_ids must not be empty")

    if len(request.album_ids) != len(set(request.album_ids)):
        raise HTTPException(status_code=422, detail="album_ids must be unique")

    ranking_session = await create_ranking_session(
        request.artist_id, request.album_ids, db_session
    )

    return {
        "id": ranking_session.id,
        "artist_id": ranking_session.artist_id,
        "album_ids": ranking_session.album_ids,
    }


@app.get(
    "/rankings/{session_id}/next",
    response_model=ComparisonResponse | RankingCompleteResponse,
)
async def get_ranking(session_id: UUID, db_session: AsyncSession = Depends(get_db)):
    try:
        progress = await get_ranking_progress(db_session, session_id)
    except RankingSessionNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if progress[0] == "compare":
        return {"status": "compare", "album_a": progress[1], "album_b": progress[2]}
    return {"status": "done", "ranking": progress[1]}


@app.post("/rankings/{session_id}/choices", status_code=201, response_model=Choice)
async def post_choices(
    request: Choice, session_id: UUID, db_session: AsyncSession = Depends(get_db)
):

    try:
        saved_choice = await record_ranking_choice(
            db_session, session_id, request.album_a, request.album_b, request.winner
        )
    except (
        RankingSessionNotFoundError,
        InvalidWinnerError,
        DuplicateComparisonError,
        RankingCompletedError,
        UnexpectedComparisonError,
    ) as exc:
        raise HTTPException(
            status_code=CHOICE_ERROR_STATUS_CODES[type(exc)], detail=str(exc)
        ) from exc

    return {
        "album_a": request.album_a,
        "album_b": request.album_b,
        "winner": request.winner,
    }
