import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Query, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import AsyncSessionLocal, Base, engine, get_db
from app.dependencies import CurrentUser, get_current_user
from app.models import Notification
from app.notifications import process_notification
from app.schemas import NotificationOut, NotificationRequest, NotificationResponse
from app.service_registration import register_self

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(settings.SERVICE_NAME)


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await register_self()
    logger.info("Starting %s (dry_run=%s)", settings.SERVICE_NAME, settings.DRY_RUN)
    yield
    logger.info("Stopping %s", settings.SERVICE_NAME)
    await engine.dispose()


app = FastAPI(title=settings.SERVICE_NAME, lifespan=lifespan)


@app.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": settings.SERVICE_NAME,
        "auth_enabled": bool(settings.INTERNAL_API_KEY),
    }


# внутренний эндпоинт: сервисы ставят уведомление в очередь
@app.post(
    "/notifications",
    response_model=NotificationResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
async def send_notification(
    payload: NotificationRequest,
    background_tasks: BackgroundTasks,
    x_internal_api_key: str | None = Header(None, alias="X-Internal-Api-Key"),
):
    if settings.INTERNAL_API_KEY:
        if x_internal_api_key != settings.INTERNAL_API_KEY:
            logger.warning("Rejected: invalid internal API key (source=%s)", payload.source)
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Invalid internal API key")

    task_id = str(uuid.uuid4())
    background_tasks.add_task(
        process_notification,
        user_id=payload.user_id,
        title=payload.title,
        message=payload.message,
        source=payload.source,
        channels=[c.value for c in payload.channels],
        recipient_override=payload.recipient_override,
    )
    logger.info(
        "Notification queued: task=%s user=%s channels=%s source=%s",
        task_id, payload.user_id, [c.value for c in payload.channels], payload.source,
    )
    return NotificationResponse(status="queued", task_id=task_id)


# эндпоинты для фронта (JWT)

# уведомления текущего пользователя
@app.get("/notifications", response_model=list[NotificationOut])
async def list_notifications(
    since: int = Query(0, ge=0, description="Вернуть уведомления с id > since"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    result = await db.execute(
        select(Notification)
        .where(Notification.user_id == current_user.id, Notification.id > since)
        .order_by(Notification.id.asc())
        .limit(limit)
    )
    return result.scalars().all()


# пометка прочитанных уведомлений
@app.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_read(
    notification_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: CurrentUser = Depends(get_current_user),
):
    await db.execute(
        update(Notification)
        .where(Notification.id == notification_id, Notification.user_id == current_user.id)
        .values(is_read=True)
    )
    await db.commit()