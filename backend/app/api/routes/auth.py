from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.permissions import require_admin
from app.database.dependencies import get_db
from app.database.models import User, Tenant
from app.schemas.auth import LoginRequest, Token
from app.core.security import verify_password, create_access_token

from app.core.dependencies import get_current_user
from app.schemas.auth import UserResponse

router = APIRouter(
    prefix = "/auth",
    tags = ["Authentication"]
)

@router.post("/login", response_model=Token)
def login(
    login_data: LoginRequest,
    db: Session = Depends(get_db)
):
    result = db.execute(
        select(User, Tenant)
        .join(Tenant, User.tenant_id == Tenant.id)
        .where(
            User.tenant_id == login_data.tenant_id,
            User.email == str(login_data.email).lower()
        )
    ).first()

    if result is None:
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail = "Invalid tenant ID, email or password",
        )
    user, tenant = result

    password_valid = verify_password(
        login_data.password,
        user.hashed_password
    )

    if (
        not password_valid
        or not user.is_active
        or not tenant.is_active
    ):
        raise HTTPException(
            status_code = status.HTTP_401_UNAUTHORIZED,
            detail = "Invalid tenant ID, email or password",
            headers = {"WWW-Authenticate": "Bearer"}
        )
    access_token = create_access_token({
        "sub": str(user.id),
        "tenant_id": user.tenant_id,
        "role": user.role
    })

    return Token(
        access_token = access_token,
        token_type = "bearer"
    )

@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user)
):
    return current_user

@router.get("/admin-only")
def admin_only(
    current_user: User = Depends(require_admin)
):
    return {
        "message": "Admin access granted",
        "user_id": current_user.id,
        "role": current_user.role
    }