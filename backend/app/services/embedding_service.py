from sentence_transformers import SentenceTransformer

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"

model = SentenceTransformer(MODEL_NAME)

def generate_embedding(text: str):
    if not text or not text.strip():
        raise ValueError("Text cannot be empty")
    embedding = model.encode(text)

    return embedding.tolist()

def generate_embeddings(texts: list) -> list:
    if not texts:
        raise ValueError("Text list cannot be empty")

    embeddings = model.encode(texts)
    return embeddings.tolist()