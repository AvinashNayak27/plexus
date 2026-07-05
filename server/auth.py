from dataclasses import dataclass
from enum import Enum
from uuid import UUID

import httpx
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from api_keys import ApiKeyStore, is_api_key
from config import Settings, get_settings

_bearer = HTTPBearer(auto_error=False)


class AuthMethod(str, Enum):
    JWT = "jwt"
    API_KEY = "api_key"


@dataclass(frozen=True)
class AuthenticatedUser:
    id: UUID
    email: str | None
    auth_method: AuthMethod = AuthMethod.JWT


def _supabase_user_to_authenticated_user(payload: dict) -> AuthenticatedUser:
    user_id = payload.get("id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload",
        )
    return AuthenticatedUser(
        id=UUID(user_id),
        email=payload.get("email"),
        auth_method=AuthMethod.JWT,
    )


def verify_supabase_jwt(token: str, settings: Settings) -> AuthenticatedUser:
    if not settings.supabase_url:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase auth is not configured (set SUPABASE_URL)",
        )
    if not settings.supabase_service_role_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Supabase auth is not configured (set SUPABASE_SERVICE_ROLE_KEY)",
        )

    auth_url = f"{settings.supabase_url.rstrip('/')}/auth/v1/user"
    try:
        response = httpx.get(
            auth_url,
            headers={
                "apikey": settings.supabase_service_role_key,
                "Authorization": f"Bearer {token}",
            },
            timeout=10.0,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        ) from exc

    if response.status_code >= 400:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    return _supabase_user_to_authenticated_user(response.json())


def _require_bearer(
    credentials: HTTPAuthorizationCredentials | None,
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    return credentials.credentials


async def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    settings: Settings = Depends(get_settings),
) -> AuthenticatedUser:
    token = _require_bearer(credentials)

    if is_api_key(token):
        if not settings.supabase_configured:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Supabase is not configured",
            )
        user_id = await ApiKeyStore(settings).resolve_user_id(token)
        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or revoked API key",
            )
        return AuthenticatedUser(id=user_id, email=None, auth_method=AuthMethod.API_KEY)

    return verify_supabase_jwt(token, settings)


async def get_current_user(
    user: AuthenticatedUser = Depends(get_authenticated_user),
) -> AuthenticatedUser:
    if user.auth_method != AuthMethod.JWT:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires sign-in. API keys cannot manage keys.",
        )
    return user


async def require_api_key(
    user: AuthenticatedUser = Depends(get_authenticated_user),
) -> AuthenticatedUser:
    if user.auth_method != AuthMethod.API_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This endpoint requires an API key",
        )
    return user
