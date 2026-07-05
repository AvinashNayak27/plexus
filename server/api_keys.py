import hashlib
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID

import httpx
from fastapi import HTTPException, status

from config import Settings

API_KEY_PREFIX = "plx_"


@dataclass(frozen=True)
class ApiKeyRecord:
    id: UUID
    user_id: UUID
    name: str
    key_prefix: str
    created_at: datetime
    last_used_at: datetime | None
    revoked_at: datetime | None


@dataclass(frozen=True)
class CreatedApiKey:
    record: ApiKeyRecord
    secret: str


def is_api_key(token: str) -> bool:
    return token.startswith(API_KEY_PREFIX)


def hash_api_key(key: str) -> str:
    return hashlib.sha256(key.encode()).hexdigest()


def generate_api_key() -> tuple[str, str, str]:
    token = secrets.token_urlsafe(32)
    secret = f"{API_KEY_PREFIX}{token}"
    return secret, hash_api_key(secret), f"{secret[:12]}..."


class ApiKeyStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._root = settings.supabase_url.rstrip("/")
        self._url = f"{self._root}/rest/v1/api_keys"
        self._headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        }
        self._table_available: bool | None = None

    async def create(self, user_id: UUID, name: str) -> CreatedApiKey:
        secret, key_hash, key_prefix = generate_api_key()
        payload = {
            "user_id": str(user_id),
            "name": name,
            "key_prefix": key_prefix,
            "key_hash": key_hash,
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self._url,
                headers={**self._headers, "Prefer": "return=representation"},
                json=payload,
            )
            self._handle_table_error(response)
            response.raise_for_status()
            rows = response.json()
            if not rows:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Failed to create API key",
                )
            record = self._row_to_record(rows[0])
        return CreatedApiKey(record=record, secret=secret)

    async def list_for_user(self, user_id: UUID) -> list[ApiKeyRecord]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "user_id": f"eq.{user_id}",
                    "revoked_at": "is.null",
                    "select": "*",
                    "order": "created_at.desc",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            return [self._row_to_record(row) for row in response.json()]

    async def revoke(self, user_id: UUID, key_id: UUID) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.patch(
                self._url,
                headers={**self._headers, "Prefer": "return=minimal"},
                params={"id": f"eq.{key_id}", "user_id": f"eq.{user_id}"},
                json={"revoked_at": datetime.now(UTC).isoformat()},
            )
            self._handle_table_error(response)
            if response.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="API key not found",
                )
            response.raise_for_status()

    async def resolve_user_id(self, secret: str) -> UUID | None:
        key_hash = hash_api_key(secret)
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "key_hash": f"eq.{key_hash}",
                    "revoked_at": "is.null",
                    "select": "id,user_id",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            rows = response.json()
            if not rows:
                return None

            user_id = UUID(rows[0]["user_id"])
            key_id = rows[0]["id"]
            await client.patch(
                self._url,
                headers={**self._headers, "Prefer": "return=minimal"},
                params={"id": f"eq.{key_id}"},
                json={"last_used_at": datetime.now(UTC).isoformat()},
            )
            return user_id

    def _handle_table_error(self, response: httpx.Response) -> None:
        if response.status_code != 404:
            return
        body = response.json() if response.content else {}
        if body.get("code") == "PGRST205":
            self._table_available = False
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="API keys table is missing. Run supabase/migrations/002_api_keys.sql.",
            )

    @staticmethod
    def _row_to_record(row: dict) -> ApiKeyRecord:
        return ApiKeyRecord(
            id=UUID(row["id"]),
            user_id=UUID(row["user_id"]),
            name=row["name"],
            key_prefix=row["key_prefix"],
            created_at=_parse_dt(row["created_at"]),
            last_used_at=_parse_dt(row["last_used_at"]) if row.get("last_used_at") else None,
            revoked_at=_parse_dt(row["revoked_at"]) if row.get("revoked_at") else None,
        )


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
