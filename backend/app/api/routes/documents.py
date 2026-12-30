import tempfile
from pathlib import Path

from fastapi import (
    APIRouter,
    UploadFile,
    File,
    HTTPException,
    Depends
)
from starlette.concurrency import run_in_threadpool

from app.services.ingestion_service import ingest_document
from app.core.permissions import require_employee_access
from sqlalchemy import select, desc
from sqlalchemy.orm import Session
from app.database.dependencies import get_db
from app.database.models import Document


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    current_user=Depends(require_employee_access)
):

    try:

        # 1. Validate the uploaded filename.

        if not file.filename:
            raise HTTPException(
                status_code=400,
                detail="Filename is missing."
            )

        # Remove directory information from the filename.

        original_filename = (
            file.filename.replace("\\", "/").split("/")[-1]
        )

        extension = Path(original_filename).suffix.lower()

        if extension not in ALLOWED_EXTENSIONS:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file type. Allowed: PDF, DOCX and TXT."
            )

        # 2. Create a temporary directory.

        with tempfile.TemporaryDirectory(
            prefix="groundedhq_upload_"
        ) as temporary_directory:

            temporary_path = (
                Path(temporary_directory) / original_filename
            )

            total_size = 0

            # 3. Save the uploaded file in small pieces.

            with temporary_path.open("wb") as temporary_file:

                while True:

                    data = await file.read(1024 * 1024)

                    if not data:
                        break

                    total_size += len(data)

                    if total_size > MAX_FILE_SIZE:
                        raise HTTPException(
                            status_code=413,
                            detail="File exceeds the maximum allowed size of 10 MB."
                        )

                    temporary_file.write(data)

            # 4. Get identity from the authenticated user.

            tenant_id = current_user.tenant_id
            uploaded_by = current_user.id

            # 5. Run the existing ingestion service.

            result = await run_in_threadpool(
                ingest_document,
                file_path=str(temporary_path),
                tenant_id=tenant_id,
                uploaded_by=uploaded_by
            )

            return {
                "message": "Document uploaded and processed successfully.",
                "data": result
            }

    except ValueError as error:

        error_message = str(error)

        status_code = (
            409 if "already exists" in error_message.lower()
            else 400
        )

        raise HTTPException(
            status_code=status_code,
            detail=error_message
        ) from error

    finally:

        # 6. Close the uploaded file.

        await file.close()


@router.get("/")
def list_documents(
    current_user=Depends(require_employee_access),
    db: Session = Depends(get_db)
):
    documents = db.execute(
        select(Document)
        .where(
            Document.tenant_id == current_user.tenant_id
        )
        .order_by(desc(Document.created_at))
    ).scalars().all()

    return {
        "total": len(documents),
        "documents": [
            {
                "document_id": document.id,
                "filename": document.filename,
                "file_type": document.file_type,
                "status": document.status,
                "created_at": document.created_at
            }
            for document in documents
        ]
    }

@router.get("/{document_id}")
def get_document(
    document_id: int,
    current_user=Depends(require_employee_access),
    db: Session = Depends(get_db)
):
    document = db.execute(
        select(Document).where(
            Document.id == document_id,
            Document.tenant_id == current_user.tenant_id
        )
    ).scalar_one_or_none()

    if document is None:
        raise HTTPException(
            status_code=404,
            detail="Document not found."
        )

    return {
        "document_id": document.id,
        "filename": document.filename,
        "file_type": document.file_type,
        "status": document.status,
        "created_at": document.created_at
    }
