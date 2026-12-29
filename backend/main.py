from fastapi import FastAPI

from app.api.routes.documents import router as documents_router


app = FastAPI(
    title="GroundedHQ",
    description="GroundedHQ AI Knowledge Intelligence Platform",
    version="0.1.0",
)


# Register the document upload routes.
app.include_router(documents_router)


@app.get("/")
def home():
    return {
        "application": "GroundedHQ",
        "status": "running",
        "version": "0.1.0"
    }


@app.get("/health")
def health():
    return {
        "status": "healthy"
    }