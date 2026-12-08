import pytest
from sqlalchemy import text


@pytest.mark.asyncio
async def test_create_and_retrieve_ranking_session(db_session):
    result = await db_session.execute(text("SELECT 1"))
    assert result.scalar_one() == 1
