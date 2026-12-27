"""Auth schemas."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field

from app.schemas.base import BaseSchema


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=1, max_length=128)


class LoginResponse(BaseModel):
    user: "UserOut"


class SetupRequest(BaseModel):
    username: str = Field(min_length=1, max_length=255)
    email: Optional[EmailStr] = None
    password: str = Field(min_length=8, max_length=128)


class SetupResponse(BaseModel):
    user: "UserOut"


class SetupStatus(BaseModel):
    setup_required: bool


class UserOut(BaseSchema):
    id: int
    username: str
    email: Optional[str] = None
    role: str
    is_active: bool


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(default=None, min_length=8, max_length=128)


# forward reference resolution
LoginResponse.model_rebuild()
SetupResponse.model_rebuild()
