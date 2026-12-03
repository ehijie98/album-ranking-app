import pytest
from httpx import ASGITransport, AsyncClient
import musicbrainz

from main import app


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

    async def fake_search_artists(name, client):
        assert name == "Radiohead"
        return [{"id": "artist-1", "name": "Radiohead", "disambiguation": ""}]

    monkeypatch.setattr(musicbrainz, "search_artists", fake_search_artists)

    async with make_client() as client:
        response = await client.get("/artists/search", params={"name": "Radiohead"})

    assert response.status_code == 200
    assert response.json() == [{"id": "artist-1", "name": "Radiohead", "disambiguation": ""}]
