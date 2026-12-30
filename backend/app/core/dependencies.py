
import jwt

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.database.dependencies import get_db
from app.database.models import User, Tenant


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    db: Session = Depends(get_db)
):
    unauthorized_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication token",
        headers={"WWW-Authenticate": "Bearer"}
    )

    if credentials is None:
        raise unauthorized_error

    try:
        payload = decode_access_token(credentials.credentials)

        user_id = int(payload.get("sub"))
        token_tenant_id = int(payload.get("tenant_id"))

    except (jwt.InvalidTokenError, TypeError, ValueError):
        raise unauthorized_error

    result = db.execute(
        select(User, Tenant)
        .join(Tenant, User.tenant_id == Tenant.id)
        .where(
            User.id == user_id,
            User.tenant_id == token_tenant_id
        )
    ).first()

    if result is None:
        raise unauthorized_error

    user, tenant = result

    if not user.is_active or not tenant.is_active:
        raise unauthorized_error

    return user
