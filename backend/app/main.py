
from datetime import datetime, timezone

from fastapi import FastAPI
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.database import engine


app = FastAPI(
    title=settings.APP_NAME + " API",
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


@app.get("/health/database", tags=["Health"])
def database_health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "connected",
            "database": settings.DB_NAME,
            "message": "MySQL connection successful",
        }

    except SQLAlchemyError:
        return {
            "status": "disconnected",
            "message": "Could not connect to MySQL",
        }
