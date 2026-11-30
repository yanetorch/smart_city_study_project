import logging
import uuid
from fastapi import BackgroundTasks
from .notifications import process_notification
from .schemas import NotificationRequest, NotificationResponse

logger = logging.getLogger(__name__)

def enqueue(payload: NotificationRequest, background_tasks: BackgroundTasks) -> NotificationResponse:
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
