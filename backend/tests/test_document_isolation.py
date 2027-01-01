import uuid
from pathlib import Path
from app.api.routes import documents as document_routes
from fastapi.testclient import TestClient
from sqlalchemy import select, func
from app.database.models import (
    User,
    Document,
    DocumentChunk
)

from main import app
from app.core.security import create_access_token
from app.database.connection import SessionLocal



client = TestClient(app)


def get_test_user_and_document_ids(email):
    with SessionLocal() as db:
        user = db.execute(
            select(User).where(User.email == email)
        ).scalar_one()

        document_ids = db.execute(
            select(Document.id).where(
                Document.tenant_id == user.tenant_id
            )
        ).scalars().all()

        token = create_access_token({
            "sub": str(user.id),
            "tenant_id": user.tenant_id
        })

        return token, set(document_ids)


def test_document_listing_requires_authentication():
    response = client.get("/documents/")

    assert response.status_code == 401


def test_tenant_1_sees_only_its_documents():
    token, expected_ids = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    response = client.get(
        "/documents/",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    actual_ids = {
        document["document_id"]
        for document in response.json()["documents"]
    }

    assert actual_ids == expected_ids


def test_tenant_2_sees_only_its_documents():
    token, expected_ids = get_test_user_and_document_ids(
        "test.employee@groundedhq.local"
    )

    response = client.get(
        "/documents/",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    actual_ids = {
        document["document_id"]
        for document in response.json()["documents"]
    }

    assert actual_ids == expected_ids


def test_upload_uses_authenticated_tenant(monkeypatch):
    token, _ = get_test_user_and_document_ids(
        "test.employee@groundedhq.local"
    )

    captured = {}

    def fake_ingest_document(file_path, tenant_id, uploaded_by):
        captured["tenant_id"] = tenant_id
        captured["uploaded_by"] = uploaded_by
        captured["filename"] = Path(file_path).name

        return {
            "document_id": 999,
            "filename": Path(file_path).name,
            "status": "completed",
            "chunks_created": 1,
            "file_hash": "0" * 64
        }

    monkeypatch.setattr(
        document_routes,
        "ingest_document",
        fake_ingest_document
    )

    response = client.post(
        "/documents/upload",
        headers={"Authorization": f"Bearer {token}"},
        files={
            "file": (
                "tenant2-test.txt",
                b"Testing secure tenant ownership.",
                "text/plain"
            )
        }
    )

    assert response.status_code == 201
    assert captured["tenant_id"] == 2
    assert captured["uploaded_by"] == 2
    assert captured["filename"] == "tenant2-test.txt"


def test_employee_cannot_access_admin_endpoint():
    token, _ = get_test_user_and_document_ids(
        "test.employee@groundedhq.local"
    )

    response = client.get(
        "/auth/admin-only",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403


def test_admin_can_access_admin_endpoint():
    token, _ = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    response = client.get(
        "/auth/admin-only",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

def test_same_tenant_can_access_document():
    token, document_ids = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    document_id = min(document_ids)

    response = client.get(
        f"/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200
    assert response.json()["document_id"] == document_id
    assert "file_path" not in response.json()
    assert "file_hash" not in response.json()


def test_cross_tenant_document_access_returns_404():
    token, _ = get_test_user_and_document_ids(
        "test.employee@groundedhq.local"
    )

    _, tenant1_document_ids = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    document_id = min(tenant1_document_ids)

    response = client.get(
        f"/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Document not found."


def test_nonexistent_document_returns_404():
    token, _ = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    response = client.get(
        "/documents/999999999",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 404


def test_document_detail_requires_authentication():
    response = client.get("/documents/1")

    assert response.status_code == 401

def test_document_deletion_requires_authentication():
    response = client.delete("/documents/1")
    assert response.status_code == 401


def test_employee_cannot_delete_document():
    token, _ = get_test_user_and_document_ids(
        "test.employee@groundedhq.local"
    )

    response = client.delete(
        "/documents/1",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 403

def test_admin_can_delete_temporary_document():
    token, _ = get_test_user_and_document_ids(
        "somu.admin@groundedhq.local"
    )

    with SessionLocal() as db:
        admin = db.execute(
            select(User).where(
                User.email == "somu.admin@groundedhq.local"
            )
        ).scalar_one()

        tenant_storage = (
            document_routes.STORAGE_ROOT / str(admin.tenant_id)
        )
        tenant_storage.mkdir(parents=True, exist_ok=True)
        test_filename = f"deletion_test_{uuid.uuid4().hex}.txt"
        test_file = tenant_storage / test_filename
        test_file.write_text(
            "Temporary document for deletion testing.",
            encoding="utf-8"
        )

        test_document = Document(
            tenant_id=admin.tenant_id,
            uploaded_by=admin.id,
            filename=test_filename,
            file_type=".txt",
            file_path=str(test_file),
            file_hash=uuid.uuid4().hex,
            status="completed"
        )

        db.add(test_document)
        db.flush()

        document_id = test_document.id

        test_chunk = DocumentChunk(
            document_id=document_id,
            chunk_index=0,
            content="Temporary test chunk."
        )

        db.add(test_chunk)
        db.commit()

    response = client.delete(
        f"/documents/{document_id}",
        headers={"Authorization": f"Bearer {token}"}
    )

    assert response.status_code == 200

    with SessionLocal() as db:
        deleted_document = db.get(Document, document_id)

        remaining_chunks = db.execute(
            select(func.count(DocumentChunk.id)).where(
                DocumentChunk.document_id == document_id
            )
        ).scalar_one()

        assert deleted_document is None
        assert remaining_chunks == 0

    assert not test_file.exists()