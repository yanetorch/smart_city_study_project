from uuid import uuid4
from fastapi import BackgroundTasks
from sqlalchemy import text
from database import sessions
from .notifications import process_notification
from .schemas import NotificationRequest, NotificationResponse

async def enqueue(payload: NotificationRequest, tasks: BackgroundTasks) -> NotificationResponse:
    task_id = str(uuid4())
    async with sessions.begin() as db:
        await db.execute(text("""
            INSERT INTO notification.messages (id,user_id,title,message,status)
            VALUES (:id,:user_id,:title,:message,'queued')
        """), dict(id=task_id, user_id=payload.user_id, title=payload.title, message=payload.message))
    tasks.add_task(deliver, task_id, payload)
    return NotificationResponse(task_id=task_id, status="queued")

async def deliver(task_id: str, payload: NotificationRequest):
    state = await process_notification(user_id=payload.user_id, title=payload.title,
        message=payload.message, source=payload.source, channel=payload.channel.value,
        recipient_override=payload.recipient_override)
    async with sessions.begin() as db:
        await db.execute(text("UPDATE notification.messages SET status=:state WHERE id=:id"),
                         dict(state=state, id=task_id))
