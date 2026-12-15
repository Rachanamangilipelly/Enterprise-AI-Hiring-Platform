"""Authentication, PBKDF2 password hashing, JWT verification, and RBAC/tenant guards."""

import base64
import hashlib
import hmac
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.logging import company_id_ctx, user_id_ctx

bearer_scheme = HTTPBearer(auto_error=False)


class Role(StrEnum):
    """Supported multi-tenant platform roles."""

    PLATFORM_ADMIN = "PLATFORM_ADMIN"
    COMPANY_ADMIN = "COMPANY_ADMIN"
    RECRUITER = "RECRUITER"
    CANDIDATE = "CANDIDATE"


class CurrentUser(BaseModel):
    """Authenticated user identity and tenant context extracted strictly from JWT."""

    user_id: str
    company_id: str
    email: str
    role: Role
    full_name: str = ""


def hash_password(password: str) -> str:
    """Hash a plaintext password using PBKDF2-HMAC-SHA256 with random salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${base64.b64encode(salt).decode()}${base64.b64encode(digest).decode()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        scheme, salt_b64, digest_b64 = stored_hash.split("$", 2)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64.encode())
        expected = base64.b64decode(digest_b64.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_access_token(user: CurrentUser, expires_minutes: int | None = None) -> str:
    """Mint a signed HS256 JWT containing user_id, company_id, and role claims."""
    settings = get_settings()
    ttl = expires_minutes or settings.access_token_expire_minutes
    now = datetime.now(UTC)
    payload = {
        "sub": user.user_id,
        "company_id": user.company_id,
        "email": user.email,
        "role": user.role.value,
        "full_name": user.full_name,
        "iat": now,
        "exp": now + timedelta(minutes=ttl),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> CurrentUser:
    """Validate JWT signature/expiry and return CurrentUser."""
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return CurrentUser(
            user_id=str(payload["sub"]),
            company_id=str(payload["company_id"]),
            email=str(payload["email"]),
            role=Role(str(payload["role"])),
            full_name=str(payload.get("full_name", "")),
        )
    except (jwt.PyJWTError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token",
        ) from exc


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> CurrentUser:
    """Extract and verify the caller from the Authorization Bearer header."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Missing bearer token",
        )
    user = decode_access_token(credentials.credentials)
    company_id_ctx.set(user.company_id)
    user_id_ctx.set(user.user_id)
    return user


def require_roles(*allowed_roles: Role) -> Callable[..., CurrentUser]:
    """Dependency factory enforcing RBAC role membership."""

    async def _guard(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {current_user.role.value} is not permitted for this action",
            )
        return current_user

    return _guard
