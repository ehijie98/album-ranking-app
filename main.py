from fastapi import FastAPI
from httpx import AsyncClient
from pydantic import BaseModel
from ranking import next_step

import musicbrainz

app = FastAPI()


class RankingRequest(BaseModel):
    album_ids: list[str]
    choices: list[dict]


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
    choices = (
        {
            frozenset(
                (request.choices[0]["album_a"], request.choices[0]["album_b"])
            ): request.choices[0]["winner"]
        }
        if request.choices
        else {}
    )
    result = next_step(album_ids, choices)
    if len(result) == 3:
        status, album_a, album_b = result
        return {"status": status, "album_a": album_a, "album_b": album_b}
    status, ranking = result
    return {"status": status, "ranking": ranking}
