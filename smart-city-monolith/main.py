from contextlib import asynccontextmanager
from fastapi import FastAPI
from sqlalchemy import text
from database import engine
from modules.utility.api import router as issues
from modules.notification.api import router as notifications

@asynccontextmanager
async def lifespan(app):
    async with engine.begin() as db:
        await db.execute(text("UPDATE notification.messages SET status='interrupted' WHERE status='queued'"))
    yield
    await engine.dispose()

app = FastAPI(title="Умный город · ЖКХ и уведомления", lifespan=lifespan)
app.include_router(issues)
app.include_router(notifications)

@app.get("/health")
async def health():
    return {"status": "ok", "service": "smart-city-monolith"}
