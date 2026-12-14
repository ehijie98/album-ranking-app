from fastapi import FastAPI, HTTPException, Depends
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from database import get_db
from models import RankingSession, RankingChoice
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
from repositories import create_ranking_session, get_ranking_choices, build_choice_log
from services import get_ranking_progress

import musicbrainz

app = FastAPI()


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
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    if progress[0] == "compare":
        return {"status": "compare", "album_a": progress[1], "album_b": progress[2]}
    return {"status": "done", "ranking": progress[1]}


@app.post("/rankings/{session_id}/choices", status_code=201, response_model=Choice)
async def post_choices(
    request: Choice, session_id: UUID, db_session: AsyncSession = Depends(get_db)
):

    ranking_session = await db_session.get(RankingSession, session_id)

    if ranking_session is None:
        raise HTTPException(
            status_code=404,
            detail="ranking session not found",
        )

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

    ranking_choice = RankingChoice(
        session_id=session_id,
        album_a=request.album_a,
        album_b=request.album_b,
        winner=request.winner,
    )

    db_session.add(ranking_choice)
    await db_session.commit()

    return request
