from fastapi.testclient import TestClient

from jd_match import __version__
from jd_match.api import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": __version__}
