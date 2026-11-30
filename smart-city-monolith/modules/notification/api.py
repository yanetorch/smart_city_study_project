import logging
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from config import settings
from database import get_db
from .models import Notification
from .dependencies import CurrentUser, get_current_user
from .schemas import NotificationOut
from .public import NotificationRequest, NotificationResponse, enqueue

logger = logging.getLogger(__name__)
router = APIRouter()

@router.post(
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

    return enqueue(payload, background_tasks)

# эндпоинты для фронта (JWT)

# уведомления текущего пользователя
@router.get("/notifications", response_model=list[NotificationOut])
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
@router.post("/notifications/{notification_id}/read", status_code=status.HTTP_204_NO_CONTENT)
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
