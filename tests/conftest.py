from contextlib import asynccontextmanager
from main import app
from database import get_db

import pytest
import pytest_asyncio

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
from sqlalchemy.pool import NullPool

from models import Base


TEST_DATABASE_URL = "postgresql+asyncpg:///album_ranking_test"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    poolclass=NullPool,
)

TestSession = async_sessionmaker(
    test_engine,
    expire_on_commit=False,
)


@asynccontextmanager
async def isolated_db_session():
    # Ensure we're using the test database and its tables exist
    async with test_engine.begin() as connection:
        result = await connection.execute(text("SELECT current_database()"))
        assert result.scalar_one() == "album_ranking_test"

        await connection.run_sync(Base.metadata.create_all)

    # Run database operations inside an outer transaction
    async with test_engine.connect() as connection:
        transaction = await connection.begin()

        try:
            async with TestSession(
                bind=connection,
                join_transaction_mode="create_savepoint",
            ) as session:
                yield session
        finally:
            await transaction.rollback()


@pytest_asyncio.fixture
async def db_session():
    async with isolated_db_session() as session:
        yield session


@pytest.fixture
def isolated_session_context():
    return isolated_db_session


@pytest.fixture
def database_engine():
    return test_engine


@pytest.fixture
def override_db(db_session):
    async def get_test_db():
        yield db_session

    app.dependency_overrides[get_db] = get_test_db

    try:
        yield
    finally:
        app.dependency_overrides.pop(get_db, None)
