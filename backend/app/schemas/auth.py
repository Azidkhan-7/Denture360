from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field

RoleType = Literal["patient", "doctor", "caregiver", "admin", "SUPER_ADMIN"]
LangType = Literal["en", "hi", "mr"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=160)
    phone: Optional[str] = Field(default=None, max_length=32)
    role: Literal["patient", "doctor", "caregiver"] = "patient"
    preferred_language: LangType = "en"
    # Optional role-specific fields
    license_number: Optional[str] = None
    qualification: Optional[str] = None
    specialization: Optional[str] = None
    clinic_name: Optional[str] = None
    clinic_address: Optional[str] = None
    years_experience: int = 0
    relationship_default: Optional[str] = None
    alzheimers_flag: bool = False
    memory_support_mode: bool = False


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str = Field(min_length=10)


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ForgotPasswordRequest(BaseModel):
    email: EmailStr


class UserSummary(BaseModel):
    id: str
    email: str
    full_name: str
    phone: Optional[str] = None
    role: str
    admin_code: Optional[str] = None
    preferred_language: str
    is_active: bool
    is_sample_data: bool
    last_login_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary
    profile_id: Optional[str] = None
