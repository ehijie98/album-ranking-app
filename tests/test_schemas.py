import pytest
from pydantic import ValidationError
from schemas import ComparisonResponse


def test_comparison_response_rejects_invalid_status():
    with pytest.raises(ValidationError):
        ComparisonResponse(
            status="done",
            album_a="album-1",
            album_b="album-2"
        )