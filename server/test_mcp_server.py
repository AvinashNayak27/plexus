from unittest.mock import AsyncMock, patch
from uuid import uuid4

import asyncio
import json
import pytest
from starlette.testclient import TestClient

from config import Settings
from main import app
from provisioning import UserProfile


@pytest.fixture
def client():
    return TestClient(app)


_MCP_AUTH_ERROR = (
    "Missing or invalid API key. Provide ?apiKey=plx_... "
    "or Authorization: Bearer plx_..."
)


def test_mcp_requires_api_key(client):
    response = client.get("/mcp")
    assert response.status_code == 401
    assert response.json()["detail"] == _MCP_AUTH_ERROR


def test_mcp_rejects_invalid_api_key_query_param(client):
    with patch("mcp_server.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=None)):
        response = client.get("/mcp?apiKey=plx_invalid")

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or revoked API key"


def test_mcp_rejects_invalid_api_key_bearer_header(client):
    with patch("mcp_server.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=None)):
        response = client.get(
            "/mcp",
            headers={"Authorization": "Bearer plx_invalid"},
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid or revoked API key"


def test_extract_api_key_from_query_param():
    from mcp_server import _extract_api_key

    scope = {"query_string": b"apiKey=plx_from_query", "headers": []}
    assert _extract_api_key(scope) == "plx_from_query"


def test_extract_api_key_from_bearer_header():
    from mcp_server import _extract_api_key

    scope = {
        "query_string": b"",
        "headers": [(b"authorization", b"Bearer plx_from_header")],
    }
    assert _extract_api_key(scope) == "plx_from_header"


def test_extract_api_key_prefers_query_param_over_header():
    from mcp_server import _extract_api_key

    scope = {
        "query_string": b"apiKey=plx_from_query",
        "headers": [(b"authorization", b"Bearer plx_from_header")],
    }
    assert _extract_api_key(scope) == "plx_from_query"


def test_create_mcp_url_requires_jwt(client):
    response = client.post("/api-keys/mcp-url")
    assert response.status_code == 401


def test_create_mcp_url_returns_connection_url(client):
    user_id = uuid4()
    key_id = uuid4()
    secret = "plx_test_secret_value"
    created = type(
        "Created",
        (),
        {
            "record": type(
                "Record",
                (),
                {"id": key_id},
            )(),
            "secret": secret,
        },
    )()

    jwt_user = type(
        "User",
        (),
        {
            "id": user_id,
            "email": "user@example.com",
            "auth_method": __import__("auth").AuthMethod.JWT,
        },
    )()

    async def jwt_auth_override():
        return jwt_user

    from auth import get_current_user
    from config import get_settings

    app.dependency_overrides[get_current_user] = jwt_auth_override
    app.dependency_overrides[get_settings] = lambda: Settings(
        PUBLIC_SERVER_URL="https://plexus-server.vercel.app",
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-role",
    )
    try:
        with patch("main.ApiKeyStore.create", new=AsyncMock(return_value=created)):
            response = client.post("/api-keys/mcp-url")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["url"] == f"https://plexus-server.vercel.app/mcp?apiKey={secret}"
    assert payload["secret"] == secret
    assert payload["key_id"] == str(key_id)


def _mcp_profile() -> UserProfile:
    user_id = uuid4()
    dataset_id = uuid4()
    return UserProfile(
        id=user_id,
        email="user@example.com",
        display_name=None,
        cognee_dataset_id=dataset_id,
        cognee_dataset_name=f"plexus_{str(user_id).replace('-', '')}",
    )


def test_mcp_forget_requires_data_id_or_memory_only():
    from mcp_server import forget

    profile = _mcp_profile()
    with patch("mcp_server.get_settings") as mock_settings:
        mock_settings.return_value = Settings(
            COGNEE_API_KEY="test",
            COGNEE_SERVICE_URL="https://cognee.example",
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role",
        )
        with patch("mcp_server._require_mcp_profile", new=AsyncMock(return_value=profile)):
            with pytest.raises(ValueError, match="data_id"):
                asyncio.run(forget())


def test_mcp_forget_deletes_memory_by_data_id():
    from mcp_server import forget

    profile = _mcp_profile()
    data_id = str(uuid4())
    forget_result = {"deleted": True}

    with patch("mcp_server.get_settings") as mock_settings:
        mock_settings.return_value = Settings(
            COGNEE_API_KEY="test",
            COGNEE_SERVICE_URL="https://cognee.example",
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role",
        )
        with patch("mcp_server._require_mcp_profile", new=AsyncMock(return_value=profile)):
            with patch("mcp_server.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.forget = AsyncMock(return_value=forget_result)
                mock_ensure_client.return_value = mock_client
                payload = json.loads(asyncio.run(forget(data_id=data_id)))

    assert payload == {"status": "completed", "result": forget_result}
    mock_client.forget.assert_awaited_once_with(
        dataset_id=str(profile.cognee_dataset_id),
        data_id=data_id,
        memory_only=False,
    )


def test_mcp_improve_enriches_dataset():
    from mcp_server import improve

    profile = _mcp_profile()
    improve_result = {"status": "queued"}

    with patch("mcp_server.get_settings") as mock_settings:
        mock_settings.return_value = Settings(
            COGNEE_API_KEY="test",
            COGNEE_SERVICE_URL="https://cognee.example",
            SUPABASE_URL="https://example.supabase.co",
            SUPABASE_SERVICE_ROLE_KEY="service-role",
        )
        with patch("mcp_server._require_mcp_profile", new=AsyncMock(return_value=profile)):
            with patch("mcp_server.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.improve = AsyncMock(return_value=improve_result)
                mock_ensure_client.return_value = mock_client
                payload = json.loads(asyncio.run(improve()))

    assert payload == {"status": "completed", "result": improve_result}
    mock_client.improve.assert_awaited_once_with(
        dataset_name=profile.cognee_dataset_name,
        dataset_id=str(profile.cognee_dataset_id),
        run_in_background=True,
    )
