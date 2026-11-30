from fastapi import APIRouter, BackgroundTasks, Header, HTTPException
from .config import settings
from .public import enqueue
from .schemas import NotificationRequest, NotificationResponse

router = APIRouter()

@router.post("/notifications", status_code=202, response_model=NotificationResponse)
async def receive(payload: NotificationRequest, tasks: BackgroundTasks,
                  x_internal_api_key: str | None = Header(None)):
    if not x_internal_api_key or x_internal_api_key != settings.INTERNAL_API_KEY:
        raise HTTPException(403, "Invalid internal API key")
    return await enqueue(payload, tasks)
