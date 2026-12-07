import pytest
from httpx import ASGITransport, AsyncClient
import musicbrainz
from ranking import next_step
from main import app


def make_client():
    transport = ASGITransport(app=app)

    return AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.asyncio
async def test_user_can_rank_artist_albums_from_search_to_completion(monkeypatch):

    async def fake_search_artists(name: str, client: AsyncClient) -> list[dict]:
        assert name == "Radiohead"
        return [
            {
                "id": "artist-1",
                "name": "Radiohead",
                "disambiguation": "",
            }
        ]

    async def fake_get_artist_albums(artist_id: str, client: AsyncClient) -> list[dict]:
        assert artist_id == "artist-1"
        return [
            {"id": "album-1", "title": "Pablo Honey", "release_date": "1993-02-22"},
            {"id": "album-2", "title": "The Bends", "release_date": "1995-03-13"},
            {"id": "album-3", "title": "Ok Computer", "release_date": "1997-05-28"},
        ]

    monkeypatch.setattr(musicbrainz, "search_artists", fake_search_artists)
    monkeypatch.setattr(musicbrainz, "get_artist_albums", fake_get_artist_albums)

    async with make_client() as client:
        # Search for artist Radiohead
        artist_response = await client.get(
            "/artists/search", params={"name": "Radiohead"}
        )
        assert artist_response.status_code == 200
        artists = artist_response.json()
        assert artists[0]["name"] == "Radiohead"

        # Search for Radiohead's albums
        artist_id = artists[0]["id"]
        album_response = await client.get(f"/artists/{artist_id}/albums")
        assert album_response.status_code == 200
        albums = album_response.json()
        album_ids = [album["id"] for album in albums]
        assert album_ids == ["album-1", "album-2", "album-3"]

        # Step 3: Define our preferred ranking
        expected_ranking = ["album-3", "album-1", "album-2"]

        preferences = {
            album_id: position for position, album_id in enumerate(expected_ranking)
        }

        choices = []

        # Step 4: Complete the ranking
        for _ in range(4):
            response = await client.post(
                "/ranking/next", json={"album_ids": album_ids, "choices": choices}
            )

            assert response.status_code == 200

            result = response.json()

            if result["status"] == "done":
                assert result["ranking"] == expected_ranking
                break

            assert result["status"] == "compare"

            album_a = result["album_a"]
            album_b = result["album_b"]

            #  Validating algorithm cycles through algorithm correctly
            seen_pairs = set()
            pair = frozenset((album_a, album_b))
            assert pair not in seen_pairs
            seen_pairs.add(pair)

            winner = min((album_a, album_b), key=lambda album: preferences[album])

            choices.append({"album_a": album_a, "album_b": album_b, "winner": winner})

        else:
            pytest.fail("Ranking did not complete within 4 requests")

        