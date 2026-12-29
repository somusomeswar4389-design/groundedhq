
import tempfile

from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, HTTPException
from starlette.concurrency import run_in_threadpool
from app.services.ingestion_service import ingest_document


router = APIRouter(
    prefix="/documents",
    tags=["Documents"]
)


MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}


@router.post("/upload", status_code=201)
async def upload_document(
    file: UploadFile = File(...),
    tenant_id: int = Form(...),
    uploaded_by: int = Form(...)
):

    # 1. Validate the uploaded filename

    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )

    # Remove any directory information from the filename.

    original_filename = file.filename.replace("\\", "/").split("/")[-1]

    extension = Path(original_filename).suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail="Unsupported file type. Allowed: PDF, DOCX and TXT."
        )

    try:

        # 2. Create a temporary directory for the uploaded file.

        with tempfile.TemporaryDirectory(
            prefix="groundedhq_upload_"
        ) as temporary_directory:

            temporary_path = Path(temporary_directory) / original_filename

            total_size = 0

            # 3. Save the upload in small pieces.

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

            # 4. Run the existing document ingestion service.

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

        # 5. Close the uploaded file.

        await file.close()
