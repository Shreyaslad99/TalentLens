from typing import Optional
from pydantic import BaseModel, EmailStr, Field, model_validator


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=1024)
    role: Optional[str] = "candidate"
    consent: bool


class LoginRequest(BaseModel):
    identifier: Optional[str] = Field(default=None, max_length=320)
    email: Optional[EmailStr] = None
    password: str = Field(max_length=1024)

    @model_validator(mode="before")
    @classmethod
    def check_one(cls, values):
        if isinstance(values, dict) and not values.get("identifier") and not values.get("email"):
            raise ValueError("Either identifier or email must be provided")
        return values


class AuthUserResponse(BaseModel):
    id: int
    email: str
    role: str
    message: str = "ok"


class AuthSessionResponse(BaseModel):
    authenticated: bool
    user: Optional[AuthUserResponse] = None
