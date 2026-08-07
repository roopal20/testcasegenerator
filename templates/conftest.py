"""Pytest fixtures for auto-generated API tests."""

import os

import httpx
import pytest


@pytest.fixture(scope="session")
def base_url() -> str:
    return os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")


@pytest.fixture(scope="session")
def api_client(base_url: str) -> httpx.Client:
    with httpx.Client(base_url=base_url, timeout=30.0) as client:
        yield client


@pytest.fixture(scope="session")
def auth_headers() -> dict[str, str]:
    """Override via TEST_AUTH_TOKEN env var for authenticated API tests."""
    token = os.getenv("TEST_AUTH_TOKEN", "")
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


@pytest.fixture
def valid_login_payload() -> dict[str, str]:
    return {
        "email": os.getenv("TEST_USER_EMAIL", "user@example.com"),
        "password": os.getenv("TEST_USER_PASSWORD", "ValidPass123"),
    }
