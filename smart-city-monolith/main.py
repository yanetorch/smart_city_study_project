import logging
from fastapi import Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DBAPIError, IntegrityError
from contextlib import asynccontextmanager
from fastapi import FastAPI
from database import engine
from modules.notification.api import router as notifications
from modules.notification.service_registration import register_self
from modules.utility.issues import router as issues

@asynccontextmanager
async def lifespan(app):
    await register_self()
    yield
    await engine.dispose()

app = FastAPI(title="ЖКХ и уведомления", lifespan=lifespan)
app.include_router(issues)
app.include_router(notifications)

@app.get("/health")
async def health():
    return {"status": "ok"}

log = logging.getLogger(__name__)
@app.exception_handler(IntegrityError)
async def integrity_error_handler(request: Request, exc: IntegrityError):
    log.warning("Integrity error on %s %s: %s", request.method, request.url.path, exc.orig)
    return JSONResponse(status_code=409, content={"detail": "Data conflict"})


@app.exception_handler(DBAPIError)
async def db_error_handler(request: Request, exc: DBAPIError):
    log.error("Database error on %s %s: %s", request.method, request.url.path, exc)
    return JSONResponse(status_code=503, content={"detail": "Database error"})


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    log.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Internal server error"})
