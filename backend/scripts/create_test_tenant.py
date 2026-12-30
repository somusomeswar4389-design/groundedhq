import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import getpass

from sqlalchemy import select

from app.core.security import hash_password
from app.database.connection import SessionLocal
from app.database.models import Tenant, User


def main():
    tenant_name = "GroundedHQ Test Organization"
    email = "test.employee@groundedhq.local"

    password = getpass.getpass("Enter test employee password: ")
    confirm_password = getpass.getpass("Confirm test employee password: ")

    if len(password) < 12:
        print("Password must contain at least 12 characters.")
        return

    if password != confirm_password:
        print("Passwords do not match.")
        return

    db = SessionLocal()

    try:
        tenant = db.execute(
            select(Tenant).where(Tenant.name == tenant_name)
        ).scalar_one_or_none()

        if tenant is None:
            tenant = Tenant(name=tenant_name, is_active=True)
            db.add(tenant)
            db.flush()

        user = db.execute(
            select(User).where(
                User.tenant_id == tenant.id,
                User.email == email
            )
        ).scalar_one_or_none()

        if user is None:
            user = User(
                tenant_id=tenant.id,
                full_name="GroundedHQ Test Employee",
                email=email,
                hashed_password=hash_password(password),
                role="employee",
                is_active=True
            )
            db.add(user)

        db.commit()

        print("\nTest tenant setup successful.")
        print("Tenant ID:", tenant.id)
        print("Tenant name:", tenant.name)
        print("Employee ID:", user.id)
        print("Employee email:", user.email)
        print("Employee role:", user.role)

    except Exception:
        db.rollback()
        print("Test tenant setup failed. Check the database connection.")
        raise

    finally:
        db.close()


if __name__ == "__main__":
    main()
