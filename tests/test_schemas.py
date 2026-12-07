import pytest
from pydantic import ValidationError
from schemas import ComparisonResponse, RankingCompleteResponse


def test_comparison_response_rejects_invalid_status():
    with pytest.raises(ValidationError):
        ComparisonResponse(
            status="done",
            album_a="album-1",
            album_b="album-2"
        )

def test_completed_response_rejects_invalid_status():
    with pytest.raises(ValidationError):
        RankingCompleteResponse(
            status="compare",
            ranking=["album-1", "album-2"]
        )