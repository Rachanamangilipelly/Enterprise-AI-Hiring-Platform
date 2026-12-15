"""Pydantic schemas for authentication, registration, and user invites."""

import re
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.core.security import Role


def _validate_strong_password(value: str) -> str:
    if len(value) < 8:
        raise ValueError("Password must be at least 8 characters long")
    if not re.search(r"[A-Z]", value):
        raise ValueError("Password must contain at least one uppercase letter (A-Z)")
    if not re.search(r"[a-z]", value):
        raise ValueError("Password must contain at least one lowercase letter (a-z)")
    if not re.search(r"\d", value):
        raise ValueError("Password must contain at least one number (0-9)")
    return value


class RegisterCompanyRequest(BaseModel):
    company_name: str = Field(min_length=2, max_length=200)
    company_slug: str = Field(default="", max_length=120)
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class RegisterCandidateRequest(BaseModel):
    company_slug: str = Field(min_length=2, max_length=120)
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class InviteUserRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=200)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    role: Role = Role.RECRUITER

    @field_validator("password")
    @classmethod
    def check_password_strength(cls, v: str) -> str:
        return _validate_strong_password(v)


class UserResponse(BaseModel):
    id: str
    company_id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
    company_name: str = ""
