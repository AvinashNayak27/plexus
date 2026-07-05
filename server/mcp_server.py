"""MCP HTTP server for Plexus memory tools."""

from __future__ import annotations

import json
from contextvars import ContextVar
from typing import Any
from urllib.parse import parse_qs
from uuid import UUID

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from api_keys import ApiKeyStore, is_api_key
from auth import AuthMethod, AuthenticatedUser
from cognee_client import ensure_cognee_client
from config import Settings, get_settings
from provisioning import UserProfile, ensure_user_profile
from recall_sources import enrich_recall_results_with_sources
from remember_jobs import RememberJobStore, job_to_response
from remember_payload import build_remember_payload
from scraper import is_url, resolve_remember_content

mcp_user_id: ContextVar[UUID | None] = ContextVar("mcp_user_id", default=None)

mcp = FastMCP(
    "Plexus",
    instructions=(
        "Remember, recall, forget, and improve knowledge in your Plexus workspace. "
        "Use forget with a data_id from recall results to remove a memory. "
        "Use improve to enrich the knowledge graph after new data is added."
    ),
    stateless_http=True,
    streamable_http_path="/",
    json_response=True,
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)


async def _require_mcp_profile() -> UserProfile:
    user_id = mcp_user_id.get()
    if user_id is None:
        raise ValueError(
            "Missing or invalid API key. Connect with ?apiKey=plx_... "
            "or Authorization: Bearer plx_..."
        )

    settings = get_settings()
    if not settings.supabase_configured:
        raise ValueError("Supabase is not configured")

    user = AuthenticatedUser(id=user_id, email=None, auth_method=AuthMethod.API_KEY)
    return await ensure_user_profile(user, settings)


@mcp.tool(description="Store text or a URL in Plexus memory.")
async def remember(content: str, appName: str = "mcp") -> str:
    """Remember content in the authenticated user's knowledge graph."""
    settings = get_settings()
    if not settings.cognee_configured:
        raise ValueError("Cognee is not configured")

    profile = await _require_mcp_profile()
    if profile.cognee_dataset_id is None:
        raise ValueError("User dataset is not provisioned")

    if is_url(content):
        if not settings.supabase_configured:
            raise ValueError("Supabase is required to queue URL remember jobs")
        job = await RememberJobStore(settings).enqueue(
            user_id=profile.id,
            url=content,
            app_name=appName,
            dataset_name=profile.cognee_dataset_name,
        )
        return json.dumps(
            {
                "status": "queued",
                "message": "URL queued for processing",
                "job": job_to_response(job),
            }
        )

    payload = build_remember_payload(app_name=appName, content=content)
    client = await ensure_cognee_client(settings)
    result = await client.remember(
        payload,
        dataset_name=profile.cognee_dataset_name,
        node_set=appName,
    )
    return json.dumps({"status": "completed", "result": result})


@mcp.tool(description="Search Plexus memory with a natural-language query.")
async def recall(query: str, top_k: int = 15) -> str:
    """Recall relevant memories from the authenticated user's dataset."""
    settings = get_settings()
    if not settings.cognee_configured:
        raise ValueError("Cognee is not configured")

    profile = await _require_mcp_profile()
    if profile.cognee_dataset_id is None:
        raise ValueError("User dataset is not provisioned")

    client = await ensure_cognee_client(settings)
    results = await client.recall(
        query_text=query,
        datasets=[profile.cognee_dataset_name],
        top_k=top_k,
    )
    enriched = await enrich_recall_results_with_sources(
        results,
        dataset_id=profile.cognee_dataset_id,
        settings=settings,
    )
    return json.dumps(enriched)


@mcp.tool(
    description=(
        "Remove memory from the knowledge graph. Pass data_id (from recall results) "
        "to delete one item, or set memory_only=true to clear derived graph/vector "
        "memory while keeping raw uploaded files."
    )
)
async def forget(data_id: str | None = None, memory_only: bool = False) -> str:
    """Forget memories from the authenticated user's dataset."""
    settings = get_settings()
    if not settings.cognee_configured:
        raise ValueError("Cognee is not configured")

    profile = await _require_mcp_profile()
    if profile.cognee_dataset_id is None:
        raise ValueError("User dataset is not provisioned")
    if not data_id and not memory_only:
        raise ValueError("Provide data_id to remove a memory, or set memory_only=true")

    client = await ensure_cognee_client(settings)
    result = await client.forget(
        dataset_id=str(profile.cognee_dataset_id),
        data_id=data_id,
        memory_only=memory_only,
    )
    return json.dumps({"status": "completed", "result": result})


@mcp.tool(
    description=(
        "Enrich and improve the knowledge graph by running extraction and "
        "enrichment tasks on the user's dataset."
    )
)
async def improve(run_in_background: bool = True) -> str:
    """Improve the authenticated user's knowledge graph."""
    settings = get_settings()
    if not settings.cognee_configured:
        raise ValueError("Cognee is not configured")

    profile = await _require_mcp_profile()
    if profile.cognee_dataset_id is None:
        raise ValueError("User dataset is not provisioned")

    client = await ensure_cognee_client(settings)
    result = await client.improve(
        dataset_name=profile.cognee_dataset_name,
        dataset_id=str(profile.cognee_dataset_id),
        run_in_background=run_in_background,
    )
    return json.dumps({"status": "completed", "result": result})


@mcp.tool(description="Get Plexus memory connection and dataset status.")
async def memory_status() -> str:
    """Return memory backend status for the authenticated user."""
    settings = get_settings()
    profile = await _require_mcp_profile()

    connected = False
    if settings.cognee_configured:
        client = await ensure_cognee_client(settings)
        connected = await client.health_check()

    return json.dumps(
        {
            "configured": settings.cognee_configured,
            "connected": connected,
            "dataset_id": str(profile.cognee_dataset_id) if profile.cognee_dataset_id else None,
            "dataset_name": profile.cognee_dataset_name,
        }
    )


def _extract_api_key(scope: Scope) -> str | None:
    query = parse_qs(scope.get("query_string", b"").decode())
    api_key = (query.get("apiKey") or query.get("api_key") or [None])[0]
    if api_key:
        return api_key

    for name, value in scope.get("headers", []):
        if name.lower() != b"authorization":
            continue
        auth_value = value.decode()
        scheme, _, token = auth_value.partition(" ")
        if scheme.lower() == "bearer" and token:
            return token.strip()
        break

    return None


class ApiKeyAuthMiddleware:
    def __init__(self, app: ASGIApp, settings: Settings) -> None:
        self.app = app
        self.settings = settings

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        api_key = _extract_api_key(scope)
        if not api_key or not is_api_key(api_key):
            response = JSONResponse(
                status_code=401,
                content={
                    "detail": (
                        "Missing or invalid API key. Provide ?apiKey=plx_... "
                        "or Authorization: Bearer plx_..."
                    )
                },
            )
            await response(scope, receive, send)
            return

        if not self.settings.supabase_configured:
            response = JSONResponse(
                status_code=503,
                content={"detail": "Supabase is not configured"},
            )
            await response(scope, receive, send)
            return

        user_id = await ApiKeyStore(self.settings).resolve_user_id(api_key)
        if user_id is None:
            response = JSONResponse(
                status_code=401,
                content={"detail": "Invalid or revoked API key"},
            )
            await response(scope, receive, send)
            return

        token = mcp_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            mcp_user_id.reset(token)


def create_mcp_app(settings: Settings | None = None) -> ASGIApp:
    resolved = settings or get_settings()
    return ApiKeyAuthMiddleware(mcp.streamable_http_app(), resolved)
