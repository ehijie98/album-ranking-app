from fastapi import FastAPI
from httpx import AsyncClient

import musicbrainz

app = FastAPI()


@app.get("/health")
def return_health():
    return {"status": "ok"}


@app.get("/artists/search")
async def search_artists_endpoint(name: str):
    async with AsyncClient() as client:
        artists = await musicbrainz.search_artists(name, client)

    return artists
