
from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    tenant_id: int = Field(gt=0)
    email: str = Field(
        min_length=3,
        max_length=255,
        pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    password: str = Field(min_length=1)


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    tenant_id: int
    full_name: str
    email: str
    role: str
    is_active: bool
