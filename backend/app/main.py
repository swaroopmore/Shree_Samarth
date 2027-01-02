from datetime import UTC, datetime

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.api.academy import router as academy_router
from app.api.admissions import router as admissions_router
from app.api.auth import router as auth_router
from app.api.operations import router as operations_router
from app.api.player_accounts import router as player_accounts_router
from app.api.player_portal import router as player_portal_router
from app.api.staff import router as staff_router
from app.core.config import settings
from app.core.database import engine
from app.core.http import AdmissionRequestLimit

app = FastAPI(
    title=settings.APP_NAME + " API",
    description="Backend API for Shri Samarth Cricket Academy",
    version="1.0.0",
)
app.include_router(admissions_router)
app.include_router(auth_router)
app.include_router(staff_router)
app.include_router(academy_router)
app.include_router(operations_router)
app.include_router(player_portal_router)
app.include_router(player_accounts_router)
app.add_middleware(AdmissionRequestLimit)


@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(
        status_code=409,
        content={
            "detail": "A duplicate code or related-record conflict occurred. Reload and retry."
        },
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse(
        status_code=503,
        content={"detail": "The service is temporarily unavailable. Please retry."},
        headers={"Cache-Control": "no-store"},
    )


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Do not echo submitted contact data in validation responses.
    return JSONResponse(
        status_code=422,
        content={
            "detail": [
                {"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
                for error in exc.errors()
            ]
        },
        headers={"Cache-Control": "no-store"},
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
        "timestamp": datetime.now(UTC).isoformat(),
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
        return JSONResponse(
            status_code=503,
            content={
                "status": "disconnected",
                "message": "Could not connect to MySQL",
            },
        )
