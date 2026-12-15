"""Repository helpers for User and Company authentication queries."""

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import User
from app.modules.companies.models import Company


class AuthRepository:
    """Data access layer for users and tenant registration."""

    async def get_user_by_email(self, db: AsyncSession, email: str) -> User | None:
        stmt = select(User).where(User.email == email.lower().strip())
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_company_by_slug(self, db: AsyncSession, slug: str) -> Company | None:
        stmt = select(Company).where(Company.slug == slug.lower().strip())
        return (await db.execute(stmt)).scalar_one_or_none()

    async def get_company_by_id(self, db: AsyncSession, company_id: str) -> Company | None:
        stmt = select(Company).where(Company.id == company_id)
        return (await db.execute(stmt)).scalar_one_or_none()

    async def create_company(self, db: AsyncSession, name: str, slug: str) -> Company:
        company = Company(name=name.strip(), slug=slug.lower().strip())
        db.add(company)
        await db.flush()
        return company

    async def create_user(
        self,
        db: AsyncSession,
        *,
        company_id: str,
        email: str,
        full_name: str,
        password_hash: str,
        role: str,
    ) -> User:
        user = User(
            company_id=company_id,
            email=email.lower().strip(),
            full_name=full_name.strip(),
            password_hash=password_hash,
            role=role,
        )
        db.add(user)
        await db.flush()
        return user

    async def list_users_by_company(self, db: AsyncSession, company_id: str) -> list[User]:
        stmt = select(User).where(User.company_id == company_id).order_by(User.created_at.desc())
        return list((await db.execute(stmt)).scalars().all())
