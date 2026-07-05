import secrets
from dataclasses import dataclass
from uuid import UUID

import httpx
from fastapi import HTTPException, status

from auth import AuthenticatedUser
from config import Settings


@dataclass(frozen=True)
class UserProfile:
    id: UUID
    email: str | None
    display_name: str | None
    cognee_dataset_id: UUID | None
    cognee_dataset_name: str


def dataset_name_for_user(user_id: UUID) -> str:
    return f"plexus_{str(user_id).replace('-', '')}"


def regenerated_dataset_name_for_user(user_id: UUID) -> str:
    suffix = secrets.token_hex(4)
    return f"{dataset_name_for_user(user_id)}_{suffix}"


class SupabaseProfileStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._root = settings.supabase_url.rstrip("/")
        self._profiles_url = f"{self._root}/rest/v1/profiles"
        self._admin_user_url = f"{self._root}/auth/v1/admin/users"
        self._headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        }
        self._profiles_table_available: bool | None = None

    async def get_profile(self, user_id: UUID) -> UserProfile:
        profile = await self._get_profile_from_auth(user_id)
        if self._profiles_table_available is not False:
            table_profile = await self._get_profile_from_table(user_id)
            if table_profile is not None:
                return table_profile
        return profile

    async def update_dataset(
        self,
        user_id: UUID,
        dataset_id: UUID,
        dataset_name: str,
        email: str | None = None,
    ) -> UserProfile:
        profile = await self._update_auth_metadata(user_id, dataset_id, dataset_name)
        if self._profiles_table_available is not False:
            await self._sync_profile_table(user_id, dataset_id, dataset_name, email)
        return profile

    async def _get_profile_from_auth(self, user_id: UUID) -> UserProfile:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                f"{self._admin_user_url}/{user_id}",
                headers=self._headers,
            )
            if response.status_code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="User not found in Supabase Auth",
                )
            response.raise_for_status()
            user = response.json()

        meta = user.get("app_metadata") or {}
        dataset_id = meta.get("cognee_dataset_id")
        dataset_name = meta.get("cognee_dataset_name") or dataset_name_for_user(user_id)

        return UserProfile(
            id=user_id,
            email=user.get("email"),
            display_name=(user.get("user_metadata") or {}).get("full_name"),
            cognee_dataset_id=UUID(dataset_id) if dataset_id else None,
            cognee_dataset_name=dataset_name,
        )

    async def _get_profile_from_table(self, user_id: UUID) -> UserProfile | None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._profiles_url,
                headers={**self._headers, "Prefer": "return=representation"},
                params={"id": f"eq.{user_id}", "select": "*"},
            )

        if response.status_code == 404:
            body = response.json() if response.content else {}
            if body.get("code") == "PGRST205":
                self._profiles_table_available = False
                return None
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="Supabase profiles table is missing. Run supabase/migrations/001_profiles.sql.",
            )

        response.raise_for_status()
        self._profiles_table_available = True
        rows = response.json()
        if not rows:
            return None
        return self._row_to_profile(rows[0])

    async def _update_auth_metadata(
        self,
        user_id: UUID,
        dataset_id: UUID,
        dataset_name: str,
    ) -> UserProfile:
        profile = await self._get_profile_from_auth(user_id)

        async with httpx.AsyncClient(timeout=30.0) as client:
            current = await client.get(
                f"{self._admin_user_url}/{user_id}",
                headers=self._headers,
            )
            current.raise_for_status()
            existing_meta = current.json().get("app_metadata") or {}

            meta = {
                **existing_meta,
                "cognee_dataset_id": str(dataset_id),
                "cognee_dataset_name": dataset_name,
            }

            response = await client.put(
                f"{self._admin_user_url}/{user_id}",
                headers=self._headers,
                json={"app_metadata": meta},
            )
            response.raise_for_status()

        return UserProfile(
            id=user_id,
            email=profile.email,
            display_name=profile.display_name,
            cognee_dataset_id=dataset_id,
            cognee_dataset_name=dataset_name,
        )

    async def _sync_profile_table(
        self,
        user_id: UUID,
        dataset_id: UUID,
        dataset_name: str,
        email: str | None,
    ) -> None:
        payload = {
            "id": str(user_id),
            "email": email,
            "cognee_dataset_id": str(dataset_id),
            "cognee_dataset_name": dataset_name,
        }
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self._profiles_url,
                headers={**self._headers, "Prefer": "resolution=merge-duplicates,return=minimal"},
                json=payload,
            )
            if response.status_code == 404:
                body = response.json() if response.content else {}
                if body.get("code") == "PGRST205":
                    self._profiles_table_available = False
                    return
            if response.status_code in (200, 201, 204, 409):
                self._profiles_table_available = True
                return
            # Upsert via patch if row exists but post conflicted differently
            patch = await client.patch(
                self._profiles_url,
                headers={**self._headers, "Prefer": "return=minimal"},
                params={"id": f"eq.{user_id}"},
                json={
                    "cognee_dataset_id": str(dataset_id),
                    "cognee_dataset_name": dataset_name,
                    "email": email,
                },
            )
            if patch.status_code == 404:
                self._profiles_table_available = False
                return
            patch.raise_for_status()
            self._profiles_table_available = True

    @staticmethod
    def _row_to_profile(row: dict) -> UserProfile:
        dataset_id = row.get("cognee_dataset_id")
        return UserProfile(
            id=UUID(row["id"]),
            email=row.get("email"),
            display_name=row.get("display_name"),
            cognee_dataset_id=UUID(dataset_id) if dataset_id else None,
            cognee_dataset_name=row["cognee_dataset_name"],
        )


class CogneeDatasetProvisioner:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._base = f"{settings.cognee_url}/api/v1/datasets/"
        self._headers = {
            "X-Api-Key": settings.cognee_api_key,
            "Content-Type": "application/json",
        }

    async def create_or_get_dataset(self, name: str) -> UUID:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                self._base,
                headers=self._headers,
                json={"name": name},
            )
            if response.status_code >= 400:
                listed = await self._find_dataset_by_name(client, name)
                if listed:
                    return listed
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to create Cognee dataset: {response.text}",
                )
            data = response.json()
            return UUID(data["id"])

    async def _find_dataset_by_name(self, client: httpx.AsyncClient, name: str) -> UUID | None:
        response = await client.get(self._base, headers=self._headers)
        if response.status_code >= 400:
            return None
        for item in response.json():
            if item.get("name") == name:
                return UUID(item["id"])
        return None

    async def get_graph(self, dataset_id: UUID) -> dict:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self._settings.cognee_url}/api/v1/datasets/{dataset_id}/graph",
                headers=self._headers,
            )
            if response.status_code == 404:
                return {"nodes": [], "edges": []}
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to load graph: {response.text}",
                )
            return response.json()

    async def forget_data(self, dataset_id: UUID, data_id: UUID) -> dict:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self._settings.cognee_url}/api/v1/forget",
                headers=self._headers,
                json={
                    "datasetId": str(dataset_id),
                    "dataId": str(data_id),
                },
            )
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to forget memory: {response.text}",
                )
            return response.json()

    async def delete_dataset(self, dataset_id: UUID) -> None:
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.delete(
                f"{self._base}{dataset_id}",
                headers=self._headers,
            )
            if response.status_code in (404, 410):
                return
            if response.status_code >= 400:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=f"Failed to delete Cognee dataset: {response.text}",
                )

    async def list_data(self, dataset_id: UUID) -> list[dict]:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.get(
                f"{self._settings.cognee_url}/api/v1/datasets/{dataset_id}/data",
                headers=self._headers,
            )
            if response.status_code == 404:
                return []
            response.raise_for_status()
            items = response.json()
            if not isinstance(items, list):
                return []
            return [self._normalize_data_item(item) for item in items]

    @staticmethod
    def _normalize_data_item(item: dict) -> dict:
        return {
            "id": item.get("id"),
            "name": item.get("name"),
            "created_at": item.get("createdAt") or item.get("created_at"),
            "updated_at": item.get("updatedAt") or item.get("updated_at"),
            "extension": item.get("extension"),
            "mime_type": item.get("mimeType") or item.get("mime_type"),
            "raw_data_location": item.get("rawDataLocation") or item.get("raw_data_location"),
            "dataset_id": item.get("datasetId") or item.get("dataset_id"),
        }


async def get_user_profile_by_id(user_id: UUID, settings: Settings) -> UserProfile:
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )
    store = SupabaseProfileStore(settings)
    return await store.get_profile(user_id)


async def regenerate_user_dataset(user: AuthenticatedUser, settings: Settings) -> UserProfile:
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )
    if not settings.cognee_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cognee is not configured",
        )

    profile = await get_user_profile_by_id(user.id, settings)
    provisioner = CogneeDatasetProvisioner(settings)

    if profile.cognee_dataset_id is not None:
        try:
            await provisioner.delete_dataset(profile.cognee_dataset_id)
        except HTTPException:
            pass

    new_name = regenerated_dataset_name_for_user(user.id)
    new_id = await provisioner.create_or_get_dataset(new_name)
    store = SupabaseProfileStore(settings)
    return await store.update_dataset(user.id, new_id, new_name, email=user.email)


async def ensure_user_profile(user: AuthenticatedUser, settings: Settings) -> UserProfile:
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase is not configured",
        )

    profile = await get_user_profile_by_id(user.id, settings)

    if profile.cognee_dataset_id is not None:
        return profile

    if not settings.cognee_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Cognee is not configured",
        )

    provisioner = CogneeDatasetProvisioner(settings)
    dataset_id = await provisioner.create_or_get_dataset(profile.cognee_dataset_name)
    store = SupabaseProfileStore(settings)
    return await store.update_dataset(
        user.id,
        dataset_id,
        profile.cognee_dataset_name,
        email=user.email,
    )
