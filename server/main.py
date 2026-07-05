import json
import time
from contextlib import asynccontextmanager
from typing import Any
from urllib.parse import quote
from uuid import UUID

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from auth import AuthenticatedUser, get_authenticated_user, get_current_user, require_api_key
from api_keys import ApiKeyStore
from config import Settings, get_settings
from cognee_client import connect_cognee, disconnect_cognee, ensure_cognee_client, get_cognee_client
from mcp_server import create_mcp_app, mcp
from provisioning import (
    CogneeDatasetProvisioner,
    UserProfile,
    ensure_user_profile,
    regenerate_user_dataset,
)
from remember_jobs import RememberJobStore, job_to_response, process_pending_jobs
from remember_payload import build_remember_payload
from scraper import is_url, resolve_remember_content


class RememberRequest(BaseModel):
    content: str = Field(..., min_length=1, description="Text to store in Cognee memory")
    session_id: str | None = Field(
        default=None,
        description="Optional session ID for session-scoped memory",
    )


class WebhookRememberRequest(BaseModel):
    appName: str = Field(..., min_length=1, max_length=100, description="Source app identifier")
    content: str = Field(..., min_length=1, description="Text to store in Cognee memory")


class RecallRequest(BaseModel):
    query: str = Field(..., min_length=1, description="Natural-language search query")
    top_k: int = Field(default=15, ge=1, le=100)
    session_id: str | None = Field(
        default=None,
        description="Optional session ID to include session cache in search",
    )


class ForgetRequest(BaseModel):
    data_id: UUID = Field(..., description="Source memory item to remove from the knowledge graph")


class CreateApiKeyRequest(BaseModel):
    name: str = Field(default="API Key", min_length=1, max_length=100)


class ApiKeyResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    created_at: str
    last_used_at: str | None


class CreatedApiKeyResponse(ApiKeyResponse):
    secret: str


class McpUrlResponse(BaseModel):
    url: str
    key_id: str
    secret: str


def require_supabase(settings: Settings = Depends(get_settings)) -> Settings:
    if not settings.supabase_configured:
        raise HTTPException(
            status_code=503,
            detail="Supabase is not configured. Set SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY in .env",
        )
    return settings


def verify_cron_secret(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),
) -> None:
    if not settings.cron_secret:
        raise HTTPException(status_code=503, detail="CRON_SECRET is not configured")
    expected = f"Bearer {settings.cron_secret}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Invalid cron authorization")


def require_cognee(settings: Settings = Depends(get_settings)) -> Settings:
    if not settings.cognee_configured:
        raise HTTPException(
            status_code=503,
            detail="Cognee is not configured. Set COGNEE_API_KEY and COGNEE_SERVICE_URL in .env",
        )
    return settings


async def get_user_profile(
    user: AuthenticatedUser = Depends(get_authenticated_user),
    settings: Settings = Depends(get_settings),
) -> UserProfile:
    return await ensure_user_profile(user, settings)


async def get_api_key_user_profile(
    user: AuthenticatedUser = Depends(require_api_key),
    settings: Settings = Depends(get_settings),
) -> UserProfile:
    return await ensure_user_profile(user, settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.cognee_configured:
        await connect_cognee(settings)
    async with mcp.session_manager.run():
        yield
    if settings.cognee_configured:
        await disconnect_cognee()


app = FastAPI(title="Plexus Server", lifespan=lifespan)

settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_origin_regex=settings.cors_origin_regex_pattern,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/mcp", create_mcp_app(settings))


@app.get("/")
def root():
    return {"message": "Hello from Plexus!"}


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/users/me")
async def users_me(profile: UserProfile = Depends(get_user_profile)) -> dict[str, Any]:
    return jsonable_encoder(profile)


@app.get("/memory/status")
async def memory_status(
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
):
    client = get_cognee_client()
    connected = client is not None and await client.health_check()
    return {
        "configured": settings.cognee_configured,
        "connected": connected,
        "url": settings.cognee_url or None,
        "dataset_id": str(profile.cognee_dataset_id) if profile.cognee_dataset_id else None,
        "dataset_name": profile.cognee_dataset_name,
    }


@app.post("/webhook/remember/content")
async def webhook_remember_content(
    body: WebhookRememberRequest,
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_api_key_user_profile),
):
    if profile.cognee_dataset_id is None:
        raise HTTPException(status_code=503, detail="User dataset is not provisioned")

    if is_url(body.content):
        if not settings.supabase_configured:
            raise HTTPException(status_code=503, detail="Supabase is required to queue URL remember jobs")
        job = await RememberJobStore(settings).enqueue(
            user_id=profile.id,
            url=body.content,
            app_name=body.appName,
            dataset_name=profile.cognee_dataset_name,
        )
        return JSONResponse(
            status_code=202,
            content={
                "status": "queued",
                "message": "URL queued for processing",
                "job": job_to_response(job),
            },
        )

    try:
        client = await ensure_cognee_client(settings)
        payload = build_remember_payload(app_name=body.appName, content=body.content)
        await client.remember(
            payload,
            dataset_name=profile.cognee_dataset_name,
            node_set=body.appName,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"status": "completed", "message": "memory added successfully"}


@app.post("/webhook/remember/file")
async def webhook_remember_file(
    request: Request,
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_api_key_user_profile),
) -> dict[str, Any]:
    if profile.cognee_dataset_id is None:
        raise HTTPException(status_code=503, detail="User dataset is not provisioned")

    content_type = request.headers.get("content-type") or ""
    uploads: list[dict[str, Any]] = []

    try:
        client = await ensure_cognee_client(settings)

        if "multipart/form-data" in content_type:
            form = await request.form()
            for key, value in form.multi_items():
                if isinstance(value, str):
                    continue

                upload_file = value
                if (upload_file.content_type or "").startswith("image/"):
                    continue

                data = await upload_file.read()
                filename = upload_file.filename or key
                cognee = await client.remember_file(
                    data,
                    filename=filename,
                    content_type=upload_file.content_type or "application/octet-stream",
                    dataset_name=profile.cognee_dataset_name,
                )
                uploads.append({"filename": filename, "cognee": cognee})
        elif "application/pdf" in content_type:
            body = await request.body()
            filename = "upload.pdf"
            cognee = await client.remember_file(
                body,
                filename=filename,
                content_type=content_type,
                dataset_name=profile.cognee_dataset_name,
            )
            uploads.append({"filename": filename, "cognee": cognee})
        elif "application/json" in content_type:
            body = await request.json()
            filename = f"webhook-{int(time.time() * 1000)}.json"
            cognee = await client.remember_file(
                json.dumps(body, indent=2).encode("utf-8"),
                filename=filename,
                content_type="application/json",
                dataset_name=profile.cognee_dataset_name,
            )
            uploads.append({"filename": filename, "cognee": cognee})
        else:
            raise HTTPException(status_code=415, detail="Unsupported content type")
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    return {"received": True, "uploaded": len(uploads), "uploads": uploads}


@app.get("/memory/remember-jobs")
async def list_remember_jobs(
    settings: Settings = Depends(require_supabase),
    profile: UserProfile = Depends(get_user_profile),
) -> list[dict[str, Any]]:
    jobs = await RememberJobStore(settings).list_active_for_user(profile.id)
    return [job_to_response(job) for job in jobs]


@app.get("/webhook/remember/{job_id}")
async def webhook_remember_status(
    job_id: UUID,
    settings: Settings = Depends(require_supabase),
    profile: UserProfile = Depends(get_api_key_user_profile),
) -> dict[str, Any]:
    job = await RememberJobStore(settings).get_for_user(job_id, profile.id)
    if job is None:
        raise HTTPException(status_code=404, detail="Remember job not found")
    return job_to_response(job)


@app.get("/internal/process-remember-jobs")
async def process_remember_jobs(
    _: None = Depends(verify_cron_secret),
    settings: Settings = Depends(require_cognee),
) -> dict[str, Any]:
    try:
        return await process_pending_jobs(settings)
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@app.post("/memory/remember")
async def remember(
    body: RememberRequest,
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
) -> dict[str, Any]:
    if profile.cognee_dataset_id is None:
        raise HTTPException(status_code=503, detail="User dataset is not provisioned")

    try:
        resolved = await resolve_remember_content(body.content, settings)
        remember_data = build_remember_payload(content=resolved.content, url=resolved.url)
        client = await ensure_cognee_client(settings)
        payload = await client.remember(
            remember_data,
            dataset_name=profile.cognee_dataset_name,
            session_id=body.session_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return jsonable_encoder(payload)


@app.post("/memory/recall")
async def recall(
    body: RecallRequest,
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
) -> list[Any]:
    if profile.cognee_dataset_id is None:
        raise HTTPException(status_code=503, detail="User dataset is not provisioned")

    try:
        client = await ensure_cognee_client(settings)
        results = await client.recall(
            query_text=body.query,
            datasets=[profile.cognee_dataset_name],
            top_k=body.top_k,
            session_id=body.session_id,
        )
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return jsonable_encoder(results)


@app.get("/memory/data")
async def memory_data(
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
) -> list[Any]:
    if profile.cognee_dataset_id is None:
        return []

    provisioner = CogneeDatasetProvisioner(settings)
    return await provisioner.list_data(profile.cognee_dataset_id)


@app.get("/memory/graph")
async def memory_graph(
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
) -> dict[str, Any]:
    if profile.cognee_dataset_id is None:
        return {"nodes": [], "edges": []}

    provisioner = CogneeDatasetProvisioner(settings)
    return await provisioner.get_graph(profile.cognee_dataset_id)


@app.post("/memory/forget")
async def forget_memory(
    body: ForgetRequest,
    settings: Settings = Depends(require_cognee),
    profile: UserProfile = Depends(get_user_profile),
) -> dict[str, Any]:
    if profile.cognee_dataset_id is None:
        raise HTTPException(status_code=503, detail="User dataset is not provisioned")

    provisioner = CogneeDatasetProvisioner(settings)
    return await provisioner.forget_data(profile.cognee_dataset_id, body.data_id)


@app.post("/memory/dataset/regenerate")
async def regenerate_memory_dataset(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(require_cognee),
    _: Settings = Depends(require_supabase),
) -> dict[str, Any]:
    await RememberJobStore(settings).cancel_active_for_user(
        user.id,
        "Cancelled because the memory dataset was regenerated",
    )
    profile = await regenerate_user_dataset(user, settings)
    client = get_cognee_client()
    connected = client is not None and await client.health_check()
    return {
        "profile": jsonable_encoder(profile),
        "configured": settings.cognee_configured,
        "connected": connected,
        "url": settings.cognee_url or None,
        "dataset_id": str(profile.cognee_dataset_id) if profile.cognee_dataset_id else None,
        "dataset_name": profile.cognee_dataset_name,
    }


def _api_key_to_response(record) -> ApiKeyResponse:
    return ApiKeyResponse(
        id=str(record.id),
        name=record.name,
        key_prefix=record.key_prefix,
        created_at=record.created_at.isoformat(),
        last_used_at=record.last_used_at.isoformat() if record.last_used_at else None,
    )


@app.get("/api-keys")
async def list_api_keys(
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> list[ApiKeyResponse]:
    records = await ApiKeyStore(settings).list_for_user(user.id)
    return [_api_key_to_response(record) for record in records]


@app.post("/api-keys")
async def create_api_key(
    body: CreateApiKeyRequest,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> CreatedApiKeyResponse:
    created = await ApiKeyStore(settings).create(user.id, body.name)
    response = _api_key_to_response(created.record)
    return CreatedApiKeyResponse(**response.model_dump(), secret=created.secret)


@app.post("/api-keys/mcp-url")
async def create_mcp_url(
    request: Request,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> McpUrlResponse:
    created = await ApiKeyStore(settings).create(user.id, "MCP")
    base_url = settings.public_server_url.rstrip("/") or str(request.base_url).rstrip("/")
    url = f"{base_url}/mcp?apiKey={quote(created.secret, safe='')}"
    return McpUrlResponse(
        url=url,
        key_id=str(created.record.id),
        secret=created.secret,
    )


@app.delete("/api-keys/{key_id}", status_code=204)
async def revoke_api_key(
    key_id: UUID,
    user: AuthenticatedUser = Depends(get_current_user),
    settings: Settings = Depends(get_settings),
) -> None:
    await ApiKeyStore(settings).revoke(user.id, key_id)


def main():
    import uvicorn

    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)


if __name__ == "__main__":
    main()
