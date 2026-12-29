
import secrets

from argon2 import PasswordHasher
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import Tenant, User


password_hasher = PasswordHasher()

demo_email = "somu.admin@groundedhq.local"
demo_password = secrets.token_urlsafe(24)

with SessionLocal() as session:
    try:
        tenant = session.scalar(
            select(Tenant).where(
                Tenant.name == "GroundedHQ Demo Organization"
            )
        )

        if tenant is None:
            tenant = Tenant(
                name="GroundedHQ Demo Organization"
            )
            session.add(tenant)
            session.flush()

        user = session.scalar(
            select(User).where(
                User.tenant_id == tenant.id,
                User.email == demo_email
            )
        )

        if user is None:
            user = User(
                tenant_id=tenant.id,
                full_name="Somu Demo Admin",
                email=demo_email,
                hashed_password=password_hasher.hash(demo_password),
                role="admin"
            )
            session.add(user)

        session.commit()

        print("Demo data created or already exists.")
        print("Tenant ID:", tenant.id)
        print("User ID:", user.id)
        print("Email:", user.email)
        print("Role:", user.role)

    except Exception:
        session.rollback()
        raise
