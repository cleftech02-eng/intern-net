"""Authentication request/response schemas."""

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class VerifyOtpIn(BaseModel):
    email: EmailStr
    code: str = Field(min_length=6, max_length=6)


class GoogleTestIn(BaseModel):
    """The claims a real Google ID token carries, supplied directly for testing."""

    email: EmailStr
    full_name: str | None = Field(default=None, max_length=160)
    sub: str | None = Field(default=None, max_length=64)


class GoogleTestSignupIn(GoogleTestIn):
    """Test sign-up through the invite-code Google flow."""

    track: str = Field(min_length=2, max_length=60)
    invite_code: str = Field(min_length=3, max_length=32)


class InvitationIn(BaseModel):
    email: EmailStr
    role: Literal["candidate", "admin"] = "candidate"


class InvitationAcceptIn(BaseModel):
    token: str = Field(min_length=10)
    full_name: str = Field(min_length=2, max_length=160)
    password: str = Field(min_length=8, max_length=128)


class RefreshIn(BaseModel):
    refresh_token: str


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class PasswordResetRequestIn(BaseModel):
    email: EmailStr


class PasswordResetConfirmIn(BaseModel):
    token: str
    new_password: str = Field(min_length=8, max_length=128)
