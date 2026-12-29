
import hashlib
import os
import tempfile

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.database.connection import SessionLocal
from app.database.models import Tenant, User, Document, DocumentChunk

from app.services.document_extractor import extract_text, extract_pages
from app.services.text_processor import (
    clean_text,
    split_into_chunks,
    split_pages_into_chunks
)

from app.services.embedding_service import generate_embeddings


# Project Storage Configuration

BACKEND_DIR = Path(__file__).resolve().parents[2]

STORAGE_DIR = BACKEND_DIR / "storage" / "documents"


# Initial Upload Limits

MAX_FILE_SIZE = 10 * 1024 * 1024

ALLOWED_EXTENSIONS = {".pdf", ".docx", ".txt"}

CHUNK_SIZE = 500
CHUNK_OVERLAP = 50

EXPECTED_EMBEDDING_DIMENSIONS = 384


def validate_file(file_path: str) -> Path:

    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError("Uploaded file does not exist.")

    if not path.is_file():
        raise ValueError("The provided path is not a file.")

    extension = path.suffix.lower()

    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported file type.")

    file_size = path.stat().st_size

    if file_size == 0:
        raise ValueError("File is empty.")

    if file_size > MAX_FILE_SIZE:
        raise ValueError(
            "File exceeds the maximum allowed size of 10 MB."
        )

    return path


def calculate_file_hash(file_path: Path) -> str:

    sha256 = hashlib.sha256()

    with file_path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            sha256.update(chunk)

    return sha256.hexdigest()


def validate_tenant_and_user(
    session,
    tenant_id: int,
    uploaded_by: int
) -> None:

    tenant = session.scalar(
        select(Tenant).where(
            Tenant.id == tenant_id
        )
    )

    if tenant is None:
        raise ValueError("Tenant does not exist.")

    if not tenant.is_active:
        raise ValueError("Tenant account is inactive.")

    user = session.scalar(
        select(User).where(
            User.id == uploaded_by
        )
    )

    if user is None:
        raise ValueError("Uploader does not exist.")

    if not user.is_active:
        raise ValueError("Uploader account is inactive.")

    if user.tenant_id != tenant_id:
        raise ValueError(
            "Uploader does not belong to the specified tenant."
        )


def check_duplicate_document(
    session,
    tenant_id: int,
    file_hash: str
) -> None:

    existing_document = session.scalar(
        select(Document).where(
            Document.tenant_id == tenant_id,
            Document.file_hash == file_hash
        )
    )

    if existing_document is not None:
        raise ValueError(
            f"Document already exists for this tenant. "
            f"Existing document ID: {existing_document.id}"
        )


def store_document(
    source_path: Path,
    tenant_id: int,
    file_hash: str
) -> Path:

    tenant_storage = STORAGE_DIR / str(tenant_id)

    tenant_storage.mkdir(
        parents=True,
        exist_ok=True
    )

    extension = source_path.suffix.lower()

    stored_path = tenant_storage / f"{file_hash}{extension}"

    temporary_path = None

    try:

        with tempfile.NamedTemporaryFile(
            dir=tenant_storage,
            prefix="upload_",
            suffix=".tmp",
            delete=False
        ) as temporary_file:

            temporary_path = Path(temporary_file.name)

            with source_path.open("rb") as source_file:

                while True:

                    data = source_file.read(1024 * 1024)

                    if not data:
                        break

                    temporary_file.write(data)

        # Create the final file without overwriting an existing file.
        os.link(temporary_path, stored_path)

        return stored_path

    finally:

        # Remove the temporary file after processing.
        if temporary_path is not None:

            try:
                temporary_path.unlink(missing_ok=True)

            except OSError:
                pass


def extract_and_chunk_document(file_path: Path) -> list:

    extension = file_path.suffix.lower()

    if extension == ".pdf":

        pages = extract_pages(str(file_path))

        chunks = split_pages_into_chunks(
            pages,
            chunk_size=CHUNK_SIZE,
            overlap=CHUNK_OVERLAP
        )

    else:

        extracted_text = extract_text(str(file_path))

        cleaned_text = clean_text(extracted_text)

        if not cleaned_text:
            raise ValueError(
                "No readable text was found in the document."
            )

        text_chunks = split_into_chunks(
            cleaned_text,
            chunk_size=CHUNK_SIZE,
            overlap=CHUNK_OVERLAP
        )

        chunks = [
            {
                "page_number": None,
                "content": chunk
            }
            for chunk in text_chunks
        ]

    if not chunks:
        raise ValueError(
            "Document did not produce any readable text chunks."
        )

    return chunks


def generate_chunk_embeddings(chunks: list) -> list:

    if not chunks:
        raise ValueError(
            "Cannot generate embeddings for empty chunks."
        )

    texts = [
        chunk["content"]
        for chunk in chunks
    ]

    embeddings = generate_embeddings(texts)

    if len(embeddings) != len(chunks):
        raise ValueError(
            "Embedding count does not match chunk count."
        )

    for embedding in embeddings:

        if len(embedding) != EXPECTED_EMBEDDING_DIMENSIONS:
            raise ValueError(
                "Invalid embedding dimensions. "
                f"Expected {EXPECTED_EMBEDDING_DIMENSIONS}, "
                f"received {len(embedding)}."
            )

    return embeddings


def ingest_document(
    file_path: str,
    tenant_id: int,
    uploaded_by: int
) -> dict:

    # 1. Validate the source file

    source_path = validate_file(file_path)

    # 2. Calculate file hash

    file_hash = calculate_file_hash(source_path)

    # 3. Check tenant, uploader and duplicate document

    with SessionLocal() as session:

        validate_tenant_and_user(
            session,
            tenant_id,
            uploaded_by
        )

        check_duplicate_document(
            session,
            tenant_id,
            file_hash
        )

    # 4. Extract document content and create chunks

    chunks = extract_and_chunk_document(source_path)

    # 5. Generate embeddings before opening the write transaction

    embeddings = generate_chunk_embeddings(chunks)

    stored_path = None

    try:

        # 6. Save document and chunks in one transaction

        with SessionLocal() as session:

            with session.begin():

                # Recheck tenant, uploader and duplicate document

                validate_tenant_and_user(
                    session,
                    tenant_id,
                    uploaded_by
                )

                check_duplicate_document(
                    session,
                    tenant_id,
                    file_hash
                )

                # Store the original document

                stored_path = store_document(
                    source_path,
                    tenant_id,
                    file_hash
                )

                # Create document record

                document = Document(
                    tenant_id=tenant_id,
                    uploaded_by=uploaded_by,
                    filename=source_path.name,
                    file_type=source_path.suffix.lower(),
                    file_path=str(stored_path),
                    file_hash=file_hash,
                    status="pending"
                )

                session.add(document)

                session.flush()

                # Create document chunk records

                document_chunks = []

                for index, chunk in enumerate(chunks):

                    document_chunks.append(
                        DocumentChunk(
                            document_id=document.id,
                            chunk_index=index,
                            content=chunk["content"],
                            page_number=chunk["page_number"],
                            embedding=embeddings[index],
                            token_count=None
                        )
                    )

                session.add_all(document_chunks)

                # Mark ingestion as completed

                document.status = "completed"

                document_id = document.id

        # Transaction committed successfully

        return {
            "document_id": document_id,
            "filename": source_path.name,
            "status": "completed",
            "chunks_created": len(chunks),
            "file_hash": file_hash
        }

    except IntegrityError as error:

        # Remove the stored file if the database transaction fails.

        if stored_path is not None:

            try:
                stored_path.unlink(missing_ok=True)

            except OSError:
                pass

        raise ValueError(
            "Document already exists or a database constraint "
            "was violated."
        ) from error

    except Exception:

        # Clean up the file if another operation fails.

        if stored_path is not None:

            try:
                stored_path.unlink(missing_ok=True)

            except OSError:
                pass

        raise
