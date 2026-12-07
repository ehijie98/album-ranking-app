import pytest
from pydantic import ValidationError
from schemas import (
    ComparisonResponse,
    RankingCompleteResponse,
    ArtistResponse,
    AlbumResponse,
)


def test_comparison_response_rejects_invalid_status():
    with pytest.raises(ValidationError):
        ComparisonResponse(status="done", album_a="album-1", album_b="album-2")


def test_completed_response_rejects_invalid_status():
    with pytest.raises(ValidationError):
        RankingCompleteResponse(status="compare", ranking=["album-1", "album-2"])


def test_artist_search_response_rejects_invalid_structure():
    with pytest.raises(ValidationError):
        ArtistResponse(id=1, name="Radiohead", disambiguation="")


def test_album_search_response_rejects_invalid_structure():
    with pytest.raises(ValidationError):
        AlbumResponse(id=1, title="The Bends", release_date="1995-03-13")
