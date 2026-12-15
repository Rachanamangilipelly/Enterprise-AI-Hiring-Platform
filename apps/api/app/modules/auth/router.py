"""FastAPI endpoints for authentication, registration, and tenant user management."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.security import CurrentUser, Role, get_current_user, require_roles
from app.modules.auth.schemas import (
    InviteUserRequest,
    LoginRequest,
    RegisterCandidateRequest,
    RegisterCompanyRequest,
    TokenResponse,
    UserResponse,
)
from app.modules.auth.service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
service = AuthService()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register_company(
    payload: RegisterCompanyRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Create a new tenant company and initial COMPANY_ADMIN account."""
    return await service.register_company_admin(db, payload)


@router.post(
    "/register-candidate", response_model=TokenResponse, status_code=status.HTTP_201_CREATED
)
async def register_candidate(
    payload: RegisterCandidateRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Self-register a candidate account under an existing company portal slug."""
    return await service.register_candidate(db, payload)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate with email/password and receive a signed JWT."""
    return await service.login(db, payload)


@router.get("/me", response_model=CurrentUser)
async def me(current_user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
    """Return verified caller identity and tenant context."""
    return current_user


@router.post("/users/invite", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def invite_user(
    payload: InviteUserRequest,
    current_user: CurrentUser = Depends(require_roles(Role.COMPANY_ADMIN, Role.PLATFORM_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> UserResponse:
    """Invite a recruiter, admin, or candidate into the caller's company."""
    return await service.invite_user(db, current_user, payload)


@router.get("/users", response_model=list[UserResponse])
async def list_users(
    current_user: CurrentUser = Depends(
        require_roles(Role.COMPANY_ADMIN, Role.RECRUITER, Role.PLATFORM_ADMIN)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[UserResponse]:
    """List users belonging strictly to the caller's company."""
    return await service.list_company_users(db, current_user.company_id)
