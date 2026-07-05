"""Lightweight Cognee Cloud HTTP client (no cognee SDK dependency)."""

from __future__ import annotations

from typing import Any

import httpx

from config import Settings


class CogneeClient:
    def __init__(self, settings: Settings) -> None:
        self._base = settings.cognee_url
        self._headers = {"X-Api-Key": settings.cognee_api_key}
        self._client: httpx.AsyncClient | None = None

    async def connect(self) -> None:
        if self._client is None:
            self._client = httpx.AsyncClient(
                base_url=self._base,
                headers=self._headers,
                timeout=httpx.Timeout(300.0, connect=30.0),
            )

    async def disconnect(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    @property
    def connected(self) -> bool:
        return self._client is not None

    async def health_check(self) -> bool:
        if self._client is None:
            return False
        try:
            response = await self._client.get("/health")
            return response.status_code == 200
        except httpx.HTTPError:
            return False

    async def remember(
        self,
        content: str,
        *,
        dataset_name: str,
        session_id: str | None = None,
        node_set: str | None = None,
    ) -> dict[str, Any]:
        if self._client is None:
            raise RuntimeError("Cognee client is not connected")

        data: dict[str, str] = {"datasetName": dataset_name, "run_in_background": "true"}
        if session_id:
            data["session_id"] = session_id
        if node_set:
            data["node_set"] = node_set

        response = await self._client.post(
            "/api/v1/remember",
            data=data,
            files={"data": ("data.json", content.encode("utf-8"), "application/json")},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Remote remember failed ({response.status_code}): {response.text}")
        return response.json()

    async def remember_file(
        self,
        content: bytes,
        *,
        filename: str,
        content_type: str,
        dataset_name: str,
        node_set: str | None = None,
    ) -> dict[str, Any]:
        if self._client is None:
            raise RuntimeError("Cognee client is not connected")

        data: dict[str, str] = {"datasetName": dataset_name, "run_in_background": "true"}
        if node_set:
            data["node_set"] = node_set

        response = await self._client.post(
            "/api/v1/remember",
            data=data,
            files={"data": (filename, content, content_type or "application/octet-stream")},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Remote remember failed ({response.status_code}): {response.text}")
        return response.json()

    async def recall(
        self,
        *,
        query_text: str,
        datasets: list[str],
        top_k: int,
        session_id: str | None = None,
    ) -> list[Any]:
        if self._client is None:
            raise RuntimeError("Cognee client is not connected")

        payload: dict[str, Any] = {
            "query": query_text,
            "datasets": datasets,
            "top_k": top_k,
        }
        if session_id:
            payload["session_id"] = session_id

        response = await self._client.post("/api/v1/recall", json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"Remote recall failed ({response.status_code}): {response.text}")
        return response.json()

    async def forget(
        self,
        *,
        dataset_id: str | None = None,
        dataset_name: str | None = None,
        data_id: str | None = None,
        memory_only: bool = False,
    ) -> dict[str, Any]:
        if self._client is None:
            raise RuntimeError("Cognee client is not connected")
        if not dataset_id and not dataset_name:
            raise ValueError("dataset_id or dataset_name is required")

        payload: dict[str, Any] = {}
        if dataset_id:
            payload["datasetId"] = dataset_id
        if dataset_name:
            payload["dataset"] = dataset_name
        if data_id:
            payload["dataId"] = data_id
        if memory_only:
            payload["memoryOnly"] = True

        response = await self._client.post("/api/v1/forget", json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"Remote forget failed ({response.status_code}): {response.text}")
        return response.json()

    async def improve(
        self,
        *,
        dataset_name: str | None = None,
        dataset_id: str | None = None,
        run_in_background: bool = True,
    ) -> dict[str, Any]:
        if self._client is None:
            raise RuntimeError("Cognee client is not connected")
        if not dataset_id and not dataset_name:
            raise ValueError("dataset_id or dataset_name is required")

        payload: dict[str, Any] = {"run_in_background": run_in_background}
        if dataset_name:
            payload["dataset_name"] = dataset_name
        if dataset_id:
            payload["dataset_id"] = dataset_id

        response = await self._client.post("/api/v1/improve", json=payload)
        if response.status_code >= 400:
            raise RuntimeError(f"Remote improve failed ({response.status_code}): {response.text}")
        return response.json()


_client: CogneeClient | None = None


def get_cognee_client() -> CogneeClient | None:
    return _client


async def ensure_cognee_client(settings: Settings) -> CogneeClient:
    global _client
    if _client is None:
        await connect_cognee(settings)
    if _client is None:
        raise RuntimeError("Cognee client is not connected")
    return _client


async def connect_cognee(settings: Settings) -> CogneeClient:
    global _client
    client = CogneeClient(settings)
    await client.connect()
    _client = client
    return client


async def disconnect_cognee() -> None:
    global _client
    if _client is not None:
        await _client.disconnect()
        _client = None
