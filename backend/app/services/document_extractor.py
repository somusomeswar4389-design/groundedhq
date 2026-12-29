from pathlib import Path

from pypdf import PdfReader
from docx import Document


def extract_text(file_path: str) -> str:
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    file_extension = path.suffix.lower()

    if file_extension == ".pdf":
        reader = PdfReader(str(path))

        extracted_text = []

        for page_number, page in enumerate(reader.pages, start=1):
            page_text = page.extract_text()

            if page_text:
                extracted_text.append(page_text)

        return "\n".join(extracted_text)

    elif file_extension == ".docx":
        document = Document(str(path))

        extracted_text = []

        for paragraph in document.paragraphs:
            if paragraph.text.strip():
                extracted_text.append(paragraph.text)

        return "\n".join(extracted_text)

    elif file_extension == ".txt":
        return path.read_text(encoding="utf-8")

    else:
        raise ValueError(f"Unsupported file type: {file_extension}")


def extract_pages(file_path: str) -> list:
    path = Path(file_path)

    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    if path.suffix.lower() != ".pdf":
        raise ValueError("Page-level extraction currently supports PDF files only.")

    reader = PdfReader(str(path))

    extracted_pages = []

    for page_number, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text()

        extracted_pages.append({
            "page_number": page_number,
            "text": page_text or ""
        })

    return extracted_pages
