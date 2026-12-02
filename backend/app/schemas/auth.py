from pydantic import BaseModel, EmailStr, Field, field_validator

from app.schemas.passwords import validate_new_password
from app.schemas.validators import normalize_and_validate_indian_phone, validate_college_name, validate_state


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=1, alias="fullName")
    email: EmailStr
    phone: str = Field(min_length=8)
    degree: str = Field(min_length=1)
    branch: str = Field(min_length=1)
    current_year: str = Field(min_length=1, alias="currentYear")
    college_name: str = Field(alias="collegeName")
    state: str
    password: str = Field(min_length=1)

    class Config:
        populate_by_name = True

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        return normalize_and_validate_indian_phone(v)

    @field_validator("college_name")
    @classmethod
    def check_college_name(cls, v: str) -> str:
        return validate_college_name(v)

    @field_validator("state")
    @classmethod
    def check_state(cls, v: str) -> str:
        return validate_state(v)

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        return validate_new_password(v)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=1000)


class UserOut(BaseModel):
    id: str
    fullName: str
    email: str
    phone: str
    degree: str
    branch: str
    currentYear: str
    collegeName: str = ""
    state: str = ""
    role: str


class TokenResponse(BaseModel):
    token: str
    user: UserOut