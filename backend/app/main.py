from fastapi import FastAPI
from datetime import datetime, timezone

app = FastAPI(
    title="SSCA API",
    description="Backend API for Shri Samarth Cricket Academy",
    version="1.0.0",
)


@app.get("/", tags=["General"])
def home():
    return {
        "message": "Welcome to Shri Samarth Cricket Academy",
        "application": "SSCA",
        "status": "Running",
    }


@app.get("/health", tags=["Health"])
def health_check():
    return {
        "status": "healthy",
        "application": "SSCA API",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
