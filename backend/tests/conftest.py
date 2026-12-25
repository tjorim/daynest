import os
from collections.abc import Generator
from contextlib import asynccontextmanager

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app


@asynccontextmanager
async def _skip_lifespan(app):
    yield


# SQLite in memory by default. CI runs the tests on PostgreSQL, the production database, which enforces what SQLite
# lets pass: foreign keys, column lengths, time zones and the order of rows. Its schema is created once; a test's changes
# are rolled back.
POSTGRES_URL = os.environ.get("TEST_DATABASE_URL")


@pytest.fixture(scope="session")
def postgres_engine() -> Generator[Engine]:
    engine = create_engine(POSTGRES_URL or "")
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture()
def test_connection(request: pytest.FixtureRequest) -> Generator[Connection]:
    if POSTGRES_URL:
        engine = request.getfixturevalue("postgres_engine")
    else:
        engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        Base.metadata.create_all(bind=engine)
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture()
def db_session(test_connection: Connection) -> Generator[Session]:
    with Session(
        test_connection, autoflush=False, expire_on_commit=False, join_transaction_mode="create_savepoint"
    ) as session:
        yield session


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient]:
    def override_get_db() -> Generator[Session]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    original_lifespan_context = app.router.lifespan_context
    app.router.lifespan_context = _skip_lifespan
    try:
        with TestClient(app, base_url="http://localhost") as test_client:
            yield test_client
    finally:
        app.router.lifespan_context = original_lifespan_context
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def reset_general_rate_limiter():
    """Each test gets its own rate-limit budget, like a fresh worker."""
    app.state.limiter.reset()
    yield
    app.state.limiter.reset()
