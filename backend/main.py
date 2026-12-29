from fastapi import FastAPI
app = FastAPI(
    title = "GroundedHQ",
    description = "GroundedHQ AI Knowledge Intelligence Platform",
    version = "0.1.0",
)

@app.get("/")
def home():
    return {
        "application" : "GroundedHQ",
        "status" : "running",
        "version" : "0.1.0"
    }
    
@app.get("/health")
def health():
    return {
        "status" : "healthy"
    }