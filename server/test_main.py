import json
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock, Mock, patch
from uuid import uuid4

from api_keys import API_KEY_PREFIX, generate_api_key, hash_api_key, is_api_key
from auth import AuthMethod, AuthenticatedUser, get_authenticated_user, verify_supabase_jwt
from config import Settings
from main import app

client = TestClient(app)


def test_health_is_public():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_memory_remember_requires_auth():
    response = client.post("/memory/remember", json={"content": "hello"})
    assert response.status_code == 401


def test_webhook_remember_requires_auth():
    response = client.post(
        "/webhook/remember/content",
        json={"appName": "my-app", "content": "hello"},
    )
    assert response.status_code == 401


def test_webhook_remember_rejects_jwt():
    jwt_user = AuthenticatedUser(
        id=uuid4(),
        email="user@example.com",
        auth_method=AuthMethod.JWT,
    )

    async def jwt_auth_override():
        return jwt_user

    app.dependency_overrides[get_authenticated_user] = jwt_auth_override
    try:
        response = client.post(
            "/webhook/remember/content",
            json={"appName": "my-app", "content": "hello"},
            headers={"Authorization": "Bearer fake-jwt"},
        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 403


def test_memory_recall_requires_auth():
    response = client.post("/memory/recall", json={"query": "hello"})
    assert response.status_code == 401


def test_memory_forget_requires_auth():
    response = client.post(
        "/memory/forget",
        json={"data_id": "a0dd39e4-3d29-57bb-b44f-cfee7d44fd6f"},
    )
    assert response.status_code == 401


def test_users_me_requires_auth():
    response = client.get("/users/me")
    assert response.status_code == 401


def test_verify_supabase_jwt_requires_supabase_url():
    settings = Settings(SUPABASE_URL="")
    with pytest.raises(HTTPException) as exc_info:
        verify_supabase_jwt("not-a-valid-token", settings)
    assert exc_info.value.status_code == 503


def test_verify_supabase_jwt_rejects_invalid_token():
    settings = Settings(
        SUPABASE_URL="https://example.supabase.co",
        SUPABASE_SERVICE_ROLE_KEY="service-role",
    )
    response = Mock(status_code=401)
    with pytest.raises(HTTPException) as exc_info:
        with patch("auth.httpx.get", return_value=response):
            verify_supabase_jwt("not-a-valid-token", settings)
    assert exc_info.value.status_code == 401


def test_api_keys_endpoints_require_jwt_auth():
    response = client.get("/api-keys")
    assert response.status_code == 401

    response = client.post("/api-keys", json={"name": "Test"})
    assert response.status_code == 401


def test_is_api_key_detects_prefix():
    secret, _, _ = generate_api_key()
    assert is_api_key(secret)
    assert not is_api_key("eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9")


def test_generate_api_key_hashes_consistently():
    secret, key_hash, key_prefix = generate_api_key()
    assert secret.startswith(API_KEY_PREFIX)
    assert key_hash == hash_api_key(secret)
    assert key_prefix.endswith("...")


def test_memory_remember_accepts_api_key():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    profile = type(
        "Profile",
        (),
        {
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.remember = AsyncMock(return_value={"ok": True})
                mock_ensure_client.return_value = mock_client
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        COGNEE_API_KEY="test",
                        COGNEE_SERVICE_URL="https://cognee.example",
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.post(
                        "/memory/remember",
                        json={"content": "hello"},
                        headers={"Authorization": f"Bearer {secret}"},
                    )

    assert response.status_code == 200
    assert response.json() == {"ok": True}


def test_memory_recall_accepts_api_key():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    profile = type(
        "Profile",
        (),
        {
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.recall = AsyncMock(return_value=[{"text": "hello"}])
                mock_ensure_client.return_value = mock_client
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        COGNEE_API_KEY="test",
                        COGNEE_SERVICE_URL="https://cognee.example",
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.post(
                        "/memory/recall",
                        json={"query": "hello"},
                        headers={"Authorization": f"Bearer {secret}"},
                    )

    assert response.status_code == 200
    assert response.json() == [{"text": "hello"}]


def test_webhook_remember_accepts_api_key():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    profile = type(
        "Profile",
        (),
        {
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.remember = AsyncMock(return_value={"ok": True})
                mock_ensure_client.return_value = mock_client
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        COGNEE_API_KEY="test",
                        COGNEE_SERVICE_URL="https://cognee.example",
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.post(
                        "/webhook/remember/content",
                        json={"appName": "slack-bot", "content": "hello from webhook"},
                        headers={"Authorization": f"Bearer {secret}"},
                    )

    assert response.status_code == 200
    assert response.json() == {"status": "completed", "message": "memory added successfully"}
    mock_client.remember.assert_awaited_once()
    remember_arg = mock_client.remember.await_args.args[0]
    assert json.loads(remember_arg) == {
        "appName": "slack-bot",
        "content": "hello from webhook",
    }


def test_webhook_remember_queues_url():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    job_id = uuid4()
    profile = type(
        "Profile",
        (),
        {
            "id": user_id,
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()
    job = type(
        "Job",
        (),
        {
            "id": job_id,
            "user_id": user_id,
            "url": "https://example.com/page",
            "app_name": "slack-bot",
            "dataset_name": "plexus_test",
            "status": "pending",
            "error": None,
            "attempts": 0,
            "created_at": __import__("datetime").datetime.now(__import__("datetime").UTC),
            "started_at": None,
            "completed_at": None,
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.RememberJobStore.enqueue", new=AsyncMock(return_value=job)):
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        COGNEE_API_KEY="test",
                        COGNEE_SERVICE_URL="https://cognee.example",
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.post(
                        "/webhook/remember/content",
                        json={"appName": "slack-bot", "content": "https://example.com/page"},
                        headers={"Authorization": f"Bearer {secret}"},
                    )

    assert response.status_code == 202
    payload = response.json()
    assert payload["status"] == "queued"
    assert payload["job"]["url"] == "https://example.com/page"


def test_list_remember_jobs_requires_auth():
    response = client.get("/memory/remember-jobs")
    assert response.status_code == 401


def test_list_remember_jobs_returns_active_jobs():
    user_id = uuid4()
    job_id = uuid4()
    profile = type(
        "Profile",
        (),
        {
            "id": user_id,
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()
    job = type(
        "Job",
        (),
        {
            "id": job_id,
            "user_id": user_id,
            "url": "https://example.com/page",
            "app_name": "slack-bot",
            "dataset_name": "plexus_test",
            "status": "processing",
            "error": None,
            "attempts": 1,
            "created_at": __import__("datetime").datetime.now(__import__("datetime").UTC),
            "started_at": __import__("datetime").datetime.now(__import__("datetime").UTC),
            "completed_at": None,
        },
    )()

    jwt_user = AuthenticatedUser(
        id=user_id,
        email="user@example.com",
        auth_method=AuthMethod.JWT,
    )

    async def jwt_auth_override():
        return jwt_user

    app.dependency_overrides[get_authenticated_user] = jwt_auth_override
    try:
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.RememberJobStore.list_active_for_user", new=AsyncMock(return_value=[job])):
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.get(
                        "/memory/remember-jobs",
                        headers={"Authorization": "Bearer fake-jwt"},
                    )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["id"] == str(job_id)
    assert payload[0]["status"] == "processing"
    assert payload[0]["url"] == "https://example.com/page"


def test_webhook_remember_file_requires_auth():
    response = client.post(
        "/webhook/remember/file",
        files={"file": ("notes.txt", b"hello world", "text/plain")},
    )
    assert response.status_code == 401


def test_webhook_remember_file_accepts_multipart_upload():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    profile = type(
        "Profile",
        (),
        {
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.ensure_cognee_client") as mock_ensure_client:
                mock_client = AsyncMock()
                mock_client.remember_file = AsyncMock(return_value={"ok": True})
                mock_ensure_client.return_value = mock_client
                with patch("main.get_settings") as mock_settings:
                    mock_settings.return_value = Settings(
                        COGNEE_API_KEY="test",
                        COGNEE_SERVICE_URL="https://cognee.example",
                        SUPABASE_URL="https://example.supabase.co",
                        SUPABASE_SERVICE_ROLE_KEY="service-role",
                    )
                    response = client.post(
                        "/webhook/remember/file",
                        files={
                            "file": ("notes.txt", b"hello world", "text/plain"),
                            "image": ("photo.png", b"fake-bytes", "image/png"),
                        },
                        headers={"Authorization": f"Bearer {secret}"},
                    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["uploaded"] == 1
    assert payload["uploads"][0]["filename"] == "notes.txt"
    mock_client.remember_file.assert_awaited_once()
    _, kwargs = mock_client.remember_file.await_args
    assert kwargs["filename"] == "notes.txt"
    assert kwargs["dataset_name"] == "plexus_test"


def test_webhook_remember_file_rejects_unsupported_content_type():
    user_id = uuid4()
    secret, _, _ = generate_api_key()
    profile = type(
        "Profile",
        (),
        {
            "cognee_dataset_id": uuid4(),
            "cognee_dataset_name": "plexus_test",
        },
    )()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=user_id)):
        with patch("main.ensure_user_profile", new=AsyncMock(return_value=profile)):
            with patch("main.get_settings") as mock_settings:
                mock_settings.return_value = Settings(
                    COGNEE_API_KEY="test",
                    COGNEE_SERVICE_URL="https://cognee.example",
                    SUPABASE_URL="https://example.supabase.co",
                    SUPABASE_SERVICE_ROLE_KEY="service-role",
                )
                response = client.post(
                    "/webhook/remember/file",
                    data="plain text body",
                    headers={
                        "Authorization": f"Bearer {secret}",
                        "Content-Type": "text/plain",
                    },
                )

    assert response.status_code == 415


def test_api_key_management_rejects_api_key_auth():
    secret, _, _ = generate_api_key()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=uuid4())):
        response = client.get("/api-keys", headers={"Authorization": f"Bearer {secret}"})

    assert response.status_code == 403


def test_regenerate_dataset_requires_auth():
    response = client.post("/memory/dataset/regenerate")
    assert response.status_code == 401


def test_regenerate_dataset_rejects_api_key():
    secret, _, _ = generate_api_key()

    with patch("auth.ApiKeyStore.resolve_user_id", new=AsyncMock(return_value=uuid4())):
        response = client.post(
            "/memory/dataset/regenerate",
            headers={"Authorization": f"Bearer {secret}"},
        )

    assert response.status_code == 403


def test_regenerate_dataset_returns_new_profile():
    user_id = uuid4()
    new_dataset_id = uuid4()
    jwt_user = AuthenticatedUser(
        id=user_id,
        email="user@example.com",
        auth_method=AuthMethod.JWT,
    )
    updated_profile = type(
        "Profile",
        (),
        {
            "id": user_id,
            "email": "user@example.com",
            "display_name": None,
            "cognee_dataset_id": new_dataset_id,
            "cognee_dataset_name": f"plexus_{str(user_id).replace('-', '')}_abcd1234",
        },
    )()

    async def jwt_auth_override():
        return jwt_user

    app.dependency_overrides[get_authenticated_user] = jwt_auth_override
    try:
        with patch("main.RememberJobStore.cancel_active_for_user", new=AsyncMock(return_value=0)):
            with patch(
                "main.regenerate_user_dataset",
                new=AsyncMock(return_value=updated_profile),
            ):
                with patch("main.get_cognee_client") as mock_get_client:
                    mock_client = AsyncMock()
                    mock_client.health_check = AsyncMock(return_value=True)
                    mock_get_client.return_value = mock_client
                    with patch("main.get_settings") as mock_settings:
                        mock_settings.return_value = Settings(
                            COGNEE_API_KEY="test",
                            COGNEE_SERVICE_URL="https://cognee.example",
                            SUPABASE_URL="https://example.supabase.co",
                            SUPABASE_SERVICE_ROLE_KEY="service-role",
                        )
                        response = client.post(
                            "/memory/dataset/regenerate",
                            headers={"Authorization": "Bearer fake-jwt"},
                        )
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 200
    payload = response.json()
    assert payload["dataset_id"] == str(new_dataset_id)
    assert payload["dataset_name"] == updated_profile.cognee_dataset_name
    assert payload["profile"]["cognee_dataset_id"] == str(new_dataset_id)
    assert payload["connected"] is True
