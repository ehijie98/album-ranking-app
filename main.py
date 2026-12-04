from fastapi import FastAPI, HTTPException
from httpx import AsyncClient
from pydantic import BaseModel
from ranking import next_step

import musicbrainz

app = FastAPI()


class Choice(BaseModel):
    album_a: str
    album_b: str
    winner: str


class RankingRequest(BaseModel):
    album_ids: list[str]
    choices: list[Choice]


@app.get("/health")
def return_health():
    return {"status": "ok"}


@app.get("/artists/search")
async def search_artists_endpoint(name: str):
    async with AsyncClient() as client:
        artists = await musicbrainz.search_artists(name, client)
    return artists


@app.get("/artists/{artist_id}/albums")
async def get_artist_albums_endpoint(artist_id: str):
    async with AsyncClient() as client:
        albums = await musicbrainz.get_artist_albums(artist_id, client)
    return albums


@app.post("/ranking/next")
async def post_ranking_comparison(request: RankingRequest):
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
        raise HTTPException(status_code=400, detail=str(exc))

    if result[0] == "compare":
        status, album_a, album_b = result
        return {"status": status, "album_a": album_a, "album_b": album_b}
    status, ranking = result
    return {"status": status, "ranking": ranking}
