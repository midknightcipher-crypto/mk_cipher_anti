from collections.abc import Generator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from app.db.session import get_db
from app.main import create_app


@pytest.fixture
def fake_db() -> MagicMock:
    return MagicMock()


@pytest.fixture
def client(fake_db: MagicMock) -> Generator[TestClient, None, None]:
    app = create_app()

    def override_get_db() -> Generator[MagicMock, None, None]:
        yield fake_db

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
