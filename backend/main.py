
from fastapi import FastAPI

from app.api.routes.documents import router as documents_router
from app.api.routes.auth import router as auth_router


app = FastAPI(
    title="GroundedHQ",
    description="GroundedHQ AI Knowledge Intelligence Platform",
    version="0.1.0"
)

app.include_router(auth_router)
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
    return {"status": "healthy"}
