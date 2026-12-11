from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.api.auth import router as auth_router
from app.api.admin_catalog import router as admin_catalog_router
from app.api.account import router as account_router
from app.api.booking import router as booking_router
from app.api.booking import admin_router as admin_booking_router
from app.api.catalog import router as catalog_router
from app.api.health import router as health_router
from app.api.reports import router as reports_router
from app.config import settings

app = FastAPI(title="HotelHub API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[settings.frontend_origin],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router, prefix="/api/v1")
app.include_router(auth_router, prefix="/api/v1")
app.include_router(catalog_router, prefix="/api/v1")
app.include_router(booking_router, prefix="/api/v1")
app.include_router(admin_booking_router, prefix="/api/v1")
app.include_router(admin_catalog_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
app.include_router(account_router, prefix="/api/v1")


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"code": "http_error", "message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, content={"error": {**detail, "details": []}}, headers=exc.headers)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = exc.errors()
    if any(error["type"] == "json_invalid" for error in errors):
        return JSONResponse(status_code=400, content={"error": {"code": "invalid_json", "message": "Malformed JSON", "details": []}})
    details = [{"field": ".".join(str(part) for part in error["loc"] if part != "body"), "message": error["msg"]} for error in errors]
    return JSONResponse(status_code=422, content={"error": {"code": "validation_error", "message": "Invalid request", "details": details}})


@app.exception_handler(Exception)
async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
    return JSONResponse(status_code=500, content={"error": {"code": "internal_error", "message": "Internal server error", "details": []}})
