"""Authentication business logic: registration, login, and tenant user invites."""

import re

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.core.security import CurrentUser, Role, create_access_token, hash_password, verify_password
from app.modules.auth.models import User
from app.modules.auth.repository import AuthRepository
from app.modules.auth.schemas import (
    InviteUserRequest,
    LoginRequest,
    RegisterCandidateRequest,
    RegisterCompanyRequest,
    TokenResponse,
    UserResponse,
)
from app.modules.companies.models import AuditLog


def _normalize_workspace_id(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", raw.strip().lower()).strip("-")
    if len(slug) < 2:
        raise AppError("Company Workspace ID must contain at least 2 letters or numbers", status_code=400)
    return slug[:80]


def _to_user_response(user: User) -> UserResponse:
    return UserResponse(
        id=user.id,
        company_id=user.company_id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        is_active=user.is_active,
        created_at=user.created_at,
    )


class AuthService:
    """Handles multi-tenant onboarding, credential verification, and user invites."""

    def __init__(self, repo: AuthRepository | None = None) -> None:
        self.repo = repo or AuthRepository()

    async def register_company_admin(
        self, db: AsyncSession, payload: RegisterCompanyRequest
    ) -> TokenResponse:
        if await self.repo.get_user_by_email(db, payload.email):
            raise ConflictError("An account with this email already exists")
        normalized_slug = _normalize_workspace_id(payload.company_slug or payload.company_name)
        if await self.repo.get_company_by_slug(db, normalized_slug):
            raise ConflictError("Company Workspace ID is already taken")

        company = await self.repo.create_company(db, payload.company_name, normalized_slug)
        user = await self.repo.create_user(
            db,
            company_id=company.id,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=Role.COMPANY_ADMIN.value,
        )
        db.add(
            AuditLog(
                company_id=company.id,
                actor_user_id=user.id,
                action="COMPANY_REGISTERED",
                resource_type="company",
                resource_id=company.id,
                summary=f"Company '{company.name}' registered by {user.email}",
            )
        )
        await db.commit()
        await db.refresh(user)
        token = create_access_token(
            CurrentUser(
                user_id=user.id,
                company_id=company.id,
                email=user.email,
                role=Role(user.role),
                full_name=user.full_name,
            )
        )
        return TokenResponse(
            access_token=token,
            user=_to_user_response(user),
            company_name=company.name,
        )

    async def register_candidate(
        self, db: AsyncSession, payload: RegisterCandidateRequest
    ) -> TokenResponse:
        normalized_slug = _normalize_workspace_id(payload.company_slug)
        company = await self.repo.get_company_by_slug(db, normalized_slug)
        if company is None:
            raise NotFoundError("Target company workspace not found")
        if await self.repo.get_user_by_email(db, payload.email):
            raise ConflictError("An account with this email already exists")

        user = await self.repo.create_user(
            db,
            company_id=company.id,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=Role.CANDIDATE.value,
        )
        await db.commit()
        await db.refresh(user)
        token = create_access_token(
            CurrentUser(
                user_id=user.id,
                company_id=company.id,
                email=user.email,
                role=Role.CANDIDATE,
                full_name=user.full_name,
            )
        )
        return TokenResponse(
            access_token=token,
            user=_to_user_response(user),
            company_name=company.name,
        )

    async def login(self, db: AsyncSession, payload: LoginRequest) -> TokenResponse:
        user = await self.repo.get_user_by_email(db, payload.email)
        if user is None or not verify_password(payload.password, user.password_hash):
            raise AppError("Invalid email or password", status_code=401)
        if not user.is_active:
            raise AppError("Account is disabled", status_code=403)
        company = await self.repo.get_company_by_id(db, user.company_id)
        token = create_access_token(
            CurrentUser(
                user_id=user.id,
                company_id=user.company_id,
                email=user.email,
                role=Role(user.role),
                full_name=user.full_name,
            )
        )
        return TokenResponse(
            access_token=token,
            user=_to_user_response(user),
            company_name=company.name if company else "",
        )

    async def invite_user(
        self, db: AsyncSession, actor: CurrentUser, payload: InviteUserRequest
    ) -> UserResponse:
        if payload.role == Role.PLATFORM_ADMIN and actor.role != Role.PLATFORM_ADMIN:
            raise AppError(
                "Only platform administrators can create platform admins", status_code=403
            )
        if await self.repo.get_user_by_email(db, payload.email):
            raise ConflictError("Email is already registered")

        user = await self.repo.create_user(
            db,
            company_id=actor.company_id,
            email=payload.email,
            full_name=payload.full_name,
            password_hash=hash_password(payload.password),
            role=payload.role.value,
        )
        db.add(
            AuditLog(
                company_id=actor.company_id,
                actor_user_id=actor.user_id,
                action="USER_INVITED",
                resource_type="user",
                resource_id=user.id,
                details={"invited_role": user.role, "email": user.email},
                summary=f"Invited {user.email} as {user.role}",
            )
        )
        await db.commit()
        await db.refresh(user)
        return _to_user_response(user)

    async def list_company_users(self, db: AsyncSession, company_id: str) -> list[UserResponse]:
        users = await self.repo.list_users_by_company(db, company_id)
        return [_to_user_response(u) for u in users]
