import pytest_asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker

from models import Base

TEST_DATABASE_URL = "postgresql+asyncpg:///album_ranking_test"

test_engine = create_async_engine(TEST_DATABASE_URL)

TestSession = async_sessionmaker(
    test_engine,
    expire_on_commit=False,
)


@pytest_asyncio.fixture
async def db_session():
    async with test_engine.connect() as connection:

        result = await connection.execute(
            text("SELECT current_database()")
        )

        assert result.scalar_one() == "album_ranking_test"

        transaction = await connection.begin_nested()

        try:
            await connection.run_sync(Base.metadata.create_all)

            async with TestSession(
                bind=connection,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            await transaction.rollback()
            await connection.rollback()
