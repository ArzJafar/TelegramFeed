"""Auth schemas."""

from typing import Optional

from pydantic import BaseModel, EmailStr, Field, model_validator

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
    current_password: Optional[str] = Field(default=None, min_length=1, max_length=128)

    @model_validator(mode="after")
    def _require_current_password_for_password_change(self) -> "UserUpdate":
        if self.password is not None and not self.current_password:
            raise ValueError("current_password is required when changing password")
        if self.current_password is not None and self.password is None:
            raise ValueError("password is required when current_password is supplied")
        return self


# forward reference resolution
LoginResponse.model_rebuild()
SetupResponse.model_rebuild()
