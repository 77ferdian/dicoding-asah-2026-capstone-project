"""Fixture bersama untuk test suite."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

MODELS = Path(__file__).resolve().parent.parent / "models"


@pytest.fixture(scope="module")
def client():
    from api.main import app

    with pytest.MonkeyPatch.context() as mp:
        # Set string kosong agar nilai dari .env (jika ada) tidak mengaktifkan auth saat test default
        mp.setenv("API_KEY", "")
        with TestClient(app) as c:  # `with` agar lifespan (load model) jalan
            yield c
