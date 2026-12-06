import pytest
from fastapi.testclient import TestClient

from app.api.container import Container, set_container
from app.core.config import Settings
from app.core.db import Database
from app.data.providers.sample import SampleProvider


@pytest.fixture(scope="session")
def provider():
    return SampleProvider()


@pytest.fixture(scope="session")
def container(provider):
    c = Container(Settings(alert_interval_s=0), provider=provider, db=Database(":memory:"))
    set_container(c)
    return c


@pytest.fixture(scope="session")
def client(container):
    from app.main import app

    with TestClient(app) as tc:
        yield tc
