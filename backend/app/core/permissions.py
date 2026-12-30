
from fastapi import Depends, HTTPException, status

from app.core.dependencies import get_current_user


def require_roles(*allowed_roles: str):

    def role_checker(current_user=Depends(get_current_user)):

        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action."
            )

        return current_user

    return role_checker


require_admin = require_roles("admin")

require_manager_or_admin = require_roles("manager", "admin")

require_employee_access = require_roles(
    "employee",
    "manager",
    "admin"
)
