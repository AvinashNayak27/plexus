"""Supabase-backed queue for async URL remember jobs."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx
from fastapi import HTTPException, status

from cognee_client import ensure_cognee_client
from config import Settings
from remember_payload import build_remember_payload
from scraper import resolve_remember_content

MAX_ATTEMPTS = 3
BATCH_SIZE = 5
STALE_PROCESSING_MINUTES = 10


@dataclass(frozen=True)
class RememberJob:
    id: UUID
    user_id: UUID
    url: str
    app_name: str
    dataset_name: str
    status: str
    error: str | None
    attempts: int
    created_at: datetime
    started_at: datetime | None
    completed_at: datetime | None


class RememberJobStore:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._root = settings.supabase_url.rstrip("/")
        self._url = f"{self._root}/rest/v1/remember_jobs"
        self._headers = {
            "apikey": settings.supabase_service_role_key,
            "Authorization": f"Bearer {settings.supabase_service_role_key}",
            "Content-Type": "application/json",
        }

    async def enqueue(
        self,
        *,
        user_id: UUID,
        url: str,
        app_name: str,
        dataset_name: str,
    ) -> RememberJob:
        payload = {
            "user_id": str(user_id),
            "url": url.strip(),
            "app_name": app_name,
            "dataset_name": dataset_name,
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
                    detail="Failed to enqueue remember job",
                )
            return self._row_to_job(rows[0])

    async def list_active_for_user(self, user_id: UUID) -> list[RememberJob]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "user_id": f"eq.{user_id}",
                    "status": "in.(pending,processing)",
                    "select": "*",
                    "order": "created_at.desc",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            return [self._row_to_job(row) for row in response.json()]

    async def get_for_user(self, job_id: UUID, user_id: UUID) -> RememberJob | None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "id": f"eq.{job_id}",
                    "user_id": f"eq.{user_id}",
                    "select": "*",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            rows = response.json()
            if not rows:
                return None
            return self._row_to_job(rows[0])

    async def claim_pending(self, limit: int = BATCH_SIZE) -> list[RememberJob]:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "status": "eq.pending",
                    "select": "*",
                    "order": "created_at.asc",
                    "limit": str(limit),
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            pending = response.json()

        claimed: list[RememberJob] = []
        now = datetime.now(UTC).isoformat()
        async with httpx.AsyncClient(timeout=30.0) as client:
            for row in pending:
                job_id = row["id"]
                patch = await client.patch(
                    self._url,
                    headers={**self._headers, "Prefer": "return=representation"},
                    params={"id": f"eq.{job_id}", "status": "eq.pending"},
                    json={
                        "status": "processing",
                        "started_at": now,
                        "attempts": int(row.get("attempts") or 0) + 1,
                    },
                )
                patch.raise_for_status()
                rows = patch.json()
                if rows:
                    claimed.append(self._row_to_job(rows[0]))
        return claimed

    async def mark_completed(self, job_id: UUID) -> None:
        await self._update_job(
            job_id,
            {
                "status": "completed",
                "completed_at": datetime.now(UTC).isoformat(),
                "error": None,
            },
        )

    async def mark_failed(self, job_id: UUID, error: str) -> None:
        await self._update_job(
            job_id,
            {
                "status": "failed",
                "completed_at": datetime.now(UTC).isoformat(),
                "error": error[:2000],
            },
        )

    async def reset_stale_processing(self) -> int:
        cutoff = (datetime.now(UTC) - timedelta(minutes=STALE_PROCESSING_MINUTES)).isoformat()
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "status": "eq.processing",
                    "started_at": f"lt.{cutoff}",
                    "attempts": f"lt.{MAX_ATTEMPTS}",
                    "select": "id",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            stale_ids = [row["id"] for row in response.json()]

            for job_id in stale_ids:
                await client.patch(
                    self._url,
                    headers={**self._headers, "Prefer": "return=minimal"},
                    params={"id": f"eq.{job_id}", "status": "eq.processing"},
                    json={"status": "pending", "started_at": None},
                )
        return len(stale_ids)

    async def requeue(self, job_id: UUID) -> None:
        await self._update_job(job_id, {"status": "pending", "started_at": None})

    async def cancel_active_for_user(self, user_id: UUID, reason: str) -> int:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.get(
                self._url,
                headers=self._headers,
                params={
                    "user_id": f"eq.{user_id}",
                    "status": "in.(pending,processing)",
                    "select": "id",
                },
            )
            self._handle_table_error(response)
            response.raise_for_status()
            job_ids = [row["id"] for row in response.json()]

            if not job_ids:
                return 0

            now = datetime.now(UTC).isoformat()
            for job_id in job_ids:
                await client.patch(
                    self._url,
                    headers={**self._headers, "Prefer": "return=minimal"},
                    params={"id": f"eq.{job_id}"},
                    json={
                        "status": "failed",
                        "completed_at": now,
                        "error": reason[:2000],
                    },
                )
        return len(job_ids)

    async def _update_job(self, job_id: UUID, payload: dict[str, Any]) -> None:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.patch(
                self._url,
                headers={**self._headers, "Prefer": "return=minimal"},
                params={"id": f"eq.{job_id}"},
                json=payload,
            )
            self._handle_table_error(response)
            response.raise_for_status()

    def _handle_table_error(self, response: httpx.Response) -> None:
        if response.status_code != 404:
            return
        body = response.json() if response.content else {}
        if body.get("code") == "PGRST205":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Remember jobs table is missing. Run supabase/migrations/003_remember_jobs.sql.",
            )

    @staticmethod
    def _row_to_job(row: dict) -> RememberJob:
        return RememberJob(
            id=UUID(row["id"]),
            user_id=UUID(row["user_id"]),
            url=row["url"],
            app_name=row["app_name"],
            dataset_name=row["dataset_name"],
            status=row["status"],
            error=row.get("error"),
            attempts=int(row.get("attempts") or 0),
            created_at=_parse_dt(row["created_at"]),
            started_at=_parse_dt(row["started_at"]) if row.get("started_at") else None,
            completed_at=_parse_dt(row["completed_at"]) if row.get("completed_at") else None,
        )


def job_to_response(job: RememberJob) -> dict[str, Any]:
    return {
        "id": str(job.id),
        "url": job.url,
        "app_name": job.app_name,
        "status": job.status,
        "error": job.error,
        "attempts": job.attempts,
        "created_at": job.created_at.isoformat(),
        "started_at": job.started_at.isoformat() if job.started_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
    }


async def process_pending_jobs(settings: Settings) -> dict[str, Any]:
    store = RememberJobStore(settings)
    reset = await store.reset_stale_processing()
    jobs = await store.claim_pending()

    completed = 0
    failed = 0
    errors: list[dict[str, str]] = []

    client = await ensure_cognee_client(settings)
    for job in jobs:
        if job.attempts > MAX_ATTEMPTS:
            await store.mark_failed(job.id, "Exceeded maximum retry attempts")
            failed += 1
            continue

        try:
            resolved = await resolve_remember_content(job.url, settings)
            payload = build_remember_payload(
                app_name=job.app_name,
                content=resolved.content,
                url=resolved.url,
            )
            await client.remember(
                payload,
                dataset_name=job.dataset_name,
                node_set=job.app_name,
            )
            await store.mark_completed(job.id)
            completed += 1
        except Exception as exc:
            message = str(exc)
            if job.attempts >= MAX_ATTEMPTS:
                await store.mark_failed(job.id, message)
                failed += 1
            else:
                await store.requeue(job.id)
            errors.append({"job_id": str(job.id), "error": message})

    return {
        "reset_stale": reset,
        "claimed": len(jobs),
        "completed": completed,
        "failed": failed,
        "errors": errors,
    }


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
