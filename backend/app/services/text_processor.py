
import re


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")

    text = re.sub(r"[ \t]+", " ", text)

    text = re.sub(r"\n{3,}", "\n\n", text)

    return text.strip()


def split_into_chunks(
    text: str,
    chunk_size: int = 500,
    overlap: int = 50
) -> list:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be greater than zero")

    if overlap < 0 or overlap >= chunk_size:
        raise ValueError("overlap must be between zero and chunk_size")

    words = text.split()

    chunks = []

    start = 0

    while start < len(words):
        end = start + chunk_size

        chunk_words = words[start:end]

        chunk = " ".join(chunk_words)

        if chunk:
            chunks.append(chunk)

        start = end - overlap

    return chunks


def split_pages_into_chunks(
    pages: list,
    chunk_size: int = 500,
    overlap: int = 50
) -> list:

    all_chunks = []

    for page in pages:
        page_number = page["page_number"]
        page_text = clean_text(page["text"])

        if not page_text:
            continue

        page_chunks = split_into_chunks(
            page_text,
            chunk_size,
            overlap
        )

        for chunk in page_chunks:
            all_chunks.append({
                "page_number": page_number,
                "content": chunk
            })

    return all_chunks
